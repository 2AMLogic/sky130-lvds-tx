"""Check the P4a scope and the archived evidence cited in DR-008."""

import gzip
import json
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
SPEC = HERE.parents[1] / "spec"
RECORD = SPEC / "decision-records/DR-008-unpowered-behaviour-fail-safe-well-biasing.md"
RESULTS = HERE / "results"


class UnpoweredPadSpecTests(unittest.TestCase):
    def limit_cell(self, path):
        rows = [
            line
            for line in path.read_text(encoding="utf-8").splitlines()
            if line.startswith("| P4a |")
        ]
        self.assertEqual(len(rows), 1, path)
        return rows[0].split("|")[3].strip()

    def test_target_and_decision_record_apply_the_same_requirement(self):
        self.assertEqual(
            self.limit_cell(SPEC / "target-spec.md"), self.limit_cell(RECORD)
        )

    def test_p4a_names_all_junction_classes_and_all_switches(self):
        requirement = self.limit_cell(SPEC / "target-spec.md")
        self.assertIn(
            "p+/n-well, n-well/p-substrate and n+/p-substrate junction", requirement
        )
        self.assertIn("(switches, well-switch", requirement)
        self.assertIn("0.3 V forward", requirement)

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

    def test_p4_budget_includes_the_measured_well_switch_channel_current(self):
        trace = RESULTS / "issue-177/trace/request-trace-b/report.json"
        report = json.loads(trace.read_text(encoding="utf-8"))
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
