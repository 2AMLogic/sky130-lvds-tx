"""The committed issue #277 evidence and what the record says of it.

The binding and iso-current JSON files are renderings of the reports under
results/issue-277/. These tests fail when either is not what its script
renders from the committed reports, and state the properties DR-011 section
5 and DR-012 argue from, so the records cannot drift from the evidence.
"""

import gzip
import hashlib
import json
import shutil
import subprocess
import sys
import tempfile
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

    def test_archived_binding_survives_renamed_live_observers(self):
        # Replay through the command in a checkout whose live observer nodes
        # and requests use the opposite T_MAIN/N_MAIN naming convention.
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            bench = root / "sim" / HERE.name
            bench.mkdir(parents=True)
            (bench / "results").symlink_to(HERE / "results", target_is_directory=True)
            (root / "design").mkdir()
            shutil.copy(RESULTS / "lvds_tx_analog.spice", root / "design")
            stored = (RESULTS / "tb_unpowered.spice").read_text()
            (bench / "tb_unpowered.spice").write_text(stored)
            for name in ("derive_junctions.py", "p4a_binding_corners.py"):
                shutil.copy(HERE / name, bench / name)
            for name in (
                "tb_p4a_junctions.spice",
                "request-sweep-a.json",
                "request-sweep-b.json",
            ):
                live = (RESULTS / name).read_text()
                renamed = (
                    live.replace("JA_MPX_T_MAIN", "SWAP")
                    .replace("JA_MPX_N_MAIN", "JA_MPX_T_MAIN")
                    .replace("SWAP", "JA_MPX_N_MAIN")
                )
                self.assertNotEqual(renamed, live)
                (bench / name).write_text(renamed)
            command = [sys.executable, bench / "p4a_binding_corners.py", "--json"]
            expected = (RESULTS / "p4a-binding.json").read_bytes()
            self.assertEqual(subprocess.check_output(command), expected)
            # A positional change to XTB on the live bench also leaves the archive intact.
            (bench / "tb_unpowered.spice").write_text(
                stored.replace("PADN VCCD", "VCCD PADN")
            )
            self.assertEqual(subprocess.check_output(command), expected)

    def test_archived_binding_refuses_a_changed_snapshot(self):
        with tempfile.TemporaryDirectory() as tmp:
            directory = Path(tmp)
            for name in (
                *pb.OBSERVER_FILES,
                "lvds_tx_analog.spice",
                "request-sweep-a.json",
            ):
                shutil.copy(RESULTS / name, directory / name)
            circuit = directory / "tb_unpowered.spice"
            circuit.write_text(circuit.read_text().replace("PADP PADN", "PADN PADP"))
            with self.assertRaisesRegex(
                ValueError, "tb_unpowered.spice.*netlist closure"
            ):
                pb.binding(
                    RESULTS / "report-sweep-a.json.gz",
                    directory / "request-sweep-a.json",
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

    def test_dr012_labels_geometry_figures_as_per_device_terminal(self):
        # The deck reads each terminal with its multiplicity, so a figure is the
        # total of m parallel copies and must not be attributed to one diffusion.
        label = "per schematic device terminal, including multiplicity"
        rendered = pi.render_markdown(pi.analyse())
        text = " ".join(
            DecisionRecordAppendixTests.DR012.read_text(encoding="utf-8").split()
        )
        for where in (rendered, text):
            self.assertIn(label, where.lower().replace("**", ""))
            for wrong in ("individual diffusion", "per diffusion", "-per-diffusion"):
                self.assertNotIn(wrong, where.lower())
        deck = (HERE / "tb_isocurrent.spice").read_text(encoding="utf-8")
        for name, copies in (("XJ4", 4), ("XJ8", 11)):
            card = next(l for l in deck.splitlines() if l.startswith(name + " "))
            self.assertIn(f"mult={copies} m={copies}", card)

    def test_committed_isocurrent_json_is_the_rendering_of_the_committed_report(self):
        for path, data in (
            (pi.OUTPUT, self.data),
            (
                RESULTS / "p4a-isocurrent.json",
                pi.analyse(pi.TERMINAL_REPORT),
            ),
        ):
            expected = (json.dumps(data, indent=2, ensure_ascii=False) + "\n").encode(
                "utf-8"
            )
            self.assertEqual(path.read_bytes(), expected)

    def test_the_report_is_converged_on_the_p4_grid(self):
        expected_units = {
            (p, t) for p in ("tt", "ff", "fs", "sf", "ss") for t in (-40, 125)
        }
        for path, deck, count in (
            (pi.REPORT, HERE / "tb_isocurrent.spice", 90),
            (pi.TERMINAL_REPORT, RESULTS / "tb_isocurrent.spice", 78),
        ):
            report = pi.load_report(path)
            self.assertEqual(
                hashlib.sha256(deck.read_bytes()).hexdigest(),
                report["environment"]["netlist_sha256"],
            )
            self.assertEqual(report["status"], "pass")
            self.assertEqual(len(report["corners"]), len(expected_units))
            self.assertEqual(
                {(c["process"], c["temperature_c"]) for c in report["corners"]},
                expected_units,
            )
            for corner in report["corners"]:
                self.assertEqual(corner["status"], "pass", corner["corner_id"])
                self.assertEqual(len(corner["measurements"]), count)
                self.assertTrue(
                    all(m["value"] is not None for m in corner["measurements"])
                )

    def test_j14_terminal_control_resolves_source_current_excluded_from_the_fit(self):
        hot = pi.corner_values(pi.load_report(pi.REPORT))[125]
        archived = pi.corner_values(pi.load_report(pi.TERMINAL_REPORT))[125]
        for process, unit in hot.items():
            for v in (25, 30, 35):
                drain, well, source, gate, diode = (
                    unit[f"j14_{net}{v}"]
                    for net in ("drain", "well", "source", "gate", "if")
                )
                self.assertEqual(drain, archived[process][f"j14_i{v}"])
                self.assertAlmostEqual(diode, well, delta=5e-6 * well)
                self.assertAlmostEqual(drain, well + source + gate, delta=5e-6 * drain)
        fs = hot["fs"]
        self.assertAlmostEqual(fs["j14_source30"] * 1e9, 0.343957, places=6)
        self.assertEqual(fs["j14_gate30"], 0.0)
        self.assertAlmostEqual(fs["j14_drain30"] / fs["j14_if30"] - 1, 0.0848, places=4)
        drain_fit = pi.fit(fs["j14_drain25"], 0.25, fs["j14_drain30"], 0.30, 125)
        self.assertAlmostEqual(drain_fit[0], 1.34502, places=5)
        j14_fit = self.data["geometries"][13]["125c"]["by_process"]["fs"]
        self.assertAlmostEqual(j14_fit["n_below"], 1.35931, places=5)

    def test_five_corner_ideality_residuals_are_what_dr012_reports(self):
        fit = self.data["summary"]["ideality_fit_125c"]
        self.assertEqual(fit["combinations"], 130)
        self.assertEqual(fit["outside_tolerance"], [])
        self.assertAlmostEqual(fit["split_max_all_corners"], 0.002626, places=6)
        self.assertAlmostEqual(fit["residual_max_all_corners"], 0.003993, places=6)
        self.assertEqual(fit["split_max_all_corners_at"], "j21 tt")
        self.assertEqual(fit["residual_max_all_corners_at"], "j21 tt")
        spread = max(
            g["125c"]["i_at_limit_max"] / g["125c"]["i_at_limit_min"]
            for g in self.data["geometries"]
        )
        self.assertAlmostEqual(spread, 1.56163, places=5)

    def test_the_cold_fit_is_withheld_where_the_gmin_floor_dominates(self):
        # At -40 C every geometry/corner has a reading within ten floors, so a fit
        # through them is the floor's property (the ESD clamp's 20 uA crossing came out at 4.047 V).
        for row in self.data["geometries"]:
            cold = row["-40c"]
            for process, point in cold["by_process"].items():
                self.assertTrue(point["floor_dominated"], (row["instance"], process))
                for key in ("n_below", "n_above", "n_split", "i_s"):
                    self.assertIsNone(point[key], (row["instance"], process, key))
            self.assertIsNone(cold["v_at_budget"], row["instance"])
            self.assertIsNone(cold["v_at_1ua"], row["instance"])
            # The measured currents are kept.
            self.assertGreater(cold["i_at_limit_min"], 0)
            # The hot readings are far above the floor and keep their fits.
            hot = row["125c"]["by_process"]
            self.assertFalse(any(p["floor_dominated"] for p in hot.values()))

    def test_cold_floor_claim_in_the_records_is_what_the_readings_show(self):
        # DR-012 section 2 says at least one reading per geometry/corner is within
        # ten floors, and that j3 at 0.35 V (12.24 pA, ~35 floors) is not.
        text = DecisionRecordAppendixTests.DR012.read_text(encoding="utf-8")
        text = " ".join(text.split())
        for claim in ("at least one of its three readings", "12.24 pA", "1.02 floors"):
            self.assertIn(claim, text)
        self.assertNotIn("every reading sits within ten times", text)
        record = " ".join((HERE / "RECORD.md").read_text(encoding="utf-8").split())
        self.assertNotIn("every reading is within ten times ngspice", record)
        self.assertNotIn("(readings are within ten times it)", record)
        self.assertAlmostEqual(12.2441e-12 / (pi.GMIN * 0.35), 34.98, places=1)
        self.assertAlmostEqual(
            self.data["geometries"][1]["-40c"]["by_process"]["tt"]["i_at_limit"]
            / (pi.GMIN * 0.30 * 11),
            1.02,
            places=2,
        )

    def test_floor_dominance_threshold(self):
        # j2 (m = 11) reads 3.35 pA: eleven floors of 0.30 pA, so within ten of them.
        self.assertTrue(pi.floor_dominated(3.35e-12, 0.30, 11))
        self.assertFalse(pi.floor_dominated(3.35e-12, 0.30, 1))
        self.assertFalse(pi.floor_dominated(104e-12, 0.30))

    def test_no_junction_reaches_the_pad_budget_at_the_limit(self):
        s = self.data["summary"]
        self.assertLess(s["largest_single_junction_a"], pi.BUDGET)
        self.assertLess(s["largest_pair_a"], pi.BUDGET)
        # The block-wide sum is arithmetic only: it is not a per-pad current.
        self.assertAlmostEqual(s["sum_over_pairs_a"], 11.82e-6, delta=0.005e-6)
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
        self.assertAlmostEqual(s["sum_over_pairs_a"], 11.820280954e-6, delta=1e-12)
        self.assertAlmostEqual(s["sum_over_pairs_tt_a"], 11.725173864e-6, delta=1e-12)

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
