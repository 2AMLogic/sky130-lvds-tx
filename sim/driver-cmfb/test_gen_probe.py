#!/usr/bin/env python3
"""Unit tests for gen_probe.py, the CMFB loop-probe driver."""

import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

import gen_probe

HERE = Path(__file__).resolve().parent
DRIVER = HERE.parents[1] / "design" / "driver" / "driver.spice"
PROBE = HERE / "driver_cmfb_probe.spice"


class ProbeTest(unittest.TestCase):
    def setUp(self):
        self.driver = DRIVER.read_text()
        self.probe = gen_probe.probe_text(self.driver)

    def test_committed_probe_is_current(self):
        self.assertEqual(self.probe, PROBE.read_text())

    def test_ac_entry_point_submits_only_a_fresh_probe(self):
        with tempfile.TemporaryDirectory() as scratch:
            root = Path(scratch)
            bench = root / "sim" / "driver-cmfb"
            bench.mkdir(parents=True)
            driver = root / "design" / "driver" / "driver.spice"
            driver.parent.mkdir(parents=True)
            driver.write_text(self.driver)
            (bench / PROBE.name).write_text(self.probe)
            for name in ("run-ac.sh", "gen_probe.py"):
                shutil.copy(HERE / name, bench / name)
            # Stand in for the submitter so a stale probe can never launch a real job.
            klt = root / "klt"
            klt.write_text('#!/bin/sh\nprintf "%s\\n" "$@"\n')
            klt.chmod(0o755)
            cmd = [str(bench / "run-ac.sh"), "request.json", "--dry-run"]
            env = {**os.environ, "PATH": str(root) + os.pathsep + os.environ["PATH"]}
            current = subprocess.run(cmd, cwd=bench, env=env, capture_output=True, text=True, check=True)
            self.assertEqual(current.stdout.splitlines(), ["sim", "request.json", "--dry-run"])
            driver.write_text(self.driver + "* changed driver revision\n")
            stale = subprocess.run(cmd, cwd=bench, env=env, capture_output=True, text=True)
            self.assertNotEqual(stale.returncode, 0)
            self.assertIn("stale loop probe", stale.stderr)
            self.assertEqual(stale.stdout, "")

    def test_unsplit_reproduces_the_driver(self):
        self.assertEqual(gen_probe.unsplit(self.probe), self.driver)

    def test_the_cut_is_exactly_six_device_lines_and_the_header(self):
        head = len(gen_probe.HEADER.splitlines())
        body = [l for l in self.probe.splitlines()[head:]
                if l.strip() not in {f"*.opin {p}" for p in gen_probe.PINS}]
        self.assertEqual(self.probe.splitlines()[:head], gen_probe.HEADER.splitlines())
        self.assertEqual(len(body), len(self.driver.splitlines()))
        changed = [(a, b) for a, b in zip(self.driver.splitlines(), body) if a != b]
        self.assertEqual([a.split()[0] for a, _ in changed],
                         [".subckt", "XM2", "XML2", "XCC", "xsel_en", "xsel_e0", "xsel_e1"])
        self.assertEqual(self.driver.splitlines()[-1], body[-1])

    def test_sub_blocks_are_untouched(self):
        _, _, after = gen_probe._driver_block(self.driver)
        _, _, probe_after = gen_probe._driver_block(self.probe)
        self.assertEqual(after, probe_after)
        self.assertIn("VCMFB", after)
        self.assertNotIn("VCMFB_A", after)

    def test_closed_cut_restores_one_net(self):
        head = len(gen_probe.HEADER.splitlines())
        block = gen_probe._driver_block(self.probe[head:])[1].splitlines()[1:]
        block = [l for l in block if not l.startswith("*.opin ")]
        closed = "\n".join(block).replace("VCMFB_A", "VCMFB").replace("VCMFB_B", "VCMFB")
        original = "\n".join(gen_probe._driver_block(self.driver)[1].splitlines()[1:])
        self.assertEqual(closed, original)

    def test_element_tying_the_cut_net_outside_break_is_refused(self):
        bad = self.driver.replace("XRS2 VCMS OUTN VSSIO", "XRS2 VCMS VCMFB VSSIO")
        with self.assertRaisesRegex(gen_probe.ProbeError, "add it to BREAK"):
            gen_probe.probe_text(bad)

    def test_break_entry_no_longer_tying_the_cut_net_is_refused(self):
        bad = self.driver.replace("xsel_e1 EM1 BIASP VCMFB PGE1", "xsel_e1 EM1 BIASP VCMREF PGE1")
        with self.assertRaisesRegex(gen_probe.ProbeError, "no longer tie"):
            gen_probe.probe_text(bad)

    def test_cut_net_on_an_unexpected_node_is_refused(self):
        bad = self.driver.replace("XM2 VCMFB VCMREF TAIL VSSIO", "XM2 VCMREF VCMFB TAIL VSSIO")
        with self.assertRaisesRegex(gen_probe.ProbeError, "not 0"):
            gen_probe.probe_text(bad)

    def test_a_pin_name_collision_is_refused(self):
        with self.assertRaisesRegex(gen_probe.ProbeError, "already a pin"):
            gen_probe.probe_text(self.driver, pins=gen_probe.PINS + ["VSSIO"])
        with self.assertRaisesRegex(gen_probe.ProbeError, "already names"):
            gen_probe.probe_text(self.driver.replace("N1 N1 VDDIO", "VCMFB_A N1 VDDIO"))


if __name__ == "__main__":
    unittest.main()
