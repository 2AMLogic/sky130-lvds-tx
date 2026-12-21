"""Well ties and supply connections of the stage-3 blocks, read from the GDS alone.

`klt lvs` compares each routed block with its netlist
(verification/README.md, item 4). This is the second, independent check that
issue #180 asks for the DR-010 isolation wells: it walks the drawn metal
itself (tap, li1, met1 to met5, each via layer joining its two metals) and,
for every device the block's netlist names, finds which labelled rails its
tap ring and its terminals reach. It also checks the drawn n-well islands.
The inputs are the GDS and the SPICE cards.

The contract, per block (`ddr_mux`, `predriver`):

  * the labelled nets that are supply rails or floating wells are pairwise on
    different islands (in the predriver: VCCD, VSSIO, PWM, PWE, PWN, PWX), and
    every floating well the netlist names carries a label;
  * every MOS body (the tap ring of its leaf) reaches exactly its card's bulk
    net;
  * every PMOS tap overlaps drawn n-well, and each n-well island connects
    PMOS taps for at most one bulk net;
  * every D/G/S terminal reaches exactly its card's net when that net is a
    rail or a well. Signal terminals may be unconnected and may reach only
    their own net among labelled nets;
  * every netlist device is placed at least once.

Run from the repository root with the pinned klayout module:

    .venv/bin/python verification/signoff/check-pad-well-ties.py [GDS]

Exit 1 on any violation. The negative controls at the end run on in-memory
copies of the layout and must each fail the check; a control that passes is
reported as a failure too. For the LVS negative control (verification/README.md,
item 4) the same short can be written to a file:

    .venv/bin/python verification/signoff/check-pad-well-ties.py --short OUT.gds PWM PWE
"""

import re
import sys

import pya

GDS = "layout/sky130_lvds_tx_driver_pad.gds"
BLOCKS = {"ddr_mux": "design/ddr_mux/ddr_mux.spice", "predriver": "design/predriver/predriver.spice"}
RAILS = ("VCCD", "VSSIO")  # what the stage-3 blocks draw as supplies
# conductor layers bottom to top; VIAS[i] joins STACK[i] and STACK[i + 1]
STACK = [("tap", (65, 44)), ("li1", (67, 20)), ("met1", (68, 20)), ("met2", (69, 20)),
         ("met3", (70, 20)), ("met4", (71, 20)), ("met5", (72, 20))]
VIAS = [(66, 44), (67, 44), (68, 44), (69, 44), (70, 44), (71, 44)]
TAP, LI1, MET3 = "tap", "li1", "met3"
LABEL = (70, 5)  # met3 label: block pins and floating-well names
NWELL = (64, 20)
TERMINAL = re.compile(r"\.U\d+_([DGS])$")


class Fail(Exception):
    pass


def cards(path):
    """({device: (D, G, S, B, 'p' | 'n')}, ports) of a flat block netlist."""
    lines = []
    for raw in open(path).read().splitlines():
        if raw.startswith("+") and lines:
            lines[-1] += " " + raw[1:]
        elif raw.strip() and not raw.startswith("*"):
            lines.append(raw.strip())
    devs, ports = {}, []
    for ln in lines:
        tok = ln.split()
        if tok[0].lower() == ".subckt":
            ports = [t for t in tok[2:] if "=" not in t]
        elif tok[0][0] in "Xx":
            model = next((i for i, t in enumerate(tok) if t.startswith("sky130_fd_pr__")), None)
            if model != 5:
                raise Fail("%s: %s is not a flat D G S B MOS card" % (path, tok[0]))
            if "pfet" in tok[5]:
                kind = "p"
            elif "nfet" in tok[5]:
                kind = "n"
            else:
                raise Fail("%s: %s is not a MOS model" % (path, tok[5]))
            devs[tok[0]] = (tok[1], tok[2], tok[3], tok[4], kind)
    if not devs:
        raise Fail("%s lists no device" % path)
    return devs, ports


def flood(cond, via, layer, seed):
    """{layer: Region} of the conductor polygons that `seed` (a Region on `layer`) reaches.

    Shapes on one layer are connected when they touch (merged); two layers
    are joined only by a via shape that overlaps both. The area stops growing
    exactly when nothing new is reached."""
    reach = {name: pya.Region() for name in cond}
    reach[layer] = cond[layer].overlapping(seed)
    while True:
        area = sum(r.area() for r in reach.values())
        for i, v in enumerate(via):
            a, b = STACK[i][0], STACK[i + 1][0]
            reach[b] = reach[b] | cond[b].overlapping(v.overlapping(reach[a]))
            reach[a] = reach[a] | cond[a].overlapping(v.overlapping(reach[b]))
        if sum(r.area() for r in reach.values()) == area:
            return reach


def block_labels(ly, cell):
    """[(name, x, y)] of the met3 label texts the block cell draws."""
    out = []
    for sh in cell.shapes(ly.layer(*LABEL)).each():
        if sh.is_text():
            out.append((sh.text_string, sh.text_trans.disp.x, sh.text_trans.disp.y))
    return sorted(out)


def short(ly, blk, a, b):
    """Join the labelled rails of nets a and b of block blk with a met3 path."""
    cell = ly.cell("sky130_lvds_tx_" + blk)
    lab = dict((n, (x, y)) for n, x, y in block_labels(ly, cell))
    (ax, ay), (bx, by) = lab[a], lab[b]
    w = 190  # half width of the path, 0.19 um
    m3 = cell.shapes(ly.layer(*(70, 20)))
    m3.insert(pya.Box(min(ax, bx), ay - w, max(ax, bx), ay + w))
    m3.insert(pya.Box(bx - w, min(ay, by), bx + w, max(ay, by)))


def check_block(ly, blk, path):
    """Raise Fail listing every violation of the contract in block blk; return a summary."""
    want, ports = cards(path)
    wells = sorted({c[3] for c in want.values() if c[4] == "p" and c[3] not in ports and c[3] not in RAILS})
    tied = set(RAILS) | set(wells)
    cell = ly.cell("sky130_lvds_tx_" + blk)
    cond = {name: pya.Region(cell.begin_shapes_rec(ly.layer(*l))).merged() for name, l in STACK}
    via = [pya.Region(cell.begin_shapes_rec(ly.layer(*l))).merged() for l in VIAS]
    labels, bad = block_labels(ly, cell), []
    pos = {}
    for name, x, y in labels:
        if name in pos:
            bad.append("%s: label drawn more than once" % name)
        pos[name] = (x, y)
    for n in sorted(tied):
        if n not in pos:
            bad.append("%s: no label for this %s" % (n, "rail" if n in RAILS else "floating well"))
    reach = {}
    for name, x, y in labels:
        r = flood(cond, via, MET3, pya.Region(pya.Box(x - 1, y - 1, x + 1, y + 1)))
        if r[MET3].is_empty():
            bad.append("%s: its label has no met3 under it" % name)
        reach[name] = r
    for a in sorted(tied):
        for b in sorted(tied):
            if a < b and a in pos and b in pos:
                x, y = pos[b]
                if not reach[a][MET3].overlapping(pya.Region(pya.Box(x - 1, y - 1, x + 1, y + 1))).is_empty():
                    bad.append("%s and %s are one island" % (a, b))

    def reached(layer, seed):
        """Names of the labelled nets whose island contains `seed` (a Region on `layer`)."""
        return {n for n, r in reach.items() if not r[layer].overlapping(seed).is_empty()}

    def judge(dev, what, cnet, on):
        if cnet in tied and on != {cnet}:
            bad.append("%s %s: on %s, expected only %s" % (dev, what, "/".join(sorted(on)) or "no labelled net", cnet))
        elif cnet not in tied and not on <= {cnet}:
            bad.append("%s %s: net %s touches %s" % (dev, what, cnet, "/".join(sorted(on - {cnet}))))

    tap, li1 = ly.layer(*(65, 44)), ly.layer(*(67, 20))
    nwell = pya.Region(cell.begin_shapes_rec(ly.layer(*NWELL))).merged()
    nwell_taps = {}
    placed, bodies = {}, {}
    for inst in cell.each_inst():
        leaf = inst.cell
        if inst.is_regular_array() or not leaf.name.startswith(blk + "_") or leaf.name[len(blk) + 1:] not in want:
            bad.append("%s: instance of %s is not a device of %s" % (blk, leaf.name, path))
            continue
        dev = leaf.name[len(blk) + 1:]
        d, g, s, bulk, kind = want[dev]
        placed[dev] = placed.get(dev, 0) + 1
        tr = inst.trans
        seeds = {}
        for sh in leaf.shapes(li1).each():
            m = TERMINAL.search(sh.text_string) if sh.is_text() else None
            if m and sh.text_string[:m.start()] == dev:
                at = sh.text_trans.disp
                p = tr * pya.Point(at.x, at.y)  # a Point is moved by the instance; a Vector is not
                seeds.setdefault(m.group(1), pya.Region()).insert(pya.Box(p.x - 1, p.y - 1, p.x + 1, p.y + 1))
        for term, cnet in (("D", d), ("G", g), ("S", s)):
            if term not in seeds:
                bad.append("%s: no %s terminal label in %s" % (dev, term, leaf.name))
                continue
            if cond[LI1].overlapping(seeds[term]).is_empty():
                bad.append("%s: its %s label has no li1 under it" % (dev, term))
                continue
            judge(dev, term, cnet, reached(LI1, seeds[term]))
        ring = pya.Region(leaf.begin_shapes_rec(tap)).merged()
        if ring.is_empty():
            bad.append("%s: %s draws no tap ring, so its body is not tied" % (dev, leaf.name))
            continue
        ring.transform(tr)
        on = reached(TAP, ring)
        if bulk not in tied:
            bad.append("%s: body net %s is neither a supply rail nor a floating well" % (dev, bulk))
        judge(dev, "body", bulk, on)
        bodies[bulk] = bodies.get(bulk, 0) + 1
        if kind == "p":
            if nwell.overlapping(ring).is_empty():
                bad.append("%s body: tap ring has no n-well under it" % dev)
            nwell_taps.setdefault(bulk, pya.Region()).insert(ring)
    for polygon in nwell.each():
        island = pya.Region(polygon)
        nets = sorted(net for net, taps in nwell_taps.items() if not island.overlapping(taps).is_empty())
        if len(nets) > 1:
            bad.append("n-well island joins %s at %s" % ("/".join(nets), polygon.bbox()))
    for dev in sorted(set(want) - set(placed)):
        bad.append("%s: in %s but not placed" % (dev, path))
    if bad:
        raise Fail("%s:\n  %s" % (blk, "\n  ".join(bad)))
    return ("%d devices; %s pairwise separate through metal and n-well; bodies %s; "
            "bodies and rail/well terminals reach their expected nets; "
            "signal terminals reach no unexpected labelled nets") % (
        len(placed), "/".join(sorted(tied)),
        ", ".join("%s %d" % kv for kv in sorted(bodies.items())))


def read(path=None):
    ly = pya.Layout()
    ly.read(path or GDS)
    return ly


def main(argv):
    if argv[1:2] == ["--short"]:
        if len(argv) not in (5, 6):
            raise SystemExit(__doc__)
        blk = argv[5] if len(argv) == 6 else "predriver"
        ly = read()
        short(ly, blk, argv[3], argv[4])
        ly.write(argv[2])
        print("wrote %s: %s and %s joined by a met3 path in sky130_lvds_tx_%s" % (argv[2], argv[3], argv[4], blk))
        return 0
    source = argv[1] if len(argv) == 2 and argv[1] not in ("-h", "--help") else None
    if len(argv) > 2 or (argv[1:] and source is None):
        raise SystemExit(__doc__)
    ly = read(source)

    def fails(blk, mutate, *names):
        """mutate a fresh copy; the check must fail naming every one of `names`."""
        scratch = read(source)
        mutate(scratch)
        try:
            check_block(scratch, blk, BLOCKS[blk])
        except Fail as exc:
            msg = str(exc)
            missing = [n for n in names if n not in msg]
            if missing:
                raise Fail("negative control did not name %s:\n%s" % (", ".join(missing), msg)) from exc
            print("  control: %s" % msg.splitlines()[1].strip())
        else:
            raise Fail("negative control passed: the check does not catch %s" % " ".join(names))

    def drop_instance(scratch):
        cell = scratch.cell("sky130_lvds_tx_predriver")
        for inst in list(cell.each_inst()):
            if inst.cell.name == "predriver_XMTP_3pma":
                cell.erase(inst)

    def swap_labels(scratch):
        cell = scratch.cell("sky130_lvds_tx_predriver")
        texts = scratch.layer(*LABEL)
        for sh in list(cell.shapes(texts).each()):
            if sh.is_text() and sh.text_string in ("PWM", "PWE"):
                cell.shapes(texts).replace(sh, pya.Text("PWE" if sh.text_string == "PWM" else "PWM", sh.text_trans))

    def bridge_nwell(scratch):
        cell = scratch.cell("sky130_lvds_tx_predriver")
        # Bridge the n-wells of XMWP_PWM_GPB and XMWV_PWE_XPA (coordinates in DBU).
        cell.shapes(scratch.layer(*NWELL)).insert(pya.Box(10000, 96500, 17010, 96800))

    try:
        for blk, path in BLOCKS.items():
            print("%s: %s" % (blk, check_block(ly, blk, path)))
        print("negative controls (each must fail):")
        fails("predriver", lambda s: short(s, "predriver", "PWM", "PWE"), "PWM", "PWE")
        fails("predriver", lambda s: short(s, "predriver", "PWM", "VCCD"), "PWM", "VCCD")
        fails("predriver", bridge_nwell, "n-well island joins PWE/PWM")
        fails("predriver", swap_labels, "XMTP_3pma", "PWM", "PWE")
        fails("predriver", drop_instance, "XMTP_3pma")
    except Fail as exc:
        print("check-pad-well-ties: %s" % exc, file=sys.stderr)
        return 1
    print("well ties and supply connections hold in %d blocks, and each negative control fails" % len(BLOCKS))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
