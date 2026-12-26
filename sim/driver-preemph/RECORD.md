# Pre-emphasis record (spec rows D3, E1, E2)

**Simulated, not measured**, against `spec/target-spec.md`, whose status is
**PROPOSED** (not ratified). Issue #334.

The spec's D3 row asks for a simulated transient per setting over G75 + MC.
This work does not give that. It gives a static bench, run at the nominal
point, and a nominal-point transient only. The static G75 grid was requested
and **did not run** (see "G75 grid"). No Monte Carlo was run. Nothing here
closes D3, E1 or E2.

## Verdict at nominal (tt, 27 °C, 1.80 V / 3.30 V)

These results are for the driver **after the #166 resize** (`main` at
`81ca36f`, merged into this branch). The results first taken on the earlier
driver are kept unchanged in [`results/pre-166/`](results/pre-166/) and are
superseded.

| Row | Code 0 | Code 1 | Code 2 | Code 3 |
|---|---|---|---|---|
| D3 boost within 0 to 2 dB (static) | **miss** (−0.01 dB) | pass | pass | **miss** (2.06 dB) |
| E1, static aiding and opposing levels | pass | pass | pass | pass |
| E1, transient sampled levels | **miss** | **miss** | **miss** | **miss** |
| E2 window and 1.25 V ± 75 mV band (static) | pass | pass | pass | pass |

E1 and E2 are not graded at any other G75 condition. D3 as a whole is a
**miss** at nominal. Code 0 misses the graded formula only because its level,
349.47 mV, is 0.53 mV under the 350 mV design nominal; code 3 exceeds the
2 dB ceiling. E1 does not hold at any code in the transient, **including
code 0, so that miss is not caused by pre-emphasis**. E2 is graded from DC
levels only.

## Codes

`design/driver/driver.spice`: `EM0` enables 1 unit (`xsl_e0`), `EM1` enables 2
(`xsl_e1a`, `xsl_e1b`), beside `xsl_main` at `SCALE=11`. Code = `EM1:EM0`.

## Static levels

"Aid" is the transition bit (pre-emphasis legs switched like the main slice);
"oppose" is the repeated bit (the complement). Both data states were run.

| Code | V_OD aid, mV | V_OD oppose, mV | V_OS aid, V | V_OS oppose, V |
|---|---:|---:|---:|---:|
| 0 | 349.47 | 349.47 | 1.245395 | 1.245395 |
| 1 | 380.99 | 317.81 | 1.245394 | 1.245397 |
| 2 | 412.46 | 286.10 | 1.245394 | 1.245399 |
| 3 | 443.89 | 254.34 | 1.245393 | 1.245400 |

The boost steps are monotonic with code at nominal, in both data states.
Monotonicity at other G75 conditions is **not established**. At code 3 the
aiding level is 10.1 mV under the 454 mV ceiling and the opposing level is
7.3 mV over the 247 mV floor.

**Control.** Code 0, data state 1, reads V_OD = 349.4693 mV and
V_OS = 1.245395 V.
`sim/driver-dc/results/issue-166-merged/resized-g75.json.gz` reads the same
two values at nominal on the same `driver.spice` (difference 0 at the reported
precision).

A non-positive V_OD has no dB value. The grader counts it as `undefined` in
the dB spans, fails E1 and D3 for that row, and lists it under
`v_od_not_positive`. None occurs at nominal.

## Boost in dB

Graded formula: `B(k) = 20·log10(V_OD_aid(k) / 350 mV)`. The D3 text measures
the boost "from the design nominal" (350 mV + 2 dB = 441 mV). The other
readings are reported beside it and are not graded.

| Code | **Aid over 350 mV (graded)** | Aid over code 0 | Aid over oppose |
|---|---:|---:|---:|
| 0 | **−0.01** | 0.00 | 0.00 |
| 1 | **0.74** | 0.75 | 1.57 |
| 2 | **1.43** | 1.44 | 3.18 |
| 3 | **2.06** | 2.08 | 4.84 |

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
bit. Bits 127 to 253 are used (64 transition bits, 63 repeated).

The pad strobe uses the midpoint of the common horizontal opening of the
resized, code-0 eye. The folded zero-crossing measurement uses every sign
change, including recrossings, over the settled PRBS period. The opening runs
from the latest crossing to the earliest crossing in the next UI.

| Input timing | Earliest / latest crossing after launch, ps | Centre after launch, ps | Pad latency used, ps |
|---|---:|---:|---:|
| Committed | 441.31 / 488.08 | 964.70 | 465 |
| Edge-aligned | 440.92 / 498.80 | 969.86 | 470 |

For bit `n` the pad sample is at `(n + 1 + f) × UI + latency` for
`f = 0.25, 0.5, 0.75`. The middle sample is the eye centre rounded to
the nearest ps. All codes share the code-0 phase of their stimulus, and
the inverted-tap control shares the edge-aligned phase. The simulator's pad
measurement names carry the stimulus variant and latency in ps, and the
grader requires those names before using the readings. Input-side tap samples
stay at 0.25 and 0.75 UI from launch. The earlier 360 ps results are archived
under [`results/fixed-360ps/`](results/fixed-360ps/). The requests for those
reports are at `82eedfa`.

`Δ` is the change in a bit's sample from code 0 to code k. The strict check passes when
the smallest transition-bit gain exceeds the largest repeated-bit gain and
the transition and repeated means are respectively positive and negative.

### Edge-aligned stimulus

| Code | Phase, UI | Mean Δ transition / repeated, mV | Transition raised | Repeated lowered | Strict check |
|---|---|---:|---:|---:|---|
| 1 | 0.25 | +12.2 / -16.0 | 27/64 | 42/63 | fail |
| 1 | 0.50 | +25.0 / -28.4 | 34/64 | 45/63 | fail |
| 1 | 0.75 | +29.4 / -32.0 | 34/64 | 46/63 | fail |
| 2 | 0.25 | +33.6 / -36.9 | 34/64 | 44/63 | fail |
| 2 | 0.50 | +59.4 / -61.3 | 40/64 | 48/63 | fail |
| 2 | 0.75 | +65.4 / -67.6 | 41/64 | 47/63 | fail |
| 3 | 0.25 | +55.9 / -58.5 | 39/64 | 45/63 | fail |
| 3 | 0.50 | +91.7 / -93.1 | 43/64 | 50/63 | fail |
| 3 | 0.75 | +98.4 / -100.9 | 46/64 | 49/63 | fail |

At the re-centred strobe, pre-emphasis raises the transition-bit mean and
lowers the repeated-bit mean at each nonzero code. Individual bits overlap
between the two groups at all three phases. The strict per-bit check fails
at each nonzero code, as it did at the 360 ps latency on this driver.
Code 0 supplies the reference and has no boost-placement verdict.

### Negative control: tap inverted

`lvds_tx_analog_tapinv.spice` is the committed top cell with `PREV`/`PREVB`
swapped at the predriver. At the same re-centred strobe the inverted tap reverses both mean signs at all three nonzero codes and all
three phases. At 0.5 UI the transition / repeated mean changes (mV) are
-33.7 / +34.6, -61.6 / +66.1 and -88.4 / +93.3 for codes 1, 2 and 3.
The signed means distinguish the two tap connections. The strict check
fails on both connections.

### Committed stimulus

The strict check fails at every nonzero code and phase. At code 3,
44 of 64 transition bits rise at the eye centre and 49 of 63 repeated bits fall.

### E1 on the sampled transient levels (edge-aligned)

| Code | Min / max, mV (0.5 UI) | Bits below 247 / above 454 (0.5 UI) | Min / max, mV (0.75 UI) | Bits below / above (0.75 UI) |
|---|---|---|---|---|
| 0 | 139.4 / 520.5 | 34 / 25 | 139.7 / 508.1 | 33 / 26 |
| 1 | 122.0 / 549.1 | 33 / 23 | 133.9 / 546.0 | 29 / 24 |
| 2 | 120.7 / 588.9 | 27 / 28 | 127.4 / 573.2 | 28 / 28 |
| 3 | 104.4 / 610.7 | 28 / 30 | 111.2 / 610.4 | 26 / 32 |

At the eye centre all four codes have samples outside the proposed
247–454 mV E1 window. Code 0 alone has 59 of 127 bits outside,
the same count as at the old 360 ps latency. The transient E1 miss survives
re-centring with pre-emphasis disabled.

### What changed with the resize

At the original 360 ps latency, the same stimulus on the earlier driver gave 283.0 to
377.9 mV at code 0, 0.5 UI (`results/pre-166/`). To check that this is the
driver and not this bench, the committed eye bench
(`../driver-tran/request-nominal-1g.json`) was run at nominal on the resized
netlist: E9 eye height **264.96 mV** and width 953.2 ps
(`results/report-driver-tran-nominal-1g.json.gz`), against 579.34 mV and
967.03 ps recorded for the pre-resize netlist in `../driver-tran/RECORD.md`.
E9 still passes (at least 150 mV). The investigation of the additional
bit-to-bit spread is tracked in
[#343](https://github.com/2AMLogic/sky130-lvds-tx/issues/343).

The differential samples now reach −0.62 V, so the transient requests'
plausibility floor was widened from −0.5 V to −1.5 V. No measurement limit
changed.

## Grading inputs

The nominal DC and transient readers require tt, 27 °C, VCCD = 1.80 V and
VDDIO = 3.30 V. For both nominal and grid runs, each corner and each required
measurement must have status `pass` or `fail`, with a finite reading on
each card. A measured limit violation still counts as a miss. An inconclusive
or errored result stops grading before the summary is written, even if the
report retains a number.

Before comparing code 0 or grading the static levels, the grader checks the
SHA-256 of both `design/driver/driver.spice` and
`design/pad_cell/pad_cell.spice` in the nominal report and, when supplied,
the G75 report against the resized driver DC reference. Substituting the
pre-#166 nominal capture stops grading before it can replace the summary.

## G75 grid

`request-dc.json` expands to 300 units (G75 × 4 codes). It was submitted to the
Spot batch fleet with `--wait-for-capacity`, repeatedly, on 2026-12-25: between
about 08:00 and 10:45 UTC, and again from 21:43 UTC on the resized driver.
Every launch was refused (`batch_no_capacity` or `batch_concurrency_cap`). The
revised request validated all 300 units. A 2026-12-26 retry with the fleet
provisioner and AWS CLI split the request into 16 jobs. All 16 stopped at the
first input upload because the submitter lacked the `batch-runner-submit`
profile. The grid still needs a host runtime with batch access. The grader
requires each of the 300 distinct condition/code pairs exactly once before
emitting a G75 summary.

The revised request allows 180 s per unit. Code 3 at ss, −40 °C, VCCD 1.62 V
and VDDIO 2.97 V timed out at the original 30 s limit in review. A local
single-corner verification with the longer limit took 67.8 s and returned
all eight readings, with four E1 misses and a dynamic gmin stepping warning.
The batch backend splits the request to fit the fleet's whole-job ceiling and
keeps up to three shard jobs in flight.

```console
cd sim/driver-preemph
klt sim request-dc.json --backend batch --wait-for-capacity 600 \
    -o "$(mktemp -d)" --report-out results/report-dc.json.gz
python3 -B preemph_summarize.py     # fills static_g75 in results/summary.json
```

## Provenance

| Input | SHA-256 |
|---|---|
| `design/driver/driver.spice` (static DUT) | `f478e74d71d625e560f0f289af3fac3681d5714233b1d2666e5ecefeaffd6811` |
| `design/lvds_tx_analog.spice` (transient DUT) | `0a9d14f8c920b8f8bec74aafd5126d26602ae014872e7e21eb9d18d32e851e33` |
| `design/pad_cell/pad_cell.spice` | `11be4ca2e27e2f1fa4968792dd61a3af6a8bad9f7f755e344a306ff54f18e116` |
| `sky130.lib.spice` (open_pdks `f6eeac7d…`) | `17c208a699228f5acb87bf59c09c22a4c4d3937b6766b4957737d34e8e075f64` |

All nominal reports use ngspice 47, the local backend and one nominal
PVT unit per request. The DC and committed-stimulus driver-eye reference
reports use klt `0.10.12.dev16+g9ff9a5764e1a`. The edge-aligned calibration and
re-centred transient reports use klt `0.9.2.dev111+g978f7464fae1`.
The aligned calibration and transient reported a dynamic gmin stepping
warning during initialization. Both transients with the other tap or stimulus
completed without diagnostics. All three produced all 2,540 samples each.
The committed-stimulus reference report has missing E5 measurements. Its two
folded crossing phases and E9 width are present.

| Report (`results/`) | Request |
|---|---|
| `report-dc-nominal.json.gz` | `request-dc-nominal.json` |
| `report-eye-aligned.json.gz` | `request-eye-aligned.json` (folded zero crossings, code 0) |
| `report-aligned.json.gz` | `request-aligned.json` |
| `report-committed.json.gz` | `request-committed.json` |
| `report-tapinv.json.gz` | `request-tapinv.json` |
| `report-driver-tran-nominal-1g.json.gz` | `../driver-tran/request-nominal-1g.json` |

[`results/summary.json`](results/summary.json) holds every graded figure.

## Reproduction

From the repository root, with `PDK_ROOT` on the pinned PDK:

```console
python3 -B sim/driver-preemph/preemph_bench.py      # regenerates decks and requests
cd sim/driver-preemph
for r in dc-nominal eye-aligned aligned committed tapinv; do    # one unit each
    klt sim request-$r.json --backend local -o "$(mktemp -d)" \
        --report-out results/report-$r.json.gz
done
python3 -B preemph_summarize.py
cd ../.. && python3 -m unittest discover -s sim/driver-preemph
```
