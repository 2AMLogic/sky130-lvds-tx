#!/usr/bin/env python3
"""Unit tests for summarize.py, the CMFB loop-gain record's reducer."""

import json
from pathlib import Path
import unittest

import summarize

HERE = Path(__file__).resolve().parent
NOMINAL_ID = "tt/VVCCD=1.800_VVDDIO=3.300V/27C"


def corner(vos=1.2454, pm=(60.0, 59.0), status=None, pm_status="pass", vos_status="pass",
           cid=NOMINAL_ID, params=None):
    measurements = []
    for s in ("1", "0"):
        pms = pm[0 if s == "1" else 1]
        measurements += [
            {"name": f"vos_{s}", "value": vos, "status": vos_status},
            {"name": f"pm_{s}", "value": pms, "status": pm_status},
            {"name": f"gm_{s}", "value": 12.0, "status": "pass"},
            {"name": f"fug_{s}", "value": 2e6, "status": "pass"},
            {"name": f"phug_{s}", "value": None if pms is None else -pms, "status": pm_status},
            {"name": f"tlfdb_{s}", "value": 70.0, "status": "pass"},
            {"name": f"f180_{s}", "value": 30e6, "status": "pass"},
        ]
    c = {"corner_id": cid, "process": cid.split("/")[0], "temperature_c": 27,
         "supply_v": {"VVCCD": 1.8, "VVDDIO": 3.3},
         "status": status or ("pass" if pm_status == "pass" and vos_status == "pass" else "fail"),
         "measurements": measurements, "diagnostics": []}
    if params is not None:
        c["params"] = params
    return c


def step_corner(pp_late, ovr, cid=NOMINAL_ID):
    measurements = []
    for s in ("1", "0"):
        for k, v in (("npts", 24001), ("init", 1.2454), ("mean_late", 1.2654), ("delta", 0.02),
                     ("pp_early", 0.01), ("pp_late", pp_late), ("peak", 1.27), ("ovr", ovr),
                     ("ring_mhz", 0.0)):
            measurements.append({"name": f"vos{s}_{k}", "value": v, "status": "pass"})
    return {"corner_id": cid, "process": "tt", "temperature_c": 27,
            "supply_v": {"VVCCD": 1.8, "VVDDIO": 3.3}, "status": "pass",
            "measurements": measurements, "diagnostics": []}


def report(corners):
    return {"status": "fail", "corners": corners}


class ClassifyTest(unittest.TestCase):
    def test_in_regulation_with_margin_passes(self):
        self.assertEqual(summarize.classify(corner())["class"], "pass")

    def test_margin_below_45_in_either_state_fails(self):
        self.assertEqual(summarize.classify(corner(pm=(60.0, 44.9), pm_status="fail"))["class"], "fail")
        self.assertEqual(summarize.classify(corner(pm=(-50.5, -50.5), pm_status="fail"))["class"], "fail")

    def test_out_of_regulation_is_not_a_pass_even_with_good_margin(self):
        row = summarize.classify(corner(vos=1.55, vos_status="fail"))
        self.assertEqual(row["class"], "out_of_regulation")
        self.assertEqual(row["pm_1"], 60.0)

    def test_missing_margin_is_an_error_not_a_pass(self):
        for status in ("error", "inconclusive"):
            row = summarize.classify(corner(pm=(None, None), pm_status="error", status=status))
            self.assertEqual(row["class"], "error")

    def test_counts_partition_the_grid(self):
        loop = summarize.grade_loop(report([corner(), corner(pm=(30.0, 30.0), pm_status="fail"),
                                            corner(vos=1.55, vos_status="fail"),
                                            corner(pm=(None, None), pm_status="error", status="error")]))
        self.assertEqual(loop["counts"], {"pass": 1, "fail": 1, "out_of_regulation": 1, "error": 1})
        self.assertEqual(loop["pm_min_graded"]["pm_1"], 30.0)
        self.assertEqual(loop["nominal"]["class"], "pass")


class CrossCheckTest(unittest.TestCase):
    def loop_with(self, *corners):
        return summarize.grade_loop(report(list(corners)))

    def test_transient_verdict_definition(self):
        self.assertEqual(summarize.transient_verdict({"pp_late": 0.001, "ovr": 20.0}), "well_damped")
        self.assertEqual(summarize.transient_verdict({"pp_late": 0.001, "ovr": 31.0}), "rings")
        self.assertEqual(summarize.transient_verdict({"pp_late": 1.7, "ovr": 20.0}), "rings")
        self.assertEqual(summarize.transient_verdict({"pp_late": None, "ovr": 20.0}), "error")

    def test_agreement_when_both_say_rings(self):
        loop = self.loop_with(corner(pm=(-50.5, -50.5), pm_status="fail"))
        step = summarize.grade_step(report([step_corner(1.70, 4900.0)]))
        check = summarize.cross_check(loop, step)[0]
        self.assertEqual((check["ac"], check["transient"]["1"], check["agree"]),
                         ("rings", "rings", True))

    def test_agreement_when_both_say_well_damped(self):
        loop = self.loop_with(corner())
        step = summarize.grade_step(report([step_corner(0.0005, 15.0)]))
        check = summarize.cross_check(loop, step)[0]
        self.assertEqual((check["ac"], check["transient"]["0"], check["agree"]),
                         ("well_damped", "well_damped", True))

    def test_disagreement_is_reported_not_hidden(self):
        loop = self.loop_with(corner())
        step = summarize.grade_step(report([step_corner(0.5, 200.0)]))
        self.assertFalse(summarize.cross_check(loop, step)[0]["agree"])
        loop = self.loop_with(corner(pm=(-50.5, -50.5), pm_status="fail"))
        step = summarize.grade_step(report([step_corner(0.0005, 15.0)]))
        self.assertFalse(summarize.cross_check(loop, step)[0]["agree"])


class BodeTest(unittest.TestCase):
    """The independent re-derivation of T and of the margins (--bode)."""

    def test_series_injection_identity_is_the_tian_formula(self):
        tv, ti = complex(80.0, -40.0), complex(0.5, 0.25)
        v_load, i_inject = [-1 / (1 + tv)], [1 / (1 + ti) - 1]
        t = summarize.tian_return_ratio(v_load, i_inject)[0]
        self.assertAlmostEqual(t, (tv * ti - 1) / (tv + ti + 2), places=12)

    def test_margins_of_a_two_pole_loop(self):
        import math

        def tf(f, a, poles):
            s = 1j * 2 * math.pi * f
            gain = a
            for pole in poles:
                gain /= 1 + s / (2 * math.pi * pole)
            return gain

        freq = [10 ** (k / 200) for k in range(0, 200 * 9 + 1)]
        # Bisection on the exact transfer function is the oracle for the sampled reduction.
        for poles in ((1e3, 5e6), (1e3, 5e7), (1e3, 2e6, 1e7)):
            lo, hi = 1.0, 1e9
            for _ in range(200):
                mid = math.sqrt(lo * hi)
                lo, hi = (mid, hi) if abs(tf(mid, 1e4, poles)) > 1 else (lo, mid)
            expected = 180 + math.degrees(math.atan2(tf(hi, 1e4, poles).imag, tf(hi, 1e4, poles).real))
            m = summarize.loop_margins(freq, [tf(f, 1e4, poles) for f in freq])
            self.assertAlmostEqual(m["low_frequency_gain_db"], 80.0, places=4)
            self.assertAlmostEqual(m["phase_margin_deg"], expected, delta=0.05)
            self.assertAlmostEqual(m["unity_crossing_hz"], hi, delta=hi * 1e-3)
        self.assertNotIn("gain_margin_db", summarize.loop_margins(
            freq, [tf(f, 1e4, (1e3, 5e7)) for f in freq]))  # the phase never reaches -180 deg

    def test_three_pole_loop_has_negative_gain_margin(self):
        import math
        a = 1e4
        freq = [10 ** (k / 200) for k in range(0, 200 * 9 + 1)]

        def tf(f):
            s = 1j * 2 * math.pi * f
            return a / ((1 + s / (2 * math.pi * 1e3)) * (1 + s / (2 * math.pi * 1e6)) * (1 + s / (2 * math.pi * 3e6)))

        m = summarize.loop_margins(freq, [tf(f) for f in freq])
        self.assertLess(m["phase_margin_deg"], 0)
        self.assertLess(m["gain_margin_db"], 0)
        self.assertLess(m["phase_crossover_hz"], m["unity_crossing_hz"])  # past -180 deg with gain still above 0 dB


class CommittedEvidenceTest(unittest.TestCase):
    """The committed record carries the tables the committed reports produce."""

    def setUp(self):
        results = HERE / "results"
        grid = results / "report.json.gz"
        self.loop = grid if grid.exists() else results / "nominal-local.json"
        if not self.loop.exists():
            self.skipTest("no committed loop-gain report")
        self.steps = [p for p in (results / "step.json.gz", results / "step-nominal-local.json")
                      if p.exists()]
        # The committed (0 F, 0 F) point is the controls' baseline row.
        self.controls = [p for p in (results / "nominal-local.json", results / "negctl.json.gz",
                                     results / "negctl-10p-local.json", results / "negctl-3n-local.json",
                                     results / "posctl-local.json")
                         if p.exists()]
        self.record = (HERE / "RECORD.md").read_text()
        self.summary, self.tables = summarize.build(
            summarize.read_json(self.loop),
            [summarize.read_json(p) for p in self.steps],
            [summarize.read_json(p) for p in self.controls])

    def test_record_tables_are_verbatim(self):
        for name, table in self.tables.items():
            self.assertIn(table, self.record, f"RECORD.md does not carry the {name} table verbatim")

    def test_grid_grades_both_states_at_every_condition(self):
        loop = self.summary["loop"]
        if self.loop.name != "report.json.gz":
            self.skipTest("the G75 grid report is not committed")
        self.assertEqual(loop["conditions"], 75)
        self.assertIn(str(loop["counts"]["pass"]), self.record)
        for row in loop["rows"]:
            self.assertIsNotNone(row["vos_0"])
            self.assertIsNotNone(row["pm_0"])

    def test_committed_loop_misses_at_the_nominal_point(self):
        nominal = self.summary["loop"]["nominal"]
        self.assertEqual(nominal["class"], "fail")
        self.assertLess(nominal["pm_1"], summarize.PM_MIN)
        self.assertAlmostEqual(nominal["pm_1"], nominal["pm_0"], delta=0.01)

    def test_cross_check_agrees_with_the_ac_result(self):
        if not self.steps:
            self.skipTest("no committed step report")
        checks = self.summary["step"]["cross_check"]
        self.assertTrue(checks)
        self.assertTrue(self.summary["step"]["all_agree"])
        self.assertTrue(all(c["ac"] == "rings" and c["transient"] == {"1": "rings", "0": "rings"}
                            for c in checks))

    def test_controls_show_the_bench_failing_and_passing(self):
        if not self.controls:
            self.skipTest("no committed control")
        rows = self.summary["negctl"]["rows"]
        base = [r for r in rows if not _param(r, "cextra") and not _param(r, "cvcm")]
        self.assertTrue(base and all(r["class"] == "fail" for r in base))
        extra = [r for r in rows if _param(r, "cextra")]
        self.assertTrue(extra and all(r["class"] == "fail" for r in extra))
        damped = [r for r in rows if _param(r, "cvcm")]
        self.assertTrue(damped and all(r["class"] == "pass" for r in damped))


def _param(row, name):
    return float((row["params"] or {}).get(name) or 0.0)


if __name__ == "__main__":
    unittest.main()
