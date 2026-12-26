#!/usr/bin/env python3
"""Grade the pre-emphasis reports (issue #334).

  python3 preemph_summarize.py [RESULTS_DIR]

Reads report-{dc-nominal,aligned,committed,tapinv}.json.gz, plus the G75
report-dc.json.gz when present, and writes summary.json into RESULTS_DIR (default: results/ beside this script).

D3 boost formula (graded): B(k) = 20*log10(V_OD_aid(k) / 0.350 V), the aiding
level over the 350 mV design nominal. Two other readings are reported beside
it: aid(k)/aid(0) and aid(k)/oppose(k), each at the same condition.
"""

import gzip
import json
import math
from pathlib import Path
import re
import sys

import preemph_bench as gb
from summarize import condition_grid, measure_value

NOMINAL_V_OD = 0.350
E1 = (0.247, 0.454)
E2 = (1.125, 1.375)
E2_BAND = (1.175, 1.325)
D3_DB = (0.0, 2.0)
NOMINAL = ("tt", 27, 1.8, 3.3)
DC_REFERENCE = gb.ROOT / "sim/driver-dc/results/issue-166-merged/resized-g75.json.gz"
DC_DUT_PATHS = ("design/driver/driver.spice", "design/pad_cell/pad_cell.spice")


def read(path):
    opener = gzip.open if str(path).endswith(".gz") else open
    with opener(path, "rt") as f:
        return json.load(f)


def code_of(supply):
    return (1 if supply["VEM0"] > 0 else 0) + (2 if supply["VEM1"] > 0 else 0)


def values(corner):
    return {m["name"]: measure_value(m) for m in corner["measurements"]}


def required_values(corner, names):
    """Refuse an incomplete grade. A measured limit failure is still evidence."""
    if corner.get("status") not in ("pass", "fail"):
        raise ValueError(f"{corner.get('corner_id')}: ungraded corner {corner.get('status')}")
    got = values(corner)
    missing = sorted(n for n in names if got.get(n) is None)
    if missing:
        raise ValueError(f"{corner.get('corner_id')}: {len(missing)} missing or ungraded "
                         f"measurements (first: {missing[0]})")
    return got


def db(a, b):
    return 20 * math.log10(a / b) if a > 0 and b > 0 else None


def condition(c):
    s = c["supply_v"]
    return (c["process"], c["temperature_c"], s["VVCCD"], s["VVDDIO"])


def label(k):
    return f"{k[0]}/{k[1]}C/{k[2]:.2f}/{k[3]:.2f}"


def static_rows(report):
    """Require the full G75 × code grid before publishing per-code grades."""
    cards = {m["name"] for m in gb.dc_measurements()}
    rows = {}
    for c in report["corners"]:
        v = required_values(c, cards)
        supply = c["supply_v"]
        if any(supply[em] not in (0, supply["VVCCD"]) for em in ("VEM0", "VEM1")):
            raise ValueError(f"{c.get('corner_id')}: invalid enable voltage")
        key = condition(c), code_of(supply)
        if key in rows:
            raise ValueError(f"duplicate G75 row {key}")
        rows[key] = v
    grid, _ = condition_grid({"corners": gb.tran.g75_corners()})
    expected = {(cond, code) for cond in grid for code in gb.CODES}
    if rows.keys() != expected:
        raise ValueError(f"incomplete G75 grid: {len(expected - rows.keys())} missing, "
                         f"{len(rows.keys() - expected)} unexpected")
    return rows


def nominal_values(report, names):
    (corner,) = report["corners"]
    actual = condition(corner)
    if actual != NOMINAL:
        raise ValueError(f"expected nominal {NOMINAL}, got {actual}")
    return required_values(corner, names)


def nominal_rows(report):
    """The one-unit nominal deck, reshaped like static_rows()."""
    names = [m["name"] for m in gb.nominal_dc_request()["measurements"]]
    got = nominal_values(report, names)
    rows = {}
    for code in gb.CODES:
        rows[(NOMINAL, code)] = {
            f"{q}_{k}": got[f"{q}_{k}_c{code}"]
            for k in gb.INSTANCES for q in ("v_od", "v_os")}
    return rows


def control(rows, reference):
    """Code 0, data state 1, against the committed driver DC bench."""
    corner = next(c for c in reference["corners"] if condition(c) == NOMINAL)
    ref = required_values(corner, ("v_od_1", "v_os_1"))
    got = rows[(NOMINAL, 0)]
    return {n: {"bench": got[f"{n}_a1"], "driver_dc": ref[f"{n}_1"],
                "difference": got[f"{n}_a1"] - ref[f"{n}_1"]}
            for n in ("v_od", "v_os")}


def span(items):
    """Min and max of (value, condition) pairs. A None value (a dB reading of a
    non-positive V_OD) is left out of min/max and counted as "undefined"."""
    defined = [i for i in items if i[0] is not None]
    out = {"min": None, "min_at": None, "max": None, "max_at": None}
    if defined:
        lo, hi = min(defined), max(defined)
        out = {"min": lo[0], "min_at": label(lo[1]),
               "max": hi[0], "max_at": label(hi[1])}
    if len(defined) < len(items):
        out["undefined"] = len(items) - len(defined)
    return out


def reaches_ceiling(v):
    """Whether both data states of the aiding level reach the D3 ceiling."""
    got = [db(v[f"v_od_a{s}"], NOMINAL_V_OD) for s in (1, 0)]
    return all(x is not None and x >= D3_DB[1] for x in got)


def grade_static(rows):
    conditions = sorted({k for k, _ in rows})
    table = []
    for cond in conditions:
        base = rows[(cond, 0)]
        for code in gb.CODES:
            v = rows[(cond, code)]
            r = {"condition": label(cond), "code": code}
            for name, x in v.items():
                r[name] = x
            # worst data state for each reading
            aid = [v["v_od_a1"], v["v_od_a0"]]
            r["boost_db"] = [db(x, NOMINAL_V_OD) for x in aid]
            r["boost_over_code0_db"] = [db(v[f"v_od_a{s}"], base[f"v_od_a{s}"])
                                        for s in (1, 0)]
            r["aid_over_oppose_db"] = [db(v[f"v_od_a{s}"], v[f"v_od_o{s}"])
                                       for s in (1, 0)]
            vod = [v[f"v_od_{k}"] for k in gb.INSTANCES]
            vos = [v[f"v_os_{k}"] for k in gb.INSTANCES]
            r["v_od_not_positive"] = [k for k in gb.INSTANCES
                                      if v[f"v_od_{k}"] <= 0]
            r["e1_pass"] = all(E1[0] <= x <= E1[1] for x in vod)
            r["e2_pass"] = all(E2[0] <= x <= E2[1] for x in vos)
            r["e2_band_pass"] = all(E2_BAND[0] <= x <= E2_BAND[1] for x in vos)
            r["d3_range_pass"] = all(x is not None and D3_DB[0] <= x <= D3_DB[1]
                                     for x in r["boost_db"])
            table.append(r)

    per_code = {}
    for code in gb.CODES:
        sel = [(r, c) for c in conditions for r in table
               if r["code"] == code and r["condition"] == label(c)]
        entry = {"conditions": len(sel)}
        for key in ("e1_pass", "e2_pass", "e2_band_pass", "d3_range_pass"):
            entry[key.replace("_pass", "_passing")] = sum(r[key] for r, _ in sel)
        for side, keys in (("aid", ("a1", "a0")), ("oppose", ("o1", "o0"))):
            for q in ("v_od", "v_os"):
                entry[f"{q}_{side}_v"] = span(
                    [(r[f"{q}_{k}"], c) for r, c in sel for k in keys])
        for key in ("boost_db", "boost_over_code0_db", "aid_over_oppose_db"):
            entry[key] = span([(x, c) for r, c in sel for x in r[key]])
        nom = next(r for r, c in sel if c == NOMINAL)
        entry["nominal"] = nom
        per_code[str(code)] = entry

    non_monotonic = []
    for cond in conditions:
        for state in ("a1", "a0"):
            seq = [rows[(cond, k)][f"v_od_{state}"] for k in gb.CODES]
            if any(b <= a for a, b in zip(seq, seq[1:])):
                non_monotonic.append({"condition": label(cond), "state": state,
                                      "v_od": seq})
    reaches = sum(reaches_ceiling(rows[(c, 3)]) for c in conditions)
    not_positive = [{"condition": r["condition"], "code": r["code"],
                     "instances": r["v_od_not_positive"]}
                    for r in table if r["v_od_not_positive"]]
    return {"per_code": per_code, "non_monotonic": non_monotonic,
            "v_od_not_positive": not_positive,
            "conditions_where_code3_reaches_2db": reaches,
            "rows": table}


def grade_transient(report, bits, variant):
    """Sign-aligned samples per code; delta against code 0 of the same run."""
    window = range(gb.tran.WIN_FIRST, gb.tran.WIN_LAST + 1)
    names = (m["name"] for m in gb.tran_measurements(variant))
    got = nominal_values(report, names)
    sign = {n: 1 if bits[n] else -1 for n in window}
    trans = [n for n in window if bits[n] != bits[n - 1]]
    reps = [n for n in window if bits[n] == bits[n - 1]]
    mean = lambda xs: sum(xs) / len(xs)  # noqa: E731
    out = {"transition_bits": len(trans), "repeated_bits": len(reps)}

    tap = {}
    for f in gb.TAP_PHASES:
        vccd = 1.8
        read_prev = {n: got[gb.tap_sample_name(0, n, f)] > vccd / 2
                     for n in window}
        tap[str(f)] = {
            "matches_previous_bit": sum(read_prev[n] == bool(bits[n - 1])
                                        for n in window),
            "matches_next_bit": sum(read_prev[n] == bool(bits[n + 1])
                                    for n in window),
            "bits": len(window)}
    out["tap"] = tap

    codes = {}
    for code in gb.CODES:
        entry = {}
        for f in gb.PHASES:
            a = {n: sign[n] * got[gb.pad_sample_name(variant, code, n, f)]
                 for n in window}
            a0 = {n: sign[n] * got[gb.pad_sample_name(variant, 0, n, f)]
                  for n in window}
            d = {n: a[n] - a0[n] for n in window}
            r = {"level_transition_mean_v": mean([a[n] for n in trans]),
                 "level_repeated_mean_v": mean([a[n] for n in reps]),
                 "level_min_v": min(a.values()),
                 "level_max_v": max(a.values()),
                 "bits_below_e1": sum(x < E1[0] for x in a.values()),
                 "bits_above_e1": sum(x > E1[1] for x in a.values()),
                 "wrong_sign_bits": sum(x <= 0 for x in a.values())}
            if code:
                dt, dr = [d[n] for n in trans], [d[n] for n in reps]
                r.update(
                    delta_transition_mean_v=mean(dt),
                    delta_transition_min_v=min(dt),
                    delta_repeated_mean_v=mean(dr),
                    delta_repeated_max_v=max(dr),
                    transition_bits_raised=sum(x > 0 for x in dt),
                    repeated_bits_lowered=sum(x < 0 for x in dr),
                    # the check: every transition bit gains more than every
                    # repeated bit, and the two means have the right signs
                    boost_on_first_bit=(min(dt) > max(dr)
                                        and mean(dt) > 0 > mean(dr)))
            entry[str(f)] = r
        codes[str(code)] = entry
    out["codes"] = codes
    return out


def netlist_hashes(report):
    return {e["path"]: e["sha256"]
            for e in report["environment"]["netlist_closure"]}


def dc_dut_hashes(report, source):
    """Each static deck includes one copy of the same driver and pad netlists."""
    closure = report.get("environment", {}).get("netlist_closure", [])
    hashes = {}
    for path in DC_DUT_PATHS:
        matches = [e.get("sha256") for e in closure if e.get("path") == path]
        if len(matches) != 1 or not re.fullmatch(r"[0-9a-f]{64}", matches[0] or ""):
            raise ValueError(f"{source}: expected one SHA-256 for {path}")
        hashes[path] = matches[0]
    return hashes


def write_summary(results):
    reports = {n: read(results / f"report-{n}.json.gz")
               for n in ("dc-nominal",) + gb.VARIANTS}
    g75_path = results / "report-dc.json.gz"
    if g75_path.exists():
        reports["dc"] = read(g75_path)
    reference = read(DC_REFERENCE)
    expected = dc_dut_hashes(reference, DC_REFERENCE.name)
    for name in ("dc-nominal", "dc"):
        if name in reports:
            for path, digest in dc_dut_hashes(reports[name], name).items():
                if digest != expected[path]:
                    raise ValueError(f"{name}: {path} SHA-256 {digest} differs from "
                                     f"{DC_REFERENCE.name} ({expected[path]})")

    nominal = nominal_rows(reports["dc-nominal"])
    out = {"control": control(nominal, reference),
           "static_nominal": grade_static(nominal)}
    if "dc" in reports:
        out["static_g75"] = grade_static(static_rows(reports["dc"]))
    else:
        out["static_g75"] = {"status": "not_run"}
    bits = gb.prbs_bits()
    out["transient"] = {v: grade_transient(reports[v], bits, v)
                        for v in gb.VARIANTS}
    out["netlists"] = {n: netlist_hashes(r) for n, r in reports.items()}
    (results / "summary.json").write_text(json.dumps(out, indent=1) + "\n")


if __name__ == "__main__":
    write_summary(Path(sys.argv[1]) if len(sys.argv) > 1 else gb.HERE / "results")
