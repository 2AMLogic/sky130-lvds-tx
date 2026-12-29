"""Check that both P4a rows require reporting the pad junctions in #211."""

import unittest
from pathlib import Path

SPEC = Path(__file__).resolve().parents[2] / "spec"
RECORD = SPEC / "decision-records/DR-008-unpowered-behaviour-fail-safe-well-biasing.md"


class P4aSpecScopeTests(unittest.TestCase):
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

    def test_pad_junctions_require_reporting_even_without_forward_bias(self):
        for path in (SPEC / "target-spec.md", RECORD):
            with self.subTest(path=path.name):
                requirement = self.limit_cell(path)
                self.assertIn("For each listed device, report", requirement)
                self.assertIn(
                    "including junctions at zero or reverse bias", requirement
                )
                self.assertNotIn("conduct appreciably", requirement)
                self.assertIn("0.3 V forward", requirement)
                for junction_class in (
                    "p+/n-well",
                    "n-well/p-substrate",
                    "n+/p-substrate",
                ):
                    self.assertIn(junction_class, requirement)
                for device in (
                    "XMSNA",
                    "XMSNB",
                    "XMBTA",
                    "XMBTB",
                    "XMBN1",
                    "XMBN2",
                    "XMQTA",
                    "XMQTB",
                    "XD1",
                    "XMESD",
                ):
                    self.assertIn(f"`{device}`", requirement)
