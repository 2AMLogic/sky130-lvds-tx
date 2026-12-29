#!/usr/bin/env python3
"""Derive the pad-reachable junctions of design/lvds_tx_analog.spice (issue #277).

Row P4a binds to "every p+/n-well, n-well/p-substrate and n+/p-substrate
junction reachable from the pads", where reachable means a DC path from
either pad through device channels or junctions with every rail at 0 V
(DR-011). This module derives that list from the committed netlist so the
decision record, the bench and test_p4a_junction_coverage.py share one
source instead of three hand-kept copies.

  python3 sim/unpowered-pad/derive_junctions.py            # the list, as Markdown
  python3 sim/unpowered-pad/derive_junctions.py --json     # the same, as JSON
  python3 sim/unpowered-pad/derive_junctions.py <netlist>  # another netlist

Model of a DC path (DR-011 section 2):

* MOSFET: the drain-source channel, and the drain-bulk and source-bulk
  junctions. The gate is oxide, so it is neither a path nor a junction.
* pfet: the bulk is an n-well. Its junction to the p-substrate is not an
  element of the sky130 subcircuit, but it is a physical junction the bench
  grades (ja_<slice>_nwsub), so it is derived. nfet bulks are the substrate.
* diode: anode to cathode, one junction. The pad diode (`diode_pw2nd_11v0`)
  is n+ diffusion in a p-well (libs.tech/magic/sky130A.tech), so its cathode
  is an n+ region and the anode is the p-well; no second junction to the
  substrate is derived.
* resistor (res_high_po): a DC path between its two terminals. Its body pin
  carries only capacitors in the sky130 subcircuit, so it is no junction.
* Only the exact models in MODEL_FLAVOUR have these rules; any other PDK
  model is refused.
* The DUT's ports take the node names the bench's `xtb` instance wires to
  them, by position.
* Anything else is refused: a primitive element (R, C, D, ...), a directive
  other than .subckt/.ends/.end, or an instance outside a .subckt could be a
  DC path the derivation would miss.
* Rails and the bench's 0 V inputs are anchors: the pad potential cannot
  propagate through an ideal 0 V source, so the search never expands one.

A junction is reachable when the pad can move the potential of at least one
of its terminals: anode or cathode in the reachable non-anchor node set.
Two kinds are reachable but cannot be forward-biased by construction and
carry no probe: a junction whose anode and cathode are the same net (a
device with the diffusion shorted to its well), and one whose both
terminals are anchors.
"""

import argparse
import json
import re
import sys
from collections import OrderedDict
from pathlib import Path

HERE = Path(__file__).resolve().parent
NETLIST = HERE.parent.parent / "design" / "lvds_tx_analog.spice"
TOP = "lvds_tx_analog"
BENCH = HERE / "tb_unpowered.spice"

DUT = "xtb"
SUBSTRATE = "vssio"
PADS = ("padp", "padn")
RAILS = ("vccd", "vddio", "vssio")
CORE_INPUTS = ("d0", "d0b", "d1", "d1b", "clk", "en", "em0", "em1", "iref", "vcmref")
ANCHORS = frozenset(("0",) + RAILS + CORE_INPUTS)

# The models whose junctions and DC paths have been checked, by exact name. A
# family prefix is not enough: res_generic_nd carries body diodes that
# res_high_po does not, and diode_pd2nw is p+/n-well where diode_pw2nd is n+
# in p-well. Add a model only together with its rule in junctions_of/dc_edges.
MODEL_FLAVOUR = {
    "sky130_fd_pr__pfet_01v8": "pfet",
    "sky130_fd_pr__pfet_g5v0d10v5": "pfet",
    "sky130_fd_pr__nfet_01v8": "nfet",
    "sky130_fd_pr__nfet_g5v0d10v5": "nfet",
    "sky130_fd_pr__esd_nfet_g5v0d10v5": "nfet",
    "sky130_fd_pr__diode_pw2nd_11v0": "diode",
    "sky130_fd_pr__res_high_po_1p41": "resistor",
}
PDK_MODEL = re.compile(r"^sky130_fd_pr__")
PARAM_REF = re.compile(r"\{(\w+)\}")

CLASS_PNW = "p+/n-well"
CLASS_NWSUB = "n-well/p-substrate"
CLASS_NSUB = "n+/p-substrate"

PIN_ORDER = {
    "pfet": ("d", "g", "s", "b"),
    "nfet": ("d", "g", "s", "b"),
    "diode": ("a", "c"),
    "resistor": ("r0", "r1", "b"),
}


class UnknownDevice(Exception):
    """A device the derivation has no DC-path or junction model for."""


def flavour_of(model):
    try:
        return MODEL_FLAVOUR[model]
    except KeyError:
        raise UnknownDevice(model) from None


def logical_lines(text):
    """Join '+' continuations and drop comment lines and inline '$' comments."""
    out = []
    for raw in text.splitlines():
        line = raw.split("$", 1)[0].strip() if "$" in raw else raw.strip()
        if not line or line.startswith("*"):
            continue
        if line.startswith("+"):
            if out:
                out[-1] += " " + line[1:].strip()
            continue
        out.append(line)
    return out


def parse_params(tokens):
    params = OrderedDict()
    for token in tokens:
        if "=" not in token:
            raise ValueError(f"expected key=value, got {token!r}")
        key, value = token.split("=", 1)
        params[key.lower()] = value
    return params


class Subckt:
    def __init__(self, name, ports, params):
        self.name = name
        self.ports = ports
        self.params = params
        self.instances = []


class Instance:
    def __init__(self, name, nodes, model, params):
        self.name = name
        self.nodes = nodes
        self.model = model
        self.params = params


class Device:
    """A flattened PDK device: hierarchical path, model, pins to bench nodes."""

    def __init__(self, path, model, pins, params):
        self.path = path
        self.model = model
        self.pins = pins
        self.params = params

    @property
    def flavour(self):
        return flavour_of(self.model)


def parse_netlist(text):
    """Return {name: Subckt} for every .subckt in the netlist text."""
    lines = logical_lines(text)
    defined = {
        line.split()[1].lower() for line in lines if line.lower().startswith(".subckt")
    }
    subckts = {}
    current = None
    for line in lines:
        tokens = line.split()
        head = tokens[0].lower()
        if head == ".subckt":
            with_value = [i for i, t in enumerate(tokens[1:], 1) if "=" in t]
            end = with_value[0] if with_value else len(tokens)
            ports = [p.lower() for p in tokens[2:end]]
            params = parse_params(tokens[end:])
            current = Subckt(tokens[1].lower(), ports, params)
            subckts[current.name] = current
        elif head == ".ends":
            current = None
        elif head == ".end":
            continue
        elif current is None or not head.startswith("x"):
            raise UnknownDevice(f"unclassified statement: {line}")
        else:
            # A PDK model token wins over a subcircuit name: nets and subcircuit
            # names are separate namespaces, so a net may be named like one.
            pdk_at = next(
                (i for i, t in enumerate(tokens[1:], 1) if PDK_MODEL.match(t.lower())),
                None,
            )
            sub_at = next(
                (i for i, t in enumerate(tokens[1:], 1) if t.lower() in defined), None
            )
            model_at = pdk_at if pdk_at is not None else sub_at
            if model_at is None:
                raise ValueError(f"{tokens[0]}: no subcircuit or PDK model name")
            current.instances.append(
                Instance(
                    tokens[0].lower(),
                    [n.lower() for n in tokens[1:model_at]],
                    tokens[model_at].lower(),
                    parse_params(tokens[model_at + 1 :]),
                )
            )
    return subckts


def substitute(value, scope):
    """Resolve {NAME} references in an instance parameter against the scope."""
    return PARAM_REF.sub(
        lambda m: str(scope.get(m.group(1).lower(), m.group(0))), value
    )


def bench_nodes(bench, top=TOP, dut=DUT):
    """The bench nodes on the `dut` instance of `top`, in positional order."""
    found = [
        tokens
        for tokens in (
            line.lower().split()
            for line in logical_lines(Path(bench).read_text(encoding="utf-8"))
        )
        if tokens[0] == dut
    ]
    if len(found) != 1 or found[0][-1] != top:
        raise ValueError(f"{bench}: expected one `{dut} ... {top}` instance")
    return found[0][1:-1]


def flatten(subckts, top=TOP, dut=DUT, bench=BENCH):
    """Flatten `top` as bench instance `dut` into a list of PDK devices.

    A top-level port is named by the node `bench` wires it to, by position
    (PADP, VCCD, ...); with bench=None, by the port's own name. Any other node
    is named by its hierarchical bench path (xtb.xdrv.xsl_main.well), the
    name the bench's observers use.
    """
    devices = []

    def expand(sub, node_map, scope, prefix):
        for inst in sub.instances:
            if inst.model in subckts:
                child = subckts[inst.model]
                child_node_map = {
                    port: node_map.get(node, prefix + node)
                    for port, node in zip(child.ports, inst.nodes)
                }
                child_scope = {k: substitute(v, scope) for k, v in child.params.items()}
                child_scope.update(
                    {k: substitute(v, scope) for k, v in inst.params.items()}
                )
                expand(child, child_node_map, child_scope, prefix + inst.name + ".")
            else:
                pins = PIN_ORDER[flavour_of(inst.model)]
                if len(inst.nodes) != len(pins):
                    raise ValueError(
                        f"{prefix}{inst.name}: {len(inst.nodes)} nodes for a {inst.model}"
                    )
                pins_map = {
                    pin: node_map.get(node, prefix + node)
                    for pin, node in zip(pins, inst.nodes)
                }
                params = OrderedDict(
                    (k, substitute(v, scope)) for k, v in inst.params.items()
                )
                devices.append(Device(prefix + inst.name, inst.model, pins_map, params))

    top_sub = subckts[top]
    nodes = top_sub.ports if bench is None else bench_nodes(bench, top, dut)
    if len(nodes) != len(top_sub.ports):
        raise ValueError(
            f"{bench}: {len(nodes)} nodes for the {len(top_sub.ports)} ports of {top}"
        )
    expand(top_sub, dict(zip(top_sub.ports, nodes)), dict(top_sub.params), dut + ".")
    return devices


def junctions_of(device):
    """Yield (terminal, anode, cathode, junction_class) for one device.

    `terminal` names the diffusion: 'd' or 's' for a MOSFET, 'a' for a diode.
    A pfet's well-to-substrate junction is one per well, attributed to 'b'.
    Forward bias is V(anode) - V(cathode).
    """
    flavour = device.flavour
    p = device.pins
    if flavour == "pfet":
        yield "d", p["d"], p["b"], CLASS_PNW
        yield "s", p["s"], p["b"], CLASS_PNW
        yield "b", SUBSTRATE, p["b"], CLASS_NWSUB
    elif flavour == "nfet":
        if p["b"] != SUBSTRATE:
            raise ValueError(f"{device.path}: nfet bulk {p['b']} is not the substrate")
        yield "d", SUBSTRATE, p["d"], CLASS_NSUB
        yield "s", SUBSTRATE, p["s"], CLASS_NSUB
    elif flavour == "diode":
        # diode_pw2nd_11v0 is n+ in p-well: one junction, classed with the
        # n+/p-substrate pairs by row P4a (#211).
        yield "a", p["a"], p["c"], CLASS_NSUB


def dc_edges(device):
    """Yield (node_a, node_b) DC paths of a device: channels, junctions, resistors."""
    flavour = device.flavour
    p = device.pins
    if flavour in ("pfet", "nfet"):
        yield p["d"], p["s"]
        for _, anode, cathode, _ in junctions_of(device):
            yield anode, cathode
    elif flavour == "diode":
        yield p["a"], p["c"]
    elif flavour == "resistor":
        yield p["r0"], p["r1"]


def reachable_nodes(devices, seeds=PADS, anchors=ANCHORS):
    """Nodes the pad potential can reach through DC paths, anchors unexpanded."""
    adjacency = OrderedDict()
    for device in devices:
        for a, b in dc_edges(device):
            if a != b:
                adjacency.setdefault(a, []).append(b)
                adjacency.setdefault(b, []).append(a)
    visited = set(seeds)
    frontier = list(seeds)
    while frontier:
        node = frontier.pop()
        if node in anchors:
            continue
        for neighbour in adjacency.get(node, ()):
            if neighbour not in visited:
                visited.add(neighbour)
                frontier.append(neighbour)
    return visited


def node_order(node):
    """Sort key: pads first, then anchors, then the rest alphabetically."""
    return (node not in PADS, node not in ANCHORS, node)


def derive(
    netlist=NETLIST,
    top=TOP,
    dut=DUT,
    seeds=PADS,
    anchors=ANCHORS,
    bench=BENCH,
):
    """Return the derivation as an OrderedDict (see render_markdown)."""
    subckts = parse_netlist(Path(netlist).read_text(encoding="utf-8"))
    devices = flatten(subckts, top, dut, bench)
    visited = reachable_nodes(devices, seeds, anchors)
    movable = visited - anchors
    junctions = OrderedDict()
    degenerate = []
    anchored = []
    untouched = set()
    touched = set()
    for device in devices:
        if device.flavour == "resistor":
            continue
        for terminal, anode, cathode, jclass in junctions_of(device):
            if anode in movable or cathode in movable:
                touched.add(device.path)
            elif anode in anchors and cathode in anchors:
                anchored.append((device.path, terminal, anode, cathode))
                continue
            if anode == cathode:
                degenerate.append((device.path, terminal, anode))
                continue
            if anode not in movable and cathode not in movable:
                continue
            key = (anode, cathode)
            entry = junctions.setdefault(
                key,
                {"anode": anode, "cathode": cathode, "class": jclass, "members": []},
            )
            if entry["class"] != jclass:
                raise ValueError(f"{key}: class {jclass} differs from {entry['class']}")
            entry["members"].append([device.path, terminal])
    untouched = {d.path for d in devices if d.flavour != "resistor"} - touched
    by_block = OrderedDict()
    for path in sorted(untouched):
        block = path.split(".")[1]
        by_block[block] = by_block.get(block, 0) + 1
    for entry in junctions.values():
        entry["members"].sort()
    return OrderedDict(
        [
            ("netlist", str(Path(netlist).name)),
            ("dut_instance", dut),
            ("seeds", list(seeds)),
            ("anchors", sorted(anchors)),
            ("substrate", SUBSTRATE),
            ("device_count", len(devices)),
            ("reachable_devices", len(touched)),
            ("unreachable_devices", len(untouched)),
            ("unreachable_by_block", OrderedDict(sorted(by_block.items()))),
            ("reached_anchors", sorted(visited & anchors)),
            ("reachable_nodes", sorted(movable, key=node_order)),
            (
                "junctions",
                sorted(
                    junctions.values(),
                    key=lambda j: (
                        j["class"],
                        node_order(j["anode"]),
                        node_order(j["cathode"]),
                    ),
                ),
            ),
            ("degenerate_junctions", sorted(degenerate)),
            ("anchored_junctions", sorted(anchored)),
            ("unreachable_device_list", sorted(untouched)),
        ]
    )


# ---------------------------------------------------------------------------
# Probe names. Every reachable junction has one signed forward-bias probe,
# V(anode) - V(cathode), reported under this name in both DC requests. Names
# that predate this module (the ja_<slice>_*, ja_pre_* and ja_nsub_pad* cards)
# are kept; the rest follow the same scheme.
# ---------------------------------------------------------------------------

PAD_PROBES = {("vssio", "padp"): "ja_nsub_padp", ("vssio", "padn"): "ja_nsub_padn"}
PRE_PROBES = {
    ("xtb.xpre.in_3pma", "vccd"): "ja_pre_gpa",
    ("xtb.xpre.in_3pmb", "vccd"): "ja_pre_gpb",
    ("xtb.xpre.in_3nma", "vccd"): "ja_pre_gna",
    ("xtb.xpre.in_3nmb", "vccd"): "ja_pre_gnb",
    ("xtb.xpre.in_3pea", "vccd"): "ja_pre_xpa",
    ("xtb.xpre.in_3peb", "vccd"): "ja_pre_xpb",
    ("xtb.xpre.in_3nea", "vccd"): "ja_pre_xna",
    ("xtb.xpre.in_3neb", "vccd"): "ja_pre_xnb",
}
# Per drv_slice: the four switch-gate nets the slice takes.
SLICE_GATES = {
    "main": ("gpa", "gpb", "gna", "gnb"),
    "e0": ("xpa", "xpb", "xna", "xnb"),
    "e1a": ("xpa", "xpb", "xna", "xnb"),
    "e1b": ("xpa", "xpb", "xna", "xnb"),
}
# The predriver's four isolation groups: outer gate nets, inner nodes, the
# floating well, the gate-driver output, and the probe-name tag of each node.
TG_GROUPS = {
    "m": {
        "gates": ("gpa", "gpb"),
        "inner": ("in_3pma", "in_3pmb"),
        "well": "pwm",
        "gate": "gim",
        "prefix": "tg",
    },
    "e": {
        "gates": ("xpa", "xpb"),
        "inner": ("in_3pea", "in_3peb"),
        "well": "pwe",
        "gate": "gie",
        "prefix": "tg",
    },
    "nm": {
        "gates": ("gna", "gnb"),
        "inner": ("in_3nma", "in_3nmb"),
        "well": "pwn",
        "gate": "gin",
        "prefix": "ntg",
    },
    "nx": {
        "gates": ("xna", "xnb"),
        "inner": ("in_3nea", "in_3neb"),
        "well": "pwx",
        "gate": "gix",
        "prefix": "ntg",
    },
}
TG_TAG = {
    "in_3pma": "pma",
    "in_3pmb": "pmb",
    "in_3pea": "pea",
    "in_3peb": "peb",
    "in_3nma": "nma",
    "in_3nmb": "nmb",
    "in_3nea": "nea",
    "in_3neb": "neb",
}


def probe_name(anode, cathode):
    """The signed forward-bias probe name for a reachable junction."""
    key = (anode, cathode)
    if key in PAD_PROBES:
        return PAD_PROBES[key]
    if key in PRE_PROBES:
        return PRE_PROBES[key]
    for s, (ga, gb, gna, gnb) in SLICE_GATES.items():
        prefix = f"xtb.xdrv.xsl_{s}."
        well, top, bot, xmpw, nbr = (
            prefix + net for net in ("well", "top", "bot", "xmpw", "nbr")
        )
        table = {
            ("padp", well): f"ja_{s}_mspa_d",
            ("padn", well): f"ja_{s}_mspb_d",
            (top, well): f"ja_{s}_msp_s",
            ("vccd", well): f"ja_{s}_mwv_s",
            (f"xtb.{ga}", well): f"ja_{s}_mgta_d",
            (f"xtb.{gb}", well): f"ja_{s}_mgtb_d",
            (f"xtb.{gna}", well): f"ja_{s}_mgna_d",
            (f"xtb.{gnb}", well): f"ja_{s}_mgnb_d",
            (bot, well): f"ja_{s}_mbta_d",
            ("vssio", well): f"ja_{s}_nwsub",
            ("vssio", bot): f"ja_{s}_mbn",
            (top, xmpw): f"ja_mpx_t_{s}",
            ("vddio", xmpw): f"ja_mpx_v_{s}",
            ("vssio", xmpw): f"ja_mpx_n_{s}",
            ("vssio", nbr): f"ja_{s}_nbr",
        }
        if key in table:
            return table[key]
    for g, group in TG_GROUPS.items():
        xpre = lambda net: f"xtb.xpre.{net}"
        well = xpre(group["well"])
        gate = xpre(group["gate"])
        nodes = {net: net for net in group["gates"]}
        nodes.update({net: TG_TAG[net] for net in group["inner"]})
        for net, tag in nodes.items():
            node = f"xtb.{net}" if net in group["gates"] else xpre(net)
            if key == (node, well):
                return f"ja_{group['prefix']}_{g}_{tag}"
            if key == ("vssio", node):
                return f"ja_{group['prefix']}n_{g}_{tag}"
        if key == ("vccd", well):
            return f"ja_{group['well']}_vccd"
        if key == (gate, well):
            return f"ja_{group['gate']}_{group['well']}"
        if key == ("vssio", gate):
            return f"ja_{group['gate']}_nsub"
        if key == ("vssio", well):
            return f"ja_{group['well']}_nwsub"
    raise KeyError(f"no probe-name scheme for junction {key}")


def forward_bias(anode, cathode):
    """The bench expression for a junction's signed forward bias."""
    return f"v({anode}) - v({cathode})"


def render_markdown(result):
    lines = [
        f"Netlist `{result['netlist']}`, instantiated as `{result['dut_instance']}`. "
        f"Devices in the flattened DUT: {result['device_count']}; with at least one reachable "
        f"junction: {result['reachable_devices']}; with none: {result['unreachable_devices']} ("
        + ", ".join(f"`{k}` {v}" for k, v in result["unreachable_by_block"].items())
        + ").",
        "",
        "Reachable non-anchor nodes ("
        + str(len(result["reachable_nodes"]))
        + "): "
        + ", ".join(f"`{n}`" for n in result["reachable_nodes"]),
        "",
        "Anchors reached: "
        + ", ".join(f"`{n}`" for n in result["reached_anchors"])
        + ".",
        "",
        "| # | Class | Anode | Cathode | Probe | Members (device, diffusion) |",
        "|---|---|---|---|---|---|",
    ]
    for i, j in enumerate(result["junctions"], 1):
        members = "; ".join(f"`{m[0]}` {m[1]}" for m in j["members"])
        lines.append(
            f"| {i} | {j['class']} | `{j['anode']}` | `{j['cathode']}` | "
            f"`{probe_name(j['anode'], j['cathode'])}` | {members} |"
        )
    lines.append("")
    lines.append(
        f"Reachable but zero by construction: {len(result['degenerate_junctions'])} diffusions with "
        f"anode = cathode; {len(result['anchored_junctions'])} with both terminals anchors."
    )
    return "\n".join(lines)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("netlist", nargs="?", default=str(NETLIST))
    parser.add_argument(
        "--json", action="store_true", help="print JSON instead of Markdown"
    )
    args = parser.parse_args(argv)
    result = derive(args.netlist)
    if args.json:
        for j in result["junctions"]:
            j["probe"] = probe_name(j["anode"], j["cathode"])
            j["expr"] = forward_bias(j["anode"], j["cathode"])
        print(json.dumps(result, indent=2))
    else:
        print(render_markdown(result))
    return 0


if __name__ == "__main__":
    sys.exit(main())
