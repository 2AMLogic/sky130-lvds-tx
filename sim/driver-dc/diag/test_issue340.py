#!/usr/bin/env python3
"""Unit tests for gen_startup.py and run_probes.py (issue #340)."""

from contextlib import redirect_stderr
from io import StringIO
import json
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

import gen_startup
import run_probes

HERE = Path(__file__).resolve().parent
REQUEST = HERE / "request-startup.json"
BENCH = HERE.parent / "driver_dc.spice"
STARTUP = HERE.parent / "startup.spice"


class StartupRequestTest(unittest.TestCase):
    def test_committed_request_is_current(self):
        self.assertEqual(gen_startup.request_text(), REQUEST.read_text())

    def test_rows_cross_and_are_unique(self):
        rows = gen_startup.sequences()
        expected = (len(gen_startup.RAMP_TIMES) * len(gen_startup.ORDERS)
                    * len(gen_startup.ENABLES) * len(gen_startup.REFERENCES))
        self.assertEqual(len(rows), expected)
        self.assertEqual(len({name for name, _ in rows}), expected)
        self.assertEqual(len({json.dumps(row, sort_keys=True) for _, row in rows}), expected)
        params = gen_startup.request()["corners"]["params"]
        self.assertEqual(sorted(params), sorted(gen_startup.PARAM_NAMES))
        self.assertEqual({len(values) for values in params.values()}, {expected})

    def test_label_round_trips_every_row(self):
        for name, row in gen_startup.sequences():
            self.assertEqual(gen_startup.label(row), name)

    def test_every_grading_row_is_graded_at_the_production_limits(self):
        items = {item["name"]: item for item in gen_startup.measurements()}
        production = json.loads((HERE.parent / "request.json").read_text())
        limits = {m["name"]: m["limits"] for m in production["measurements"] if "limits" in m}
        self.assertEqual(items["v_od_1"]["limits"], limits["v_od_1"])
        self.assertEqual(items["v_os_1"]["limits"], limits["v_os_1"])
        self.assertEqual(items["v_os_reg_1"]["limits"], limits["v_os_reg_1"])
        self.assertEqual(items["settled"]["limits"], {"max": gen_startup.SETTLED_LIMIT_V})
        self.assertEqual(items["v_os_reg_0"]["limits"], limits["v_os_reg_0"])

    def test_check_mode_detects_a_stale_request(self):
        with tempfile.TemporaryDirectory() as scratch:
            path = Path(scratch) / "request.json"
            path.write_text(gen_startup.request_text() + "\n")
            self.assertEqual(gen_startup.main(["--check", str(path)]), 1)
            self.assertEqual(gen_startup.main([str(path)]), 0)
            self.assertEqual(gen_startup.main(["--check", str(path)]), 0)


class StartupDeckTest(unittest.TestCase):
    DUT = ("xdrv", "rl", "vpc", "xpad")

    def test_instances_loads_and_pad_cells_are_the_production_ones(self):
        def cards(text):
            picked = []
            for line in text.lower().splitlines():
                tokens = line.split()
                if tokens and tokens[0].startswith(self.DUT):
                    picked.append(["vccd" if token == "en" else token for token in tokens])
            return picked
        self.assertEqual(cards(STARTUP.read_text()), cards(BENCH.read_text()))

    def test_every_parameter_the_request_sweeps_is_declared(self):
        declared = next(line for line in STARTUP.read_text().splitlines()
                        if line.startswith(".param "))
        for name in gen_startup.request()["corners"]["params"]:
            self.assertIn(f"{name}=", declared)


class ProbeTest(unittest.TestCase):
    def test_failed_hold_reports_the_engine_log_without_publishing_a_result(self):
        cases = [
            (1, "simulation aborted\n", "ngspice exit 1"),
            (0, "Error: timestep too small\n", "Error: timestep too small"),
            (0, "ngspice done\n", "hold.dat"),
        ]
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            library = root / run_probes.LIB
            library.parent.mkdir(parents=True)
            library.touch()
            results = root / "results"
            args = ["--pdk-root", str(root), "--out", str(results), "hold"]
            for status, output, reason in cases:
                with self.subTest(status=status, output=output):
                    proc = subprocess.CompletedProcess(["ngspice"], status, stdout=output)
                    stderr = StringIO()
                    with patch.object(subprocess, "run", return_value=proc), redirect_stderr(stderr):
                        rc = run_probes.main(args)
                    self.assertEqual(rc, 1)
                    self.assertIn(reason, stderr.getvalue())
                    self.assertIn(output.strip(), stderr.getvalue())
                    self.assertFalse((results / "hold.json").exists())

    def test_bench_text_rewrites_includes_and_supplies(self):
        rendered = run_probes.bench_text(run_probes.CORNER)
        self.assertNotIn(".include ../../design", rendered)
        self.assertIn(".include " + str(run_probes.REPO_ROOT / "design/driver/driver.spice"), rendered)
        self.assertIn("VVCCD vccd 0 DC 1.62", rendered)
        self.assertIn("VVDDIO vddio 0 DC 2.97", rendered)
        self.assertIn("VVCCD  vccd  0 DC 1.8", run_probes.bench_text())

    def test_parse_reads_prints_operands_and_narration(self):
        output = "\n".join([
            "Warning: sky130_fd_pr__diode_pw2nd_11v0: IKR too small - model effect disabled!",
            "Note: Starting dynamic gmin stepping",
            "Warning: Dynamic gmin stepping failed",
            "v(outp1) = 1.415106e+00",
            "@m.x1.xmps.msky130_fd_pr__pfet_g5v0d10v5[id] = 3.323273e-03",
            "@m.x1.xmps.msky130_fd_pr__pfet_g5v0d10v5[ibs] = 3.392212e-17",
        ])
        parsed = run_probes.parse(output)
        self.assertEqual(parsed["nodes"], {"v(outp1)": 1.415106})
        self.assertEqual(parsed["solver_narration"], ["Starting dynamic gmin stepping",
                                                      "Dynamic gmin stepping failed"])
        device = parsed["devices"]["m.x1.xmps.msky130_fd_pr__pfet_g5v0d10v5"]
        self.assertEqual(device, {"id": 3.323273e-03, "ibs": 3.392212e-17})

    def test_reduce_waveform_samples_spread_and_maxima(self):
        with tempfile.TemporaryDirectory() as scratch:
            path = Path(scratch) / "hold.dat"
            times = [0.0, 1e-5, 90e-3, 100e-3]
            rows = ["time " + " ".join(run_probes.WAVEFORM_COLUMNS)]
            for t, outp in zip(times, [1.0, 1.1, 1.4, 1.42]):
                rows.append(" ".join([f"{t:g}", f"{outp}", "1.0", "1.2", "1.0", "2.0", "1.0", "2.0", "2.3", "-1e-3"]))
            path.write_text("\n".join(rows) + "\n")
            reduced = run_probes.reduce_waveform(path)
        self.assertEqual(reduced["rows"], 4)
        self.assertEqual(reduced["t_end"], 100e-3)
        self.assertAlmostEqual(reduced["samples"]["1e-05"]["v_od_1"], 0.1)
        self.assertAlmostEqual(reduced["samples"]["0.1"]["v_od_1"], 0.42)
        self.assertAlmostEqual(reduced["spread"]["v_od_1"], 0.02)
        self.assertAlmostEqual(reduced["max"]["i_vddio"], 1e-3)

    def test_solver_point_template_replicates_the_klt_alter_flow(self):
        template = (HERE / run_probes.TEMPLATES["solver-point"]).read_text()
        self.assertLess(template.index("alter VVCCD=1.62"), template.index("\nop\n"))
        self.assertIn("alter VVDDIO=2.97", template)
        expected = (HERE / run_probes.TEMPLATES["expected-point"]).read_text()
        self.assertNotIn("alter", expected.split(".control", 1)[1])


if __name__ == "__main__":
    unittest.main()
