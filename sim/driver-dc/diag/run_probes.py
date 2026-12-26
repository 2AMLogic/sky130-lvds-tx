#!/usr/bin/env python3
"""Render and run the issue #340 single-corner probes on the production DC deck.

Usage: run_probes.py [--pdk-root PDK_ROOT] [--out DIR] [--tstep TSTEP] [PROBE ...]

Each probe is ONE ngspice process at ss / -40 C / VCCD 1.62 V / VDDIO 2.97 V
on the production deck `sim/driver-dc/driver_dc.spice` with the committed
`driver` and `pad_cell` netlists it includes:

  solver-point    the deck exactly as klt sim drives it (its own 1.8 V / 3.3 V
                  supply sources, then `alter` to the corner, then `op`): the
                  engine's last-resort operating point
  expected-point  the two supply sources rendered at the corner values, no
                  `alter`, then `op`: the Newton operating point
  hold            a 100 ms transient with fixed supplies, starting from the
                  fallback point ngspice computes for the transient

The two operating-point probes print the internal nodes and, for every device
in DEVICES, the operating points in PARAMS. With --out, successful probes write
the engine output to <probe>.out beside a parsed <probe>.json. Engine failures
report the log on stderr.
"""

import argparse
import json
import math
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
REPO_ROOT = HERE.parents[2]
BENCH = HERE.parent / "driver_dc.spice"
LIB = "sky130A/libs.tech/ngspice/sky130.lib.spice"
DEFAULT_PDK_ROOT = Path("~/.ciel")
TEMPLATES = {
    "solver-point": "probe-340-solver-point.cir.in",
    "expected-point": "probe-340-expected-point.cir.in",
    "hold": "probe-340-hold.cir.in",
}
CORNER = {"VVCCD": 1.62, "VVDDIO": 2.97}
PMOS = "msky130_fd_pr__pfet_g5v0d10v5"
NMOS = "msky130_fd_pr__nfet_g5v0d10v5"
THIN_P = "msky130_fd_pr__pfet_01v8"
THIN_N = "msky130_fd_pr__nfet_01v8"
DEVICES = [
    f"m.xdrv1.xsl_main.xmps.{PMOS}",
    f"m.xdrv1.xsl_main.xmpva.{PMOS}",
    f"m.xdrv1.xsl_main.xmpwa.{PMOS}",
    f"m.xdrv1.xsl_main.xmns.{NMOS}",
    f"m.xdrv1.xsl_main.xmsna.{THIN_N}",
    f"m.xdrv1.xsl_main.xmsnb.{THIN_N}",
    f"m.xdrv1.xsl_main.xmspa.{THIN_P}",
    f"m.xdrv1.xsel_en.xmnp.{NMOS}",
    f"m.xdrv1.xm1.{NMOS}",
    f"m.xdrv1.xm2.{NMOS}",
    f"m.xdrv0.xsl_main.xmps.{PMOS}",
]
PARAMS = ["id", "ibs", "ibd", "isub", "vgs", "vds", "vbs", "vth", "vdsat", "gm", "gds"]
WAVEFORM = "hold.dat"
WAVEFORM_COLUMNS = ["outp1", "outn1", "outp0", "outn0", "vcmfb", "ngm", "top", "xmpw", "i_vvddio"]
DERIVED = {
    "v_od_1": lambda s: [a - b for a, b in zip(s["outp1"], s["outn1"])],
    "v_os_1": lambda s: [(a + b) / 2 for a, b in zip(s["outp1"], s["outn1"])],
    "v_od_0": lambda s: [a - b for a, b in zip(s["outn0"], s["outp0"])],
    "v_os_0": lambda s: [(a + b) / 2 for a, b in zip(s["outp0"], s["outn0"])],
    "vcmfb": lambda s: s["vcmfb"],
    "ngm": lambda s: s["ngm"],
    "top": lambda s: s["top"],
    "xmpw": lambda s: s["xmpw"],
    "i_vddio": lambda s: [-value for value in s["i_vvddio"]],
}
HOLD_STOP_S = 0.1
SAMPLE_TIMES = [0.0, 1e-5, 1e-4, 1e-3, 5e-3, 1e-2, 2e-2, 5e-2, HOLD_STOP_S]
SETTLED_WINDOW = (80e-3, HOLD_STOP_S)
RUN_MAXIMA = ("v_od_1", "v_os_1", "i_vddio")
INCLUDE = re.compile(r"^\.include \.\./\.\./(?P<rel>design/\S+)$", re.MULTILINE)
SUPPLY = {
    "VVCCD": re.compile(r"^VVCCD\s+vccd\s+0\s+DC\s+\S+$", re.MULTILINE),
    "VVDDIO": re.compile(r"^VVDDIO\s+vddio\s+0\s+DC\s+\S+$", re.MULTILINE),
}
PRINTED = re.compile(r"^(?P<name>\S+)\s*=\s*(?P<value>[-+\d.eE]+)\s*$")
OPERAND = re.compile(r"^@(?P<device>m\.[\w.]+)\[(?P<param>\w+)\]$")
NARRATION = re.compile(r"^(?:Note|Warning):\s?(?P<text>.*)$")
MODEL_NOISE = ("IKR too small", "compatibility mode")


class ProbeError(Exception):
    """A probe deck could not be rendered or its engine run failed."""


def bench_text(supplies=None):
    """The production deck with absolute includes and optional supply values."""
    text = BENCH.read_text()
    text = INCLUDE.sub(lambda m: f".include {REPO_ROOT / m.group('rel')}", text)
    for name, value in (supplies or {}).items():
        node = "vccd" if name == "VVCCD" else "vddio"
        text, count = SUPPLY[name].subn(f"{name} {node} 0 DC {value:g}", text)
        if count != 1:
            raise ProbeError(f"{name}: expected one source card in {BENCH}, found {count}")
    return text


def device_prints():
    """One `print` card per device, naming every parameter in PARAMS."""
    return "\n".join(
        "print " + " ".join(f"@{device}[{param}]" for param in PARAMS) for device in DEVICES
    )


def render(template, lib, bench, tstep="20u", wrdata=WAVEFORM):
    """Splice the bench body, the device prints and the scratch paths into a deck."""
    text = template.replace(".include __BENCH__", bench)
    text = text.replace("__DEVICE_PRINTS__", device_prints())
    text = text.replace("__SKY130_LIB__", str(lib))
    text = text.replace("__TSTEP__", tstep)
    text = text.replace("__HOLD_STOP__", f"{HOLD_STOP_S:g}")
    return text.replace("__WRDATA__", str(wrdata))


def parse(output):
    """Printed node voltages, device operating points and the solver narration."""
    nodes, devices, narration = {}, {}, []
    for line in output.splitlines():
        stripped = line.strip()
        note = NARRATION.match(stripped)
        if note:
            if not any(noise in stripped for noise in MODEL_NOISE):
                narration.append(note.group("text"))
            continue
        found = PRINTED.match(stripped)
        if not found:
            continue
        operand = OPERAND.match(found.group("name"))
        if operand:
            device = devices.setdefault(operand.group("device"), {})
            device[operand.group("param")] = float(found.group("value"))
        else:
            nodes[found.group("name")] = float(found.group("value"))
    return {"nodes": nodes, "devices": devices, "solver_narration": narration}


def missing_readings(deck, parsed):
    """Vectors the deck's `print` cards name that the engine did not report.

    ngspice drops a whole `print` card when one of its vectors is unavailable,
    warns, and still exits zero.
    """
    missing = []
    for line in deck.splitlines():
        tokens = line.split()
        if tokens[:1] != ["print"]:
            continue
        for vector in tokens[1:]:
            operand = OPERAND.match(vector)
            if operand:
                reported = operand.group("param") in parsed["devices"].get(operand.group("device"), {})
            else:
                reported = vector in parsed["nodes"]
            if not reported:
                missing.append(vector)
    return missing


def reduce_waveform(path):
    """Samples, settled-window spread and run maxima of the hold probe's vectors."""
    lines = Path(path).read_text().splitlines()
    rows = [list(map(float, line.split())) for line in lines[1:] if line.strip()]
    times = [row[0] for row in rows]
    if not times:
        raise ProbeError(f"{WAVEFORM} contains no samples")
    if not math.isfinite(times[-1]) or times[-1] < HOLD_STOP_S:
        raise ProbeError(f"{WAVEFORM} ended at {times[-1]:g} s before {HOLD_STOP_S:g} s")
    raw = {name: [row[1 + index] for row in rows] for index, name in enumerate(WAVEFORM_COLUMNS)}
    series = {name: make(raw) for name, make in DERIVED.items()}
    sample_at = {}
    for target in SAMPLE_TIMES:
        index = next(i for i, t in enumerate(times) if t >= target)
        sample_at[f"{target:g}"] = {"time": times[index]}
        sample_at[f"{target:g}"].update({name: values[index] for name, values in series.items()})
    window = [i for i, t in enumerate(times) if SETTLED_WINDOW[0] <= t <= SETTLED_WINDOW[1]]
    spread = {
        name: max(values[i] for i in window) - min(values[i] for i in window)
        for name, values in series.items()
    }
    return {
        "columns": list(series),
        "rows": len(rows),
        "t_end": times[-1],
        "samples": sample_at,
        "settled_window_s": list(SETTLED_WINDOW),
        "spread": spread,
        "max": {name: max(series[name]) for name in RUN_MAXIMA},
    }


def run_probe(name, pdk_root, tstep="20u"):
    """Render one probe into a scratch directory, run it, return (output, parsed)."""
    # Absolute: ngspice runs from a scratch directory.
    lib = (Path(pdk_root).expanduser() / LIB).resolve()
    if not lib.is_file():
        raise ProbeError(f"PDK library not found: {lib} (set --pdk-root)")
    supplies = CORNER if name == "expected-point" else None
    with tempfile.TemporaryDirectory(prefix="issue-340-probe.") as directory:
        scratch = Path(directory)
        deck = render((HERE / TEMPLATES[name]).read_text(), lib, bench_text(supplies),
                      tstep, scratch / WAVEFORM)
        (scratch / ".spiceinit").write_text("set wnflag=1\nset num_threads=1\n")
        (scratch / f"{name}.cir").write_text(deck)
        proc = subprocess.run(
            ["ngspice", "-b", f"{name}.cir"], cwd=scratch,
            stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
        )
        output = proc.stdout
        if proc.returncode != 0 or "Error:" in output:
            raise ProbeError(f"{name}: ngspice exit {proc.returncode}\n{output.rstrip()}")
        parsed = parse(output)
        missing = missing_readings(deck, parsed)
        if missing:
            raise ProbeError(f"{name}: {len(missing)} requested readings missing, "
                             f"first {', '.join(missing[:4])}\n{output.rstrip()}")
        if name == "hold":
            waveform = scratch / WAVEFORM
            try:
                parsed["waveform"] = reduce_waveform(waveform)
            except (OSError, ProbeError) as error:
                raise ProbeError(f"{name}: {error}\n{output.rstrip()}") from error
    return output, parsed


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--pdk-root", default=os.environ.get("PDK_ROOT", DEFAULT_PDK_ROOT))
    parser.add_argument("--out", type=Path, default=None,
                        help="directory for <probe>.out and <probe>.json (default: print JSON)")
    parser.add_argument("--tstep", default="20u", help="hold probe transient step and max step")
    parser.add_argument("probes", nargs="*", choices=list(TEMPLATES), metavar="PROBE")
    args = parser.parse_args(argv)
    names = args.probes or list(TEMPLATES)
    failed = False
    for name in names:
        try:
            output, parsed = run_probe(name, args.pdk_root, args.tstep)
        except ProbeError as error:
            print(f"run_probes.py: {error}", file=sys.stderr)
            failed = True
            continue
        if args.out is not None:
            args.out.mkdir(parents=True, exist_ok=True)
            (args.out / f"{name}.out").write_text(output)
            (args.out / f"{name}.json").write_text(json.dumps(parsed, indent=1) + "\n")
        else:
            print(json.dumps({name: parsed}, indent=1))
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
