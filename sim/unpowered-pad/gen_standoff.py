#!/usr/bin/env python3
"""Generate request-standoff.json, the row-P4c per-device bench (issue #278).

Row P4c (`DR-013`) reads the reverse current of every pad-facing junction to
the grounded substrate at the P4 stimulus's endpoint: both pads at 2.4 V, the
rails at 0 V. The pad ammeter alone cannot attribute its current to a device,
so the request reads each device's own ngspice vectors, then checks the sum of
the per-terminal currents against the ammeter (`ires_*`, graded): a closure
that holds is what makes the per-device readings an attribution of the
measured pad current rather than model-internal numbers.

The device table below is the one place the pad-attached devices are listed.
test_gen_standoff.py derives the same list from design/lvds_tx_analog.spice
and fails while the two disagree. The request is byte-reproducible:

  python3 sim/unpowered-pad/gen_standoff.py

Run it from anywhere; the path resolves beside this script. Edit the table or
a limit here, then regenerate.

The dump is json.dumps(obj, indent=2, ensure_ascii=False) plus a newline, the
format the other requests in this directory round-trip through.
"""

import json
from pathlib import Path
from typing import NamedTuple

HERE = Path(__file__).resolve().parent
TARGET = HERE / "request-standoff.json"

NETLIST = "tb_standoff.spice"
SPEC_ROW = "P4c"
#: Row P4c limit per junction: the junction current, positive when reverse,
#: stays within +/- this (`DR-013` decision 1).
JUNCTION_LIMIT_A = 1e-6
#: Closure limit per pad: the ammeter minus the per-terminal sum.
CLOSURE_LIMIT_A = 1e-10

#: Instance name of the design top level in tb_unpowered.spice.
DUT = "xtb"
#: The four drv_slice instances of the driver, widest first.
SLICES = ("main", "e0", "e1a", "e1b")
#: Slice side -> (pad suffix, pad-cell instance suffix, pad ammeter source).
PADS = {"a": ("p", "p", "vamp"), "b": ("n", "n", "vamn")}

NFET = "sky130_fd_pr__nfet_01v8"
PFET = "sky130_fd_pr__pfet_01v8"
PFET5 = "sky130_fd_pr__pfet_g5v0d10v5"
ESD = "sky130_fd_pr__esd_nfet_g5v0d10v5"
DIODE = "sky130_fd_pr__diode_pw2nd_11v0"


class Device(NamedTuple):
    """A device with a terminal on a pad.

    `path` is the instance path below the DUT and `model` the PDK wrapper it
    instantiates. `terminal` is the wrapper terminal wired to `pad`. `tag`
    suffixes the measurements of a graded junction; a device reported only
    inside a sum has none.
    """

    path: str
    model: str
    pad: str
    terminal: str
    tag: str = ""

    @property
    def kind(self):
        """nfet, pfet or diode, read from the wrapper's name."""
        if "diode" in self.model:
            return "diode"
        return "nfet" if "nfet" in self.model else "pfet"

    @property
    def stem(self):
        """Prefix of the device's ngspice instance vectors. A wrapper instance
        X<name> holds one element: m<name>.m<model> for a MOSFET, d<name>.d0
        for the diode."""
        if self.kind == "diode":
            return f"@d.{DUT}.{self.path}.d0"
        return f"@m.{DUT}.{self.path}.m{self.model}"

    def current(self, *params):
        return [f"{self.stem}[{param}]" for param in params]

    def vectors(self):
        """The instance vectors the two currents below read."""
        if self.kind == "nfet":
            return self.current("id", "ibd", "isub")
        if self.kind == "pfet":
            return self.current("id", "ibd" if self.terminal == "drain" else "ibs")
        return self.current("id")

    def terminal_current(self):
        """Current the device draws from the pad, from its vectors.

        Checked against a 0 V ammeter in every lead of each device class at
        this operating point (standalone decks, ngspice-47): `id` is the
        channel current into the drain, `ibd`/`ibs` are junction currents,
        positive when forward-biased, and `isub` the impact-ionisation
        current, which enters at the drain and leaves at the bulk. A PMOS
        draws no `isub` from the pad, its highest-potential terminal here.
        """
        if self.kind == "diode":
            return f"-{self.stem}[id]"
        if self.kind == "nfet":
            return " - ".join(self.current("id", "ibd")) + f" + {self.stem}[isub]"
        return " - ".join(
            self.current("id", "ibd" if self.terminal == "drain" else "ibs")
        )

    def junction_current(self):
        """The junction's own current, positive when reverse-biased."""
        return f"-{self.stem}[{'id' if self.kind == 'diode' else 'ibd'}]"


def junction_devices():
    """The twelve pad-facing junctions row P4c grades.

    XMSNA/XMSNB and XMESD put an n+ drain on the pad. XD1 is the pad-to-VSSIO
    diode: its pad-side terminal is the cathode (the p-well), the junction a
    positive pad reverse-biases.
    """
    table = []
    for side, (pad, cell, _) in PADS.items():
        for slice_ in SLICES:
            table.append(
                Device(
                    path=f"xdrv.xsl_{slice_}.xmsn{side}",
                    model=NFET,
                    pad=pad,
                    terminal="drain",
                    tag=f"{slice_}_{side}",
                )
            )
        table.append(
            Device(
                path=f"xpad{cell}.xmesd",
                model=ESD,
                pad=pad,
                terminal="drain",
                tag=f"esd_{pad}",
            )
        )
        table.append(
            Device(
                path=f"xpad{cell}.xd1",
                model=DIODE,
                pad=pad,
                terminal="cathode",
                tag=f"d1_{pad}",
            )
        )
    return table


def leakage_devices():
    """The PMOS devices that draw pad current with no substrate junction on the
    pad. Row P4c does not grade them; the closure sums them so the per-junction
    readings account for the whole pad current.
    """
    table = []
    for side, (pad, _, _) in PADS.items():
        for slice_ in SLICES:
            base = f"xdrv.xsl_{slice_}"
            table.append(
                Device(path=f"{base}.xmsp{side}", model=PFET, pad=pad, terminal="drain")
            )
            for name in (f"xmbt{side}", f"xmgt2{side}", f"xmqt{side}", f"xmwp{side}"):
                table.append(
                    Device(
                        path=f"{base}.{name}", model=PFET5, pad=pad, terminal="source"
                    )
                )
    return table


def render():
    """Return the request bytes."""
    saves = []
    measurements = []

    def need(*vectors):
        for vector in vectors:
            if vector not in saves:
                saves.append(vector)

    def add(name, expr, unit="A", limit=None):
        entry = {"name": name, "expr": expr, "unit": unit}
        if limit is not None:
            entry["limits"] = {"min": -limit, "max": limit}
            entry["spec_row"] = SPEC_ROW
        measurements.append(entry)

    junctions = junction_devices()
    leakage = leakage_devices()
    for device in junctions + leakage:
        need(*device.vectors())

    for device in junctions:
        add(f"ir_{device.tag}", device.junction_current(), limit=JUNCTION_LIMIT_A)
        if device.kind == "nfet":
            add(f"it_{device.tag}", device.terminal_current())

    for side, (pad, _, ammeter) in PADS.items():
        add(
            f"insub_{pad}",
            " + ".join(
                f"ir_{d.tag}" if d.kind == "diode" else f"it_{d.tag}"
                for d in junctions
                if d.pad == pad
            ),
        )
        add(f"ipad{pad}", f"i({ammeter})")
        for slice_ in SLICES:
            add(
                f"ipmos_{slice_}_{side}",
                " + ".join(
                    d.terminal_current()
                    for d in leakage
                    if d.pad == pad and f"xsl_{slice_}." in d.path
                ),
            )
        add(
            f"isum_{pad}",
            f"insub_{pad} + "
            + " + ".join(f"ipmos_{slice_}_{side}" for slice_ in SLICES),
        )
        add(f"ires_{pad}", f"ipad{pad} - isum_{pad}", limit=CLOSURE_LIMIT_A)
        add(f"irest_{pad}", f"ipad{pad} - insub_{pad}")

    for name, node in (
        ("vpadp", "PADP"),
        ("vpadn", "PADN"),
        ("vvccd", "VCCD"),
        ("vvddio", "VDDIO"),
        ("vvssio", "VSSIO"),
        ("vbot_main", "xtb.xdrv.xsl_main.bot"),
        ("vgna", "xtb.GNA"),
        ("vxna", "xtb.XNA"),
    ):
        add(name, f"v({node})", unit="V")

    request = {
        "netlist": NETLIST,
        "netlist_source": "schematic",
        "models": {"pdk": "sky130A", "lib": "libs.tech/ngspice/sky130.lib.spice"},
        "corners": {
            "process": ["tt", "sf", "ff", "ss", "fs"],
            "temperature_c": [-40, 125],
        },
        "analysis": {"kind": "op", "args": ""},
        "measurements": measurements,
        "options": {
            "timeout_s": 120,
            "stage_model_inputs": True,
            "ngspice_init": ["set wnflag=1"],
            "save_vectors": saves,
            "fail_on_diagnostic": ["nonconvergence"],
            "node_voltage_bounds": {"min": -3.63, "max": 3.63},
        },
    }
    return (json.dumps(request, indent=2, ensure_ascii=False) + "\n").encode("utf-8")


def main():
    TARGET.write_bytes(render())
    request = json.loads(render())
    print(
        f"wrote {TARGET.name}: {len(request['measurements'])} measurements, "
        f"{len(request['options']['save_vectors'])} save vectors"
    )


if __name__ == "__main__":
    main()
