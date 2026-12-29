#!/usr/bin/env python3
"""Generate tb_isocurrent.spice and request-isocurrent.json (issue #277, DR-012).

DR-012 justifies row P4a's 0.3 V forward limit at 125 °C as an iso-current
bound. That needs the forward current of every reachable junction at the
limit, and that current is the sky130 model's, not a hand formula's. This
script derives the junction geometries from the netlist the #277 grid ran on
(results/issue-277/lvds_tx_analog.spice) with derive_junctions.py and renders one deck that forward-biases each of them
with its channel hard off, so the reading is the junction current alone:

  python3 sim/unpowered-pad/gen_isocurrent.py

One shared source VJ sweeps 0 -> 0.45 V and every instance hangs off it
through its own 0 V ammeter, so one sweep reads all of them. A pfet has
its drain on the ammeter, its gate at a fixed +0.9 V (GP) and its source
and well at 0 V: the drain junction is forward-biased and the channel is
off. An nfet has its source and well on the ammeter, its gate at a fixed
-0.9 V (GN) and its drain at 0 V: the drain junction is forward-biased,
the source junction is shorted, and the channel is off. The pad diode is
driven at its anode.

The fixed gate offset is what makes the reading the junction's. A MOSFET's
physical source is its highest-potential terminal for a pfet and its
lowest for an nfet, so a gate tied to the driven drain sits at Vgs = 0
with Vds <> 0 and the device conducts at its subthreshold point: that
reading scales with Vth (a 65x spread over the process corners for the
thin-oxide pfets at 125 °C, 55x above the junction's own current at ff)
and is not a junction current. Relative to the physical source, GP is
+0.9 V - V and GN is -0.9 V, both hard off, and no gate-drain or
drain-bulk pair carries the bias GIDL needs. The deck carries no separate
control circuit for this; the offsets are the argument, not a measured check.

A junction's geometry is (model, L, W, nf, area, perimeter, m): the area and
perimeter of the driven diffusion. Terminals of different devices that share
a geometry share a reading, as they share a forward bias in the DUT. The
n-well/p-substrate junctions have no element in the sky130 subcircuits and
no area in the netlist, so they are outside this deck and DR-012 says so.

The output is a pure function of the netlist, byte-reproducible, and
test_gen_isocurrent.py fails while the committed files are not what it
renders. Sweep: VJ 0 0.45 0.005; readings at 0.25, 0.30 and 0.35 V give the
ideality factor and the saturation current by a two-point fit, valid only
where the readings are well above ngspice's gmin floor (p4a_isocurrent.py).
"""

import json
from collections import OrderedDict
from pathlib import Path

import derive_junctions as dj

HERE = Path(__file__).resolve().parent
NETLIST_TB = "tb_isocurrent.spice"
REQUEST = "request-isocurrent.json"
# The netlist the #277 grid ran on (sha256 4acd14d6...), kept beside its
# evidence. design/lvds_tx_analog.spice has been resized since, and the
# committed iso-current report does not describe the resized junctions.
NETLIST = HERE / "results" / "issue-277" / "lvds_tx_analog.spice"
SWEEP = "VJ 0 0.45 0.005"
READINGS = (0.25, 0.30, 0.35)
GEOMETRY_KEYS = ("l", "w", "nf", "area", "perimeter", "m")


def geometries(result=None):
    """Ordered list of {key, model, params, area, perimeter, members} for every modelled junction."""
    result = result or dj.derive(NETLIST)
    devices = {
        d.path: d
        for d in dj.flatten(dj.parse_netlist(NETLIST.read_text(encoding="utf-8")))
    }
    found = OrderedDict()
    for junction in result["junctions"]:
        for path, terminal in junction["members"]:
            device = devices[path]
            params = device.params
            if device.flavour == "diode":
                area, perimeter = params["area"], params["perim"]
            elif terminal in ("d", "s"):
                area, perimeter = params["a" + terminal], params["p" + terminal]
            else:
                continue  # the well-to-substrate junction: no model element, no area in the netlist
            key = (
                (device.model,)
                + tuple(params.get(k, "") for k in GEOMETRY_KEYS[:3])
                + (area, perimeter, params.get("m", "1"))
            )
            entry = found.setdefault(
                key,
                {
                    "model": device.model,
                    "params": OrderedDict(params),
                    "area": area,
                    "perimeter": perimeter,
                    "flavour": device.flavour,
                    "members": [],
                },
            )
            entry["members"].append(f"{path} {terminal}")
    for entry in found.values():
        entry["members"].sort()
    return list(found.values())


def instance(index, geo):
    """The ammeter and device lines for one junction geometry.

    The driven diffusion carries the geometry's area and perimeter; the
    shorted one is set to the same, so the device line stays a valid
    sky130 instance of that model, L, W and nf.
    """
    params = OrderedDict(geo["params"])
    if geo["flavour"] in ("pfet", "nfet"):
        params["ad"] = params["as"] = geo["area"]
        params["pd"] = params["ps"] = geo["perimeter"]
    text = " ".join(f"{k}={v}" for k, v in params.items())
    if geo["flavour"] == "pfet":
        return [
            f"VJ{index} J P{index} 0",
            f"XJ{index} P{index} GP 0 0 {geo['model']} {text}",
        ]
    if geo["flavour"] == "nfet":
        return [
            f"VJ{index} J N{index} 0",
            f"XJ{index} 0 GN N{index} N{index} {geo['model']} {text}",
        ]
    if geo["flavour"] == "diode":
        return [
            f"VJ{index} J A{index} 0",
            f"XJ{index} A{index} 0 {geo['model']} {text}",
        ]
    raise dj.UnknownDevice(geo["model"])


def render_tb(geos=None):
    geos = geos or geometries()
    lines = [
        "* Iso-current probe of every reachable junction geometry (issue #277, DR-012).",
        "* GENERATED by gen_isocurrent.py; do not edit. Source: the as-run export",
        "* results/issue-277/lvds_tx_analog.spice (sha256 4acd14d6...), not the",
        "* current design/lvds_tx_analog.spice, which has resized junctions.",
        "* Circuit body only: klt sim supplies .lib/.temp/.control (no .end, no title).",
        "*",
        "* VJ is the swept forward bias shared by every instance; each instance hangs",
        "* off it through its own 0 V ammeter, so i(vj<n>) is that junction's forward",
        "* current. GP (+0.9 V) and GN (-0.9 V) hold the pfet and nfet gates off",
        "* relative to each device's physical source (see gen_isocurrent.py).",
        "*",
        "* Members name the DUT device and diffusion each geometry serves.",
        "",
        "VJ J 0 DC 0",
        "VGP GP 0 DC 0.9",
        "VGN 0 GN DC 0.9",
        "",
    ]
    for index, geo in enumerate(geos, 1):
        lines.append(
            f"* j{index}: {geo['model']} area={geo['area']} perim={geo['perimeter']} m={geo['params'].get('m', '1')}"
        )
        lines.extend(instance(index, geo))
    return "\n".join(lines) + "\n"


def render_request(geos=None):
    geos = geos or geometries()
    measurements = []
    for index in range(1, len(geos) + 1):
        for voltage in READINGS:
            tag = f"{round(voltage * 100):02d}"
            measurements.append(
                {
                    "name": f"j{index}_i{tag}",
                    "spice": f".meas dc j{index}_i{tag} FIND i(vj{index}) WHEN v(J)={voltage:.2f}",
                    "unit": "A",
                }
            )
    request = OrderedDict(
        [
            ("netlist", NETLIST_TB),
            ("netlist_source", "schematic"),
            ("models", {"pdk": "sky130A", "lib": "libs.tech/ngspice/sky130.lib.spice"}),
            (
                "corners",
                {
                    "process": ["tt", "sf", "ff", "ss", "fs"],
                    "temperature_c": [-40, 125],
                },
            ),
            ("analysis", {"kind": "dc", "args": SWEEP}),
            ("measurements", measurements),
            (
                "options",
                {
                    "timeout_s": 120,
                    "stage_model_inputs": True,
                    "ngspice_init": ["set wnflag=1"],
                    "fail_on_diagnostic": ["nonconvergence"],
                    "node_voltage_bounds": {"min": -3.63, "max": 3.63},
                },
            ),
        ]
    )
    return (json.dumps(request, indent=2, ensure_ascii=False) + "\n").encode("utf-8")


def main():
    geos = geometries()
    (HERE / NETLIST_TB).write_text(render_tb(geos), encoding="utf-8")
    (HERE / REQUEST).write_bytes(render_request(geos))
    print(
        f"wrote {NETLIST_TB} and {REQUEST}: {len(geos)} junction geometries, {3 * len(geos)} readings per unit"
    )


if __name__ == "__main__":
    main()
