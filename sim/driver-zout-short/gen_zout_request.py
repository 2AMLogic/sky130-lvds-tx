#!/usr/bin/env python3
"""Render ``request.json``, the row E6 output-impedance bench request (issue #335).

``driver_zout.spice`` is the DC bench with a 1 uA differential AC current
source and a control resistor across each instance's outputs. The request
moves the common mode across the V_OS window by altering ``VVCMREF`` and, at
each point, takes two AC readings at 1 MHz: one with the control resistor open
(the E6 reading) and one with 2 kohm across the outputs (the control). Both
are reduced to the driver's own impedance by removing the 100 ohm load and the
control resistor on an admittance basis. The control is graded two ways:
``gctl_*`` is the admittance the 2 kohm adds, read from the two loaded
measurements, times 2 kohm (1 within ``GCTL_TOL``); ``dctl_*`` is the
recovered impedance over the reading (1 within ``DCTL_TOL``).

The 2 kohm control sits directly across the outputs, so it also loads the DC
operating point (100 ohm in parallel with 2 kohm): the driver's devices sit at
a different V_DS and their own impedance legitimately moves about 1 % between
the two readings (measured, ``tt``/27 C/1.80 V/3.30 V: 1.0-1.3 %). The control
is therefore graded at the admittance level, where the two loaded readings
differ by exactly the inserted resistor, and the recovered impedance is held
only to ``DCTL_TOL``. Two graded figures come out of the E6 reading:
``rout_*`` is 1/Re(Y_drv), the resistive part the row's load-error rationale
is about, and ``zout_*`` is 1/|Y_drv| at 1 MHz, which also carries the output
capacitance.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent

DECK = "driver_zout.spice"
REQUEST = "request.json"

G75_CORNERS = {
    "process": ["tt", "ff", "ss", "sf", "fs"],
    "temperature_c": [-40, 27, 125],
    "supply_v": {
        "VVCCD": [1.62, 1.8, 1.98, 1.62, 1.98],
        "VVDDIO": [2.97, 3.3, 3.63, 3.63, 2.97],
    },
}

# Spec row E2 window edges and centre (V); the CMFB target is altered to each.
VOS_POINTS = (("lo", 1.125), ("mid", 1.25), ("hi", 1.375))
STATES = (1, 0)
FREQ_HZ = "1meg"
I_AC_A = 1e-6
R_LOAD = 100.0
RCTL_OPEN = 1e12
RCTL_TEST = 2000.0
# options.node_voltage_bounds applies to every unit-V card, but V_OD is a
# difference of two nodes and is negative in data state 0. Its own range is the
# widest difference two in-bounds nodes can have.
NODE_BOUNDS_V = {"min": -0.5, "max": 4.0}
VOD_SPAN_V = NODE_BOUNDS_V["max"] - NODE_BOUNDS_V["min"]
VOD_PLAUSIBLE_V = {"min": -VOD_SPAN_V, "max": VOD_SPAN_V}
Z_TARGET_OHM = 2000.0  # E6 target; the 1 kOhm fallback is tallied from the same values
# The control is graded at the admittance level (|Y_added| x 2 kohm = 1 within
# +/-1 %), where the two readings' difference is well conditioned, and the
# recovered driver impedance is graded to +/-5 %: that ratio is a small
# difference of large admittances (the driver's ~2e-4 S against the load's
# 1e-2 S), so the AC solve's own reproducibility -- measured at 1e-4 relative
# of the loaded reading on this deck -- is amplified about fiftyfold in it.
GCTL_TOL = 0.01
DCTL_TOL = 0.05


def intermediate(name: str, expr: str, unit: str = "ohm") -> dict[str, Any]:
    return {"name": name, "expr": expr, "unit": unit, "intermediate": True}


def impedance_chain(step: str, state: int, g_ctl: float) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """The lets that reduce one AC reading to the driver's own impedance."""
    p, n = f"outp{state}", f"outn{state}"
    step_cards = [
        intermediate(f"zre{state}", f"real(v({p})-v({n}))/{I_AC_A:g}"),
        intermediate(f"zim{state}", f"imag(v({p})-v({n}))/{I_AC_A:g}"),
        intermediate(f"yre{state}", f"zre{state}/(zre{state}*zre{state} + zim{state}*zim{state}) - {1 / R_LOAD:g} - {g_ctl:g}", "S"),
        intermediate(f"yim{state}", f"-zim{state}/(zre{state}*zre{state} + zim{state}*zim{state})", "S"),
        intermediate(f"z{state}", f"1/sqrt(yre{state}*yre{state} + yim{state}*yim{state})"),
        intermediate(f"r{state}", f"1/yre{state}"),
    ]
    top = [
        {
            "name": f"zmeas_{step}_{state}",
            "expr": f"sqrt({step}.zre{state}*{step}.zre{state} + {step}.zim{state}*{step}.zim{state})",
            "unit": "ohm",
            "comment": f"DIAGNOSTIC OBSERVER, ungraded (no limits): |Z| the AC current source sees with the 100 Ω load (and this step's control resistor) still across the outputs",
        },
        {
            "name": f"zim_{step}_{state}",
            "expr": f"{step}.zim{state}",
            "unit": "ohm",
            "comment": f"DIAGNOSTIC OBSERVER, ungraded (no limits): imaginary part of the loaded reading; its size against zmeas_{step}_{state} is the reactive share",
        },
    ]
    return step_cards, top


def build_request() -> dict[str, Any]:
    steps: list[dict[str, Any]] = []
    measurements: list[dict[str, Any]] = []
    for point, vcmref in VOS_POINTS:
        op = f"op_{point}"
        steps.append(
            {
                "name": op,
                "analysis": {"kind": "op", "args": ""},
                "alter": {"VVCMREF": vcmref},
                "measurements": [intermediate(f"vos{s}", f"(v(outp{s})+v(outn{s}))/2", "V") for s in STATES]
                + [intermediate(f"vod{s}", f"v(outp{s})-v(outn{s})", "V") for s in STATES],
            }
        )
        for s in STATES:
            measurements.append(
                {
                    "name": f"vos_{point}_{s}",
                    "expr": f"{op}.vos{s}",
                    "unit": "V",
                    "comment": f"DIAGNOSTIC OBSERVER, ungraded (no limits): V_OS the loop settles at with VCMREF = {vcmref:g} V, state {s}",
                }
            )
            measurements.append(
                {
                    "name": f"vod_{point}_{s}",
                    "expr": f"{op}.vod{s}",
                    "unit": "V",
                    "plausible_range": VOD_PLAUSIBLE_V,
                    "comment": f"DIAGNOSTIC OBSERVER, ungraded (no limits): V_OD with VCMREF = {vcmref:g} V, state {s}",
                }
            )
        for step, rctl in ((f"z_{point}", RCTL_OPEN), (f"zc_{point}", RCTL_TEST)):
            cards: list[dict[str, Any]] = []
            for s in STATES:
                step_cards, top = impedance_chain(step, s, 1 / rctl)
                cards += step_cards
                measurements += top
            steps.append(
                {
                    "name": step,
                    "analysis": {"kind": "ac", "args": f"lin 1 {FREQ_HZ} {FREQ_HZ}"},
                    "alter": {"VVCMREF": vcmref, "RCTL1": rctl, "RCTL0": rctl},
                    "measurements": cards,
                }
            )
            for s in STATES:
                if rctl == RCTL_OPEN:
                    measurements.append(
                        {
                            "name": f"rout_{point}_{s}",
                            "expr": f"{step}.r{s}",
                            "unit": "ohm",
                            "limits": {"min": Z_TARGET_OHM},
                            "spec_row": "E6",
                            "comment": f"resistive part 1/Re(Y_drv) of the driver's own differential output impedance with VCMREF = {vcmref:g} V, state {s}: the figure the row's load-error rationale (100 Ω against it) is about",
                        }
                    )
                    measurements.append(
                        {
                            "name": f"zout_{point}_{s}",
                            "expr": f"{step}.z{s}",
                            "unit": "ohm",
                            "limits": {"min": Z_TARGET_OHM},
                            "spec_row": "E6",
                            "comment": f"magnitude 1/|Y_drv| of the driver's own differential output impedance at 1 MHz with VCMREF = {vcmref:g} V, state {s}, 100 Ω load removed on an admittance basis",
                        }
                    )
                else:
                    measurements.append(
                        {
                            "name": f"zctl_{point}_{s}",
                            "expr": f"{step}.z{s}",
                            "unit": "ohm",
                            "comment": "DIAGNOSTIC OBSERVER, ungraded (no limits): driver impedance recovered with the 2 kΩ control resistor across the outputs; graded by dctl against the E6 reading",
                        }
                    )
                    gx = f"({step}.yre{s} + {1 / RCTL_TEST:g} - z_{point}.yre{s} - {1 / RCTL_OPEN:g})"
                    gy = f"({step}.yim{s} - z_{point}.yim{s})"
                    measurements.append(
                        {
                            "name": f"gctl_{point}_{s}",
                            "expr": f"sqrt({gx}*{gx} + {gy}*{gy})*{RCTL_TEST:g}",
                            "unit": "1",
                            "limits": {"min": 1 - GCTL_TOL, "max": 1 + GCTL_TOL},
                            "spec_row": "E6 control",
                            "comment": "E6 control: with the known 2 kΩ resistor inserted across the outputs the measured admittance rises by |Y_added|, which times 2 kΩ must be 1 within +/-1 % -- the reading drops by the calculated amount",
                        }
                    )
                    measurements.append(
                        {
                            "name": f"dctl_{point}_{s}",
                            "expr": f"{step}.z{s}/z_{point}.z{s} - 1",
                            "unit": "1",
                            "limits": {"min": -DCTL_TOL, "max": DCTL_TOL},
                            "spec_row": "E6 control",
                            "comment": "E6 control: removing the 2 kΩ as well recovers the E6 reading; the ratio must be 1 within +/-5 %, a band set by the AC solve's reproducibility as amplified in this small difference",
                        }
                    )
    names = [m["name"] for m in measurements]
    if len(set(names)) != len(names):
        raise ValueError("duplicate top-level measurement names")
    defined = {c["name"] for step in steps for c in step["measurements"]}
    dangling = [m["expr"] for m in measurements if not all(tok.split(".")[1] in defined for tok in _refs(m["expr"]))]
    if dangling:
        raise ValueError(f"top-level cards read undefined step results: {dangling[:3]}")
    return {
        "netlist": DECK,
        "models": {"pdk": "sky130A", "lib": "libs.tech/ngspice/sky130.lib.spice"},
        "corners": G75_CORNERS,
        "analysis_steps": steps,
        "measurements": measurements,
        "options": {
            "stage_model_inputs": True,
            "ngspice_init": ["set wnflag=1", "set num_threads=1"],
            "node_voltage_bounds": NODE_BOUNDS_V,
        },
        "batch": {"capacity_wait_s": 600},
    }


def _refs(expr: str) -> list[str]:
    import re

    return re.findall(r"\b[a-z]+_[a-z0-9]+\.[a-z0-9]+\b", expr)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--check", action="store_true", help="fail if the committed request differs")
    args = parser.parse_args(argv)
    try:
        rendered = json.dumps(build_request(), indent=2) + "\n"
    except ValueError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    out = HERE / REQUEST
    if args.check:
        if not out.is_file() or out.read_text(encoding="utf-8") != rendered:
            print(f"error: {REQUEST} is out of date; regenerate with: python3 {Path(__file__).name}", file=sys.stderr)
            return 1
        return 0
    out.write_text(rendered, encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
