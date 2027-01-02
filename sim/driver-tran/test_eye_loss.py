"""Regression cases for the paired eye-height probe (issue #343)."""

import gzip
import json
import os
import shutil
from pathlib import Path
import tempfile
import unittest
from unittest import mock

import eye_loss

HERE = Path(__file__).resolve().parent
RESULTS = HERE / "results/issue-343"
UI = eye_loss.UI


def klt_wave(path, vectors, points):
    """Write a klt-format waveform JSON: time first, then `vectors`."""
    names = [{"index": n, "name": v, "type": "time" if n == 0 else "voltage"}
             for n, v in enumerate(["time", *vectors])]
    with open(path, "w") as stream:
        json.dump({"plotname": "Transient Analysis", "variables": names,
                   "points": points}, stream)
    return eye_loss.Wave(path)


def bits_with(ones):
    bits = [0] * 256
    for i in ones:
        bits[i] = 1
    return bits


class SyntheticWaveTests(unittest.TestCase):
    """Measured bits 128 and 130 are ones; every other bit is a zero. Each
    bit's level arrives as a 0.001 UI ramp ending 0.450 UI after launch, so a
    rising crossing folds to 0.449 + 0.001 x 0.25/0.55 UI and a falling one to
    0.449 + 0.001 x 0.30/0.55 UI."""

    def setUp(self):
        self.bits = bits_with([128, 130])
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        t, padp, padn = [0.0], [0.0], [0.0]
        for i in range(125, 255):
            level = 0.3 if self.bits[i] else -0.25
            launch = (i + 1) * UI
            for f, v in ((0.449, None), (0.450, level)):
                t.append(launch + f * UI)
                padp.append(v if v is not None else padp[-1])
                padn.append(0.0)
        rows = [[t[k], padp[k], padn[k]] for k in range(len(t))]
        self.wave = klt_wave(os.path.join(self.tmp.name, "w.json"),
                             ["v(padp)", "v(padn)"], rows)

    def test_crossings_fold_into_one_ui_and_the_centre_is_their_midpoint(self):
        times, first, last = eye_loss.zero_crossings(self.wave)
        self.assertEqual(len(times), 4)
        self.assertAlmostEqual(first, 0.449 + 0.001 * 0.25 / 0.55, places=9)
        self.assertAlmostEqual(last, 0.449 + 0.001 * 0.30 / 0.55, places=9)
        self.assertAlmostEqual(eye_loss.centre_phase(first, last),
                               (1 + first + last) * UI / 2, places=20)

    def test_eye_height_is_the_worst_one_minus_the_worst_zero(self):
        height = eye_loss.eye_height(self.wave, self.bits, 0.95 * UI)
        self.assertAlmostEqual(height["height_v"], 0.55, places=6)
        self.assertEqual(height["low_one"]["bit"], 128)
        self.assertEqual(height["high_zero"]["bit"], 127)
        self.assertEqual(height["low_one"]["value_v"], 0.3)
        self.assertEqual(height["high_zero"]["value_v"], -0.25)

    def test_spread_splits_by_bit_value_and_history_brackets_the_bit(self):
        samples = eye_loss.bit_sample(self.wave, 0.6 * UI, "v(padp)")
        got = eye_loss.spread(samples, self.bits)
        self.assertEqual(got["ones"]["spread"], 0.0)
        self.assertEqual(got["zeros"]["min"], -0.25)
        self.assertEqual(eye_loss.history(self.bits, 128, 6), "000000|1|01")
        self.assertEqual(eye_loss.pearson([1, 2, 3], [3, 2, 1]), -1.0)
        self.assertIsNone(eye_loss.pearson([1, 1, 1], [3, 2, 1]))


class RequestTests(unittest.TestCase):
    def test_trace_request_only_extends_the_saved_vectors(self):
        wave = eye_loss.read_json(HERE / "request-wave-1g.json")
        request = eye_loss.trace_request(wave)
        expected = list(wave["options"]["save_vectors"])
        for vector in eye_loss.TRACE_VECTORS:
            if vector not in expected:
                expected.append(vector)
        self.assertEqual(request["options"]["save_vectors"], expected)
        stripped = json.loads(json.dumps(request))
        stripped["options"]["save_vectors"] = wave["options"]["save_vectors"]
        self.assertEqual(stripped, wave)
        self.assertEqual(eye_loss.trace_request(request), request)

    def test_current_probe_deck_names_the_wrapped_devices_and_runs_twice(self):
        bench = Path("relative output/base/sim/driver-tran")
        pdk = Path("relative pdk")
        deck = eye_loss.current_probe_deck(pdk, bench)
        self.assertIn("set wnflag=1", deck)
        self.assertEqual(deck.count("\ntran 2.000000e-12"), 2)
        self.assertLess(deck.index("\ntran"), deck.index("\nsave"))
        self.assertLess(deck.index("\nsave"), deck.index("\nwrite"))
        self.assertIn("@m.xtx.xdrv.xsl_main.xmps.msky130_fd_pr__pfet_g5v0d10v5[id]", deck)
        self.assertIn("@m.xtx.xdrv.xmns".replace("xdrv.xmns", "xdrv.xsl_main.xmns")
                      + ".msky130_fd_pr__nfet_g5v0d10v5[id]", deck)
        self.assertNotIn(" @xtx.", deck)
        self.assertIn(f'.include "{bench.resolve()}/driver_tran_1g.spice"', deck)
        self.assertIn(f'.lib "{pdk.resolve()}/sky130A/libs.tech/ngspice/sky130.lib.spice" tt', deck)
        self.assertIn("\nwrite waveform.raw\n", deck)

    def test_ascii_rawfile_reader_handles_the_index_line_layout(self):
        raw = ("Title: t\nPlotname: Transient Analysis\nNo. Variables: 3\nNo. Points: 2\n"
               "Variables:\n\t0\ttime\ttime\n\t1\tv(a)\tvoltage\n\t2\ti(@rl[i])\tcurrent\n"
               "Values:\n\t0\t0.0\n\t1.5\n\t-2.0\n\t1\t1e-09\n\t2.5\n\t-3.0\n")
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "w.raw"
            path.write_text(raw)
            wave = eye_loss.Wave(path)
        self.assertEqual(wave.names, ["time", "v(a)", "i(@rl[i])"])
        self.assertEqual(wave.t, [0.0, 1e-09])
        self.assertEqual(wave.col("v(a)"), [1.5, 2.5])
        self.assertEqual(wave.col("@rl[i]"), [-2.0, -3.0])
        self.assertEqual(wave.at("v(a)", 0.5e-9), 2.0)
        self.assertEqual(wave.at("v(a)", 0.0), 1.5)
        self.assertEqual(wave.at("v(a)", 1e-9), 2.5)
        for t in (-1e-9, 2e-9):
            with self.assertRaisesRegex(ValueError, "outside the capture"):
                wave.at("v(a)", t)


class CaptureValidationTests(unittest.TestCase):
    def setUp(self):
        scratch = tempfile.TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        self.root = Path(scratch.name)
        self.output = self.root / "analysis.json"
        # A single measured one, with markers at the two ends of the histories.
        self.bits = bits_with([121, 127, 255])

    def bench(self, leg):
        return self.root / leg / "sim/driver-tran"

    def trace(self, leg, start, stop):
        bench = self.bench(leg)
        nom = bench / "out-nom"
        nom.mkdir(parents=True)
        (bench / "stim_meta_1g.json").write_text(json.dumps({"bits": self.bits}))
        shutil.copyfile(RESULTS / f"report-{leg}-1g.json.gz", nom / "report.json.gz")
        trace = bench / "out-trace/tt"
        trace.mkdir(parents=True)
        vectors = ["v(padp)", "v(padn)", *eye_loss.TRACE_VECTORS]
        shutil.copyfile(RESULTS / f"report-{leg}-1g.json.gz", trace.parent / "report.json.gz")
        # Include a zero crossing inside the window for the complete-capture case.
        points = [[t, v, *([0.0] * (len(vectors) - 1))]
                  for t, v in ((start, -0.1), (150 * UI, 0.1), (stop, -0.1))]
        klt_wave(trace / "waveform.raw.json", vectors, points)
        return [point[:3] for point in points]

    def current(self, leg, pad_samples=((0, 1.0, 1.0), (256 * UI, 1.0, 1.0))):
        # Only the main steering drain currents and the load elements enter
        # the pad sums. Both pads have nonzero branches with distinct signs.
        values = {}
        for name, model, ma in (("xmps", eye_loss.P5, 4), ("xmns", eye_loss.N5, 5),
                                ("xmspa", eye_loss.P1, 4), ("xmsna", eye_loss.N1, 1),
                                ("xmspb", eye_loss.P1, 2), ("xmsnb", eye_loss.N1, 3)):
            values[f"@m.{eye_loss.SLICE}{name}.m{model}[id]"] = ma * 1e-3
        values.update({"@rl[i]": 2e-3, "@clp[i]": -0.25e-3, "@cln[i]": 0.75e-3})
        for node in ["padp", "padn", "xtx.xdrv.pgm", "xtx.xdrv.ngm",
                     "xtx.xdrv.xsl_main.top", "xtx.xdrv.xsl_main.bot"]:
            values[f"v({node})"] = 1.0
        path = self.bench(leg) / "out-current/waveform.raw"
        path.parent.mkdir(parents=True)
        with path.open("w") as stream:
            stream.write("Variables:\n0 time time\n")
            for i, name in enumerate(values, 1):
                stream.write(f"{i} {name} {'voltage' if name.startswith('v(') else 'current'}\n")
            stream.write("Values:\n")
            for i, (t, padp, padn) in enumerate(pad_samples):
                values.update({"v(padp)": padp, "v(padn)": padn})
                stream.write(f"{i} {t}\n")
                stream.writelines(f"{v}\n" for v in values.values())

    def test_balance_uses_the_main_steering_and_load_terms_at_each_pad(self):
        self.current("base")
        result = eye_loss.current_analysis(self.root, "base", self.bits, 0.96 * UI)
        for row in result["per_bit"]:
            self.assertAlmostEqual(row["partial_balance_p_a"], 1.25e-3)
            self.assertAlmostEqual(row["partial_balance_n_a"], 0.25e-3)

    def test_truncated_trace_cannot_replace_evidence(self):
        for leg in eye_loss.LEGS:
            self.trace(leg, 0, 230 * UI)
        self.output.write_text("prior evidence")
        with self.assertRaisesRegex(ValueError, "capture must span"):
            eye_loss.main(["analyse", str(self.root), str(self.output)])
        self.assertEqual(self.output.read_text(), "prior evidence")

    def test_missing_requested_current_capture_cannot_write_evidence(self):
        self.current("base", self.trace("base", 128 * UI, 255 * UI))
        self.trace("resized", 128 * UI, 255 * UI)
        with self.assertRaisesRegex(ValueError, "resized: missing requested current capture"):
            eye_loss.main(["analyse", str(self.root), str(self.output), "--current-probe"])
        self.assertFalse(self.output.exists())

    def test_disagreeing_pad_voltages_cannot_replace_evidence(self):
        for signal, shifts in (("differential", (0.001, -0.001)),
                               ("common-mode", (0.001, 0.001))):
            with self.subTest(signal=signal), tempfile.TemporaryDirectory() as tmp:
                self.root = Path(tmp)
                self.output = self.root / "analysis.json"
                self.output.write_text("prior evidence")
                for leg in eye_loss.LEGS:
                    samples = self.trace(leg, 128 * UI, 255 * UI)
                    if leg == "resized":
                        samples = [(t, p + shifts[0], n + shifts[1]) for t, p, n in samples]
                    self.current(leg, samples)
                with self.assertRaisesRegex(ValueError, f"resized bit 127:.*{signal}"):
                    eye_loss.main(["analyse", str(self.root), str(self.output), "--current-probe"])
                self.assertEqual(self.output.read_text(), "prior evidence")

    def test_pad_voltages_within_tolerance_allow_combined_evidence(self):
        for leg in eye_loss.LEGS:
            samples = self.trace(leg, 128 * UI, 255 * UI)
            self.current(leg, [(t, p + 2e-6, n) for t, p, n in samples])
        eye_loss.main(["analyse", str(self.root), str(self.output), "--current-probe"])
        result = eye_loss.read_json(self.output)
        for leg in eye_loss.LEGS:
            self.assertEqual(len(result["current_probe"][leg]["per_bit"]), 127)

    def test_saved_bits_drive_eye_grouping_histories_and_current_selection(self):
        for leg in eye_loss.LEGS:
            self.current(leg, self.trace(leg, 128 * UI, 255 * UI))
        eye_loss.main(["analyse", str(self.root), str(self.output), "--current-probe"])
        result = eye_loss.read_json(self.output)
        for leg in eye_loss.LEGS:
            trace = result["legs"][leg]
            for phase in ("fixed", "centred"):
                self.assertEqual(trace[phase]["from_waveform"]["low_one"]["bit"], 127)
            currents = result["current_probe"][leg]["per_bit"]
            for rows in (trace["per_bit"], currents):
                self.assertEqual(len(rows), 127)
                self.assertEqual([r["value"] for r in rows], self.bits[127:254])
                self.assertEqual(rows[0]["history"], "100000|1|00")
                self.assertEqual(rows[-1]["history"], "000000|0|01")
            self.assertEqual(currents[0]["on_p_a"], 4e-3)
            self.assertEqual(currents[1]["on_p_a"], 2e-3)

    def test_invalid_stimulus_cannot_replace_evidence(self):
        for leg in eye_loss.LEGS:
            self.trace(leg, 128 * UI, 255 * UI)
        self.output.write_text("prior evidence")
        path = self.bench("resized") / "stim_meta_1g.json"
        path.unlink()
        for case, meta, problem in (
            ("missing file", None, "missing stimulus"),
            ("missing bits", {}, "binary"),
            ("string", {"bits": "01" * 128}, "binary"),
            ("boolean", {"bits": self.bits[:-1] + [True]}, "binary"),
            ("nonbinary", {"bits": self.bits[:-1] + [2]}, "binary"),
            ("short history", {"bits": self.bits[:-1]}, "history"),
            ("no measured one", {"bits": bits_with([121, 255])}, "both"),
            ("different history", {"bits": self.bits[:-1] + [0]}, "differ"),
        ):
            with self.subTest(case=case):
                if meta is not None:
                    path.write_text(json.dumps(meta))
                with self.assertRaisesRegex(ValueError, problem):
                    eye_loss.main(["analyse", str(self.root), str(self.output)])
                self.assertEqual(self.output.read_text(), "prior evidence")

    def test_late_start_in_current_capture_is_rejected(self):
        path = self.bench("resized") / "out-current/waveform.raw"
        path.parent.mkdir(parents=True)
        path.write_text("Variables:\n0 time time\nValues:\n0 1.285e-7\n1 2.55e-7\n")
        with self.assertRaisesRegex(ValueError, "capture must span"):
            eye_loss.current_analysis(self.root, "resized", self.bits, 0.96 * UI)

    def test_prepare_refuses_a_directory_holding_an_earlier_comparison(self):
        self.current("base")
        raw = self.bench("base") / "out-current/waveform.raw"
        before = raw.read_bytes()
        with self.assertRaisesRegex(ValueError, "not empty"):
            eye_loss.main(["prepare", "--out", str(self.root)])
        self.assertEqual(raw.read_bytes(), before)
        self.assertFalse((self.root / "manifest.json").exists())

    def test_run_refuses_artifacts_of_an_earlier_run(self):
        self.current("resized")
        with self.assertRaisesRegex(ValueError, "earlier run"):
            eye_loss.main(["run", str(self.root)])

    def run_with_fake_engine(self, engine_exit, step_status, *prepare_args):
        """Prepare a pair, then run with a stand-in klt that exits 4 per job."""
        with mock.patch.object(eye_loss.subprocess, "check_output", return_value=b"* test netlist\n"):
            eye_loss.main(["prepare", "--out", str(self.root), *prepare_args])
        report = {"corners": [{"engine_exit_code": engine_exit,
                               "steps": [{"name": "seq", "status": step_status}]}]}

        def launch(cmd, cwd, log, *, env=None):
            out = Path(cwd) / cmd[cmd.index("--report-out") + 1]
            with gzip.open(out, "wt") as stream:
                json.dump(report, stream)
            return mock.Mock(wait=mock.Mock(return_value=4))

        with mock.patch.object(eye_loss, "_launch", side_effect=launch) as launched:
            status = eye_loss.main(["run", str(self.root)])
        return status, launched.call_args_list

    def test_run_fails_when_the_engine_cannot_solve_the_circuit(self):
        status, _ = self.run_with_fake_engine(1, "error")
        self.assertEqual(status, 1)

    def test_run_accepts_unmeasurable_cards_on_a_solved_circuit(self):
        status, _ = self.run_with_fake_engine(0, "ok")
        self.assertEqual(status, 0)

    def test_explicit_pdk_overrides_ambient_root_for_both_legs_and_job_types(self):
        with tempfile.TemporaryDirectory() as tmp:
            selected = Path(tmp).resolve() / "selected pdk"
            ambient = Path(tmp) / "ambient"
            library = Path("sky130A/libs.tech/ngspice/sky130.lib.spice")
            for root in (selected, ambient):
                (root / library).parent.mkdir(parents=True)
                (root / library).write_text(f"* {root.name} models\n")
            with mock.patch.dict(os.environ, {"PDK_ROOT": str(ambient)}):
                status, launches = self.run_with_fake_engine(
                    0, "ok", "--pdk-root", os.path.relpath(selected))
            self.assertEqual(status, 0)
            self.assertEqual(len(launches), 4)
            for launch in launches:
                cmd, cwd, _ = launch.args
                # Without an explicit root klt would find the ambient library.
                root = cmd[cmd.index("--pdk-root") + 1] if "--pdk-root" in cmd else ambient
                self.assertEqual((cwd / root / library).read_text(), "* selected pdk models\n")
            for leg in eye_loss.LEGS:
                deck = (self.bench(leg) / "probe-current.cir").read_text()
                self.assertIn(f'.lib "{selected / library}" tt', deck.splitlines())

    def test_current_probe_and_klt_share_the_overridden_ngspice(self):
        paired = self.root / "paired"
        ambient = self.root / "ngspice"
        selected = self.root / "ngspice-selected"
        for binary in (ambient, selected):
            binary.touch(mode=0o755)
        with mock.patch.object(eye_loss.subprocess, "check_output", return_value=b"* test netlist\n"):
            eye_loss.main(["prepare", "--out", str(paired)])

        def launch(cmd, cwd, log, *, env=None):
            if cmd[0] == "klt":
                self.assertEqual((env or os.environ)["KLT_NGSPICE_BINARY"], str(selected))
                report = cwd / cmd[cmd.index("--report-out") + 1]
                with gzip.open(report, "wt") as stream:
                    json.dump({"corners": [{"engine_exit_code": 0, "status": "pass"}]}, stream)
            else:
                self.assertEqual(cmd[0], str(selected))
                (cwd / "waveform.raw").touch()
            return mock.Mock(wait=mock.Mock(return_value=0))

        with mock.patch.dict(os.environ, {"PATH": str(self.root), "KLT_NGSPICE_BINARY": str(selected)}), \
                mock.patch.object(eye_loss, "_launch", side_effect=launch) as launched:
            self.assertEqual(eye_loss.main(["run", str(paired), "--current-probe"]), 0)
            self.assertEqual(launched.call_count, 6)

    def test_current_probe_refuses_a_conflicting_request_engine_before_launch(self):
        selected = self.root / "ngspice"
        selected.touch(mode=0o755)
        paired = self.root / "paired"
        with mock.patch.object(eye_loss.subprocess, "check_output", return_value=b"* test netlist\n"):
            eye_loss.main(["prepare", "--out", str(paired)])
        request = paired / "resized/sim/driver-tran/request-trace-1g.json"
        changed = eye_loss.read_json(request)
        changed["options"]["ngspice_binary"] = "/other/ngspice"
        request.write_text(json.dumps(changed))
        with mock.patch.dict(os.environ, {"PATH": str(self.root), "KLT_NGSPICE_BINARY": ""}), \
                mock.patch.object(eye_loss, "_launch") as launch:
            with self.assertRaisesRegex(ValueError, "options.ngspice_binary conflicts"):
                eye_loss.main(["run", str(paired), "--current-probe"])
            launch.assert_not_called()

    def test_run_requires_a_prepared_pdk_before_launch(self):
        (self.root / "manifest.json").write_text("{}")
        with mock.patch.object(eye_loss, "_launch") as launch:
            with self.assertRaisesRegex(ValueError, "missing absolute PDK root"):
                eye_loss.main(["run", str(self.root)])
            launch.assert_not_called()

    def test_stepless_trace_report_is_judged_by_its_corner_status(self):
        path = self.root / "report.json.gz"
        for status, accepted in (("pass", True), ("error", False)):
            with gzip.open(path, "wt") as stream:
                json.dump({"corners": [{"engine_exit_code": 0, "status": status}]}, stream)
            self.assertEqual(eye_loss.report_problem(path) is None, accepted, status)

    def test_failed_report_cannot_replace_evidence(self):
        for leg in eye_loss.LEGS:
            self.trace(leg, 128 * UI, 255 * UI)
        path = self.bench("base") / "out-trace/report.json.gz"
        with gzip.open(path, "wt") as stream:
            json.dump({"corners": [{"engine_exit_code": 1, "steps": [{"status": "error"}]}]}, stream)
        with self.assertRaisesRegex(ValueError, "simulation failed"):
            eye_loss.main(["analyse", str(self.root), str(self.output)])
        self.assertFalse(self.output.exists())


@unittest.skipUnless((RESULTS / "analysis.json").exists(), "no committed analysis")
class CommittedEvidenceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.result = eye_loss.read_json(RESULTS / "analysis.json")

    def test_each_leg_is_the_recorded_netlist_on_the_production_bench(self):
        for leg, prefix in (("base", "57d2db97"), ("resized", "0a9d14f8")):
            closure = self.result["legs"][leg]["report"]["netlist_closure"]
            self.assertTrue(any(v.startswith(prefix) for v in closure.values()), (leg, closure))
            self.assertTrue(any(v.startswith("b258e87d") for v in closure.values()))
            self.assertTrue(any(v.startswith("88ea06d7") for v in closure.values()))
            report = eye_loss.read_json(RESULTS / f"report-{leg}-1g.json.gz")
            self.assertEqual(report["corners"][0]["process"], "tt")
            self.assertEqual(report["corners"][0]["temperature_c"], 27)
            self.assertEqual(report["corners"][0]["supply_v"], {"VVCCD": 1.8, "VVDDIO": 3.3})
            self.assertEqual(self.result["legs"][leg]["report"]["status"], report["status"])

    def test_fixed_phase_cards_reproduce_the_two_recorded_heights(self):
        paired = self.result["paired"]["fixed"]
        self.assertAlmostEqual(paired["report_height_v"]["base"], 0.5793448, places=7)
        self.assertAlmostEqual(paired["report_height_v"]["resized"], 0.2649571, places=7)
        self.assertAlmostEqual(paired["report_loss_v"], 0.3143877, places=7)
        widths = {leg: self.result["legs"][leg]["fixed"]["m_eye_w_s"]["value"] for leg in ("base", "resized")}
        self.assertAlmostEqual(widths["base"], 9.670253e-10, places=16)
        self.assertAlmostEqual(widths["resized"], 9.532373e-10, places=16)

    def test_recentring_explains_none_of_the_loss(self):
        paired = self.result["paired"]
        self.assertAlmostEqual(paired["centred_minus_fixed_report_loss_v"] * 1e3, 1.8415, places=4)
        self.assertAlmostEqual(paired["centred_minus_fixed_waveform_loss_v"] * 1e3, 1.8695, places=4)
        self.assertGreater(paired["centred"]["loss_v"], 0.30)

    def test_crossings_from_the_capture_match_the_report_cards(self):
        for leg in ("base", "resized"):
            crossings = self.result["legs"][leg]["crossings"]
            self.assertEqual(crossings["count"], 64)
            self.assertAlmostEqual(crossings["first_minus_report"], 0.0, places=7)
            self.assertAlmostEqual(crossings["last_minus_report"], 0.0, places=7)

    def test_the_extra_spread_is_first_in_the_driver_analog_nodes(self):
        def worst(leg, prefix):
            return max(max(s["fixed"]["ones"]["spread"], s["fixed"]["zeros"]["spread"])
                       for s in self.result["legs"][leg]["spreads"] if s["signal"].startswith(prefix))
        digital = ("v(xtx.q)", "v(xtx.g")
        for prefix in digital:
            self.assertLess(worst("resized", prefix), 0.08, prefix)
        self.assertGreater(worst("resized", "v(xtx.xdrv.xsl_main.bot)")
                           - worst("base", "v(xtx.xdrv.xsl_main.bot)"), 0.3)
        self.assertGreater(worst("resized", "v(padp)") - worst("base", "v(padp)"), 0.5)

    def test_partial_pad_balance_uses_only_the_signed_steering_and_load_terms(self):
        for leg in eye_loss.LEGS:
            for row in self.result["current_probe"][leg]["per_bit"]:
                pa, pb = row["on_p_a"], row["off_p_a"]
                na, nb = row["off_n_a"], row["on_n_a"]
                if not row["value"]:
                    pa, pb, na, nb = pb, pa, nb, na
                load = row["load_resistor_a"]
                # The component columns are individually rounded to the nearest nA.
                self.assertAlmostEqual(row["partial_balance_p_a"],
                                       pa - na - load - row["pad_cap_p_a"], delta=2.5e-9)
                self.assertAlmostEqual(row["partial_balance_n_a"],
                                       pb - nb + load - row["pad_cap_n_a"], delta=2.5e-9)

    def test_current_probe_off_switches_stay_off_and_head_tail_collapse(self):
        if "current_probe" not in self.result:
            self.skipTest("current probe not committed")
        for leg in ("base", "resized"):
            ranges = self.result["current_probe"][leg]["ranges"]
            self.assertLess(ranges["off_p_a"]["max"], 2e-5, leg)
            self.assertLess(ranges["off_n_a"]["max"], 2e-5, leg)
        base = self.result["current_probe"]["base"]["ranges"]
        resized = self.result["current_probe"]["resized"]["ranges"]
        self.assertGreater(resized["head_a"]["max"] - resized["head_a"]["min"],
                           2 * (base["head_a"]["max"] - base["head_a"]["min"]))
        self.assertGreater(resized["tail_a"]["max"] - resized["tail_a"]["min"],
                           2 * (base["tail_a"]["max"] - base["tail_a"]["min"]))


if __name__ == "__main__":
    unittest.main()
