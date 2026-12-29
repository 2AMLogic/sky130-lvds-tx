"""Per-unit pad-current grades from one or two `klt sim` reports, as markdown.

A unit's P4 grade is read from its four pad-current extrema alone, so a unit
that misses only a P4a or P4b row is told apart from one that misses the
pad-current limit. An inconclusive unit keeps its values for comparison and is
never counted as a pass. With two reports the rows are joined on `corner_id`
and each unit carries base and candidate beside each other.
"""

import argparse
import gzip
import json
import sys

PAD_CURRENTS = ("ipadp_max", "ipadp_min", "ipadn_max", "ipadn_min")
ORDER = ("tt", "sf", "ff", "ss", "fs")


def load(path):
    opener = gzip.open if path.endswith(".gz") else open
    with opener(path, "rt", encoding="utf-8") as handle:
        return json.load(handle)


def warned(corner, field):
    """The diagnostics that make a unit untrusted: not the recovery notes klt logs on success."""
    return (
        d[field]
        for d in corner["diagnostics"]
        if d["code"] not in ("inconclusive", "dc_homotopy_recovery")
    )


def grade(corners):
    """One dict per unit: its P4 grade, peak |i_pad| in uA and what else failed."""
    rows = []
    for corner in corners:
        measured = {m["name"]: m for m in corner["measurements"]}
        pads = {name: measured[name] for name in PAD_CURRENTS if name in measured}
        peak = max(abs(m["value"]) for m in pads.values()) if pads else float("nan")
        tied = {
            "P" if name.startswith("ipadp") else "N"
            for name, m in pads.items()
            if abs(abs(m["value"]) - peak) <= 1e-9 * max(peak, 1e-30)
        }
        if not pads:
            p4 = "unmeasured"
        else:
            p4 = "pass" if all(m["status"] == "pass" for m in pads.values()) else "fail"
        rows.append(
            {
                "corner_id": corner["corner_id"],
                "process": corner.get("process"),
                "temperature_c": corner.get("temperature_c"),
                "status": corner["status"],
                "p4": p4,
                "peak_ua": peak * 1e6,
                "pad": "/".join(p for p in ("P", "N") if p in tied) or "-",
                "high_pad_max_ua": pads["ipadp_max"]["value"] * 1e6 if "ipadp_max" in pads else float("nan"),
                "low_pad_min_ua": pads["ipadn_min"]["value"] * 1e6 if "ipadn_min" in pads else float("nan"),
                "pad_rows_failing": sorted(n for n, m in pads.items() if m["status"] == "fail"),
                "other_rows_failing": sorted(
                    m["name"] for m in corner["measurements"] if m["status"] == "fail" and m["name"] not in PAD_CURRENTS
                ),
                "diagnostics": sorted(set(warned(corner, "code"))),
                "messages": sorted(set(warned(corner, "message"))),
                "runtime_s": corner.get("runtime_s"),
            }
        )
    rows.sort(key=lambda r: (ORDER.index(r["process"]) if r["process"] in ORDER else 9, r["temperature_c"] or 0))
    return rows


def tally(rows, p4=False):
    counts = {"pass": 0, "fail": 0, "inconclusive": 0}
    for row in rows:
        if p4 and row["status"] != "inconclusive":
            counts["pass" if row["p4"] == "pass" else "fail"] += 1
        else:
            counts[row["status"]] = counts.get(row["status"], 0) + 1
    return "{pass} pass, {fail} fail, {inconclusive} inconclusive".format(**counts)


def unit(cell):
    return "INC" if cell["status"] == "inconclusive" else cell["status"].upper()


def p4(cell):
    """The four-pad-current reading; on an inconclusive unit it is untrusted."""
    return f"untrusted: {cell['p4']}" if cell["status"] == "inconclusive" else cell["p4"]


def other_rows(cell):
    failing = cell["other_rows_failing"]
    text = ", ".join(failing[:6]) + (" …" if len(failing) > 6 else "")
    if not failing and cell["status"] == "inconclusive":
        return "none (unconverged)"
    return text or "none"


def markdown(base, cand):
    out = []
    by_id = {r["corner_id"]: r for r in cand}
    if cand:
        out.append(
            "| Process / °C | Base | Base peak \\|i_pad\\| (µA) | Candidate | Candidate peak \\|i_pad\\| (µA) | Pad | "
            "Candidate high pad max / low pad min (µA) | Candidate rows failing besides the four pad currents |"
        )
        out.append("|---|---|---:|---|---:|---|---:|---|")
        for b in base:
            c = by_id.get(b["corner_id"])
            if c is None:
                out.append(f"| {b['process']} / {b['temperature_c']} | {unit(b)} | {b['peak_ua']:.3f} | not run | | | | |")
                continue
            out.append(
                f"| {c['process']} / {c['temperature_c']} | {unit(b)} | {b['peak_ua']:.3f} | {unit(c)} | {c['peak_ua']:.3f} | "
                f"{c['pad']} | {c['high_pad_max_ua']:.3f} / {c['low_pad_min_ua']:.3f} | {other_rows(c)} |"
            )
    else:
        out.append(
            "| Process / °C | Grade | P4 (four pad currents) | Peak \\|i_pad\\| (µA) | Pad | High pad max / low pad min (µA) | "
            "Rows failing besides the four pad currents | Diagnostics | Runtime (s) |"
        )
        out.append("|---|---|---|---:|---|---:|---|---|---:|")
        for r in base:
            out.append(
                f"| {r['process']} / {r['temperature_c']} | {unit(r)} | {p4(r)} | {r['peak_ua']:.3f} | {r['pad']} | "
                f"{r['high_pad_max_ua']:.3f} / {r['low_pad_min_ua']:.3f} | {other_rows(r)} | "
                f"{'; '.join(r['messages']) or '—'} | {r['runtime_s'] or 0:.0f} |"
            )
    out.append("")
    out.append(f"Base: {tally(base)}." + (f" Candidate: {tally(cand)}." if cand else ""))
    return "\n".join(out)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("base", help="the base report (json or json.gz)")
    parser.add_argument("candidate", nargs="?", help="the candidate report, to join per unit")
    parser.add_argument("--json", action="store_true", help="print the per-unit rows as JSON")
    args = parser.parse_args()
    base = grade(load(args.base)["corners"])
    cand = grade(load(args.candidate)["corners"]) if args.candidate else []
    if args.json:
        json.dump({"base": base, "candidate": cand}, sys.stdout, indent=1)
        print()
    else:
        print(markdown(base, cand))


if __name__ == "__main__":
    main()
