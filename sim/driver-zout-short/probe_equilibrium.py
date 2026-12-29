#!/usr/bin/env python3
"""Prepare the two cold E7 probes and a one-instance DC clamp-release control."""

import argparse
import json
import os
from pathlib import Path

HERE = Path(__file__).resolve().parent
DC = HERE.parent / "driver-dc"


def prepare(directory: Path, bench: Path, request_name: str, process: str,
            temperature: int, vccd: float, vddio: float) -> dict:
    directory.mkdir(parents=True, exist_ok=True)
    request = json.loads((bench / request_name).read_text())
    request["netlist"] = os.path.relpath(bench / request["netlist"], directory)
    request["corners"] = {"process": [process], "temperature_c": [temperature],
                          "supply_v": {"VVCCD": [vccd], "VVDDIO": [vddio]}}
    return request


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    out = parser.parse_args().directory.resolve()
    for process, vccd in (("sf", 1.62), ("ss", 1.98)):
        directory = out / process
        request = prepare(directory, HERE, "request-short.json", process, -40, vccd, 2.97)
        (directory / "probe.json").write_text(json.dumps(request, indent=2) + "\n")

    directory = out / "clamp"
    request = prepare(directory, DC, "request.json", "tt", 27, 1.8, 3.3)
    # Hold VCMFB low for the actual .op and the first 100 ns of the trace.
    # The switch then opens for the rest of the 60 ms hold. State 0 is untouched.
    (directory / "clamp.spice").write_text(
        "* DC equilibrium negative control, ideal testbench clamp on data state 1\n"
        f'.include "{request["netlist"]}"\n'
        "Vpre pre 0 DC 0.5\n"
        "Vgate gate 0 DC 1 PULSE(1 0 100n 1n 1n 1 2)\n"
        "Spre xdrv1.vcmfb pre gate 0 clamp_switch\n"
        ".model clamp_switch SW(Ron=1 Roff=1e15 Vt=0.5 Vh=0.1)\n"
    )
    request["netlist"] = "clamp.spice"
    op, hold = request["analysis_steps"]
    op["measurements"].append({"name": "vcmfb", "expr": "v(xdrv1.vcmfb)", "unit": "V"})
    for name, index in (("start_vcmfb", "0"), ("end_vcmfb", "length(time)-1")):
        hold["measurements"].append({"name": name, "expr": f"v(xdrv1.vcmfb)[{index}]", "unit": "V"})
    (directory / "probe.json").write_text(json.dumps(request, indent=2) + "\n")


if __name__ == "__main__":
    main()
