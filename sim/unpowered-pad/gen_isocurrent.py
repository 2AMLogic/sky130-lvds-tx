#!/usr/bin/env python3
"""Generate tb_isocurrent.spice and request-isocurrent.json (issue #277, DR-012).

The 0.3 V screen in DR-012 uses the geometries of the archived #277 DUT.
One source sweeps their forward bias from 0 to 0.45 V. For each MOSFET,
the source and body are equipotential. Read the BSIM4 drain/body diode
current (ibd) directly. For the two-terminal pad diode, read the current
through its series 0 V ammeter. GP and GN reproduce the original gate
biases. J14 also has four terminal meters to resolve its drain current
into well, source and gate currents at the same bias.

  python3 sim/unpowered-pad/gen_isocurrent.py

A junction's geometry is (model, L, W, nf, area, perimeter, m): the area and
perimeter of the driven diffusion. Terminals with the same geometry use
the same reading at each imposed bias. The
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
BENCH = NETLIST.with_name("tb_unpowered.spice")
SWEEP = "VJ 0 0.45 0.005"
READINGS = (0.25, 0.30, 0.35)
GEOMETRY_KEYS = ("l", "w", "nf", "area", "perimeter", "m")


def geometries(result=None):
    """Ordered list of {key, model, params, area, perimeter, members} for every modelled junction."""
    result = result or dj.derive(NETLIST, bench=BENCH)
    devices = {
        d.path: d
        for d in dj.flatten(
            dj.parse_netlist(NETLIST.read_text(encoding="utf-8")), bench=BENCH
        )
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
    """The device and any terminal meters for one junction geometry.

    The driven diffusion carries the geometry's area and perimeter; the
    shorted one is set to the same, so the device line stays a valid
    sky130 instance of that model, L, W and nf.
    """
    params = OrderedDict(geo["params"])
    if geo["flavour"] in ("pfet", "nfet"):
        params["ad"] = params["as"] = geo["area"]
        params["pd"] = params["ps"] = geo["perimeter"]
    text = " ".join(f"{k}={v}" for k, v in params.items())
    if geo["flavour"] == "pfet" and index == 14:
        # The thin-oxide PFET with the largest residual in the terminal-current fit.
        return [
            "VD14 J D14 0",
            "VB14 B14 0 0",
            "VS14 S14 0 0",
            "VG14 G14 GP 0",
            f"XJ14 D14 G14 S14 B14 {geo['model']} {text}",
        ]
    if geo["flavour"] == "pfet":
        return [f"XJ{index} J GP 0 0 {geo['model']} {text}"]
    if geo["flavour"] == "nfet":
        return [f"XJ{index} 0 GN J J {geo['model']} {text}"]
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
        "* Read each MOS drain/body diode (BSIM4 ibd) with its other diffusion",
        "* at body potential. For the pad diode read its series ammeter.",
        "* J14 also measures total drain current in and well/source/gate currents out.",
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
    vectors = []
    for index, geo in enumerate(geos, 1):
        if geo["flavour"] == "diode":
            current = f"i(vj{index})"
        else:
            current = f"@m.xj{index}.m{geo['model']}[ibd]"
            vectors.append(current)
        probes = {f"j{index}_if": current}
        if geo["flavour"] == "pfet" and index == 14:
            probes.update(
                j14_drain="i(vd14)",
                j14_well="i(vb14)",
                j14_source="i(vs14)",
                j14_gate="i(vg14)",
            )
        for probe, vector in probes.items():
            for voltage in READINGS:
                name = f"{probe}{round(voltage * 100):02d}"
                measurements.append(
                    {
                        "name": name,
                        "spice": f".meas dc {name} FIND {vector} WHEN v(J)={voltage:.2f}",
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
                    "save_vectors": vectors,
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
    print(f"wrote {NETLIST_TB} and {REQUEST} for {len(geos)} junction geometries")


if __name__ == "__main__":
    main()
