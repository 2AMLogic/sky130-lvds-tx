"""Estimate the dout flops' clock-to-output delay at corners without committed SDF."""

import argparse
import os
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
FLOW = HERE / "../../flow/serializer"
CELL = "sky130_fd_sc_hd__dfxtp_1"
FLOPS = {"dout[0]": "_116_", "dout[1]": "_117_"}
SDF = {"ss_n40C_1v76": "serializer_routed.ss_n40C_1v76.sdf",
       "ff_n40C_1v95": "serializer_routed.ff_n40C_1v95.sdf"}
SLEWS = [x / 1000 for x in range(5, 205, 5)]
CAPS = [x / 1000 for x in range(0, 60)]


def tables(block):
    out = {}
    for m in re.finditer(r'\b(cell_rise|cell_fall)\s*\(\s*"?\w+"?\s*\)\s*\{(.*?)\n\s*\}', block, re.S):
        name, body = m.group(1), m.group(2)
        i1 = [float(x) for x in re.search(r'index_1\("([^"]+)"\)', body).group(1).split(",")]
        i2 = [float(x) for x in re.search(r'index_2\("([^"]+)"\)', body).group(1).split(",")]
        raw = re.search(r'values\((.*)\)\s*;?\s*$', body, re.S).group(1)
        vals = [float(x) for x in raw.replace('"', "").replace("\\", "").replace("\n", " ").split(",")]
        out[name] = (i1, i2, [vals[k * len(i2):(k + 1) * len(i2)] for k in range(len(i1))])
    return out


def liberty_corner(text, cell=CELL):
    start = text.index(f'cell ("{cell}")')
    stop = text.find("\n    cell (", start + 1)
    cell_block = text[start:stop if stop > 0 else len(text)]
    if 'pin ("Q")' not in cell_block:
        return {}
    pin = cell_block.index('pin ("Q")')
    return tables(cell_block[pin:])


def interp(table, slew, cap):
    i1, i2, rows = table

    def locate(axis, value):
        if value <= axis[0]:
            return 0, 0.0
        if value >= axis[-1]:
            return len(axis) - 2, 1.0
        for k in range(len(axis) - 1):
            if axis[k] <= value <= axis[k + 1]:
                return k, (value - axis[k]) / (axis[k + 1] - axis[k])

    a, fa = locate(i1, slew)
    b, fb = locate(i2, cap)
    low = rows[a][b] + fb * (rows[a][b + 1] - rows[a][b])
    high = rows[a + 1][b] + fb * (rows[a + 1][b + 1] - rows[a + 1][b])
    return low + fa * (high - low)


def fit(corner, rise, fall):
    best = None
    for slew in SLEWS:
        for cap in CAPS:
            err = (interp(corner["cell_rise"], slew, cap) - rise) ** 2
            err += (interp(corner["cell_fall"], slew, cap) - fall) ** 2
            if best is None or err < best[0]:
                best = (err, slew, cap)
    return best[1:]


def sdf_delay(text, instance):
    block = re.search(r'\(INSTANCE ' + re.escape(instance) + r'\)(.*?)(?=\(INSTANCE|\Z)', text, re.S)
    path = re.search(r'\(IOPATH CLK Q \(([\d.]+):[\d.]+:[\d.]+\) \(([\d.]+):[\d.]+:[\d.]+\)\)', block.group(1))
    return float(path.group(1)), float(path.group(2))


def estimates(lib_dir, flow=FLOW):
    fitted = {}
    for corner, name in SDF.items():
        sdf = (flow / name).read_text()
        lib = liberty_corner((lib_dir / f"sky130_fd_sc_hd__{corner}.lib").read_text())
        for port, flop in FLOPS.items():
            rise, fall = sdf_delay(sdf, flop)
            slew, cap = fit(lib, rise, fall)
            yield "sdf", corner, port, rise, fall, slew, cap
            fitted[port] = slew, cap
    for corner in ("ss_n40C_1v60", "ss_100C_1v60", "tt_025C_1v80", "tt_100C_1v80",
                   "ff_n40C_1v95", "ff_100C_1v95"):
        lib = liberty_corner((lib_dir / f"sky130_fd_sc_hd__{corner}.lib").read_text())
        for port, (slew, cap) in fitted.items():
            yield "liberty", corner, port, interp(lib["cell_rise"], slew, cap), interp(lib["cell_fall"], slew, cap), slew, cap


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--lib-dir", type=Path,
                        default=Path(os.environ.get("PDK_ROOT", Path.home() / ".ciel"))
                        / "sky130A/libs.ref/sky130_fd_sc_hd/lib")
    args = parser.parse_args()
    rows = list(estimates(args.lib_dir))
    print("Committed SDF clock-to-Q, and the Liberty point that reproduces it")
    print("corner          port     rise_ps fall_ps  clock_slew_ps load_fF")
    for kind, corner, port, rise, fall, slew, cap in rows:
        if kind == "sdf":
            print(f"{corner:15s} {port:8s} {rise * 1e3:7.1f} {fall * 1e3:7.1f} {slew * 1e3:14.0f} {cap * 1e3:7.0f}")
    print("Liberty clock-to-Q at the same point (estimate; no SDF is committed at these corners)")
    print("corner          port     rise_ps fall_ps")
    for kind, corner, port, rise, fall, _, _ in rows:
        if kind == "liberty":
            print(f"{corner:15s} {port:8s} {rise * 1e3:7.1f} {fall * 1e3:7.1f}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
