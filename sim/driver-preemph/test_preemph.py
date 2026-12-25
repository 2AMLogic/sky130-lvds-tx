"""Unit tests for the pre-emphasis bench generator and grader (issue #334).

  python3 -m unittest discover -s sim/driver-preemph
"""

import re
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
    def test_boost_formula(self):
        self.assertAlmostEqual(summarize.db(0.441, 0.350), 2.007, places=3)

    def test_missing_value_is_refused(self):
        report = {"corners": [{"measurements": [{"name": "v_od_a1"}]}]}
        with self.assertRaises(ValueError):
            summarize.static_rows(report)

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
