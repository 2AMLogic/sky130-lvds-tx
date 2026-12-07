"""The committed issue #277 evidence and what the record says of it.

p4a-binding.json and p4a-isocurrent.json are renderings of the reports under
results/issue-277/. These tests fail when either is not what its script
renders from the committed reports, and state the properties DR-011 section
5 and DR-012 argue from, so the records cannot drift from the evidence.
"""

import gzip
import json
import unittest
from pathlib import Path

import p4a_binding_corners as pb
import p4a_isocurrent as pi

HERE = Path(__file__).resolve().parent
RESULTS = HERE / "results" / "issue-277"
POOLED = {
    "ja_tg_m": ("ja_tg_m_gpa", "ja_tg_m_gpb", "ja_tg_m_pma", "ja_tg_m_pmb"),
    "ja_tgn_m": ("ja_tgn_m_gpa", "ja_tgn_m_gpb", "ja_tgn_m_pma", "ja_tgn_m_pmb"),
    "ja_tg_e": ("ja_tg_e_xpa", "ja_tg_e_xpb", "ja_tg_e_pea", "ja_tg_e_peb"),
    "ja_tgn_e": ("ja_tgn_e_xpa", "ja_tgn_e_xpb", "ja_tgn_e_pea", "ja_tgn_e_peb"),
    "ja_ntg_m": ("ja_ntg_nm_gna", "ja_ntg_nm_gnb", "ja_ntg_nm_nma", "ja_ntg_nm_nmb"),
    "ja_ntgn_m": (
        "ja_ntgn_nm_gna",
        "ja_ntgn_nm_gnb",
        "ja_ntgn_nm_nma",
        "ja_ntgn_nm_nmb",
    ),
    "ja_ntg_e": ("ja_ntg_nx_xna", "ja_ntg_nx_xnb", "ja_ntg_nx_nea", "ja_ntg_nx_neb"),
    "ja_ntgn_e": (
        "ja_ntgn_nx_xna",
        "ja_ntgn_nx_xnb",
        "ja_ntgn_nx_nea",
        "ja_ntgn_nx_neb",
    ),
    "ja_mpx_t": ("ja_mpx_t_main", "ja_mpx_t_e0", "ja_mpx_t_e1a", "ja_mpx_t_e1b"),
    "ja_mpx_v": ("ja_mpx_v_main", "ja_mpx_v_e0", "ja_mpx_v_e1a", "ja_mpx_v_e1b"),
    "ja_mpx_n": ("ja_mpx_n_main", "ja_mpx_n_e0", "ja_mpx_n_e1a", "ja_mpx_n_e1b"),
}


def load(name):
    with gzip.open(RESULTS / name, "rt", encoding="utf-8") as handle:
        return json.load(handle)


class BindingCornerEvidenceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = pb.render()

    def test_committed_binding_json_is_the_rendering_of_the_committed_reports(self):
        self.assertEqual(
            (RESULTS / "p4a-binding.json").read_bytes(), pb.render_bytes(self.data)
        )

    def test_every_probe_has_a_binding_corner_at_a_converged_unit_and_the_open_units_are_listed(
        self,
    ):
        for sweep in pb.SWEEPS:
            s = self.data[sweep]
            self.assertEqual(s["valueless"], 0)
            self.assertEqual(len(s["probes"]), 122)
            self.assertEqual(len(s["converged"]) + len(s["open"]), s["unit_count"])
            for probe in s["probes"]:
                self.assertIsNotNone(
                    probe["binding"], f"{sweep} {probe['probe']}: no converged unit"
                )
                self.assertIn(probe["binding"]["corner"], s["converged"])
                self.assertEqual(
                    probe["binding"]["status"],
                    "pass",
                    f"{sweep} {probe['probe']} fails where it converged",
                )
            for unit in s["open"]:
                self.assertIn("nonconvergence", unit["diagnostics"])

    def test_the_open_corners_are_the_m40_axis_and_two_125c_units(self):
        self.assertEqual(
            sorted(u["corner"] for u in self.data["sweep-a"]["open"]),
            [
                "ff/novdd/-40C",
                "fs/novdd/-40C",
                "sf/novdd/-40C",
                "sf/novdd/125C",
                "ss/novdd/-40C",
                "tt/novdd/-40C",
            ],
        )
        self.assertEqual(
            sorted(u["corner"] for u in self.data["sweep-b"]["open"]),
            [
                "ff/novdd/-40C",
                "fs/novdd/-40C",
                "sf/novdd/-40C",
                "ss/novdd/-40C",
                "ss/novdd/125C",
                "tt/novdd/-40C",
                "tt/novdd/125C",
            ],
        )

    def test_worst_converged_forward_bias_per_class_is_what_dr011_records(self):
        for sweep, probe, value in (
            ("sweep-a", "ja_pre_xpa", 0.0556612),
            ("sweep-b", "ja_main_mspa_d", 0.247153),
        ):
            worst = max(
                (p for p in self.data[sweep]["probes"] if p["class"] == "p+/n-well"),
                key=lambda p: p["binding"]["value"],
            )
            self.assertEqual(worst["probe"], probe)
            self.assertAlmostEqual(worst["binding"]["value"], value, places=6)
        for sweep in pb.SWEEPS:
            for jclass in ("n+/p-substrate", "n-well/p-substrate"):
                worst = max(
                    (p for p in self.data[sweep]["probes"] if p["class"] == jclass),
                    key=lambda p: p["binding"]["value"],
                )
                self.assertLess(worst["binding"]["value"], 1e-3, f"{sweep} {jclass}")

    def test_each_pooled_diagnostic_is_the_maximum_of_its_per_pair_probes(self):
        for sweep in pb.SWEEPS:
            for corner in load(f"report-{sweep}.json.gz")["corners"]:
                values = {m["name"]: m["value"] for m in corner["measurements"]}
                for pooled, parts in POOLED.items():
                    self.assertAlmostEqual(
                        values[pooled],
                        max(values[p] for p in parts),
                        delta=1e-4,
                        msg=f"{sweep} {corner['corner_id']} {pooled}",
                    )

    def test_the_ramp_deck_is_unchanged_bit_for_bit(self):
        candidate = load("report-ramp.json.gz")
        baseline = load("baseline/report-ramp.json.gz")
        for c, b in zip(candidate["corners"], baseline["corners"]):
            self.assertEqual(c["corner_id"], b["corner_id"])
            self.assertEqual(c["status"], b["status"])
            self.assertEqual(
                [(m["name"], m["value"]) for m in c["measurements"]],
                [(m["name"], m["value"]) for m in b["measurements"]],
            )


class DecisionRecordAppendixTests(unittest.TestCase):
    RECORD = HERE / "RECORD.md"
    DR012 = (
        HERE.parent.parent
        / "spec"
        / "decision-records"
        / "DR-012-p4a-forward-limit-isocurrent-bound.md"
    )

    def test_record_addendum_carries_the_binding_corners_of_the_committed_reports(self):
        text = self.RECORD.read_text(encoding="utf-8")
        begin, end = (
            "<!-- p4a_binding_corners.py:begin -->\n",
            "<!-- p4a_binding_corners.py:end -->",
        )
        self.assertEqual(text.count(begin), 1)
        self.assertEqual(text.count(end), 1)
        self.assertEqual(
            text.split(begin)[1].split(end)[0],
            pb.render_markdown_joined(pb.render()) + "\n",
        )

    def test_dr012_appendix_is_the_rendering_of_the_committed_report(self):
        text = self.DR012.read_text(encoding="utf-8")
        begin, end = (
            "<!-- p4a_isocurrent.py:begin -->\n",
            "<!-- p4a_isocurrent.py:end -->",
        )
        self.assertEqual(text.count(begin), 1)
        self.assertEqual(text.count(end), 1)
        self.assertEqual(
            text.split(begin)[1].split(end)[0], pi.render_markdown(pi.analyse()) + "\n"
        )


class IsoCurrentEvidenceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = pi.analyse()

    def test_committed_isocurrent_json_is_the_rendering_of_the_committed_report(self):
        committed = (RESULTS / "p4a-isocurrent.json").read_bytes()
        self.assertEqual(
            committed,
            (json.dumps(self.data, indent=2, ensure_ascii=False) + "\n").encode(
                "utf-8"
            ),
        )

    def test_the_report_is_converged_on_the_p4_grid(self):
        report = load("report-isocurrent.json.gz")
        self.assertEqual(report["status"], "pass")
        self.assertEqual(len(report["corners"]), 10)
        for corner in report["corners"]:
            self.assertEqual(corner["status"], "pass", corner["corner_id"])
            self.assertTrue(all(m["value"] is not None for m in corner["measurements"]))

    def test_every_junction_is_single_exponential_with_its_models_ideality(self):
        for row in self.data["geometries"]:
            tt = row["125c"]["by_process"]["tt"]
            self.assertAlmostEqual(
                tt["n_below"], tt["n_above"], places=2, msg=row["instance"]
            )
            if row["flavour"] == "pfet":
                expected = 1.363
            elif row["flavour"] == "nfet" and "g5v0d10v5" not in row["model"]:
                expected = 1.293
            else:
                expected = 1.077
            self.assertAlmostEqual(
                tt["n_below"], expected, delta=0.01, msg=row["instance"]
            )
            for temperature in ("125c", "-40c"):
                spread = (
                    row[temperature]["i_at_limit_max"]
                    / row[temperature]["i_at_limit_min"]
                )
                self.assertLess(
                    spread,
                    1.5,
                    f"{row['instance']} {temperature}: process spread {spread}",
                )

    def test_no_junction_reaches_the_pad_budget_at_the_limit(self):
        s = self.data["summary"]
        self.assertLess(s["largest_single_junction_a"], pi.BUDGET)
        self.assertLess(s["largest_pair_a"], pi.BUDGET)
        self.assertLess(s["sum_over_pairs_a"], pi.BUDGET)
        self.assertEqual(s["pairs_over_budget"], 0)
        self.assertEqual(s["geometries_over_budget_at_limit"], [])
        self.assertGreater(s["v_at_budget_125c_min"], pi.LIMIT)
        self.assertEqual(s["geometries_over_1ua_at_limit"], ["j4", "j8"])
        self.assertEqual((s["modelled_pairs"], s["unmodelled_pairs"]), (106, 12))

    def test_pair_bounds_sum_members_within_a_process_corner_then_take_the_maximum(
        self,
    ):
        s = self.data["summary"]
        pair = next(
            j
            for j in self.data["junctions"]
            if (j["anode"], j["cathode"]) == ("vssio", "padp")
        )
        # Three j1 diffusions and one each of j2, j3, j4 share this pair (review at b7349a8).
        self.assertEqual(pair["geometries"], ["j1", "j2", "j3", "j4"])
        by_process = {
            process: 3
            * self.data["geometries"][0]["125c"]["by_process"][process]["i_at_limit"]
            + sum(
                self.data["geometries"][k]["125c"]["by_process"][process]["i_at_limit"]
                for k in (1, 2, 3)
            )
            for process in ("ff", "fs", "sf", "ss", "tt")
        }
        self.assertAlmostEqual(
            pair["i_at_limit_125c"], max(by_process.values()), delta=1e-15
        )
        self.assertEqual(pair["binding_process_125c"], "fs")
        self.assertAlmostEqual(pair["i_at_limit_125c_tt"], 2.7047728e-6, delta=1e-12)
        self.assertAlmostEqual(s["largest_pair_a"], 2.717632e-6, delta=1e-12)
        self.assertEqual(s["sum_over_pairs_binding_process"], "ss")
        self.assertAlmostEqual(s["sum_over_pairs_a"], 11.820281325e-6, delta=1e-12)
        self.assertAlmostEqual(s["sum_over_pairs_tt_a"], 11.725322682e-6, delta=1e-12)

    def test_a_shared_pair_reaches_the_iso_current_bias_below_its_largest_member(self):
        s = self.data["summary"]
        # Per diffusion the 1 uA bias is 0.271 V; a pair of parallel diffusions is lower,
        # and the 0.27 V proposal is a per-diffusion bound only (DR-012).
        self.assertGreater(s["v_at_1ua_125c_min"], 0.27)
        self.assertLess(s["pair_v_at_1ua_125c_min"], 0.27)
        self.assertLess(s["pair_v_at_budget_125c_min"], s["v_at_budget_125c_min"])
        self.assertGreater(s["pair_v_at_budget_125c_min"], pi.LIMIT)


if __name__ == "__main__":
    unittest.main()
