#!/usr/bin/env python3
"""Unit tests for summarize.py, the CMFB loop-gain record's reducer."""

from collections import Counter
import json
import re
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
            {"name": f"fug_{s}", "value": 100e6, "status": "pass"},
            {"name": f"phug_{s}", "value": None if pms is None else -pms, "status": pm_status},
            {"name": f"tlfdb_{s}", "value": 70.0, "status": "pass"},
            {"name": f"f180_{s}", "value": 30e6, "status": "pass"},
        ]
    c = {"corner_id": cid, "process": cid.split("/")[0], "temperature_c": 27,
         "supply_v": {"VVCCD": 1.8, "VVDDIO": 3.3},
         "status": status or ("pass" if pm_status == "pass" and vos_status == "pass" else "fail"),
         "engine_exit_code": 0, "engine_killed_by_signal": None,
         "passes": [{"name": name, "status": "ok", "points": 451, "raw": None}
                    for name in ("inj_v", "inj_i")],
         "measurements": measurements, "diagnostics": []}
    if params is not None:
        c["params"] = params
    return c


def missing_crossings(corner, names, reason):
    corner["status"] = "error"
    for card in corner["measurements"]:
        name = card["name"]
        if name in names:
            card.update(value=None, status="error")
            corner["diagnostics"].append({
                "severity": "error", "code": "measurement",
                "message": f"[tian_metric_unavailable] measurement '{name}': unavailable ({reason})",
            })
    return corner


def step_corner(pp_late, ovr, cid=NOMINAL_ID, delta=0.02, ring_mhz=0.0):
    measurements = []
    for s in ("1", "0"):
        mean = 1.2454 + delta if delta is not None else None
        peak = mean + summarize.STEP_V * ovr / 100 if mean is not None else None
        for k, v in (("npts", 24001), ("init", 1.2454), ("mean_late", mean), ("delta", delta),
                     ("pp_early", 0.01), ("pp_late", pp_late), ("peak", peak), ("ovr", ovr),
                     ("ring_mhz", ring_mhz)):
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

    def test_unqualified_solve_with_numeric_cards_never_passes(self):
        for status in ("error", "inconclusive"):
            with self.subTest(status=status):
                row = summarize.classify(corner(status=status))
                self.assertEqual(row["class"], status)
                self.assertEqual(row["status"], status)

    def test_missing_unity_crossing_preserves_measured_regulation_miss(self):
        ac = missing_crossings(corner(vos=0.2823745, vos_status="fail"),
                               ("pm_1", "pm_0"), "no_falling_unity_crossing")
        loop = summarize.grade_loop(report([ac]))
        row = loop["nominal"]
        self.assertEqual(row["status"], "error")
        self.assertEqual(row["solve_status"], "ok")
        self.assertEqual(row["state_grades"], dict.fromkeys(summarize.STATES, "out_of_regulation"))
        self.assertEqual(loop["counts"]["out_of_regulation"], 1)
        self.assertIsNone(row["pm_1"])
        self.assertEqual(row["vos_1"], 0.2823745)

        # The measured miss still counts if the other state is in band and lacks PM.
        next(m for m in ac["measurements"] if m["name"] == "vos_0").update(value=1.245, status="pass")
        self.assertEqual(summarize.classify(ac)["class"], "out_of_regulation")

    def test_missing_observers_preserve_phase_margin(self):
        ac = missing_crossings(corner(), ("gm_1", "gm_0", "f180_1", "f180_0"),
                               "no_downward_phase_crossing")
        for injection in ac["passes"]:
            injection["points"] = 351
        row = summarize.classify(ac)
        self.assertEqual((row["status"], row["solve_status"], row["class"]), ("error", "ok", "pass"))
        self.assertEqual(row["pm_1"], 60.0)
        self.assertIsNone(row["gm_1"])
        self.assertIsNone(row["f180_1"])
        self.assertEqual(row["measurement_diagnostics"], [d["message"] for d in ac["diagnostics"]])

    def test_measurement_errors_do_not_hide_engine_or_injection_failures(self):
        for kind in ("engine_exit", "signal", "missing_pass", "failed_pass", "unequal_points",
                     "nonconvergence"):
            with self.subTest(kind=kind):
                ac = missing_crossings(corner(), ("gm_1",), "no_downward_phase_crossing")
                if kind == "engine_exit":
                    ac["engine_exit_code"] = 1
                elif kind == "signal":
                    ac.update(engine_exit_code=None, engine_killed_by_signal="SIGKILL")
                elif kind == "missing_pass":
                    ac["passes"].pop()
                elif kind == "failed_pass":
                    ac["passes"][1].update(status="error", points=0)
                elif kind == "unequal_points":
                    ac["passes"][1]["points"] -= 1
                else:
                    ac["diagnostics"].append({"severity": "error", "code": "nonconvergence",
                                              "message": "Warning: Dynamic gmin stepping failed"})
                row = summarize.classify(ac)
                self.assertEqual(row["solve_status"], "error")
                self.assertEqual(row["state_grades"], dict.fromkeys(summarize.STATES, "error"))

    def test_missing_measurements_are_not_a_regulation_miss(self):
        for bad in (corner(vos=None), corner(pm=(None, 60.0)), corner(vos_status="error")):
            self.assertEqual(summarize.classify(bad)["class"], "error")

    def test_counts_partition_the_grid(self):
        loop = summarize.grade_loop(report([corner(), corner(pm=(30.0, 30.0), pm_status="fail"),
                                            corner(vos=1.55, vos_status="fail"),
                                            corner(status="inconclusive"), corner(status="error")]))
        self.assertEqual(loop["counts"], dict.fromkeys(summarize.CLASSES, 1))
        self.assertEqual(loop["pm_min_graded"]["pm_1"], 30.0)
        self.assertEqual(loop["nominal"]["class"], "pass")

    def test_partial_grid_cannot_select_the_worst_step(self):
        loop = summarize.grade_loop(report([corner()]))
        with self.assertRaisesRegex(ValueError, "each requested G75 condition"):
            summarize.worst_step_request(loop, HERE / "worst.json")


class CrossCheckTest(unittest.TestCase):
    def compare(self, ac, tran):
        summary, _ = summarize.build(report([ac]), [report([tran])])
        return summary["step"]

    def test_both_ring_observers_count_adjacent_samples_of_the_late_window(self):
        request = summarize.read_json(HERE / "request-step-nominal.json")
        exprs = {m["name"]: m["expr"] for m in request["measurements"]}
        for state in summarize.STATES:
            expr = exprs[f"vos{state}_ring_mhz"]
            self.assertEqual(re.findall(r"\[(\d+),(\d+)\]", expr),
                             [("19001", "24000"), ("19000", "23999")])

    def test_transient_verdict_definition(self):
        for ripple, overshoot, verdict in ((0.001, 20.0, "well_damped"), (0.001, 31.0, "rings"),
                                          (1.7, 20.0, "rings"), (None, 20.0, "ungradable")):
            with self.subTest(ripple=ripple, overshoot=overshoot):
                state = {"npts": 24001, "pp_late": ripple, "ovr": overshoot, "delta": 0.02,
                         "ring_mhz": 90.0}
                self.assertEqual(summarize.transient_verdict("pass", state, 100e6), verdict)

    def test_monotonic_rise_is_ungradable_in_the_short_window(self):
        # 2 nF on VCMFB at fs / 125 C / 1.62 V / 3.63 V. Both states rise
        # 3.061 mV across their late mean once. The 20 us repeat settles.
        ac, step = (summarize.read_json(HERE / "results" / name) for name in
                    ("rising-control-ac.json.gz", "rising-control-step.json.gz"))
        summary, _ = summarize.build(ac, [step])
        check = summary["step"]
        self.assertEqual((check["agree"], check["disagree"], check["ungradable"]), (0, 0, 2))
        for row in check["cross_check"]:
            self.assertEqual((row["ac"], row["transient"], row["agree"]),
                             ("well_damped", "ungradable", None))

    def test_large_range_needs_repeated_resolved_crossings_in_each_state(self):
        for ring_mhz in (None, 0, 10, 30, 20_000):
            with self.subTest(ring_mhz=ring_mhz):
                step = step_corner(0.003, 40, ring_mhz=40)
                next(m for m in step["measurements"] if m["name"] == "vos0_ring_mhz")["value"] = ring_mhz
                check = self.compare(corner(pm=(30, 30)), step)
                self.assertEqual([r["transient"] for r in check["cross_check"]], ["rings", "ungradable"])

    def test_overshoot_needs_a_settled_baseline(self):
        for shift, fug in ((0.010, 100e6), (0.020, 0.774e6)):
            with self.subTest(shift=shift, fug=fug):
                state = {"npts": 24001, "pp_late": 0.001, "ovr": 40, "delta": shift}
                self.assertEqual(summarize.transient_verdict("pass", state, fug), "ungradable")

    def test_slow_negative_control_is_ungradable_in_the_short_window(self):
        # 30 nF on VCMFB and 3 nF on VCMS. The 60–120 us trace swings 254 mV.
        ac = summarize.read_json(HERE / "results" / "matched-negative.json")["corners"][0]
        step = step_corner(0.000634, 1.62, delta=0.001879)
        check = self.compare(ac, step)
        self.assertEqual((check["agree"], check["disagree"], check["ungradable"]), (0, 0, 2))
        for row in check["cross_check"]:
            self.assertEqual((row["ac"], row["transient"], row["agree"]),
                             ("rings", "ungradable", None))

    def test_small_ripple_requires_the_expected_shift_in_each_state(self):
        for delta in (None, 0.0, -0.02, 0.017, 0.023):
            with self.subTest(delta=delta):
                step = step_corner(0.0005, 15, delta=delta)
                next(m for m in step["measurements"] if m["name"] == "vos0_delta")["value"] = 0.02
                check = self.compare(corner(), step)
                self.assertEqual([r["agree"] for r in check["cross_check"]], [None, True])

    def test_quiet_trace_requires_a_resolved_period_per_state(self):
        for fug in (None, 25.2e3, 20e9):
            with self.subTest(fug=fug):
                ac = corner()
                next(m for m in ac["measurements"] if m["name"] == "fug_0")["value"] = fug
                check = self.compare(ac, step_corner(0.0005, 15))
                self.assertEqual([r["agree"] for r in check["cross_check"]], [True, None])

    def test_settling_and_window_limits_are_inclusive(self):
        for delta, fug in ((0.018, 40e6), (0.022, 10e9)):
            with self.subTest(delta=delta, fug=fug):
                state = {"npts": 24001, "pp_late": 0.002, "ovr": 30, "delta": delta}
                self.assertEqual(summarize.transient_verdict("pass", state, fug), "well_damped")

    def test_each_state_has_its_own_ac_verdict_and_agreement(self):
        check = self.compare(corner(pm=(60, 30)), step_corner(1.7, 4900, ring_mhz=90))
        rows = check["cross_check"]
        self.assertEqual([(r["state"], r["ac"], r["transient"], r["agree"]) for r in rows],
                         [("1", "well_damped", "rings", False), ("0", "rings", "rings", True)])
        self.assertEqual((check["agree"], check["disagree"], check["ungradable"]), (1, 1, 0))

    def test_step_status_qualifies_even_numeric_observers(self):
        for status in ("error", "inconclusive"):
            step = step_corner(0.0005, 15)
            step["status"] = status
            check = self.compare(corner(), step)
            self.assertEqual((check["agree"], check["disagree"], check["ungradable"]), (0, 0, 2))
            for row in check["cross_check"]:
                self.assertIsNone(row["agree"])
                self.assertEqual(row["step_status"], status)

    def test_partial_waveform_and_missing_loop_are_ungradable(self):
        step = step_corner(0.0005, 15)
        step["measurements"][0]["value"] = 5001
        result = self.compare(corner(), step)
        self.assertEqual((result["agree"], result["ungradable"]), (1, 1))
        self.assertEqual(self.compare(corner(cid="ss/other"), step)["ungradable"], 2)

    def test_out_of_regulation_and_invalid_solves_cannot_agree(self):
        for ac in (corner(vos=1.55), corner(vos=None), corner(status="inconclusive"),
                   corner(status="error")):
            check = self.compare(ac, step_corner(1.7, 4900, ring_mhz=90))
            self.assertEqual((check["agree"], check["ungradable"]), (0, 2))
            for row in check["cross_check"]:
                self.assertEqual((row["ac"], row["transient"]), ("ungradable", "rings"))
                self.assertIsNone(row["agree"])

    def test_one_invalid_state_does_not_invalidate_its_independent_neighbor(self):
        ac = missing_crossings(corner(), ("pm_0",), "no_falling_unity_crossing")
        check = self.compare(ac, step_corner(0.0005, 15))
        self.assertEqual([r["agree"] for r in check["cross_check"]], [True, None])


class BodeTest(unittest.TestCase):
    """The independent re-derivation of T and of the margins (--bode)."""

    def test_nominal_request_keeps_the_two_pass_rawfiles(self):
        request = summarize.read_json(HERE / "request-nominal.json")
        self.assertTrue(request["options"]["keep_artifacts"])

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

    @classmethod
    def setUpClass(cls):
        results = HERE / "results"
        cls.report = summarize.read_json(results / "report.json.gz")
        steps = [summarize.read_json(results / name) for name in
                 ("step-nominal-r2.json", "step-worst.json")]
        cls.controls = [summarize.read_json(results / name) for name in
                        ("matched-positive.json", "matched-negative.json")]
        cls.summary, cls.tables = summarize.build(cls.report, steps, cls.controls)
        cls.record = (HERE / "RECORD.md").read_text()

    def test_record_and_summary_reproduce_the_committed_reports(self):
        self.assertEqual(json.loads(json.dumps(self.summary)),
                         summarize.read_json(HERE / "results" / "summary.json"))
        for name, table in self.tables.items():
            self.assertIn(table, self.record, f"missing {name} table in RECORD.md")

    def test_grid_accounts_for_exactly_the_requested_g75_keys(self):
        grid = summarize.read_json(HERE.parent / "driver-dc" / "request.json")["corners"]
        self.assertEqual(grid, summarize.read_json(HERE / "request.json")["corners"])
        rails = grid["supply_v"]
        keys = {(p, t, core, io) for p in grid["process"] for t in grid["temperature_c"]
                for core, io in zip(rails["VVCCD"], rails["VVDDIO"], strict=True)}
        self.assertEqual(len(keys), 75)
        rows = self.summary["loop"]["rows"]
        self.assertEqual(Counter(r["corner"] for r in rows), Counter(keys))
        for row in rows:
            with self.subTest(corner=row["corner"]):
                if row["solve_status"] != "ok":
                    self.assertEqual(row["class"], row["solve_status"])
                elif row["class"] in ("pass", "fail"):
                    for state in summarize.STATES:
                        self.assertIsNotNone(row[f"vos_{state}"])
                        self.assertIsNotNone(row[f"pm_{state}"])
                else:
                    self.assertIn(row["class"], ("out_of_regulation", "error"))

    def test_duplicate_condition_cannot_replace_a_missing_one(self):
        loop = self.summary["loop"]
        duplicate = [*loop["rows"][:-1], loop["rows"][0]]
        with self.assertRaisesRegex(ValueError, "each requested G75 condition"):
            summarize.worst_step_request({**loop, "rows": duplicate}, HERE / "worst.json")

    def test_committed_loop_misses_at_the_nominal_point(self):
        nominal = self.summary["loop"]["nominal"]
        self.assertEqual(nominal["class"], "fail")
        self.assertAlmostEqual(nominal["pm_1"], -50.49, delta=0.02)
        self.assertAlmostEqual(nominal["pm_1"], nominal["pm_0"], delta=0.01)

    def test_cross_check_measures_nominal_and_worst_in_both_states(self):
        step = self.summary["step"]
        worst = self.summary["loop"]["pm_min_graded"]["corner"]
        expected = [(point, state) for point in (summarize.NOMINAL, worst)
                    for state in summarize.STATES]
        self.assertEqual(Counter((r["corner"], r["state"]) for r in step["cross_check"]),
                         Counter(expected))
        self.assertEqual(step["agree"], len(expected))
        for row in step["cross_check"]:
            if row["corner"] == summarize.NOMINAL:
                self.assertEqual(row["step"]["ring_mhz"], 90.0)

    def test_adding_only_vcms_capacitance_spoils_passing_phase_margin(self):
        pos_request = summarize.read_json(HERE / "request-posctl.json")
        neg_request = summarize.read_json(HERE / "request-negctl.json")
        self.assertGreater(neg_request["corners"]["params"].pop("cextra")[0], 0)
        self.assertEqual(neg_request, pos_request)
        pos_report, neg_report = self.controls
        for field in ("netlist_closure", "models_lib_sha256", "engine_build", "netlist_identity"):
            self.assertEqual(pos_report["environment"][field], neg_report["environment"][field])
        pos, neg = (summarize.classify(r["corners"][0]) for r in self.controls)
        self.assertEqual(pos["corner"], neg["corner"])
        self.assertEqual(pos["params"]["cvcm"], neg["params"]["cvcm"])
        self.assertEqual(_param(pos, "cextra"), 0)
        self.assertGreater(_param(neg, "cextra"), 0)
        self.assertEqual((pos["class"], neg["class"]), ("pass", "fail"))
        for state in summarize.STATES:
            self.assertGreaterEqual(pos[f"pm_{state}"], summarize.PM_MIN)
            self.assertLess(neg[f"pm_{state}"], summarize.PM_MIN)


def _param(row, name):
    return float((row["params"] or {}).get(name) or 0.0)


if __name__ == "__main__":
    unittest.main()
