# design

Analog-partition design sources (T1 item 1, analog): xschem schematics and
symbols for the custom cells, and the SPICE netlists derived from them.
The synthesized serializer is the digital partition and lives under `rtl/`.

**Draft.** The spec is PROPOSED, not ratified (`spec/target-spec.md`). Every
device size and bias value here is provisional: the schematics fix topology,
device flavour (spec row D4) and pin names, not a design that meets E1–E9.
Sizing closure and the testbenches are separate work.

## Cells

| Directory | Cell | Contents |
|---|---|---|
| `ddr_mux/` | `ddr_mux` | 2:1 DDR retiming mux: two matched clocked-inverter muxes (`Q`, `QB`), `D0/D1` and complements, `CLK` |
| `predriver/` | `predriver` | enable gating (`EN`: holds one switch of each pair on, spec E8), then a four-stage chain per line; main (`GPA/GNA/GPB/GNB`) and pre-emphasis (`XPA/XNA/XPB/XNB`) gate drives |
| `driver/` | `driver` | current-steering H-bridge (D1): `drv_slice` ×4 (main, scale 11; pre-emphasis legs, scale 1, selected by `EM0`/`EM1`, 0–3 units), `drv_sel` ×3 (1.8 V select to 3.3 V source/sink gate bias, no level shifter in the data path), CMFB OTA on `VDDIO` sensing `OUTP/OUTN` against `VCMREF`, bias mirror from `IREF` |
| `driver/` | `drv_slice` | one bridge: `pfet_g5v0d10v5` source, `pfet_01v8`/`nfet_01v8` switch pairs, `nfet_g5v0d10v5` sink, floating-well switches and gate-tracking devices (DR-008) |
| `pad_cell/` | `pad_cell` | ESD to `VSSIO` only (DR-001): `diode_pw2nd_11v0` plus grounded-gate `esd_nfet_g5v0d10v5` on `PAD`. `PAD` is the net of both `P_PAD` and `P_CORE` of `analog_noesd_pad` (a direct metal path) |
| `.` | `lvds_tx_analog` | top: `ddr_mux` ×2 (the second, with its phases swapped, is the previous-bit tap), `predriver`, `driver`, `pad_cell` ×2 |

Grounds are `VSSIO` throughout; rails are `VCCD` (1.8 V) and `VDDIO` (3.3 V).
Pin names are the ones layout and LVS should use.

The CMFB OTA (`driver/`) is compensated for loop phase margin (spec row D2,
#339): its tail, input pair and mirror load are scaled to a quarter of their
earlier width and current together (27.2 µA tail, same gate-source voltages),
and the MOS capacitor `CC` at `VCMFB` is about 12 pF (`L=10 W=480 nf=32`).
Above the OTA's first pole the loop's unity-gain frequency is
gm_OTA · |plant| / (2π C), independent of the OTA's output resistance, so the
crossover is set by the OTA's current, this capacitor and the output stage's
high-frequency gain; the sizing is evidenced in `sim/driver-cmfb/RECORD.md`
(addenda of 2026-12-26 and 2026-12-27). The capacitor's size is a swept
choice: two `fs` conditions pull it in opposite directions, and at 480 µm of
width all 75 G75 conditions reach 45° (lowest 45.45° at `fs/-40C/1.98/3.63`,
a thin margin by construction) with nominal phase margin 55.2°. The closed-loop
step is gradable and well damped at nominal and at that lowest-margin point.
The layout update is tracked in #185.

Known open points, not decided here: the previous-bit tap assumes the
serializer holds `D1` through the following `CLK`-high phase (the digital
interface to the mux is the serializer issue's; the mux's input timing is
measured in `sim/ddr-mux-timing/RECORD.md` and the serializer does not hold
it, #349); the tap polarity is set at the
top by swapping `PREV`/`PREVB`; compensation and the non-overlap of `CLK`/
`CLKB` are unsized. The CMFB sense resistors RS1 and RS2 use `L=150` (#177).

## Regenerate the netlists

`klt netlist` only (never raw `xschem`); `PDK_ROOT` must point at the pinned
install (`docs/environment.md`). Netlists are written with `--block` (an
includable `.subckt`); xschem's `** sch_path:` comments carry the checkout path,
which `--check` ignores.

```console
export PDK_ROOT=$HOME/.ciel PDK=sky130A
for c in ddr_mux/ddr_mux predriver/predriver driver/driver pad_cell/pad_cell lvds_tx_analog; do
  case $c in driver/driver|lvds_tx_analog) klt_pin=0.9.1 ;; *) klt_pin=0.8.0 ;; esac
  uvx --from "klayout-tools==$klt_pin" \
    klt netlist design/$c.sch -o design/$c.spice --rcfile design/xschemrc --block --backend local
done
```

The committed netlists were generated with klt `0.8.0`; `driver.spice` and
`lvds_tx_analog.spice` were last regenerated with klt `0.9.1` (the `XMPS`
bulk fix, then the #202 `ad`/`as`/`pd`/`ps`/`nrd`/`nrs` annotation fix on
`MGTA/B`, `MGNA/B`, `MGT2A/B`), and `--check` matches both -- at 0.9.1 and
at the current pin: the item 1 analog freshness checks pass under klt
`0.10.0` (5/5, #181) with the same input digest as the cited envelope. For
signoff, use the repository's attest environment (`.venv`) with klt `0.10.0`
and klayout `0.28.17.post1` (`docs/environment.md`). Put `.venv/bin` first on
`PATH` so the inventory's `klt netlist --check` commands use the same pin
(since 0.10.0 the attesting klt also shims a bare `klt` to itself for its
declared commands).

Note that **continuation-line wrapping comes from `xschem`, not `klt`**, so a
host whose `xschem` differs from the one that last wrote these files reflows
every wrapped device card — a large textual diff that `klt netlist --check`
correctly reports as `match`, because it compares logically-joined cards. If
you see that churn, it is your `xschem` version, not a netlist change; confirm
with `--check` before assuming otherwise (`2AMLogic/klayout-tools#5715`).

Freshness of one netlist: the same command with that cell's `klt_pin` (the
`case` above) and `--check` appended (exit 0 `match`, 3 `drifted`). Then
re-attest and re-render the record (`manifests/README.md`):

```console
klt signoff --attest 1 --inventory verification/signoff/item-1-analog-inventory.json \
            -o verification/signoff/evidence/item-1-analog-design-sources-r8.json
```

Unresolved symbols make xschem emit auto-named nets (`net1`, ...) with no
error: grep a regenerated netlist for `net[0-9]`; there must be none.
