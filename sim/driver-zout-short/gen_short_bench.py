#!/usr/bin/env python3
"""Render the E7 and driver DC requests, including the operating-point hold.

``driver_short.spice`` instantiates the committed ``driver`` ten times (five
shorts x two data states) with the pad cell on every pad. The bench grades,
per short, the current through the short and the largest gate-source,
gate-drain and drain-source voltage of every device class in that instance.

The per-device cards cannot be written by hand, so this script derives them
from the netlists themselves: it resolves every MOSFET below each ``driver``
instance and each pad cell to its simulator node names and, per (instance,
class, terminal pair), a chain of flat intermediate lets whose last one is
the maximum over the class. The committed request is the rendered output;
``--check`` fails when it differs, so the request cannot drift from
``design/driver/driver.spice`` or ``design/pad_cell/pad_cell.spice``.

The terminal voltages are differences of node voltages (``v(g)-v(s)`` and so
on), not the simulator's ``[vgs]``/``[vds]`` device parameters: for a PMOS, and
for any device whose source and drain the model swaps in reverse mode, those
parameters are relative to the model's own choice of source, which is not the
wired terminal. The sky130 wrappers connect the intrinsic gate, drain and
source to the subcircuit pins directly, so the pin voltages are the terminal
voltages.

Ratings (see ``RATINGS_V``):

- thin oxide (``*_01v8``): 1.98 V on every terminal pair, ``DR-002`` item 2
  and spec row E8. The PDK documentation gives 1.95 V as the top of the range
  in which its models are valid; 1.98 V is the spec's figure and is the one
  graded.
- ``*_g5v0d10v5`` and ``esd_nfet_g5v0d10v5``: the "Operating Voltages where
  SPICE models are valid" tables of the SkyWater sky130 PDK documentation,
  `Device Details <https://skywater-pdk.readthedocs.io/en/main/rules/device-details.html>`_
  (read 2026-12-25): ``nfet_g5v0d10v5`` V_GS 0 to 5.5 V, V_DS 0 to 11.0 V;
  ``pfet_g5v0d10v5`` V_GS 0 to -5.5 V, V_DS 0 to -11.0 V; ``esd_nfet_g5v0d10v5``
  V_GS 0 to 5.0 V, V_DS 0 to 11.0 V. The documentation states a gate-source
  range only; the gate-drain pair is graded against the same gate figure
  because it is the same gate oxide, which is this bench's reading of the
  documentation, not a line in it. The tables are model validity, not an
  absolute-maximum rating.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
REPO_ROOT = HERE.parents[1]

DECK = "driver_short.spice"
REQUEST = "request-short.json"
DRIVER_REL = "design/driver/driver.spice"
PAD_REL = "design/pad_cell/pad_cell.spice"

G75_CORNERS = {
    "process": ["tt", "ff", "ss", "sf", "fs"],
    "temperature_c": [-40, 27, 125],
    "supply_v": {
        "VVCCD": [1.62, 1.8, 1.98, 1.62, 1.98],
        "VVDDIO": [2.97, 3.3, 3.63, 3.63, 2.97],
    },
}

# Spec row E7: |I| <= 24 mA with either output shorted to ground, |I| <= 12 mA
# with the two outputs shorted together (SN65LVDS31 section 7.6 I_OS).
I_LIMIT_A = {"pg": 24e-3, "ng": 24e-3, "po": 24e-3, "no": 24e-3, "pn": 12e-3}

SHORT_LABEL = {
    "pg": "OUTP shorted to ground, 100 Ω load kept across the pair",
    "ng": "OUTN shorted to ground, 100 Ω load kept across the pair",
    "pn": "OUTP and OUTN shorted together (V_OD = 0), 100 Ω load kept",
    "po": "OUTP shorted to ground, other output open",
    "no": "OUTN shorted to ground, other output open",
}
SHORTS = ("pg", "ng", "pn", "po", "no")
STATES = (1, 0)

# Class key -> (model suffix, limits in V for gs / gd / ds).
THIN = {"gs": 1.98, "gd": 1.98, "ds": 1.98}
RATINGS_V = {
    "n18": ("nfet_01v8", THIN),
    "p18": ("pfet_01v8", THIN),
    "nhv": ("nfet_g5v0d10v5", {"gs": 5.5, "gd": 5.5, "ds": 11.0}),
    "phv": ("pfet_g5v0d10v5", {"gs": 5.5, "gd": 5.5, "ds": 11.0}),
    "esd": ("esd_nfet_g5v0d10v5", {"gs": 5.0, "gd": 5.0, "ds": 11.0}),
    "diode": ("diode_pw2nd_11v0", {}),
}
DRIVER_CLASSES = ("n18", "p18", "nhv", "phv")
PAIRS = ("gs", "gd", "ds")

# Ungraded observers per instance: the two pad voltages, the common-mode
# loop's state and the main slice's shared switch nodes, plus each pad cell's
# shunt current (the pad ammeter carries the shunt, never the short current).
OBSERVERS = {
    "vp": ("outp", "pad OUTP voltage"),
    "vn": ("outn", "pad OUTN voltage"),
    "vcmfb": "vcmfb",
    "ngm": "ngm",
    "top": ("xsl_main", "top"),
    "bot": ("xsl_main", "bot"),
}


class BenchError(ValueError):
    """The netlists or the deck do not have the structure this bench grades."""


def logical_lines(text: str) -> list[str]:
    lines: list[str] = []
    for raw in text.splitlines():
        stripped = raw.split("$", 1)[0].split(";", 1)[0].strip()
        if not stripped or stripped.startswith("*"):
            continue
        if stripped.startswith("+") and lines:
            lines[-1] += " " + stripped[1:].strip()
        else:
            lines.append(stripped)
    return lines


def split_nodes(tokens: list[str]) -> tuple[list[str], list[str]]:
    """Split an instance card's tail into nodes and `key=value` parameters."""
    params = [i for i, tok in enumerate(tokens) if "=" in tok]
    cut = params[0] if params else len(tokens)
    return tokens[:cut], tokens[cut:]


def model_kind(model: str) -> tuple[str, str] | None:
    """(``mosfet``/``diode``, class key) for a subcircuit-wrapped device model.

    xschem emits every device through its PDK wrapper subcircuit, so a FET
    card starts with ``X`` exactly as a subcircuit instance does; what tells
    them apart is the token after the nodes: a device model name.
    """
    for key, (suffix, _) in RATINGS_V.items():
        if model == "sky130_fd_pr__" + suffix:
            return ("diode" if key == "diode" else "mosfet"), key
    return None


def parse_subckts(text: str, origin: str) -> dict[str, dict[str, Any]]:
    """Collect every `.subckt` of a netlist: ports, FET/diode cards, instances."""
    subckts: dict[str, dict[str, Any]] = {}
    current: dict[str, Any] | None = None
    for line in logical_lines(text):
        parts = line.split()
        head = parts[0].lower()
        if head == ".subckt":
            if current is not None:
                raise BenchError(f"{origin}: nested .subckt {parts[1]!r}")
            nodes, _ = split_nodes(parts[2:])
            current = {
                "ports": [n.lower() for n in nodes],
                "devices": [],
                "instances": [],
            }
            if parts[1].lower() in subckts:
                raise BenchError(f"{origin}: .subckt {parts[1]!r} defined twice")
            subckts[parts[1].lower()] = current
        elif head == ".ends":
            current = None
        elif current is None or not head.startswith("x"):
            continue
        else:
            fet = model_kind(parts[5].lower()) if len(parts) > 5 else None
            diode = model_kind(parts[3].lower()) if len(parts) > 3 else None
            if fet and fet[0] == "mosfet":
                current["devices"].append(
                    {
                        "kind": "mosfet",
                        "name": parts[0].lower(),
                        "nodes": [n.lower() for n in parts[1:5]],
                        "model": parts[5].lower(),
                    }
                )
            elif diode and diode[0] == "diode":
                current["devices"].append(
                    {
                        "kind": "diode",
                        "name": parts[0].lower(),
                        "nodes": [n.lower() for n in parts[1:3]],
                        "model": parts[3].lower(),
                    }
                )
            else:
                nodes, _ = split_nodes(parts[1:])
                if len(nodes) < 2:
                    raise BenchError(f"{origin}: unsupported instance card {line!r}")
                current["instances"].append(
                    {
                        "name": parts[0].lower(),
                        "nodes": [n.lower() for n in nodes[:-1]],
                        "subckt": nodes[-1].lower(),
                    }
                )
    return subckts


def class_of(model: str, origin: str) -> str:
    kind = model_kind(model)
    if kind is None:
        raise BenchError(f"{origin}: no rating stated for device model {model!r}")
    return kind[1]


def expand(
    library: dict[str, dict[str, Any]],
    prefix: str,
    subckt: str,
    mapping: dict[str, str],
    origin: str,
) -> list[dict[str, Any]]:
    """Flatten one instance: every FET/diode under it with global node names."""
    if subckt not in library:
        raise BenchError(f"{origin}: .subckt {subckt!r} not defined")
    out: list[dict[str, Any]] = []

    def resolve(node: str) -> str:
        if node in mapping:
            return mapping[node]
        return node if node == "0" else f"{prefix}.{node}"

    body = library[subckt]
    for dev in body["devices"]:
        out.append(
            {
                "path": f"{prefix}.{dev['name']}",
                "kind": dev["kind"],
                "nodes": [resolve(n) for n in dev["nodes"]],
                "model": dev["model"],
                "class": class_of(dev["model"], origin),
            }
        )
    for inst in body["instances"]:
        if inst["subckt"] not in library:
            continue  # a PDK model such as a resistor wrapper: nothing to probe
        ports = library[inst["subckt"]]["ports"]
        if len(ports) != len(inst["nodes"]):
            raise BenchError(f"{origin}: {inst['name']} connects {len(inst['nodes'])} nodes to {len(ports)} ports")
        out.extend(
            expand(
                library,
                f"{prefix}.{inst['name']}",
                inst["subckt"],
                dict(zip(ports, (resolve(n) for n in inst["nodes"]), strict=True)),
                origin,
            )
        )
    return out


def load_library() -> dict[str, dict[str, Any]]:
    """Every subcircuit the deck reaches, flattened by name, from the design tree."""
    library = parse_subckts(
        (REPO_ROOT / DRIVER_REL).read_text(encoding="utf-8"), DRIVER_REL
    )
    library.update(
        parse_subckts((REPO_ROOT / PAD_REL).read_text(encoding="utf-8"), PAD_REL)
    )
    return library


def deck_instances(
    deck: Path, library: dict[str, dict[str, Any]]
) -> list[tuple[str, str, dict[str, str]]]:
    """Every top-level instance of the deck with its resolved port map."""
    found: list[tuple[str, str, dict[str, str]]] = []
    for line in logical_lines(deck.read_text(encoding="utf-8")):
        parts = line.split()
        if not parts[0].lower().startswith("x"):
            continue
        nodes, _ = split_nodes(parts[1:])
        subckt = nodes[-1].lower()
        if subckt not in library:
            raise BenchError(f"{deck.name}: instance {parts[0]} of unknown subckt {subckt!r}")
        ports = library[subckt]["ports"]
        if len(ports) != len(nodes) - 1:
            raise BenchError(f"{deck.name}: {parts[0]} connects {len(nodes) - 1} nodes to {len(ports)} ports")
        found.append((parts[0].lower(), subckt, dict(zip(ports, (n.lower() for n in nodes[:-1])))))
    return found


def v(node: str) -> str:
    return "0" if node == "0" else f"v({node})"


def vdiff(a: str, b: str) -> str:
    if a == b:
        return "0"
    if b == "0":
        return v(a)
    if a == "0":
        return f"-{v(b)}"
    return f"{v(a)}-{v(b)}"


def class_max_lets(prefix: str, devices: list[dict[str, Any]], pair: str) -> list[tuple[str, str]]:
    """Intermediate `let` lines that fold a class's |V_pair| terms to one maximum.

    ngspice evaluates nested function calls in exponential time -- a chain of
    eight nested `max()` calls takes seconds, twelve takes over a minute
    (measured, ngspice 47) -- so the fold is a chain of flat lets, each
    `max(<previous>, <term>)`, and the last one carries the card's name.
    """
    if not devices:
        raise BenchError(f"no device of class {prefix!r} to grade")
    lets: list[tuple[str, str]] = []
    prev = ""
    for index, dev in enumerate(devices):
        d, g, s, _ = dev["nodes"]
        a, b = {"gs": (g, s), "gd": (g, d), "ds": (d, s)}[pair]
        term = f"abs({vdiff(a, b)})"
        if index == len(devices) - 1:
            name = prefix
        else:
            name = f"c_{prefix}_{index}"
        lets.append((name, term if not prev else f"max({prev}, {term})"))
        prev = name
    return lets


def diode_reverse_lets(prefix: str, devices: list[dict[str, Any]]) -> list[tuple[str, str]]:
    """Largest cathode-minus-anode voltage over a class's diodes (signed)."""
    lets: list[tuple[str, str]] = []
    prev = ""
    for index, dev in enumerate(devices):
        term = vdiff(dev["nodes"][1], dev["nodes"][0])
        name = prefix if index == len(devices) - 1 else f"c_{prefix}_{index}"
        lets.append((name, term if not prev else f"max({prev}, {term})"))
        prev = name
    return lets


def by_class(devices: list[dict[str, Any]], kind: str) -> dict[str, list[dict[str, Any]]]:
    groups: dict[str, list[dict[str, Any]]] = {}
    for dev in devices:
        if dev["kind"] == kind:
            groups.setdefault(dev["class"], []).append(dev)
    return groups


def short_of(instance: str) -> tuple[str, int]:
    for short in SHORTS:
        for state in STATES:
            if instance == f"xdrv_{short}{state}":
                return short, state
    raise BenchError(f"{instance} is not one of the bench's driver instances")


def instance_cards(instance: str, devices: list[dict[str, Any]], mapping: dict[str, str]) -> list[dict[str, Any]]:
    """Top-level cards of one `driver` instance; every one reads a step result."""
    short, state = short_of(instance)
    tag = instance.removeprefix("xdrv_")
    where = f"{SHORT_LABEL[short]}, data state {state}"
    cards: list[dict[str, Any]] = [
        {
            "name": f"i_{tag}",
            "expr": f"short.i_{tag}",
            "unit": "A",
            "limits": {"max": I_LIMIT_A[short]},
            "spec_row": "E7",
            "comment": f"current through the short: {where}",
        }
    ]
    mosfets = by_class(devices, "mosfet")
    for key in DRIVER_CLASSES:
        limit = RATINGS_V[key][1]
        for pair in PAIRS:
            cards.append(
                {
                    "name": f"m_{tag}_{key}_{pair}",
                    "expr": f"short.m_{tag}_{key}_{pair}",
                    "unit": "V",
                    "limits": {"max": limit[pair]},
                    "spec_row": "E7",
                    "comment": f"largest |V_{pair}| over the {len(mosfets[key])} {RATINGS_V[key][0]} devices of this instance: {where}",
                }
            )
    observers = {
        "vpcp": (f"short.vpcp_{tag}", "A"),
        "vpcn": (f"short.vpcn_{tag}", "A"),
    }
    for name, spec in OBSERVERS.items():
        observers[name] = (f"short.{name}_{tag}", "V")
    for name, (expr, unit) in observers.items():
        cards.append({"name": f"{name}_{tag}", "expr": expr, "unit": unit, "comment": "DIAGNOSTIC OBSERVER, ungraded (no limits)"})
    return cards


def instance_step_measurements(instance: str, devices: list[dict[str, Any]], mapping: dict[str, str]) -> list[dict[str, Any]]:
    """The step's own lets for one `driver` instance (all intermediate)."""
    tag = instance.removeprefix("xdrv_")
    mosfets = by_class(devices, "mosfet")
    lets = [("i", f"abs(i(vsh_{tag}))"), ("vpcp", f"abs(i(vpcp_{tag}))"), ("vpcn", f"abs(i(vpcn_{tag}))")]
    for name, spec in OBSERVERS.items():
        if isinstance(spec, tuple):
            node = f"{instance}.xsl_main.{spec[1]}" if spec[0] == "xsl_main" else mapping[spec[0]]
        else:
            node = f"{instance}.{spec}"
        lets.append((name, v(node)))
    step = [
        {"name": f"{name}_{tag}", "expr": expr, "unit": "A" if name.startswith("i") or name.startswith("vpc") else "V", "intermediate": True}
        for name, expr in lets
    ]
    step += [
        {"name": name, "expr": expr, "unit": "V", "intermediate": True}
        for name, expr in [
            pair for key in DRIVER_CLASSES for pair in class_max_pairs(mosfets, key, tag)
        ]
    ]
    return step


def class_max_pairs(mosfets: dict[str, list[dict[str, Any]]], key: str, tag: str) -> list[tuple[str, str]]:
    out: list[tuple[str, str]] = []
    for pair in PAIRS:
        out += class_max_lets(f"m_{tag}_{key}_{pair}", mosfets[key], pair)
    return out


def pad_cards(instance: str, devices: list[dict[str, Any]]) -> list[dict[str, Any]]:
    tag = instance.removeprefix("xpad")
    limit = RATINGS_V["esd"][1]
    cards = []
    for pair in PAIRS:
        cards.append(
            {
                "name": f"m_{tag}_esd_{pair}",
                "expr": f"short.m_{tag}_esd_{pair}",
                "unit": "V",
                "limits": {"max": limit[pair]},
                "spec_row": "E7",
                "comment": f"largest |V_{pair}| over this pad cell's esd_nfet_g5v0d10v5 (pad {tag})",
            }
        )
    cards.append(
        {
            "name": f"dvr_{tag}",
            "expr": f"short.dvr_{tag}",
            "unit": "V",
            "comment": "DIAGNOSTIC OBSERVER, ungraded (no limits): this pad cell's diode_pw2nd_11v0 cathode-minus-anode voltage; negative means forward-biased",
        }
    )
    return cards


def pad_step_measurements(instance: str, devices: list[dict[str, Any]]) -> list[dict[str, Any]]:
    tag = instance.removeprefix("xpad")
    mosfets = by_class(devices, "mosfet")
    lets = class_max_pairs(mosfets, "esd", tag)
    lets += diode_reverse_lets(f"dvr_{tag}", by_class(devices, "diode")["diode"])
    return [{"name": name, "expr": expr, "unit": "V", "intermediate": True} for name, expr in lets]


def device_counts(library: dict[str, dict[str, Any]]) -> dict[str, int]:
    """MOSFETs per class under one `driver` instance (the tests pin these)."""
    ports = library["driver"]["ports"]
    nodes = [f"n{i}" for i in range(len(ports))]
    devices = expand(library, "xdrv", "driver", dict(zip(ports, nodes, strict=True)), "driver")
    return {key: len(group) for key, group in by_class(devices, "mosfet").items()}


# Reuse the 5 mV voltage budget from the E6 settle control. With all wired
# transistor terminals within this budget, any Vgs, Vgd or Vds moves by at
# most 10 mV. The 100 ohm load converts the same budget to 50 uA at a short.
SETTLE_V = 0.005
HOLD_S = 0.060
MAX_STEP_S = 20e-6


def add_hold(request: dict[str, Any], deck_path: Path) -> None:
    """Compare every transient sample with the very .op used for grading.

    The only OP plot is op1. A transient with constant sources computes its
    own initial conditions. A different initial branch therefore fails even
    if it subsequently stays still. Compare all resolved MOS terminals,
    including bodies and the disabled slices, and the signed short current.
    """
    library = load_library()
    transient = []
    cards = request["measurements"]
    op_step = request["analysis_steps"][0]
    fixed = {"0", "vccd", "vddio", "vcmref"}
    for name, subckt, mapping in deck_instances(deck_path, library):
        if subckt != "driver":
            continue
        tag = name.removeprefix("xdrv").lstrip("_")
        devices = expand(library, name, subckt, mapping, deck_path.name)
        nodes = sorted({node for dev in devices for node in dev["nodes"]} - fixed)
        previous = None
        for index, node in enumerate(nodes):
            drift = f"vecmax(abs(v({node}) - v(op1.{node})))"
            expr = f"max({previous}, {drift})" if previous else drift
            previous = f"drift_{tag}_{index}"
            transient.append({"name": previous, "expr": expr, "unit": "V", "intermediate": True})
        if op_step["name"] == "short":
            branch = f"vsh_{tag}"
            op_step["measurements"].append({
                "name": f"signed_{tag}", "expr": f"i({branch})", "unit": "A", "intermediate": True})
            current_drift = f"vecmax(abs(i({branch}) - short.signed_{tag}))"
            transient.append({"name": f"di_{tag}", "expr": current_drift, "unit": "A", "intermediate": True})
            cards.append({"name": f"settle_i_{tag}", "expr": f"hold.di_{tag}", "unit": "A",
                          "limits": {"min": 0, "max": SETTLE_V / 100}})
        cards.append({"name": f"settle_{tag}", "expr": f"hold.{previous}", "unit": "V",
                      "limits": {"min": 0, "max": SETTLE_V}})
    transient.append({"name": "end_time", "expr": "vecmax(time)", "unit": "s", "intermediate": True})
    cards.append({"name": "hold_complete", "expr": "hold.end_time", "unit": "s",
                  "limits": {"min": HOLD_S}})
    request["analysis_steps"].append({
        "name": "hold",
        "analysis": {"kind": "tran", "args": f"{MAX_STEP_S:g} {HOLD_S:g} 0 {MAX_STEP_S:g}"},
        "measurements": transient,
    })


def build_dc_request() -> dict[str, Any]:
    """Preserve the OP measurements and both-state differences of the original DC request."""
    dc = HERE.parent / "driver-dc"
    request = json.loads((dc / "request-op.json").read_text())
    op = []
    for card in request["measurements"]:
        name = card["name"]
        op.append({"name": name, "expr": card["expr"], "unit": card["unit"], "intermediate": True})
        card["expr"] = f"dc.{name}"
    request["analysis_steps"] = [{"name": "dc", "analysis": request.pop("analysis"),
                                  "measurements": op}]
    add_hold(request, dc / request["netlist"])
    return request


def build_request(deck_path: Path) -> dict[str, Any]:
    library = load_library()
    measurements: list[dict[str, Any]] = []
    step_measurements: list[dict[str, Any]] = []
    driver_tags: list[str] = []
    for name, subckt, mapping in deck_instances(deck_path, library):
        devices = expand(library, name, subckt, mapping, f"{deck_path.name}:{name}")
        if subckt == "driver":
            driver_tags.append(name.removeprefix("xdrv_"))
            measurements.extend(instance_cards(name, devices, mapping))
            step_measurements.extend(instance_step_measurements(name, devices, mapping))
        elif subckt == "pad_cell":
            measurements.extend(pad_cards(name, devices))
            step_measurements.extend(pad_step_measurements(name, devices))
        else:
            raise BenchError(f"{deck_path.name}: {name} instantiates {subckt!r}, which the bench does not grade")
    expected = [f"{short}{state}" for state in STATES for short in SHORTS]
    if driver_tags != expected:
        raise BenchError(f"{deck_path.name}: driver instances {driver_tags} differ from {expected}")
    step_names = [m["name"] for m in step_measurements]
    if len(set(step_names)) != len(step_names):
        raise BenchError("duplicate step measurement names")
    defined = set(step_names)
    dangling = [m["name"] for m in measurements if m["expr"].removeprefix("short.") not in defined]
    if dangling:
        raise BenchError(f"top-level cards read no step result: {dangling[:3]}")
    request = {
        "netlist": DECK,
        "models": {
            "pdk": "sky130A",
            "lib": "libs.tech/ngspice/sky130.lib.spice",
        },
        "corners": G75_CORNERS,
        "analysis_steps": [
            {
                "name": "short",
                "analysis": {"kind": "op", "args": ""},
                "measurements": step_measurements,
            }
        ],
        "measurements": measurements,
        "options": {
            "timeout_s": 360,
            "stage_model_inputs": True,
            "ngspice_init": ["set wnflag=1", "set num_threads=1"],
            "node_voltage_bounds": {"min": -0.5, "max": 4.0},
        },
        "batch": {"capacity_wait_s": 600},
    }
    add_hold(request, deck_path)
    return request


def render(request: dict[str, Any]) -> str:
    return json.dumps(request, indent=2, ensure_ascii=False) + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--check", action="store_true", help="fail if the committed request differs")
    args = parser.parse_args(argv)
    try:
        outputs = {HERE / REQUEST: render(build_request(HERE / DECK)),
                   HERE.parent / "driver-dc/request.json": render(build_dc_request())}
    except (OSError, BenchError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    for path, rendered in outputs.items():
        if args.check:
            if not path.is_file() or path.read_text(encoding="utf-8") != rendered:
                print(f"error: {path.name} is out of date; regenerate with {Path(__file__).name}", file=sys.stderr)
                return 1
        else:
            path.write_text(rendered, encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
