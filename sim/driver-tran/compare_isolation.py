#!/usr/bin/env python3
"""Pair the pre- and post-isolation 1 Gb/s G75 grids (issue #179).

Joins the two legs on the full 75-tuple G75 key and recomputes, from the
per-condition values in the two reports, the E5/E9 counts, per-edge
categories, signed after-minus-before deltas, limiting corners and the
pre-existing-vs-new miss split that the issue's acceptance criteria ask
for. Every leg corner is graded once by the step grader
(summarize.grade_step), which supplies the E5/E9 row verdicts, the edge
categories, the E9 eye height and width, the crossing phase and the analog
power, so a missing supporting measurement grades that metric inconclusive
instead of passing on the derived card and a step that did not run cleanly
grades everything from absent evidence. The per-edge durations paired for
the deltas are each E5 card's own value, which the grader leaves unmodified
for every edge it does not call missing. By default both legs share the
archived r2 request, results/r2/fleet-attempt/request-1g.json (the bytes both
legs' receipts hash); the before leg's metadata is pinned to the r2
stim_meta_1g.json archived beside it while the after leg's is the live
stim_meta_1g.json, so only design/lvds_tx_analog.spice differs; a re-phased
after leg passes its own --request and --meta while --before-request and
--before-meta stay on the before leg's archived inputs.

Usage:
  compare_isolation.py BEFORE_REPORT AFTER_REPORT OUTPUT_JSON

Reports are the graded summaries' underlying klt reports (.json.gz or
.json). The legs are labelled by directory: the before leg is the #168
fleet report under results/r2/fleet-attempt, the after leg is the
isolation-commit run under results/r3-isolation.
"""

from collections import Counter
import argparse
import hashlib
import json
from pathlib import Path

from summarize import corner_key, fmt_c, grade_step, measure_value, read_json

E5_CATS = ("pass", "fast", "slow", "missing")
CAT_LABEL = {"pass": "in band", "fast": "below 100 ps", "slow": "above 400 ps",
             "missing": "unmeasurable"}
PS = 1e-12
# The step grader calls absent evidence "missing"; the pairing keeps its
# existing "inconclusive" label for it.
ROW_STATUS = {"pass": "pass", "fail": "fail", "missing": "inconclusive"}
RESERVED_AFTER_LABELS = (
    "before",
    "condition",
    "height_delta_v",
    "width_delta_s",
)

HERE = Path(__file__).resolve().parent
R2_FLEET = HERE / "results/r2/fleet-attempt"
R2_REQUEST = R2_FLEET / "request-1g.json"
R2_META = R2_FLEET / "stim_meta_1g.json"
LIVE_META = HERE / "stim_meta_1g.json"


def load_report(path):
    by_key = {}
    for c in read_json(path)["corners"]:
        k = corner_key(c)
        if k in by_key:
            raise ValueError(f"duplicate condition {fmt_c(k)} in {path}")
        by_key[k] = c
    return by_key


def request_sha256(path):
    raw = dict(read_json(path))
    raw.pop("batch", None)
    canonical = json.dumps(raw, sort_keys=True, separators=(",", ":")).encode()
    return hashlib.sha256(canonical).hexdigest()


def request_grid(req):
    grid = [(p, t, *pair)
            for p in req["corners"]["process"]
            for t in req["corners"]["temperature_c"]
            for pair in zip(req["corners"]["supply_v"]["VVCCD"],
                            req["corners"]["supply_v"]["VVDDIO"])]
    if len(grid) != 75 or len(set(grid)) != 75:
        raise ValueError("request grid is not the 75-tuple G75 set")
    return grid


def eye_centre_ps(phase_ui, ui_s):
    """Centre of the folded opening, in ps past the bit-launch edge, from the
    step grader's [m_phase_first, m_phase_last]."""
    first, last = phase_ui
    if first is None or last is None:
        return None
    return ((last + 1.0 + first) / 2.0 % 1.0) * (ui_s * 1e12)


def parse_after_label(value):
    if value in RESERVED_AFTER_LABELS:
        raise argparse.ArgumentTypeError(
            f"{value!r} collides with occupied JSON key {value!r}; "
            f"reserved names: {', '.join(RESERVED_AFTER_LABELS)}"
        )
    return value


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("before_report")
    ap.add_argument("after_report")
    ap.add_argument("out_json")
    r2_request = str(R2_REQUEST)
    ap.add_argument("--before-request", default=r2_request,
                    help="before-leg request (expected cards and canonical hash)")
    ap.add_argument("--request", default=r2_request,
                    help="after-leg request (expected cards and canonical hash); "
                         "pass the re-phased variant for a re-phased after leg")
    ap.add_argument("--before-meta", default=str(R2_META),
                    help="before-leg stimulus metadata; pinned to the archived "
                         "r2 meta like --before-request")
    ap.add_argument("--meta", default=str(LIVE_META),
                    help="after-leg stimulus metadata (the live bench's)")
    ap.add_argument("--before-desc",
                    default="results/r2/fleet-attempt/report-1g.json.gz "
                            "(#168 fleet run, netlist e27999f)")
    ap.add_argument("--after-desc",
                    default="results/r3-isolation/report-1g.json.gz "
                            "(isolation commit 45ebd2d3)")
    ap.add_argument(
        "--after-label",
        default="after",
        type=parse_after_label,
        help="JSON key for the after leg (reserved: "
             + ", ".join(RESERVED_AFTER_LABELS) + ")",
    )
    args = ap.parse_args(argv)
    before_path, after_path = args.before_report, args.after_report
    out_json = args.out_json
    before_request = read_json(args.before_request)
    request = read_json(args.request)
    before_meta = read_json(args.before_meta)
    meta = read_json(args.meta)
    before_req_sha256 = request_sha256(args.before_request)
    after_req_sha256 = request_sha256(args.request)
    labels = ("before", args.after_label)
    if before_meta["ui_s"] != meta["ui_s"] or before_meta["limits"] != meta["limits"]:
        raise ValueError("before and after stimulus metadata UI/limits do not match")

    grid = request_grid(request)
    if request_grid(before_request) != grid:
        raise ValueError("before and after request grids do not match")
    leg_requests = {"before": before_request, labels[1]: request}
    leg_metas = {"before": before_meta, labels[1]: meta}

    legs = {}
    for label, path in (("before", before_path), (labels[1], after_path)):
        by_key = load_report(path)
        missing = [fmt_c(k) for k in grid if k not in by_key]
        extra = [fmt_c(k) for k in by_key if k not in set(grid)]
        if missing or extra:
            raise ValueError(f"{label} leg key mismatch: missing={missing} extra={extra}")
        legs[label] = by_key

    conditions = []
    edge_transitions = Counter()
    edge_deltas = []
    height_deltas, width_deltas = [], []
    nominal_key = ("tt", 27, 1.8, 3.3)
    per_leg = {label: {
        "E5_row": Counter(), "E5_edges": Counter(),
        "E9_height": Counter(), "E9_width": Counter(), "E9_row": Counter(),
        "height_values": [], "width_values": [], "failed_steps": 0,
    } for label in labels}

    for key in grid:
        cond = fmt_c(key)
        entry = {"condition": cond}
        leg_edges = {}
        for label in labels:
            corner = legs[label][key]
            leg_req = leg_requests[label]
            leg_meta = leg_metas[label]
            step = leg_req["analysis_steps"][0]
            step_name = step["name"]
            steps = corner.get("steps", [])
            if steps and not any(s["name"] == step_name for s in steps):
                raise ValueError(
                    f"{label} leg {cond}: expected step {step_name!r}, "
                    f"got {[s['name'] for s in steps]}"
                )
            step_ok = any(s["name"] == step_name and s["status"] == "ok"
                          for s in steps)
            if not step_ok:
                per_leg[label]["failed_steps"] += 1
            graded, edges = grade_step(corner, step, key, leg_meta, {})
            height = graded["metrics"].get("E9.height", {})
            width = graded["metrics"].get("E9.width", {})
            h, h_row = height.get("value"), ROW_STATUS.get(height.get("status"), "inconclusive")
            w, w_row = width.get("value"), ROW_STATUS.get(width.get("status"), "inconclusive")
            cats = Counter(graded["e5_edges"])
            for cat in E5_CATS:
                per_leg[label]["E5_edges"][cat] += cats[cat]
            e5_row = ROW_STATUS[graded["rows"]["E5"]]
            e9_row = ROW_STATUS[graded["rows"]["E9"]]
            per_leg[label]["E5_row"][e5_row] += 1
            per_leg[label]["E9_height"][h_row] += 1
            per_leg[label]["E9_width"][w_row] += 1
            per_leg[label]["E9_row"][e9_row] += 1
            if h is not None:
                per_leg[label]["height_values"].append((h, cond))
            if w is not None:
                per_leg[label]["width_values"].append((w, cond))
            entry[label] = {
                "step_ok": step_ok,
                "e5_edges": {cat: cats[cat] for cat in E5_CATS},
                "e5_row": e5_row,
                "eye_height_v": h, "eye_height_row": h_row,
                "eye_width_s": w, "eye_width_row": w_row,
                "e9_row": e9_row,
                "eye_centre_ps": eye_centre_ps(graded["crossing_phase_ui"],
                                               leg_meta["ui_s"]),
                "power_mw": graded["analog_subtotal_mw"],
            }
            cards = {m["name"]: m for m in corner.get("measurements", [])}
            leg_edges[label] = {
                name: (cat, None if cat == "missing"
                       else measure_value(cards.get(f"{step_name}.{name}", {})))
                for name, cat in edges.items()}
        b, a = entry["before"], entry[labels[1]]
        if set(leg_edges["before"]) != set(leg_edges[labels[1]]):
            raise ValueError("before and after requests do not define the same E5 edges")
        for name in leg_edges["before"]:
            bc, bt = leg_edges["before"][name]
            ac, at = leg_edges[labels[1]][name]
            edge_transitions[(bc, ac)] += 1
            if bt is not None and at is not None:
                edge_deltas.append(((at - bt) / PS, name, cond))
        entry["height_delta_v"] = (None if b["eye_height_v"] is None
                                   or a["eye_height_v"] is None
                                   else a["eye_height_v"] - b["eye_height_v"])
        entry["width_delta_s"] = (None if b["eye_width_s"] is None
                                  or a["eye_width_s"] is None
                                  else a["eye_width_s"] - b["eye_width_s"])
        if entry["height_delta_v"] is not None:
            height_deltas.append((entry["height_delta_v"], cond))
        if entry["width_delta_s"] is not None:
            width_deltas.append((entry["width_delta_s"], cond))
        conditions.append(entry)

    new_edge_misses = sum(n for (bc, ac), n in edge_transitions.items()
                          if bc == "pass" and ac != "pass")
    recovered_edges = sum(n for (bc, ac), n in edge_transitions.items()
                          if ac == "pass" and bc != "pass")
    preexisting_edge_misses = sum(
        n for (bc, ac), n in edge_transitions.items()
        if bc in ("fast", "slow") and ac in ("fast", "slow"))
    became_unmeasurable = sum(n for (bc, ac), n in edge_transitions.items()
                              if ac == "missing" and bc != "missing")
    newly_measurable = sum(n for (bc, ac), n in edge_transitions.items()
                           if bc == "missing" and ac != "missing")

    def delta_stats(deltas):
        if not deltas:
            return None
        vals = sorted(d for d, *_ in deltas)
        n = len(vals)
        return {"count": n, "min": vals[0], "max": vals[-1],
                "median": vals[n // 2] if n % 2 else (vals[n // 2 - 1] + vals[n // 2]) / 2,
                "mean": sum(vals) / n}

    edge_delta_stats = delta_stats(edge_deltas)
    slower = sum(1 for d, _, _ in edge_deltas if d > 0)
    faster = sum(1 for d, _, _ in edge_deltas if d < 0)
    unchanged = sum(1 for d, _, _ in edge_deltas if d == 0)

    def extreme(deltas, pick):
        return pick(deltas, key=lambda d: d[0]) if deltas else None

    per_leg_summary = {}
    for label in labels:
        min_height, min_height_corner = min(
            per_leg[label]["height_values"], default=(None, None))
        min_width, min_width_corner = min(
            per_leg[label]["width_values"], default=(None, None))
        per_leg_summary[label] = {
            "E5_row": dict(per_leg[label]["E5_row"]),
            "E5_edges": {CAT_LABEL[c]: per_leg[label]["E5_edges"][c] for c in E5_CATS},
            "E9_height": dict(per_leg[label]["E9_height"]),
            "E9_width": dict(per_leg[label]["E9_width"]),
            "E9_row": dict(per_leg[label]["E9_row"]),
            "failed_steps": per_leg[label]["failed_steps"],
            "min_eye_height_v": min_height,
            "min_eye_height_corner": min_height_corner,
            "min_eye_width_s": min_width,
            "min_eye_width_corner": min_width_corner,
        }

    summary = {
        "bench": "sim/driver-tran", "rate": "1g", "simulated": True,
        "pairing": {
            "conditions": len(conditions),
            "legs": {
                "before": args.before_desc,
                labels[1]: args.after_desc,
            },
            "request_sha256": {
                "before": before_req_sha256,
                labels[1]: after_req_sha256,
            },
            "shared_request": before_req_sha256 == after_req_sha256,
            "sample_phase_s": {
                "before": before_meta["sample_phase_s"],
                labels[1]: meta["sample_phase_s"],
            },
        },
        "per_leg": per_leg_summary,
        "e5_edge_transitions": {
            f"{bc}->{ac}": n for (bc, ac), n in sorted(edge_transitions.items())},
        "e5_edge_summary": {
            "new_misses": new_edge_misses,
            "recovered": recovered_edges,
            "preexisting_misses": preexisting_edge_misses,
            "became_unmeasurable": became_unmeasurable,
            "newly_measurable": newly_measurable,
            "measured_in_both": len(edge_deltas),
            "slower_after": slower, "faster_after": faster,
            "unchanged": unchanged,
            "delta_ps": edge_delta_stats,
            "largest_slowdown_ps": extreme(edge_deltas, max),
            "largest_speedup_ps": extreme(edge_deltas, min),
        },
        "e9_deltas": {
            "height_v": delta_stats(height_deltas),
            "width_s": delta_stats(width_deltas),
            "worst_height_loss_v": extreme(height_deltas, min),
            "worst_width_loss_s": extreme(width_deltas, min),
            "largest_height_gain_v": extreme(height_deltas, max),
            "largest_width_gain_s": extreme(width_deltas, max),
        },
        "nominal_eye_centre_ps": {
            label: next((c[label]["eye_centre_ps"] for c in conditions
                         if c["condition"] == fmt_c(nominal_key)), None)
            for label in labels
        },
        "conditions": conditions,
    }

    with open(out_json, "w") as f:
        json.dump(summary, f, indent=1)
        f.write("\n")


if __name__ == "__main__":
    main()
