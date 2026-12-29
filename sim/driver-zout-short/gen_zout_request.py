#!/usr/bin/env python3
"""Render ``request.json``, the row E6 output-impedance bench request (issues #335, #372).

``driver_zout.spice`` is the DC bench with a 1 uA differential AC current
source across each instance's outputs, a second (control) instance of each
data state carrying 2 kohm in the AC analysis only, and a known 2 kohm
reference with no driver. The request moves the common mode across the V_OS
window by altering ``VVCMREF`` and, at each point, takes one AC reading at
1 MHz, its saved DC operating point and a short transient. Each AC reading is
reduced to the impedance behind the 100 ohm load (and the control resistor) on an
admittance basis. Two graded figures come out of the E6 reading: ``rout_*`` is
1/Re(Y_drv), the resistive part the row's load-error rationale is about, and
``zout_*`` is 1/|Y_drv| at 1 MHz, which also carries the output capacitance.

A reading is *qualified* when the solve is gradable and all four controls pass:

``gctl_*``    the admittance the control instance has over the reading
              instance, times 2 kohm (1 within ``GCTL_TOL``).
``dctl_*``    the control instance's recovered impedance over the reading
              (1 within ``DCTL_TOL``).
``ref_*``     the reduction applied to the known 2 kohm, over 2 kohm, minus 1
              (within ``REF_TOL``). It fails if the load is left in: the two
              controls above are differences in which the load cancels.
``settle_*``  maximum of |ΔV_OD| + |ΔV_OS| across a ``SETTLE_S``
              transient, relative to the saved AC operating point (at most
              ``SETTLE_TOL_V``). A DC solution that is not an equilibrium of
              the circuit moves; ``gctl``/``dctl``/``ref`` cannot see that,
              because both instances land on the same wrong point.

The control resistor is AC-only because a resistor in the DC circuit also
moves the driver's bias, and with it the admittance the control is meant to
hold constant (issue #372).

``--negctl DIR`` writes three deliberately broken variants of the bench, each
of which one control must reject.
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
CONTROL_STATES = tuple(f"{s}c" for s in STATES)
FREQ_HZ = "1meg"
I_AC_A = 1e-6
R_LOAD = 100.0
RCTL_TEST = 2000.0
# options.node_voltage_bounds applies to every unit-V card, but V_OD is a
# difference of two nodes and is negative in data state 0. Its own range is the
# widest difference two in-bounds nodes can have.
NODE_BOUNDS_V = {"min": -0.5, "max": 4.0}
VOD_SPAN_V = NODE_BOUNDS_V["max"] - NODE_BOUNDS_V["min"]
VOD_PLAUSIBLE_V = {"min": -VOD_SPAN_V, "max": VOD_SPAN_V}
Z_TARGET_OHM = 2000.0  # E6 target; the 1 kOhm fallback is tallied from the same values
# GCTL_TOL and DCTL_TOL are unchanged from issue #335.
GCTL_TOL = 0.01
DCTL_TOL = 0.05
# The reference is three linear elements; 0.1 % is far above solver noise and
# far below the 95 % error of leaving the load in.
REF_TOL = 0.001
# Keep the 5 mV settle limit (1.4 % of nominal V_OD) over the full trace.
SETTLE_S = 20e-6
SETTLE_STEP_S = 100e-9
SETTLE_TOL_V = 5e-3


def intermediate(name: str, expr: str, unit: str = "ohm") -> dict[str, Any]:
    return {"name": name, "expr": expr, "unit": unit, "intermediate": True}


def impedance_chain(step: str, state: str, g_ctl: float) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """The lets that reduce one AC reading to the impedance behind the load."""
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
            "comment": "DIAGNOSTIC OBSERVER, ungraded (no limits): |Z| the AC current source sees with the 100 Ω load (and a control instance's resistor) still across the outputs",
        },
        {
            "name": f"zim_{step}_{state}",
            "expr": f"{step}.zim{state}",
            "unit": "ohm",
            "comment": f"DIAGNOSTIC OBSERVER, ungraded (no limits): imaginary part of the loaded reading; its size against zmeas_{step}_{state} is the reactive share",
        },
    ]
    return step_cards, top


def control_card(name: str, expr: str, unit: str, low: float, high: float, comment: str) -> dict[str, Any]:
    return {"name": name, "expr": expr, "unit": unit, "limits": {"min": low, "max": high}, "spec_row": "E6 control", "comment": comment}


def build_request() -> dict[str, Any]:
    steps: list[dict[str, Any]] = []
    measurements: list[dict[str, Any]] = []
    for point, vcmref in VOS_POINTS:
        ac, tran = f"z_{point}", f"t_{point}"
        # keepopinfo creates an AC Operating Point plot immediately before the
        # AC plot. In ngspice "op" selects the most recent matching plot.
        cards: list[dict[str, Any]] = []
        for s in STATES:
            p, n = f"v(op.outp{s})", f"v(op.outn{s})"
            cards.extend([
                intermediate(f"vos{s}", f"({p}+{n})/2", "V"),
                intermediate(f"vod{s}", f"{p}-{n}", "V"),
            ])
            measurements.append(
                {
                    "name": f"vos_{point}_{s}",
                    "expr": f"{ac}.vos{s}",
                    "unit": "V",
                    "comment": f"DIAGNOSTIC OBSERVER, ungraded (no limits): V_OS at the AC operating point with VCMREF = {vcmref:g} V, state {s}",
                }
            )
            measurements.append(
                {
                    "name": f"vod_{point}_{s}",
                    "expr": f"{ac}.vod{s}",
                    "unit": "V",
                    "plausible_range": VOD_PLAUSIBLE_V,
                    "comment": f"DIAGNOSTIC OBSERVER, ungraded (no limits): V_OD at the AC operating point with VCMREF = {vcmref:g} V, state {s}",
                }
            )

        for s in (*STATES, *CONTROL_STATES, "ref"):
            step_cards, top = impedance_chain(ac, s, 1 / RCTL_TEST if s in CONTROL_STATES else 0.0)
            cards += step_cards
            if s != "ref":
                measurements += top
        steps.append(
            {
                "name": ac,
                "analysis": {"kind": "ac", "args": f"lin 1 {FREQ_HZ} {FREQ_HZ}"},
                "alter": {"VVCMREF": vcmref},
                "measurements": cards,
            }
        )
        steps.append(
            {
                "name": tran,
                "analysis": {"kind": "tran", "args": f"{SETTLE_STEP_S:g} {SETTLE_S:g}"},
                "alter": {"VVCMREF": vcmref},
                "measurements": [
                    intermediate(
                        f"drift{s}",
                        f"vecmax(abs(v(outp{s})-v(outn{s}) - {ac}.vod{s})"
                        f" + abs((v(outp{s})+v(outn{s}))/2 - {ac}.vos{s}))",
                        "V",
                    )
                    for s in STATES
                ],
            }
        )
        measurements.append(
            control_card(
                f"ref_{point}", f"{ac}.zref/{RCTL_TEST:g} - 1", "1", -REF_TOL, REF_TOL,
                "E6 control: the reduction applied to a known 2 kΩ behind the same 100 Ω load must return 2 kΩ",
            )
        )
        for s in STATES:
            c = f"{s}c"
            for name, what in (("rout", "r"), ("zout", "z")):
                text = (
                    f"resistive part 1/Re(Y_drv) of the driver's own differential output impedance with VCMREF = {vcmref:g} V, state {s}: the figure the row's load-error rationale (100 Ω against it) is about"
                    if name == "rout"
                    else f"magnitude 1/|Y_drv| of the driver's own differential output impedance at 1 MHz with VCMREF = {vcmref:g} V, state {s}, 100 Ω load removed on an admittance basis"
                )
                measurements.append(
                    {
                        "name": f"{name}_{point}_{s}",
                        "expr": f"{ac}.{what}{s}",
                        "unit": "ohm",
                        "limits": {"min": Z_TARGET_OHM},
                        "spec_row": "E6",
                        "comment": text,
                    }
                )
            measurements.append(
                {
                    "name": f"zctl_{point}_{s}",
                    "expr": f"{ac}.z{c}",
                    "unit": "ohm",
                    "comment": "DIAGNOSTIC OBSERVER, ungraded (no limits): driver impedance recovered on the control instance, 2 kΩ across the outputs; graded by dctl against the E6 reading",
                }
            )
            gx = f"({ac}.yre{c} + {1 / RCTL_TEST:g} - {ac}.yre{s})"
            gy = f"({ac}.yim{c} - {ac}.yim{s})"
            measurements.append(
                control_card(
                    f"gctl_{point}_{s}", f"sqrt({gx}*{gx} + {gy}*{gy})*{RCTL_TEST:g}", "1", 1 - GCTL_TOL, 1 + GCTL_TOL,
                    "E6 control: with the known 2 kΩ across the control instance's outputs the measured admittance is higher by |Y_added|, which times 2 kΩ must be 1 within +/-1 %",
                )
            )
            measurements.append(
                control_card(
                    f"dctl_{point}_{s}", f"{ac}.z{c}/{ac}.z{s} - 1", "1", -DCTL_TOL, DCTL_TOL,
                    "E6 control: removing the 2 kΩ as well recovers the E6 reading; the ratio must be 1 within +/-5 %",
                )
            )
            measurements.append(
                control_card(
                    f"settle_{point}_{s}", f"{tran}.drift{s}", "V", 0.0, SETTLE_TOL_V,
                    "E6 control: maximum |ΔV_OD| + |ΔV_OS| from the actual AC bias over the 20 µs transient",
                )
            )
    names = [m["name"] for m in measurements]
    if len(set(names)) != len(names):
        raise ValueError("duplicate top-level measurement names")
    defined = {f"{step['name']}.{c['name']}" for step in steps for c in step["measurements"]}
    dangling = [m["expr"] for m in measurements if not set(_refs(m["expr"])) <= defined]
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


def negative_controls() -> dict[str, tuple[str, dict[str, Any]]]:
    """Broken benches, each at the condition that exposes it: (deck, request)."""
    deck = (HERE / DECK).read_text(encoding="utf-8").replace("../../design", str(HERE.parents[1] / "design"))
    corner = {"process": ["sf"], "temperature_c": [-40], "supply_v": {"VVCCD": [1.98], "VVDDIO": [2.97]}}

    def variant(name: str, text: str) -> tuple[str, dict[str, Any]]:
        request = build_request()
        request.update(netlist=f"{name}.spice", corners=corner)
        return text, request

    def mutated(old: str, new: str) -> str:
        if old not in deck:
            raise ValueError(f"negative control: {old!r} is not in {DECK}")
        return deck.replace(old, new)

    def without_nodeset() -> str:
        kept, dropping = [], False
        for line in deck.splitlines(keepends=True):
            dropping = line.startswith(".nodeset") or (dropping and line.startswith("+"))
            if not dropping:
                kept.append(line)
        text = "".join(kept)
        if text == deck:
            raise ValueError(f"negative control: no .nodeset in {DECK}")
        return text

    out = {
        # The inserted resistor is 10 % off the value the reduction removes.
        "wrong-rctl": variant("wrong-rctl", mutated("ac=2000", "ac=2200")),
        # No initial guess for the DC solve, as in the bench of issue #335.
        "no-nodeset": variant("no-nodeset", without_nodeset()),
        "load-kept": variant("load-kept", deck),
    }
    # Reproduce the reviewed sequence at the low reference: the standalone OP
    # and the subsequent AC solve can reach different biases on this deck.
    out["no-nodeset"][1]["analysis_steps"].insert(0, {
        "name": "standalone",
        "analysis": {"kind": "op", "args": ""},
        "alter": {"VVCMREF": VOS_POINTS[0][1]},
        "measurements": [{"name": "vod1", "expr": "v(outp1)-v(outn1)", "unit": "V"}],
    })
    # The reduction forgets to remove the load.
    for step in out["load-kept"][1]["analysis_steps"]:
        for card in step["measurements"]:
            card["expr"] = card["expr"].replace(f" - {1 / R_LOAD:g} - ", " - ")
    return out


def _refs(expr: str) -> list[str]:
    import re

    return re.findall(r"\b[a-z]+_[a-z0-9]+\.[a-z0-9]+\b", expr)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--check", action="store_true", help="fail if the committed request differs")
    parser.add_argument("--negctl", type=Path, metavar="DIR", help="write the negative-control decks and requests to DIR")
    args = parser.parse_args(argv)
    try:
        rendered = json.dumps(build_request(), indent=2) + "\n"
    except ValueError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    if args.negctl:
        args.negctl.mkdir(parents=True, exist_ok=True)
        for name, (deck, request) in negative_controls().items():
            (args.negctl / f"{name}.spice").write_text(deck, encoding="utf-8")
            (args.negctl / f"{name}.json").write_text(json.dumps(request, indent=2) + "\n", encoding="utf-8")
        return 0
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
