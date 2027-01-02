#!/usr/bin/env python3
"""Paired nominal probe of the E9 eye height across two design revisions
(issue #343).

The bench's E9 height samples every settled bit at a fixed 360 ps after the
bit centre (860 ps after its launch edge). This tool re-runs the production
single-condition request on two `design/` revisions, captures the same
condition with the bench's internal nodes saved, and separates the fixed-phase
height loss into the part a sampling phase can explain and the part that is a
per-bit voltage spread. It grades nothing: the fixed E9 convention is kept and
the centred figures are labelled beside it.

  python3 eye_loss.py prepare --out DIR [--base-rev d714b3c] [--resized-rev 12b9e38]
  python3 eye_loss.py run DIR [--current-probe]      # 4 local single-unit klt runs
  python3 eye_loss.py analyse DIR OUT.json [--current-probe]

Dependency-free (stdlib only), like the rest of sim/driver-tran.
"""

import argparse
from bisect import bisect_left
import gzip
import hashlib
import json
import math
import os
from pathlib import Path
import shlex
import shutil
import subprocess
import sys

HERE = Path(__file__).resolve().parent
UI = 1e-9
WIN_FIRST, WIN_LAST = 127, 253
WINDOW_START, WINDOW_STOP = (WIN_FIRST + 1) * UI, (WIN_LAST + 2) * UI
FIXED_PHASE = 360e-12          # gen_bench.py's committed sample phase
HISTORY = 6                    # bits printed before each measured bit
LOOKAHEAD = 2                  # bits printed after each measured bit
PAD_VOLTAGE_TOLERANCE_V = 10e-6  # compared rows are rounded to 1 µV
TRACE_VECTORS = [
    "v(d0)", "v(d1)", "v(clk)",
    "v(xtx.q)", "v(xtx.qb)",
    "v(xtx.gpa)", "v(xtx.gpb)", "v(xtx.gna)", "v(xtx.gnb)",
    "v(xtx.xdrv.biasp)", "v(xtx.xdrv.pgm)", "v(xtx.xdrv.ngm)",
    "v(xtx.xdrv.tail)", "v(xtx.xdrv.n1)", "v(xtx.xdrv.vcmfb)",
    "v(xtx.xdrv.vcms)",
    "v(xtx.xdrv.xsl_main.top)", "v(xtx.xdrv.xsl_main.bot)",
    "v(xtx.xdrv.xsl_main.well)",
    "v(xtx.xdrv.pge0)", "v(xtx.xdrv.pge1)",
    "v(xtx.xdrv.nge0)", "v(xtx.xdrv.nge1)",
]
# Signal points in chain order: what a bit passes through on its way to the
# pads. The stimulus rows are the ideal inputs and are identical in both legs.
SIGNAL_POINTS = [
    ("stimulus (ideal)", ["v(clk)", "v(d0)", "v(d1)"]),
    ("mux output", ["v(xtx.q)", "v(xtx.qb)"]),
    ("predriver output, driver input", ["v(xtx.gpa)", "v(xtx.gpb)", "v(xtx.gna)", "v(xtx.gnb)"]),
    ("driver select gates", ["v(xtx.xdrv.pgm)", "v(xtx.xdrv.ngm)", "v(xtx.xdrv.pge0)", "v(xtx.xdrv.pge1)", "v(xtx.xdrv.nge0)", "v(xtx.xdrv.nge1)"]),
    ("driver bias and CMFB", ["v(xtx.xdrv.biasp)", "v(xtx.xdrv.tail)", "v(xtx.xdrv.n1)", "v(xtx.xdrv.vcmfb)", "v(xtx.xdrv.vcms)"]),
    ("driver head and tail nodes", ["v(xtx.xdrv.xsl_main.top)", "v(xtx.xdrv.xsl_main.bot)", "v(xtx.xdrv.xsl_main.well)"]),
    ("pad", ["v(padp)", "v(padn)"]),
]
# Per-bit rows carry every internal node at the centred phase and only the
# differential, the common mode and the driver's four analog control points
# at the fixed one.
FIXED_ROW_VECTORS = ("v(xtx.xdrv.pgm)", "v(xtx.xdrv.ngm)",
                     "v(xtx.xdrv.xsl_main.top)", "v(xtx.xdrv.xsl_main.bot)")
LEGS = ("base", "resized")
KLT_REQUESTS = {"nom": "request-nominal-1g.json", "trace": "request-trace-1g.json"}
STIM_META = "stim_meta_1g.json"
BENCH_FILES = ("driver_tran_1g.spice", "prbs7_stim_1g.spice",
               "request-nominal-1g.json", STIM_META)
P5 = "sky130_fd_pr__pfet_g5v0d10v5"
N5 = "sky130_fd_pr__nfet_g5v0d10v5"
P1 = "sky130_fd_pr__pfet_01v8"
N1 = "sky130_fd_pr__nfet_01v8"
SLICE = "xtx.xdrv.xsl_main."


def sha256(path):
    digest = hashlib.sha256()
    with open(path, "rb") as stream:
        for block in iter(lambda: stream.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def read_json(path):
    opener = gzip.open if str(path).endswith(".gz") else open
    with opener(path, "rt") as stream:
        return json.load(stream)


def stimulus_bits(run_dir, leg):
    """Read the bit labels saved with this leg's captures by prepare."""
    path = run_dir / leg / "sim/driver-tran" / STIM_META
    if not path.is_file():
        raise ValueError(f"{leg}: missing stimulus metadata {path}")
    meta = read_json(path)
    bits = meta.get("bits") if isinstance(meta, dict) else None
    if not isinstance(bits, list) or any(type(b) is not int or b not in (0, 1) for b in bits):
        raise ValueError(f"{path}: expected 'bits' to be a list of binary integers")
    if len(bits) <= WIN_LAST + LOOKAHEAD:
        raise ValueError(f"{path}: bit history requires stimulus through index {WIN_LAST + LOOKAHEAD}")
    if set(bits[WIN_FIRST:WIN_LAST + 1]) != {0, 1}:
        raise ValueError(f"{path}: eye height requires both zeros and ones in the measurement window")
    return bits


def trace_request(wave_request):
    """request-wave-1g.json plus the internal nodes: nothing else changes."""
    request = json.loads(json.dumps(wave_request))
    for vector in TRACE_VECTORS:
        if vector not in request["options"]["save_vectors"]:
            request["options"]["save_vectors"].append(vector)
    return request


def current_probe_deck(pdk_root, bench_dir):
    """A direct ngspice deck over the same two circuit files as the klt runs.

    sky130 wraps its binned models in subcircuits, so the MOS devices are
    `m.<path>.<name>.m<model>`, and ngspice expands subcircuits only when the
    first analysis runs. The first transient is therefore discarded: it makes
    the devices exist so `save` can name them, and the second is the capture.
    """
    models = Path(pdk_root).resolve() / "sky130A/libs.tech/ngspice/sky130.lib.spice"
    bench = bench_dir.resolve() / "driver_tran_1g.spice"

    def mos(path, model):
        return f"@m.{path}.m{model}[id]"

    currents = [mos(SLICE + n, m) for n, m in (
        ("xmps", P5), ("xmns", N5), ("xmspa", P1), ("xmspb", P1),
        ("xmsna", N1), ("xmsnb", N1), ("xmwva", P5), ("xmwvb", P5),
        ("xmwpa", P5), ("xmwpb", P5), ("xmgta", P5), ("xmgtb", P5),
        ("xmgt2a", P5), ("xmgt2b", P5), ("xmbta", P5), ("xmbtb", P5),
        ("xmbn1", N5), ("xmbn2", N5), ("xmgna", P5), ("xmgnb", N5),
        ("xmqta", P5), ("xmqtb", P5), ("xmpwa", P5), ("xmpva", P5))]
    currents += [mos("xtx.xdrv." + n, m) for n, m in (
        ("xm1", N5), ("xm2", N5), ("xmt", N5), ("xml1", P5), ("xml2", P5),
        ("xmpp", P5), ("xmpu", P5), ("xmnd", N5), ("xmnp", N5))]
    currents += [mos("xtx.xpadp.xmesd", "sky130_fd_pr__esd_nfet_g5v0d10v5"),
                 mos("xtx.xpadn.xmesd", "sky130_fd_pr__esd_nfet_g5v0d10v5"),
                 "@rl[i]", "@clp[i]", "@cln[i]"]
    voltages = ["v(padp)", "v(padn)", "v(xtx.q)", "v(xtx.qb)", "v(d0)",
                "v(d1)", "v(clk)", "v(xtx.gpa)", "v(xtx.gpb)", "v(xtx.gna)",
                "v(xtx.gnb)"] + TRACE_VECTORS[10:]
    tran = "2.000000e-12 2.585000e-07 0 1.000000e-11"
    return f"""* Current-probe deck (eye_loss.py, issue #343): the klt corner deck's
* circuit with a two-pass control block. NOT a design file.
.lib "{models}" tt
.include "{bench}"
.temp 27
.control
set wnflag=1
set num_threads=1
set filetype=ascii
alter VVCCD=1.8
alter VVDDIO=3.3
tran {tran}
save {' '.join(dict.fromkeys(voltages + currents))}
tran {tran}
write waveform.raw
quit
.endc
.end
"""


def report_problem(path):
    """Why a `klt sim` report cannot back evidence, or None.

    klt exit 4 covers both an unmeasurable card (the nominal E5 cards, engine
    exit 0 and step `ok`) and a circuit the engine never solved, so the exit
    code alone does not separate them.
    """
    if not path.is_file():
        return f"missing report {path}"
    corners = read_json(path).get("corners") or []
    if not corners:
        return f"{path}: no corner ran"
    for corner in corners:
        steps = corner.get("steps")
        # The nominal request has steps, where an unmeasurable card leaves the
        # corner `error` over steps that ran. The trace request is a single
        # analysis with no steps and no cards, so its corner status decides.
        solved = (all(step.get("status") == "ok" for step in steps) if steps
                  else corner.get("status") == "pass")
        if (corner.get("engine_exit_code") != 0 or corner.get("engine_killed_by_signal") is not None
                or not solved):
            return (f"{path}: simulation failed (engine exit {corner.get('engine_exit_code')}, "
                    f"corner {corner.get('status')}, "
                    f"steps {[step.get('status') for step in steps or []]})")
    return None


def klt_command(kind, pdk_root):
    out = f"out-{kind}"
    return ["klt", "sim", KLT_REQUESTS[kind], "--pdk-root", str(pdk_root),
            "--backend", "local", "-o", out, "--report-out", f"{out}/report.json.gz",
            "--format", "json"]


def cmd_prepare(args):
    out = Path(args.out)
    # Artifacts are read back by path, so a directory holds one prepared
    # comparison: anything left from an earlier one could pass as this one's.
    if out.exists() and any(out.iterdir()):
        raise ValueError(f"{out}: not empty; prepare into a new directory")
    legs = {"base": args.base_rev, "resized": args.resized_rev}
    pdk_root = Path(args.pdk_root or os.environ.get("PDK_ROOT") or "~/.ciel").expanduser().resolve()
    manifest = {"revisions": legs, "pdk_root": str(pdk_root), "files": {}}
    for leg, rev in legs.items():
        bench = out / leg / "sim" / "driver-tran"
        (out / leg / "design").mkdir(parents=True, exist_ok=True)
        bench.mkdir(parents=True, exist_ok=True)
        netlist = subprocess.check_output(
            ["git", "show", f"{rev}:design/lvds_tx_analog.spice"], cwd=HERE)
        (out / leg / "design" / "lvds_tx_analog.spice").write_bytes(netlist)
        for name in BENCH_FILES:
            shutil.copy(HERE / name, bench / name)
        wave = read_json(HERE / "request-wave-1g.json")
        request = trace_request(wave)
        with open(bench / "request-trace-1g.json", "w") as stream:
            json.dump(request, stream, indent=1)
            stream.write("\n")
        deck = current_probe_deck(pdk_root, bench)
        (bench / "probe-current.cir").write_text(deck)
        (bench / "out-current").mkdir(exist_ok=True)
        (bench / "out-current" / ".spiceinit").write_text("set wnflag=1\nset num_threads=1\n")
        manifest["files"][leg] = {
            "design/lvds_tx_analog.spice": hashlib.sha256(netlist).hexdigest(),
            **{n: sha256(bench / n) for n in
               (*BENCH_FILES, "request-trace-1g.json", "probe-current.cir")},
        }
    with open(out / "manifest.json", "w") as stream:
        json.dump(manifest, stream, indent=1, sort_keys=True)
        stream.write("\n")
    print(json.dumps(manifest, indent=1, sort_keys=True))
    print("\nRun:", shlex.join(["python3", str(HERE / "eye_loss.py"), "run", str(out)]),
          "[--current-probe]")


def _launch(cmd, cwd, log, *, env):
    with log.open("w") as stream:
        return subprocess.Popen(cmd, cwd=cwd, env=env, stdout=stream, stderr=subprocess.STDOUT)


def cmd_run(args):
    """Four single-unit local `klt sim` runs and, opt-in, two single-unit
    `ngspice -b` captures; never more than two engines at once (a shared
    host)."""
    run_dir = Path(args.out)
    for leg in LEGS:
        bench = run_dir / leg / "sim" / "driver-tran"
        for old in (bench / "out-nom", bench / "out-trace", bench / "out-current" / "waveform.raw"):
            if old.exists():
                raise ValueError(f"{old}: left by an earlier run; prepare into a new directory")
    pdk_root = read_json(run_dir / "manifest.json").get("pdk_root")
    if not pdk_root or not Path(pdk_root).is_absolute():
        raise ValueError(f"{run_dir}: missing absolute PDK root; prepare into a new directory")

    ngspice, env = None, None
    if args.current_probe:
        selection = os.environ.get("KLT_NGSPICE_BINARY") or "ngspice"
        binary = shutil.which(os.path.expanduser(os.path.expandvars(selection)))
        if binary is None:
            raise ValueError(f"{selection!r} does not name a runnable ngspice executable")
        # Resolve from the caller's cwd before switching into each job directory.
        ngspice = os.path.abspath(binary)
        env = dict(os.environ, KLT_NGSPICE_BINARY=ngspice)

    jobs = []
    for leg in LEGS:
        bench = run_dir / leg / "sim" / "driver-tran"
        for kind, request_name in KLT_REQUESTS.items():
            if ngspice:
                # klt gives request options precedence over the environment.
                request = bench / request_name
                override = read_json(request).get("options", {}).get("ngspice_binary")
                if override and override != ngspice:
                    raise ValueError(f"{request}: options.ngspice_binary conflicts with "
                                     f"the shared ngspice executable {ngspice}")
            out = bench / f"out-{kind}"
            jobs.append((leg, kind, (0, 3, 4), bench, klt_command(kind, pdk_root),
                         out / "stderr.txt"))
    if ngspice:
        for leg in LEGS:
            out = run_dir / leg / "sim" / "driver-tran" / "out-current"
            jobs.append((leg, "current", (0,), out, [ngspice, "-b", "../probe-current.cir"],
                         out / "stdout.txt"))
    failed, running = False, []
    while jobs or running:
        while jobs and len(running) < 2:
            leg, kind, expected, cwd, cmd, log = jobs.pop(0)
            log.parent.mkdir(exist_ok=True)
            running.append((leg, kind, expected, _launch(cmd, cwd, log, env=env)))
        leg, kind, expected, proc = running.pop(0)
        code = proc.wait()
        print(f"{leg} {kind}: exit {code}")
        bench = run_dir / leg / "sim" / "driver-tran"
        if code not in expected:
            problem = f"unexpected exit {code}"
        elif kind == "current":
            raw = bench / "out-current" / "waveform.raw"
            problem = None if raw.is_file() else f"missing capture {raw}"
        else:
            problem = report_problem(bench / f"out-{kind}" / "report.json.gz")
        if problem:
            print(f"{leg} {kind}: FAILED: {problem}", file=sys.stderr)
            failed = True
    return 1 if failed else 0


class Wave:
    """Columns of a klt waveform JSON or an ngspice ascii rawfile."""

    def __init__(self, path):
        self.path = str(path)
        if str(path).endswith(".json") or str(path).endswith(".json.gz"):
            data = read_json(path)
            names = [v["name"] for v in data["variables"]]
            rows = data["points"]
        else:
            names, rows = _read_ascii_raw(path)
        if not names or names[0] != "time" or not rows or any(len(row) != len(names) for row in rows):
            raise ValueError(f"{path}: incomplete waveform")
        self.names = names
        self.cols = [list(c) for c in zip(*rows)]
        self.t = self.cols[0]
        if any(not math.isfinite(t) for t in self.t) or any(a >= b for a, b in zip(self.t, self.t[1:])):
            raise ValueError(f"{path}: waveform times must be finite and increasing")
        self.index = {n: i for i, n in enumerate(names)}

    def col(self, name):
        if name not in self.index and f"i({name})" in self.index:
            name = f"i({name})"
        return self.cols[self.index[name]]

    def at(self, name, time):
        col, times = self.col(name), self.t
        if not times[0] <= time <= times[-1]:
            raise ValueError(f"{self.path}: sample time {time:g} s outside the capture")
        k = bisect_left(times, time)
        if times[k] == time:
            return col[k]
        t0, t1 = times[k - 1], times[k]
        return col[k - 1] + (col[k] - col[k - 1]) * (time - t0) / (t1 - t0)

    def require_coverage(self, start, stop):
        if self.t[0] > start or self.t[-1] < stop:
            raise ValueError(f"{self.path}: capture must span {start:g} to {stop:g} s "
                             f"(found {self.t[0]:g} to {self.t[-1]:g} s)")


def _read_ascii_raw(path):
    """ngspice ascii rawfile: `No. Variables:`, a `Variables:` table, then a
    `Values:` block of one point index and N values per point."""
    names, rows, header = [], [], True
    in_variables = False
    with open(path) as stream:
        for line in stream:
            if header:
                if line.startswith("Variables:"):
                    in_variables = True
                elif line.startswith("Values:"):
                    header = False
                elif in_variables:
                    fields = line.split()
                    if len(fields) >= 2 and fields[0].isdigit():
                        names.append(fields[1])
                continue
            fields = line.split()
            if not fields:
                continue
            fresh = not rows or len(rows[-1]) == len(names)
            if fresh and len(fields) >= 2 and fields[0].isdigit():
                rows.append([float(v) for v in fields[1:]])
            else:
                rows[-1].extend(float(v) for v in fields)
    return names, rows


def zero_crossings(wave, name_a="v(padp)", name_b="v(padn)",
                   w0=WINDOW_START, w1=WINDOW_STOP):
    """Linearly interpolated zero crossings of a - b inside [w0, w1), as
    the bench's m_zt card does. Returns (times, first_phase, last_phase)."""
    wave.require_coverage(w0, w1)
    a, b = wave.col(name_a), wave.col(name_b)
    times = wave.t
    crossing = []
    for k in range(max(bisect_left(times, w0) - 1, 0), min(bisect_left(times, w1), len(times) - 1)):
        va, vb = a[k] - b[k], a[k + 1] - b[k + 1]
        if (va < 0 <= vb) or (va > 0 >= vb):
            t0, t1 = times[k], times[k + 1]
            crossing.append(t0 - va * (t1 - t0) / (vb - va))
    crossing = [t for t in crossing if w0 <= t < w1]
    phases = [t / UI - math.floor(t / UI) for t in crossing]
    return crossing, (min(phases) if phases else None), (max(phases) if phases else None)


def centre_phase(first, last):
    """Midpoint of the open interval that runs from the latest crossing to
    the earliest crossing one UI later, in seconds after the launch edge."""
    return (last + first + 1.0) * UI / 2.0


def sample_time(bit, phase):
    # Add in UI before converting to seconds so the final 1-UI bathtub
    # sample lands exactly on WINDOW_STOP, even for a capture ending there.
    return (bit + 1 + phase / UI) * UI


def bit_sample(wave, phase, name):
    """Value of `name` for every measured bit at `phase` after its launch."""
    return {i: wave.at(name, sample_time(i, phase)) for i in range(WIN_FIRST, WIN_LAST + 1)}


def eye_height(wave, bits, phase, name_a="v(padp)", name_b="v(padn)"):
    """min over one bits minus max over zero bits of a - b at `phase`."""
    samples = {i: wave.at(name_a, sample_time(i, phase))
               - wave.at(name_b, sample_time(i, phase))
               for i in range(WIN_FIRST, WIN_LAST + 1)}
    low_one = min((i for i in samples if bits[i]), key=lambda i: samples[i])
    high_zero = max((i for i in samples if not bits[i]), key=lambda i: samples[i])
    return {"phase_s": phase, "height_v": samples[low_one] - samples[high_zero],
            "low_one": {"bit": low_one, "value_v": samples[low_one]},
            "high_zero": {"bit": high_zero, "value_v": samples[high_zero]}}


def spread(values, bits):
    """min, max and spread of a per-bit sample, split by the bit value."""
    ones = [v for i, v in values.items() if bits[i]]
    zeros = [v for i, v in values.items() if not bits[i]]
    out = {}
    for label, group in (("ones", ones), ("zeros", zeros)):
        lo, hi = min(group), max(group)
        out[label] = {"min": lo, "max": hi, "spread": hi - lo}
    return out


def bathtub(wave, bits, start_ps=500, stop_ps=1000, step_ps=25):
    """Height against the sample phase, in ps after launch."""
    return [[p, eye_height(wave, bits, p * 1e-12)["height_v"]]
            for p in range(start_ps, stop_ps + 1, step_ps)]


def history(bits, i, n=HISTORY):
    """The n bits before bit i, bit i, and the two after, as a string."""
    return ("".join(str(bits[j]) for j in range(i - n, i)) + "|"
            + str(bits[i]) + "|" + "".join(str(bits[j]) for j in range(i + 1, i + 1 + LOOKAHEAD)))


def pearson(xs, ys):
    n = len(xs)
    mx, my = sum(xs) / n, sum(ys) / n
    sxx = sum((x - mx) ** 2 for x in xs)
    syy = sum((y - my) ** 2 for y in ys)
    if sxx == 0 or syy == 0:
        return None
    return sum((x - mx) * (y - my) for x, y in zip(xs, ys)) / math.sqrt(sxx * syy)


def leg_analysis(run_dir, leg, bits):
    """One leg: the production report's fixed-phase cards, the same condition
    re-read from the trace capture at the fixed and the centred phase, the
    per-bit table and the per-signal-point spreads."""
    bench = run_dir / leg / "sim" / "driver-tran"
    for kind in ("nom", "trace"):
        problem = report_problem(bench / f"out-{kind}" / "report.json.gz")
        if problem:
            raise ValueError(f"{leg}: {problem}")
    report = read_json(bench / "out-nom" / "report.json.gz")
    corner = report["corners"][0]
    cards = {m["name"]: m for m in corner["measurements"]}
    trace_dirs = sorted((bench / "out-trace").glob("*/waveform.raw.json"))
    if len(trace_dirs) != 1:
        raise SystemExit(f"{leg}: expected one trace capture, found {len(trace_dirs)}")
    wave = Wave(trace_dirs[0])

    def card(name):
        entry = cards["seq." + name]
        return {"value": entry["value"], "status": entry["status"]}

    first, last = card("m_phase_first")["value"], card("m_phase_last")["value"]
    times, w_first, w_last = zero_crossings(wave)
    centre = centre_phase(first, last)
    phases = {"fixed": UI / 2 + FIXED_PHASE, "centred": centre}
    table = []
    for i in range(WIN_FIRST, WIN_LAST + 1):
        row = {"bit": i, "value": bits[i], "history": history(bits, i)}
        for label, phase in phases.items():
            t = sample_time(i, phase)
            for name in (TRACE_VECTORS[3:] if label == "centred" else FIXED_ROW_VECTORS):
                row[f"{label}:{name[2:-1]}"] = round(wave.at(name, t), 6)
            row[f"{label}:vd"] = round(wave.at("v(padp)", t) - wave.at("v(padn)", t), 6)
            row[f"{label}:vos"] = round((wave.at("v(padp)", t) + wave.at("v(padn)", t)) / 2, 6)
        table.append(row)
    spreads = []
    for group, names in SIGNAL_POINTS:
        for name in names:
            entry = {"group": group, "signal": name}
            for label, phase in phases.items():
                entry[label] = spread(bit_sample(wave, phase, name), bits)
            spreads.append(entry)
    vd = {r["bit"]: r["centred:vd"] for r in table}
    order = sorted(vd)
    amplitude = [abs(vd[i]) for i in order]
    regress = {}
    for key, name in (("vos", None), ("ngm", "v(xtx.xdrv.ngm)"), ("pgm", "v(xtx.xdrv.pgm)"),
                      ("top", "v(xtx.xdrv.xsl_main.top)"), ("bot", "v(xtx.xdrv.xsl_main.bot)"),
                      ("vcmfb", "v(xtx.xdrv.vcmfb)")):
        xs = ([r["centred:vos"] for r in table] if name is None
              else [wave.at(name, sample_time(i, centre)) for i in order])
        regress[f"|vd|~{key}"] = {"pearson_r": pearson(xs, amplitude)}
    bath = bathtub(wave, bits)
    best = max(bath, key=lambda p: p[1])
    environment, provenance = report["environment"], report["provenance"]
    closure = {c["path"] or f"closure[{n}]": c["sha256"]
               for n, c in enumerate(environment["netlist_closure"])}
    e5 = [m for m in corner["measurements"]
          if m["name"].startswith("seq.m_e5_") and m["name"].count("_") == 2]
    return {
        "report": {
            "path": str((bench / "out-nom" / "report.json.gz").relative_to(run_dir)),
            "sha256": sha256(bench / "out-nom" / "report.json.gz"),
            "status": report["status"], "corner_status": corner["status"],
            "engine_exit_code": corner["engine_exit_code"],
            "diagnostic_counts": report["diagnostic_counts"],
            "diagnostics": [d for d in corner["diagnostics"] if d["code"] != "measurement"],
            "klt_version": provenance["klt_version"], "ngspice": environment["engine_version"],
            "ngspice_binary_sha256": environment["engine_build"].get("binary_sha256"),
            "models_lib_sha256": environment.get("models_lib_sha256"),
            "netlist_closure": closure, "runtime_s": corner["runtime_s"],
            "e5_cards": {s: sum(1 for m in e5 if m["status"] == s) for s in ("pass", "fail", "error")},
            "bit_observers": {m["name"]: {"value": m["value"], "status": m["status"]}
                              for m in corner["measurements"] if m["name"].startswith("seq.m_bit")},
        },
        "fixed": {
            "sample_after_launch_s": phases["fixed"],
            "m_eh": card("m_eh"), "m_el": card("m_el"), "m_eye_h_v": card("m_eye_h_v"),
            "m_eye_w_s": card("m_eye_w_s"), "m_phase_first": card("m_phase_first"),
            "m_phase_last": card("m_phase_last"), "m_vos_pp": card("m_vos_pp"),
            "m_pw_analog_mw": card("m_pw_analog_mw"),
            "from_waveform": eye_height(wave, bits, phases["fixed"]),
        },
        "centred": {"phase_after_launch_s": centre,
                    "from_waveform": eye_height(wave, bits, centre)},
        "crossings": {"count": len(times), "first_from_waveform": w_first,
                      "last_from_waveform": w_last,
                      "first_minus_report": w_first - first,
                      "last_minus_report": w_last - last},
        "bathtub_ps_v": bath, "best_phase_ps": best[0], "best_height_v": best[1],
        "per_bit": table, "spreads": spreads, "amplitude_regression": regress,
        "waveform": {"path": str(trace_dirs[0].relative_to(run_dir)),
                     "sha256": sha256(trace_dirs[0]), "points": len(wave.t),
                     "vectors": len(wave.names)},
    }


def current_analysis(run_dir, leg, bits, centre, c_load=1e-12):
    """Sample main-slice drain and external load currents at the centred phase.
    Positive head and P steering currents enter TOP and the pad respectively.
    Positive tail and N steering currents leave BOT and the pad respectively.
    """
    raw = run_dir / leg / "sim" / "driver-tran" / "out-current" / "waveform.raw"
    if not raw.is_file():
        raise ValueError(f"{leg}: missing requested current capture {raw}")
    wave = Wave(raw)
    wave.require_coverage(WINDOW_START, WINDOW_STOP)

    def mos(name, model):
        return f"@m.{SLICE}{name}.m{model}[id]"

    rows = []
    for i in range(WIN_FIRST, WIN_LAST + 1):
        c = sample_time(i, centre)
        head = wave.at(mos("xmps", P5), c)
        tail = wave.at(mos("xmns", N5), c)
        pa, pb = wave.at(mos("xmspa", P1), c), wave.at(mos("xmspb", P1), c)
        na, nb = wave.at(mos("xmsna", N1), c), wave.at(mos("xmsnb", N1), c)
        i_rl = wave.at("@rl[i]", c)
        i_cp, i_cn = wave.at("@clp[i]", c), wave.at("@cln[i]", c)
        vd = wave.at("v(padp)", c) - wave.at("v(padn)", c)
        row = {
            "bit": i, "value": bits[i], "history": history(bits, i),
            "vd_v": round(vd, 6),
            "vos_v": round((wave.at("v(padp)", c) + wave.at("v(padn)", c)) / 2, 6),
            "head_a": round(head, 9), "tail_a": round(tail, 9),
            "on_p_a": round(pa if bits[i] else pb, 9), "off_p_a": round(pb if bits[i] else pa, 9),
            "on_n_a": round(nb if bits[i] else na, 9), "off_n_a": round(na if bits[i] else nb, 9),
            "load_resistor_a": round(i_rl, 9), "pad_cap_p_a": round(i_cp, 9),
            "pad_cap_n_a": round(i_cn, 9),
            "dvos_v_per_s": round((i_cp + i_cn) / (2 * c_load), 3),
            "partial_balance_p_a": round(pa - na - i_rl - i_cp, 9),
            "partial_balance_n_a": round(pb - nb + i_rl - i_cn, 9),
            "top_v": round(wave.at("v(xtx.xdrv.xsl_main.top)", c), 6),
            "bot_v": round(wave.at("v(xtx.xdrv.xsl_main.bot)", c), 6),
            "ngm_v": round(wave.at("v(xtx.xdrv.ngm)", c), 6),
            "pgm_v": round(wave.at("v(xtx.xdrv.pgm)", c), 6),
        }
        rows.append(row)
    def rng(key):
        values = [r[key] for r in rows]
        return {"min": min(values), "max": max(values)}
    amplitude = [abs(r["vd_v"]) for r in rows]
    regress = {}
    for key in ("head_a", "tail_a", "off_p_a", "off_n_a"):
        regress[f"|vd|~{key}"] = {"pearson_r": pearson(amplitude, [r[key] for r in rows])}
    for leg_key, x, y in (("head~top", "top_v", "head_a"), ("head~pgm", "pgm_v", "head_a"),
                          ("tail~ngm", "ngm_v", "tail_a"), ("tail~bot", "bot_v", "tail_a")):
        regress[leg_key] = {"pearson_r": pearson([r[x] for r in rows], [r[y] for r in rows])}
    return {
        "waveform": {"path": str(raw.relative_to(run_dir)), "sha256": sha256(raw),
                     "points": len(wave.t), "vectors": len(wave.names)},
        "signs": "Positive head current enters TOP and positive tail current leaves BOT. "
                 "Positive P steering currents enter their pads and positive N currents leave. "
                 "Positive RL flows from PADP to PADN. Positive CLP/CLN charge their pads.",
        "partial_balance": "Net current into each pad from the main slice's steering drain "
                           "currents, 100 ohm resistor and external 1 pF capacitor only. "
                           "P: SPA - SNA - RL - CLP. N: SPB - SNB + RL - CLN.",
        "ranges": {k: rng(k) for k in ("head_a", "tail_a", "off_p_a", "off_n_a",
                                       "partial_balance_p_a", "partial_balance_n_a")},
        "amplitude_regression": regress,
        "per_bit": rows,
    }


def cmd_analyse(args):
    run_dir = Path(args.out)
    bits = stimulus_bits(run_dir, "base")
    if bits != stimulus_bits(run_dir, "resized"):
        raise ValueError(f"base and resized stimulus sequences differ in {STIM_META}")
    legs = {leg: leg_analysis(run_dir, leg, bits) for leg in LEGS}
    paired = {}
    for label in ("fixed", "centred"):
        base, resized = legs["base"][label]["from_waveform"], legs["resized"][label]["from_waveform"]
        paired[label] = {
            "base_height_v": base["height_v"], "resized_height_v": resized["height_v"],
            "loss_v": base["height_v"] - resized["height_v"],
        }
    paired["fixed"]["report_height_v"] = {leg: legs[leg]["fixed"]["m_eye_h_v"]["value"] for leg in LEGS}
    paired["fixed"]["report_loss_v"] = (paired["fixed"]["report_height_v"]["base"]
                                        - paired["fixed"]["report_height_v"]["resized"])
    paired["centred_minus_fixed_report_loss_v"] = paired["centred"]["loss_v"] - paired["fixed"]["report_loss_v"]
    paired["centred_minus_fixed_waveform_loss_v"] = paired["centred"]["loss_v"] - paired["fixed"]["loss_v"]
    paired["width_change_s"] = legs["resized"]["fixed"]["m_eye_w_s"]["value"] - legs["base"]["fixed"]["m_eye_w_s"]["value"]
    paired["centre_shift_s"] = (legs["resized"]["centred"]["phase_after_launch_s"]
                                - legs["base"]["centred"]["phase_after_launch_s"])
    paired["fixed_sample_before_centre_s"] = {leg: legs[leg]["centred"]["phase_after_launch_s"]
                                              - legs[leg]["fixed"]["sample_after_launch_s"] for leg in LEGS}
    currents = None
    if args.current_probe:
        currents = {}
        for leg in LEGS:
            centre = legs[leg]["centred"]["phase_after_launch_s"]
            current = current_analysis(run_dir, leg, bits, centre)
            for trace_row, current_row in zip(legs[leg]["per_bit"], current["per_bit"], strict=True):
                for signal, key in (("differential", "vd"), ("common-mode", "vos")):
                    trace_v = trace_row[f"centred:{key}"]
                    current_v = current_row[f"{key}_v"]
                    if not abs(trace_v - current_v) <= PAD_VOLTAGE_TOLERANCE_V:
                        raise ValueError(f"{leg} bit {trace_row['bit']}: {signal} pad voltage "
                                         f"differs between the voltage trace ({trace_v:.6f} V) "
                                         f"and current capture ({current_v:.6f} V) "
                                         f"beyond the {PAD_VOLTAGE_TOLERANCE_V:g} V tolerance")
            currents[leg] = current
    result = {
        "what": "Paired single-condition nominal probe of the E9 eye height across the #166 "
                "driver resize (issue #343). SIMULATED, not measured: tt, 27 C, VCCD 1.80 V, "
                "VDDIO 3.30 V, 1 Gb/s PRBS-7, pre-emphasis off, 100 ohm across the pads and "
                "1 pF per side. Not a G75 grade; nothing here changes the fixed E9 convention.",
        "sample_phase_s": FIXED_PHASE, "ui_s": UI, "window_bits": [WIN_FIRST, WIN_LAST],
        "method": {
            "fixed": "the bench's own cards (m_eye_h_v, m_eye_w_s) from request-nominal-1g.json, "
                     "reproduced from the trace capture by linear interpolation at 860 ps after launch",
            "centred": "all settled bits sampled at the midpoint of the open interval from the latest "
                       "to the earliest zero crossing one UI later (10 ps solver grid, interpolated)",
            "spread": "max minus min of a signal's per-bit sample, split by the bit value",
        },
        "legs": legs, "paired": paired,
    }
    if currents is not None:
        result["current_probe"] = currents
    out = Path(args.output)
    out.parent.mkdir(parents=True, exist_ok=True)
    with open(out, "w") as stream:
        json.dump(result, stream, sort_keys=True, separators=(",", ":"))
        stream.write("\n")
    cmd_report(result)


def cmd_report(result):
    legs, paired = result["legs"], result["paired"]
    m = 1e3
    print("| Measure | Base | Resized | Signed change |")
    print("|---|---:|---:|---:|")
    rows = [
        ("E9 height at the fixed 860 ps, report card (mV)", lambda l: legs[l]["fixed"]["m_eye_h_v"]["value"] * m),
        ("E9 width at the fixed phase, report card (ps)", lambda l: legs[l]["fixed"]["m_eye_w_s"]["value"] * 1e12),
        ("Earliest settled crossing (UI)", lambda l: legs[l]["fixed"]["m_phase_first"]["value"]),
        ("Latest settled crossing (UI)", lambda l: legs[l]["fixed"]["m_phase_last"]["value"]),
        ("Midpoint of the open interval after launch (ps)", lambda l: legs[l]["centred"]["phase_after_launch_s"] * 1e12),
        ("Fixed sample before that midpoint (ps)", lambda l: (legs[l]["centred"]["phase_after_launch_s"] - legs[l]["fixed"]["sample_after_launch_s"]) * 1e12),
        ("E9 height at the centred phase, from the capture (mV)", lambda l: legs[l]["centred"]["from_waveform"]["height_v"] * m),
        ("Best height over 500-1000 ps (mV)", lambda l: legs[l]["best_height_v"] * m),
        ("E4 dynamic V_OS(PP), report card (V)", lambda l: legs[l]["fixed"]["m_vos_pp"]["value"]),
    ]
    for label, get in rows:
        b, r = get("base"), get("resized")
        print(f"| {label} | {b:.4f} | {r:.4f} | {r - b:+.4f} |")
    print()
    print(f"Centred loss {paired['centred']['loss_v'] * m:.4f} mV")
    print(f"Fixed report-card loss {paired['fixed']['report_loss_v'] * m:.4f} mV, "
          f"centred minus fixed {paired['centred_minus_fixed_report_loss_v'] * m:+.4f} mV")
    print(f"Fixed interpolated loss {paired['fixed']['loss_v'] * m:.4f} mV, "
          f"centred minus fixed {paired['centred_minus_fixed_waveform_loss_v'] * m:+.4f} mV")
    for leg in LEGS:
        c = legs[leg]["centred"]["from_waveform"]
        f = legs[leg]["fixed"]["from_waveform"]
        print(f"{leg}: fixed low one bit {f['low_one']['bit']} {f['low_one']['value_v'] * m:.2f} mV, high zero bit {f['high_zero']['bit']} {f['high_zero']['value_v'] * m:.2f} mV; "
              f"centred low one bit {c['low_one']['bit']} {c['low_one']['value_v'] * m:.2f} mV, high zero bit {c['high_zero']['bit']} {c['high_zero']['value_v'] * m:.2f} mV; "
              f"spread of |vd| at centre {min(abs(legs[leg]['per_bit'][k]['centred:vd']) for k in range(127)) * m:.1f}-{max(abs(legs[leg]['per_bit'][k]['centred:vd']) for k in range(127)) * m:.1f} mV")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    sub = parser.add_subparsers(dest="command", required=True)
    p = sub.add_parser("prepare")
    p.add_argument("--out", required=True)
    p.add_argument("--base-rev", default="d714b3c")
    p.add_argument("--resized-rev", default="12b9e38")
    p.add_argument("--pdk-root", help="PDK root for all captures (default: $PDK_ROOT or ~/.ciel)")
    p.set_defaults(func=cmd_prepare)
    p = sub.add_parser("run")
    p.add_argument("out")
    p.add_argument("--current-probe", action="store_true")
    p.set_defaults(func=cmd_run)
    p = sub.add_parser("analyse")
    p.add_argument("out")
    p.add_argument("output")
    p.add_argument("--current-probe", action="store_true")
    p.set_defaults(func=cmd_analyse)
    args = parser.parse_args(argv)
    return args.func(args) or 0


if __name__ == "__main__":
    sys.exit(main())
