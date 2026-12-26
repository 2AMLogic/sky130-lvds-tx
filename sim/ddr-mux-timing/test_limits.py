import unittest

from bench import HERE, LEVELS, OFFSETS, RAILS, trials
from limits import bracket, check_wave, crossings, delay_error, evaluate, read_reports


class TimingLimits(unittest.TestCase):
    def test_nominal_late_data_control(self):
        corner = read_reports([HERE / "results/nominal-4ps.json.gz"])[("tt", 27, 1.8)]
        traces = crossings(corner, 4)
        delays = {}
        for t in trials():
            if t[:4] == (0, "rise", 0, 0) and abs(t.offset) == 500:
                delays[t.offset], problem = check_wave(traces, RAILS["main"], t.time, 0, 1)
                self.assertEqual(problem, "")
        self.assertIn("q t50", delay_error(delays[500], delays[-500]))

    def test_runt_on_complement_with_correct_midpoint(self):
        traces = {}
        for level in LEVELS:
            traces["q", level] = ([1000 + level], ["rise"])
            traces["qb", level] = ([1100 - level], ["fall"])
        rails = ("q", "qb")
        times, problem = check_wave(traces, rails, 1000, 0, 1)
        self.assertEqual((times, problem), ({"q": 50, "qb": 50}, ""))

        # QB already fell below 20%, then briefly rebounds across 20% only.
        traces["qb", 20] = ([1080, 1140, 1160], ["fall", "rise", "fall"])
        _, problem = check_wave(traces, rails, 1000, 0, 1)
        self.assertIn("qb at 20% expected fall, saw fall/rise/fall", problem)

    def test_first_failure_from_each_stable_side(self):
        cases = {(at, other): ({"q": 100}, "") for at in OFFSETS for other in (0, 1)}
        # A hole is unsafe even when more distant trials pass. The two
        # directions approach that hole from opposite ends of the sweep.
        cases[10, 1] = ({"q": 151}, "")
        self.assertEqual(bracket(cases, "setup")[:2], (0, 10))
        self.assertEqual(bracket(cases, "hold")[:2], (20, 10))
        self.assertIn("other=1 q t50 151.0 ps", bracket(cases, "setup")[2])

    def test_incomplete_or_wrong_step_cannot_produce_limits(self):
        self.assertEqual(evaluate({"status": "error"}, 4), ({}, "klt corner error"))
        corner = {"status": "pass", "measurements": [{"name": "final_vccd_4ps"}]}
        verdict, reason = evaluate(corner, 2)
        self.assertEqual(verdict, {})
        self.assertIn("final_vccd_2ps", reason)


if __name__ == "__main__":
    unittest.main()
