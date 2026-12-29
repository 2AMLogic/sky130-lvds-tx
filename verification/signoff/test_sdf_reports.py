"""Stale SDF-annotated evidence must fail check-sdf-reports.py."""

import hashlib
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CHECK = ROOT / "verification/signoff/check-sdf-reports.py"
BENCH = "verification/serializer"


def regenerate_fast_corner(scratch, edit):
    """Apply `edit` to both fast-corner reports' SDF block and repin them."""
    pins = scratch / BENCH / "gate-reports.sha256"
    for stem in ("gate-ff_n40C_1v95", "gate-negative-control-ff_n40C_1v95"):
        path = scratch / BENCH / f"{stem}.report.json"
        before = hashlib.sha256(path.read_bytes()).hexdigest()
        report = json.loads(path.read_text())
        edit(report["environment"]["sdf"])
        path.write_text(json.dumps(report, indent=2) + "\n")
        after = hashlib.sha256(path.read_bytes()).hexdigest()
        pins.write_text(pins.read_text().replace(before, after))


class StaleEvidence(unittest.TestCase):
    def run_check(self, edited=None, mutate=None):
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
            if mutate:
                mutate(Path(scratch))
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
            "verification/serializer/test_serializer.py",
            "flow/serializer/serializer_routed.ss_n40C_1v76.sdf",
            "verification/serializer/negative_control/serializer_routed_broken.v",
        ):
            with self.subTest(edited=edited):
                self.assertEqual(self.run_check(edited).returncode, 1)

    def test_slow_sdf_at_fast_corner_fails_after_regeneration(self):
        def swap(scratch):
            flow = scratch / "flow/serializer"
            fast = flow / "serializer_routed.ff_n40C_1v95.sdf"
            shutil.copyfile(flow / "serializer_routed.ss_n40C_1v76.sdf", fast)
            digest = "sha256:" + hashlib.sha256(fast.read_bytes()).hexdigest()
            regenerate_fast_corner(
                scratch, lambda sdf: sdf["file"].update(sha256=digest))

        result = self.run_check(mutate=swap)
        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        self.assertIn("SDF is not the ff_n40C_1v95 file", result.stdout)
        self.assertNotIn("bytes differ", result.stdout)

    def test_wrong_triplet_fails_after_regeneration(self):
        result = self.run_check(mutate=lambda scratch: regenerate_fast_corner(
            scratch, lambda sdf: sdf.update(corner="max")))
        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        self.assertIn("SDF triplet is not `min`", result.stdout)
        self.assertNotIn("bytes differ", result.stdout)


if __name__ == "__main__":
    unittest.main()
