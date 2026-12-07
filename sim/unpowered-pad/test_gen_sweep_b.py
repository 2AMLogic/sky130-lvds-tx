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

    def test_render_reads_measurement_edits_from_its_source(self):
        measurement = {"name": "pad_voltage", "unit": "V"}
        request = {
            "netlist": "tb_sweep_a.spice",
            "analysis": {"args": "VPSRC 0 2.4 0.01"},
            "measurements": [measurement],
        }
        with tempfile.TemporaryDirectory() as tmp:
            scratch = Path(tmp) / "request-sweep-a.json"
            for expr in ("v(PADP)", "v(PADN)"):
                measurement["expr"] = expr
                scratch.write_text(json.dumps(request), encoding="utf-8")
                generated = json.loads(gen_sweep_b.render(scratch))
                self.assertEqual(generated["measurements"], [measurement])


if __name__ == "__main__":
    unittest.main()
