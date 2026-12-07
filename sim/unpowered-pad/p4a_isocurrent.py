#!/usr/bin/env python3
"""Iso-current arithmetic for row P4a's 0.3 V limit (issue #277, DR-012).

Reads results/issue-277/report-isocurrent.json.gz, the forward current of
every modelled reachable-junction geometry at 0.25, 0.30 and 0.35 V over the
P4 corner grid, and renders what DR-012 argues from:

* per geometry and corner: the forward current at the 0.3 V limit, the local
  ideality factor on either side of 0.3 V (two-point fits) and, where the two
  agree, the saturation current I_S a single exponential would give;
* per junction (anode, cathode node pair): the sum of its member diffusions'
  currents at 0.3 V, since diffusions on one pair are forward-biased together;
* the largest single junction, the largest pair and the sum over every pair,
  against row P4's 20 uA per-pad budget.

  python3 sim/unpowered-pad/p4a_isocurrent.py            # Markdown
  python3 sim/unpowered-pad/p4a_isocurrent.py --json     # the same, as JSON
"""

import argparse
import json
import math
import sys
from collections import OrderedDict
from pathlib import Path

import derive_junctions as dj
import gen_isocurrent as gi
from p4a_binding_corners import load_report

HERE = Path(__file__).resolve().parent
RESULTS = HERE / "results" / "issue-277"
OUTPUT = RESULTS / "p4a-isocurrent.json"
K_OVER_Q = 8.617333262e-5  # V/K
FITS = OrderedDict(
    [
        ("n+/p-substrate, n = 1.077", 1.0773),
        ("nfet_01v8 drain/source, n = 1.293", 1.2928),
        ("p+/n-well, n = 1.363", 1.3632),
        ("n = 1", 1.0),
    ]
)
LIMIT = 0.30
BUDGET = 20e-6  # A, row P4 per pad
HOT, COLD = 125, -40


def thermal_voltage(temperature_c):
    return K_OVER_Q * (temperature_c + 273.15)


def fit(i_low, v_low, i_high, v_high, temperature_c):
    """(n, I_S at 0 V) of the exponential through two (V, I) points, or None."""
    if i_low is None or i_high is None or i_low <= 0 or i_high <= 0:
        return None
    vt = thermal_voltage(temperature_c)
    n = (v_high - v_low) / (vt * math.log(i_high / i_low))
    return n, i_high / math.exp(v_high / (n * vt))


def corner_values(report):
    """{temperature: {process: {measurement: value}}} from the report."""
    out = {}
    for corner in report["corners"]:
        if corner["status"] not in ("pass", "fail"):
            raise SystemExit(
                f"{corner['corner_id']}: {corner['status']}; the iso-current evidence must be converged"
            )
        table = out.setdefault(corner["temperature_c"], {})
        table[corner["process"]] = {
            m["name"]: m["value"] for m in corner["measurements"]
        }
    return out


def analyse(report_path=RESULTS / "report-isocurrent.json.gz"):
    report = load_report(report_path)
    values = corner_values(report)
    geos = gi.geometries()
    result = OrderedDict(
        [
            ("report", Path(report_path).name),
            ("status", report["status"]),
            ("limit", LIMIT),
            ("budget_a", BUDGET),
        ]
    )
    # Per geometry: the current at the limit and the fits, per temperature, with the
    # spread over the five process corners (the junction parameters do not bin on process).
    rows = []
    for index, geo in enumerate(geos, 1):
        entry = OrderedDict(
            [
                ("instance", f"j{index}"),
                ("model", geo["model"]),
                ("flavour", geo["flavour"]),
                (
                    "l_w_nf",
                    "pad diode"
                    if geo["flavour"] == "diode"
                    else f"{geo['params'].get('l', '?')} × {geo['params'].get('w', '?')}, nf {geo['params'].get('nf', '?')}",
                ),
                ("area_um2", float(geo["area"]) * float(geo["params"].get("m", "1"))),
                (
                    "perimeter_um",
                    float(geo["perimeter"]) * float(geo["params"].get("m", "1")),
                ),
                ("members", geo["members"]),
            ]
        )
        for temperature in (HOT, COLD):
            per_process = OrderedDict()
            for process, table in sorted(values[temperature].items()):
                i25, i30, i35 = (table[f"j{index}_i{v}"] for v in ("25", "30", "35"))
                n_low, n_high = (
                    fit(i25, 0.25, i30, 0.30, temperature),
                    fit(i30, 0.30, i35, 0.35, temperature),
                )
                per_process[process] = OrderedDict(
                    [
                        ("i_at_limit", i30),
                        ("n_below", None if n_low is None else n_low[0]),
                        ("n_above", None if n_high is None else n_high[0]),
                        ("i_s", None if n_low is None else n_low[1]),
                    ]
                )
            currents = [p["i_at_limit"] for p in per_process.values()]
            tt = per_process["tt"]
            entry[f"{temperature}c"] = OrderedDict(
                [
                    ("by_process", per_process),
                    ("i_at_limit_min", min(currents)),
                    ("i_at_limit_max", max(currents)),
                    # The forward bias at which this junction carries the budget, on the
                    # single exponential through its 0.3 V reading: V_f = n V_T ln(I_f / I_S).
                    (
                        "v_at_budget",
                        None
                        if tt["i_s"] is None
                        else tt["n_below"]
                        * thermal_voltage(temperature)
                        * math.log(BUDGET / tt["i_s"]),
                    ),
                    (
                        "v_at_1ua",
                        None
                        if tt["i_s"] is None
                        else tt["n_below"]
                        * thermal_voltage(temperature)
                        * math.log(1e-6 / tt["i_s"]),
                    ),
                ]
            )
        rows.append(entry)
    result["geometries"] = rows
    # Per junction: sum the member diffusions' currents at the limit, per temperature, at tt.
    geometry_of_member = {}
    for index, geo in enumerate(geos, 1):
        for member in geo["members"]:
            geometry_of_member[member] = index
    junctions = []
    unmodelled = 0
    for junction in dj.derive()["junctions"]:
        members = [f"{path} {terminal}" for path, terminal in junction["members"]]
        # One entry per member diffusion, not per distinct geometry: diffusions
        # sharing a geometry are separate junctions in parallel on the pair and
        # each carries that geometry's current (DR-012 section 2).
        indices = [geometry_of_member[m] for m in members if m in geometry_of_member]
        if not indices:
            unmodelled += 1
            continue
        entry = OrderedDict(
            [
                ("anode", junction["anode"]),
                ("cathode", junction["cathode"]),
                ("class", junction["class"]),
                ("probe", dj.probe_name(junction["anode"], junction["cathode"])),
                ("geometries", sorted({f"j{i}" for i in indices})),
            ]
        )
        for temperature in (HOT, COLD):
            total = sum(
                rows[i - 1][f"{temperature}c"]["by_process"]["tt"]["i_at_limit"]
                for i in indices
            )
            entry[f"i_at_limit_{temperature}c"] = total
        junctions.append(entry)
    junctions.sort(key=lambda j: -j[f"i_at_limit_{HOT}c"])
    result["junctions"] = junctions
    result["unmodelled_junctions"] = unmodelled
    hot = [j[f"i_at_limit_{HOT}c"] for j in junctions]
    result["summary"] = OrderedDict(
        [
            (
                "largest_single_junction_a",
                max(r[f"{HOT}c"]["i_at_limit_max"] for r in rows),
            ),
            ("largest_pair_a", max(hot)),
            ("smallest_pair_a", min(hot)),
            ("sum_over_pairs_a", sum(hot)),
            ("pairs_over_budget", sum(1 for i in hot if i > BUDGET)),
            ("modelled_pairs", len(junctions)),
            ("unmodelled_pairs", unmodelled),
            ("thermal_voltage_125c", thermal_voltage(HOT)),
            ("thermal_voltage_m40c", thermal_voltage(COLD)),
            ("limit_over_vt_125c", LIMIT / thermal_voltage(HOT)),
            ("exp_limit_over_vt_125c", math.exp(LIMIT / thermal_voltage(HOT))),
            (
                "exp_limit_over_vt_by_class_125c",
                OrderedDict(
                    (name, math.exp(LIMIT / (n * thermal_voltage(HOT))))
                    for name, n in FITS.items()
                ),
            ),
            ("v_at_budget_125c_min", min(r["125c"]["v_at_budget"] for r in rows)),
            ("v_at_budget_125c_max", max(r["125c"]["v_at_budget"] for r in rows)),
            ("v_at_1ua_125c_min", min(r["125c"]["v_at_1ua"] for r in rows)),
            ("v_at_1ua_125c_max", max(r["125c"]["v_at_1ua"] for r in rows)),
            (
                "geometries_over_1ua_at_limit",
                [
                    r["instance"]
                    for r in rows
                    if r["125c"]["by_process"]["tt"]["i_at_limit"] > 1e-6
                ],
            ),
            (
                "geometries_over_budget_at_limit",
                [r["instance"] for r in rows if r["125c"]["i_at_limit_max"] > BUDGET],
            ),
            (
                "current_ratio_125c_over_m40c",
                OrderedDict(
                    (
                        r["instance"],
                        r["125c"]["by_process"]["tt"]["i_at_limit"]
                        / r["-40c"]["by_process"]["tt"]["i_at_limit"],
                    )
                    for r in rows
                ),
            ),
        ]
    )
    return result


def si(value):
    if value == 0:
        return "0"
    for prefix, scale in (
        ("a", 1e-18),
        ("f", 1e-15),
        ("p", 1e-12),
        ("n", 1e-9),
        ("µ", 1e-6),
        ("m", 1e-3),
        ("", 1),
    ):
        if abs(value) < 1000 * scale:
            return f"{value / scale:.3g} {prefix}"
    return f"{value:.3g}"


def render_markdown(result):
    s = result["summary"]
    lines = [
        (
            f"Report `{result['report']}`, status `{result['status']}`. V_T = {1000 * s['thermal_voltage_125c']:.2f} mV at 125 °C "
            f"and {1000 * s['thermal_voltage_m40c']:.2f} mV at −40 °C; 0.3 V / V_T(125 °C) = {s['limit_over_vt_125c']:.2f}, "
            f"exp = {s['exp_limit_over_vt_125c']:.3g}."
        ),
        "",
        (
            "| Inst. | Model (L × W µm, nf) | Area µm² | Perim. µm | I at 0.3 V, 125 °C (tt) | 125 °C spread over process "
            "| n below / above 0.3 V | I at 0.3 V, −40 °C (tt) | ×I_S at 0.3 V | V at 20 µA, 125 °C | V at 1 µA, 125 °C |"
        ),
        "|---|---|---:|---:|---:|---|---|---:|---:|---:|---:|",
    ]
    for row in result["geometries"]:
        hot, cold = row["125c"], row["-40c"]
        tt = hot["by_process"]["tt"]
        nb, na = tt["n_below"], tt["n_above"]
        ratio = (
            "—"
            if nb is None
            else f"{math.exp(LIMIT / (nb * thermal_voltage(HOT))):.3g}"
        )
        fits = "—" if nb is None else f"{nb:.3f} / {na:.3f}"
        lines.append(
            f"| {row['instance']} | `{row['model'].replace('sky130_fd_pr__', '')}` {row['l_w_nf']} | {row['area_um2']:g} | {row['perimeter_um']:g} | "
            f"{si(tt['i_at_limit'])}A | {si(hot['i_at_limit_min'])}–{si(hot['i_at_limit_max'])}A | {fits} | "
            f"{si(cold['by_process']['tt']['i_at_limit'])}A | {ratio} | {hot['v_at_budget']:.3f} V | {hot['v_at_1ua']:.3f} V |"
        )
    lines += [
        "",
        (
            f"Modelled junctions: {s['modelled_pairs']}; not modelled (n-well/p-substrate, no element in the sky130 subcircuits): "
            f"{s['unmodelled_pairs']}."
        ),
        "",
        "| Junction | Class | Probe | Geometries | I at 0.3 V, 125 °C (tt) | Share of the 20 µA budget |",
        "|---|---|---|---|---:|---:|",
    ]
    for j in result["junctions"]:
        i_hot = j[f"i_at_limit_{HOT}c"]
        lines.append(
            f"| `{j['anode']}` – `{j['cathode']}` | {j['class']} | `{j['probe']}` | {', '.join(j['geometries'])} | "
            f"{si(i_hot)}A | {100 * i_hot / BUDGET:.3g}% |"
        )
    by_class = ", ".join(
        f"{k}: {v:.3g}" for k, v in s["exp_limit_over_vt_by_class_125c"].items()
    )
    over_1ua = ", ".join(s["geometries_over_1ua_at_limit"]) or "none"
    over_budget = ", ".join(s["geometries_over_budget_at_limit"]) or "none"
    lines += [
        "",
        f"exp(0.3 V / (n V_T)) at 125 °C by ideality: {by_class}.",
        "",
        (
            f"On the single exponential through each junction's 0.3 V reading, the bias at which it carries the 20 µA budget is "
            f"{s['v_at_budget_125c_min']:.3f}–{s['v_at_budget_125c_max']:.3f} V and the bias at which it carries 1 µA is "
            f"{s['v_at_1ua_125c_min']:.3f}–{s['v_at_1ua_125c_max']:.3f} V. Junctions above 1 µA at 0.3 V: {over_1ua}; "
            f"above the budget at 0.3 V: {over_budget}."
        ),
        "",
        (
            f"Largest single junction at the limit: {si(s['largest_single_junction_a'])}A "
            f"({100 * s['largest_single_junction_a'] / BUDGET:.3g}% of the budget); largest node pair "
            f"{si(s['largest_pair_a'])}A ({100 * s['largest_pair_a'] / BUDGET:.3g}%); sum over every modelled pair "
            f"{si(s['sum_over_pairs_a'])}A ({s['sum_over_pairs_a'] / BUDGET:.2f} × the budget); pairs above the budget on their own: "
            f"{s['pairs_over_budget']}."
        ),
    ]
    return "\n".join(lines)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--json", action="store_true")
    parser.add_argument(
        "--write",
        action="store_true",
        help="write results/issue-277/p4a-isocurrent.json",
    )
    args = parser.parse_args(argv)
    result = analyse()
    if args.write:
        OUTPUT.write_bytes(
            (json.dumps(result, indent=2, ensure_ascii=False) + "\n").encode("utf-8")
        )
        print(f"wrote {OUTPUT.relative_to(HERE)}")
    print(json.dumps(result, indent=2) if args.json else render_markdown(result))
    return 0


if __name__ == "__main__":
    sys.exit(main())
