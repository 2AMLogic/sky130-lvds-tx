"""Check that both specs carry the ruled P4a junction scope (issue #211)."""

import unittest
from pathlib import Path

SPEC = Path(__file__).resolve().parents[2] / "spec"
RECORD = SPEC / "decision-records/DR-008-unpowered-behaviour-fail-safe-well-biasing.md"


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
