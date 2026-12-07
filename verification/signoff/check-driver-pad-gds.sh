#!/bin/sh
# Freshness + footprint check for layout/sky130_lvds_tx_driver_pad.gds
# (issue #22): regenerate with layout/gen_driver_pad.py, require the result to
# be byte-identical to the committed GDS, and require each pad cell to fit the
# 75 x 200 um slot (P3) and the pair to be two slots wide, and require every
# driver.spice device (stage 2) and every ddr_mux.spice / predriver.spice device
# (stage 3) to be present with the right m / SCALE.
#
# Needs the provisioned .venv (scripts/setup-env.sh: the pinned `klt` and the
# pinned `klayout` module) and the pinned sky130A PDK (PDK_ROOT); local_only.
# Run from the repository root.
#
# The GDS's bytes depend on BOTH tools: `klt` generates the cells, and the
# `klayout` module serialises the file (`ly.write()`; a 0.30.x module
# re-encodes two TEXT `MAG` records in the stock pad-frame cell, issue #104).
# So before comparing bytes this gate asserts both tools against the pins in
# scripts/setup-env.sh and refuses off-pin tools with expected/actual named
# -- a version mismatch must never surface as an unexplained "is stale".
set -eu

committed=layout/sky130_lvds_tx_driver_pad.gds
fresh=$(mktemp)
probe=$(mktemp).py
trap 'rm -f "$fresh" "$probe" "${probe%.py}"' EXIT

: "${PDK_ROOT:=$HOME/.ciel}"
export PDK_ROOT PDK="${PDK:-sky130A}"

# --- pinned-tool guard (issue #104) ----------------------------------------
# Expected versions come from scripts/setup-env.sh's pin block, whose plain
# NAME="value" lines exist (by that file's own contract) to be parsed here.
expected_klt=$(sed -n 's/^KLT_VERSION="\(.*\)"$/\1/p' scripts/setup-env.sh)
expected_klayout=$(sed -n 's/^KLAYOUT_VERSION="\(.*\)"$/\1/p' scripts/setup-env.sh)
if [ -z "$expected_klt" ] || [ -z "$expected_klayout" ]; then
  echo "ERROR: could not read KLT_VERSION/KLAYOUT_VERSION from scripts/setup-env.sh" >&2
  exit 1
fi
# pip spells the wheel 0.28.17.post1; the module self-reports 0.28.17-1.
expected_klayout_mod=$(printf '%s\n' "$expected_klayout" | sed 's/\.post/-/')

venv_py=.venv/bin/python3
if [ ! -x "$venv_py" ]; then
  echo "ERROR: $venv_py not found -- run scripts/setup-env.sh first." >&2
  exit 1
fi

KLT="${KLT:-.venv/bin/klt}"
got_klt=$("$KLT" --version 2>/dev/null || true)
got_klt="${got_klt#klt }"
got_klayout_mod=$("$venv_py" -c 'import klayout; print(klayout.__version__)' 2>/dev/null || true)

version_ok=1
if [ "$got_klt" != "$expected_klt" ]; then
  echo "ERROR: klt version mismatch: expected $expected_klt (KLT_VERSION in scripts/setup-env.sh), got ${got_klt:-none} ($KLT)." >&2
  version_ok=0
fi
if [ "$got_klayout_mod" != "$expected_klayout_mod" ]; then
  echo "ERROR: klayout version mismatch: expected $expected_klayout_mod (klayout==$expected_klayout in scripts/setup-env.sh), got ${got_klayout_mod:-none} (imported by $venv_py)." >&2
  version_ok=0
fi
if [ "$version_ok" -ne 1 ]; then
  echo "  -> the committed GDS is only byte-reproducible under the pinned pair." >&2
  echo "     Re-run scripts/setup-env.sh, or re-pin deliberately (setup-env.sh," >&2
  echo "     this gate and docs/environment.md together) and re-attest." >&2
  exit 1
fi
export KLT

GEN_OUT="$fresh" "$venv_py" layout/gen_driver_pad.py >/dev/null
if ! cmp -s "$fresh" "$committed"; then
  echo "$committed is stale: it differs from a fresh run of layout/gen_driver_pad.py" >&2
  exit 1
fi

cat > "$probe" <<'PY'
import os, re, sys
import pya
ly = pya.Layout()
ly.read(os.environ["GDS"])
def cell(name):
    c = ly.cell(name)
    if c is None:
        sys.exit("missing cell " + name)
    return c
def box(name):
    return cell(name).dbbox()
pad = box("sky130_lvds_tx_pad_cell")
pair = box("sky130_lvds_tx_pad_pair")
ok = (abs(pad.width() - 75.0) < 1e-6 and pad.height() <= 200.0 + 1e-6
      and abs(pair.width() - 150.0) < 1e-6 and pair.height() <= 200.0 + 1e-6)
print("pad cell %.3f x %.3f um; pair %.3f x %.3f um" % (pad.width(), pad.height(), pair.width(), pair.height()))
if not ok:
    sys.exit("footprint outside the 75 x 200 um slot")
box("sky130_lvds_tx_driver_pad")

# Stage 2: every driver.spice device is in the GDS with the right multiplicity.
# A leaf device cell labels each unit's gate U<i>_G, so m = number of G labels.
def mult(c):
    n = 0
    for li in ly.layer_indexes():
        for sh in c.shapes(li).each():
            if sh.is_text() and re.search(r"\.U\d+_G$", sh.text_string):
                n += 1
    return n
def count(top, leaf):
    """total multiplicity (instances x m) of the leaf cell named leaf, under top"""
    return count_sub(cell(top), leaf)
def count_sub(c, leaf):
    tot = 0
    for inst in c.each_inst():
        ch = inst.cell
        tot += mult(ch) if ch.name == leaf else count_sub(ch, leaf)
    return tot
# The expectation is walked out of driver.spice the way layout/gen_driver_pad.py
# names its leaves (own reader; the generator is deliberately not imported): a
# drv_sel / drv_slice instance contributes its subckt's devices under the tag
# SUB_TAGS gives it (the slice tag carries the instance SCALE), instances that
# share a leaf cell add their m, and a top-level device is one leaf drv_<device>.
SUB_TAGS = {"drv_sel": "drv_sel", "drv_slice": "drv_slice_s%(SCALE)d"}
def subckts(path):
    """{subckt: (default params, [(device, model, params)])}, '+' continuations joined"""
    subs, cards, cur = {}, [], None
    # A directive can own '+' lines too. Filter for devices after joining cards.
    for raw in open(path).read().splitlines():
        if raw.startswith("+") and cards:
            cards[-1] += " " + raw[1:]
        elif raw.strip() and not raw.startswith("*"):
            cards.append(raw)
    for ln in cards:
        tok = ln.split()
        if tok[0].lower() == ".subckt":
            cur = subs[tok[1]] = ({t.split("=")[0]: float(t.split("=")[1]) for t in tok[2:] if "=" in t}, [])
        elif tok[0].lower() == ".ends":
            cur = None
        elif cur is not None and tok[0][0] in "Xx":
            k = next((i for i, t in enumerate(tok) if "=" in t), len(tok))
            cur[1].append((tok[0], tok[k - 1], dict(t.split("=", 1) for t in tok[k:])))
    return subs
def evaluate(expr, env):
    """SPICE parameter value: {NAME} reads env, anything else is a literal"""
    expr = expr.strip()
    if expr.startswith("{") and expr.endswith("}"):
        expr = env[expr[1:-1]]
    return float(expr)
def driver_devices(path, top="driver"):
    """{leaf cell: total m} over every device under top; None = resistor, existence only"""
    subs = subckts(path)
    if top not in subs:
        sys.exit("%s has no subckt %s" % (path, top))
    want = {}
    def walk(sub, env, tag):
        for name, model, par in subs[sub][1]:
            if model in subs:
                if model not in SUB_TAGS:
                    sys.exit("%s: subckt %s has no SUB_TAGS entry" % (path, model))
                senv = dict(subs[model][0])
                senv.update({k: evaluate(v, env) for k, v in par.items()})
                walk(model, senv, SUB_TAGS[model] % {k: int(v) for k, v in senv.items()})
                continue
            leaf = "%s_%s" % (tag, name)
            if "res_high_po" in model:
                want[leaf] = None
            else:
                m = int(evaluate(par.get("m", "1"), env))
                want[leaf] = want.get(leaf, 0) + m
    walk(top, dict(subs[top][0]), "drv")
    return want
drv = "sky130_lvds_tx_driver"
bad = []
for leaf, m in driver_devices("design/driver/driver.spice").items():
    if m is None:
        m, got = 1, int(any(c.name == leaf for c in ly.each_cell()))
    else:
        got = count(drv, leaf)
    if got != m:
        bad.append("%s: %d != %d" % (leaf, got, m))
if bad:
    sys.exit("driver device mismatch vs design/driver/driver.spice: " + "; ".join(bad))
b = box(drv)
print("driver %.1f x %.1f um (%.0f um^2) vs one 75 x 200 slot (15000 um^2)" % (b.width(), b.height(), b.width() * b.height()))
print("driver devices match design/driver/driver.spice (m / SCALE)")

# Stage 3: ddr_mux and predriver. Device lists come from the netlists (X cards,
# m= multiplier); each device is one leaf cell "<block>_<device>".
def netlist_devices(path):
    lines = []
    for raw in open(path).read().splitlines():
        if raw.startswith("+") and lines:
            lines[-1] += " " + raw[1:]
        elif raw.startswith("X"):
            lines.append(raw)
    out = []
    for ln in lines:
        tok = ln.split()
        par = dict(t.split("=", 1) for t in tok if "=" in t)
        out.append((tok[0], int(par.get("m", "1"))))
    return out
for blk, expect in (("ddr_mux", 18), ("predriver", 50)):
    devs = netlist_devices("design/%s/%s.spice" % (blk, blk))
    if len(devs) != expect:
        sys.exit("%s.spice has %d devices, check expects %d: update the check" % (blk, len(devs), expect))
    bad = []
    for name, m in devs:
        leaf = [c for c in ly.each_cell() if c.name == "%s_%s" % (blk, name)]
        got = mult(leaf[0]) if leaf else 0
        if got != m:
            bad.append("%s: %d != %d" % (name, got, m))
    if bad:
        sys.exit("%s device mismatch vs design/%s/%s.spice: %s" % (blk, blk, blk, "; ".join(bad)))
    b = box("sky130_lvds_tx_" + blk)
    print("%s %.1f x %.1f um (%.0f um^2); %d devices match design/%s/%s.spice" % (blk, b.width(), b.height(), b.width() * b.height(), len(devs), blk, blk))
t = box("sky130_lvds_tx_driver_pad")
tot = sum(box(n).width() * box(n).height() for n in ("sky130_lvds_tx_driver", "sky130_lvds_tx_ddr_mux", "sky130_lvds_tx_predriver"))
print("analog blocks total %.0f um^2 vs one slot 15000, pair 30000; top cell %.1f x %.1f um" % (tot, t.width(), t.height()))
PY
GDS="$committed" "$venv_py" "$probe"
echo "$committed matches a fresh run, fits the slot, and carries the driver, ddr_mux and predriver devices"
