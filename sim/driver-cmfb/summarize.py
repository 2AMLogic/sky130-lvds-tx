#!/usr/bin/env python3
"""Reduce the CMFB loop-gain reports to the graded tables of RECORD.md.

Usage: summarize.py [--tables] [--out SUMMARY.json] LOOP_REPORT[.gz]
                    [--step STEP_REPORT[.gz]] [--negctl NEGCTL_REPORT[.gz]]

LOOP_REPORT is the G75 `klt sim` report of request.json (the Tian
series-injection bench). Each condition is graded on spec row D2's loop
phase margin (>= 45 deg, PROPOSED) with the out-of-regulation marking the
issue requires: a condition whose DC common mode leaves the 1.25 V +/- 75 mV
band keeps its phase margin in the table but is not counted as a pass.
`--step` adds the closed-loop VCMREF-step cross-check (request-step.json) and
`--negctl` the negative control (request-negctl.json). `--tables` prints the
Markdown tables that RECORD.md carries verbatim (test_summarize.py holds the
record to them).

`--bode CORNER_DIR` reads the two AC pass rawfiles a local run of
request-nominal.json keeps with `options.keep_artifacts` (ac_pass_0.raw is the
voltage pass, ac_pass_1.raw the current pass), re-forms the Tian return ratio
from v(VCMFB_B) and i(VINJ) independently of `klt sim`, and prints a decimated
Bode table with the margins it recomputes, so the report's `tian` scalars can
be checked against the raw phasors.
"""

import argparse
import gzip
import json
import math
from pathlib import Path
import sys

PM_MIN = 45.0
VOS_BAND = (1.175, 1.325)
STATES = ("1", "0")
NOMINAL = ("tt", 27, 1.8, 3.3)
STEP_V = 0.020
# Transient-side definition of "well damped", fixed before any step was run:
# a second-order loop at 45 deg of phase margin overshoots about 23 %, so the
# late ripple must be under a tenth of the step and the overshoot under 30 %.
RIPPLE_LATE_MAX = 0.1 * STEP_V
OVERSHOOT_MAX = 30.0

CLASSES = ("pass", "fail", "out_of_regulation", "error")


def read_json(path):
    opener = gzip.open if str(path).endswith(".gz") else open
    with opener(path, "rt") as stream:
        return json.load(stream)


def corner_key(c):
    return (c["process"], c["temperature_c"], c["supply_v"]["VVCCD"], c["supply_v"]["VVDDIO"])


def fmt_corner(k):
    return f"`{k[0]}/{k[1]}C/{k[2]:.2f}/{k[3]:.2f}`"


def value(card):
    if card and card.get("status") in ("pass", "fail"):
        v = card.get("value")
        if isinstance(v, (int, float)) and math.isfinite(v):
            return v
    return None


def cards(corner):
    return {m["name"]: m for m in corner["measurements"]}


def classify(corner):
    """Grade one condition of the loop-gain report against row D2."""
    m = cards(corner)
    vos = {s: m.get(f"vos_{s}") for s in STATES}
    pm = {s: m.get(f"pm_{s}") for s in STATES}
    row = {"corner": corner_key(corner), "corner_id": corner["corner_id"],
           "params": corner.get("params")}
    for s in STATES:
        row[f"vos_{s}"] = value(vos[s])
        row[f"pm_{s}"] = value(pm[s])
        row[f"gm_{s}"] = value(m.get(f"gm_{s}"))
        row[f"fug_{s}"] = value(m.get(f"fug_{s}"))
        row[f"phug_{s}"] = value(m.get(f"phug_{s}"))
        row[f"tlfdb_{s}"] = value(m.get(f"tlfdb_{s}"))
        row[f"f180_{s}"] = value(m.get(f"f180_{s}"))
    row["diagnostics"] = sorted({d.get("code") for d in corner.get("diagnostics", [])})
    if corner.get("status") == "error" or any(row[f"pm_{s}"] is None for s in STATES):
        row["class"] = "error"
    elif any(row[f"vos_{s}"] is None or not VOS_BAND[0] <= row[f"vos_{s}"] <= VOS_BAND[1]
             for s in STATES):
        row["class"] = "out_of_regulation"
    elif all(row[f"pm_{s}"] >= PM_MIN for s in STATES):
        row["class"] = "pass"
    else:
        row["class"] = "fail"
    return row


def grade_loop(report):
    rows = [classify(c) for c in report["corners"]]
    counts = {c: 0 for c in CLASSES}
    for row in rows:
        counts[row["class"]] += 1
    graded = [r for r in rows if r["class"] in ("pass", "fail")]
    worst = min(graded, key=lambda r: min(r["pm_1"], r["pm_0"]), default=None)
    best = max(graded, key=lambda r: min(r["pm_1"], r["pm_0"]), default=None)
    nominal = next((r for r in rows if r["corner"] == NOMINAL), None)
    process = {}
    for r in rows:
        if r["class"] != "pass":
            process[r["corner"][0]] = process.get(r["corner"][0], 0) + 1
    return {
        "status": report.get("status"),
        "conditions": len(rows),
        "counts": counts,
        "pm_min_graded": worst,
        "pm_max_graded": best,
        "nominal": nominal,
        "not_passing_by_process": dict(sorted(process.items())),
        "rows": rows,
    }


def grade_step(report):
    rows = []
    for corner in report["corners"]:
        m = cards(corner)
        row = {"corner": corner_key(corner), "corner_id": corner["corner_id"]}
        for s in STATES:
            row[s] = {k: value(m.get(f"vos{s}_{k}"))
                      for k in ("npts", "init", "mean_late", "delta", "pp_early", "pp_late",
                                "peak", "ovr", "ring_mhz")}
        rows.append(row)
    return {"status": report.get("status"), "rows": rows}


def transient_verdict(state):
    """'well_damped' or 'rings' from one instance's step response."""
    if state["pp_late"] is None or state["ovr"] is None:
        return "error"
    if state["pp_late"] <= RIPPLE_LATE_MAX and state["ovr"] <= OVERSHOOT_MAX:
        return "well_damped"
    return "rings"


def ac_verdict(row):
    if row is None or row["class"] == "error":
        return "error"
    return "well_damped" if row["class"] == "pass" else "rings"


def cross_check(loop, step):
    by_corner = {r["corner"]: r for r in loop["rows"]}
    out = []
    for srow in step["rows"]:
        lrow = by_corner.get(srow["corner"])
        ac = ac_verdict(lrow)
        tr = {s: transient_verdict(srow[s]) for s in STATES}
        agree = all(t == ac for t in tr.values()) if ac != "error" else False
        out.append({"corner": srow["corner"], "corner_id": srow["corner_id"], "ac": ac,
                    "pm_1": lrow["pm_1"] if lrow else None,
                    "pm_0": lrow["pm_0"] if lrow else None,
                    "f180_1": lrow["f180_1"] if lrow else None,
                    "transient": tr, "agree": agree, "step": srow})
    return out


def _fmt(v, spec, none="n/a"):
    return none if v is None else format(v, spec)


def loop_tables(loop):
    counts = loop["counts"]
    out = []
    out.append("| Outcome at the condition | Conditions |")
    out.append("|---|---:|")
    out.append(f"| in regulation, phase margin ≥ 45° in both states (**pass**) | {counts['pass']} |")
    out.append(f"| in regulation, phase margin < 45° in at least one state (**fail**) | {counts['fail']} |")
    out.append(f"| DC common mode outside 1.175–1.325 V (**out of regulation**; margin shown, not counted as a pass) | {counts['out_of_regulation']} |")
    out.append(f"| no margin at all (errored or inconclusive solve, or no unity-gain crossing) | {counts['error']} |")
    out.append("")
    out.append("| Condition | V_OS (V) | T at 1 Hz (dB) | f_180 (MHz) | f_ug (MHz) | phase at f_ug (°) | PM state 1 (°) | PM state 0 (°) | GM (dB) | Outcome |")
    out.append("|---|---:|---:|---:|---:|---:|---:|---:|---:|---|")
    for r in loop["rows"]:
        out.append(
            f"| {fmt_corner(r['corner'])} | {_fmt(r['vos_1'], '.4f')} | {_fmt(r['tlfdb_1'], '.2f')} | "
            f"{_fmt(r['f180_1'] / 1e6 if r['f180_1'] is not None else None, '.1f')} | "
            f"{_fmt(r['fug_1'] / 1e6 if r['fug_1'] is not None else None, '.1f')} | "
            f"{_fmt(r['phug_1'], '.1f')} | {_fmt(r['pm_1'], '.1f')} | {_fmt(r['pm_0'], '.1f')} | "
            f"{_fmt(r['gm_1'], '.1f')} | {r['class']} |")
    out.append("")
    return "\n".join(out)


def step_table(checks):
    out = ["| Condition | AC: PM state 1 / state 0 (°) | AC verdict | AC f_180 (MHz) | "
           "step settled to (mV) | ripple 30–80 ns (mV) | ripple 190–240 ns (mV) | "
           "overshoot (%) | ringing (MHz) | Transient verdict | Agrees? |",
           "|---|---:|---|---:|---:|---:|---:|---:|---:|---|---|"]
    for c in checks:
        for s in STATES:
            t = c["step"][s]
            out.append(
                f"| {fmt_corner(c['corner'])}, state {s} | {_fmt(c['pm_1'], '.1f')} / {_fmt(c['pm_0'], '.1f')} | "
                f"{c['ac']} | {_fmt(c['f180_1'] / 1e6 if c['f180_1'] is not None else None, '.1f')} | "
                f"{_fmt(t['delta'] * 1e3 if t['delta'] is not None else None, '.2f')} | "
                f"{_fmt(t['pp_early'] * 1e3 if t['pp_early'] is not None else None, '.2f')} | "
                f"{_fmt(t['pp_late'] * 1e3 if t['pp_late'] is not None else None, '.2f')} | "
                f"{_fmt(t['ovr'], '.0f')} | {_fmt(t['ring_mhz'], '.1f')} | {c['transient'][s]} | "
                f"{'yes' if c['agree'] else 'no'} |")
    return "\n".join(out)


def negctl_table(negctl):
    out = ["| Condition | C on VCMS (pF) | C on VCMFB_A (nF) | PM state 1 / state 0 (°) | GM state 1 (dB) | f_ug (MHz) | Outcome |",
           "|---|---:|---:|---:|---:|---:|---|"]
    for r in negctl["rows"]:
        params = r["params"] or {}

        def pico(name, unit):
            # A control that does not set a parameter ran the deck's own 0 F default.
            v = params.get(name, 0.0)
            return _fmt(float(v) / unit, ".4g")

        out.append(f"| {fmt_corner(r['corner'])} | {pico('cextra', 1e-12)} | {pico('cvcm', 1e-9)} | "
                   f"{_fmt(r['pm_1'], '.1f')} / {_fmt(r['pm_0'], '.1f')} | {_fmt(r['gm_1'], '.1f')} | "
                   f"{_fmt(r['fug_1'] / 1e6 if r['fug_1'] is not None else None, '.1f')} | {r['class']} |")
    return "\n".join(out)


# ---------------------------------------------------------------------------
# Independent re-derivation of T from the raw AC passes (--bode).
# ---------------------------------------------------------------------------


def read_raw(path):
    """Read an ngspice ASCII rawfile into {name: [complex]} (real for real plots)."""
    import re
    lines = Path(path).read_text().splitlines()
    nv = int(next(l for l in lines if l.startswith("No. Variables")).split(":")[1])
    npts = int(next(l for l in lines if l.startswith("No. Points")).split(":")[1])
    flags = next(l for l in lines if l.startswith("Flags")).split(":")[1].strip()
    names = [l.split()[1] for l in lines[lines.index("Variables:") + 1:][:nv]]
    body = [l for l in lines[lines.index("Values:") + 1:] if l.strip()]
    starts = [i for i, l in enumerate(body) if re.match(r"^\s*\d+\t", l)]
    if len(starts) != npts:
        raise ValueError(f"{path}: {len(starts)} points, header says {npts}")
    data = {n: [] for n in names}
    for p, s0 in enumerate(starts):
        s1 = starts[p + 1] if p + 1 < len(starts) else len(body)
        values = [re.sub(r"^\s*\d+\t", "", l) for l in body[s0:s1]]
        if len(values) != nv:
            raise ValueError(f"{path}: point {p} has {len(values)} values, header says {nv}")
        for k, n in enumerate(names):
            if flags == "complex":
                re_, im_ = values[k].split(",")
                data[n].append(complex(float(re_), float(im_)))
            else:
                data[n].append(float(values[k].split(",")[0]))
    return data


def tian_return_ratio(v_load, i_inject):
    """T = 1/(x + y) - 1 with x = -v(load) from the voltage pass and y = i(VINJ) + 1."""
    return [1 / (-v + i + 1) - 1 for v, i in zip(v_load, i_inject)]


def loop_margins(frequency, t):
    """First falling 0 dB crossing and first downward -180 deg crossing, log-f interpolated."""
    mag = [abs(x) for x in t]
    phase = [math.degrees(math.atan2(x.imag, x.real)) for x in t]
    for k in range(1, len(phase)):
        while phase[k] - phase[k - 1] > 180:
            phase[k] -= 360
        while phase[k] - phase[k - 1] < -180:
            phase[k] += 360
    db = [20 * math.log10(m) if m > 0 else -float("inf") for m in mag]

    def crossing(pred):
        for k in range(1, len(frequency)):
            a, b = pred(k - 1), pred(k)
            if a >= 0 > b:
                frac = a / (a - b)
                logf = math.log10(frequency[k - 1]) + frac * (math.log10(frequency[k]) - math.log10(frequency[k - 1]))
                return 10 ** logf, frac, k
        return None

    out = {"low_frequency_gain_db": db[0]}
    unity = crossing(lambda k: db[k])
    if unity:
        f, frac, k = unity
        out["unity_crossing_hz"] = f
        out["phase_at_unity_deg"] = phase[k - 1] + frac * (phase[k] - phase[k - 1])
        out["phase_margin_deg"] = 180 + out["phase_at_unity_deg"]
    flip = crossing(lambda k: phase[k] + 180)
    if flip:
        f, frac, k = flip
        out["phase_crossover_hz"] = f
        out["gain_margin_db"] = -(db[k - 1] + frac * (db[k] - db[k - 1]))
    out["db"], out["phase"] = db, phase
    return out


def bode(corner_dir, state="1", every=25):
    """Re-derive T and the margins from a kept local run's two AC pass rawfiles."""
    voltage = read_raw(Path(corner_dir) / "ac_pass_0.raw")
    current = read_raw(Path(corner_dir) / "ac_pass_1.raw")
    frequency = [x.real for x in voltage["frequency"]]
    t = tian_return_ratio(voltage[f"v(vcmfbb{state})"], current[f"i(vinj{state})"])
    m = loop_margins(frequency, t)
    rows = ["| f (Hz) | |T| (dB) | phase (°) |", "|---:|---:|---:|"]
    rows += [f"| {frequency[k]:.4g} | {m['db'][k]:.2f} | {m['phase'][k]:.1f} |"
             for k in range(0, len(frequency), every)]
    scalars = {k: m[k] for k in ("low_frequency_gain_db", "unity_crossing_hz", "phase_at_unity_deg",
                                 "phase_margin_deg", "phase_crossover_hz", "gain_margin_db") if k in m}
    return scalars, "\n".join(rows)


def _control_key(row):
    params = row["params"] or {}
    return (row["corner"], float(params.get("cextra", 0) or 0), float(params.get("cvcm", 0) or 0))


def merge(reports):
    """One report out of several that ran the same request (separate corners or single-corner probes)."""
    rank = {"error": 4, "inconclusive": 3, "fail": 2, "pass": 1, None: 0}
    corners = [c for r in reports for c in r["corners"]]
    status = max((r.get("status") for r in reports), key=lambda s: rank.get(s, 0))
    return {"status": status, "corners": corners}


def build(loop_report, step_reports=(), negctl_reports=()):
    loop = grade_loop(loop_report)
    summary = {"loop": loop}
    tables = {"loop": loop_tables(loop)}
    step_reports, negctl_reports = list(step_reports), list(negctl_reports)
    if step_reports:
        step = grade_step(merge(step_reports))
        checks = cross_check(loop, step)
        summary["step"] = {"status": step["status"], "rows": step["rows"], "cross_check": checks,
                           "all_agree": all(c["agree"] for c in checks)}
        tables["step"] = step_table(checks)
    if negctl_reports:
        negctl = merge(negctl_reports)
        summary["negctl"] = {"status": negctl["status"],
                             "rows": sorted((classify(c) for c in negctl["corners"]), key=_control_key)}
        tables["negctl"] = negctl_table(summary["negctl"])
    return summary, tables


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("loop", nargs="?")
    parser.add_argument("--step", action="append", help="a step report (repeatable)")
    parser.add_argument("--negctl", action="append", help="a negative-control report (repeatable)")
    parser.add_argument("--out")
    parser.add_argument("--tables", action="store_true")
    parser.add_argument("--bode", metavar="CORNER_DIR",
                        help="re-derive T and the margins from a kept local run's AC pass rawfiles")
    args = parser.parse_args(argv)
    if args.bode:
        scalars, table = bode(args.bode)
        print(json.dumps(scalars, indent=1))
        print(table)
        return 0
    if not args.loop:
        parser.error("loop is required unless --bode is given")
    summary, tables = build(read_json(args.loop),
                            [read_json(p) for p in args.step or []],
                            [read_json(p) for p in args.negctl or []])
    if args.out:
        Path(args.out).write_text(json.dumps(summary, indent=1, sort_keys=True) + "\n")
    if args.tables:
        print("<!-- loop -->")
        print(tables["loop"])
        if "step" in tables:
            print("<!-- step -->")
            print(tables["step"])
        if "negctl" in tables:
            print("<!-- negctl -->")
            print(tables["negctl"])
    loop = summary["loop"]
    print(f"{loop['conditions']} conditions: " + ", ".join(f"{k} {v}" for k, v in loop["counts"].items()))
    return 0


if __name__ == "__main__":
    sys.exit(main())
