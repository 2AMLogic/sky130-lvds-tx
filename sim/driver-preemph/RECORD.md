# Pre-emphasis record (spec rows D3, E1, E2)

**Simulated, not measured**, against `spec/target-spec.md`, whose status is
**PROPOSED** (not ratified). Issue #334.

The spec's D3 row asks for a simulated transient per setting over G75 + MC.
This work does not give that. It gives a static bench, run at the nominal
point, and a nominal-point transient only. The static G75 grid was requested
and **did not run** (see "G75 grid"). No Monte Carlo was run. Nothing here
closes D3, E1 or E2.

## Verdict at nominal (tt, 27 °C, 1.80 V / 3.30 V)

| Row | Code 0 | Code 1 | Code 2 | Code 3 |
|---|---|---|---|---|
| D3 boost within 0 to 2 dB (static) | pass | pass | pass | **miss** (2.17 dB) |
| E1, static aiding and opposing levels | pass | pass | pass | pass |
| E1, transient sampled levels | pass | pass | **miss** | **miss** |
| E2 window and 1.25 V ± 75 mV band (static) | pass | pass | pass | pass |

E1 and E2 are not graded at any other G75 condition. D3 as a whole is a
**miss** at nominal: code 3 exceeds the range, and E1 does not hold at codes 2
and 3 in the transient. E2 is graded from DC levels only.

## Codes

`design/driver/driver.spice`: `EM0` enables 1 unit (`xsl_e0`), `EM1` enables 2
(`xsl_e1a`, `xsl_e1b`), beside `xsl_main` at `SCALE=11`. Code = `EM1:EM0`.

## Static levels

"Aid" is the transition bit (pre-emphasis legs switched like the main slice);
"oppose" is the repeated bit (the complement). Both data states were run and
agree to within 1 µV.

| Code | V_OD aid, mV | V_OD oppose, mV | V_OS aid, V | V_OS oppose, V |
|---|---:|---:|---:|---:|
| 0 | 354.14 | 354.14 | 1.253748 | 1.253748 |
| 1 | 385.97 | 321.64 | 1.253752 | 1.253737 |
| 2 | 417.72 | 289.22 | 1.253756 | 1.253728 |
| 3 | 449.40 | 256.87 | 1.253760 | 1.253722 |

The boost steps are monotonic with code at nominal, in both data states.
Monotonicity at other G75 conditions is **not established**. At code 3 the
aiding level is 4.6 mV under the 454 mV ceiling and the opposing level is
9.9 mV over the 247 mV floor.

**Control.** Code 0, data state 1, reads V_OD = 354.1443 mV and
V_OS = 1.253748 V. `sim/driver-dc/results/issue-174/report.json.gz` reads the
same two values at nominal on the same `driver.spice` (difference 0 at the
reported precision).

## Boost in dB

Graded formula: `B(k) = 20·log10(V_OD_aid(k) / 350 mV)`. The D3 text measures
the boost "from the design nominal" (350 mV + 2 dB = 441 mV). The other
readings are reported beside it and are not graded.

| Code | **Aid over 350 mV (graded)** | Aid over code 0 | Aid over oppose |
|---|---:|---:|---:|
| 0 | **0.10** | 0.00 | 0.00 |
| 1 | **0.85** | 0.75 | 1.58 |
| 2 | **1.54** | 1.43 | 3.19 |
| 3 | **2.17** | 2.07 | 4.86 |

Code 3 also exceeds 2 dB under the other two readings, and code 2 exceeds it
under "aid over oppose". The row and its definition are unchanged; changing
either needs a decision record.

## The previous-bit tap

`lvds_tx_analog` builds the tap as a second `ddr_mux` with `D0`/`D1` swapped,
so it reads whichever data line the main mux is not reading. UI fractions below
are counted from the ideal input clock edge that launches the bit. `v(xtx*.prev)`
was read at 0.25 and 0.75 UI on 127 bits.

| Stimulus | Tap presents the previous bit | Simulated readback |
|---|---|---|
| Committed (`../driver-tran/prbs7_stim_1g.spice`): data changes 0.5 UI before the launch edge | first half of each UI, 0 to 0.5; then the **next** bit | previous bit on 127/127 at 0.25 UI; next bit on 127/127 at 0.75 UI |
| Edge-aligned (`prbs7_stim_aligned.spice`): data changes on the launch edge | the whole UI, apart from the 50 ps input edges | previous bit on 127/127 at both points |

**Assumption.** The edge-aligned timing is not supplied by
`rtl/serializer.v`. It needs each data line to change on its own launch edge:
`dout[0]` on the rising edge, and `dout[1]` retimed to the falling edge. The
RTL updates `dout[1:0]` together on `posedge clk`, with no hold on `dout[1]`.
From reading the RTL (**not simulated**), with that timing the tap would see
the next bit for the whole of every even bit and the previous bit for the whole
of every odd bit. Neither the RTL nor the mux is changed here.

The edge-aligned stimulus also gives the main path zero setup at the mux. It is
a way to ask whether the driver boosts the right bit when the tap is right, not
a proposed interface.

## Transient (nominal point, 1 Gb/s PRBS-7)

One deck per variant holds four copies of `lvds_tx_analog`, one per code, on
shared ideal rails and stimulus. Each differential sample is sign-aligned to its
bit. Bits 127 to 253 are used (64 transition bits, 63 repeated). Sample points
are at 0.25, 0.5 and 0.75 UI of the pad bit, taking a 360 ps pad latency (the
committed 1 Gb/s sample phase, so 0.5 is that strobe).

`Δ` is the change in a bit's sample from code 0 to code k. The strict check is:
every transition bit gains more than every repeated bit, and the two means
are positive and negative.

### Edge-aligned stimulus

| Code | Phase, UI | Mean Δ transition / repeated, mV | Transition raised | Repeated lowered | Strict check |
|---|---|---:|---:|---:|---|
| 1 | 0.25 | +17.9 / −15.3 | 45/64 | 47/63 | fail |
| 1 | 0.50 | +29.3 / −27.6 | 63/64 | 62/63 | fail |
| 1 | 0.75 | +34.1 / −30.7 | 64/64 | 62/63 | pass |
| 2 | 0.25 | +36.1 / −32.1 | 49/64 | 46/63 | fail |
| 2 | 0.50 | +59.8 / −56.7 | 64/64 | 63/63 | pass |
| 2 | 0.75 | +69.4 / −63.2 | 64/64 | 63/63 | pass |
| 3 | 0.25 | +50.2 / −47.5 | 46/64 | 46/63 | fail |
| 3 | 0.50 | +84.7 / −84.5 | 64/64 | 63/63 | pass |
| 3 | 0.75 | +100.6 / −94.8 | 64/64 | 63/63 | pass |

The boost lands on the first bit after a transition from mid-bit on: every bit
at codes 2 and 3, and all but one or two at code 1. Early in the bit (0.25 UI)
it does not separate. The mean change grows with code at all three points.

### Negative control: tap inverted

`lvds_tx_analog_tapinv.spice` is the committed top cell with `PREV`/`PREVB`
swapped at the predriver; `design/` is unchanged. Same stimulus. The strict
check **fails at every nonzero code and phase**, and both means change sign
(at 0.75 UI: −28.7 / +35.7, −58.6 / +68.3 and −91.4 / +102.7 mV for codes 1
to 3).

### Committed stimulus

The strict check fails at every nonzero code and phase except code 3 at
0.25 UI. Transition bits still rise on average, but many individual bits move
the wrong way (at code 3, 0.75 UI, only 37 of 64 transition bits rise).

### E1 on the sampled transient levels (edge-aligned)

| Code | Min / max, mV (0.5 UI) | Bits below 247 / above 454 (0.5 UI) | Min / max, mV (0.75 UI) | Bits below / above (0.75 UI) |
|---|---|---|---|---|
| 0 | 283.0 / 377.9 | 0 / 0 | 283.8 / 377.9 | 0 / 0 |
| 1 | 266.6 / 410.1 | 0 / 0 | 264.9 / 411.4 | 0 / 0 |
| 2 | 245.4 / 445.7 | 1 / 0 | 243.0 / 447.4 | 1 / 0 |
| 3 | 222.0 / 482.3 | 3 / 26 | 219.4 / 483.1 | 5 / 46 |

These are 127 bits of one PRBS period at one corner. The static bench passes E1
at all four codes, so it understates what the switching driver does.

## G75 grid

`request-dc.json` expands to 300 units (G75 × 4 codes). It was submitted to the
Spot batch fleet with `--wait-for-capacity 600`, repeatedly, on 2026-12-25
between about 08:00 and 10:45 UTC (as three jobs, then as one with
`--hosts 1 --timeout-s 11`). Every launch was refused
(`batch_no_capacity`, then `batch_concurrency_cap`). No unit ran, and the grid
was not run locally. To finish it:

```console
cd sim/driver-preemph
klt sim request-dc.json --backend batch --wait-for-capacity 600 \
    -o "$(mktemp -d)" --report-out results/report-dc.json.gz
python3 -B preemph_summarize.py     # fills static_g75 in results/summary.json
```

## Provenance

| Input | SHA-256 |
|---|---|
| `design/driver/driver.spice` (static DUT) | `3adb16c4c04b6bef80de236ced8c4cafa47c7c5a41aa0892614c6e21673b96aa` |
| `design/lvds_tx_analog.spice` (transient DUT) | `57d2db973e4f67b9ff6a7c9fda1764e604d7ec6ac2db3bcbad02fd9829cdb0ff` |
| `design/pad_cell/pad_cell.spice` | `11be4ca2e27e2f1fa4968792dd61a3af6a8bad9f7f755e344a306ff54f18e116` |
| `sky130.lib.spice` (open_pdks `f6eeac7d…`) | `17c208a699228f5acb87bf59c09c22a4c4d3937b6766b4957737d34e8e075f64` |

All four reports: ngspice 47, klt `0.10.12.dev16+g9ff9a5764e1a`, local backend,
one unit each. The host rules allow a single-corner run locally; holding the
four codes in one deck makes each run one unit. Each report records its full
netlist closure.

| Report (`results/`) | Request |
|---|---|
| `report-dc-nominal.json.gz` | `request-dc-nominal.json` |
| `report-aligned.json.gz` | `request-aligned.json` |
| `report-committed.json.gz` | `request-committed.json` |
| `report-tapinv.json.gz` | `request-tapinv.json` |

[`results/summary.json`](results/summary.json) holds every graded figure.

## Reproduction

From the repository root, with `PDK_ROOT` on the pinned PDK:

```console
python3 -B sim/driver-preemph/preemph_bench.py      # regenerates decks and requests
cd sim/driver-preemph
for r in dc-nominal aligned committed tapinv; do    # one unit each
    klt sim request-$r.json --backend local -o "$(mktemp -d)" \
        --report-out results/report-$r.json.gz
done
python3 -B preemph_summarize.py
cd ../.. && python3 -m unittest discover -s sim/driver-preemph
```
