import unittest

from bench import HERE, LEVELS, OFFSETS, RAILS, trials
from pathlib import Path

from limits import bracket, check_wave, crossings, delay_error, evaluate, grade_corner, read_reports, rows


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

    def test_nominal_step_halving_agrees(self):
        table = list(rows(read_reports([HERE / "results/nominal-4ps.json.gz"]),
                          read_reports([HERE / "results/nominal-2ps.json.gz"])))
        measured = [row for row in table if row[8] == "measured"]
        self.assertEqual(len(measured), 16)
        self.assertTrue(all(row[:3] == ("tt", 27, 1.8) and row[9] == row[10] for row in measured))

    def test_grid_points_without_the_4ps_step_are_single_step_not_measured(self):
        table = list(rows(read_reports([HERE / f"results/{p}-4ps.json.gz" for p in ("nominal", "cold")]),
                          read_reports([HERE / "results/fleet-2ps/report.json.gz"])))
        status = {}
        for row in table:
            status[row[8]] = status.get(row[8], 0) + 1
        self.assertEqual(status, {"measured": 32, "single-step": 43 * 16})
        one_sided = [row for row in table if row[8] == "single-step"]
        self.assertTrue(all(row[9] == "" and -30 <= row[10] <= 20 for row in one_sided))

    def test_binding_limits_over_the_grid(self):
        grid = read_reports([HERE / "results/fleet-2ps/report.json.gz"])
        limits = {arc: [] for arc in grid[("tt", 27, 1.8)] and grade_corner(grid[("tt", 27, 1.8)], 2)}
        for corner in grid.values():
            for arc, (limit, _, _) in grade_corner(corner, 2).items():
                limits[arc].append(limit)
        def both(inst, pin, edge, kind):
            return [v for arc, vs in limits.items() for v in vs
                    if (arc[0], arc[1], arc[3], arc[4]) == (inst, pin, edge, kind)]
        self.assertEqual(min(both("main", "D0", "rise", "setup")), 0)
        self.assertEqual(max(both("main", "D0", "fall", "hold")), 0)
        self.assertEqual(min(both("main", "D1", "fall", "setup")), -30)
        self.assertEqual(max(both("main", "D1", "rise", "hold")), 10)

    def test_a_report_from_another_bench_is_refused(self):
        with self.assertRaises(ValueError):
            read_reports([HERE / "../driver-zout-short/results/local-nominal-zout.json.gz"])

    def test_a_point_covered_by_one_step_is_reported_not_dropped(self):
        table = list(rows(read_reports([HERE / "results/nominal-4ps.json.gz"]),
                          read_reports([HERE / "results/nominal-2ps.json.gz",
                                        HERE / "results/cold-2ps.json.gz"])))
        single = [row for row in table if row[8] == "single-step"]
        self.assertEqual(len(single), 16)
        self.assertTrue(all(row[:3] == ("ss", -40, 1.62) and row[9] == "" for row in single))
        self.assertFalse(any(row[:3] == ("ss", -40, 1.62) and row[8] == "measured" for row in table))

    def test_reports_are_bound_to_the_root_deck_wiring(self):
        import gzip
        import io
        import json
        import tempfile
        original = json.load(gzip.open(HERE / "results/nominal-4ps.json.gz", "rt"))
        import hashlib
        self.assertEqual(original["environment"]["netlist_sha256"], hashlib.sha256((HERE / "mux.spice").read_bytes()).hexdigest())
        for mutate in (
            lambda r: r["environment"].__setitem__("netlist_sha256", "0" * 64),
            lambda r: [e.__setitem__("sha256", "0" * 64) for e in r["environment"]["netlist_closure"] if e["path"].endswith("mux.spice")],
        ):
            tampered = json.loads(json.dumps(original))
            mutate(tampered)
            buf = io.BytesIO()
            with gzip.GzipFile(fileobj=buf, mode="wb") as gz:
                gz.write(json.dumps(tampered).encode())
            with tempfile.TemporaryDirectory() as tmp:
                scratch = Path(tmp) / "tampered.json.gz"
                scratch.write_bytes(buf.getvalue())
                with self.assertRaises(ValueError):
                    read_reports([scratch])

    def test_summary_binds_the_minimum_for_setup_and_the_maximum_for_hold(self):
        import contextlib
        import csv
        import io
        from limits import summary
        table = [
            ("ss", -40, 1.62, "main", "D0", "rise", "rise", "setup", "measured", 10, 10, 20, ""),
            ("tt", 27, 1.8, "main", "D0", "rise", "rise", "setup", "measured", 20, 20, 10, ""),
            ("ss", -40, 1.62, "main", "D0", "rise", "fall", "hold", "measured", -30, -30, -20, ""),
            ("tt", 27, 1.8, "main", "D0", "rise", "fall", "hold", "measured", -10, -10, -20, ""),
            ("ff", -40, 1.62, "main", "D1", "rise", "fall", "setup", "single-step", "", -10, 0, ""),
        ]
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            summary(table)
        hold, setup, single = csv.DictReader(io.StringIO(out.getvalue()))
        for step in ("4ps", "2ps"):
            self.assertEqual(hold[f"min_{step}"], "-30")
            self.assertEqual(hold[f"max_{step}"], "-10")
            self.assertEqual(hold[f"binding_{step}"], "-10")
            self.assertEqual(hold[f"at_binding_{step}"], "tt/27/1.8")
            self.assertEqual(setup[f"min_{step}"], "10")
            self.assertEqual(setup[f"max_{step}"], "20")
            self.assertEqual(setup[f"binding_{step}"], "10")
            self.assertEqual(setup[f"at_binding_{step}"], "ss/-40/1.62")
        self.assertEqual(single["points_4ps"], "0")
        self.assertEqual(single["binding_4ps"], "")
        self.assertEqual(single["points_2ps"], "1")
        self.assertEqual(single["binding_2ps"], "-10")
        self.assertEqual(single["at_binding_2ps"], "ff/-40/1.62")


if __name__ == "__main__":
    unittest.main()
