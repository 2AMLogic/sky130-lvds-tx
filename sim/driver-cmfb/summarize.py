#!/usr/bin/env python3
"""Reduce the CMFB loop-gain reports to the graded tables of RECORD.md.

Usage: summarize.py [--tables] [--out SUMMARY.json] LOOP_REPORT[.gz]
                    [--step STEP_REPORT[.gz]] [--negctl NEGCTL_REPORT[.gz]]

LOOP_REPORT is the G75 `klt sim` report of request.json (the Tian
series-injection bench). Each condition is graded on spec row D2's loop
phase margin (>= 45 deg, PROPOSED) with the out-of-regulation marking the
issue requires: a condition whose DC common mode leaves the 1.25 V +/- 75 mV
band keeps its phase margin in the table but is not counted as a pass.
`--step` adds the closed-loop VCMREF-step cross-check and
`--negctl` the negative control (request-negctl.json). `--tables` prints the
Markdown tables that RECORD.md carries verbatim (test_summarize.py holds the
record to them).

`--bode CORNER_DIR` reads the two AC pass rawfiles a local run of
request-nominal.json keeps with `options.keep_artifacts` (ac_pass_0.raw is the
voltage pass, ac_pass_1.raw the current pass), re-forms the Tian return ratio
from v(VCMFB_B) and i(VINJ) independently of `klt sim`, and prints a decimated
Bode table with the margins it recomputes, so the report's `tian` scalars can
be checked against the raw phasors.

`--nodes CORNER_DIR` reads the seven pass rawfiles of a kept local run of
request-nodes.json (cmfb_nodes.spice: the loop cut for real, one excitation
per pass) and prints the forward path node by node and each probed node's
impedance, decimated, as the two tables of the compensation addendum.
"""

import argparse
import gzip
import json
import math
import os
from pathlib import Path
import sys

PM_MIN = 45.0
VOS_BAND = (1.175, 1.325)
STATES = ("1", "0")
NOMINAL = ("tt", 27, 1.8, 3.3)
STEP_V = 0.020
# A second-order loop at 45 deg of phase margin overshoots about 23 %.
# Use a tenth of the step for both the ripple and the settling tolerance.
RIPPLE_LATE_MAX = 0.1 * STEP_V
SETTLED_SHIFT_V = (0.018, 0.022)
OVERSHOOT_MAX = 30.0
STEP_SAMPLE_S = 10e-12
LATE_WINDOW_S = 50e-9

# In increasing order of precedence when the two data states differ.
CLASSES = ("pass", "fail", "inconclusive", "error", "out_of_regulation")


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
        if type(v) in (int, float) and math.isfinite(v):
            return v
    return None


def cards(corner):
    return {m["name"]: m for m in corner.get("measurements", [])}


def ac_solve_status(corner):
    """Qualify the engine and injection passes independently of measurement grades."""
    status = corner["status"]
    if status == "inconclusive":
        return "inconclusive"
    if (status not in ("pass", "fail", "error") or corner.get("engine_exit_code") != 0
            or corner.get("engine_killed_by_signal")):
        return "error"

    passes = corner.get("passes", [])
    if len(passes) != 2 or {p["name"] for p in passes} != {"inj_v", "inj_i"}:
        return "error"
    points = passes[0]["points"]
    if points < 2 or any(p["status"] != "ok" or p["points"] != points for p in passes):
        return "error"

    # KLT aggregates missing crossings and other measurement errors into the
    # corner status. An engine or analysis error still disqualifies both states.
    errors = {d["code"] for d in corner.get("diagnostics", []) if d["severity"] == "error"}
    if errors - {"measurement"} or (status == "error" and not errors):
        return "error"
    return "ok"


def state_grade(solve_status, vos, pm):
    if solve_status != "ok":
        return solve_status
    if vos is None:
        return "error"
    if not VOS_BAND[0] <= vos <= VOS_BAND[1]:
        return "out_of_regulation"
    if pm is None:
        return "error"
    return "pass" if pm >= PM_MIN else "fail"


def classify(corner):
    """Grade each static data state at its own qualified operating point."""
    m = cards(corner)
    diagnostics = corner.get("diagnostics", [])
    row = {"corner": corner_key(corner), "corner_id": corner["corner_id"],
           "params": corner.get("params"), "status": corner["status"],
           "solve_status": ac_solve_status(corner), "state_grades": {},
           "diagnostics": sorted({d["code"] for d in diagnostics if d.get("code")})}
    measurement_messages = [d["message"] for d in diagnostics if d["code"] == "measurement"]
    if measurement_messages:
        row["measurement_diagnostics"] = measurement_messages
    for state in STATES:
        for metric in ("vos", "pm", "gm", "fug", "phug", "tlfdb", "f180"):
            name = f"{metric}_{state}"
            row[name] = value(m.get(name))
        row["state_grades"][state] = state_grade(
            row["solve_status"], row[f"vos_{state}"], row[f"pm_{state}"])
    row["class"] = max(row["state_grades"].values(), key=CLASSES.index)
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


def worst_step_request(loop, destination):
    """Keep the nominal step stimulus and observers, changing only its PVT."""
    bench = Path(__file__).resolve().parent
    grid = read_json(bench / "request.json")["corners"]
    rails = grid["supply_v"]
    expected = {(process, temp, core, io) for process in grid["process"]
                for temp in grid["temperature_c"]
                for core, io in zip(rails["VVCCD"], rails["VVDDIO"], strict=True)}
    actual = [r["corner"] for r in loop["rows"]]
    if len(actual) != len(expected) or set(actual) != expected:
        raise ValueError("worst-margin step requires each requested G75 condition exactly once")
    if loop["pm_min_graded"] is None:
        raise ValueError("no qualified, in-regulation phase margin to step")
    process, temp, core, io = loop["pm_min_graded"]["corner"]
    request = read_json(bench / "request-step-nominal.json")
    request["corners"] = {"process": [process], "temperature_c": [temp],
                          "supply_v": {"VVCCD": [core], "VVDDIO": [io]}}
    request["netlist"] = os.path.relpath(bench / request["netlist"], destination.parent)
    return request


def grade_step(report):
    rows = []
    for corner in report["corners"]:
        m = cards(corner)
        row = {"corner": corner_key(corner), "corner_id": corner["corner_id"],
               "status": corner["status"]}
        for s in STATES:
            row[s] = {k: value(m.get(f"vos{s}_{k}"))
                      for k in ("npts", "init", "mean_late", "delta", "pp_early", "pp_late",
                                "peak", "ovr", "ring_mhz")}
        rows.append(row)
    return {"status": report.get("status"), "rows": rows}


def late_window_resolves(frequency_hz):
    """At least two periods per window and ten samples per period."""
    return frequency_hz is not None and 2 / LATE_WINDOW_S <= frequency_hz <= 1 / (10 * STEP_SAMPLE_S)


def transient_verdict(status, state, fug_hz=None):
    """Grade repeated oscillation directly, or overshoot against a settled level."""
    if (status not in ("pass", "fail") or state["npts"] != 24001
            or state["pp_late"] is None or state["ovr"] is None):
        return "ungradable"
    if state["pp_late"] > RIPPLE_LATE_MAX:
        # A monotonic rise crosses the late mean once. The frequency observer
        # counts both crossing directions, so two estimated periods need four crossings.
        ring_mhz = state.get("ring_mhz")
        if ring_mhz is not None and late_window_resolves(ring_mhz * 1e6):
            return "rings"
        return "ungradable"

    # The late mean is a usable baseline for overshoot only after the output
    # has followed the step on the loop's time scale.
    delta = state.get("delta")
    if delta is None or not SETTLED_SHIFT_V[0] <= delta <= SETTLED_SHIFT_V[1]:
        return "ungradable"
    if not late_window_resolves(fug_hz):
        return "ungradable"
    return "rings" if state["ovr"] > OVERSHOOT_MAX else "well_damped"


def cross_check(loop, step):
    by_corner = {r["corner"]: r for r in loop["rows"]}
    checks = []
    for srow in step["rows"]:
        lrow = by_corner.get(srow["corner"])
        for state in STATES:
            grade = lrow["state_grades"][state] if lrow else "missing"
            ac = {"pass": "well_damped", "fail": "rings"}.get(grade, "ungradable")
            fug = lrow.get(f"fug_{state}") if lrow and lrow["solve_status"] == "ok" else None
            tr = transient_verdict(srow["status"], srow[state], fug)
            agree = None if "ungradable" in (ac, tr) else ac == tr
            checks.append({"corner": srow["corner"], "state": state, "ac_grade": grade,
                           "step_status": srow["status"], "pm": lrow[f"pm_{state}"] if lrow else None,
                           "f180": lrow[f"f180_{state}"] if lrow else None, "step": srow[state],
                           "ac": ac, "transient": tr, "agree": agree})
    return checks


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
    out.append(f"| inconclusive solve | {counts['inconclusive']} |")
    out.append(f"| solver error or missing required measurement | {counts['error']} |")
    out.append("")
    out.append("| Condition | V_OS 1 / 0 (V) | T at 1 Hz (dB) | f_180 (MHz) | f_ug (MHz) | phase at f_ug (°) | PM state 1 (°) | PM state 0 (°) | GM (dB) | Outcome |")
    out.append("|---|---:|---:|---:|---:|---:|---:|---:|---:|---|")
    for r in loop["rows"]:
        outcome = r["class"]
        if outcome in ("inconclusive", "error"):
            missing = [f"{metric}_{state}" for state in STATES for metric in ("pm", "vos")
                       if r[f"{metric}_{state}"] is None]
            details = r["diagnostics"] + [f"missing {name}" for name in missing]
            if details:
                outcome += " (" + ", ".join(details) + ")"
        out.append(
            f"| {fmt_corner(r['corner'])} | {_fmt(r['vos_1'], '.4f')} / {_fmt(r['vos_0'], '.4f')} | "
            f"{_fmt(r['tlfdb_1'], '.2f')} | "
            f"{_fmt(r['f180_1'] / 1e6 if r['f180_1'] is not None else None, '.1f')} | "
            f"{_fmt(r['fug_1'] / 1e6 if r['fug_1'] is not None else None, '.1f')} | "
            f"{_fmt(r['phug_1'], '.1f')} | {_fmt(r['pm_1'], '.1f')} | {_fmt(r['pm_0'], '.1f')} | "
            f"{_fmt(r['gm_1'], '.1f')} | {outcome} |")
    out.append("")
    return "\n".join(out)


def step_table(checks):
    out = ["| Condition | AC PM (°) | AC verdict | AC f_180 (MHz) | "
           "late mean shift (mV) | range 30–80 ns (mV) | range 190–240 ns (mV) | "
           "overshoot (%) | late mean-crossing estimate (MHz) | Transient verdict | Agrees? |",
           "|---|---:|---|---:|---:|---:|---:|---:|---:|---|---|"]
    for c in checks:
        t = c["step"]
        agreement = {True: "yes", False: "no", None: "ungradable"}[c["agree"]]
        out.append(
            f"| {fmt_corner(c['corner'])}, state {c['state']} | {_fmt(c['pm'], '.1f')} | "
            f"{c['ac']} | {_fmt(c['f180'] / 1e6 if c['f180'] is not None else None, '.1f')} | "
            f"{_fmt(t['delta'] * 1e3 if t['delta'] is not None else None, '.2f')} | "
            f"{_fmt(t['pp_early'] * 1e3 if t['pp_early'] is not None else None, '.2f')} | "
            f"{_fmt(t['pp_late'] * 1e3 if t['pp_late'] is not None else None, '.2f')} | "
            f"{_fmt(t['ovr'], '.0f')} | {_fmt(t['ring_mhz'], '.1f')} | {c['transient']} | "
            f"{agreement} |")
    return "\n".join(out)


def negctl_table(negctl):
    out = ["| Condition | C on VCMS (pF) | C on VCMFB_A (nF) | PM state 1 / state 0 (°) | GM state 1 (dB) | f_ug (kHz) | Outcome |",
           "|---|---:|---:|---:|---:|---:|---|"]
    for r in negctl["rows"]:
        params = r["params"] or {}

        def pico(name, unit):
            # A control that does not set a parameter ran the deck's own 0 F default.
            v = params.get(name, 0.0)
            return _fmt(float(v) / unit, ".4g")

        out.append(f"| {fmt_corner(r['corner'])} | {pico('cextra', 1e-12)} | {pico('cvcm', 1e-9)} | "
                   f"{_fmt(r['pm_1'], '.1f')} / {_fmt(r['pm_0'], '.1f')} | {_fmt(r['gm_1'], '.1f')} | "
                   f"{_fmt(r['fug_1'] / 1e3 if r['fug_1'] is not None else None, '.1f')} | {r['class']} |")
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


# ---------------------------------------------------------------------------
# Node-by-node probe of the cut loop (cmfb_nodes.spice, request-nodes.json).
# ---------------------------------------------------------------------------

NODE_FREQUENCIES = (1e2, 1e3, 1e4, 3e4, 1e5, 3e5, 1e6, 3e6, 1e7, 3e7, 1e8)
FORWARD_NODES = (("NG / VCMFB_B", "v(xdrv1.ngm)"), ("sink drain / VCMFB_B", "v(xdrv1.xsl_main.bot)"),
                 ("VCM / VCMFB_B", None), ("VCMS / VCMFB_B", "v(vcms1)"), ("N1 / VCMFB_B", "v(xdrv1.n1)"),
                 ("VCMFB_A / VCMFB_B", "v(vcmfba1)"), ("TAIL / VCMFB_B", "v(xdrv1.tail)"))
IMPEDANCES = (("Z at VCMFB_A", 1, "v(vcmfba1)"), ("Z at NG", 2, "v(xdrv1.ngm)"), ("Z at OUTP", 3, "v(outp1)"),
              ("OUTN per amp into OUTP", 3, "v(outn1)"), ("sink drain per amp into OUTP", 3, "v(xdrv1.xsl_main.bot)"),
              ("Z at VCMS", 4, "v(vcms1)"), ("Z at N1", 5, "v(xdrv1.n1)"), ("Z at TAIL", 6, "v(xdrv1.tail)"))


def _decimate(frequency):
    """Index of the sweep point nearest to each decade triple, in order."""
    out, last = [], -1
    for target in NODE_FREQUENCIES:
        k = min(range(len(frequency)), key=lambda k: abs(math.log(frequency[k] / target)))
        if k > last:
            out.append(k)
            last = k
    return out


def _db_deg(z):
    return (20 * math.log10(abs(z)) if abs(z) > 0 else -float("inf"), math.degrees(math.atan2(z.imag, z.real)))


def nodes(corner_dir, every=25):
    """Decimate the kept node-probe rawfiles into the record's two tables."""
    directory = Path(corner_dir)
    passes = [read_raw(directory / f"ac_pass_{k}.raw") for k in range(7)]
    frequency = [x.real for x in passes[0]["frequency"]]
    if any([x.real for x in p["frequency"]] != frequency for p in passes):
        raise ValueError("node probe passes do not share one frequency grid")
    vcm = [(a + b) / 2 for a, b in zip(passes[0]["v(outp1)"], passes[0]["v(outn1)"])]
    rows = ["| f (Hz) | " + " | ".join(name for name, _ in FORWARD_NODES) + " |",
            "|---:|" + "---:|" * len(FORWARD_NODES)]
    for k in _decimate(frequency):
        drive = passes[0]["v(vcmfbb1)"][k]
        cells = []
        for _, key in FORWARD_NODES:
            db, phase = _db_deg((vcm[k] if key is None else passes[0][key][k]) / drive)
            cells.append(f"{db:.1f} dB @ {phase:.0f}°")
        rows.append(f"| {frequency[k]:.0f} | " + " | ".join(cells) + " |")
    out = ["Forward path, 1 V on VCMFB_B (gain relative to VCMFB_B):", "\n".join(rows), ""]
    rows = ["| f (Hz) | " + " | ".join(name for name, _, _ in IMPEDANCES) + " |",
            "|---:|" + "---:|" * len(IMPEDANCES)]
    for k in _decimate(frequency):
        cells = [f"{abs(passes[n][key][k]) / 1e3:.4g} kΩ @ {math.degrees(math.atan2(passes[n][key][k].imag, passes[n][key][k].real)):.0f}°"
                 for _, n, key in IMPEDANCES]
        rows.append(f"| {frequency[k]:.0f} | " + " | ".join(cells) + " |")
    out += ["Node impedances, 1 A into one node at a time (voltage per amp):", "\n".join(rows), ""]
    return "\n".join(out)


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
        summary["step"] = {"status": step["status"], "cross_check": checks,
                           "agree": sum(c["agree"] is True for c in checks),
                           "disagree": sum(c["agree"] is False for c in checks),
                           "ungradable": sum(c["agree"] is None for c in checks)}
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
    parser.add_argument("--worst-step-request", type=Path, metavar="PATH",
                        help="write the nominal step request at the grid's lowest graded margin")
    parser.add_argument("--tables", action="store_true")
    parser.add_argument("--bode", metavar="CORNER_DIR",
                        help="re-derive T and the margins from a kept local run's AC pass rawfiles")
    parser.add_argument("--nodes", metavar="CORNER_DIR",
                        help="decimate a kept local node-probe run (request-nodes.json) into its two tables")
    args = parser.parse_args(argv)
    if args.nodes:
        print(nodes(args.nodes))
        return 0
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
    if args.worst_step_request:
        try:
            request = worst_step_request(summary["loop"], args.worst_step_request)
        except ValueError as error:
            parser.error(str(error))
        args.worst_step_request.write_text(json.dumps(request, indent=2) + "\n")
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
