"""Regression guard: request-sweep-b.json stays what gen_sweep_b.py renders
from request-sweep-a.json (issue #264)."""

import json
import tempfile
import unittest
from pathlib import Path

import gen_sweep_b

HERE = Path(__file__).resolve().parent
SWEEP_A = HERE / "request-sweep-a.json"
SWEEP_B = HERE / "request-sweep-b.json"
STALE = (
    "request-sweep-b.json is not what gen_sweep_b.py renders from "
    "request-sweep-a.json: it was edited by hand, or Sweep A changed "
    "without regenerating. Edit Sweep A only, then run "
    "`python3 sim/unpowered-pad/gen_sweep_b.py` from the repo root"
)
IGNORED = (
    "gen_sweep_b.py ignored an edit to request-sweep-a.json: its "
    "Sweep B is still the committed one"
)


class GeneratedSweepBTests(unittest.TestCase):
    def test_committed_sweep_b_is_the_generator_output(self):
        committed = SWEEP_B.read_bytes()
        generated = gen_sweep_b.render(SWEEP_A)
        if committed != generated:
            self.fail(STALE)

    def test_generator_changes_only_the_netlist_and_the_sweep(self):
        sweep_a = json.loads(SWEEP_A.read_bytes())
        generated = json.loads(gen_sweep_b.render(SWEEP_A))
        self.assertEqual(generated["netlist"], "tb_sweep_b.spice")
        self.assertEqual(generated["analysis"]["args"], "VPSRC 0.9 1.6 0.005")
        generated["netlist"] = sweep_a["netlist"]
        generated["analysis"]["args"] = sweep_a["analysis"]["args"]
        self.assertEqual(generated, sweep_a)

    def test_sweep_a_edit_reaches_sweep_b_only_by_regenerating(self):
        text = SWEEP_A.read_text(encoding="utf-8")
        first_par = next(
            m["spice"] for m in json.loads(text)["measurements"] if "par(" in m["spice"]
        )
        card = json.dumps(first_par)[1:-1]
        edited = json.dumps(first_par.replace("par('", "par('-", 1))[1:-1]
        self.assertIn(card, text)
        with tempfile.TemporaryDirectory() as tmp:
            scratch = Path(tmp) / "request-sweep-a.json"
            scratch.write_text(text.replace(card, edited, 1), encoding="utf-8")
            regenerated = gen_sweep_b.render(scratch)
        self.assertNotEqual(regenerated, SWEEP_B.read_bytes(), IGNORED)
        self.assertIn(edited.encode("utf-8"), regenerated)
        self.assertNotIn(card.encode("utf-8"), regenerated)


if __name__ == "__main__":
    unittest.main()
