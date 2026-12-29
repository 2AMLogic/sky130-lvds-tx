#!/usr/bin/env python3
"""Per-junction binding corners from the issue #277 reports (DR-011 section 5).

The binding corners cover the converged 125 C units only; no binding corner
exists over the full grid. The probe set is that of the requests the grid ran
(results/issue-277/request-sweep-{a,b}.json), which graded all 122 cards.

For every graded P4a probe of both DC requests: the converged unit with the
largest forward bias (the binding corner), its value and verdict, and the
units that are open. A reading at an inconclusive unit is a diagnostic, not
a verdict, so it is reported apart (open_max) and never as the binding
corner. The input is the committed evidence under results/issue-277/, so the
record's table uses the as-run observer expressions and DUT wiring. The
report's netlist closure identifies their archived bytes by SHA-256.

  python3 sim/unpowered-pad/p4a_binding_corners.py            # Markdown tables
  python3 sim/unpowered-pad/p4a_binding_corners.py --json     # the same, as JSON
"""

import argparse
import gzip
import hashlib
import json
import re
import sys
from collections import OrderedDict
from pathlib import Path

import derive_junctions as dj

HERE = Path(__file__).resolve().parent
RESULTS = HERE / "results" / "issue-277"
OUTPUT = RESULTS / "p4a-binding.json"
SWEEPS = ("sweep-a", "sweep-b")
LIMIT = 0.3
CONVERGED = ("pass", "fail")


DIFFERENCE = re.compile(r"^v\((\S+)\)-v\((\S+)\)$")
OBSERVER = re.compile(r"^(B\S+)\s+(\S+)\s+0\s+V\s*=\s*(.+)$")
OBSERVER_FILES = ("tb_unpowered.spice", "tb_p4a_junctions.spice")


def observer_expressions(directory):
    """{observer node: expression} for the behavioural voltage sources the DC benches see."""
    found = {}
    for name in OBSERVER_FILES:
        for line in dj.logical_lines((directory / name).read_text(encoding="utf-8")):
            match = OBSERVER.match(line)
            if match:
                found[match.group(2).lower()] = match.group(3).lower().replace(" ", "")
    return found


def probe_pairs(request_path, netlist_closure):
    """{probe name: (anode, cathode, class)} for the graded P4a cards of a request.

    The pair is read from the card itself (its par() expression or the observer
    node it reads), so a junction read under two names resolves twice.
    """
    request = json.loads(Path(request_path).read_text(encoding="utf-8"))
    directory = Path(request_path).parent
    # The report records these inputs by their checkout paths. The archive
    # stores their original bytes together, including the bench's XTB wiring.
    hashes = {entry["path"]: entry["sha256"] for entry in netlist_closure}
    netlist = directory / "lvds_tx_analog.spice"
    for original in (
        "design/lvds_tx_analog.spice",
        *(f"sim/unpowered-pad/{name}" for name in OBSERVER_FILES),
    ):
        snapshot = directory / Path(original).name
        if hashlib.sha256(snapshot.read_bytes()).hexdigest() != hashes.get(original):
            raise ValueError(f"{snapshot}: does not match the report's netlist closure")
    classes = {
        (j["anode"], j["cathode"]): j["class"]
        for j in dj.derive(netlist, bench=directory / "tb_unpowered.spice")["junctions"]
    }
    observers = observer_expressions(directory)
    pairs = OrderedDict()
    for measurement in request["measurements"]:
        if measurement.get("spec_row") != "P4a" or measurement.get("limits") != {
            "max": LIMIT
        }:
            continue
        expression = (
            re.search(r"\bMAX\s+(.*)$", measurement["spice"])
            .group(1)
            .strip()
            .lower()
            .replace(" ", "")
        )
        if expression.startswith("par('"):
            expression = expression[5:-2]
        elif expression.startswith("v("):
            expression = observers[expression[2:-1]]
        match = DIFFERENCE.match(expression)
        if not match:
            raise ValueError(
                f"{measurement['name']}: {expression!r} is not one anode minus one cathode"
            )
        pairs[measurement["name"]] = (
            match.group(1),
            match.group(2),
            classes[(match.group(1), match.group(2))],
        )
    return pairs


def load_report(path):
    opener = gzip.open if path.suffix == ".gz" else open
    with opener(path, "rt", encoding="utf-8") as handle:
        return json.load(handle)


def worst(name, units):
    """The unit among `units` whose reading of `name` is largest, or None."""
    read = [u for u in units if u["values"].get(name, {}).get("value") is not None]
    if not read:
        return None
    unit = max(read, key=lambda u: u["values"][name]["value"])
    return {
        "corner": unit["corner"],
        "value": unit["values"][name]["value"],
        "status": unit["values"][name]["status"],
    }


def binding(report_path, request_path):
    report = load_report(report_path)
    probes = probe_pairs(request_path, report["environment"]["netlist_closure"])
    units = [
        {
            "corner": corner["corner_id"],
            "status": corner["status"],
            "diagnostics": sorted(
                {d.get("code", "") for d in corner.get("diagnostics") or []}
            ),
            "values": {m["name"]: m for m in corner["measurements"]},
        }
        for corner in report["corners"]
    ]
    converged = [u for u in units if u["status"] in CONVERGED]
    open_units = [u for u in units if u["status"] not in CONVERGED]
    rows = []
    for name, (anode, cathode, jclass) in probes.items():
        bound = worst(name, converged)
        rows.append(
            OrderedDict(
                [
                    ("probe", name),
                    ("pair", [anode, cathode]),
                    ("class", jclass),
                    (
                        "binding",
                        None
                        if bound is None
                        else OrderedDict(
                            [
                                ("corner", bound["corner"]),
                                ("value", bound["value"]),
                                ("status", bound["status"]),
                            ]
                        ),
                    ),
                    (
                        "failing",
                        sorted(
                            u["corner"]
                            for u in converged
                            if u["values"][name]["status"] == "fail"
                        ),
                    ),
                    ("open_max", worst(name, open_units)),
                ]
            )
        )
    valueless = sum(
        1
        for u in units
        for name in probes
        if u["values"].get(name, {}).get("value") is None
    )
    return OrderedDict(
        [
            ("report", Path(report_path).name),
            ("status", report["status"]),
            ("limit", LIMIT),
            ("unit_count", len(units)),
            ("converged", [u["corner"] for u in converged]),
            (
                "open",
                [
                    OrderedDict(
                        [("corner", u["corner"]), ("diagnostics", u["diagnostics"])]
                    )
                    for u in open_units
                ],
            ),
            ("valueless", valueless),
            ("probes", rows),
        ]
    )


def render(results=RESULTS):
    return OrderedDict(
        (
            sweep,
            binding(
                results / f"report-{sweep}.json.gz", results / f"request-{sweep}.json"
            ),
        )
        for sweep in SWEEPS
    )


def render_bytes(data):
    return (json.dumps(data, indent=2, ensure_ascii=False) + "\n").encode("utf-8")


def label(corner_id):
    process, _, temp = corner_id.split("/")
    return f"`{process}`/{temp.replace('C', ' °C').replace('-', '−')}"


def fmt_open(opened):
    return (
        "—" if opened is None else f"{opened['value']:.6g} at {label(opened['corner'])}"
    )


def render_markdown(data):
    lines = []
    for sweep in SWEEPS:
        s = data[sweep]
        lines.append(
            f"**{sweep}**: report status `{s['status']}`, {len(s['converged'])} of {s['unit_count']} units converged, "
            f"{s['valueless']} valueless readings."
        )
        lines.append("")
        lines.append(
            "| Probe | Class | Binding corner | Value (V) | Verdict | Open units | Largest open-unit reading (V) |"
        )
        lines.append("|---|---|---|---:|---|---:|---|")
        for row in s["probes"]:
            lines.append(render_row(row, len(s["open"])))
        lines.append("")
    return "\n".join(lines)


def render_row(row, open_count):
    bound = row["binding"]
    if bound is None:
        return f"| `{row['probe']}` | {row['class']} | none converged | — | open | {open_count} | {fmt_open(row['open_max'])} |"
    verdict = "**FAIL**" if bound["status"] == "fail" else "pass"
    return (
        f"| `{row['probe']}` | {row['class']} | {label(bound['corner'])} | {bound['value']:.6g} | {verdict} | "
        f"{open_count} | {fmt_open(row['open_max'])} |"
    )


def render_markdown_joined(data):
    """One row per junction, both sweeps side by side; the four pairs read under two names keep one row."""
    by_probe = {
        sweep: {row["probe"]: row for row in data[sweep]["probes"]} for sweep in SWEEPS
    }
    keep = [name for name in by_probe["sweep-a"] if not name.endswith("_mqt_d")]
    lines = []
    for sweep in SWEEPS:
        s = data[sweep]
        lines.append(
            f"**{sweep}**: report status `{s['status']}`, {len(s['converged'])} of {s['unit_count']} units converged "
            f"({', '.join(label(c) for c in s['converged'])}); open {', '.join(label(u['corner']) for u in s['open'])}; "
            f"{s['valueless']} valueless readings."
        )
        lines.append("")
    lines.append(
        "| Probe | Class | A: binding corner | A: V | A: open max | B: binding corner | B: V | B: open max |"
    )
    lines.append("|---|---|---|---:|---:|---|---:|---:|")
    for name in keep:
        a, b = by_probe["sweep-a"][name], by_probe["sweep-b"][name]
        cells = []
        for row in (a, b):
            bound = row["binding"]
            cells += [
                "—" if bound is None else label(bound["corner"]),
                "—" if bound is None else f"{bound['value']:.4g}",
                fmt_open(row["open_max"]).replace(" at ", " "),
            ]
        lines.append(f"| `{name}` | {a['class']} | " + " | ".join(cells) + " |")
    return "\n".join(lines)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--json", action="store_true")
    parser.add_argument(
        "--joined",
        action="store_true",
        help="one row per junction, both sweeps side by side",
    )
    parser.add_argument(
        "--write", action="store_true", help="write results/issue-277/p4a-binding.json"
    )
    args = parser.parse_args(argv)
    data = render()
    if args.write:
        OUTPUT.write_bytes(render_bytes(data))
        print(f"wrote {OUTPUT.relative_to(HERE)}")
    if args.json:
        print(json.dumps(data, indent=2))
    elif args.joined:
        print(render_markdown_joined(data))
    else:
        print(render_markdown(data))
    return 0


if __name__ == "__main__":
    sys.exit(main())
