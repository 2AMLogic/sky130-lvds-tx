#!/usr/bin/env python3
"""Replay two historical E6 high-V_OD points from their own saved state.

Simulated, not measured. Takes the deck and request that recorded them (commit
HIST), runs one condition with `klt sim --backend local`, saves every circuit
node at the recorded `op` step (`wrnodev`), and starts a transient from that
state with the recorded load: 100 ohm and the 2 kohm control shunt the previous
step left connected. See RECORD.md, "Correction -- 2026-12-29".

    replay_historical_op.py WORKDIR     # WORKDIR: a new, empty directory

About five minutes; needs klt, ngspice, the PDK and the history of HIST.
"""

import glob
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

HIST = "7ee329f4e2f3fd89aa3f5daca16679d7e32453b9"
BENCH = Path(__file__).resolve().parent
ROOT = BENCH.parents[1]
# corner, VVCCD, VVDDIO, recorded step, its index in the request, its VCMREF
POINTS = (
    ("ss", 1.62, 2.97, "op_mid", 3, 1.25),
    ("sf", 1.98, 2.97, "op_hi", 6, 1.375),
)
# corner, label, maximum timestep, stop time, times at which V_OD is read
RUNS = (
    ("ss", "5us", "5u", "20m", ("1u", "20m")),
    ("sf", "5us", "5u", "20m", ("1u", "20m")),
    ("sf", "1us", "1u", "20m", ("20m",)),
    ("sf", "long", "5u", "120m", ("40m", "60m", "120m")),
)


def archived(name: str) -> str:
    return subprocess.run(
        ["git", "-C", str(ROOT), "show", f"{HIST}:sim/driver-zout-short/{name}"],
        capture_output=True, text=True, check=True,
    ).stdout


def ngspice(cwd: Path, deck: str, text: str) -> list[str]:
    (cwd / deck).write_text(text)
    out = subprocess.run(
        ["ngspice", "-b", deck], cwd=cwd, capture_output=True, text=True, timeout=600
    ).stdout
    lines = [s.strip() for s in out.splitlines()]
    return [s for s in lines if s.startswith(("v(outp1)", "@rctl", "vod_"))]


def save_state(work: Path, corner: str, vccd: float, vddio: float, step: str,
               index: int, vcmref: float) -> None:
    cwd = work / corner
    cwd.mkdir()
    netlist = cwd / "driver_zout.spice"
    netlist.write_text(archived("driver_zout.spice").replace("../../design", f"{ROOT}/design"))
    request = json.loads(archived("request.json"))
    request["corners"] = {
        "process": [corner],
        "temperature_c": [-40],
        "supply_v": {"VVCCD": [vccd], "VVDDIO": [vddio]},
    }
    request["options"]["keep_artifacts"] = True
    (cwd / "request.json").write_text(json.dumps(request))
    # A non-zero exit is expected: the archived corner misses its E6 limits.
    subprocess.run(
        ["klt", "sim", str(cwd / "request.json"), "--backend", "local",
         "--timeout-s", "600", "-o", str(cwd / "klt")],
        capture_output=True, check=False,
    )
    (generated,) = glob.glob(f"{cwd}/klt/{corner}_*/")
    deck = (Path(generated) / "corner.cir").read_text()
    shutil.copy(Path(generated) / ".spiceinit", cwd)

    # The same control sequence up to the recorded step, then save the state.
    mark = f"echo klt_step_end {index} $curplot"
    assert mark in deck
    for line in ngspice(cwd, "save.cir", deck.split(mark)[0] + mark + (
        "\nprint v(outp1)-v(outn1) @rctl1[resistance] @rctl0[resistance]"
        "\nwrnodev state.ic\nquit\n.endc\n.end\n"
    )):
        print(f"{corner} {step}: {line}", flush=True)

    # The same circuit with that step's sources and load, for the transient.
    body = deck.split(".control")[0].replace(f".include {netlist}", netlist.read_text())
    for source, value in (("VVCCD", vccd), ("VVDDIO", vddio), ("VVCMREF", vcmref)):
        body, count = re.subn(rf"(?m)^({source}\s+\S+\s+\S+\s+DC\s+)\S+", rf"\g<1>{value}", body)
        assert count == 1, source
    body, count = re.subn(r"(?m)^(RCTL[01]\s+\S+\s+\S+\s+)\S+", r"\g<1>2000", body)
    assert count == 2
    (cwd / "body.cir").write_text(body)


def main() -> None:
    work = Path(sys.argv[1]).resolve()
    for point in POINTS:
        save_state(work, *point)
    for corner, label, max_step, stop, times in RUNS:
        cwd = work / corner
        reads = "".join(f"meas tran vod_{t} find v(vd) at={t}\n" for t in times)
        for line in ngspice(cwd, f"tran-{label}.cir", (
            (cwd / "body.cir").read_text()
            + ".include state.ic\n.control\nsave v(outp1) v(outn1)\n"
            + f"tran {max_step} {stop} 0 {max_step} uic\n"
            + f"let vd = v(outp1)-v(outn1)\n{reads}quit\n.endc\n.end\n"
        )):
            print(f"{corner} {label}: {line}", flush=True)


if __name__ == "__main__":
    main()
