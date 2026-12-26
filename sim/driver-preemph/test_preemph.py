"""Unit tests for the pre-emphasis bench generator and grader (issue #334).

  python3 -m unittest discover -s sim/driver-preemph
"""

from pathlib import Path
import re
import tempfile
import unittest

import preemph_bench as gb
import preemph_summarize as summarize


def level(pairs, t):
    value = pairs[0][1]
    for when, v in pairs:
        if when > t:
            break
        value = v
    return value


class GenBench(unittest.TestCase):
    def test_committed_artifacts_are_reproducible(self):
        for name, text in gb.artifacts().items():
            self.assertEqual((gb.HERE / name).read_text(), text, name)

    def test_pad_strobes_follow_the_resized_code_zero_eye(self):
        # The control uses the positive leg's strobe. PREV is always read
        # relative to the input clock, without the pad latency.
        for variant in gb.VARIANTS:
            if variant == "committed":
                report, step = "driver-tran-nominal-1g", "seq"
            else:
                report, step = "eye-aligned", "eye"
            eye = summarize.read(gb.HERE / "results" / f"report-{report}.json.gz")
            (corner,) = eye["corners"]
            self.assertEqual(summarize.condition(corner), summarize.NOMINAL)
            v = summarize.values(corner)
            first, last = v[f"{step}.m_phase_first"], v[f"{step}.m_phase_last"]
            self.assertTrue(0 <= first <= last < 1)
            latency = (first + last) / 2 * gb.UI
            cards = gb.tran_request(variant)["measurements"]
            times = {m["name"]: float(m["spice"].split("at=")[1]) for m in cards}
            for bit in (gb.tran.WIN_FIRST, gb.tran.WIN_LAST):
                launch = (bit + 1) * gb.UI
                for f in gb.PHASES:
                    for code in gb.CODES:
                        name = gb.pad_sample_name(variant, code, bit, f)
                        t = times[name]
                        self.assertAlmostEqual(t, launch + f * gb.UI + latency, delta=0.5e-12)
                for f in gb.TAP_PHASES:
                    t = times[gb.tap_sample_name(0, bit, f)]
                    self.assertAlmostEqual(t, launch + f * gb.UI, delta=1e-15)

    def test_tapinv_only_swaps_the_tap(self):
        top = (gb.ROOT / "design" / "lvds_tx_analog.spice").read_text()
        inv = gb.tapinv_netlist()
        self.assertIn("xpre Q QB PREV PREVB EN", inv)
        for line in inv.splitlines():
            if line.startswith("x") and not line.startswith("xpre"):
                self.assertIn(line, top)

    def test_aligned_data_holds_previous_bit_for_the_whole_ui(self):
        bits = gb.prbs_bits()
        lines = [gb.aligned_pairs(bits, 260 * gb.UI, p) for p in (0, 1)]
        for n in range(gb.tran.WIN_FIRST, gb.tran.WIN_LAST + 1):
            for f in (0.05, 0.5, 0.95):
                t = (n + 1 + f) * gb.UI
                self.assertEqual(level(lines[n % 2], t), bits[n])
                self.assertEqual(level(lines[1 - n % 2], t), bits[n - 1])

    def test_dc_request_covers_g75_times_four_codes(self):
        s = gb.dc_request()["corners"]["supply_v"]
        self.assertEqual({len(v) for v in s.values()}, {20})
        codes = [summarize.code_of({k: s[k][i] for k in s}) for i in range(20)]
        self.assertEqual(codes, [c for c in gb.CODES for _ in range(5)])


    def test_nominal_deck_measures_every_code_instance(self):
        deck = gb.nominal_dc_deck()
        for m in gb.nominal_dc_request()["measurements"]:
            nodes = re.findall(r"v\((\w+)\)", m["expr"])
            self.assertEqual(len(nodes), 2, m)
            code = m["name"][-2:]
            for node in nodes:
                self.assertTrue(node.endswith("_" + code), m)
                self.assertIn(f" {node}", deck)


class Grader(unittest.TestCase):
    def test_summary_rejects_pre_resize_nominal_or_grid_before_writing(self):
        results = gb.HERE / "results"
        archived = results / "pre-166" / "report-dc-nominal.json.gz"
        for name in ("dc-nominal", "dc"):
            with self.subTest(report=name), tempfile.TemporaryDirectory() as tmp:
                dest = Path(tmp)
                for leg in ("dc-nominal",) + gb.VARIANTS:
                    if leg != name:
                        filename = f"report-{leg}.json.gz"
                        (dest / filename).symlink_to(results / filename)
                (dest / f"report-{name}.json.gz").symlink_to(archived)
                summary = dest / "summary.json"
                summary.write_text("previous summary")
                with self.assertRaisesRegex(ValueError, f"{name}: design/driver/driver.spice"):
                    summarize.write_summary(dest)
                self.assertEqual(summary.read_text(), "previous summary")

    def test_dc_provenance_requires_both_driver_and_pad(self):
        reference = summarize.read(summarize.DC_REFERENCE)
        entries = reference["environment"]["netlist_closure"]
        for path in summarize.DC_DUT_PATHS:
            remaining = [e for e in entries if e["path"] != path]
            with self.subTest(path=path), self.assertRaisesRegex(ValueError, path):
                summarize.dc_dut_hashes({"environment": {"netlist_closure": remaining}},
                                        "dc")

    def test_boost_formula(self):
        self.assertAlmostEqual(summarize.db(0.441, 0.350), 2.007, places=3)

    def test_missing_value_is_refused(self):
        report = self.grid()
        del report["corners"][0]["measurements"][0]["value"]
        with self.assertRaisesRegex(ValueError, "missing or ungraded"):
            summarize.static_rows(report)

    def grid(self):
        grid = gb.dc_request()["corners"]
        supplies = grid["supply_v"]
        corners = [dict(process=p, temperature_c=t, status="pass",
                        supply_v=dict(zip(supplies, rails)),
                        measurements=[dict(name=m["name"], status="pass",
                                           value=0.35 if m["spec_row"] == "E1" else 1.25)
                                      for m in gb.dc_measurements()])
                   for p in grid["process"] for t in grid["temperature_c"]
                   for rails in zip(*supplies.values(), strict=True)]
        return {"corners": corners}

    def test_g75_requires_each_requested_unit_exactly_once(self):
        corners = self.grid()["corners"]
        self.assertEqual(len(summarize.static_rows({"corners": corners})), 300)
        # Losing a whole process leaves four codes at every remaining condition.
        with self.assertRaisesRegex(ValueError, "incomplete G75 grid"):
            summarize.static_rows({"corners": [c for c in corners if c["process"] != "ss"]})
        with self.assertRaisesRegex(ValueError, "duplicate G75 row"):
            summarize.static_rows({"corners": corners[:-1] + corners[:1]})

    def test_g75_status_distinguishes_ungraded_from_limit_miss(self):
        report = self.grid()
        corner = next(c for c in report["corners"]
                      if summarize.condition(c) == summarize.NOMINAL
                      and summarize.code_of(c["supply_v"]) == 1)
        card = corner["measurements"][0]
        for target in (card, corner):
            for status in ("inconclusive", "error"):
                with self.subTest(status=status, name=target.get("name")):
                    target["status"] = status
                    with self.assertRaisesRegex(ValueError, "ungraded"):
                        summarize.static_rows(report)
                    target["status"] = "pass"
        corner["status"] = "fail"
        card.update(status="fail", value=0.5)
        grade = summarize.grade_static(summarize.static_rows(report))
        self.assertEqual(grade["per_code"]["1"]["e1_passing"], 74)

    def test_nominal_readers_require_measured_values_at_nominal(self):
        for name, reader in (("dc-nominal", summarize.nominal_rows),
                             ("aligned", lambda r: summarize.grade_transient(
                                 r, gb.prbs_bits(), "aligned"))):
            report = summarize.read(gb.HERE / "results" / f"report-{name}.json.gz")
            (corner,) = report["corners"]
            for fields, key, value in ((corner, "process", "ss"),
                                       (corner, "temperature_c", 125),
                                       (corner["supply_v"], "VVCCD", 1.62),
                                       (corner["supply_v"], "VVDDIO", 2.97)):
                with self.subTest(report=name, field=key):
                    original = fields[key]
                    fields[key] = value
                    with self.assertRaisesRegex(ValueError, "expected nominal"):
                        reader(report)
                    fields[key] = original
            card = corner["measurements"][0]
            for target in (card, corner):
                with self.subTest(report=name, measurement=target.get("name")):
                    target["status"] = "inconclusive"
                    with self.assertRaisesRegex(ValueError, "ungraded"):
                        reader(report)
                    target["status"] = "pass"
            self.assertTrue(reader(report))

    def test_transient_rejects_old_strobe_or_wrong_variant(self):
        results = gb.HERE / "results"
        bits = gb.prbs_bits()
        for variant in gb.VARIANTS:
            with self.subTest(variant=variant):
                old = summarize.read(results / "fixed-360ps" / f"report-{variant}.json.gz")
                with self.assertRaisesRegex(ValueError, f"{variant}_[0-9]+ps"):
                    summarize.grade_transient(old, bits, variant)
        # These legs share the same latency, but reversing the tap changes the DUT.
        tapinv = summarize.read(results / "report-tapinv.json.gz")
        with self.assertRaisesRegex(ValueError, "aligned_470ps"):
            summarize.grade_transient(tapinv, bits, "aligned")

    def test_non_positive_v_od_is_graded_not_raised(self):
        good = {f"{q}_{k}": x for k in gb.INSTANCES
                for q, x in (("v_od", 0.35), ("v_os", 1.25))}
        rows = {(summarize.NOMINAL, c): dict(good) for c in gb.CODES}
        rows[(summarize.NOMINAL, 3)].update(v_od_a1=-0.001, v_od_o0=0.0)
        out = summarize.grade_static(rows)
        entry = out["per_code"]["3"]
        self.assertEqual(entry["boost_db"]["undefined"], 1)
        self.assertEqual(entry["e1_passing"], 0)
        self.assertEqual(entry["d3_range_passing"], 0)
        self.assertEqual(out["conditions_where_code3_reaches_2db"], 0)
        self.assertEqual(out["v_od_not_positive"][0]["instances"], ["a1", "o0"])

    def test_boost_undefined_everywhere(self):
        span = summarize.span([(None, summarize.NOMINAL)])
        self.assertEqual((span["min"], span["undefined"]), (None, 1))


if __name__ == "__main__":
    unittest.main()
