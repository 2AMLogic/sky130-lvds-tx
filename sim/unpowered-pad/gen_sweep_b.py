#!/usr/bin/env python3
"""Generate request-sweep-b.json from request-sweep-a.json (issue #264).

The two sweep requests are one request on two netlists and two sweeps: the
measurements, corners, models and options are shared, so Sweep B is not
hand-edited. It is a pure function of Sweep A, byte-reproducible:

  python3 sim/unpowered-pad/gen_sweep_b.py

Run it from anywhere; both paths resolve beside this script. Edit Sweep A,
then regenerate. test_gen_sweep_b.py fails while the committed Sweep B is not
what this script renders.

The dump is json.dumps(obj, indent=2, ensure_ascii=False) plus a newline, the
format both committed files already round-trip through, so regenerating leaves
today's Sweep B byte-identical and every recorded request_sha256 stands.
"""

import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
SOURCE = HERE / "request-sweep-a.json"
TARGET = HERE / "request-sweep-b.json"
NETLIST = "tb_sweep_b.spice"
ANALYSIS_ARGS = "VPSRC 0.9 1.6 0.005"


def render(source=SOURCE):
    """Return the Sweep B request bytes for the Sweep A request at `source`."""
    request = json.loads(source.read_text(encoding="utf-8"))
    request["netlist"] = NETLIST
    request["analysis"]["args"] = ANALYSIS_ARGS
    return (json.dumps(request, indent=2, ensure_ascii=False) + "\n").encode("utf-8")


def main():
    TARGET.write_bytes(render())
    print(
        f"wrote {TARGET.name} from {SOURCE.name}: "
        f"netlist={NETLIST} analysis={ANALYSIS_ARGS}"
    )


if __name__ == "__main__":
    main()
