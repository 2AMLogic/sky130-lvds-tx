"""Regression guard and negative controls for expand-scale.py --check (issue #318).

The committed driver-scale-expanded.spice is what expand-scale.py renders from
design/driver/driver.spice, and --check, the freshness gate ci.yml runs, fails
naming the derived file when either side changes without regeneration. A gate
that only ever passes proves nothing, so each negative control edits a scratch
copy of the two netlists and must see the check fail.
"""

import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO_ROOT = HERE.parents[2]
SCRIPT = HERE / "expand-scale.py"
SRC = "design/driver/driver.spice"
DST = "verification/signoff/lvs/driver-scale-expanded.spice"


def check(root: Path) -> subprocess.CompletedProcess:
    """The gate as ci.yml runs it, with `root` as the repository root."""
    return subprocess.run(
        [sys.executable, "-I", str(SCRIPT), "--check"],
        cwd=root,
        check=False,
        capture_output=True,
        text=True,
    )


def netlist_state(root: Path) -> dict:
    """mtime and bytes of both netlists under `root`: what a rewrite would change."""
    state = {}
    for rel in (SRC, DST):
        path = root / rel
        state[rel] = (path.stat().st_mtime_ns, path.read_bytes())
    return state


class ExpandScaleCheckTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        for rel in (SRC, DST):
            (self.root / rel).parent.mkdir(parents=True)
            shutil.copy(REPO_ROOT / rel, self.root / rel)

    def check_writes_nothing(self, root: Path) -> subprocess.CompletedProcess:
        """Run the check on `root` and fail if it rewrote either netlist."""
        before = netlist_state(root)
        proc = check(root)
        after = netlist_state(root)
        rewritten = [rel for rel in after if after[rel] != before[rel]]
        self.assertEqual(rewritten, [], "--check rewrote a netlist")
        return proc

    def test_committed_reference_is_what_the_script_renders(self):
        proc = self.check_writes_nothing(REPO_ROOT)
        self.assertEqual(proc.returncode, 0, proc.stderr + proc.stdout)

    def test_check_fails_naming_the_reference_when_it_is_stale(self):
        reference = self.root / DST
        reference.write_text(reference.read_text() + "* edited by hand\n")
        proc = self.check_writes_nothing(self.root)
        self.assertNotEqual(proc.returncode, 0)
        self.assertIn(DST, proc.stderr)

    def test_check_fails_naming_the_reference_when_the_driver_changed(self):
        driver = self.root / SRC
        edited, hits = re.subn(
            r"\bL=(\d+)",
            lambda m: f"L={int(m.group(1)) + 1}",
            driver.read_text(),
            count=1,
        )
        self.assertEqual(hits, 1, "driver.spice has no L= parameter left to edit")
        driver.write_text(edited)
        proc = self.check_writes_nothing(self.root)
        self.assertNotEqual(proc.returncode, 0)
        self.assertIn(DST, proc.stderr)


if __name__ == "__main__":
    unittest.main()
