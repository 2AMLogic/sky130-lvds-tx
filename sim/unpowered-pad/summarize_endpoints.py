"""Write the endpoint current balance to stdout from a production and a trace report."""

import argparse
import csv
import gzip
import json
import sys
from pathlib import Path

SLICES = ("main", "e0", "e1a", "e1b")
GROUPS = ("msp", "msn", "mwv", "mwp", "mbt", "mgt2", "mqt")
# The largest printed pad currents have a resolution of 1 nA.
TOLERANCE_A = 1e-9


def read(path):
    opener = gzip.open if path.suffix == ".gz" else open
    with opener(path, "rt") as stream:
        return json.load(stream)


def samples(measured, pad, endpoint):
    side, resistor = {"P": ("a", "xrs1"), "N": ("b", "xrs2")}[pad]

    def get(name):
        return measured[f"t_{name}_{endpoint}"]

    branches = [get(resistor)]
    for group in GROUPS:
        branches.append(sum(get(f"{sl}_{group}{side}") for sl in SLICES))
    branches.extend([get(pad.lower() + "_d1"), get(pad.lower() + "_mesd")])
    current = get("i" + pad.lower())
    total = sum(branches)
    rails = [get("i" + rail) for rail in ("vccd", "vddio", "vssio")]
    return [current, total, current - total, *branches, *rails]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("sweep", choices=("a", "b"))
    parser.add_argument("production", type=Path)
    parser.add_argument("trace", type=Path)
    args = parser.parse_args()
    production, trace = read(args.production), read(args.trace)
    dut_hashes = set()
    for report, kind in ((production, "sweep"), (trace, "trace")):
        closure = {
            r["path"]: r["sha256"] for r in report["environment"]["netlist_closure"]
        }
        bench = f"sim/unpowered-pad/tb_{kind}_{args.sweep}.spice"
        if bench not in closure:
            raise ValueError(f"{bench} missing from report")
        dut_hashes.add(closure["design/lvds_tx_analog.spice"])
    if len(dut_hashes) != 1:
        raise ValueError("trace and production DUT hashes differ")

    units = {c["corner_id"]: c for c in production["corners"]}
    if units.keys() != {c["corner_id"] for c in trace["corners"]}:
        raise ValueError("trace and production corner sets differ")
    points = (
        [("hi", "2.400", "2.400")]
        if args.sweep == "a"
        else [
            ("lo", "0.900", "1.600"),
            ("hi", "1.600", "0.900"),
        ]
    )
    out = csv.writer(sys.stdout, lineterminator="\n")
    out.writerow(
        [
            "process",
            "temperature_C",
            "PADP_V",
            "PADN_V",
            "pad",
            "production_status",
            "trace_status",
            "pad_uA",
            "sum_uA",
            "pad_minus_sum_uA",
            "XRS_uA",
            *(group.upper() + "_uA" for group in GROUPS),
            "XD1_uA",
            "XMESD_uA",
            "VCCD_uA",
            "VDDIO_uA",
            "VSSIO_uA",
        ]
    )
    for corner in trace["corners"]:
        cid = corner["corner_id"]
        original = units[cid]
        measured = {entry["name"]: entry["value"] for entry in corner["measurements"]}
        production_values = {
            entry["name"]: entry["value"] for entry in original["measurements"]
        }
        statuses = [original["status"], corner["status"]]
        if "error" in statuses:
            raise ValueError(f"{cid} contains a simulation error")
        if "inconclusive" not in statuses:
            for pad in ("p", "n"):
                for extreme in ("min", "max"):
                    delta = (
                        measured[f"t_i{pad}_{extreme}"]
                        - production_values[f"ipad{pad}_{extreme}"]
                    )
                    if abs(delta) > TOLERANCE_A:
                        raise ValueError(
                            f"{cid} pad {pad} {extreme} differs by {delta:g} A"
                        )
        for endpoint, padp, padn in points:
            for pad in ("P", "N"):
                values = samples(measured, pad, endpoint)
                if abs(values[2]) > TOLERANCE_A:
                    raise ValueError(
                        f"{cid} pad {pad} at {padp}/{padn} V has residual {values[2]:g} A"
                    )
                out.writerow(
                    [
                        corner["process"],
                        corner["temperature_c"],
                        padp,
                        padn,
                        pad,
                        *statuses,
                        *(f"{value * 1e6:.6g}" for value in values),
                    ]
                )


if __name__ == "__main__":
    main()
