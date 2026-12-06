"""Regression guard: the dead VSW window gate stays out of the driver-tran
bench (issue #214)."""

from pathlib import Path
import re
import unittest

import gen_bench

HERE = Path(__file__).resolve().parent
# The orphaned source, its node and its generator, as the issue's acceptance
# grep names them.
DEAD = re.compile(r"\b(sw|VSW|window_pairs)\b")
STIMULI = ("prbs7_stim_1g.spice", "prbs7_stim_400m.spice")
REQUESTS = ("request-1g.json", "request-400m.json", "request-control.json",
            "request-nominal-1g.json", "request-nominal-400m.json",
            "request-wave-1g.json", "request-wave-400m.json")


class WindowGateTests(unittest.TestCase):
    def test_generator_defines_no_window_gate(self):
        # d404d96 dropped the last consumers of the VSW gate and its saved
        # vector; nothing may reintroduce them.
        self.assertFalse(hasattr(gen_bench, "window_pairs"))
        self.assertNotIn("v(sw)", gen_bench.base_options()["save_vectors"])

    def test_shipped_stimulus_and_requests_have_no_window_gate(self):
        for name in STIMULI + REQUESTS:
            with self.subTest(file=name):
                text = (HERE / name).read_text()
                self.assertIsNone(DEAD.search(text),
                                  f"{name} still names the dead window gate")


if __name__ == "__main__":
    unittest.main()
