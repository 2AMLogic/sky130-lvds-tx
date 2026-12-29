"""Stale SDF-annotated evidence must fail check-sdf-reports.py."""

import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CHECK = ROOT / "verification/signoff/check-sdf-reports.py"


class StaleEvidence(unittest.TestCase):
    def run_check(self, edited=None):
        with tempfile.TemporaryDirectory() as scratch:
            for name in ("manifests", "flow/serializer", "verification/serializer"):
                shutil.copytree(ROOT / name, Path(scratch) / name,
                                ignore=shutil.ignore_patterns(".klt", "__pycache__"))
            if edited:
                target = Path(scratch) / edited
                text = target.read_text()
                # A change that survives JSON re-serialisation, for requests.
                changed = text.replace('"random_seed": 21', '"random_seed": 22')
                target.write_text(changed if changed != text else text + "\n")
            return subprocess.run([sys.executable, "-I", str(CHECK)], cwd=scratch,
                                  capture_output=True, text=True)

    def test_committed_evidence_passes(self):
        result = self.run_check()
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_each_edited_file_fails(self):
        for edited in (
            "verification/serializer/gate-ss_n40C_1v76.report.json",
            "verification/serializer/gate-ff_n40C_1v95.request.json",
            "flow/serializer/serializer_routed.v",
            "flow/serializer/serializer_routed.ss_n40C_1v76.sdf",
            "verification/serializer/negative_control/serializer_routed_broken.v",
        ):
            with self.subTest(edited=edited):
                self.assertEqual(self.run_check(edited).returncode, 1)


if __name__ == "__main__":
    unittest.main()
