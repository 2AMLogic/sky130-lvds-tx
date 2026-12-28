#!/usr/bin/env python3
"""Write the driver start-up request for issue #340 from the sequence table.

Usage: gen_startup.py [--check] [REQUEST]

Every sequence is one row of `corners.params` in `diag/request-startup.json`,
run by `klt sim` as one unit at ss / -40 C / VCCD 1.62 V / VDDIO 2.97 V on
`sim/driver-dc/startup.spice`. The rows cross:

  ramp duration tr   100 us, 1 ms, 10 ms
  supply order      together, VDDIO first, VCCD first (the second rail starts
                    when the first has finished)
  enable            EN tracks VCCD (as the production DC bench ties it), or EN
                    steps to VCCD one ramp after both rails are up
  references        VCMREF and IREF off for the initial solve, then stepped
                    on just after t = 0 or just after both rails are up

The parameters are times in seconds (`tr`, `t_io`, `t_cd`, `t_en`, `t_ref`),
zipped by index; `label()` maps a corner's parameters back to the row's name.
`--check` verifies the committed request is what this script writes.

The request sets `method=gear` through `options.ngspice_options`. With
ngspice's default trapezoidal rule and the 20 us maximum step, the settled
circuit carries an alternation that flips at every step, which is the rule's
own ringing and not the circuit: the gear run of the same sequence is flat and
lands on the DC operating point. Its size depends on the row and window. On
together / 1 ms, EN tracking VCCD, references at t = 0, V_OS reads about 6 mV
peak-to-peak near 3 ms (over the 5 mV `settled` limit) but 0.82 mV over the
graded 60-100 ms; see the record for the replayed rows.
"""

import argparse
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
REQUEST = HERE / "request-startup.json"
NETLIST = "../startup.spice"
CORNER = {"process": ["ss"], "temperature_c": [-40], "supply_v": {"VVCCD": [1.62], "VVDDIO": [2.97]}}
RAMP_TIMES = {"100us": 100e-6, "1ms": 1e-3, "10ms": 10e-3}
ORDERS = {"together": (0, 0), "vddio-first": (0, 1), "vccd-first": (1, 0)}
ENABLES = {"tracks-vccd": 0, "after-both-rails": 1}
REFERENCES = {"at-t0": 0, "after-both-rails": 1}
PARAM_NAMES = ("tr", "t_io", "t_cd", "t_en", "t_ref")
TSTOP = "100m"
WINDOW = ("60m", "100m")
SETTLED_LIMIT_V = 0.005
GRADED = [
    ("v_od_1", "vod1", {"min": 0.247, "max": 0.454}, "spec row E1",
     "differential output voltage, data state 1, at the end of the sequence"),
    ("v_od_0", "vod0", {"min": 0.247, "max": 0.454}, "spec row E1",
     "differential output voltage, data state 0, at the end of the sequence"),
    ("v_os_1", "vos1", {"min": 1.125, "max": 1.375}, "spec row E2",
     "output common mode, data state 1, against the TIA/EIA-644 window"),
    ("v_os_0", "vos0", {"min": 1.125, "max": 1.375}, "spec row E2",
     "output common mode, data state 0, against the TIA/EIA-644 window"),
    ("v_os_reg_1", "vos1", {"min": 1.175, "max": 1.325}, "spec row E2",
     "same quantity as v_os_1, graded against the 1.25 V +/- 75 mV regulation band (D2's DC half)"),
    ("v_os_reg_0", "vos0", {"min": 1.175, "max": 1.325}, "spec row E2",
     "same quantity as v_os_0, graded against the 1.25 V +/- 75 mV regulation band (D2's DC half)"),
]
END_OBSERVERS = {
    "i_vddio": ("i(vam_io)", "A", "total current drawn from VDDIO by both instances, at the end of the sequence"),
    "i_vccd": ("i(vam_cd)", "A", "total current drawn from VCCD by both instances, at the end of the sequence"),
    "vcmfb": ("v(xdrv1.vcmfb)", "V", "CMFB error-amplifier output, instance 1"),
    "ngm": ("v(xdrv1.ngm)", "V", "sink gate, instance 1"),
    "top": ("v(xdrv1.xsl_main.top)", "V", "main-slice tail-source drain, instance 1"),
    "xmpw": ("v(xdrv1.xsl_main.xmpw)", "V", "main-slice floating well on the XMPS bulk, instance 1"),
}
SPREAD = {
    "v_od_1": "v(vod1)",
    "v_os_1": "v(vos1)",
    "v_od_0": "v(vod0)",
    "v_os_0": "v(vos0)",
    "xmpw": "v(xdrv1.xsl_main.xmpw)",
    "vcmfb": "v(xdrv1.vcmfb)",
}
EXCURSIONS = {
    "v_od_1": "v(vod1)",
    "v_os_1": "v(vos1)",
    "i_vddio": "i(vam_io)",
}


def sequences():
    """Every (name, {parameter: seconds}) row, in request order."""
    rows = []
    for ramp_name, tr in RAMP_TIMES.items():
        for order, (io_late, cd_late) in ORDERS.items():
            both_done = tr if order == "together" else 2 * tr
            for enable, late_en in ENABLES.items():
                for reference, late_ref in REFERENCES.items():
                    rows.append((
                        f"{order}/{ramp_name}/en-{enable}/refs-{reference}",
                        {
                            "tr": tr,
                            "t_io": tr * io_late,
                            "t_cd": tr * cd_late,
                            "t_en": both_done + tr if late_en else -1,
                            "t_ref": both_done if late_ref else 0,
                        },
                    ))
    return rows


def label(params):
    """The row name for a corner's `params` map (values as klt echoes them)."""
    values = {name: float(params[name]) for name in PARAM_NAMES}
    tr = values["tr"]
    order = next(name for name, (io_late, cd_late) in ORDERS.items()
                 if values["t_io"] == tr * io_late and values["t_cd"] == tr * cd_late)
    both_done = tr if order == "together" else 2 * tr
    enable = "after-both-rails" if values["t_en"] == both_done + tr else "tracks-vccd"
    reference = "after-both-rails" if values["t_ref"] == both_done else "at-t0"
    ramp_name = next(name for name, ramp in RAMP_TIMES.items() if ramp == tr)
    return f"{order}/{ramp_name}/en-{enable}/refs-{reference}"


def measurements():
    """The request's measurement list: graded rows, observers, settling, excursions."""
    items = []
    for name, node, limits, row, comment in GRADED:
        items.append({"name": name, "spice": f".meas tran {name} FIND v({node}) AT={TSTOP}",
                      "unit": "V", "limits": limits, "spec_row": row, "comment": comment})
    for name, (operand, unit, comment) in END_OBSERVERS.items():
        items.append({"name": name, "spice": f".meas tran {name} FIND {operand} AT={TSTOP}",
                      "unit": unit, "comment": f"DIAGNOSTIC OBSERVER, ungraded (no limits): {comment}"})
    for name, operand in SPREAD.items():
        items.append({"name": f"{name}_pp", "spice": f".meas tran {name}_pp PP {operand} FROM={WINDOW[0]} TO={WINDOW[1]}",
                      "unit": "V", "comment": f"DIAGNOSTIC OBSERVER, ungraded (no limits): peak-to-peak of {name} over the last 40 ms"})
    terms = [f"{name}_pp" for name in SPREAD]
    expression = terms[0]
    for term in terms[1:]:
        expression = f"max({expression}, {term})"
    items.append({"name": "settled", "spice": f".meas tran settled param='{expression}'",
                  "unit": "V", "limits": {"max": SETTLED_LIMIT_V},
                  "comment": "settling: the largest peak-to-peak of V_OD, V_OS (both states), the floating well XMPW and VCMFB over the last 40 ms, graded at <= 5 mV"})
    for name, operand in EXCURSIONS.items():
        items.append({"name": f"{name}_max", "spice": f".meas tran {name}_max MAX {operand} FROM=0 TO={TSTOP}",
                      "unit": "A" if name.startswith("i_") else "V",
                      "comment": f"DIAGNOSTIC OBSERVER, ungraded (no limits): largest {name} during the whole sequence"})
    return items


def request():
    rows = sequences()
    params = {name: [row[name] for _, row in rows] for name in PARAM_NAMES}
    return {
        "netlist": NETLIST,
        "models": {"pdk": "sky130A", "lib": "libs.tech/ngspice/sky130.lib.spice"},
        "corners": {**CORNER, "params": params},
        "analysis": {"kind": "tran", "args": f"10u {TSTOP} 0 20u"},
        "measurements": measurements(),
        "options": {
            "stage_model_inputs": True,
            "ngspice_init": ["set wnflag=1", "set num_threads=1"],
            "ngspice_options": {"method": "gear"},
            "node_voltage_bounds": {"min": -0.5, "max": 4.0},
            "timeout_s": 300,
            "fail_on_diagnostic": ["nonconvergence", "singular_matrix"],
        },
        "remote": {"hosts": 4},
        "batch": {"capacity_wait_s": 600},
    }


def request_text():
    return json.dumps(request(), indent=1) + "\n"


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--check", action="store_true",
                        help="verify the committed request instead of writing it")
    parser.add_argument("request", nargs="?", type=Path, default=REQUEST)
    args = parser.parse_args(argv)
    text = request_text()
    if args.check:
        if args.request.read_text() != text:
            print(f"{args.request} is stale: run {Path(__file__).name}", file=sys.stderr)
            return 1
        return 0
    args.request.write_text(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
