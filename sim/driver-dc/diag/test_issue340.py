#!/usr/bin/env python3
"""Unit tests for gen_startup.py and run_probes.py (issue #340)."""

from contextlib import redirect_stderr, redirect_stdout
import gzip
from io import StringIO
import json
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest
from unittest.mock import patch

import gen_startup
import run_probes
import summarize_340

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

    def test_rail_currents_are_reported_in_amperes(self):
        items = {item["name"]: item for item in gen_startup.measurements()}
        for name in ("i_vddio", "i_vccd", "i_vddio_max"):
            self.assertEqual(items[name]["unit"], "A")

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
                    picked.append(tokens)
            return picked

        expected = cards(BENCH.read_text())
        for card in expected:
            if card[0].startswith("xdrv"):
                # EN is the ninth port, after the eight main and emphasis gates.
                self.assertEqual(card[9], "vccd")
                card[9] = "en"
        self.assertEqual(cards(STARTUP.read_text()), expected)

    def test_every_parameter_the_request_sweeps_is_declared(self):
        declared = next(line for line in STARTUP.read_text().splitlines()
                        if line.startswith(".param "))
        for name in gen_startup.request()["corners"]["params"]:
            self.assertIn(f"{name}=", declared)


@unittest.skipUnless(shutil.which("ngspice"), "requires ngspice")
class StartupSourceTest(unittest.TestCase):
    def measure(self, t_ref, analysis, measurements):
        # Exercise the actual sources without the PDK. Each instance draws
        # from each rail through 1 kOhm. The IREF shunts convert A to V.
        prefixes = ("VV", "VAM_", "Bvccd", "Bvddio", "Ben", "Bvcmref", "Biref")
        sources = "\n".join(line for line in STARTUP.read_text().splitlines()
                            if line.startswith(prefixes))
        sources = sources.replace("DC 1.8", "DC 1.62").replace("DC 3.3", "DC 2.97")
        deck = f"""Issue #340 start-up source check
.param tr=100u t_io=0 t_cd=0 t_en=200u t_ref={t_ref}
{sources}
Rcd1 vccd 0 1k
Rcd0 vccd 0 1k
Rio1 vddio 0 1k
Rio0 vddio 0 1k
Rref1 iref1 0 1k
Rref0 iref0 0 1k
.tran {analysis}
{measurements}
.end
"""
        proc = subprocess.run(["ngspice", "-b"], input=deck, text=True,
                              stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        self.assertEqual(proc.returncode, 0, proc.stdout)
        # ngspice appends "at= ..." to the peak measurement.
        readings = "\n".join(line.partition(" at=")[0] for line in proc.stdout.splitlines())
        return run_probes.parse(readings)["nodes"]

    def test_delivered_currents_and_peak(self):
        request = json.loads(REQUEST.read_text())
        cards = [item["spice"] for item in request["measurements"] if item["name"].startswith("i_v")]
        values = self.measure("0", request["analysis"]["args"], "\n".join(cards))
        self.assertAlmostEqual(values["i_vccd"], 3.24e-3)
        self.assertAlmostEqual(values["i_vddio"], 5.94e-3)
        self.assertAlmostEqual(values["i_vddio_max"], 5.94e-3)

    def test_references_are_off_at_initial_solve_and_full_after_switching(self):
        for t_ref, before, after in [("0", "0", "1u"), ("100u", "99u", "101u")]:
            with self.subTest(t_ref=t_ref):
                cards = f""".meas tran ref_start find v(vcmref) at=0
.meas tran i1_start find v(iref1) at=0
.meas tran i0_start find v(iref0) at=0
.meas tran ref_before find v(vcmref) at={before}
.meas tran i1_before find v(iref1) at={before}
.meas tran i0_before find v(iref0) at={before}
.meas tran ref_after find v(vcmref) at={after}
.meas tran i1_after find v(iref1) at={after}
.meas tran i0_after find v(iref0) at={after}
"""
                values = self.measure(t_ref, "1u 110u 0 0.25u", cards)
                for name in ("ref", "i1", "i0"):
                    self.assertEqual(values[f"{name}_start"], 0)
                    self.assertEqual(values[f"{name}_before"], 0)
                self.assertAlmostEqual(values["ref_after"], 1.25)
                self.assertAlmostEqual(values["i1_after"] / 1000, 54.3e-6)
                self.assertAlmostEqual(values["i0_after"] / 1000, 54.3e-6)


class ProbeTest(unittest.TestCase):
    def test_failed_hold_reports_the_engine_log_without_publishing_a_result(self):
        cases = [
            (1, "simulation aborted\n", "ngspice exit 1", None),
            (0, "Error: timestep too small\n", "Error: timestep too small", None),
            (0, "ngspice done\n", "hold.dat", None),
            (0, "tran simulation(s) aborted\n", "ended at 0.085 s", 0.085),
            (0, "ngspice done\n", "no samples", 0),
        ]
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            library = root / run_probes.LIB
            library.parent.mkdir(parents=True)
            library.touch()
            results = root / "results"
            args = ["--pdk-root", str(root), "--out", str(results), "hold"]
            for status, output, reason, stop in cases:
                with self.subTest(status=status, output=output):
                    def engine(args, cwd, **kwargs):
                        if stop is not None:
                            rows = ["time " + " ".join(run_probes.WAVEFORM_COLUMNS)]
                            if stop:
                                zeros = " 0" * len(run_probes.WAVEFORM_COLUMNS)
                                rows.extend(f"{t}{zeros}" for t in (0, 0.08, stop))
                            (cwd / run_probes.WAVEFORM).write_text("\n".join(rows))
                        return subprocess.CompletedProcess(args, status, stdout=output)

                    stderr = StringIO()
                    with patch.object(subprocess, "run", side_effect=engine), redirect_stderr(stderr):
                        rc = run_probes.main(args)
                    self.assertEqual(rc, 1)
                    self.assertIn(reason, stderr.getvalue())
                    self.assertIn(output.strip(), stderr.getvalue())
                    self.assertFalse((results / "hold.json").exists())
                    self.assertFalse((results / "hold.out").exists())

    def test_missing_readings_fail_the_operating_point_without_publishing(self):
        device = run_probes.DEVICES[0]
        warning = "Warning: vector v(xdrv1.vcms) is not available or has zero length."
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            library = root / run_probes.LIB
            library.parent.mkdir(parents=True)
            library.touch()
            results = root / "results"
            for name in ("solver-point", "expected-point"):
                deck = run_probes.render((HERE / run_probes.TEMPLATES[name]).read_text(),
                                         library, "")
                vectors = [vector for line in deck.splitlines() if line.startswith("print ")
                           for vector in line.split()[1:]]
                for dropped in (None, "v(xdrv1.vcms)", f"@{device}[vth]"):
                    with self.subTest(name=name, dropped=dropped):
                        output = "\n".join(f"{v} = 1.0e+00" for v in vectors if v != dropped)
                        if dropped:
                            output = f"{warning}\n{output}"

                        def engine(args, cwd, **kwargs):
                            return subprocess.CompletedProcess(args, 0, stdout=output)

                        out = results / f"{name}-{dropped is None}"
                        stderr = StringIO()
                        with patch.object(subprocess, "run", side_effect=engine), \
                                redirect_stderr(stderr):
                            rc = run_probes.main(["--pdk-root", str(root), "--out", str(out), name])
                        if dropped is None:
                            self.assertEqual(rc, 0, stderr.getvalue())
                            self.assertTrue((out / f"{name}.json").exists())
                            continue
                        self.assertEqual(rc, 1)
                        self.assertIn(f"missing, first {dropped}", stderr.getvalue())
                        self.assertIn(warning, stderr.getvalue())
                        self.assertFalse((out / f"{name}.json").exists())
                        self.assertFalse((out / f"{name}.out").exists())

    def test_relative_pdk_root_is_rendered_absolute(self):
        with tempfile.TemporaryDirectory(dir=".") as directory:
            root = Path(directory).resolve()
            library = root / run_probes.LIB
            library.parent.mkdir(parents=True)
            library.touch()
            decks = []

            def engine(args, cwd, **kwargs):
                decks.append((cwd / args[-1]).read_text())
                return subprocess.CompletedProcess(args, 1, stdout="stop\n")

            with patch.object(subprocess, "run", side_effect=engine), redirect_stderr(StringIO()):
                run_probes.main(["--pdk-root", root.name, "hold"])
            self.assertIn(f".lib {library} ss", decks[0])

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


def measurement(name, value, status="pass", margin=0.1):
    return {"name": name, "value": value, "unit": "V", "status": status, "margin": margin}


class SummarizeTest(unittest.TestCase):
    def test_startup_rows_follow_the_sequence_table_and_keep_a_non_pass_status(self):
        def corner(index, status, v_od):
            _, params = gen_startup.sequences()[index]
            return {"params": params, "status": status, "runtime_s": 30.0, "measurements": [
                measurement("v_od_1", v_od), measurement("v_od_0", v_od), measurement("v_os_1", 1.2488),
                measurement("v_os_0", 1.2488), measurement("i_vddio", 6.8e-3, margin=None),
                measurement("xmpw", 2.97, margin=None), measurement("settled", 2e-8),
                measurement("v_od_1_max", 0.74, margin=None), measurement("v_os_1_max", 2.95, margin=None),
                measurement("i_vddio_max", 15e-3, margin=None)]}

        rows = summarize_340.startup_rows([corner(27, "inconclusive", 0.3318), corner(12, "pass", 0.3319)])
        self.assertEqual([row[0] for row in rows], ["together/1ms/en-tracks-vccd/refs-at-t0",
                                                    "together/10ms/en-after-both-rails/refs-after-both-rails"])
        self.assertEqual(rows[0][1], "pass")
        self.assertEqual(rows[0][2], "331.9 / 331.9")
        self.assertEqual(rows[0][4], "6.800")
        self.assertEqual(rows[0][5], "2.9700")
        self.assertEqual(rows[1][1], "inconclusive")
        self.assertEqual(rows[1][2], "331.8 / 331.8")
        self.assertEqual(rows[1][6:11], ("20.00", "740.0", "2.950", "15.00", "30.0"))

    def test_strict_tally_separates_within_limits_from_a_pass_and_skips_observers(self):
        def corner(status, v_od, v_od_status="pass"):
            return {"corner_id": f"{status}/{v_od}", "status": status, "diagnostics": [
                {"code": "nonconvergence"}, {"code": "inconclusive"}, {"code": "dc_homotopy_recovery"}],
                "measurements": [measurement("v_od_1", v_od, v_od_status), measurement("v_os_1", 1.2488),
                                 measurement("v_os_reg_1", 1.2488), measurement("xmpw", 2.97, margin=None),
                                 measurement("ivddio", -6.8e-3, margin=None)]}

        corners = [corner("pass", 0.35), corner("inconclusive", 0.3318), corner("error", 0.9, "fail")]
        tally = summarize_340.strict_summary(corners)
        self.assertEqual(tally, {"v_od_1": {"pass": 1, "in limits, not a pass": 1, "fail": 1},
                                 "v_os_1": {"pass": 1, "in limits, not a pass": 2, "fail": 0},
                                 "v_os_reg_1": {"pass": 1, "in limits, not a pass": 2, "fail": 0}})
        units = summarize_340.strict_units(corners)
        self.assertEqual([unit[0] for unit in units], ["inconclusive/0.3318", "error/0.9"])
        self.assertEqual(units[0][2], "nonconvergence, inconclusive, dc_homotopy_recovery")
        self.assertEqual(units[0][3], "331.8000")
        self.assertEqual(units[0][-1], "6.800")

    def test_load_reads_plain_and_gzipped_reports_and_concatenates(self):
        with tempfile.TemporaryDirectory() as scratch:
            paths = []
            units = [{"corner_id": f"u{i}"} for i in range(3)]
            for name, contents in (("a.json", {"corners": units[:1]}), ("b.json.gz", {"corners": units[1:]})):
                path = Path(scratch) / name
                opener = gzip.open if name.endswith(".gz") else open
                with opener(path, "wt", encoding="utf-8") as handle:
                    json.dump(contents, handle)
                paths.append(path)
            self.assertEqual(summarize_340.load(paths), units)
            with self.assertRaisesRegex(ValueError, "repeated corner_id 'u0'"):
                summarize_340.load(paths + paths[:1])

    def test_markdown_has_a_header_and_a_rule_per_column(self):
        text = summarize_340.markdown(("A", "B", "C"), [(1, 2, 3), ("x", "y", "—")])
        self.assertEqual(text.splitlines()[:2], ["| A | B | C |", "|---|---|---|"])
        self.assertEqual(text.splitlines()[3], "| x | y | — |")

    def test_strict_main_prints_the_unit_counts_before_the_table(self):
        corners = [{"corner_id": "u1", "status": "pass", "diagnostics": [], "measurements": [measurement("v_od_1", 0.35)]},
                   {"corner_id": "u2", "status": "inconclusive", "diagnostics": [{"code": "nonconvergence"}],
                    "measurements": [measurement("v_od_1", 0.3318)]}]
        with tempfile.TemporaryDirectory() as scratch:
            path = Path(scratch) / "report.json"
            path.write_text(json.dumps({"corners": corners}))
            stdout = StringIO()
            with redirect_stdout(stdout):
                self.assertEqual(summarize_340.main(["strict", str(path)]), 0)
        lines = stdout.getvalue().splitlines()
        self.assertEqual(lines[0], "2 units: pass 1, inconclusive 1")
        self.assertEqual(lines[1], "- v_od_1: pass 1, in limits, not a pass 1")
        self.assertEqual(lines[-1], "| u2 | inconclusive | nonconvergence | 331.8000 | — | — | — | — | — | — | — |")


if __name__ == "__main__":
    unittest.main()
