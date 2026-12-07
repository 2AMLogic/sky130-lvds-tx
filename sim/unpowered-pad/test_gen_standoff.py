"""Regression guards for request-standoff.json, the row-P4c bench (issue #278).

The committed request is what gen_standoff.py renders, its graded set is the
twelve pad-facing junctions plus the two closures, and the generator's device
table is what design/lvds_tx_analog.spice attaches to the pads. The netlist is
expanded here independently of the generator, so a device added to or removed
from a pad fails these tests before any simulation runs.
"""

import json
import re
import unittest
from pathlib import Path

import gen_standoff

HERE = Path(__file__).resolve().parent
REQUEST = HERE / "request-standoff.json"
NETLIST = HERE.parent.parent / "design" / "lvds_tx_analog.spice"
CORE = HERE / "tb_unpowered.spice"
PADS = {"padp": "p", "padn": "n"}
#: Wrapper terminals that can carry current, by name.
CURRENT_CARRYING = {"drain", "source", "cathode"}
#: The wrapped devices on a pad that no sum of the request covers: the CM-sense
#: resistors, pad to VCMS to pad, which carry nothing at the row's operating
#: point (tb_standoff.spice).
NOT_SUMMED = {"xdrv.xrs1": "p", "xdrv.xrs2": "n"}
VECTOR = re.compile(r"@[md]\.[\w.]+\[\w+\]")
DEVICE_PARAMETERS = {"id", "ibd", "ibs", "isub"}


def cards(text):
    """Netlist cards with '+' continuations joined; comments and blanks dropped."""
    joined = []
    for raw in text.splitlines():
        line = raw.strip()
        if not line or line.startswith("*"):
            continue
        if line.startswith("+"):
            joined[-1] += " " + line[1:].strip()
        else:
            joined.append(line)
    return joined


def subcircuits(text):
    """name -> (ports, body cards) for one flat netlist with no .include."""
    found = {}
    body = None
    for words in (card.split() for card in cards(text)):
        head = words[0].lower()
        if head == ".subckt":
            found[words[1].lower()] = ([w for w in words[2:] if "=" not in w], [])
            body = found[words[1].lower()][1]
        elif head == ".ends":
            body = None
        elif body is not None:
            body.append(words)
    return found


def wrapper_terminals(wrapper):
    """Terminal names of a PDK wrapper subcircuit, by position."""
    if "__diode_" in wrapper:
        return ("anode", "cathode")
    if "__res_" in wrapper:
        return ("r0", "r1", "b")
    if "fet" in wrapper:
        return ("drain", "gate", "source", "bulk")
    raise AssertionError(f"{wrapper}: a wrapper this test does not know, on a pad")


def pad_attachments():
    """{(instance path below the DUT, wrapper): {terminal on a pad: pad}} for
    every PDK-wrapped device under the DUT, expanding the design's own
    subcircuits from the DUT's instantiation in the shared bench core, which
    wires each port of the top level to the net of the same name."""
    design = subcircuits(NETLIST.read_text(encoding="utf-8"))
    duts = [
        card.split()
        for card in cards(CORE.read_text(encoding="utf-8"))
        if card.split()[0].lower() == gen_standoff.DUT
    ]
    if len(duts) != 1:
        raise AssertionError(
            f"{CORE.name} instantiates {gen_standoff.DUT} {len(duts)} times"
        )
    top = duts[0][-1].lower()
    found = {}

    def expand(name, prefix, nodes):
        for words in design[name][1]:
            if words[0][0].lower() != "x":
                raise AssertionError(
                    f"{prefix}{words[0]}: a bare element; this test expands wrappers"
                )
            # After the instance name: the cells, then the subcircuit; the rest are parameters.
            bare = [word.lower() for word in words[1:] if "=" not in word]
            cells, target = bare[:-1], bare[-1]
            wired = [nodes.get(cell, cell) for cell in cells]
            if target in design:
                if len(cells) != len(design[target][0]):
                    raise AssertionError(
                        f"{prefix}{words[0]}: {len(cells)} cells on {target}"
                    )
                expand(
                    target,
                    prefix + words[0].lower() + ".",
                    dict(zip((port.lower() for port in design[target][0]), wired)),
                )
                continue
            on_pads = {
                wrapper_terminals(target)[index]: PADS[cell]
                for index, cell in enumerate(wired)
                if cell in PADS
            }
            if on_pads:
                found[(prefix + words[0].lower(), target)] = on_pads

    if len(duts[0]) - 2 != len(design[top][0]):
        raise AssertionError(
            f"{CORE.name}: {gen_standoff.DUT} wires {len(duts[0]) - 2} cells on {top}"
        )
    ports = (port.lower() for port in design[top][0])
    cells = (cell.lower() for cell in duts[0][1:-1])
    expand(top, "", dict(zip(ports, cells)))
    return found


def table():
    return {
        d.path: d
        for d in gen_standoff.junction_devices() + gen_standoff.leakage_devices()
    }


class StandoffRequestTests(unittest.TestCase):
    def test_committed_request_is_the_generator_output(self):
        self.assertEqual(REQUEST.read_bytes(), gen_standoff.render())

    def test_limits_and_spec_row_declare_the_same_measurements(self):
        request = json.loads(REQUEST.read_bytes())
        for measurement in request["measurements"]:
            self.assertEqual(
                "limits" in measurement,
                measurement.get("spec_row") == "P4c",
                measurement["name"],
            )

    def test_graded_set_is_twelve_junctions_and_two_closures(self):
        request = json.loads(REQUEST.read_bytes())
        junctions = {f"ir_{d.tag}" for d in gen_standoff.junction_devices()}
        graded = {
            m["name"]: m["limits"] for m in request["measurements"] if "limits" in m
        }
        self.assertEqual(set(graded), junctions | {"ires_p", "ires_n"})

        def two_sided(limit):
            return {"min": -limit, "max": limit}

        for name in junctions:
            self.assertEqual(
                graded[name], two_sided(gen_standoff.JUNCTION_LIMIT_A), name
            )
        for name in ("ires_p", "ires_n"):
            self.assertEqual(
                graded[name], two_sided(gen_standoff.CLOSURE_LIMIT_A), name
            )

    def test_terminal_currents_are_reported_for_the_nmos_junctions(self):
        request = json.loads(REQUEST.read_bytes())
        terminals = {
            m["name"] for m in request["measurements"] if m["name"].startswith("it_")
        }
        self.assertEqual(
            terminals,
            {
                f"it_{d.tag}"
                for d in gen_standoff.junction_devices()
                if d.kind == "nfet"
            },
        )

    def test_device_kind_follows_the_wrapper_name(self):
        kinds = {}
        for device in table().values():
            kinds.setdefault(device.model, device.kind)
        self.assertEqual(
            kinds,
            {
                gen_standoff.NFET: "nfet",
                gen_standoff.ESD: "nfet",
                gen_standoff.PFET: "pfet",
                gen_standoff.PFET5: "pfet",
                gen_standoff.DIODE: "diode",
            },
        )

    def test_device_table_is_what_the_netlist_attaches_to_the_pads(self):
        covered = {}
        for (path, wrapper), on_pads in pad_attachments().items():
            live = {
                role: pad for role, pad in on_pads.items() if role in CURRENT_CARRYING
            }
            if live:
                covered[path] = (wrapper, live)
            elif path in NOT_SUMMED:
                self.assertEqual(on_pads, {"r1": NOT_SUMMED[path]}, path)
            else:
                self.assertEqual(
                    set(on_pads), {"gate"}, f"{path} is on a pad outside every sum"
                )
        devices = table()
        self.assertEqual(set(covered), set(devices))
        for path, device in devices.items():
            self.assertEqual(
                covered[path], (device.model, {device.terminal: device.pad}), path
            )

    def test_every_device_vector_a_measurement_reads_is_saved(self):
        request = json.loads(REQUEST.read_bytes())
        saved = request["options"]["save_vectors"]
        self.assertEqual(len(saved), len(set(saved)))
        stems = {d.stem for d in table().values()}
        for vector in saved:
            stem, parameter = vector[:-1].split("[")
            self.assertIn(stem, stems, vector)
            self.assertIn(parameter, DEVICE_PARAMETERS, vector)
        read = set(VECTOR.findall(" ".join(m["expr"] for m in request["measurements"])))
        self.assertEqual(read, set(saved))


if __name__ == "__main__":
    unittest.main()
