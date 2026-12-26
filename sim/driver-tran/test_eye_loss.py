"""Regression cases for the paired eye-height probe (issue #343)."""

import json
import os
from pathlib import Path
import tempfile
import unittest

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
        for i in range(125, 136):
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
        samples = eye_loss.bit_sample(self.wave, self.bits, 0.6 * UI, "v(padp)")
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
        deck = eye_loss.current_probe_deck("/pdk", Path("/bench"), Path("/out/waveform.raw"))
        self.assertIn("set wnflag=1", deck)
        self.assertEqual(deck.count("\ntran 2.000000e-12"), 2)
        self.assertLess(deck.index("\ntran"), deck.index("\nsave"))
        self.assertLess(deck.index("\nsave"), deck.index("\nwrite"))
        self.assertIn("@m.xtx.xdrv.xsl_main.xmps.msky130_fd_pr__pfet_g5v0d10v5[id]", deck)
        self.assertIn("@m.xtx.xdrv.xmns".replace("xdrv.xmns", "xdrv.xsl_main.xmns")
                      + ".msky130_fd_pr__nfet_g5v0d10v5[id]", deck)
        self.assertNotIn(" @xtx.", deck)
        self.assertIn(".include /bench/driver_tran_1g.spice", deck)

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
        self.assertLess(abs(paired["centred_minus_fixed_loss_v"]), 0.005)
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
