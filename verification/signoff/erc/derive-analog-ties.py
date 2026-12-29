"""Write the analog supply spec's `ties[]` from the pad generator's n-well selectors.

`layout/gen_driver_pad.py` names every PMOS leaf's n-well by the net its bulk
rail carries and says whether that net is routed (the GEN_WELL_SIDECAR JSON:
one absolute box per drawn well shape), and lists the two pad cells'
deep-n-well rings. This turns that into one `ties[]` entry per n-well class,
so `klt erc` grades the taps of every drawn well, then checks the result
against the GDS itself: each selector box must be exactly one merged n-well
shape of the top cell, and the declared classes must partition the n-well
layer, leaving nothing unaccounted for.

A floating well is routed in `layout/gen_driver_pad.py` before it is declared
here: a floating well whose bulk rails are not routed (a placement-only block)
has one island per leaf, so a tie for it would report every leaf but the
labelled one. Now that the predriver's DR-010 wells are routed, an unrouted
floating well is a gap in the generator and not a state the spec tolerates: it
fails here, naming its block. The pad body is three classes of its own,
as the stock frame draws it: the p-tub inside each deep n-well (64/18) and
the p-substrate outside every well are tied to VSSIO, and the deep n-well's
n-well ring to VDDIO (the bands the frame labels VSSA, VSSIO and VDDA; DR-002
gives this design VCCD, VDDIO and VSSIO only).

Run from the repository root, after regenerating the GDS with
GEN_WELL_SIDECAR set:

    .venv/bin/python verification/signoff/erc/derive-analog-ties.py WELLS_JSON SPEC [--check]

Without --check the spec file is rewritten in place; with it, the file is
compared and a drift exits 1 (the committed spec must match the GDS).
"""

import json
import sys

import pya

LAYOUT = "layout/sky130_lvds_tx_driver_pad.gds"
TOP = "sky130_lvds_tx_driver_pad"
RAILS = ("VCCD", "VDDIO")
NWELL, DNW, TAP, PPLUS = (64, 20), (64, 18), "65/44", "94/20"
# Where each floating well comes from, by the net's own name (the driver's
# keep their slice path: xsl_main/WELL).
WELL_RECORDS = {"WELL": "DR-008", "XMPW": "DR-008", "PWM": "DR-010", "PWE": "DR-010",
                "PWN": "DR-010 section 6 follow-up", "PWX": "DR-010 section 6 follow-up"}


def top_region(layout, top, layer):
    return pya.Region(top.begin_shapes_rec(layout.find_layer(*layer))).merged()


def um(layout, box):
    return [round(v * layout.dbu, 3) for v in (box.left, box.bottom, box.right, box.top)]


def tie(name, comment, net, **well):
    """One ties[] entry; `tap` narrows the tap by an implant where the well edge carries another class's tap."""
    tap = well.pop("tap", TAP)
    entry = {"name": name, "_comment": comment, "well_layer": None, "tap_layer": TAP,
             "connect_to": "li1", "net": net}
    if tap == TAP:
        entry["tap_is_dedicated"] = True
    else:
        entry["tap_requires"] = [tap]
    return dict(entry, **well)


def box_region(layout, box):
    return pya.Region(pya.Box(*(round(v / layout.dbu) for v in box)))


def build_ties(sidecar):
    """One tie per n-well class: the two rails, then every floating well."""
    classes = {}
    for well in sidecar["wells"]:
        classes.setdefault(well["net"], []).append(well)
    ties = []
    for net in RAILS:
        ties.append(tie("nwell_%s" % net.lower(), "PMOS bodies on %s, one box per leaf well that carries them" % net,
                        net, well_layer="%d/%d" % NWELL, well_requires_boxes=sorted(w["box"] for w in classes[net])))
    for net in sorted(classes):
        if net in RAILS:
            continue
        wells = classes[net]
        unrouted = sorted({w["block"] for w in wells if not w["routed"]})
        if unrouted:
            raise SystemExit("floating well %s is not routed in %s: route it in layout/gen_driver_pad.py before declaring its tie"
                             % (net, ", ".join(unrouted)))
        record = WELL_RECORDS.get(net.rsplit("/", 1)[-1])
        if record is None:
            raise SystemExit("floating well %s has no entry in WELL_RECORDS" % net)
        ties.append(tie("nwell_%s" % net.replace("/", "_"),
                        "%s floating well %s, tied to its own labelled rail" % (record, net),
                        net, well_layer="%d/%d" % NWELL, well_requires_boxes=sorted(w["box"] for w in wells)))
    ties.append(tie("pad_dnw_ring_vddio", "n-well ring around each pad cell's deep n-well (the frame's VDDA band), tied to VDDIO",
                    "VDDIO", well_layer="%d/%d" % NWELL, well_requires_boxes=sidecar["pad_rings"]))
    ties.append(tie("pad_ptub_vssio", "p-tub inside each pad cell's deep n-well (the frame's VSSA band), tied to VSSIO; p+ taps only (tap and psdm), because the deep n-well's edge also carries the ring's n+ taps",
                    "VSSIO", tap=PPLUS, well_layer="%d/%d" % DNW))
    ties.append(tie("substrate_vssio", "p-substrate outside every n-well and deep n-well, pad pair included",
                    "VSSIO", well_complement_of=["%d/%d" % NWELL, "%d/%d" % DNW]))
    return ties


def check_ties(layout, top, ties):
    """Each selector box is exactly one merged n-well shape, and together they cover the layer."""
    wells = top_region(layout, top, NWELL)
    claimed = pya.Region()
    for entry in ties:
        for box in entry.get("well_requires_boxes", []):
            hit = wells.interacting(box_region(layout, box))
            if hit.count() != 1 or um(layout, hit.bbox()) != box:
                raise SystemExit("%s: box %s selects %d well shapes" % (entry["name"], box, hit.count()))
            if not (claimed & hit).is_empty():
                raise SystemExit("%s: box %s is claimed twice" % (entry["name"], box))
            claimed += hit
    left = wells - claimed
    if not left.is_empty():
        raise SystemExit("%d n-well shapes belong to no class" % left.count())
    if top_region(layout, top, DNW).is_empty():
        raise SystemExit("no deep n-well in the layout")


def main(argv):
    if len(argv) < 3 or argv[1] in ("-h", "--help") or argv[3:] not in ([], ["--check"]):
        raise SystemExit(__doc__)
    sidecar = json.load(open(argv[1]))
    spec = json.load(open(argv[2]))
    layout = pya.Layout()
    layout.read(LAYOUT)
    ties = build_ties(sidecar)
    check_ties(layout, layout.cell(TOP), ties)
    spec["ties"] = ties
    text = json.dumps(spec, indent=2) + "\n"
    if argv[3:] == ["--check"]:
        if open(argv[2]).read() != text:
            raise SystemExit("%s differs from the ties derived from %s: re-run without --check" % (argv[2], LAYOUT))
        print("%s matches the ties derived from %s" % (argv[2], LAYOUT))
    else:
        open(argv[2], "w").write(text)
        print("wrote %s: %d ties over %d well selectors" % (argv[2], len(ties), len(sidecar["wells"])))
    print("floating wells routed and declared: %s" % ", ".join(
        t["net"] for t in ties if t["well_layer"] == "%d/%d" % NWELL and t["net"] not in RAILS))


if __name__ == "__main__":
    main(sys.argv)
