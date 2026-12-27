#!/usr/bin/env python3
"""Unit tests for summarize.py, the CMFB loop-gain record's reducer."""

from collections import Counter
import json
import math
import re
from pathlib import Path
import tempfile
import unittest

import summarize

HERE = Path(__file__).resolve().parent
NOMINAL_ID = "tt/VVCCD=1.800_VVDDIO=3.300V/27C"
# The 240 ns step request that produced every step report committed before the
# long deck: the two historical record sections are graded against it.
SHORT_REQUEST = HERE / "results" / "issue-339" / "request-step-nominal.json"


def deck(path=None):
    return summarize.StepDeck.from_request(summarize.read_json(path or summarize.STEP_REQUEST))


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


def step_corner(pp_late, ovr, cid=NOMINAL_ID, delta=0.02, ring_mhz=0.0, npts=None):
    measurements = []
    npts = summarize.default_step_deck().npts if npts is None else npts
    for s in ("1", "0"):
        mean = 1.2454 + delta if delta is not None else None
        peak = mean + summarize.STEP_V * ovr / 100 if mean is not None else None
        for k, v in (("npts", npts), ("init", 1.2454), ("mean_late", mean), ("delta", delta),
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


class StepDeckTest(unittest.TestCase):
    """The step request's timing is read from the request, and its observers must agree with it."""

    def test_the_committed_request_is_the_long_deck(self):
        d = deck()
        self.assertEqual((d.npts, d.sample_s), (100001, 10e-12))
        self.assertEqual((d.init, d.early, d.late, d.peak),
                         (1999, (3000, 8000), (50000, 100000), (2000, 100000)))
        self.assertEqual(d.late_window_s, 500e-9)
        self.assertEqual(d.as_dict()["min_resolvable_hz"], 4e6)
        self.assertEqual((d.ns(d.late[0]), d.ns(d.late[1])), ("500", "1000"))

    def test_the_historical_request_is_the_short_deck(self):
        d = deck(SHORT_REQUEST)
        self.assertEqual((d.npts, d.late, d.late_window_s), (24001, (19000, 24000), 50e-9))
        self.assertEqual(d.as_dict()["min_resolvable_hz"], 40e6)
        self.assertEqual((d.ns(d.late[0]), d.ns(d.late[1])), ("190", "240"))

    def test_ring_observers_count_the_adjacent_samples_of_the_late_window(self):
        for path in (summarize.STEP_REQUEST, SHORT_REQUEST):
            with self.subTest(request=path.name):
                request = summarize.read_json(path)
                d = deck(path)
                exprs = {m["name"]: m["expr"] for m in request["measurements"]}
                for state in summarize.STATES:
                    self.assertEqual(re.findall(r"\[(\d+),(\d+)\]", exprs[f"vos{state}_ring_mhz"]),
                                     [(str(d.late[0] + 1), str(d.late[1])), (str(d.late[0]), str(d.late[1] - 1))])
                # one crossing of the late mean is worth 1/(2 x window): 1 MHz long, 10 MHz short
                self.assertAlmostEqual(1 / (2 * d.late_window_s) / 1e6, 500e-9 / d.late_window_s)

    def test_observers_that_disagree_with_the_duration_are_refused(self):
        def request_with(name, old, new, args="10p 1u 0 10p"):
            request = summarize.read_json(summarize.STEP_REQUEST)
            request["analysis"]["args"] = args
            expr = next(m for m in request["measurements"] if m["name"] == name)
            self.assertIn(old, expr["expr"])
            expr["expr"] = expr["expr"].replace(old, new)
            return request

        for name, old, new, message in (
            ("vos1_pp_late", "[50000,100000]", "[50000,99999]", "vos1_pp_late measures"),   # late windows disagree
            ("vos1_peak", "[2000,100000]", "[2000,90000]", "vos1_peak measures"),          # overshoot stops early
            ("vos0_ring_mhz", "[50000,99999]", "[50001,100000]", "vos0_ring_mhz counts"),  # off the late window
            ("vos0_ring_mhz", "*50000/(2*500e-9)", "*50000/(2*50e-9)",
             "does not scale one crossing"),                                               # 10 MHz per crossing
            ("vos1_ovr", "/0.02", "/0.01", "vos1_ovr is not the overshoot"),               # a different step
        ):
            with self.subTest(observer=name, message=message):
                with self.assertRaisesRegex(ValueError, message):
                    summarize.StepDeck.from_request(request_with(name, old, new))
        # the duration too: not a whole sample, or doubled without the observers
        with self.assertRaisesRegex(ValueError, "whole number of samples"):
            summarize.StepDeck.from_request(request_with("vos1_ovr", "/0.02", "/0.02", "10p 1.000005u 0 10p"))
        with self.assertRaisesRegex(ValueError, "vos1_peak measures"):
            summarize.StepDeck.from_request(request_with("vos1_ovr", "/0.02", "/0.02", "10p 2u 0 10p"))

    def test_windows_past_the_end_of_the_trace_are_refused(self):
        # ngspice clips such a slice to the last sample: a 240 ns run under the
        # long observers reads a zero late range over 7 periods it never saw.
        request = summarize.read_json(summarize.STEP_REQUEST)
        request["analysis"]["args"] = "10p 240n 0 10p"
        for m in request["measurements"]:
            if m["name"].endswith("_peak"):
                m["expr"] = m["expr"].replace("100000]", "24000]")
        with self.assertRaisesRegex(ValueError, "inside the 24001-sample trace"):
            summarize.StepDeck.from_request(request)

    def test_window_resolution_needs_two_periods_and_ten_samples_per_period(self):
        long, short = deck(), deck(SHORT_REQUEST)
        self.assertTrue(long.qualification(6.16e6)["resolves"])
        self.assertFalse(short.qualification(6.16e6)["resolves"])
        self.assertFalse(short.qualification(11.32e6)["resolves"])
        self.assertEqual(short.qualification(90e6)["periods_in_window"], 4.5)
        self.assertAlmostEqual(long.qualification(11.32e6)["periods_in_window"], 5.66)
        for d in (long, short):
            self.assertTrue(d.qualification(d.as_dict()["min_resolvable_hz"])["resolves"])
            self.assertTrue(d.qualification(d.as_dict()["max_resolvable_hz"])["resolves"])
            self.assertFalse(d.qualification(d.as_dict()["min_resolvable_hz"] * 0.999)["resolves"])
            self.assertFalse(d.qualification(d.as_dict()["max_resolvable_hz"] * 1.001)["resolves"])
            self.assertFalse(d.qualification(None)["resolves"])


class CrossCheckTest(unittest.TestCase):
    def compare(self, ac, tran, step_deck=None):
        summary, _ = summarize.build(report([ac]), [report([tran])], step_deck=step_deck)
        return summary["step"]

    def test_transient_verdict_definition(self):
        for ripple, overshoot, verdict in ((0.001, 20.0, "well_damped"), (0.001, 31.0, "rings"),
                                           (1.7, 20.0, "rings"), (None, 20.0, "ungradable")):
            with self.subTest(ripple=ripple, overshoot=overshoot):
                state = {"npts": 100001, "pp_late": ripple, "ovr": overshoot, "delta": 0.02,
                         "ring_mhz": 90.0}
                self.assertEqual(summarize.transient_verdict("pass", state, deck(), 100e6), verdict)

    def test_long_deck_grades_the_compensated_loop_frequencies(self):
        # f_ug runs 5.7 to 20.4 MHz on the compensated grid: ungradable in the
        # 50 ns window, gradable in the 500 ns one, and the verdict is the overshoot's.
        for fug in (5.7e6, 6.16e6, 11.32e6, 20.4e6):
            with self.subTest(fug=fug):
                for ovr, verdict in ((20.0, "well_damped"), (33.0, "rings")):
                    state = {"npts": 100001, "pp_late": 0.0005, "ovr": ovr, "delta": 0.02}
                    self.assertEqual(summarize.transient_verdict("pass", state, deck(SHORT_REQUEST), fug),
                                     "ungradable")
                    self.assertEqual(summarize.transient_verdict("pass", state, deck(), fug), verdict)

    def test_incomplete_long_trace_stays_ungradable(self):
        # A run cut short, at any count, is not the deck's waveform.
        for npts in (24001, 50001, 100000, 100002, None):
            with self.subTest(npts=npts):
                state = {"npts": npts, "pp_late": 0.0005, "ovr": 20, "delta": 0.02}
                self.assertEqual(summarize.transient_verdict("pass", state, deck(), 11.32e6), "ungradable")

    def test_unsettled_long_trace_stays_ungradable(self):
        # Still moving at 500 ns: 3 mV of late range on a monotonic rise, or a shift short of the step.
        for state in ({"npts": 100001, "pp_late": 0.003, "ovr": 40, "delta": 0.02, "ring_mhz": 1.0},
                      {"npts": 100001, "pp_late": 0.0005, "ovr": 40, "delta": 0.0179, "ring_mhz": 0.0},
                      {"npts": 100001, "pp_late": 0.0005, "ovr": 40, "delta": None, "ring_mhz": 0.0}):
            with self.subTest(state=state):
                self.assertEqual(summarize.transient_verdict("pass", state, deck(), 11.32e6), "ungradable")

    def test_sustained_ringing_is_graded_from_resolved_crossings_in_the_long_window(self):
        # 10 crossings of the late mean in 500 ns: a resolved 10 MHz ring, 25 periods in the window.
        for ring_mhz in (None, 0, 1, 3, 10, 20_000):
            with self.subTest(ring_mhz=ring_mhz):
                state = {"npts": 100001, "pp_late": 1.7, "ovr": 4900, "delta": 0.02, "ring_mhz": ring_mhz}
                verdict = "rings" if ring_mhz == 10 else "ungradable"
                self.assertEqual(summarize.transient_verdict("pass", state, deck(), 10e6), verdict)

    def test_monotonic_rise_is_ungradable_in_the_short_window(self):
        # 2 nF on VCMFB at fs / 125 C / 1.62 V / 3.63 V. Both states rise
        # 3.061 mV across their late mean once. The 20 us repeat settles.
        ac, step = (summarize.read_json(HERE / "results" / name) for name in
                    ("rising-control-ac.json.gz", "rising-control-step.json.gz"))
        summary, _ = summarize.build(ac, [step], step_deck=deck(SHORT_REQUEST))
        check = summary["step"]
        self.assertEqual((check["agree"], check["disagree"], check["ungradable"]), (0, 0, 2))
        for row in check["cross_check"]:
            self.assertEqual((row["ac"], row["transient"], row["agree"]),
                             ("well_damped", "ungradable", None))

    def test_large_range_needs_repeated_resolved_crossings_in_each_state(self):
        unresolved = {SHORT_REQUEST: (None, 0, 10, 30, 20_000), None: (None, 0, 1, 2, 20_000)}
        for path, values in unresolved.items():
            for ring_mhz in values:
                with self.subTest(request=path, ring_mhz=ring_mhz):
                    step = step_corner(0.003, 40, ring_mhz=40, npts=deck(path).npts)
                    next(m for m in step["measurements"] if m["name"] == "vos0_ring_mhz")["value"] = ring_mhz
                    check = self.compare(corner(pm=(30, 30)), step, step_deck=deck(path))
                    self.assertEqual([r["transient"] for r in check["cross_check"]], ["rings", "ungradable"])

    def test_overshoot_needs_a_settled_baseline(self):
        for shift, fug in ((0.010, 100e6), (0.020, 0.774e6)):
            with self.subTest(shift=shift, fug=fug):
                state = {"npts": 100001, "pp_late": 0.001, "ovr": 40, "delta": shift}
                self.assertEqual(summarize.transient_verdict("pass", state, deck(), fug), "ungradable")

    def test_slow_negative_control_is_ungradable_in_the_short_window(self):
        # 30 nF on VCMFB and 3 nF on VCMS. The 60–120 us trace swings 254 mV.
        ac = summarize.read_json(HERE / "results" / "matched-negative.json")["corners"][0]
        step = step_corner(0.000634, 1.62, delta=0.001879, npts=24001)
        check = self.compare(ac, step, step_deck=deck(SHORT_REQUEST))
        self.assertEqual((check["agree"], check["disagree"], check["ungradable"]), (0, 0, 2))
        for row in check["cross_check"]:
            self.assertEqual((row["ac"], row["transient"], row["agree"]),
                             ("rings", "ungradable", None))
        # The same trace is no waveform of the long deck.
        check = self.compare(ac, step_corner(0.000634, 1.62, delta=0.001879))
        self.assertEqual((check["agree"], check["ungradable"]), (0, 2))

    def test_small_ripple_requires_the_expected_shift_in_each_state(self):
        for delta in (None, 0.0, -0.02, 0.017, 0.023):
            with self.subTest(delta=delta):
                step = step_corner(0.0005, 15, delta=delta)
                next(m for m in step["measurements"] if m["name"] == "vos0_delta")["value"] = 0.02
                check = self.compare(corner(), step)
                self.assertEqual([r["agree"] for r in check["cross_check"]], [None, True])

    def test_quiet_trace_requires_a_resolved_period_per_state(self):
        for fug in (None, 25.2e3, 3.9e6, 20e9):
            with self.subTest(fug=fug):
                ac = corner()
                next(m for m in ac["measurements"] if m["name"] == "fug_0")["value"] = fug
                check = self.compare(ac, step_corner(0.0005, 15))
                self.assertEqual([r["agree"] for r in check["cross_check"]], [True, None])
                self.assertFalse(check["cross_check"][1]["window"]["resolves"])

    def test_settling_and_window_limits_are_inclusive(self):
        for path, low in ((SHORT_REQUEST, 40e6), (None, 4e6)):
            for delta, fug in ((0.018, low), (0.022, 10e9)):
                with self.subTest(request=path, delta=delta, fug=fug):
                    state = {"npts": deck(path).npts, "pp_late": 0.002, "ovr": 30, "delta": delta}
                    self.assertEqual(summarize.transient_verdict("pass", state, deck(path), fug), "well_damped")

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


class StepBindingTest(unittest.TestCase):
    """A step report is graded only against the timing that produced it."""

    RESULTS = HERE / "results"
    SHORT_REPORTS = ("step-nominal-r2.json", "step-worst.json", "issue-339/step-nominal.json",
                     "issue-339/step-worst.json")
    LONG_REPORTS = ("issue-339/final/step-nominal.json", "issue-339/final/step-worst.json",
                    "issue-339/final/step-fs125-162-363-local.json")

    def test_committed_step_reports_bind_to_their_own_request_only(self):
        short = summarize.read_json(SHORT_REQUEST)
        long = summarize.read_json(summarize.STEP_REQUEST)
        for names, own, other in ((self.SHORT_REPORTS, short, long), (self.LONG_REPORTS, long, short)):
            for name in names:
                with self.subTest(report=name):
                    summarize.check_binding(self.RESULTS / name, own)
                    with self.assertRaisesRegex(ValueError, "different timing"):
                        summarize.check_binding(self.RESULTS / name, other)

    def test_the_same_sample_count_on_a_coarser_grid_is_refused(self):
        # 24,001 samples at 50 ps would read a 500 ns late window out of the
        # 10 ps report's 50 ns one.
        request = summarize.read_json(SHORT_REQUEST)
        request["analysis"]["args"] = "50p 1.2u 0 50p"
        for m in request["measurements"]:
            m["expr"] = m["expr"].replace("2*50e-9", "2*250e-9")
        self.assertEqual(summarize.StepDeck.from_request(request).npts, 24001)
        with self.assertRaisesRegex(ValueError, "different timing"):
            summarize.check_binding(self.RESULTS / "issue-339" / "step-nominal.json", request)

    def test_missing_or_stale_binding_is_refused(self):
        request = summarize.read_json(summarize.STEP_REQUEST)
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "step.json"
            path.write_text("{}")
            with self.assertRaisesRegex(ValueError, "no step.json.timing.json"):
                summarize.check_binding(path, request)
            summarize.write_binding(path, summarize.timing_digest(request))
            summarize.check_binding(path, request)
            path.write_text('{"corners": []}')
            with self.assertRaisesRegex(ValueError, "not the one"):
                summarize.check_binding(path, request)
            with self.assertRaisesRegex(ValueError, "exists"):
                summarize.run_step(summarize.STEP_REQUEST, path)

    def test_the_pvt_point_does_not_enter_the_timing(self):
        worst = summarize.read_json(self.RESULTS / "issue-339" / "final" / "request-step-worst.json")
        nominal = summarize.read_json(summarize.STEP_REQUEST)
        self.assertEqual(summarize.timing_digest(worst), summarize.timing_digest(nominal))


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
        # every report here was measured on the 240 ns deck
        cls.summary, cls.tables = summarize.build(cls.report, steps, cls.controls,
                                                  step_deck=deck(SHORT_REQUEST))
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


def _write_raw(path, frequency, vectors):
    """Write one ngspice ASCII AC rawfile (complex), the format read_raw() parses."""
    names = ["frequency"] + list(vectors)
    lines = ["Title: synthetic", "Plotname: AC Analysis", "Flags: complex",
             f"No. Variables: {len(names)}", f"No. Points: {len(frequency)}", "Variables:"]
    lines += [f"\t{k}\t{n}\t{'frequency' if k == 0 else 'voltage'}" for k, n in enumerate(names)]
    lines.append("Values:")
    for point, f in enumerate(frequency):
        cells = [f"{f.real},{f.imag}"] + [f"{v[point].real},{v[point].imag}" for v in vectors.values()]
        lines.append(f"{point}\t{cells[0]}")
        lines += [f"\t{c}" for c in cells[1:]]
    path.write_text("\n".join(lines) + "\n")


class NodesProbeTest(unittest.TestCase):
    """--nodes decimates the kept passes of the node probe; the record's tables come from it."""

    def test_node_tables_decimate_the_seven_passes_on_one_grid(self):
        import math
        import tempfile
        frequency = [10 ** (k / 25) for k in range(251)]
        drive = [complex(1, 0)] * len(frequency)
        vcm = [complex(-83, 0)] * len(frequency)            # 38.4 dB @ 180 deg of VCMFB_B
        za = [1 / (1 / 224.5e3 + 2j * math.pi * f * 150e-15) for f in frequency]
        with tempfile.TemporaryDirectory() as tmp:
            zero = [0j] * len(frequency)
            base = {"v(vcmfbb1)": drive, "v(vcmfba1)": zero, "v(xdrv1.ngm)": drive,
                    "v(xdrv1.xsl_main.bot)": zero, "v(xdrv1.xsl_main.top)": zero, "v(outp1)": vcm,
                    "v(outn1)": vcm, "v(vcms1)": vcm, "v(xdrv1.n1)": zero, "v(xdrv1.tail)": zero}
            for k in range(7):
                vectors = dict(base)
                if k == 1:
                    vectors["v(vcmfba1)"] = za
                _write_raw(Path(tmp) / f"ac_pass_{k}.raw", frequency, vectors)
            table = summarize.nodes(tmp)
        rows = [r for r in table.splitlines() if r.startswith("|")]
        # two header rows, two separator rows, one row per decade point per table
        self.assertEqual(len(rows), 4 + 2 * len(summarize.NODE_FREQUENCIES))
        self.assertEqual(rows[0], "| f (Hz) | " + " | ".join(n for n, _ in summarize.FORWARD_NODES) + " |")
        forward = rows[2:2 + len(summarize.NODE_FREQUENCIES)]
        for row in forward:
            with self.subTest(row=row):
                cells = [c.strip() for c in row.split("|")[1:-1]]
                self.assertEqual(cells[1], "0.0 dB @ 0°")       # NG follows VCMFB_B
                self.assertEqual(cells[3], "38.4 dB @ 180°")    # the plant: 83x, inverting
                self.assertEqual(cells[4], "38.4 dB @ 180°")    # the sense divider is flat
        impedance = {r.split("|")[1].strip(): [c.strip() for c in r.split("|")[1:-1]]
                     for r in rows[2 + len(summarize.NODE_FREQUENCIES):]}
        self.assertEqual(impedance["100"][1], "224.5 kΩ @ -0°")
        self.assertEqual(impedance["1000000"][1], "219.6 kΩ @ -12°")
        self.assertEqual(impedance["100"][2], "0.001 kΩ @ 0°")  # NG carries the 1 V drive in every pass of this fixture

    def test_node_probe_request_keeps_one_excitation_per_pass(self):
        request = summarize.read_json(HERE / "request-nodes.json")
        sources = ["VVCMFBB", "IINJA", "IINJNG", "IINJOUT", "IINJC", "IINJN1", "IINJT"]
        self.assertEqual([p["name"] for p in request["analysis"]["passes"]],
                         [f"n{i}_{s.lower()}" for i, s in enumerate(sources)])
        for i, p in enumerate(request["analysis"]["passes"]):
            active = [a["target"] for a in p["alter"] if a["value"]]
            self.assertEqual(active, [sources[i]])
        self.assertTrue(request["options"]["keep_artifacts"])
        self.assertEqual(request["netlist"], "cmfb_nodes.spice")


class CompensatedRecordTest(unittest.TestCase):
    """The 2026-12-26 addendum (#339): the same bench on the compensated driver."""

    @classmethod
    def setUpClass(cls):
        cls.results = HERE / "results" / "issue-339"
        cls.report = summarize.read_json(cls.results / "report.json.gz")
        steps = [summarize.read_json(cls.results / name) for name in
                 ("step-nominal.json", "step-worst.json")]
        controls = [summarize.read_json(cls.results / name) for name in
                    ("matched-positive.json", "matched-negative.json")]
        # the 240 ns deck again: these steps predate the long one
        cls.summary, cls.tables = summarize.build(cls.report, steps, controls,
                                                  step_deck=deck(SHORT_REQUEST))
        cls.record = (HERE / "RECORD.md").read_text()

    def test_record_and_summary_reproduce_the_committed_compensated_reports(self):
        self.assertEqual(json.loads(json.dumps(self.summary)),
                         summarize.read_json(self.results / "summary.json"))
        for name, table in self.tables.items():
            self.assertIn(table, self.record, f"missing compensated {name} table in RECORD.md")

    def test_the_grid_misses_only_the_fs_conditions_at_the_top_io_rail(self):
        loop = self.summary["loop"]
        self.assertEqual(loop["conditions"], 75)
        self.assertEqual(loop["counts"], {"pass": 72, "fail": 3, "inconclusive": 0,
                                          "error": 0, "out_of_regulation": 0})
        missing = sorted(r["corner"] for r in loop["rows"] if r["class"] == "fail")
        self.assertEqual(missing, [("fs", 27, 1.98, 3.63), ("fs", 125, 1.62, 3.63),
                                   ("fs", 125, 1.98, 3.63)])
        for row in loop["rows"]:
            with self.subTest(corner=row["corner"]):
                self.assertEqual(row["solve_status"], "ok")
                for state in summarize.STATES:
                    # the three misses are under 0.7 degree short of row D2's 45 degrees
                    self.assertGreaterEqual(row[f"pm_{state}"], 44.3)
                    self.assertTrue(summarize.VOS_BAND[0] <= row[f"vos_{state}"] <= summarize.VOS_BAND[1])

    def test_nominal_margin_and_the_worst_point(self):
        loop = self.summary["loop"]
        nominal = loop["nominal"]
        self.assertEqual(nominal["corner"], summarize.NOMINAL)
        self.assertEqual(nominal["class"], "pass")
        self.assertAlmostEqual(nominal["pm_1"], 55.74, delta=0.02)
        self.assertAlmostEqual(nominal["pm_1"], nominal["pm_0"], delta=0.01)
        self.assertAlmostEqual(nominal["vos_1"], 1.2441, delta=0.0001)
        worst = loop["pm_min_graded"]
        self.assertEqual(worst["corner"], ("fs", 125, 1.62, 3.63))
        self.assertAlmostEqual(worst["pm_1"], 44.37, delta=0.02)
        self.assertIn("`fs/125C/1.62/3.63`", self.record)

    def test_both_steps_are_ungradable_in_the_240_ns_deck_and_read_as_settled_at_nominal(self):
        step = self.summary["step"]
        worst = self.summary["loop"]["pm_min_graded"]["corner"]
        expected = [(point, state) for point in (summarize.NOMINAL, worst) for state in summarize.STATES]
        self.assertEqual(Counter((r["corner"], r["state"]) for r in step["cross_check"]),
                         Counter(expected))
        # f_ug is 11.3 MHz at nominal and 6.2 MHz at the worst point: the 50 ns
        # window holds under two periods, so the bench's own criterion is ungradable
        self.assertEqual((step["agree"], step["disagree"], step["ungradable"]), (0, 0, 4))
        for row in step["cross_check"]:
            with self.subTest(corner=row["corner"], state=row["state"]):
                self.assertEqual(row["transient"], "ungradable")
                self.assertFalse(row["window"]["resolves"])
                self.assertLess(row["window"]["periods_in_window"], 1.2)
                self.assertLessEqual(row["step"]["pp_late"], summarize.RIPPLE_LATE_MAX)
                self.assertLessEqual(row["step"]["ovr"], 35)
            if row["corner"] == summarize.NOMINAL:
                self.assertEqual(row["ac"], "well_damped")
                self.assertLessEqual(row["step"]["ovr"], summarize.OVERSHOOT_MAX)
            else:
                self.assertEqual(row["ac"], "rings")
                self.assertAlmostEqual(row["step"]["ovr"], 33, delta=1)

    def test_matched_controls_still_discriminate_on_the_compensated_driver(self):
        pos, neg = (summarize.classify(summarize.read_json(self.results / n)["corners"][0])
                    for n in ("matched-positive.json", "matched-negative.json"))
        self.assertEqual((pos["class"], neg["class"]), ("pass", "fail"))
        for state in summarize.STATES:
            self.assertGreaterEqual(pos[f"pm_{state}"], summarize.PM_MIN)
            self.assertLess(neg[f"pm_{state}"], summarize.PM_MIN)
        self.assertEqual(_param(pos, "cextra"), 0)
        self.assertGreater(_param(neg, "cextra"), 0)

    def test_node_probe_report_holds_the_closed_loop_operating_point(self):
        report = summarize.read_json(self.results / "nodes.json")
        corner = report["corners"][0]
        self.assertEqual(report["status"], "pass")
        self.assertEqual(len(corner["passes"]), 7)
        cards = {m["name"]: m["value"] for m in corner["measurements"]}
        self.assertTrue(summarize.VOS_BAND[0] <= cards["vos_1"] <= summarize.VOS_BAND[1])
        self.assertAlmostEqual(cards["vos_1"], 1.2441, delta=0.0001)
        self.assertAlmostEqual(cards["vcmfb_a"], 1.226206, delta=0.002)
        self.assertEqual(report["netlist"]["path"], "sim/driver-cmfb/cmfb_nodes.spice")


class FinalRecordTest(unittest.TestCase):
    """The 2026-12-27 addendum (#339): the final capacitor, the G75 grid and the gradable step."""

    @classmethod
    def setUpClass(cls):
        import hashlib
        cls.results = HERE / "results" / "issue-339" / "final"
        cls.report = summarize.read_json(cls.results / "report.json.gz")
        cls.steps = [summarize.read_json(cls.results / name) for name in
                     ("step-nominal.json", "step-worst.json")]
        cls.controls = [summarize.read_json(cls.results / name) for name in
                        ("matched-positive.json", "matched-negative.json")]
        cls.deck = deck()
        cls.summary, cls.tables = summarize.build(cls.report, cls.steps, cls.controls, step_deck=cls.deck)
        cls.record = (HERE / "RECORD.md").read_text()
        cls.driver = (HERE.parents[1] / "design" / "driver" / "driver.spice").read_text()

    def closure(self, report):
        return {e["path"]: e["sha256"] for e in report["environment"]["netlist_closure"]}

    def test_record_and_summary_reproduce_the_final_reports(self):
        self.assertEqual(json.loads(json.dumps(self.summary)),
                         summarize.read_json(self.results / "summary.json"))
        for name, table in self.tables.items():
            self.assertIn(table, self.record, f"missing final {name} table in RECORD.md")

    def test_every_condition_passes_45_degrees_in_regulation_in_both_states(self):
        loop = self.summary["loop"]
        self.assertEqual(loop["conditions"], 75)
        self.assertEqual(loop["counts"], {"pass": 75, "fail": 0, "inconclusive": 0,
                                          "error": 0, "out_of_regulation": 0})
        for row in loop["rows"]:
            with self.subTest(corner=row["corner"]):
                self.assertEqual((row["status"], row["solve_status"]), ("pass", "ok"))
                for state in summarize.STATES:
                    self.assertTrue(math.isfinite(row[f"pm_{state}"]))
                    self.assertGreaterEqual(row[f"pm_{state}"], summarize.PM_MIN)
                    self.assertTrue(summarize.VOS_BAND[0] <= row[f"vos_{state}"] <= summarize.VOS_BAND[1])
                    self.assertGreater(row[f"gm_{state}"], 0)

    def test_the_capacitor_exploration_predicted_the_final_grid(self):
        # The ideal-capacitor sweep on the previous netlist: -4 pF is the column
        # that passes, and the final MOS capacitor is that point.
        report = summarize.read_json(self.results / "cap-exploration" / "report.json.gz")
        by_corner = {}
        for c in report["corners"]:
            m = {x["name"]: x["value"] for x in c["measurements"]}
            key = summarize.corner_key(c)
            by_corner.setdefault(c["params"]["cvcm"], {})[key] = min(m["pm_1"], m["pm_0"])
        self.assertEqual(sorted(by_corner), [-4e-12, -3e-12, -2e-12, -1e-12, 1e-12, 2e-12])
        self.assertEqual([len(v) for v in by_corner.values()], [75] * 6)
        under = {cv: sorted(k for k, pm in v.items() if pm < summarize.PM_MIN) for cv, v in by_corner.items()}
        self.assertEqual(under[-4e-12], [])
        self.assertEqual(under[-3e-12], [])
        self.assertEqual(len(under[-2e-12]), 1)
        self.assertEqual(len(under[2e-12]), 4)
        # the two conditions that pull against each other
        self.assertLess(by_corner[-4e-12][("fs", 125, 1.62, 3.63)], by_corner[-4e-12][("fs", 125, 1.8, 3.3)])
        self.assertLess(by_corner[-4e-12][("fs", -40, 1.98, 3.63)], by_corner[-2e-12][("fs", -40, 1.98, 3.63)])
        self.assertGreater(by_corner[-4e-12][("fs", 125, 1.62, 3.63)], by_corner[-1e-12][("fs", 125, 1.62, 3.63)])
        self.assertAlmostEqual(min(by_corner[-4e-12].values()), 45.44, delta=0.01)

    def test_the_three_binding_points_and_nominal_against_the_first_compensation(self):
        before = {r["corner"]: r for r in self.summary["loop"]["rows"]}
        first = summarize.read_json(HERE / "results" / "issue-339" / "report.json.gz")
        for c in first["corners"]:
            m = {x["name"]: x["value"] for x in c["measurements"]}
            key = summarize.corner_key(c)
            if key in (("fs", 27, 1.98, 3.63), ("fs", 125, 1.98, 3.63), ("fs", 125, 1.62, 3.63), summarize.NOMINAL):
                with self.subTest(corner=key):
                    self.assertGreaterEqual(before[key]["pm_1"], summarize.PM_MIN)
                    if key == summarize.NOMINAL:
                        self.assertLess(before[key]["pm_1"], m["pm_1"])       # 55.74 -> 55.2
                        self.assertAlmostEqual(before[key]["vos_1"], 1.2441, delta=0.0001)
                    else:
                        self.assertLess(m["pm_1"], summarize.PM_MIN)          # the three misses
                        self.assertGreater(before[key]["pm_1"], m["pm_1"])
                        self.assertGreater(before[key]["fug_1"], m["fug_1"])   # crossover lifted

    def test_the_worst_margin_is_one_of_the_fs_conditions_at_the_top_io_rail(self):
        worst = self.summary["loop"]["pm_min_graded"]
        self.assertEqual(worst["corner"], ("fs", -40, 1.98, 3.63))
        self.assertAlmostEqual(worst["pm_1"], worst["pm_0"], delta=0.01)
        self.assertAlmostEqual(worst["pm_1"], 45.447, delta=0.01)
        nominal = self.summary["loop"]["nominal"]
        self.assertAlmostEqual(nominal["pm_1"], 55.243, delta=0.01)
        self.assertEqual(nominal["class"], "pass")

    def test_every_report_is_bound_to_the_committed_netlist(self):
        import hashlib
        probe = HERE / "driver_cmfb_probe.spice"
        sha = lambda p: hashlib.sha256(p.read_bytes()).hexdigest()  # noqa: E731
        for report in [self.report, *self.controls]:
            closure = self.closure(report)
            self.assertEqual(closure["sim/driver-cmfb/driver_cmfb_probe.spice"], sha(probe))
            self.assertEqual(closure["sim/driver-cmfb/cmfb_loop.spice"], sha(HERE / "cmfb_loop.spice"))
        for report in self.steps:
            closure = self.closure(report)
            self.assertEqual(closure["design/driver/driver.spice"], sha(HERE.parents[1] / "design/driver/driver.spice"))
            self.assertEqual(closure["sim/driver-cmfb/cmfb_step.spice"], sha(HERE / "cmfb_step.spice"))
        # the probe is the committed driver with the one cut, nothing else
        import gen_probe
        self.assertEqual(gen_probe.unsplit(probe.read_text()), self.driver)

    def test_both_steps_are_gradable_and_well_damped_in_the_long_window(self):
        step = self.summary["step"]
        worst = self.summary["loop"]["pm_min_graded"]["corner"]
        expected = [(point, state) for point in (summarize.NOMINAL, worst) for state in summarize.STATES]
        self.assertEqual(Counter((r["corner"], r["state"]) for r in step["cross_check"]), Counter(expected))
        self.assertEqual((step["agree"], step["disagree"], step["ungradable"]), (4, 0, 0))
        self.assertEqual(step["deck"], self.deck.as_dict())
        self.assertEqual(step["deck"]["late_window_s"], 500e-9)
        for row in step["cross_check"]:
            with self.subTest(corner=row["corner"], state=row["state"]):
                t = row["step"]
                self.assertEqual((row["ac"], row["transient"], row["agree"]), ("well_damped", "well_damped", True))
                self.assertEqual(row["step_status"], "pass")
                self.assertEqual(t["npts"], 100001)                           # the actual complete count
                self.assertEqual(row["window"]["resolves"], True)
                self.assertGreaterEqual(row["window"]["periods_in_window"], 2)
                self.assertGreaterEqual(row["window"]["samples_per_period"], 10)
                self.assertLessEqual(t["pp_late"], summarize.RIPPLE_LATE_MAX)
                self.assertTrue(summarize.SETTLED_SHIFT_V[0] <= t["delta"] <= summarize.SETTLED_SHIFT_V[1])
                self.assertLessEqual(t["ovr"], summarize.OVERSHOOT_MAX)
        worst_rows = [r for r in step["cross_check"] if r["corner"] == worst]
        self.assertLess(min(r["step"]["ovr"] for r in worst_rows), 30)

    def test_the_short_deck_still_cannot_grade_these_traces(self):
        # Same reports, the 240 ns request: nothing about them is a waveform of that deck.
        summary, _ = summarize.build(self.report, self.steps, step_deck=deck(SHORT_REQUEST))
        self.assertEqual((summary["step"]["agree"], summary["step"]["ungradable"]), (0, 4))

    def test_matched_controls_still_discriminate_on_the_final_driver(self):
        pos, neg = (summarize.classify(r["corners"][0]) for r in self.controls)
        self.assertEqual((pos["class"], neg["class"]), ("pass", "fail"))
        for state in summarize.STATES:
            self.assertGreaterEqual(pos[f"pm_{state}"], summarize.PM_MIN)
            self.assertLess(neg[f"pm_{state}"], summarize.PM_MIN)
        self.assertEqual(_param(pos, "cextra"), 0)
        self.assertGreater(_param(neg, "cextra"), 0)
        for field in ("netlist_closure", "models_lib_sha256", "engine_build", "netlist_identity"):
            self.assertEqual(self.controls[0]["environment"][field], self.controls[1]["environment"][field])

    def test_the_worst_step_request_is_the_nominal_one_at_the_lowest_margin(self):
        request = summarize.read_json(self.results / "request-step-worst.json")
        nominal = summarize.read_json(summarize.STEP_REQUEST)
        worst = self.summary["loop"]["pm_min_graded"]["corner"]
        self.assertEqual(request["corners"], {"process": [worst[0]], "temperature_c": [worst[1]],
                                              "supply_v": {"VVCCD": [worst[2]], "VVDDIO": [worst[3]]}})
        self.assertEqual(request["measurements"], nominal["measurements"])
        self.assertEqual(request["analysis"], nominal["analysis"])
        self.assertEqual(summarize.corner_key(self.steps[1]["corners"][0]), worst)


def _param(row, name):
    return float((row["params"] or {}).get(name) or 0.0)


if __name__ == "__main__":
    unittest.main()
