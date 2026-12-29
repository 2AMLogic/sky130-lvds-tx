"""Reduce klt crossing reports to signed data-to-clock offsets (ps)."""

import argparse
import csv
import gzip
import hashlib
import itertools
import json
import math
import sys
from bisect import bisect_left, bisect_right
from collections import defaultdict
from pathlib import Path

from bench import HERE, LEVELS, OFFSETS, PROCESSES, RAILS, TEMPS, VOLTS, trials

PUSHOUT_PS = 50
CONVERGENCE_PS = 10
FIELDS = (
    "process", "temp_c", "vccd_v", "instance", "data", "direction", "clk_edge",
    "limit", "status", "coarse_ps", "fine_ps", "fail_offset_ps", "control"
)


def read_reports(paths):
    corners = {}
    inputs = [HERE / "mux.spice", HERE / "stimulus.spice",
              HERE / "../../design/ddr_mux/ddr_mux.spice",
              HERE / "../../design/predriver/predriver.spice"]
    digest = {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in inputs}
    expected = set(digest.values())
    for path in paths:
        opener = gzip.open if path.suffix == ".gz" else open
        with opener(path, "rt") as f:
            report = json.load(f)
        if report["environment"].get("netlist_sha256") != digest["mux.spice"]:
            raise ValueError(f"{path}: root deck is not this bench's mux.spice")
        closure = {entry["sha256"] for entry in report["environment"]["netlist_closure"]}
        names = {sha: name for name, sha in digest.items()}
        for missing in expected - closure:
            raise ValueError(f"{path}: netlist closure does not match {names[missing]}")
        if not report["corners"]:
            raise ValueError(f"{path}: report has no PVT points")
        for c in report["corners"]:
            key = (c["process"], c["temperature_c"], c["supply_v"]["VVCCD"])
            if key in corners:
                raise ValueError(f"duplicate PVT point {key}")
            corners[key] = c
    return corners


def crossings(corner, step):
    if corner["status"] != "pass":
        raise ValueError(f"klt corner {corner['status']}")
    ms = {m["name"]: m for m in corner["measurements"]}
    supply = ms[f"final_vccd_{step}ps"]
    if supply["status"] != "pass" or not math.isclose(
        supply["value"], corner["supply_v"]["VVCCD"], abs_tol=0.001
    ):
        raise ValueError("missing final sample")
    traces = {}
    for rail in itertools.chain.from_iterable(RAILS.values()):
        for level in LEVELS:
            m = ms[f"{rail}_{level}"]
            c = m["crossings"]
            if (not c["times"] or c["truncated"] or m["status"] != "pass" or
                    m["value"] != len(c["times"]) or len(c["edges"]) != len(c["times"])):
                raise ValueError(f"incomplete crossings for {rail} at {level}%")
            traces[rail, level] = ([t * 1e12 for t in c["times"]], c["edges"])
    return traces


def check_wave(traces, rails, t, start, end):
    """Both rails must follow the expected logic throughout the observation."""
    midpoints = {}
    for complement, rail in enumerate(rails):
        before, after = start ^ complement, end ^ complement
        required = [] if before == after else ["rise" if after else "fall"]
        for level in LEVELS:
            times, edges = traces[rail, level]
            lo = bisect_left(times, t - 750)
            hi = bisect_right(times, t + 850)
            # Before the first crossing its direction determines the level.
            high = edges[lo - 1] == "rise" if lo else edges[0] == "fall"
            if high != before:
                return {}, f"{rail} wrong before edge at {level}%"
            if edges[lo:hi] != required:
                expected = "/".join(required) or "steady"
                observed = "/".join(edges[lo:hi]) or "steady"
                return {}, f"{rail} at {level}% expected {expected}, saw {observed}"
            if required and level == 50:
                midpoints[rail] = times[lo] - t
    return midpoints, ""


def grade_corner(corner, step):
    traces = crossings(corner, step)
    arcs = defaultdict(dict)
    for trial in trials():
        for instance, rails in RAILS.items():
            high_phase_pin = 0 if instance == "main" else 1
            opens = (trial.pin == high_phase_pin) == (trial.edge == "rise")
            before, after = ((trial.other, 1 - trial.old) if opens
                             else (trial.old, trial.other))
            arc = (instance, f"D{trial.pin}", "fall" if trial.old else "rise",
                   trial.edge, "setup" if opens else "hold")
            arcs[arc][trial.offset, trial.other] = check_wave(
                traces, rails, trial.time, before, after
            )
    return {arc: bracket(cases, arc[-1]) for arc, cases in arcs.items()}


def delay_error(times, reference):
    for rail, delay in times.items():
        if abs(delay - reference[rail]) > PUSHOUT_PS:
            return f"{rail} t50 {delay:.1f} ps vs {reference[rail]:.1f} ps reference"
    return ""


def bracket(cases, kind):
    """Advance from the stable side, stopping at the first failed offset."""
    offsets = OFFSETS if kind == "setup" else OFFSETS[::-1]
    reference = offsets[0]
    limit = None
    for offset in offsets:
        for other in (0, 1):
            ref_times, ref_problem = cases[reference, other]
            if ref_problem:
                return None, None, f"invalid stable reference: {ref_problem}"
            times, problem = cases[offset, other]
            problem = problem or delay_error(times, ref_times)
            if problem:
                return limit, offset, f"other={other} {problem}"
        limit = offset
    return None, None, "unbracketed: all offsets passed"


def evaluate(corner, step):
    if corner is None:
        return {}, "missing"
    try:
        return grade_corner(corner, step), ""
    except (KeyError, ValueError) as exc:
        return {}, str(exc)


def rows(coarse, fine):
    points = set(itertools.product(PROCESSES, TEMPS, VOLTS))
    if (coarse.keys() | fine.keys()) - points:
        raise ValueError("report includes a point outside the 45-point grid")
    for point in sorted(points):
        missing_coarse, missing_fine = point not in coarse, point not in fine
        if missing_coarse and missing_fine:
            yield (*point, "", "", "", "", "", "missing", "", "", "", "")
            continue
        a, problem_a = evaluate(coarse.get(point), 4)
        b, problem_b = evaluate(fine.get(point), 2)
        if problem_a and problem_b:
            yield (*point, "", "", "", "", "", "unmeasured", "", "", "",
                   f"4ps={problem_a}, 2ps={problem_b}")
            continue
        if problem_a or problem_b:
            # Report the available arcs even if a supplied run failed.
            have, step, other = (a, 4, problem_b) if not problem_a else (b, 2, problem_a)
            for arc, (limit, fail_offset, control) in sorted(have.items()):
                status = "unmeasured"
                if not (missing_coarse or missing_fine):
                    control = f"{control}. Other step failed with {other}"
                elif limit is not None:
                    status = "single-step"
                yield (*point, *arc, status, limit if step == 4 else "", limit if step == 2 else "",
                       fail_offset, control)
            continue
        for arc in sorted(a):
            lo, _, why = a[arc]
            hi, control, evidence = b[arc]
            status = "measured"
            if lo is None or hi is None:
                status = "unmeasured"
                evidence = f"4ps={why}, 2ps={evidence}"
            elif abs(lo - hi) > CONVERGENCE_PS:
                status = "step-sensitive"
            yield (*point, *arc, status, lo, hi, control, evidence)


def summary(table):
    """Per arc: the binding limit over the points each step covers."""
    covered = defaultdict(lambda: defaultdict(list))
    for row in table:
        if row[8] in ("measured", "single-step"):
            for step, value in ((4, row[9]), (2, row[10])):
                if value != "":
                    covered[row[3:8]][step].append((value, row[:3]))
    print("instance,data,direction,clk_edge,limit,points_4ps,min_4ps,max_4ps,binding_4ps,at_binding_4ps,"
          "points_2ps,min_2ps,max_2ps,binding_2ps,at_binding_2ps")
    for arc in sorted(covered):
        cells = []
        for step in (4, 2):
            found = covered[arc][step]
            if not found:
                cells += ["0", "", "", "", ""]
                continue
            values = [value for value, _ in found]
            low, high = min(values), max(values)
            binding = low if arc[-1] == "setup" else high
            corner = next(point for value, point in found if value == binding)
            cells.extend((len(found), low, high, binding, "/".join(map(str, corner))))
        print(",".join(map(str, (*arc, *cells))))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--coarse", nargs="+", type=Path, required=True, help="4 ps reports")
    parser.add_argument("--fine", nargs="+", type=Path, required=True, help="2 ps reports")
    parser.add_argument("--probe", action="store_true",
                        help="allow missing coverage but require valid brackets from supplied runs")
    parser.add_argument("--summary", action="store_true", help="print the binding limit per arc")
    args = parser.parse_args()
    coarse, fine = read_reports(args.coarse), read_reports(args.fine)
    table = list(rows(coarse, fine))
    if args.summary:
        summary(table)
    else:
        writer = csv.writer(sys.stdout, lineterminator="\n")
        writer.writerow(FIELDS)
        writer.writerows(table)
    accepted = {"measured", "single-step", "missing"} if args.probe else {"measured"}
    return 0 if all(row[8] in accepted for row in table) else 1


if __name__ == "__main__":
    sys.exit(main())
