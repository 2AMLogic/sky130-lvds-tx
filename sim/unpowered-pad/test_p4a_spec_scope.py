"""Check the unpowered-pad requirements and archived evidence cited in DR-008."""

import gzip
import json
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
SPEC = HERE.parents[1] / "spec"
RECORD = SPEC / "decision-records/DR-008-unpowered-behaviour-fail-safe-well-biasing.md"
RESULTS = HERE / "results"
TRACE = RESULTS / "issue-177/trace/request-trace-b/report.json"


class UnpoweredPadSpecTests(unittest.TestCase):
    def limit_cell(self, path, row):
        rows = [
            line
            for line in path.read_text(encoding="utf-8").splitlines()
            if line.startswith(f"| {row} |")
        ]
        self.assertEqual(len(rows), 1, path)
        return rows[0].split("|")[3].strip()

    def test_target_and_decision_record_apply_the_same_p4a_requirement(self):
        self.assertEqual(
            self.limit_cell(SPEC / "target-spec.md", "P4a"),
            self.limit_cell(RECORD, "P4a"),
        )

    def test_p4a_names_all_junction_classes_and_all_switches(self):
        requirement = self.limit_cell(SPEC / "target-spec.md", "P4a")
        self.assertIn(
            "p+/n-well, n-well/p-substrate and n+/p-substrate junction", requirement
        )
        self.assertIn("(switches, well-switch", requirement)
        self.assertIn("0.3 V forward", requirement)

    def test_p4_summary_reports_the_resize_failure(self):
        target = (SPEC / "target-spec.md").read_text(encoding="utf-8")
        summary = next(
            line for line in target.splitlines() if line.startswith("| `DR-008` |")
        )
        self.assertIn("P4 FAIL on the #166 resize", summary)
        self.assertNotIn("met by", summary)
        self.assertNotIn("meets P4", summary)

    def test_p4b_uses_the_shared_well_reference_in_both_tables(self):
        for path in (SPEC / "target-spec.md", RECORD):
            requirement = self.limit_cell(path, "P4b")
            self.assertIn("within 0.3 V of max(VCCD, PADP, PADN)", requirement)

        bench = (HERE / "tb_unpowered.spice").read_text(encoding="utf-8")
        self.assertIn(
            "BVREFMAX VREFMAX 0 V = max(v(VCCD), max(v(PADP), v(PADN)))", bench
        )

    def test_decision_records_positive_forward_bias_within_the_screen(self):
        sweep = RESULTS / "issue-166-merged/resized-sweep-b.json.gz"
        with gzip.open(sweep, "rt", encoding="utf-8") as stream:
            report = json.load(stream)
        corner = next(c for c in report["corners"] if c["corner_id"] == "fs/novdd/125C")
        probe = next(m for m in corner["measurements"] if m["name"] == "ja_main_mspa_d")
        self.assertGreater(probe["value"], 0)
        self.assertLessEqual(probe["value"], 0.3)
        self.assertEqual(probe["status"], "pass")

        decision = RECORD.read_text(encoding="utf-8").split("\n2. **Gate tracking", 1)[0]
        self.assertIn(f"{probe['value']:+.6f} V", decision)
        self.assertIn("≤ 0.3 V", decision)
        self.assertNotIn("never forward-biases", decision)

    def test_gate_tracking_accounts_for_measured_pad_current(self):
        report = json.loads(TRACE.read_text(encoding="utf-8"))
        corner = next(c for c in report["corners"] if c["corner_id"] == "fs/novdd/125C")
        probe = next(m for m in corner["measurements"] if m["name"] == "t_main_mspa_hi")
        self.assertEqual(probe["status"], "pass")
        self.assertGreater(probe["value"], 0)

        record = RECORD.read_text(encoding="utf-8")
        tracking = record.split("\n2. **Gate tracking", 1)[1].split("\n3.", 1)[0]
        self.assertIn("higher of the pad and TOP", tracking)
        self.assertIn(f"{probe['value'] * 1e6:.2f} µA", tracking)
        self.assertNotIn("path is open", tracking)
        source = record.split("\n4. **", 1)[1].split("\n5.", 1)[0]
        self.assertIn("`XMQTA`/`XMQTB`", source)
        self.assertNotIn("no DC path", source)

    def test_p4_budget_includes_the_measured_well_switch_channel_current(self):
        report = json.loads(TRACE.read_text(encoding="utf-8"))
        corner = next(c for c in report["corners"] if c["corner_id"] == "ff/novdd/-40C")
        self.assertEqual(corner["status"], "pass")
        readings = {m["name"]: m["value"] for m in corner["measurements"]}
        current_ua = 1e6 * sum(
            readings[f"t_{slice_name}_mwpa_hi"]
            for slice_name in ("main", "e0", "e1a", "e1b")
        )
        dut = next(
            entry["sha256"]
            for entry in report["environment"]["netlist_closure"]
            if entry["path"] == "design/lvds_tx_analog.spice"
        )

        record = RECORD.read_text(encoding="utf-8")
        budget = record.split("\n5. **The ESD network**", 1)[1].split("\n6.", 1)[0]
        evidence = record.split("### P4 current evidence", 1)[1].split("\n### ", 1)[0]
        self.assertIn("channel current through the shared well", budget)
        self.assertIn(f"{current_ua:.2f} µA", evidence)
        self.assertIn(dut[:8], evidence)
