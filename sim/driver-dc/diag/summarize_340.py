#!/usr/bin/env python3
"""Markdown tables from the two issue #340 fleet reports.

Usage: summarize_340.py startup REPORT [...REPORT]
       summarize_340.py strict REPORT [...]

`startup` prints one row per sequence of `diag/request-startup.json`: the
end-of-sequence V_OD and V_OS in both data states, I(VDDIO), the floating well,
the settling figure and the three excursions. `strict` prints the strict G75
(`diag/request-g75-strict.json`): per-row pass / fail / inconclusive counts
under `fail_on_diagnostic`, then every unit that is not a pass with its
diagnostic codes and its graded values. Reports may be gzipped; several are
concatenated (a sharded run collected with `--collect-partial`), and a unit
appearing twice is an error.

An inconclusive or errored unit is never counted as a pass, and its values
are printed for reading only.
"""

import argparse
from functools import partial
import gzip
import json
from pathlib import Path
import sys

import gen_startup

GRADED = ("v_od_1", "v_od_0", "v_os_1", "v_os_0", "v_os_reg_1", "v_os_reg_0")
STARTUP_COLUMNS = (
    "Sequence", "Status", "V_OD 1 / 0 (mV)", "V_OS 1 / 0 (V)", "I(VDDIO) (mA)",
    "XMPW (V)", "pp (nV)", "V_OD max (mV)", "V_OS max (V)", "I max (mA)", "Wall (s)",
)


def load(paths):
    opener = {True: gzip.open, False: open}
    corners = []
    for path in paths:
        with opener[str(path).endswith(".gz")](path, "rt", encoding="utf-8") as handle:
            corners.extend(json.load(handle)["corners"])
    seen = set()
    for corner in corners:
        if corner["corner_id"] in seen:
            raise ValueError(f"repeated corner_id {corner['corner_id']!r}")
        seen.add(corner["corner_id"])
    return corners


def values(corner):
    return {m["name"]: m for m in corner["measurements"]}


def reading(measured, name):
    return measured[name]["value"] if name in measured else None


def fmt(value, scale=1.0, digits=3):
    if value is None:
        return "—"
    return f"{value * scale:.{digits}f}"


def startup_rows(corners):
    rows = []
    order = {name: i for i, (name, _) in enumerate(gen_startup.sequences())}
    for corner in corners:
        m = values(corner)
        v = partial(reading, m)
        name = gen_startup.label(corner["params"])
        rows.append((order[name], (
            name, corner["status"],
            f"{fmt(v('v_od_1'), 1e3, 1)} / {fmt(v('v_od_0'), 1e3, 1)}",
            f"{fmt(v('v_os_1'))} / {fmt(v('v_os_0'))}",
            fmt(v("i_vddio"), 1e3),
            fmt(v("xmpw"), 1, 4),
            fmt(v("settled"), 1e9, 2),
            fmt(v("v_od_1_max"), 1e3, 1),
            fmt(v("v_os_1_max")),
            fmt(v("i_vddio_max"), 1e3, 2),
            fmt(corner.get("runtime_s"), 1, 1),
        )))
    rows.sort()
    return [row for _, row in rows]


def strict_summary(corners):
    """Per graded row: units whose value is within limits and that pass as a
    unit, units whose value is within limits but whose unit is inconclusive or
    errored, and units whose value misses."""
    tally = {}
    for corner in corners:
        for m in corner["measurements"]:
            if m.get("margin") is None:
                continue
            counts = tally.setdefault(m["name"], {"pass": 0, "in limits, not a pass": 0, "fail": 0})
            if m["status"] != "pass":
                counts["fail"] += 1
            elif corner["status"] == "pass":
                counts["pass"] += 1
            else:
                counts["in limits, not a pass"] += 1
    return tally


def strict_units(corners):
    units = []
    for corner in corners:
        if corner["status"] == "pass":
            continue
        m = values(corner)
        codes = ", ".join(d["code"] for d in corner.get("diagnostics", [])) or "—"
        v = partial(reading, m)
        units.append((
            corner["corner_id"], corner["status"], codes,
            *(fmt(v(name), 1e3 if name.startswith("v_od") else 1, 4) for name in GRADED),
            fmt(v("xmpw"), 1, 4),
            fmt(abs(v("ivddio")), 1e3, 3) if v("ivddio") is not None else "—",
        ))
    return units


def markdown(header, rows):
    out = ["| " + " | ".join(header) + " |", "|" + "---|" * len(header)]
    out.extend("| " + " | ".join(str(c) for c in row) + " |" for row in rows)
    return "\n".join(out)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("kind", choices=("startup", "strict"))
    parser.add_argument("report", nargs="+", type=Path)
    args = parser.parse_args(argv)
    corners = load(args.report)
    if args.kind == "startup":
        print(markdown(STARTUP_COLUMNS, startup_rows(corners)))
        return 0
    tally = strict_summary(corners)
    print(f"{len(corners)} units: " + ", ".join(
        f"{status} {sum(1 for c in corners if c['status'] == status)}"
        for status in ("pass", "fail", "inconclusive", "error") if any(c["status"] == status for c in corners)))
    for name in dict.fromkeys(m["name"] for c in corners for m in c["measurements"] if m["name"] in tally):
        counts = tally[name]
        print(f"- {name}: " + ", ".join(f"{label} {count}" for label, count in counts.items() if count))
    print()
    print(markdown(("Unit", "Status", "Diagnostics", *(f"{n} ({'mV' if n.startswith('v_od') else 'V'})" for n in GRADED), "XMPW (V)", "I(VDDIO) (mA)"), strict_units(corners)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
