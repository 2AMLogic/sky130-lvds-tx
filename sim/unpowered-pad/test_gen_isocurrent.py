"""Regression guard: the iso-current deck and request stay what gen_isocurrent.py renders
from the committed netlist (issue #277, DR-012)."""

import json
import unittest
from pathlib import Path

import derive_junctions as dj
import gen_isocurrent as gi

HERE = Path(__file__).resolve().parent
STALE = "{} is not what gen_isocurrent.py renders from the netlist: it was edited by hand, or the netlist changed without regenerating. Run `python3 sim/unpowered-pad/gen_isocurrent.py`"


class GeneratedIsoCurrentTests(unittest.TestCase):
    def test_committed_deck_is_the_generator_output(self):
        self.assertEqual(
            (HERE / gi.NETLIST_TB).read_bytes(),
            gi.render_tb().encode("utf-8"),
            STALE.format(gi.NETLIST_TB),
        )

    def test_committed_request_is_the_generator_output(self):
        self.assertEqual(
            (HERE / gi.REQUEST).read_bytes(),
            gi.render_request(),
            STALE.format(gi.REQUEST),
        )

    def test_every_modelled_reachable_junction_maps_to_one_instance(self):
        result = dj.derive()
        geos = gi.geometries(result)
        served = {tuple(m.split(" ")) for g in geos for m in g["members"]}
        expected = set()
        wells = 0
        for junction in result["junctions"]:
            for path, terminal in junction["members"]:
                if terminal == "b":
                    wells += 1
                else:
                    expected.add((path, terminal))
        # The 12 n-well/p-substrate junctions (104 pfet bulks) have no model element.
        self.assertEqual(wells, 104)
        self.assertEqual(len(expected), 228)
        self.assertEqual(expected, served)
        self.assertEqual(len(geos), 26)

    def test_each_instance_forward_biases_one_junction_with_its_channel_hard_off(self):
        deck = gi.render_tb()
        self.assertIn("VJ J 0 DC 0\nVGP GP 0 DC 0.9\nVGN 0 GN DC 0.9\n", deck)
        for index, geo in enumerate(gi.geometries(), 1):
            ammeter, device = gi.instance(index, geo)
            pins = device.split()[1:5]
            if geo["flavour"] == "pfet":
                self.assertEqual(ammeter, f"VJ{index} J P{index} 0")
                self.assertEqual(pins, [f"P{index}", "GP", "0", "0"])
            elif geo["flavour"] == "nfet":
                self.assertEqual(ammeter, f"VJ{index} J N{index} 0")
                self.assertEqual(pins, ["0", "GN", f"N{index}", f"N{index}"])
            else:
                self.assertEqual(ammeter, f"VJ{index} J A{index} 0")
                self.assertEqual(device.split()[1:3], [f"A{index}", "0"])

    def test_request_reads_three_forward_biases_per_instance_without_par_cards(self):
        request = json.loads(gi.render_request())
        measurements = request["measurements"]
        self.assertEqual(len(measurements), 3 * len(gi.geometries()))
        self.assertEqual(request["analysis"], {"kind": "dc", "args": "VJ 0 0.45 0.005"})
        self.assertEqual(
            request["corners"],
            {"process": ["tt", "sf", "ff", "ss", "fs"], "temperature_c": [-40, 125]},
        )
        self.assertIn("set wnflag=1", request["options"]["ngspice_init"])
        self.assertFalse(any("par(" in m["spice"] for m in measurements))


if __name__ == "__main__":
    unittest.main()
