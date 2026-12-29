"""Check that both specs describe P4a reporting and P4b well tracking."""

import unittest
from pathlib import Path

SPEC = Path(__file__).resolve().parents[2] / "spec"
RECORD = SPEC / "decision-records/DR-008-unpowered-behaviour-fail-safe-well-biasing.md"


class UnpoweredPadSpecTests(unittest.TestCase):
    def limit_cell(self, path, row="P4a"):
        rows = [
            line
            for line in path.read_text(encoding="utf-8").splitlines()
            if line.startswith(f"| {row} |")
        ]
        self.assertEqual(len(rows), 1, path)
        return rows[0].split("|")[3].strip()

    def test_target_and_decision_record_apply_the_same_requirement(self):
        for row in ("P4a", "P4b"):
            with self.subTest(row=row):
                self.assertEqual(
                    self.limit_cell(SPEC / "target-spec.md", row),
                    self.limit_cell(RECORD, row),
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
                self.assertIn(
                    "four isolation-gate control inverters "
                    "(outputs `GIM`, `GIE`, `GIN` and `GIX`)",
                    requirement,
                )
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
                    "XMNS",
                    "XMQTA",
                    "XMQTB",
                    "XD1",
                    "XMESD",
                ):
                    self.assertIn(f"`{device}`", requirement)

    def test_p4b_well_tracking_uses_both_pads_and_vccd(self):
        for path in (SPEC / "target-spec.md", RECORD):
            with self.subTest(path=path.name):
                self.assertIn(
                    "within 0.3 V of `max(VCCD, VPADP, VPADN)`",
                    self.limit_cell(path, "P4b"),
                )
