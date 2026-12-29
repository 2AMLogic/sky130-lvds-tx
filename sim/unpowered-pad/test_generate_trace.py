"""Regression guard and negative controls for generate_trace.py --check (#321, #362).

The committed trace_i.spice and tb_unpowered_i.spice are what generate_trace.py
renders from design/lvds_tx_analog.spice and tb_unpowered.spice, and the
committed tb_trace_a.spice and tb_trace_b.spice are what it renders from
tb_sweep_a.spice and tb_sweep_b.spice with the production core include swapped
for the instrumented one. --check, the freshness gate ci.yml runs, fails naming
the stale deck when an input or a deck changes without regeneration. A gate
that only ever passes proves nothing, so each negative control edits a scratch
copy and must see the check fail.

The script resolves its paths from its own location, so a scratch tree carries a
copy of the script beside copies of the files it reads. MEASURED names the design
blocks the script copies into trace_i.spice and SWEEPS names the production
decks it derives a trace deck from; both are stated here rather than read from
the script, so a block or a deck dropped from the script's list fails these
tests.
"""

import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from collections.abc import Callable
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO_ROOT = HERE.parents[1]
DECK_DIR = "sim/unpowered-pad"
SCRIPT = f"{DECK_DIR}/generate_trace.py"
DESIGN = "design/lvds_tx_analog.spice"
BENCH = f"{DECK_DIR}/tb_unpowered.spice"
TRACE = f"{DECK_DIR}/trace_i.spice"
BENCH_I = f"{DECK_DIR}/tb_unpowered_i.spice"
# sweep: (production deck, trace deck the script derives from it)
SWEEPS = {
    "a": (f"{DECK_DIR}/tb_sweep_a.spice", f"{DECK_DIR}/tb_trace_a.spice"),
    "b": (f"{DECK_DIR}/tb_sweep_b.spice", f"{DECK_DIR}/tb_trace_b.spice"),
}
OUTPUTS = (TRACE, BENCH_I, *(trace for _, trace in SWEEPS.values()))
FILES = (SCRIPT, DESIGN, BENCH, *(sweep for sweep, _ in SWEEPS.values()), *OUTPUTS)
MEASURED = ("pad_cell", "drv_slice", "driver", "lvds_tx_analog")
LENGTH = re.compile(r"\b(L=)(\d)")
STIMULUS = re.compile(r"\b(DC )(\d)")


def run(root: Path, *flags: str) -> subprocess.CompletedProcess:
    """The script run from `root` as the repository root, with `flags`."""
    return subprocess.run(
        [sys.executable, "-I", SCRIPT, *flags],
        cwd=root,
        check=False,
        capture_output=True,
        text=True,
    )


def check(root: Path) -> subprocess.CompletedProcess:
    """The gate as ci.yml runs it, with `root` as the repository root."""
    return run(root, "--check")


def deck_state(root: Path) -> dict:
    """mtime and bytes of every deck under `root`: what a rewrite would change."""
    return {
        rel: ((root / rel).stat().st_mtime_ns, (root / rel).read_bytes())
        for rel in OUTPUTS
    }


def edit_block(text: str, name: str, edit: Callable[[str], str]) -> str:
    """`text` with `edit` applied to the `.subckt name` block the script copies."""
    return re.sub(
        rf"^\.subckt {name} .*?^\.ends$",
        lambda block: edit(block.group()),
        text,
        count=1,
        flags=re.MULTILINE | re.DOTALL,
    )


def raised(pattern: re.Pattern, text: str) -> str:
    """`text` with the leading digit of the first `pattern` match raised by one."""
    return pattern.sub(lambda m: f"{m.group(1)}{int(m.group(2)) + 1}", text, count=1)


def with_comment(block: str) -> str:
    """A comment line added just inside the block header."""
    header, _, body = block.partition("\n")
    return f"{header}\n* edited inside the block\n{body}"


def with_longer_device(block: str) -> str:
    """A device in the block resized, as a design change resizes it."""
    return raised(LENGTH, block)


class GenerateTraceCheckTests(unittest.TestCase):
    def scratch(self) -> Path:
        """A repository root holding copies of the script, its inputs and its decks."""
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)
        for rel in FILES:
            (root / rel).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy(REPO_ROOT / rel, root / rel)
        return root

    def design_edit(self, name: str, edit: Callable[[str], str]) -> Path:
        """A scratch root whose design netlist has `edit` inside `.subckt name`."""
        root = self.scratch()
        design = root / DESIGN
        original = design.read_text()
        edited = edit_block(original, name, edit)
        self.assertNotEqual(
            edited, original, f"the edit found nothing to change in .subckt {name}"
        )
        design.write_text(edited)
        return root

    def check_writes_nothing(self, root: Path) -> subprocess.CompletedProcess:
        """Run the check on `root` and fail if it rewrote a deck."""
        before = deck_state(root)
        proc = check(root)
        after = deck_state(root)
        rewritten = [rel for rel in after if after[rel] != before[rel]]
        self.assertEqual(rewritten, [], "--check rewrote a deck")
        return proc

    def assert_stale(self, proc: subprocess.CompletedProcess, deck: str) -> None:
        """Fail unless the check exited non-zero naming `deck`."""
        self.assertNotEqual(proc.returncode, 0)
        self.assertIn(Path(deck).name, proc.stderr)

    def test_committed_decks_are_what_the_script_renders(self):
        proc = self.check_writes_nothing(REPO_ROOT)
        self.assertEqual(proc.returncode, 0, proc.stderr + proc.stdout)

    def test_regeneration_leaves_every_deck_byte_identical(self):
        """On a clean base the write path reproduces all four committed decks."""
        root = self.scratch()
        before = {rel: (root / rel).read_bytes() for rel in OUTPUTS}
        proc = run(root)
        self.assertEqual(proc.returncode, 0, proc.stderr + proc.stdout)
        for rel in OUTPUTS:
            with self.subTest(deck=rel):
                self.assertEqual((root / rel).read_bytes(), before[rel])

    def test_check_fails_naming_the_trace_deck_when_its_production_deck_changes(self):
        """A sweep edit leaves the trace it diagnoses stale, so it cannot run on
        the old stimulus while the sweep runs on the new."""
        for sweep, (production, trace) in SWEEPS.items():
            with self.subTest(sweep=sweep):
                root = self.scratch()
                deck = root / production
                original = deck.read_text()
                edited = raised(STIMULUS, original)
                self.assertNotEqual(
                    edited, original, f"{production} has no DC stimulus left to edit"
                )
                deck.write_text(edited)
                proc = self.check_writes_nothing(root)
                self.assert_stale(proc, trace)

    def test_check_fails_naming_the_production_deck_that_grows_an_observer_include(self):
        """An observer include is neither stimulus nor the core.

        The script carries a production deck's stimulus into its trace, so an
        include it did not expect must not be copied into the trace silently:
        whether a trace carries such an observer is a decision, and the script
        fails naming the production deck until it is made.
        """
        for sweep, (production, _) in SWEEPS.items():
            with self.subTest(sweep=sweep):
                root = self.scratch()
                deck = root / production
                deck.write_text(deck.read_text() + ".include tb_observer.spice\n")
                proc = self.check_writes_nothing(root)
                self.assertNotEqual(proc.returncode, 0)
                self.assertIn(Path(production).name, proc.stderr)
                self.assertIn("tb_observer.spice", proc.stderr)

    def test_check_fails_naming_the_trace_deck_when_a_measured_block_changes(self):
        for name in MEASURED:
            with self.subTest(block=name):
                proc = self.check_writes_nothing(self.design_edit(name, with_comment))
                self.assert_stale(proc, TRACE)

    def test_check_fails_naming_the_trace_deck_when_a_device_is_resized(self):
        """A design change proper, in each measured block that carries a device."""
        for name in ("pad_cell", "driver", "drv_slice"):
            with self.subTest(block=name):
                proc = self.check_writes_nothing(
                    self.design_edit(name, with_longer_device)
                )
                self.assert_stale(proc, TRACE)

    def test_check_passes_when_an_unmeasured_block_changes(self):
        """An edit outside the measured blocks leaves nothing stale.

        Only those blocks are rendered into trace_i.spice; every other block is used
        straight from the design netlist. This is the trap in copying
        test_expand_scale.py's first-`L=` bump: it lands in ddr_mux, outside the
        measured blocks, and the gate rightly stays green.
        """
        design = (REPO_ROOT / DESIGN).read_text()
        unmeasured = [
            name
            for name in re.findall(r"^\.subckt (\S+)", design, re.MULTILINE)
            if name not in MEASURED
        ]
        self.assertTrue(
            unmeasured, "design netlist has no block outside the measured ones"
        )
        for name in unmeasured:
            with self.subTest(block=name):
                proc = self.check_writes_nothing(self.design_edit(name, with_comment))
                self.assertEqual(proc.returncode, 0, proc.stderr + proc.stdout)

    def test_check_fails_naming_the_instrumented_bench_when_the_bench_changes(self):
        root = self.scratch()
        bench = root / BENCH
        original = bench.read_text()
        edited = raised(STIMULUS, original)
        self.assertNotEqual(
            edited, original, "tb_unpowered.spice has no DC stimulus left to edit"
        )
        bench.write_text(edited)
        proc = self.check_writes_nothing(root)
        self.assert_stale(proc, BENCH_I)

    def test_check_fails_naming_a_deck_that_was_edited_by_hand(self):
        for rel in OUTPUTS:
            with self.subTest(deck=rel):
                root = self.scratch()
                deck = root / rel
                deck.write_text(deck.read_text() + "* edited by hand\n")
                proc = self.check_writes_nothing(root)
                self.assert_stale(proc, rel)


if __name__ == "__main__":
    unittest.main()
