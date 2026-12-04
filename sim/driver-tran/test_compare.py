"""Regression cases for the pre/post-isolation pairing (issue #179)."""

import contextlib
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest import mock

from compare_isolation import main as compare_main
from summarize import read_json

HERE = Path(__file__).resolve().parent
BEFORE = HERE / "results/r2/fleet-attempt/report-1g.json.gz"
AFTER = HERE / "results/r3-isolation/report-1g.json.gz"
REPHASE_DIR = HERE / "results/r3-isolation/rephase-409ps"
R2_REQUEST = HERE / "results/r2/fleet-attempt/request-1g.json"
NOMINAL = "tt/27C/1.80/3.30"
RESERVED_LABELS = ("before", "condition", "height_delta_v", "width_delta_s")


class PairingTests(unittest.TestCase):
    def run_compare(self, after_report, extra_args=(), before_report=BEFORE):
        with tempfile.TemporaryDirectory() as tmp:
            out_path = Path(tmp) / "out.json"
            argv = [str(before_report), str(after_report), str(out_path), *extra_args]
            compare_main(argv)
            return json.loads(out_path.read_text())

    def test_self_pair_reproduces_before_counts_with_zero_deltas(self):
        result = self.run_compare(BEFORE)
        before_receipt = read_json(HERE / "results/r2/fleet-attempt/batch-receipt-1g.json")
        self.assertEqual(result["pairing"]["request_sha256"], {
            "before": before_receipt["request_sha256"],
            "after": before_receipt["request_sha256"],
        })
        self.assertTrue(result["pairing"]["shared_request"])
        self.assertEqual(result["pairing"]["sample_phase_s"],
                         {"before": 3.6e-10, "after": 3.6e-10})
        before = result["per_leg"]["before"]
        self.assertEqual(before["E5_row"], {"fail": 75})
        self.assertEqual(before["E5_edges"], {"in band": 3331, "below 100 ps": 5180,
                                              "above 400 ps": 475, "unmeasurable": 614})
        self.assertEqual(before["E9_height"], {"pass": 73, "fail": 2})
        self.assertEqual(before["E9_width"], {"pass": 75})
        summary = result["e5_edge_summary"]
        self.assertEqual(summary["measured_in_both"], 8986)
        self.assertEqual(summary["new_misses"], 0)
        self.assertEqual(summary["delta_ps"]["min"], 0.0)
        self.assertEqual(result["e9_deltas"]["height_v"]["max"], 0.0)
        self.assertEqual(result["e9_deltas"]["width_s"]["max"], 0.0)

    def test_rephased_pairing_records_per_leg_request_sha256_and_phase(self):
        before_receipt = read_json(HERE / "results/r2/fleet-attempt/batch-receipt-1g.json")
        rephase_receipt = read_json(REPHASE_DIR / "batch-receipt-1g.json")
        result = self.run_compare(
            REPHASE_DIR / "report-1g.json.gz",
            extra_args=[
                "--request", str(REPHASE_DIR / "request-1g.json"),
                "--meta", str(REPHASE_DIR / "stim_meta_1g.json"),
                "--after-label", "after_409ps",
            ],
        )
        self.assertEqual(result["pairing"]["request_sha256"], {
            "before": before_receipt["request_sha256"],
            "after_409ps": rephase_receipt["request_sha256"],
        })
        self.assertFalse(result["pairing"]["shared_request"])
        self.assertEqual(result["pairing"]["sample_phase_s"],
                         {"before": 3.6e-10, "after_409ps": 4.09e-10})

    def test_request_regenerated_after_its_first_read_keeps_the_graded_digest(self):
        before_receipt = read_json(HERE / "results/r2/fleet-attempt/batch-receipt-1g.json")
        rephased_request = (REPHASE_DIR / "request-1g.json").read_bytes()
        with tempfile.TemporaryDirectory() as tmp:
            after_request = Path(tmp) / "request-1g.json"
            after_request.write_bytes(R2_REQUEST.read_bytes())
            regenerations = []
            real_read_json = read_json

            def read_then_regenerate(path):
                parsed = real_read_json(path)
                if Path(path) == after_request and not regenerations:
                    after_request.write_bytes(rephased_request)
                    regenerations.append(path)
                return parsed

            with mock.patch("compare_isolation.read_json", read_then_regenerate):
                result = self.run_compare(BEFORE, extra_args=["--request", str(after_request)])
            self.assertEqual(len(regenerations), 1)
        self.assertEqual(result["pairing"]["request_sha256"], {
            "before": before_receipt["request_sha256"],
            "after": before_receipt["request_sha256"],
        })
        self.assertTrue(result["pairing"]["shared_request"])

    def test_before_leg_phase_is_pinned_to_the_archived_r2_meta(self):
        # Stand in for a re-phased live bench (gen_bench.py --sample-phase-ps
        # 409 run in sim/driver-tran/): the live default meta now says 409 ps.
        # Self-paired on defaults, the before leg must keep reporting the
        # archived r2 phase beside its pinned request hash, never the live one.
        with tempfile.TemporaryDirectory() as tmp:
            out_path = Path(tmp) / "out.json"
            with mock.patch("compare_isolation.LIVE_META",
                            REPHASE_DIR / "stim_meta_1g.json"):
                compare_main([str(BEFORE), str(BEFORE), str(out_path)])
            result = json.loads(out_path.read_text())
        before_receipt = read_json(HERE / "results/r2/fleet-attempt/batch-receipt-1g.json")
        self.assertEqual(result["pairing"]["request_sha256"]["before"],
                         before_receipt["request_sha256"])
        self.assertEqual(result["pairing"]["sample_phase_s"],
                         {"before": 3.6e-10, "after": 4.09e-10})

    def test_synthetic_edge_and_height_changes_are_counted(self):
        report = read_json(BEFORE)
        corner = next(c for c in report["corners"] if c["temperature_c"] == 27
                      and c["process"] == "tt"
                      and c["supply_v"] == {"VVCCD": 1.8, "VVDDIO": 3.3})
        edge_seen = height_seen = width_seen = False
        for card in list(corner["measurements"]):
            if card["name"] == "seq.m_e5_pr133":
                # 500 ps keeps the recorded crossings in window but leaves the band.
                card["value"] = 5e-10
                edge_seen = True
            if card["name"] == "seq.m_eye_h_v":
                card["value"] += 0.01
                height_seen = True
            if card["name"] == "seq.m_eye_w_s":
                corner["measurements"].remove(card)
                width_seen = True
        self.assertTrue(edge_seen and height_seen and width_seen)
        with tempfile.TemporaryDirectory() as tmp:
            mutated = Path(tmp) / "mutated.json"
            mutated.write_text(json.dumps(report))
            result = self.run_compare(mutated)
        self.assertEqual(result["e5_edge_transitions"].get("pass->slow"), 1)
        self.assertEqual(result["e5_edge_summary"]["new_misses"], 1)
        cond = next(c for c in result["conditions"] if c["condition"] == NOMINAL)
        # Missing width leaves width_delta_s unreported without suppressing height_delta_v.
        self.assertIsNone(cond["width_delta_s"])
        self.assertAlmostEqual(cond["height_delta_v"], 0.01, places=12)
        self.assertEqual(result["e9_deltas"]["height_v"]["count"], 75)
        self.assertEqual(result["e9_deltas"]["width_s"]["count"], 74)

    def drop_card(self, name):
        # BEFORE with one card dropped at the nominal corner, derived cards kept.
        report = read_json(BEFORE)
        corner = next(c for c in report["corners"] if c["temperature_c"] == 27
                      and c["process"] == "tt"
                      and c["supply_v"] == {"VVCCD": 1.8, "VVDDIO": 3.3})
        cards = [m for m in corner["measurements"] if m["name"] == name]
        self.assertEqual(len(cards), 1)
        corner["measurements"].remove(cards[0])
        return report, corner

    def test_missing_height_sample_leaves_height_inconclusive_and_width_kept(self):
        report, corner = self.drop_card("seq.m_eh")
        # The derived eye card is present; only its supporting sample is gone.
        self.assertTrue(any(m["name"] == "seq.m_eye_h_v"
                            for m in corner["measurements"]))
        with tempfile.TemporaryDirectory() as tmp:
            mutated = Path(tmp) / "mutated.json"
            mutated.write_text(json.dumps(report))
            result = self.run_compare(mutated)
        cond = next(c for c in result["conditions"] if c["condition"] == NOMINAL)
        self.assertIsNone(cond["after"]["eye_height_v"])
        self.assertEqual(cond["after"]["eye_height_row"], "inconclusive")
        self.assertIsNone(cond["height_delta_v"])
        self.assertEqual(cond["after"]["e9_row"], "inconclusive")
        # Width keeps its grade and delta.
        self.assertEqual(cond["after"]["eye_width_row"], "pass")
        self.assertEqual(cond["width_delta_s"], 0.0)
        self.assertEqual(result["per_leg"]["after"]["E9_height"],
                         {"pass": 72, "fail": 2, "inconclusive": 1})
        self.assertEqual(result["e9_deltas"]["height_v"]["count"], 74)
        self.assertEqual(result["e9_deltas"]["width_s"]["count"], 75)

    def test_missing_crossing_phase_leaves_width_inconclusive_and_height_kept(self):
        report, corner = self.drop_card("seq.m_phase_first")
        # The derived eye card is present; only its supporting phase is gone.
        self.assertTrue(any(m["name"] == "seq.m_eye_w_s"
                            for m in corner["measurements"]))
        with tempfile.TemporaryDirectory() as tmp:
            mutated = Path(tmp) / "mutated.json"
            mutated.write_text(json.dumps(report))
            result = self.run_compare(mutated)
        cond = next(c for c in result["conditions"] if c["condition"] == NOMINAL)
        self.assertIsNone(cond["after"]["eye_width_s"])
        self.assertEqual(cond["after"]["eye_width_row"], "inconclusive")
        self.assertIsNone(cond["width_delta_s"])
        self.assertEqual(cond["after"]["e9_row"], "inconclusive")
        # Height keeps its grade and delta.
        self.assertEqual(cond["after"]["eye_height_row"], "pass")
        self.assertEqual(cond["height_delta_v"], 0.0)
        self.assertEqual(result["per_leg"]["after"]["E9_width"],
                         {"pass": 74, "inconclusive": 1})
        self.assertEqual(result["e9_deltas"]["height_v"]["count"], 75)
        self.assertEqual(result["e9_deltas"]["width_s"]["count"], 74)

    def test_failed_step_grades_from_absent_evidence_despite_stale_cards(self):
        report = read_json(BEFORE)
        corner = next(c for c in report["corners"] if c["temperature_c"] == 27
                      and c["process"] == "tt"
                      and c["supply_v"] == {"VVCCD": 1.8, "VVDDIO": 3.3})
        corner["steps"] = [{"name": "seq", "kind": "tran", "status": "failed"}]
        self.assertTrue(any(m["name"] == "seq.m_pw_analog_mw" and isinstance(m["value"], float)
                            for m in corner["measurements"]))
        with tempfile.TemporaryDirectory() as tmp:
            mutated = Path(tmp) / "mutated.json"
            mutated.write_text(json.dumps(report))
            result = self.run_compare(mutated)
        after = next(c for c in result["conditions"] if c["condition"] == NOMINAL)["after"]
        self.assertFalse(after["step_ok"])
        self.assertEqual(after["e5_edges"], {"pass": 0, "fast": 0, "slow": 0, "missing": 128})
        self.assertEqual(after["e5_row"], "inconclusive")
        self.assertIsNone(after["eye_height_v"])
        self.assertEqual(after["eye_height_row"], "inconclusive")
        self.assertIsNone(after["eye_width_s"])
        self.assertEqual(after["eye_width_row"], "inconclusive")
        self.assertEqual(after["e9_row"], "inconclusive")
        self.assertIsNone(after["eye_centre_ps"])
        self.assertIsNone(after["power_mw"])
        self.assertEqual(result["per_leg"]["after"]["failed_steps"], 1)

    def test_all_failed_leg_reports_null_eye_minima_and_corners(self):
        report = read_json(BEFORE)
        for corner in report["corners"]:
            corner["steps"] = [{"name": "seq", "kind": "tran", "status": "failed"}]
        with tempfile.TemporaryDirectory() as tmp:
            mutated = Path(tmp) / "mutated.json"
            mutated.write_text(json.dumps(report))
            result = self.run_compare(mutated)
        after = result["per_leg"]["after"]
        self.assertEqual(after["failed_steps"], 75)
        self.assertIsNone(after["min_eye_height_v"])
        self.assertIsNone(after["min_eye_height_corner"])
        self.assertIsNone(after["min_eye_width_s"])
        self.assertIsNone(after["min_eye_width_corner"])
        before = result["per_leg"]["before"]
        self.assertEqual(before["min_eye_height_v"], 0.1011621)
        self.assertEqual(before["min_eye_height_corner"], "sf/-40C/1.62/2.97")
        self.assertEqual(before["min_eye_width_s"], 9.08285e-10)
        self.assertEqual(before["min_eye_width_corner"], "sf/-40C/1.62/2.97")

    def test_renamed_step_grades_when_matched_and_fails_on_mismatch(self):
        req = read_json(HERE / "request-1g.json")
        req["analysis_steps"][0]["name"] = "tran_seq"
        rep = read_json(BEFORE)
        for corner in rep["corners"]:
            for s in corner["steps"]:
                s["name"] = "tran_seq"
            for m in corner["measurements"]:
                if m["name"].startswith("seq."):
                    m["name"] = "tran_seq." + m["name"][4:]
        with tempfile.TemporaryDirectory() as tmp:
            req_path = Path(tmp) / "req.json"
            rep_path = Path(tmp) / "rep.json"
            req_path.write_text(json.dumps(req))
            rep_path.write_text(json.dumps(rep))
            matched = self.run_compare(
                rep_path,
                extra_args=["--before-request", str(req_path), "--request", str(req_path)],
                before_report=rep_path,
            )
            self.assertEqual(matched["per_leg"]["after"]["E9_height"], {"pass": 73, "fail": 2})
            self.assertEqual(matched["per_leg"]["after"]["E9_width"], {"pass": 75})
            with self.assertRaises(ValueError):
                self.run_compare(BEFORE, extra_args=["--request", str(req_path)])

    def test_leg_with_a_missing_condition_is_rejected(self):
        report = read_json(BEFORE)
        report["corners"] = report["corners"][1:]
        with tempfile.TemporaryDirectory() as tmp:
            mutated = Path(tmp) / "mutated.json"
            mutated.write_text(json.dumps(report))
            with self.assertRaises(ValueError):
                self.run_compare(mutated)

    def test_extra_supply_value_on_either_rail_is_rejected_before_writing(self):
        for rail in ("VVCCD", "VVDDIO"):
            for flag in ("--request", "--before-request"):
                with self.subTest(rail=rail, flag=flag), tempfile.TemporaryDirectory() as tmp:
                    req = read_json(HERE / "request-1g.json")
                    req["corners"]["supply_v"][rail].append(1.7)
                    req_path = Path(tmp) / "req.json"
                    out_path = Path(tmp) / "out.json"
                    req_path.write_text(json.dumps(req))
                    with self.assertRaises(ValueError):
                        compare_main([str(BEFORE), str(BEFORE), str(out_path),
                                      flag, str(req_path)])
                    self.assertFalse(out_path.exists())

    def test_request_grid_other_than_g75_is_rejected(self):
        single = read_json(HERE / "request-nominal-1g.json")
        repeated = read_json(HERE / "request-1g.json")
        repeated["corners"]["supply_v"]["VVCCD"] = [1.8] * 5
        repeated["corners"]["supply_v"]["VVDDIO"] = [3.3] * 5
        for label, req in (("single tuple", single), ("repeated tuple", repeated)):
            with self.subTest(label=label), tempfile.TemporaryDirectory() as tmp:
                req_path = Path(tmp) / "req.json"
                out_path = Path(tmp) / "out.json"
                req_path.write_text(json.dumps(req))
                with self.assertRaises(ValueError):
                    compare_main([str(BEFORE), str(BEFORE), str(out_path),
                                  "--request", str(req_path)])
                self.assertFalse(out_path.exists())

    def test_reserved_after_labels_fail_with_usage_error_before_reading_or_writing(self):
        for label in RESERVED_LABELS:
            with self.subTest(label=label), tempfile.TemporaryDirectory() as tmp:
                out_path = Path(tmp) / "out.json"
                stderr = io.StringIO()
                with (
                    mock.patch("compare_isolation.read_json") as mock_read,
                    contextlib.redirect_stderr(stderr),
                    self.assertRaises(SystemExit) as cm,
                ):
                    compare_main([
                        str(BEFORE),
                        str(AFTER),
                        str(out_path),
                        "--after-label",
                        label,
                    ])
                self.assertEqual(cm.exception.code, 2)
                mock_read.assert_not_called()
                self.assertFalse(out_path.exists())
                err = stderr.getvalue()
                self.assertIn("usage:", err.lower())
                self.assertIn(label, err)
                self.assertIn("collide", err.lower())

    def test_custom_after_label_preserves_distinct_legs_and_condition_fields(self):
        result = self.run_compare(AFTER, extra_args=["--after-label", "before_custom"])
        self.assertEqual(set(result["pairing"]["legs"]), {"before", "before_custom"})
        self.assertEqual(set(result["per_leg"]), {"before", "before_custom"})
        self.assertEqual(set(result["nominal_eye_centre_ps"]), {"before", "before_custom"})
        self.assertEqual(result["e5_edge_summary"]["new_misses"], 384)
        self.assertEqual(
            set(result["conditions"][0]),
            {"condition", "before", "before_custom", "height_delta_v", "width_delta_s"},
        )


if __name__ == "__main__":
    unittest.main()
