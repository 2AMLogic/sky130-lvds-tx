#!/usr/bin/env python3
"""Iso-current arithmetic for row P4a's 0.3 V limit (issue #277, DR-012).

Reads results/issue-277/report-isocurrent-junction.json.gz, the forward current of
every modelled reachable-junction geometry at 0.25, 0.30 and 0.35 V over the
P4 corner grid, and renders what DR-012 argues from:

* per geometry and corner: the forward current at the 0.3 V limit, the local
  ideality factor on either side of 0.3 V (two-point fits) and, where the two
  agree, the saturation current I_S a single exponential would give;
* per junction (anode, cathode node pair): the sum of its member diffusions'
  currents at 0.3 V, since diffusions on one pair are forward-biased together;
* the largest single junction and the largest pair, against row P4's 20 uA
  per-pad budget, and the sum over every pair. That sum spans junctions on
  different paths, so it is compared with no per-pad limit.

  python3 sim/unpowered-pad/p4a_isocurrent.py            # Markdown
  python3 sim/unpowered-pad/p4a_isocurrent.py --json     # the same, as JSON
  python3 sim/unpowered-pad/p4a_isocurrent.py --terminal # historical terminal-current fit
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
REPORT = RESULTS / "report-isocurrent-junction.json.gz"
TERMINAL_REPORT = RESULTS / "report-isocurrent.json.gz"
OUTPUT = RESULTS / "p4a-isocurrent-junction.json"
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
GMIN = 1e-12  # S, ngspice's default conductance floor across every junction
FLOOR_FACTOR = 10  # a reading under this many floors is not a junction current
N_SPLIT_TOL = 0.003  # DR-012: n below vs above 0.3 V, at typical process
N_MODEL_TOL = 0.01  # DR-012: n against the model card, at typical process


def model_ideality(geo):
    """The model card's ideality factor for this geometry's flavour."""
    if geo["flavour"] == "pfet":
        return FITS["p+/n-well, n = 1.363"]
    if geo["flavour"] == "nfet" and "g5v0d10v5" not in geo["model"]:
        return FITS["nfet_01v8 drain/source, n = 1.293"]
    return FITS["n+/p-substrate, n = 1.077"]


def floor_dominated(i, volts, multiplicity=1.0):
    """True when a reading is within FLOOR_FACTOR of ngspice's gmin floor.

    The floor is gmin * V per instance and scales with the instance's multiplicity
    (j2, m = 11, reads 11 floors); a reading near it says nothing about the junction.
    """
    return i < FLOOR_FACTOR * GMIN * volts * multiplicity


def thermal_voltage(temperature_c):
    return K_OVER_Q * (temperature_c + 273.15)


def fit(i_low, v_low, i_high, v_high, temperature_c):
    """(n, I_S at 0 V) of the exponential through two (V, I) points, or None."""
    if i_low is None or i_high is None or i_low <= 0 or i_high <= 0:
        return None
    vt = thermal_voltage(temperature_c)
    n = (v_high - v_low) / (vt * math.log(i_high / i_low))
    return n, i_high / math.exp(v_high / (n * vt))


def pair_bias_at(members, target):
    """Forward bias at which the members' exponentials, in parallel, carry `target`."""
    vt = thermal_voltage(HOT)

    def total(v):
        return sum(m["i_s"] * math.exp(v / (m["n_below"] * vt)) for m in members)

    lo, hi = 0.0, 3.0
    for _ in range(200):
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if total(mid) < target else (lo, mid)
    return (lo + hi) / 2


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


def analyse(report_path=REPORT):
    # The two requests give the intrinsic diode and historical terminal readings
    # distinct names. A partial set of either cannot supply the other's fit.
    report = load_report(report_path)
    values = corner_values(report)
    sample = values[HOT]["tt"]
    terminal = "j1_i25" in sample
    if terminal == ("j1_if25" in sample):
        raise ValueError(
            "expected exactly one of the terminal and junction current series"
        )
    suffix = "i" if terminal else "if"
    circuit = dj.derive(gi.NETLIST, bench=gi.BENCH)
    geos = gi.geometries(circuit)
    result = OrderedDict(
        [
            ("report", Path(report_path).name),
            ("status", report["status"]),
            ("limit", LIMIT),
            ("budget_a", BUDGET),
        ]
    )
    # Per geometry: the current at the limit and the fits, per temperature, with the
    # spread over the five process corners.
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
                i25, i30, i35 = (
                    table[f"j{index}_{suffix}{v}"] for v in ("25", "30", "35")
                )
                # A fit through readings the gmin floor contributes to is not a
                # device parameter: withhold it and keep the readings.
                multiplicity = float(geo["params"].get("m", "1"))
                floored = any(
                    floor_dominated(i, v, multiplicity)
                    for i, v in ((i25, 0.25), (i30, 0.30), (i35, 0.35))
                )
                n_low, n_high = (
                    (None, None)
                    if floored
                    else (
                        fit(i25, 0.25, i30, 0.30, temperature),
                        fit(i30, 0.30, i35, 0.35, temperature),
                    )
                )
                n_model = model_ideality(geo)
                per_process[process] = OrderedDict(
                    [
                        ("i_at_limit", i30),
                        ("floor_dominated", floored),
                        ("n_below", None if n_low is None else n_low[0]),
                        ("n_above", None if n_high is None else n_high[0]),
                        (
                            "n_split",
                            None
                            if n_low is None or n_high is None
                            else abs(n_low[0] - n_high[0]),
                        ),
                        (
                            "n_model_residual",
                            None if n_low is None else abs(n_low[0] - n_model),
                        ),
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
    if not terminal:
        result["current"] = (
            "BSIM4 ibd for MOS diffusions, two-terminal anode current for the pad diode"
        )
    result["geometries"] = rows
    # Per junction: sum the member diffusions' currents at the limit, per temperature, at tt.
    geometry_of_member = {}
    for index, geo in enumerate(geos, 1):
        for member in geo["members"]:
            geometry_of_member[member] = index
    junctions = []
    unmodelled = 0
    for junction in circuit["junctions"]:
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
            # Sum the member diffusions within each process corner, then take the
            # maximum over corners (a sum at one corner is not the sum of per-corner maxima).
            totals = OrderedDict(
                (
                    process,
                    sum(
                        rows[i - 1][f"{temperature}c"]["by_process"][process][
                            "i_at_limit"
                        ]
                        for i in indices
                    ),
                )
                for process in sorted(rows[0][f"{temperature}c"]["by_process"])
            )
            binding = max(totals, key=totals.get)
            entry[f"i_at_limit_{temperature}c"] = totals[binding]
            entry[f"binding_process_{temperature}c"] = binding
            entry[f"i_at_limit_{temperature}c_tt"] = totals["tt"]
        # Bias at which the pair as a whole carries the budget and 1 uA: the members'
        # single exponentials (fit through 0.25 and 0.30 V) summed, the lowest bias over
        # the process corners. An extrapolation of the models, not a bench reading.
        for label, target in (("budget", BUDGET), ("1ua", 1e-6)):
            lowest = None
            for process in sorted(rows[0][f"{HOT}c"]["by_process"]):
                members_fit = [
                    rows[i - 1][f"{HOT}c"]["by_process"][process] for i in indices
                ]
                if any(m["i_s"] is None for m in members_fit):
                    continue
                v = pair_bias_at(members_fit, target)
                if lowest is None or v < lowest[0]:
                    lowest = (v, process)
            entry[f"v_at_{label}_125c"] = None if lowest is None else lowest[0]
            entry[f"v_at_{label}_process_125c"] = None if lowest is None else lowest[1]
        junctions.append(entry)
    junctions.sort(key=lambda j: -j[f"i_at_limit_{HOT}c"])
    result["junctions"] = junctions
    result["unmodelled_junctions"] = unmodelled
    hot = [j[f"i_at_limit_{HOT}c"] for j in junctions]
    # The sum over every pair, per process corner (all pairs sit at one corner at a time).
    sum_by_process = OrderedDict(
        (
            process,
            sum(
                rows[i - 1][f"{HOT}c"]["by_process"][process]["i_at_limit"]
                for junction in circuit["junctions"]
                for i in sorted(
                    geometry_of_member[f"{path} {terminal}"]
                    for path, terminal in junction["members"]
                    if f"{path} {terminal}" in geometry_of_member
                )
            ),
        )
        for process in sorted(rows[0][f"{HOT}c"]["by_process"])
    )
    result["summary"] = OrderedDict(
        [
            (
                "largest_single_junction_a",
                max(r[f"{HOT}c"]["i_at_limit_max"] for r in rows),
            ),
            ("largest_pair_a", max(hot)),
            (
                "largest_pair_binding_process",
                max(junctions, key=lambda j: j[f"i_at_limit_{HOT}c"])[
                    f"binding_process_{HOT}c"
                ],
            ),
            ("smallest_pair_a", min(hot)),
            ("sum_over_pairs_a", max(sum_by_process.values())),
            (
                "sum_over_pairs_binding_process",
                max(sum_by_process, key=sum_by_process.get),
            ),
            ("sum_over_pairs_by_process_a", sum_by_process),
            ("sum_over_pairs_tt_a", sum_by_process["tt"]),
            (
                "pair_v_at_budget_125c_min",
                min(j["v_at_budget_125c"] for j in junctions),
            ),
            (
                "pair_v_at_budget_125c_max",
                max(j["v_at_budget_125c"] for j in junctions),
            ),
            ("pair_v_at_1ua_125c_min", min(j["v_at_1ua_125c"] for j in junctions)),
            ("pair_v_at_1ua_125c_max", max(j["v_at_1ua_125c"] for j in junctions)),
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
    result["summary"]["ideality_fit_125c"] = ideality_residuals(rows)
    return result


def ideality_residuals(rows):
    """Hot two-point ideality fits against the DR-012 tolerances, typical and every corner."""
    out = OrderedDict()
    violations = []
    for key, split_key in (("n_split", "split"), ("n_model_residual", "residual")):
        tt_max = max(r[f"{HOT}c"]["by_process"]["tt"][key] for r in rows)
        worst = max(
            (
                (p[key], r["instance"], process)
                for r in rows
                for process, p in r[f"{HOT}c"]["by_process"].items()
            )
        )
        out[f"{split_key}_max_tt"] = tt_max
        out[f"{split_key}_max_all_corners"] = worst[0]
        out[f"{split_key}_max_all_corners_at"] = f"{worst[1]} {worst[2]}"
    for r in rows:
        for process, p in sorted(r[f"{HOT}c"]["by_process"].items()):
            if p["n_split"] > N_SPLIT_TOL or p["n_model_residual"] > N_MODEL_TOL:
                violations.append(f"{r['instance']} {process}")
    out["split_tolerance"] = N_SPLIT_TOL
    out["residual_tolerance"] = N_MODEL_TOL
    out["combinations"] = len(rows) * len(rows[0][f"{HOT}c"]["by_process"])
    out["outside_tolerance"] = violations
    out["outside_tolerance_processes"] = sorted({v.split()[1] for v in violations})
    return out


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
    measurement = result.get("current", "historical terminal current")
    lines = [
        (
            f"Report `{result['report']}`, status `{result['status']}`. Measured {measurement}. V_T = {1000 * s['thermal_voltage_125c']:.2f} mV at 125 °C "
            f"and {1000 * s['thermal_voltage_m40c']:.2f} mV at −40 °C; 0.3 V / V_T(125 °C) = {s['limit_over_vt_125c']:.2f}, "
            f"exp = {s['exp_limit_over_vt_125c']:.3g}."
        ),
        "",
        (
            "Each geometry row's currents and crossing biases are per schematic device terminal, including multiplicity "
            "(the total of all m parallel copies), not per unit device."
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
        "| Junction | Class | Probe | Geometries | I at 0.3 V, 125 °C (max over process; corner) | Share of the 20 µA budget | Pair V at 20 µA | Pair V at 1 µA |",
        "|---|---|---|---|---:|---:|---:|---:|",
    ]
    for j in result["junctions"]:
        i_hot = j[f"i_at_limit_{HOT}c"]
        lines.append(
            f"| `{j['anode']}` – `{j['cathode']}` | {j['class']} | `{j['probe']}` | {', '.join(j['geometries'])} | "
            f"{si(i_hot)}A (`{j[f'binding_process_{HOT}c']}`) | {100 * i_hot / BUDGET:.3g}% | "
            f"{j['v_at_budget_125c']:.3f} V | {j['v_at_1ua_125c']:.3f} V |"
        )
    by_class = ", ".join(
        f"{k}: {v:.3g}" for k, v in s["exp_limit_over_vt_by_class_125c"].items()
    )
    ideality = s["ideality_fit_125c"]
    over_1ua = ", ".join(s["geometries_over_1ua_at_limit"]) or "none"
    over_budget = ", ".join(s["geometries_over_budget_at_limit"]) or "none"
    violations = ideality["outside_tolerance"]
    tolerance_result = (
        f"{len(violations)} combinations are outside the tolerances: {', '.join(violations)}."
        if violations
        else "All combinations meet both tolerances."
    )
    lines += [
        "",
        (
            "Node-pair currents sum the member diffusions within each process corner and take the largest over the five "
            "corners; the corner is the one named in the table. Pair biases sum the members' single exponentials "
            "(fitted through 0.25 and 0.30 V) and take the lowest bias over the corners."
        ),
        "",
        (
            f"Ideality fits at 125 °C ({ideality['combinations']} geometry/corner combinations): at `tt` the largest split between the fits "
            f"below and above 0.3 V is {ideality['split_max_tt']:.6f} (tolerance {ideality['split_tolerance']}) and the largest difference "
            f"from the model card is {ideality['residual_max_tt']:.6f} (tolerance {ideality['residual_tolerance']}). Over all five corners the "
            f"largest split is {ideality['split_max_all_corners']:.6f} ({ideality['split_max_all_corners_at']}) and the largest difference "
            f"from the model card {ideality['residual_max_all_corners']:.6f} ({ideality['residual_max_all_corners_at']}); "
            f"{tolerance_result}"
        ),
        "",
        (
            "At −40 °C every geometry has a reading within "
            f"{FLOOR_FACTOR} × ngspice's gmin floor (gmin · V · m, {1e12 * GMIN * LIMIT:.2f} pA at 0.3 V per unit multiplicity), so no ideality, "
            "saturation current or bias estimate is reported there; the readings stand as upper bounds on the junction."
        ),
        "",
        f"exp(0.3 V / (n V_T)) at 125 °C by ideality: {by_class}.",
        "",
        (
            f"Per schematic device terminal, including multiplicity (not per unit device or node pair), on the single exponential through its 0.3 V reading, the bias at which it carries the 20 µA budget is "
            f"{s['v_at_budget_125c_min']:.3f}–{s['v_at_budget_125c_max']:.3f} V and the bias at which it carries 1 µA is "
            f"{s['v_at_1ua_125c_min']:.3f}–{s['v_at_1ua_125c_max']:.3f} V. Geometries whose terminal is above 1 µA at 0.3 V: {over_1ua}; "
            f"above the budget at 0.3 V: {over_budget}. Per node pair, with its members in parallel, 20 µA lies at "
            f"{s['pair_v_at_budget_125c_min']:.3f}–{s['pair_v_at_budget_125c_max']:.3f} V and 1 µA at "
            f"{s['pair_v_at_1ua_125c_min']:.3f}–{s['pair_v_at_1ua_125c_max']:.3f} V."
        ),
        "",
        (
            f"Largest single device terminal (multiplicity included) at the limit: {si(s['largest_single_junction_a'])}A "
            f"({100 * s['largest_single_junction_a'] / BUDGET:.3g}% of the budget); largest node pair "
            f"{si(s['largest_pair_a'])}A ({100 * s['largest_pair_a'] / BUDGET:.3g}%, `{s['largest_pair_binding_process']}`); "
            f"sum over every modelled pair {si(s['sum_over_pairs_a'])}A ("
            f"`{s['sum_over_pairs_binding_process']}`; `tt` {si(s['sum_over_pairs_tt_a'])}A); pairs above the budget on their own: "
            f"{s['pairs_over_budget']}."
        ),
    ]
    return "\n".join(lines)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--json", action="store_true")
    parser.add_argument(
        "--terminal",
        action="store_true",
        help="replay the original terminal-current report",
    )
    parser.add_argument(
        "--write",
        action="store_true",
        help="write the derived JSON beside its source report",
    )
    args = parser.parse_args(argv)
    result = analyse(TERMINAL_REPORT if args.terminal else REPORT)
    if args.write:
        output = RESULTS / "p4a-isocurrent.json" if args.terminal else OUTPUT
        output.write_bytes(
            (json.dumps(result, indent=2, ensure_ascii=False) + "\n").encode("utf-8")
        )
        print(f"wrote {output.relative_to(HERE)}")
    print(
        json.dumps(result, indent=2, ensure_ascii=False)
        if args.json
        else render_markdown(result)
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
