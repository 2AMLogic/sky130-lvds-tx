#!/usr/bin/env python3
"""Render the row E7 negative control (issue #335): the short-circuit bench on a
scratch copy of the driver whose current source is eight times too wide.

``gen_short_bench.py`` resolves the stress cards from
``design/driver/driver.spice``; this script writes ``driver_xmps8.spice``, a
copy of that netlist in which the ``XMPS`` card's multiplier is scaled by
``XMPS_SCALE``, and ``driver_short_negctl.spice``, the E7 deck including that
copy instead of the design netlist. ``request-negctl.json`` is the E7 request
at the nominal condition only. The source then delivers about eight times the
tail current into a ground short, and the graded ``i_*`` cards must fail: a
bench that still passes them is not grading the short-circuit current.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
BENCH = HERE.parent
REPO_ROOT = BENCH.parents[1]

XMPS_SCALE = 8
DRIVER = REPO_ROOT / "design/driver/driver.spice"
SCRATCH = HERE / "driver_xmps8.spice"
DECK = HERE / "driver_short_negctl.spice"
REQUEST = HERE / "request-negctl.json"


def scaled_driver(text: str) -> str:
    """The design netlist with the ``XMPS`` card's multiplier scaled up.

    The scale goes into ``mult``/``m`` rather than ``W``: a 992 um device
    falls outside the PDK model's width bins ("could not find a valid
    modelname", measured), and the multiplied device delivers the same
    current.
    """
    lines = []
    hits = 0
    in_xmps = False
    for line in text.splitlines():
        if re.match(r"\s*XMPS\b", line):
            in_xmps = True
        elif not line.startswith("+"):
            in_xmps = False
        if in_xmps:
            new, n = re.subn(
                r"\bmult=\{SCALE\} m=\{SCALE\}",
                f"mult={{{XMPS_SCALE}*SCALE}} m={{{XMPS_SCALE}*SCALE}}",
                line,
            )
            if n == 1:
                hits += 1
                line = new
        lines.append(line)
    if hits != 1:
        raise ValueError(f"expected exactly one XMPS card in {DRIVER}, found {hits}")
    return "\n".join(lines) + "\n"


def negctl_deck(deck_text: str) -> str:
    needle = ".include ../../design/driver/driver.spice"
    if deck_text.count(needle) != 1:
        raise ValueError("E7 deck does not include design/driver/driver.spice exactly once")
    return (
        "* NEGATIVE CONTROL for the row E7 bench: driver_short.spice with the design\n"
        "* driver replaced by ./driver_xmps8.spice (XMPS eight times too wide).\n"
        + deck_text.replace(needle, ".include ./driver_xmps8.spice").replace(
            ".include ../../design/pad_cell/pad_cell.spice",
            ".include ../../../design/pad_cell/pad_cell.spice",
        )
    )


def negctl_request(request: dict) -> dict:
    out = json.loads(json.dumps(request))
    out["netlist"] = DECK.name
    out["corners"] = {
        "process": ["tt"],
        "temperature_c": [27],
        "supply_v": {"VVCCD": [1.8], "VVDDIO": [3.3]},
    }
    out.pop("batch", None)
    return out


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--check", action="store_true", help="fail if the committed files differ")
    args = parser.parse_args(argv)
    driver = scaled_driver(DRIVER.read_text(encoding="utf-8"))
    deck = negctl_deck((BENCH / "driver_short.spice").read_text(encoding="utf-8"))
    request = json.dumps(
        negctl_request(json.loads((BENCH / "request-short.json").read_text(encoding="utf-8"))), indent=2
    ) + "\n"
    files = {SCRATCH: driver, DECK: deck, REQUEST: request}
    if args.check:
        stale = [str(p.relative_to(REPO_ROOT)) for p, text in files.items() if not p.is_file() or p.read_text(encoding="utf-8") != text]
        if stale:
            print(f"error: {', '.join(stale)} differ from regeneration; run gen_negctl.py", file=sys.stderr)
            return 1
        return 0
    for path, text in files.items():
        path.write_text(text, encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
