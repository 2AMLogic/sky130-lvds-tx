# Driver DC bench — V_OD and V_OS record

**Simulated, not measured.** No silicon exists. Every number below is an ngspice
operating point on the committed `driver` netlist, against a **PROPOSED** spec
(`spec/target-spec.md` is a proposal, not a ratified datasheet). The external
bias and reference sources are **ideal**, as `DR-007` requires every ideal
source to be labelled.

**This bench closes no spec row.** E1–E4 are *statistical* rows: the spec
requires G75 **plus** a local-mismatch Monte Carlo (`spec/target-spec.md`
§"Rows marked statistical"). The Monte Carlo is out of scope here, and E4's
second half — the dynamic peak-to-peak `V_OS(PP)` under PRBS-7 — is a transient
quantity also out of scope. What follows is the deterministic half of the
evidence for E1, E2, E3 and the DC half of E4, and nothing more.

**It changes no device size, bias or schematic.** `IREF` was derived once and
then frozen, so a failing condition is recorded as a miss rather than tuned
away. Sizing closure is the follow-up that starts from this record.

## Headline

**51 of the 75 conditions pass every row. 24 miss at least one.**
No condition errored and none was graded inconclusive.

Those 24 any-miss conditions, by process: `ss` 8, `fs` 7, `sf` 5, `tt` 4,
`ff` 0. This is the *any-miss* distribution — a condition counts here for
missing any row, so it is not a per-row count. `fs` is second on this list
almost entirely through E2 (7 of its 7 any-misses miss the V_OS window, 2 miss
E1), which is why the per-row breakdowns below are the ones to size against.

| Spec row | What it grades | Limits | Conditions passing |
|---|---|---|---:|
| E1 | V_OD, both data states | 247–454 mV | **60 / 75** |
| E2 | V_OS, TIA/EIA-644 window | 1.125–1.375 V | **62 / 75** |
| E2/D2 | V_OS, regulation band (1.25 V ± 75 mV) | 1.175–1.325 V | **62 / 75** |
| E3 | ΔV_OD between complementary states | ≤ 50 mV | 75 / 75 |
| E4 (DC half) | ΔV_OS between complementary states | ≤ 50 mV | 75 / 75 |

Observed ranges over the grid: V_OD **117.1 – 368.3 mV**, V_OS
**1.2471 – 2.5929 V**, |ΔV_OD| ≤ 0.014 mV, |ΔV_OS| ≤ 0.059 mV.

### Read E3 and E4 with care — they pass for a structural reason

ΔV_OD and ΔV_OS are ≈ 0 (tens of nV to tens of µV) at **every** condition, far
inside the 50 mV budget. That is not evidence of a good design: in a
deterministic, perfectly-matched deck the two data states are exact mirror
images of each other, so their difference is zero by construction and the
residual is solver noise. The 50 mV budget in E3/E4 exists to cover **device
mismatch and layout asymmetry**, neither of which this bench contains. The
informative part of those two rows is the Monte Carlo that is out of scope here.
**Do not read 75/75 as E3/E4 being met.**

## Provenance

| Field | Value |
|---|---|
| Repo base commit | `d7da34a8c017a4fedbe845816668cdb4bbf5653a` (inputs below are content-hashed) |
| PDK | sky130A, open_pdks `f6eeac7dad085ffcc829ccfd721f7b4ce39edcf7` (ciel 2.6.1; `docs/environment.md`) |
| Model library sha256 | `17c208a699228f5acb87bf59c09c22a4c4d3937b6766b4957737d34e8e075f64` (`sky130.lib.spice`) |
| Testbench sha256 | `4e747a4881b55aa6c36433519f7e14a43312caa3a76ac4e5f24d41d4d428b6d1` (`driver_dc.spice`) |
| DUT netlist sha256 | `5f008c909faf1fe3d3cc5dd43a9146fa5db9a7cf605634fbf37f912075959137` (`design/driver/driver.spice`, `.include`d, not copied) |
| Client | `klt 0.9.2.dev1022+g2a9c52b27ce7`, klayout 0.30.13 |
| Engine | ngspice 47 on the batch worker, binary sha256 `39ca1adb826660324c3626f72bd946ec40704f0f3fc8e243c623f76e24b3eee2` (byte-identical to this host's) |
| ngspice init | `set wnflag=1`, `set num_threads=1`, declared in the request (`options.ngspice_init`) — **load-bearing, see "The wnflag trap"** |
| Backend | `batch`, job `klt-sim-b415b94ced6d`, 75 units, `options.stage_model_inputs: true` (319 model files staged) |

The committed `driver_dc.spice` hashes to `00389d012205c88b81bb2c0d6161b4e2720974c943026002addcb60adaa86556`:
after this grid was recorded, its header comment was reworded (the pad-cell
defect it described is fixed — see "Why the pad cell is not in the deck" below;
PR #102). Comment lines only; the circuit body is byte-identical, so the run is
exactly reproducible from the committed deck. The table row above identifies the
deck **as run**.

Reproduce:

```console
PDK_ROOT=<pinned ciel root> klt sim sim/driver-dc/request.json \
    --backend batch --wait-for-capacity 600 \
    --report-out sim/driver-dc/results/report.json
```

Results: `results/summary.json` (per-condition values and per-row pass flags)
and `results/report.json.gz` (the full `klt sim` report, committed verbatim).

## What ran

One `klt sim` request (`request.json`), `analysis.kind: "op"`, over the **G75**
grid `spec/target-spec.md` §"The PVT grid" ratifies: process `tt, ff, ss, sf,
fs` × temperature −40, 27, 125 °C × the five (VCCD, VDDIO) pairs
{(1.62, 2.97), (1.80, 3.30), (1.98, 3.63), (1.62, 3.63), (1.98, 2.97)} V = 75
conditions. The supply pairs move **as a set** (one axis, not a cross product),
which is what `corners.supply_v`'s index-zipping gives.

`driver_dc.spice` holds **two** `driver` instances that share the rails and the
reference values — one per static data state — each with its own 100 Ω
differential load. Both states therefore sit in the *same* operating point, so
ΔV_OD and ΔV_OS are single expressions evaluated at one condition rather than a
join across two corner records, which is what E3 and E4's "same condition"
wording requires.

An `op` analysis has no sweep for a `.meas` card to search, so all eight
quantities are declared as `measurements[].expr` and graded by `klt` against
`limits` per condition.

## Stimulus, and why each value

Every quantity the spec does not fix:

| Stimulus | Value | Why |
|---|---|---|
| VCCD, VDDIO | the five G75 pairs, via `corners.supply_v` keyed by the source names `VVCCD`/`VVDDIO` | the spec grid |
| `IREF` | **54.3 µA**, forced into each instance's diode-connected `XMNB1`, frozen across all 75 | derived once; see below |
| `VCMREF` | **1.25 V** at every condition | E2's regulation target is 1.25 V, the centre of the TIA/EIA-644 window (`DR-002` §3). An **ideal** external reference |
| `EN` | VCCD | driver enabled: `SEL` high → `ENH` high → `XMPP`/`XMNP` pass `BIASP`/`VCMFB` to the slice's `PG`/`NG` |
| `EM0`, `EM1` | **0 V** | pre-emphasis disabled: `SEL` low → `XMPU` pulls `PG` to VDDIO and `XMND` pulls `NG` to VSSIO, so all three pre-emphasis slices are off |
| `GPA`/`GNA` (side A), `GPB`/`GNB` (side B) | 0 V and VCCD, complementary between sides; state 1 is A = 0 V, B = VCCD | the predriver's final stage per side is a rail-to-rail CMOS inverter on VCCD/VSSIO driving **both** gates of that side from one node, so these are exactly the static levels it delivers — and they track the swept rail with no extra source |
| `XPA`/`XPB`/`XNA`/`XNB` | the same static pattern as the main slice | keeps the three disabled pre-emphasis slices' switch nodes defined (E8: one switch of each pair is always on) |
| Load | 100 Ω differential, one per instance | the Electrical section preamble |

### How `IREF` was chosen, once

The bias mirror is `XMPB` (`pfet_g5v0d10v5`, W = 2, L = 1, m = 1) → `XMPS`
(W = 12.8, L = 1, `m = 11` via `SCALE=11`), an effective width ratio of
12.8 × 11 / 2 = **70.4**, so the 3.5 mA design-nominal tail wants roughly
50 µA. The value was then pinned empirically by a **single-corner local probe**
at `tt`/27 °C/1.80 V/3.30 V, as the 0.1 µA step whose V_OD lands on E1's 350 mV
design nominal:

| `IREF` | V_OD at tt/27 °C/1.80 V/3.30 V |
|---|---|
| 53.6 µA | 346.20 mV |
| 53.9 µA | 347.82 mV |
| 54.3 µA | **349.98 mV** ← chosen |
| 54.4 µA | 350.52 mV |

**54.3 µA is then frozen at all 75 conditions.** The spec fixes the nominal
V_OD, not the bias current, and freezing the bias is what keeps a failing corner
a recorded miss instead of a tuned-away one.

One source **per instance** at the same value, not one shared source: a single
shared current source would divide its current between the two instances'
`XMNB1` devices and bias each at half the intended value. (`VCMREF` is a
voltage, so it *is* shared.)

## Where the misses are, and what they look like

### E1 — V_OD below 247 mV at 15 conditions

12 of the 15 E1 misses are at **VDDIO = 2.97 V**, the low end of the I/O rail:

| VDDIO | E1 misses |
|---|---:|
| 2.97 V | 12 |
| 3.63 V | 2 |
| 3.30 V | 1 |

The tail current source `XMPS` sits on VDDIO, so this reads as a **headroom**
limit on the I/O rail rather than a core-rail or bias effect — at 2.97 V the
source and the stacked switches cannot hold the current that 100 Ω needs for
247 mV. The worst condition is `sf`/−40 °C/1.98 V/2.97 V at **117.1 mV**, less
than half the lower limit. By process: `ss` 6, `sf` 5, `tt` 2, `fs` 2, `ff` 0 —
`ff` passes E1 everywhere.

### E2 — V_OS above 1.375 V at 13 conditions

**Every** E2 miss is V_OS *too high*; not one condition sits below the window.
10 of 13 are at **VCCD = 1.62 V** and 9 of 13 at **125 °C**:

| Axis | E2 misses |
|---|---|
| VCCD | 1.62 V: 10, 1.80 V: 2, 1.98 V: 1 |
| Temperature | 125 °C: 9, 27 °C: 3, −40 °C: 1 |

The common-mode feedback pulls V_OS *down* by driving the NMOS sink gate
(`VCMFB` → `NG` → `XMNS`), and its drive is bounded by VCCD. So a low core rail
plus high temperature is where the loop runs out of authority. The worst is
`fs`/125 °C/1.62 V/3.63 V at **2.5929 V** — 1.22 V above the window and 1.34 V
above the 1.25 V target. The negative-control check below confirms the loop is
regulating where it can.

**The regulation band added no distinct information on this run.** It was given
its own measurement name so a ±75 mV band miss would stay distinguishable from a
±125 mV window miss, but there were **zero** band-only misses: every V_OS miss
is large enough to break the wider window too. The separate measurement is kept
for future runs, where a marginal condition is the likely case.

### An observation outside this bench's rows: V_OS above the thin-oxide rating

At three conditions V_OS exceeds **1.98 V**, the ceiling E8 sets for every
thin-oxide terminal pair in any powered state:

| Condition | V_OS |
|---|---:|
| `fs`/125 °C/1.62 V/3.63 V | 2.593 V |
| `ss`/125 °C/1.62 V/3.63 V | 2.342 V |
| `fs`/125 °C/1.62 V/2.97 V | 2.162 V |

This bench does **not** measure E8 and this is not an E8 verdict — E8 is a
per-device stress check, and the switches are `pfet_01v8`/`nfet_01v8`
thin-oxide devices whose terminal pairs are not evaluated here. It is recorded
because the common mode is the node those switches hang from, so a 2.59 V common
mode is a device-stress question the sizing follow-up has to answer, not just a
specification miss.

## Checks run on the bench itself

### Negative control — the bench measures what it claims

`VCMREF` moved off 1.25 V at a single local corner (`tt`/27 °C/1.80 V/3.30 V),
everything else unchanged:

| `VCMREF` | V_OS measured | Graded |
|---|---|---|
| 1.25 V | 1.2537 V | pass |
| 1.35 V | 1.3549 V | fail (regulation band) |

V_OS tracks the reference 1:1 (+101.2 mV for +100 mV), so `v_os_*` is reading
the regulated common mode and not an artefact — and the tighter band correctly
graded the 1.35 V case as a miss.

### Operating-point lint

`klt sim --op-lint` was run at three conditions — `tt`/27 °C/1.80 V/3.30 V and
the two extreme conditions the spec names for statistical rows,
`ss`/125 °C/1.62 V/2.97 V and `ff`/−40 °C/1.98 V/3.63 V. (Not all 75: linting
the whole grid locally would be a local corner grid, which this host's rules
send to the fleet instead.) Findings at the nominal condition, all accounted
for:

| Check | Count | What they are |
|---|---:|---|
| `off` | 100 | 60 in the three deliberately disabled pre-emphasis slices, 12 in their bias selects, 12 in the enable-path level shifter (a static latch has off devices by construction), 16 in the main slice — the un-selected switch of each steering pair plus the fail-safe well-biasing network, both off by design |
| `bulk_not_tied` | 54 | `XMPP` (bulk VDDIO, source `BIASP`) and the switch/well pfets whose bulk is the floating `WELL` net — the `DR-008` fail-safe floating-well intent, flagged by a generic rule |
| `triode` | 42 | mostly static logic in the select cells and the on-switches passing current at low V_ds. **`XMT`, the CMFB amplifier's own tail device, is in triode at the nominal condition** — a sizing observation for the follow-up |
| `gate_shorted_to_source` | 10 | an artefact of *this bench's* stimulus: `EM0`/`EM1` = 0 V and `EN` = VCCD tie those gates to a rail, which is exactly what "pre-emphasis disabled, driver enabled" means |
| `drain_tied_to_rail` | 10 | 2 × `XCC`, which is an intentional MOS **capacitor** (gate `VCMFB`, both other terminals VSSIO) and so a true false positive; 8 × `XMGTA`/`XMGTB`, whose drains are the bench's static gate-drive nodes |

**No floating-node finding, at any of the three conditions.** The `WELL` net in
every slice resolves cleanly — 1.7999 V at the nominal condition, and 1.9800 V
at `ff`/−40 °C/1.98 V/3.63 V — because `XMWVA`/`XMWVB` and their source–bulk
junctions tie it toward VCCD. The convergence hazard anticipated for `WELL` and
for the disabled slices' `TOP`/`BOT` nodes **did not materialise**, no
`options.nodeset` was needed, and all 75 conditions converged on the fleet.

`--op-lint` also emitted four `unsupported_hierarchy` warnings: it cannot expand
`XRS1`/`XRS2`, the `res_high_po_1p41` poly sense resistors, because their
`.subckt` lives in the model library rather than the netlist's own `.include`
closure. Those two devices are therefore **not** linted. Filed generically as
[`2AMLogic/klayout-tools#5644`](https://github.com/2AMLogic/klayout-tools/issues/5644).

### Grid shape

`klt sim --dry-run` reports `unit_count: 75` with **75 distinct** `corner_id`
values, and the committed summary carries a value — not an
`unavailable_measurement` — at all 75, including both spec-named extremes
(`ss`/125 °C/1.62 V/2.97 V: V_OD 246.6 mV, V_OS 1.7726 V, miss;
`ff`/−40 °C/1.98 V/3.63 V: V_OD 363.3 mV, V_OS 1.2471 V, pass).

## Stated limitations of this grid

- **No Monte Carlo.** E1–E4 are statistical rows; see the headline.
- **No transient.** E4's `V_OS(PP)` half, and E5/E9, are not here.
- **The poly sense resistors are typical at all 75 conditions.** All five
  process sections of the pinned `sky130.lib.spice` include
  `r+c/res_typical__cap_typical.spice`, so `XRS1`/`XRS2`
  (`res_high_po_1p41`) see no resistor corner anywhere in this grid. The sense
  divider is matched, so V_OS is first-order insensitive to *absolute* R — that
  is reasoning from the topology, not a measurement — and R **mismatch** is a
  Monte Carlo question. This is a limitation to record, not a reason to change
  the spec.
- **Measured at the driver output, not through the pad cell** — see below.
  **[Annotated 2026-11-15: resolved by the addendum below (issue #116). The
  corrected cell is now instantiated and the grid re-run; the limitation
  applied to the run recorded above, not to the addendum's run.]**
- The three disabled pre-emphasis slices are present and off; D3's enabled
  settings are not exercised.

### Why the pad cell is not in the deck

> **[Annotated 2026-11-15, issue #116: this section describes the run recorded
> above, whose deck deliberately omitted the then-defective cell. The corrected
> cell (`cd0c89a`) IS instantiated in the deck as now committed, and the G75
> grid has been re-run with it attached — see the addendum below. The rows
> here are kept verbatim as the evidence this bench's original decision rested
> on.]**

E1 and E2 are specified "at the pad". The `pad_cell` **as committed when this
bench was recorded** was nevertheless not instantiated, because it could not
carry a DC measurement: its ESD diode was declared with `area=4e14` — 400× the
model's own default — and shunted **107 mA** at 1.25 V. Measured on this host,
`tt`, 27 °C:

| Device under test | Shunt current at 1.25 V |
|---|---:|
| `pad_cell` as then committed | 107.4 mA |
| its ESD diode alone, as then committed | 107.4 mA |
| the same diode at the model default `area=1e12` | 268.6 µA |
| the ESD nfet alone (gate at VSSIO) | 6.4 pA |

That defect is **fixed**: filed as #100 and resolved by `cd0c89a` (PR #108),
which sizes the diode junction from the P1 budget (`area=64 perim=32`); #100 is
closed as completed. The rows above are kept as recorded — they are the
measurements this bench's decision rested on.

A first version of this bench did instantiate the then-committed cell on both
outputs: V_OD collapsed to 0.47 mV, V_OS to 0.23 mV, and the CMFB loop sat at a
starved zero-current operating point. The whole shunt was the diode and it
scaled with `area` exactly as the 400× ratio predicts; the ESD nfet was
correctly off. The diode's *orientation* is correct and must not be "fixed" —
the model subcircuit is `.subckt sky130_fd_pr__diode_pw2nd_11v0 N P` with body
`D0 N P`, so port 1 is the anode, and `XD1 VSSIO PAD` is therefore
reverse-biased for a positive pad, which is the ESD-to-VSSIO orientation
`DR-001` calls for.

With the pad cell absent, "at the pad" rests on an argument rather than a
simulated node: `pad_cell` is a **shunt-only** network — one reverse-biased
diode and one off ESD nfet, both from PAD to VSSIO — with **no series element
between the driver output and the pad**. At DC the driver output and the pad are
therefore the same node, and the cell's only DC effect is a shunt leakage. That
leakage is no longer an acceptance criterion — it is a **measurement**:
`sim/pad-dc/RECORD.md` ("DC shunt against the 3.5 mA tail") puts the corrected
cell's worst reverse shunt at the LVDS common mode at **2.04 nA** (`sf`,
125 °C), 5.8 × 10⁻⁷ of the 3.5 mA nominal tail, against the 107.4 mA measured
above before the fix. The equivalence argument therefore no longer rests on
topology alone. Re-running this bench with the corrected cell instantiated is
tracked in **#116** — **[done: see the 2026-11-15 addendum below.]**

## The wnflag trap

`options.ngspice_init: ["set wnflag=1", ...]` in `request.json` is **load-bearing
and must not be removed.** `wnflag` selects the multi-finger width convention:
with `nf > 1` it decides whether an instance's `W` is total width or width per
finger. The `driver` netlist uses `nf = 2, 3, 4` throughout, so the setting
changes the simulated geometry of nearly every device in it.

The first two submissions of this grid **aborted at all 75 conditions** with
`Fatal: Pclm = -0.12283 is not positive ... detected during BSIM4v5.5.0
parameter checking`, while the same request ran fine on this host. The cause was
not the models and not the engine — the staged model closure was identical (319
files, same `models_lib_sha256`) and the worker's ngspice binary is **byte-for-byte
the same build** as this host's. It was that this host's `$HOME/.spiceinit`
carries `set wnflag=1` and the fleet worker's image does not. Pointing `HOME` at
a directory whose `.spiceinit` set `wnflag=0` reproduced the identical fatal
locally, and declaring the setting in the request produced values matching the
host-`.spiceinit` run **bit for bit** on all eight measurements.

The abort was luck: a parameter happened to leave its valid range. The quiet
version of this failure is a full grid of plausible-looking numbers simulated at
the wrong device geometry, graded and committed as evidence. Declaring the init
lines in the request is what makes this record reproducible on any host.

Filed generically as
[`2AMLogic/klayout-tools#5648`](https://github.com/2AMLogic/klayout-tools/issues/5648)
(a `klt sim` report pins the netlist, models, PDK, engine version and engine
binary hash, but not the init file that also changes the numbers).

## Tool friction filed

| Issue | Gap |
|---|---|
| [klayout-tools#5644](https://github.com/2AMLogic/klayout-tools/issues/5644) | `--op-lint` never expands subcircuits whose `.subckt` is in the model library (PDK resistor primitives), so those devices go unlinted |
| [klayout-tools#5645](https://github.com/2AMLogic/klayout-tools/issues/5645) | a request field the batch runner cannot honor is refused only **after** the whole grid has run, and `--dry-run` reports `valid`; cost one full 75-unit grid |
| [klayout-tools#5648](https://github.com/2AMLogic/klayout-tools/issues/5648) | results depend on the host's ambient `.spiceinit`, which the report's `environment` block does not record |

The G75 grid itself needed **no** new `klt` capability: `corners.supply_v`
index-zips the rail pairs into one axis, giving 75 units directly.

`analysis.op_check` (a metastability check on the enable-path level shifter,
which is a cross-coupled latch) was dropped from the request: the fleet runner
image predates the field and refuses the whole run rather than grading without
it. The question it would have answered is covered instead by the three
`--op-lint` runs above, which report that path's devices and node voltages
directly.

## Per-condition results

All 75 conditions, V_OD and V_OS in both data states, ΔV_OD and ΔV_OS, and the
pass/fail mark per spec row. Grouped by process, then supply pair, then
temperature.

| # | Process | T (°C) | VCCD / VDDIO (V) | V_OD state 1 (mV) | V_OD state 0 (mV) | V_OS state 1 (mV) | V_OS state 0 (mV) | ΔV_OD (mV) | ΔV_OS (mV) | E1 | E2 win | E2 band | E3 | E4 DC |
|---:|---|---:|---|---:|---:|---:|---:|---:|---:|:--:|:--:|:--:|:--:|:--:|
| 1 | tt | -40 | 1.62 / 2.97 | 227.8 | 227.8 | 1252.7 | 1252.7 | +0.0004 | +0.0000 | **FAIL** | pass | pass | pass | pass |
| 2 | tt | 27 | 1.62 / 2.97 | 294.4 | 294.4 | 1258.5 | 1258.5 | +0.0006 | +0.0000 | pass | pass | pass | pass | pass |
| 3 | tt | 125 | 1.62 / 2.97 | 299.9 | 299.9 | 1528.5 | 1528.5 | -0.0001 | +0.0002 | pass | **FAIL** | **FAIL** | pass | pass |
| 4 | tt | -40 | 1.80 / 3.30 | 348.7 | 348.7 | 1251.4 | 1251.4 | -0.0013 | -0.0000 | pass | pass | pass | pass | pass |
| 5 | tt | 27 | 1.80 / 3.30 | 350.0 | 350.0 | 1253.7 | 1253.7 | +0.0000 | +0.0000 | pass | pass | pass | pass | pass |
| 6 | tt | 125 | 1.80 / 3.30 | 343.6 | 343.6 | 1262.7 | 1262.7 | -0.0000 | +0.0000 | pass | pass | pass | pass | pass |
| 7 | tt | -40 | 1.98 / 3.63 | 364.7 | 364.7 | 1248.4 | 1248.4 | -0.0000 | -0.0000 | pass | pass | pass | pass | pass |
| 8 | tt | 27 | 1.98 / 3.63 | 365.9 | 365.9 | 1249.1 | 1249.1 | -0.0000 | -0.0000 | pass | pass | pass | pass | pass |
| 9 | tt | 125 | 1.98 / 3.63 | 362.3 | 362.3 | 1252.7 | 1252.7 | -0.0000 | +0.0000 | pass | pass | pass | pass | pass |
| 10 | tt | -40 | 1.62 / 3.63 | 365.5 | 365.5 | 1249.7 | 1249.7 | -0.0002 | -0.0000 | pass | pass | pass | pass | pass |
| 11 | tt | 27 | 1.62 / 3.63 | 366.5 | 366.5 | 1253.3 | 1253.3 | +0.0000 | +0.0000 | pass | pass | pass | pass | pass |
| 12 | tt | 125 | 1.62 / 3.63 | 357.8 | 357.8 | 1422.4 | 1422.4 | +0.0001 | -0.0021 | pass | **FAIL** | **FAIL** | pass | pass |
| 13 | tt | -40 | 1.98 / 2.97 | 227.1 | 227.1 | 1252.4 | 1252.4 | +0.0040 | +0.0001 | **FAIL** | pass | pass | pass | pass |
| 14 | tt | 27 | 1.98 / 2.97 | 293.7 | 293.7 | 1255.8 | 1255.8 | -0.0057 | -0.0002 | pass | pass | pass | pass | pass |
| 15 | tt | 125 | 1.98 / 2.97 | 314.3 | 314.3 | 1263.7 | 1263.7 | -0.0001 | -0.0000 | pass | pass | pass | pass | pass |
| 16 | ff | -40 | 1.62 / 2.97 | 320.5 | 320.5 | 1253.5 | 1253.5 | -0.0023 | -0.0001 | pass | pass | pass | pass | pass |
| 17 | ff | 27 | 1.62 / 2.97 | 331.9 | 331.9 | 1257.1 | 1257.1 | +0.0000 | +0.0000 | pass | pass | pass | pass | pass |
| 18 | ff | 125 | 1.62 / 2.97 | 324.1 | 324.1 | 1269.7 | 1269.7 | +0.0000 | +0.0000 | pass | pass | pass | pass | pass |
| 19 | ff | -40 | 1.80 / 3.30 | 350.6 | 350.6 | 1250.0 | 1250.0 | +0.0000 | -0.0000 | pass | pass | pass | pass | pass |
| 20 | ff | 27 | 1.80 / 3.30 | 351.7 | 351.7 | 1251.3 | 1251.3 | -0.0000 | -0.0000 | pass | pass | pass | pass | pass |
| 21 | ff | 125 | 1.80 / 3.30 | 348.0 | 348.0 | 1256.0 | 1256.0 | -0.0000 | +0.0000 | pass | pass | pass | pass | pass |
| 22 | ff | -40 | 1.98 / 3.63 | 363.3 | 363.3 | 1247.1 | 1247.1 | +0.0000 | +0.0000 | pass | pass | pass | pass | pass |
| 23 | ff | 27 | 1.98 / 3.63 | 366.1 | 366.1 | 1247.3 | 1247.3 | -0.0000 | +0.0000 | pass | pass | pass | pass | pass |
| 24 | ff | 125 | 1.98 / 3.63 | 364.4 | 364.4 | 1248.9 | 1248.9 | +0.0000 | -0.0000 | pass | pass | pass | pass | pass |
| 25 | ff | -40 | 1.62 / 3.63 | 363.6 | 363.6 | 1247.7 | 1247.7 | -0.0000 | -0.0000 | pass | pass | pass | pass | pass |
| 26 | ff | 27 | 1.62 / 3.63 | 366.4 | 366.4 | 1249.2 | 1249.2 | -0.0000 | -0.0000 | pass | pass | pass | pass | pass |
| 27 | ff | 125 | 1.62 / 3.63 | 364.0 | 364.0 | 1256.4 | 1256.4 | -0.0000 | +0.0000 | pass | pass | pass | pass | pass |
| 28 | ff | -40 | 1.98 / 2.97 | 320.0 | 320.0 | 1253.0 | 1253.0 | -0.0012 | -0.0000 | pass | pass | pass | pass | pass |
| 29 | ff | 27 | 1.98 / 2.97 | 331.4 | 331.4 | 1255.1 | 1255.1 | -0.0001 | -0.0000 | pass | pass | pass | pass | pass |
| 30 | ff | 125 | 1.98 / 2.97 | 324.3 | 324.3 | 1259.9 | 1259.9 | -0.0000 | -0.0000 | pass | pass | pass | pass | pass |
| 31 | ss | -40 | 1.62 / 2.97 | 146.7 | 146.7 | 1252.0 | 1252.0 | -0.0060 | -0.0002 | **FAIL** | pass | pass | pass | pass |
| 32 | ss | 27 | 1.62 / 2.97 | 212.3 | 212.3 | 1256.4 | 1256.4 | +0.0075 | +0.0005 | **FAIL** | pass | pass | pass | pass |
| 33 | ss | 125 | 1.62 / 2.97 | 246.6 | 246.6 | 1772.6 | 1772.6 | +0.0008 | -0.0188 | **FAIL** | **FAIL** | **FAIL** | pass | pass |
| 34 | ss | -40 | 1.80 / 3.30 | 267.3 | 267.3 | 1251.1 | 1251.1 | +0.0001 | -0.0000 | pass | pass | pass | pass | pass |
| 35 | ss | 27 | 1.80 / 3.30 | 324.2 | 324.2 | 1255.7 | 1255.7 | -0.0052 | -0.0003 | pass | pass | pass | pass | pass |
| 36 | ss | 125 | 1.80 / 3.30 | 328.0 | 328.0 | 1538.3 | 1538.3 | +0.0001 | -0.0042 | pass | **FAIL** | **FAIL** | pass | pass |
| 37 | ss | -40 | 1.98 / 3.63 | 366.8 | 366.8 | 1249.7 | 1249.7 | -0.0002 | -0.0000 | pass | pass | pass | pass | pass |
| 38 | ss | 27 | 1.98 / 3.63 | 366.8 | 366.8 | 1251.4 | 1251.4 | +0.0000 | -0.0000 | pass | pass | pass | pass | pass |
| 39 | ss | 125 | 1.98 / 3.63 | 360.9 | 360.9 | 1258.7 | 1258.7 | +0.0000 | -0.0000 | pass | pass | pass | pass | pass |
| 40 | ss | -40 | 1.62 / 3.63 | 368.3 | 368.3 | 1253.0 | 1253.0 | -0.0001 | -0.0000 | pass | pass | pass | pass | pass |
| 41 | ss | 27 | 1.62 / 3.63 | 364.3 | 364.3 | 1432.8 | 1432.8 | -0.0003 | +0.0153 | pass | **FAIL** | **FAIL** | pass | pass |
| 42 | ss | 125 | 1.62 / 3.63 | 217.1 | 217.1 | 2342.2 | 2342.2 | -0.0001 | +0.0002 | **FAIL** | **FAIL** | **FAIL** | pass | pass |
| 43 | ss | -40 | 1.98 / 2.97 | 146.1 | 146.1 | 1251.7 | 1251.7 | -0.0035 | -0.0001 | **FAIL** | pass | pass | pass | pass |
| 44 | ss | 27 | 1.98 / 2.97 | 211.6 | 211.6 | 1254.6 | 1254.6 | +0.0027 | +0.0001 | **FAIL** | pass | pass | pass | pass |
| 45 | ss | 125 | 1.98 / 2.97 | 281.0 | 281.0 | 1265.3 | 1265.3 | -0.0001 | -0.0001 | pass | pass | pass | pass | pass |
| 46 | sf | -40 | 1.62 / 2.97 | 117.5 | 117.5 | 1251.3 | 1251.3 | -0.0027 | -0.0001 | **FAIL** | pass | pass | pass | pass |
| 47 | sf | 27 | 1.62 / 2.97 | 181.8 | 181.8 | 1253.9 | 1253.9 | +0.0071 | +0.0003 | **FAIL** | pass | pass | pass | pass |
| 48 | sf | 125 | 1.62 / 2.97 | 255.8 | 255.8 | 1262.4 | 1262.4 | -0.0042 | -0.0005 | pass | pass | pass | pass | pass |
| 49 | sf | -40 | 1.80 / 3.30 | 228.6 | 228.6 | 1250.0 | 1250.0 | -0.0089 | -0.0002 | **FAIL** | pass | pass | pass | pass |
| 50 | sf | 27 | 1.80 / 3.30 | 288.1 | 288.1 | 1252.2 | 1252.2 | -0.0018 | -0.0001 | pass | pass | pass | pass | pass |
| 51 | sf | 125 | 1.80 / 3.30 | 332.5 | 332.5 | 1258.6 | 1258.6 | +0.0002 | +0.0000 | pass | pass | pass | pass | pass |
| 52 | sf | -40 | 1.98 / 3.63 | 355.9 | 355.9 | 1249.0 | 1249.0 | +0.0021 | +0.0000 | pass | pass | pass | pass | pass |
| 53 | sf | 27 | 1.98 / 3.63 | 361.6 | 361.6 | 1249.8 | 1249.8 | -0.0001 | -0.0000 | pass | pass | pass | pass | pass |
| 54 | sf | 125 | 1.98 / 3.63 | 356.5 | 356.5 | 1252.3 | 1252.3 | -0.0000 | -0.0000 | pass | pass | pass | pass | pass |
| 55 | sf | -40 | 1.62 / 3.63 | 357.4 | 357.4 | 1249.5 | 1249.5 | -0.0034 | -0.0001 | pass | pass | pass | pass | pass |
| 56 | sf | 27 | 1.62 / 3.63 | 362.5 | 362.5 | 1251.4 | 1251.4 | +0.0000 | +0.0000 | pass | pass | pass | pass | pass |
| 57 | sf | 125 | 1.62 / 3.63 | 357.0 | 357.0 | 1258.3 | 1258.3 | -0.0000 | -0.0000 | pass | pass | pass | pass | pass |
| 58 | sf | -40 | 1.98 / 2.97 | 117.1 | 117.1 | 1251.2 | 1251.2 | -0.0026 | -0.0001 | **FAIL** | pass | pass | pass | pass |
| 59 | sf | 27 | 1.98 / 2.97 | 181.1 | 181.1 | 1253.6 | 1253.6 | +0.0057 | +0.0002 | **FAIL** | pass | pass | pass | pass |
| 60 | sf | 125 | 1.98 / 2.97 | 254.9 | 254.9 | 1259.8 | 1259.8 | -0.0009 | -0.0001 | pass | pass | pass | pass | pass |
| 61 | fs | -40 | 1.62 / 2.97 | 309.1 | 309.1 | 1770.2 | 1770.2 | +0.0022 | -0.0240 | pass | **FAIL** | **FAIL** | pass | pass |
| 62 | fs | 27 | 1.62 / 2.97 | 262.0 | 262.0 | 1967.2 | 1967.2 | -0.0142 | +0.0586 | pass | **FAIL** | **FAIL** | pass | pass |
| 63 | fs | 125 | 1.62 / 2.97 | 165.0 | 165.0 | 2162.1 | 2162.1 | -0.0010 | +0.0034 | **FAIL** | **FAIL** | **FAIL** | pass | pass |
| 64 | fs | -40 | 1.80 / 3.30 | 349.2 | 349.2 | 1251.6 | 1251.6 | -0.0000 | -0.0000 | pass | pass | pass | pass | pass |
| 65 | fs | 27 | 1.80 / 3.30 | 350.2 | 350.2 | 1255.9 | 1255.9 | -0.0000 | -0.0000 | pass | pass | pass | pass | pass |
| 66 | fs | 125 | 1.80 / 3.30 | 301.1 | 301.1 | 1882.5 | 1882.6 | +0.0011 | -0.0066 | pass | **FAIL** | **FAIL** | pass | pass |
| 67 | fs | -40 | 1.98 / 3.63 | 361.7 | 361.7 | 1248.1 | 1248.1 | +0.0000 | -0.0000 | pass | pass | pass | pass | pass |
| 68 | fs | 27 | 1.98 / 3.63 | 364.4 | 364.4 | 1249.4 | 1249.4 | -0.0000 | +0.0000 | pass | pass | pass | pass | pass |
| 69 | fs | 125 | 1.98 / 3.63 | 362.6 | 362.6 | 1256.7 | 1256.7 | -0.0000 | +0.0000 | pass | pass | pass | pass | pass |
| 70 | fs | -40 | 1.62 / 3.63 | 361.9 | 361.9 | 1251.8 | 1251.8 | -0.0000 | -0.0000 | pass | pass | pass | pass | pass |
| 71 | fs | 27 | 1.62 / 3.63 | 339.2 | 339.2 | 1788.2 | 1788.3 | +0.0044 | -0.0352 | pass | **FAIL** | **FAIL** | pass | pass |
| 72 | fs | 125 | 1.62 / 3.63 | 127.5 | 127.5 | 2592.9 | 2592.9 | +0.0002 | -0.0010 | **FAIL** | **FAIL** | **FAIL** | pass | pass |
| 73 | fs | -40 | 1.98 / 2.97 | 331.0 | 331.0 | 1254.0 | 1254.0 | -0.0000 | -0.0000 | pass | pass | pass | pass | pass |
| 74 | fs | 27 | 1.98 / 2.97 | 330.5 | 330.5 | 1257.3 | 1257.3 | -0.0000 | -0.0001 | pass | pass | pass | pass | pass |
| 75 | fs | 125 | 1.98 / 2.97 | 315.4 | 315.4 | 1427.1 | 1427.1 | +0.0006 | -0.0105 | pass | **FAIL** | **FAIL** | pass | pass |

## Addendum — 2026-11-15: the G75 grid re-run with the corrected pad cell attached (#116)

**Nothing above this section has been rewritten** — it records the run made
without the pad cell and stays as the baseline this addendum reconciles
against. This addendum records the second run: same bench, same request
semantics, the corrected `pad_cell` (`cd0c89a`, PR #108) instantiated on all
four output nodes behind ideal 0 V ammeters.

**The headline is unchanged: 51 of 75 conditions pass every row, 24 miss at
least one, 0 errored, 0 inconclusive.** No condition's pass flag changed and no
condition's V_OD or V_OS moved by more than 1 mV (largest movement anywhere in
the grid: 0.104 mV — see Reconciliation). E1/E2 are now graded at a simulated
pad node instead of by the DC-equivalence argument, and the argument's
prediction — unchanged pass counts — is confirmed by simulation, not by
reasoning.

### What changed in the deck and the request

- `driver_dc.spice` gains `.include ../../design/pad_cell/pad_cell.spice` and
  four `pad_cell` instances, one per output node (`outp1`, `outn1`, `outp0`,
  `outn0`), identically, each behind an ideal 0 V ammeter (`VPCP1`/`VPCN1`/
  `VPCP0`/`VPCN0`, DR-007-labelled) in the **shunt** branch — between the pad
  node and the cell's `PAD` pin, so it carries only the cell's shunt current;
  the 100 Ω loads stay directly across the pad nodes. No change to `IREF`
  (still 54.3 µA, frozen), `VCMREF`, the gate-drive pattern, the loads, or any
  device size. Instantiating one instance and not the other, or one side and
  not its mirror, would have manufactured a spurious ΔV_OD/ΔV_OS out of this
  bench's own asymmetry — hence all four.
- `request.json` gains exactly two entries, both **ungraded diagnostic
  observers** (`ishunt_p1` / `ishunt_n1`, `expr: abs(i(vpcp1))` /
  `abs(i(vpcn1))`, unit A, **no `limits`**): one per side of instance 1;
  instance 0 mirrors the cells. **The eight graded `measurements` entries are
  byte-identical** to the recorded run, as are `options.ngspice_init`,
  `options.stage_model_inputs`, `node_voltage_bounds` and
  `batch.capacity_wait_s`. Because `pad_cell` adds no series element, the
  graded nodes are the pad nodes the moment the cells are on them, so the new
  grid is comparable to the recorded one condition-for-condition with no
  expression change.
- Nothing under `spec/` was touched; no graded limit was changed; a condition
  that missed before and misses again is still a recorded miss.

### Provenance

| Field | Value |
|---|---|
| Repo base commit | `7b02f9dca35c493641c62183ecc2d5dfe920b263` (inputs below are content-hashed) |
| PDK | sky130A, open_pdks `f6eeac7dad085ffcc829ccfd721f7b4ce39edcf7` (unchanged) |
| Model library sha256 | `17c208a699228f5acb87bf59c09c22a4c4d3937b6766b4957737d34e8e075f64` (`sky130.lib.spice`, unchanged) |
| Testbench sha256 | `c522327d7f0994e51bb0774f95911b54a669639ac9633743d99f476860e06ed8` (`driver_dc.spice` **as run** — identical to the committed deck) |
| DUT netlist sha256 | `5f008c909faf1fe3d3cc5dd43a9146fa5db9a7cf605634fbf37f912075959137` (`design/driver/driver.spice`, unchanged) |
| Pad cell sha256 | `11be4ca2e27e2f1fa4968792dd61a3af6a8bad9f7f755e344a306ff54f18e116` (`design/pad_cell/pad_cell.spice`, new in the closure) |
| Client | `klt 0.9.3.dev3+gd5d57daf9a14`, klayout 0.30.13 (recorded run: `0.9.2.dev1022` — a third klt generation, see Reconciliation) |
| Runner | batch runner `klt 0.9.0`, `runner_compatibility: match` (same runner version as the recorded run) |
| Engine | ngspice 47 on the batch worker, binary sha256 `39ca1adb826660324c3626f72bd946ec40704f0f3fc8e243c623f76e24b3eee2` (byte-identical to the recorded run's and to this host's) |
| ngspice init | `set wnflag=1`, `set num_threads=1`, unchanged in the request — **still load-bearing, see "The wnflag trap"** (the pad cell's own devices are `nf=1`, which is why `sim/pad-dc/` needs no init; this request's driver devices with `nf = 2, 3, 4` decide it) |
| Backend | `batch`, job `klt-sim-0dc289f63be9`, 75 units, `options.stage_model_inputs: true` (319 model files staged), spot `m7i.4xlarge` (recorded run: `c7i.4xlarge`), job wall time 115 s |

Reproduce:

```console
PDK_ROOT=<pinned ciel root> klt sim sim/driver-dc/request.json \
    --backend batch --wait-for-capacity 600 \
    --report-out sim/driver-dc/results/report.json
```

Two solver notes for the new deck, both deliberately *not* acted on:

- **No `gmin` override.** `sim/pad-dc/` sets `gmin: [1e-15]` to resolve pA
  leakage; this request does not, because changing solver settings would
  perturb the grid whose comparability is the deliverable. At ngspice's default
  `gmin = 1e-12` each node carries a ~pA solver conductance to ground, so at
  the cold corners the shunt observers read the **floor**, not the device —
  reported below as a floor, never as a device figure.
- **The fleet's job-ceiling warning fired** (conservative serial bound 9120 s >
  ceiling 3600 s; the client suggests `remote.hosts: 3`). The job finished in
  115 s, two orders inside the ceiling, so sharding was not needed this run; a
  future grid of this shape with slower per-unit runtimes should shard per
  that warning rather than assume the same headroom.

### Single-corner probe before the fleet submit

Run locally (`--backend local`, one operating point — the only leg this host
runs locally) at `tt`/27 °C/1.80 V/3.30 V, on the committed deck and request,
**before** the 75-unit submit: host klt `0.9.3.dev3+gd5d57daf9a14`, host ngspice
47 (binary sha256 `39ca1adb…`, byte-identical to the fleet worker's), PDK
`~/.ciel` (open_pdks `f6eeac7…`):

| Quantity | Probe | Recorded baseline | Δ |
|---|---|---|---|
| V_OD state 1 | 349.9785 mV | 349.9785 mV | 0 |
| V_OD state 0 | 349.9785 mV | 349.9785 mV | 0 |
| V_OS state 1 | 1.2537480 V | 1.253748 V | 0 |
| V_OS state 0 | 1.2537480 V | 1.253748 V | 0 |
| `ishunt_p1` | 8.64 pA | — (not observed then) | new |
| `ishunt_n1` | 6.74 pA | — (not observed then) | new |

Attaching the corrected cell **moved the nominal V_OD/V_OS by nothing at the
report's 7-significant-digit precision** — the strongest single-condition
confirmation that the ammeter + shunt adds no series impedance to the graded
nodes. Only then was the grid submitted to the fleet.

### Reconciliation against the recorded grid

Per-row pass counts, condition-for-condition:

| Row | Recorded (no pad cell) | This run (pad cell attached) |
|---|---:|---:|
| E1 | 60 / 75 | **60 / 75** |
| E2 window | 62 / 75 | **62 / 75** |
| E2 regulation band | 62 / 75 | **62 / 75** |
| E3 | 75 / 75 | **75 / 75** |
| E4 (DC half) | 75 / 75 | **75 / 75** |
| any-miss | 24 / 75 | **24 / 75** |

0 errored, 0 inconclusive, and the committed `results/summary.json` carries a
value — not an `unavailable_measurement` — at all 75 conditions.

- **No condition's pass flag changed.** The 24 any-miss conditions are the same
  conditions missing the same rows as the recorded run.
- **No condition's V_OD or V_OS moved by more than 1 mV** — the naming
  threshold set for this reconciliation — so there are no individually-named
  conditions. The largest movement anywhere in the grid is **0.104 mV** (V_OS
  state 0, `fs`/1.62 V/2.97 V/27 °C), an order of magnitude inside the
  threshold; every delta is at solver-noise level.
- Observed ranges: V_OD **117.1148 – 368.2871 mV** (recorded: 117.1159 –
  368.2868 mV), V_OS **1.247141 – 2.592883 V** (recorded: 1.247141 – 2.592885
  V) — endpoints move only at the µV scale.
- |ΔV_OD| ≤ **19.4 µV**, |ΔV_OS| ≤ **110.8 µV** (recorded: 14.2 µV / 58.6 µV)
  — both far inside the 50 mV E3/E4 budget. The roughly-2× growth of these
  solver-noise residuals is not a design change: the four cells were
  instantiated symmetrically, and E3/E4 still pass at every condition. (As
  before, **do not read 75/75 as E3/E4 being met** — "Read E3 and E4 with
  care" above applies to this run unchanged.)
- Single-ended pad-node extremes from this run's committed summary: **2.6566 V**
  (`fs`/1.62 V/3.63 V/125 °C) and **1.0642 V** (`ff`/1.98 V/3.63 V/27 °C),
  matching the figures #116's curation derived from the recorded run — now
  with the cell attached and its shunt measured there.
- Three klt client generations (`0.9.2.dev1022` → `0.9.3.dev3`, same `0.9.0`
  batch runner) have now produced the same graded verdicts on this bench.

### The measured shunt

`ishunt_p1`/`ishunt_n1` are the first in-repo measurements of the corrected
cell **with the driver attached**, and they extend the characterised bias range
past `sim/pad-dc/`'s 2.4 V ceiling:

| Where | Pad node bias (V_OS ∓ V_OD/2) | `ishunt_p1` | `ishunt_n1` |
|---|---|---|---|
| nominal, `tt`/27 °C/1.80 V/3.30 V | 1.4287 / 1.0788 V | 8.64 pA | 6.74 pA |
| all 25 −40 °C corners | ≈1.07–1.92 V (upper end `fs`/1.62 V/2.97 V/−40 °C) | 6.6–9.7 pA | 5.4–8.2 pA |
| grid max, `sf`/1.62 V/3.63 V/125 °C | 1.4368 / 1.0798 V | **2.117 nA** | 1.982 nA |
| **`fs`/1.62 V/3.63 V/125 °C** | **2.6566** / 2.5291 V | **1.118 nA** | 1.109 nA |
| **`ss`/1.62 V/3.63 V/125 °C** | **2.4508** / 2.2337 V | **1.205 nA** | 1.185 nA |

- **The two >2.4 V conditions are now measured, not argued.** At a pad node of
  2.4508 V (`ss`) and 2.6566 V (`fs`) the cell shunts **1.1–1.2 nA** — six
  orders of magnitude below the 3.5 mA nominal tail, and *smaller* than the
  grid's own maximum. This was the bias range no existing measurement covered
  (the strongest reason this run spent 75 fleet units), and the answer is that
  the reverse-biased ESD diode's leakage follows the **process flavour and
  temperature** far more than the reverse bias: the grid maximum, 2.117 nA,
  sits at `sf`/125 °C with the pad node at only 1.44 V — consistent with
  `sim/pad-dc/RECORD.md`'s worst-case 2.04 nA at `sf`/125 °C at 1.25 V,
  measured there without the driver. A >2.4 V pad bias does **not** buy a
  proportionally larger shunt, and in particular buys nothing close to the
  107 mA the pre-fix cell shunted.
- **The −40 °C rows are the gmin floor, not a device figure.** At −40 °C the
  observers read 5–10 pA; ngspice's default `gmin = 1e-12` puts a ~pA solver
  conductance on each node (the pad node at ~1.25 V alone explains ~1.25 pA,
  and the ammeter's floating `pcp*` node adds its own). `sim/pad-dc/` needed
  `gmin = 1e-15` to resolve true pA-scale device leakage; this run keeps the
  default to preserve grid comparability, so those rows are a floor — quoted
  as such and carried nowhere as device leakage.
- The p1/n1 pairs differ because the two outputs of a state sit at *different*
  absolute voltages (V_OS ± V_OD/2 → different reverse biases → different
  diode leakage), not because of asymmetric instantiation; the symmetric
  instantiation is evidenced by E3/E4 staying at solver noise across all 75.

### What this still does not close

Unchanged from this record's headline: **this bench closes no spec row.** E1–E4
remain statistical rows owing the local-mismatch Monte Carlo, and E4's
`V_OS(PP)` half remains transient and out of scope. The E8 / thin-oxide stress
question at the three conditions where V_OS exceeds 1.98 V is re-observed here
under the same numbers and remains unresolved. Sizing closure starts from this
record plus that Monte Carlo.

## Addendum — 2026-11-30: the G75 grid re-run on the `XMPW`-bulk revision (#193)

**Nothing above this section has been rewritten.** This addendum records the
fifth run of this grid, and the first on the `driver.spice` that `main` ships:
the one whose tail device's body sits on the floating well — `XMPS TOP PG VDDIO
XMPW` — wired by PR #187 (`272f5ab`). The two runs in between were recorded
without an entry here and are named now so the chain is readable: PR #175's
`results/issue-167-regression/` (the **#175 baseline**, `driver.spice`
`5f008c90…`, the driver before `XMQT`/`XMPW` existed) and PR #187's
`results/issue-178-regression/` (`7f862a88…` — `XMQT`/`XMPW` added, but `XMPS`
still `TOP PG VDDIO VDDIO`). That second run was committed at `c2f9c7a`, *before*
the bulk was rewired, so until now no committed powered evidence described the
circuit the repository ships. `sim/unpowered-pad/RECORD.md`'s "Powered-mode
regression check" sections cite both runs and stand as written.

**The headline is unchanged: 51 of 75 conditions pass every row, 24 miss at
least one, 0 errored, 0 inconclusive — and the 24 are the identical set as the
#175 baseline.** No condition's pass flag changed on any row, against either
earlier run. Because the any-miss set did not change, there is no changed
condition to name (the issue's third criterion is vacuous on this run); the 24
are listed below so the set can be checked against the baseline from this
record alone.

### What changed, and what did not

- **Only one functional line of the DUT.** `git diff c2f9c7a 1ca8d7e --
  design/driver/driver.spice` is `XMPS TOP PG VDDIO VDDIO` → `XMPS TOP PG VDDIO
  XMPW` plus `** sch_path`/`** sym_path` comment headers. `pad_cell.spice`,
  `driver_dc.spice` and `request.json` are byte-identical to the
  `issue-178-regression` run: the request's `request_sha256` is `720db9bc…` in
  both runs' receipts, so the design netlist is the **only** variable between
  that run and this one.
- Nothing under `spec/` was touched; no limit, stimulus, solver option or
  `.nodeset` was changed; `IREF` is still the frozen 54.3 µA. A condition that
  missed before and misses again is still a recorded miss.

### Provenance

| Field | Value |
|---|---|
| Repo base commit | `1ca8d7eafa8bd3fc792910b6f20cccc1801bdb83` (`main` at run time, the merge of PR #187; inputs below are content-hashed). `origin/main` has since advanced to `e09ca7a` (PR #206, unpowered-pad docs only); `design/driver/driver.spice` there still hashes to the DUT value below |
| PDK | sky130A, open_pdks `f6eeac7dad085ffcc829ccfd721f7b4ce39edcf7` (unchanged); client resolved `~/.ciel` first-match, `PDK_ROOT` not set |
| Model library sha256 | `17c208a699228f5acb87bf59c09c22a4c4d3937b6766b4957737d34e8e075f64` (`sky130.lib.spice`, unchanged); 319 model files staged, as in every recorded run |
| Testbench sha256 | `c522327d7f0994e51bb0774f95911b54a669639ac9633743d99f476860e06ed8` (`driver_dc.spice`, unchanged) |
| DUT netlist sha256 | **`a8972a3e2c18c48919db8b1ac439aff795b9e2cf088dc8d81de34613b90bddb5`** (`design/driver/driver.spice`, `.include`d — the `XMPW`-bulk revision; recorded in the report's `environment.netlist_closure`, not only the wrapper's hash) |
| Pad cell sha256 | `11be4ca2e27e2f1fa4968792dd61a3af6a8bad9f7f755e344a306ff54f18e116` (unchanged) |
| Client | `klt 0.9.3.dev6167+g368d3dedaf37`, klayout 0.30.13 (earlier runs: `dev2575`) |
| Runner | batch runner `klt 0.9.0`, `runner_compatibility: match` (same runner version as every recorded run) |
| Engine | ngspice 47 on the batch worker, banner creation date `2026-11-13 23:19:32 UTC` — the same banner as every recorded run of this bench. Worker binary sha256 `e12148baf532d879d2e2053cecc5b498680bd4156a0dc3f69ce4f83e741e1314`; this host's is `39ca1adb…` — `engine_build_comparison: match` on the banner, `digest: mismatch` (see below) |
| ngspice init | `set wnflag=1`, `set num_threads=1`, declared in the request and unchanged — **still load-bearing, see "The wnflag trap"**; the report flags it `unverified` (see below) |
| Backend | `batch`, job **`klt-sim-fe3f223d7a67`**, 75 units, spot `c7i.4xlarge`, `us-east-1b`, job wall time 126 s (unit runtimes 11.1–12.4 s each, 862.9 s in total) |

Reproduce (blocking form; this run used the asynchronous form of the same
command — `--submit-only`, then `--job-status`, then `--attach
klt-sim-fe3f223d7a67` with the same request and `-o` — same pre-submit gates,
same report envelope, `environment.remote.job_id` set):

```console
PDK_ROOT=<pinned ciel root> klt sim sim/driver-dc/request.json \
    --backend batch --wait-for-capacity 600 \
    -o sim/driver-dc/results/issue-193-regression
```

Results: `results/issue-193-regression/report.json` (the `klt sim` envelope,
committed verbatim), `batch-receipt.json` (the submit-time receipt; its `state`
is `null` because it was written before the job ended — the terminal state,
`failed` / exit 3, is in the report's `environment.remote`) and `summary.json`
(per-condition values and per-row pass flags, the same schema as
`results/summary.json`). The job state `failed` is the **verdict** exit code —
"a corner or measurement failed", 24 of 75 — not a runner crash and not the
whole-job ceiling.

**Capacity.** The first submit (`klt-sim-3331e4a453d2`) was refused with
`batch_no_capacity` after the full 600 s budget, six launch attempts: *240 vCPU
already running + 1 instance of up to 32 vCPU exceeds `BATCH_MAX_VCPU=224`*.
No unit ran and nothing is recorded from it; the grid was not run locally. The
second submit — same command, same request bytes — launched 418 s into the
capacity wait (submitted 23:48:18 UTC, launched 23:55:16 UTC) and is the run
recorded here. The job-ceiling warning fired again
(conservative serial bound 9120 s > ceiling 3600 s); the job ran 126 s, so
sharding was again not needed.

### Reconciliation against the two earlier runs

Per-row pass counts, condition for condition:

| Row | #175 baseline (`5f008c90…`) | PR #187 run (`7f862a88…`) | **This run (`a8972a3e…`)** |
|---|---:|---:|---:|
| E1 | 60 / 75 | 60 / 75 | **60 / 75** |
| E2 window | 62 / 75 | 62 / 75 | **62 / 75** |
| E2 regulation band | 62 / 75 | 62 / 75 | **62 / 75** |
| E3 | 75 / 75 | 75 / 75 | **75 / 75** |
| E4 (DC half) | 75 / 75 | 75 / 75 | **75 / 75** |
| any-miss | 24 / 75 | 24 / 75 | **24 / 75** |
| errored / inconclusive | 0 / 0 | 0 / 0 | **0 / 0** |

Movement of the graded quantities, computed condition-for-condition from the
committed reports:

| Compared with | Over the 51 conditions that pass in both runs | Anywhere in the grid |
|---|---|---|
| **`issue-178-regression`** (`7f862a88…`) — isolates the bulk rewiring | \|ΔV_OS\| ≤ **6 µV**, \|ΔV_OD\| ≤ **0.021 mV**; worst margin shrinkage 0.0205 mV (`ss`/1.98 V/2.97 V/125 °C, V_OD state 0); largest growth +0.0069 mV | \|ΔV_OS\| ≤ 110 µV (`ss`/1.62 V/3.63 V/27 °C, an E2 miss in both runs); \|ΔV_OD\| ≤ 0.021 mV |
| **`issue-167-regression`** (`5f008c90…`) — the #175 baseline | \|ΔV_OS\| ≤ 17 µV, \|ΔV_OD\| ≤ 0.30 mV; worst margin shrinkage 0.3000 mV (`ss`/1.62 V/3.63 V/−40 °C) | 110.6 mV of V_OS at `fs`/1.62 V/3.63 V/125 °C — a gross E2 miss in both runs, whose margin *improves* (−1.218 → −1.107 V) |

- **The second row is, to the digit, what the PR #187 review measured for
  `issue-178-regression` against the same baseline.** Everything that moved
  between #175 and today moved with the `XMQT`/`XMPW` *addition*, before the
  bulk was rewired; the rewiring itself moved nothing beyond the µV scale. This
  is the grid-scale confirmation of the single-corner probe recorded on the
  issue, and it reproduces that probe at its nominal condition to every
  reported digit (`tt`/27 °C/1.80 V/3.30 V: V_OS 1.253748 V, V_OD 349.9787 mV,
  ΔV_OS 2.9 × 10⁻¹⁰ V).
- Observed ranges: V_OD **117.1340 – 368.5868 mV**, V_OS **1.247141 – 2.482242
  V** (the #175 baseline's V_OS ceiling was 2.5929 V; it moved with the
  `XMQT`/`XMPW` addition, not with the bulk). E1 still misses at 15 conditions
  (12 of them at VDDIO = 2.97 V; worst `sf`/1.98 V/2.97 V/−40 °C, 117.1 mV) and
  E2 at 13 (10 at VCCD = 1.62 V, 9 at 125 °C, every one *above* the window;
  worst `fs`/1.62 V/3.63 V/125 °C, 2.4822 V), with zero band-only misses — the
  same distributions as the headline above. |ΔV_OD| ≤ 16.0 µV and |ΔV_OS| ≤
  66.3 µV — solver noise on quantities that are zero by construction; **do not
  read 75/75 as E3/E4 being met** ("Read E3 and E4 with care" applies
  unchanged).
- The shunt observers read as before: nominal 8.64 / 6.74 pA, grid maximum
  **2.117 nA** (`sf`/1.62 V/3.63 V/125 °C, pad node 1.44 V), and 1.1–1.2 nA at
  the two pad nodes above 2.4 V (`fs` and `ss` at 1.62 V/3.63 V/125 °C, 2.5525
  V and 2.4460 V). The −40 °C rows are still the gmin floor, not a device
  figure.
- The E8 / thin-oxide observation stands under the same three conditions: V_OS
  exceeds 1.98 V at `fs`/1.62 V/3.63 V/125 °C (2.482 V), `ss`/1.62 V/3.63 V/125
  °C (2.338 V) and `fs`/1.62 V/2.97 V/125 °C (2.159 V). Not an E8 verdict; a
  device-stress question for the sizing follow-up.

### The 24 any-miss conditions (identical to the #175 baseline)

Grouped by process. "Misses" names the spec rows that condition fails; E3
and E4 pass everywhere.

| Process | T (°C) | VCCD / VDDIO (V) | Misses | V_OD (mV) | V_OS (V) |
|---|---:|---|---|---:|---:|
| `tt` | −40 | 1.62 / 2.97 | E1 | 227.9 | 1.2527 |
| `tt` | 125 | 1.62 / 2.97 | E2 | 299.9 | 1.5284 |
| `tt` | 125 | 1.62 / 3.63 | E2 | 357.8 | 1.4222 |
| `tt` | −40 | 1.98 / 2.97 | E1 | 227.1 | 1.2524 |
| `ss` | −40 | 1.62 / 2.97 | E1 | 146.8 | 1.2520 |
| `ss` | 27 | 1.62 / 2.97 | E1 | 212.4 | 1.2564 |
| `ss` | 125 | 1.62 / 2.97 | E1 + E2 | 246.5 | 1.7734 |
| `ss` | 125 | 1.80 / 3.30 | E2 | 328.0 | 1.5382 |
| `ss` | 27 | 1.62 / 3.63 | E2 | 364.3 | 1.4334 |
| `ss` | 125 | 1.62 / 3.63 | E1 + E2 | 216.1 | 2.3380 |
| `ss` | −40 | 1.98 / 2.97 | E1 | 146.1 | 1.2517 |
| `ss` | 27 | 1.98 / 2.97 | E1 | 211.6 | 1.2546 |
| `sf` | −40 | 1.62 / 2.97 | E1 | 117.6 | 1.2513 |
| `sf` | 27 | 1.62 / 2.97 | E1 | 181.8 | 1.2539 |
| `sf` | −40 | 1.80 / 3.30 | E1 | 228.7 | 1.2500 |
| `sf` | −40 | 1.98 / 2.97 | E1 | 117.1 | 1.2512 |
| `sf` | 27 | 1.98 / 2.97 | E1 | 181.1 | 1.2536 |
| `fs` | −40 | 1.62 / 2.97 | E2 | 308.8 | 1.7750 |
| `fs` | 27 | 1.62 / 2.97 | E2 | 262.7 | 1.9655 |
| `fs` | 125 | 1.62 / 2.97 | E1 + E2 | 165.1 | 2.1588 |
| `fs` | 125 | 1.80 / 3.30 | E2 | 301.2 | 1.8820 |
| `fs` | 27 | 1.62 / 3.63 | E2 | 339.5 | 1.7869 |
| `fs` | 125 | 1.62 / 3.63 | E1 + E2 | 140.5 | 2.4822 |
| `fs` | 125 | 1.98 / 2.97 | E2 | 315.4 | 1.4271 |

By process: `ss` 8, `fs` 7, `sf` 5, `tt` 4, `ff` 0 — the headline's
distribution. Eleven miss E1 only, nine E2 only, four both.

### Three things this report carries that the earlier ones did not

The earlier reports were produced by an older client on a worker that reported
less; none of the three is a graded miss, and none was acted on. Each is
recorded with the evidence that bears on it.

**1. Ten `nonconvergence` warnings, every one on a passing condition.**
`Warning: Dynamic gmin stepping failed` at `tt`/1.98 V/3.63 V (−40, 27 °C),
`tt`/1.62 V/3.63 V/−40 °C, `ff`/1.80 V/3.30 V (−40, 27 °C), `ff`/1.62 V/3.63 V
(−40, 27 °C), `fs`/1.80 V/3.30 V/−40 °C and `fs`/1.98 V/3.63 V (−40, 27 °C).
All ten exited 0, produced all ten measurements, grade **pass**, and differ
from the `issue-178-regression` run at the same conditions by |ΔV_OS| < 0.01 µV
and |ΔV_OD| ≤ 0.3 µV — the same operating points. To attribute the warning
rather than guess, one of them was probed locally (one operating point,
`--backend local`, the request restricted to a single corner, outside the
repository) with **only the netlist varied**, same client, same host ngspice
(`39ca1adb…`), same corner `tt`/27 °C/1.98 V/3.63 V:

| Netlist | Diagnostics | V_OD state 1 | V_OS state 1 |
|---|---|---:|---:|
| shipped (`XMPS … XMPW`, `a8972a3e…`) | `nonconvergence`: Dynamic gmin stepping failed; `dc_homotopy_recovery`: recovered via **true gmin stepping** | 0.3659188 V | 1.249135 V |
| pre-rewiring (`XMPS … VDDIO`, `7f862a88…`) | `dc_homotopy_recovery`: recovered via dynamic gmin stepping — **no warning** | 0.3659187 V | 1.249135 V |

So the warning is the bulk rewiring's: `XMPS`'s body now sits on a node whose
DC path is `XMPVA`'s channel, and ngspice's first homotopy rung no longer
carries the cold start — the same class of condition `sim/unpowered-pad/
RECORD.md` (issue #176) diagnosed on the unpowered bench. ngspice drops one
rung and converges to the same point: the local shipped-netlist values equal
this run's fleet values at that condition to every reported digit. The fleet
report lists the warning but not the `dc_homotopy_recovery` record (the
`0.9.0` runner does not emit that code; the local client does), so on the fleet
the recovery is evidenced by the exit code, the complete measurements and the
value agreement, and observed directly only in the probe. The other nine
conditions were not individually probed. Nothing was changed in response — no
gmin override, `.nodeset` or `.ic`: a solver change would perturb the
comparability that is the deliverable, and no graded value depends on it. This
bench does not configure `fail_on_diagnostic` (the unpowered bench does), so
the ten are graded on their limits like every other condition — a difference
between the two benches that predates this run, not a relaxation introduced
here.

**2. `batch_ngspice_init_unverified` (report-level warning).** "Worker reports
do not confirm that ngspice applied `options.ngspice_init`": the runner reports
`ngspice_init: {source: runner, lines: null, sha256: null}`. This is the
closed klt issue [#6045](https://github.com/2AMLogic/klayout-tools/issues/6045)'s
fix doing its job — the newer client flags an unattested init instead of
silently trusting it, and the fleet's `0.9.0` runner image predates the
attestation. That matters here because of "The wnflag trap". The evidence that
the init **was** honored, from this run rather than assumed: the nominal
condition reproduces the local probe recorded on the issue to every digit; the
local probe above equals the fleet to every digit; all 75 units exited 0, where
a dropped `wnflag=1` is recorded above as a hard `Pclm` fatal at all 75; and the
pass-both conditions agree with the `issue-178-regression` run to ≤ 21 µV. The
warning will persist on every batch run of this bench until the runner image
attests the init; it is a fleet-image matter, recorded so the next reader does
not mistake it for a dropped init.

**3. Worker engine digest.** The worker now reports its ngspice binary's
sha256, `e12148ba…`, which differs from this host's `39ca1adb…` while the
version banner (ngspice-47, KLU, built 2026-11-13 23:19:32 UTC) is identical —
`engine_build_comparison: match` on the banner, `digest: mismatch`. The earlier
reports recorded no worker digest, so whether the worker's binary changed since
then cannot be read from the reports. Its effect is bounded by measurement: the
local probe on this host's binary equals the fleet to every digit at the
probed condition, and the pass-both conditions agree with the earlier runs to
≤ 21 µV.

### What this still does not close

Unchanged: **this bench closes no spec row.** E1–E4 remain statistical rows
owing the local-mismatch Monte Carlo; E4's `V_OS(PP)` half remains transient;
the 15 E1 and 13 E2 misses above remain the sizing follow-up's input, and the
E8 question at the three conditions above 1.98 V remains unresolved. This run
covers the driver only — the bench does not include the predriver, whose
powered behaviour the transmission gates of DR-010 were never corner-swept.

## Addendum 2026-12-07 — G75 with the #177 sense resistors

The final #177 driver (`3adb16c4…`) passes 51 of 75 static conditions. The
24 failing conditions match the #175 baseline. At nominal supplies and 27 °C,
V_OS is 1.253748 V. The limiting `fs` / 1.62 V / 3.63 V / 125 °C condition
reaches 2.482044 V against the 1.375 V upper limit. The #177 record compares
both temperature extremes and the earlier floating-well driver.
[Current-balance and powered results](../unpowered-pad/RECORD.md#powered-common-mode-regression-at-g75)
and [G75 report](results/issue-177-final/report.json.gz).

## Addendum 2026-12-24 — G75 on the fleet for the unchanged driver (#174)

The driver is the #177 revision unchanged (`3adb16c4…`); PR #186 had not
landed, and nothing in this pass edits `design/`. The run exists because
#174's final powered regression was owed on the batch fleet, with a receipt.
Batch job `klt-sim-3421020fe25f` (Spot `m6i.4xlarge`, `us-east-1`, 75 units,
145 s of run after a 165 s capacity wait) passes **51 of 75** conditions. The
receipt's `state` reads `failed` because the runner exits 3 when a graded
measurement fails; all 75 units completed.

Compared with the pre-change report on the same base
(`results/issue-177-final/report.json.gz`, taken with the `local-parallel`
backend on the same netlists), the miss set is identical: no condition that
passed now fails and none is fixed. Every V_OS and V_OD reading is equal to
the pre-change reading, so the movement is 0 mV for both. At nominal `tt`,
1.80 V / 3.30 V, 27 °C, both data states: V_OS = 1.253748 V and
V_OD = 354.1443 mV. The largest V_OS is still 2.482044 V at `fs`, 1.62 V /
3.63 V, 125 °C, against the 1.375 V upper limit (the #166 sizing miss).
V_OS spans 1.247141–1.773940 V at −40 °C and 1.248912–2.482044 V at 125 °C;
V_OD spans 118.5850–373.1120 mV across G75.

Ten passing conditions carry the `nonconvergence` warning ("Dynamic gmin
stepping failed"), the same ten as the pre-change run; the powered request
does not grade on that diagnostic. The fleet client (klt 0.10.11) also
records an informational `dc_homotopy_recovery` entry on 65 conditions, which
the earlier local client (0.9.2) did not report.

[G75 report](results/issue-174/report.json.gz) and
[batch receipt](results/issue-174/batch-g75/batch-receipt.json).

## Addendum 2026-12-24 — G75 on the V9 candidate for row P4 (#325): two base passes lost

**Simulated, not measured; graded against the PROPOSED rows E1, E2 and D2.
Append-only.** The driver is the #325 candidate: the ten V9 size edits
(`sim/unpowered-pad/RECORD.md`, same day) applied to
`design/driver/driver.spice` (`fa2255fba8d8…`) at base `d714b3c`. Nothing is
adopted and `design/` on `main` is unchanged. Batch job `klt-sim-c4cf0af6e736`
(Spot `m6i.4xlarge`, `us-east-1`, 75 units, 149 s of run after a 404 s
capacity wait over five launch attempts) passes **53 of 75** conditions. The
base on the same revision, `results/issue-174/report.json.gz` (driver
`3adb16c4…`, job `klt-sim-3421020fe25f`), passes 51. The receipt's `state`
reads `failed` because the runner exits 3 when a graded measurement fails; all
75 units completed. #325's criterion for this deck is that no condition or
graded row passing on the base fails on the candidate; it does not hold.

| Row | Passing conditions, base | Passing conditions, candidate | Fail → pass | Pass → fail |
|---|---:|---:|---:|---:|
| E1, V_OD in both data states (247–454 mV) | 61 | 60 | 1 | **2** |
| E2, V_OS window (1.125–1.375 V) | 62 | 67 | 5 | 0 |
| D2, regulation band (1.175–1.325 V) | 62 | 66 | 4 | 0 |
| Every row | 51 | 53 | 4 conditions | **2 conditions** |

The two lost conditions, both E1 in both data states, at `sf` and 125 °C with
VDDIO at its lower rail:

| Condition | V_OD, base → candidate | E1 margin, base → candidate | V_OS, base → candidate |
|---|---|---|---|
| `sf`/125 °C, VCCD 1.62 V, VDDIO 2.97 V | 258.7014 → 245.1775 mV (−13.52 mV) | +11.70 → −1.82 mV | 1.262370 → 1.260988 V |
| `sf`/125 °C, VCCD 1.98 V, VDDIO 2.97 V | 257.7162 → 244.0465 mV (−13.67 mV) | +10.72 → −2.96 mV | 1.259811 → 1.258927 V |

The gains are rows that already missed on the base and move towards their
windows where the candidate lowers V_OS at `ss` and `fs`: E2 and D2 at
`tt`/125 °C (VCCD 1.62 V; VDDIO 2.97 V and 3.63 V), at `ss`/125 °C
(1.80 V / 3.30 V), at `ss`/27 °C (1.62 V / 3.63 V) and at `fs`/125 °C
(1.98 V / 2.97 V), and E1 at `ss`/125 °C (1.62 V / 3.63 V), where V_OD rises
from 218.174 to 271.862 mV and V_OS falls from 2.337406 to 2.141901 V, still
over its window.

**V_OD and V_OS movement.** Candidate minus base, data state 1 (data state 0
differs from it by at most 0.67 mV in V_OD and 4.6 mV in V_OS on the
candidate, against 9 µV and 42 µV on the base; the `dv_od` and `dv_os` rows
pass at every condition on both): V_OD moves −19.07 to
+58.81 mV, median magnitude 6.9 mV; V_OS moves −239.2 to +35.4 mV, median
magnitude 0.4 mV. The movement is not uniform: by process the mean V_OS
change is −20.9 mV at `tt`, −0.6 mV at `ff`, −53.2 mV at `ss`, −0.5 mV at
`sf` and −47.3 mV at `fs`, and by rail pair it is −51.7 mV at 1.62 V / 2.97 V,
−35.2 mV at 1.62 V / 3.63 V, −24.5 mV at 1.80 V / 3.30 V, −10.6 mV at
1.98 V / 2.97 V and −0.4 mV at 1.98 V / 3.63 V. The largest single change is
at `fs`, 1.62 V / 2.97 V, 125 °C: V_OD 166.713 → 225.525 mV and V_OS
2.158209 → 2.008555 V; the largest V_OS change is at `ss`, 1.80 V / 3.30 V,
125 °C: 1.537596 → 1.298380 V. At nominal `tt`, 1.80 V / 3.30 V, 27 °C, V_OS
= 1.253748 V and V_OD = 354.1443 mV on the base and 1.253383 V and 345.9720 mV
on the candidate (−0.4 mV and −8.2 mV).

| Quantity (data state 1) | Base | Candidate |
|---|---|---|
| V_OS at −40 °C | 1.247141–1.773940 V | 1.247076–1.682068 V |
| V_OS at 27 °C | 1.247292–1.964386 V | 1.247155–1.845503 V |
| V_OS at 125 °C | 1.248912–2.482044 V | 1.248500–2.502389 V |
| V_OD across G75 | 118.5850–373.1120 mV | 117.4870–367.1800 mV |
| Smallest V_OD | 118.5850 mV at `sf`, 1.98 V / 2.97 V, −40 °C | 117.4870 mV at the same condition |
| Largest V_OS | 2.482044 V at `fs`, 1.62 V / 3.63 V, 125 °C | 2.502389 V at the same condition |

Twelve passing conditions carry the `nonconvergence` warning ("Dynamic gmin
stepping failed"), against ten on the base; the powered request does not grade
on that diagnostic.

What this says for #325: the candidate is not free in the powered driver. The
longer pad switch lowers V_OD by about 13.5 mV at `sf`/125 °C on the low I/O
rail, which is more than the 11.7 and 10.7 mV the base has in hand there, so
two conditions drop below the 247 mV floor. Any route that keeps the doubled
channel length has to recover those two margins or accept the loss.

[G75 report](results/issue-325/report.json.gz) and
[batch receipt](results/issue-325/batch-g75/batch-receipt.json).

## Addendum — 2026-11-21: sizing closure against E1/E2/D2 (#166)

**Nothing above this section has been rewritten.** This addendum records the
sizing iteration issue #166 asked for: the per-miss-group diagnosis, the device
changes it justified, and the re-run of the **unchanged** bench over the full
G75 grid. The design this addendum starts from is the post-#177 tree (sense
resistors `XRS1`/`XRS2` L=150, PR #183), whose powered re-run is committed at
`results/issue-177-sense/` — that is the *before* column everywhere below.

### Headline: 75 of 75 conditions pass every graded row

| Spec row | Before (post-#177) | This run |
|---|---:|---:|
| E1 (V_OD 247–454 mV) | 61 / 75 | **75 / 75** |
| E2 window (1.125–1.375 V) | 62 / 75 | **75 / 75** |
| E2/D2 regulation band (1.175–1.325 V) | 62 / 75 | **75 / 75** |
| E3 (ΔV_OD ≤ 50 mV) | 75 / 75 | **75 / 75** |
| E4 DC half (ΔV_OS ≤ 50 mV) | 75 / 75 | **75 / 75** |
| any-miss | 24 / 75 | **0 / 75** |

0 errored, 0 inconclusive. Observed ranges: V_OD **329.7 – 368.2 mV**, V_OS
**1.2395 – 1.2492 V** (the entire grid now sits inside the ±75 mV regulation
band, worst deviation from 1.25 V: 10.5 mV), |ΔV_OD| ≤ 138 nV, |ΔV_OS| ≤ 0.5 nV
(the E3/E4 structural caveat above applies unchanged). Nominal
`tt`/27 °C/1.80 V/3.30 V: V_OD **349.5 mV** — on E1's 350 mV design nominal —
V_OS 1.2454 V. `IREF` stays 54.3 µA, frozen, exactly as the bench forces it.

### What did NOT change

`sim/driver-dc/request.json` and `sim/driver-dc/driver_dc.spice` are
byte-identical to the #116 run (`request.json` sha256 `ae71cd45…`, deck sha256
`c522327d…` — same values as that addendum's provenance), `VCMREF` stays 1.25 V,
the pad cells, loads and gate-drive pattern are untouched, and no spec row,
corner grid or limit moved. `design/predriver/` is untouched. Every change is a
device size inside `design/driver/` (plus the two regenerated netlists that
embed it).

### Diagnosis — one root, two miss groups

All numbers below are measured operating points from the *old* sizing, at the
old grid's miss conditions (probe method at the end of this addendum).

**The root: the bias branch's geometry.** `XMNB1`/`XMNB2` (W=2, L=1) carry the
54.3 µA reference at V_IREF ≈ 1.54–1.73 V over PVT, and the diode `XMPB`
(W=2, L=1) sits at V_SG ≈ 2.21–2.26 V nominal-to-cold. Two consequences:

1. **`BIASP` = VDDIO − V_SG lands at 0.67–0.71 V** at the cold slow corners
   with VDDIO = 2.97 V — *below* |V_th(XMPP)| ≈ 1.1 V, the threshold of the
   enable-path pfet pass that must conduct `BIASP` to the tail gates. `XMPP`
   falls subthreshold and drops ~0.42 V (measured `ss`/−40 °C/1.62 V/2.97 V:
   `biasp` 0.708 V, `XMPS` |V_gs| 1.843 V). With V_th(pfet_g5v0d10v5) = 1.185 V
   at that corner, `XMPS` is left with V_ov = 0.66 V and delivers 1.49 mA
   instead of the 3.5 mA mirror current — **V_OD 148.5 mV while V_OS stays
   regulated at 1.252 V**. This is the entire E1 miss group at VDDIO = 2.97 V
   (12 of 14 conditions) and the `sf`/−40 °C/1.80 V/3.30 V miss (BIASP 0.67 V,
   same strangle, milder). The same overdrive also puts `XMPS`'s V_dsat near
   1.2–1.4 V everywhere, leaving no saturation margin on a 2.97 V rail once the
   common mode rides high.
2. **The N-side steering switch starves at VCCD = 1.62 V.** `XMSNB`
   (nfet_01v8, gate = VCCD) shows V_th = 0.839 V (`fs`/125 °C) to 0.951 V
   (`ss`/−40 °C); with BOT ≈ 0.4 V its V_ov is 0.20–0.40 V and its *saturation*
   current (3.0–1.5 mA) falls below the tail's offer. The surplus piles up on
   OUTN as V_ds (measured 2.15 V at `fs`/125 °C — also the E8 stress
   observation above, now explained), and V_OS runs away to 1.77–2.59 V.
   Above V_OS ≈ 1.9 V three secondary effects lock in: the CMFB diff pair's
   input range is exceeded (XM1 hogs the tail, TAIL rises to 0.95 V, XM2 cuts
   off with 23 pA, mirror load XML2 at 0.5 nA), so `VCMFB` rails at VDDIO — the
   loop's corrective action is already maximal, not absent; the `XMNP` pass
   threshold caps NG at VDDIO − 0.71 V; and TOP − VCCD exceeds |V_th(p)|, so
   the *off* P switch conducts too (both P switches measured on: 1.47 mA /
   1.60 mA). `XMNS` was separately undersized — W = 66 µm total needed
   NG = 2.04 V at nominal to sink 3.5 mA, leaving no authority margin under a
   2.97 V rail (NG_max ≈ 2.26 V).

### The change (all in `design/driver/`; DR-002 flavours, DR-005 SCALE sharing and the DR-008 well network untouched)

| Device | Role | Old (W/L, nf) | New (W/L, nf) | Why |
|---|---|---|---|---|
| `XMPB` | bias diode | 2/1, 1 | **22/1**, 1 | V_SG 2.21 → 1.33 V nominal; BIASP ≥ 1.46 V as probed at single conditions (`diag/` decks, one corner per run; not swept — no grid-wide BIASP observer report is committed), above the `XMPP` pass threshold there. Grid-wide, the effect is evidenced only through the graded V_OD (75/75) |
| `XMPS` (per slice, `m=SCALE`) | tail source | 12.8/1, 2 | **124/1**, 2 | main-slice W ratio to `XMPB` reduced from 70.4:1 to 62.0:1 (all four slices: 89.6:1 → 78.9:1) to trade against the lower overdrive; simulated nominal 3.495 mA. Saturation margin at VDDIO = 2.97 V (≥ 1 V V_sd) is a single-condition probe, not swept |
| `XMNB1`/`XMNB2` | IREF diode + mirror | 2/1, 1 | **32/1**, 1 | V_IREF 1.54 → 0.95 V nominal, so the CMFB tail device is no longer 0.6 V past its saturation edge |
| `XMT` | CMFB tail | 4/1, 1 | **64/1**, 1 | same 2×IREF design ratio against the widened diode |
| `XM1`/`XM2` | CMFB diff pair | 10/1, 1 | **40/1**, 1 | V_gs 0.99 → 0.93 V, TAIL 0.19 → 0.24–0.32 V ≥ V_ov(XMT): the amplifier's tail is (at worst marginally) saturated instead of deep in triode |
| `XML1`/`XML2` | CMFB mirror load | 4/1, 1 | **12/1**, 1 | pull-up range: sources the branch current down to V_sd ≈ 0.6 V, so VCMFB can reach ≈ VDDIO − 0.65 V while regulating |
| `XMNS` (per slice) | sink | 6/1, 1 | **30/1**, 1 | sinks 3.5 mA at NG ≤ 1.36 V at the probed conditions (not swept; no grid-wide NG report is committed) instead of 2.04 V at nominal before |
| `XMSNA`/`XMSNB` (per slice) | N steering switches | 2.7/0.15, 3 | **4.5/0.15**, 3 | design estimate: saturation current ≥ ~4.4 mA at VCCD = 1.62 V with V_th up to 0.95 V (hand estimate, not a committed grid measurement); the grid-wide evidence that the switch conducts is the graded V_OS (75/75) |

`XMSPA`/`XMSPB` (P steering switches) are unchanged: gate 0 V drive leaves them
≥ 10× over-margined. ad/as/pd/ps/nrd/nrs follow the same sky130 xschem
conventions as before on every edited card.

### Before/after at all 24 previously-missing conditions

V_OD/V_OS of data state 1, mV and V; *before* = `results/issue-177-sense/`,
*after* = `results/issue-166-sizing/`:

| Condition | V_OD before | V_OD after | V_OS before | V_OS after |
|---|---:|---:|---:|---:|
| tt/1.62 V/2.97 V/−40 °C | 230.6 | 336.0 | 1.2527 | 1.2484 |
| tt/1.62 V/2.97 V/125 °C | 303.2 | 344.6 | 1.5278 | 1.2456 |
| tt/1.62 V/3.63 V/125 °C | 361.8 | 363.7 | 1.4228 | 1.2408 |
| tt/1.98 V/2.97 V/−40 °C | 229.9 | 335.1 | 1.2524 | 1.2484 |
| ss/1.62 V/2.97 V/−40 °C | 148.5 | 331.5 | 1.2520 | 1.2492 |
| ss/1.62 V/2.97 V/27 °C | 214.8 | 334.3 | 1.2564 | 1.2485 |
| ss/1.62 V/2.97 V/125 °C | 249.4 | 339.1 | 1.7716 | 1.2471 |
| ss/1.80 V/3.30 V/125 °C | 331.7 | 349.7 | 1.5377 | 1.2443 |
| ss/1.62 V/3.63 V/27 °C | 368.6 | 354.1 | 1.4332 | 1.2446 |
| ss/1.62 V/3.63 V/125 °C | 219.2 | 358.7 | 2.3417 | 1.2422 |
| ss/1.98 V/2.97 V/−40 °C | 147.9 | 329.7 | 1.2517 | 1.2491 |
| ss/1.98 V/2.97 V/27 °C | 214.1 | 333.2 | 1.2546 | 1.2484 |
| sf/1.62 V/2.97 V/−40 °C | 119.0 | 332.2 | 1.2513 | 1.2487 |
| sf/1.62 V/2.97 V/27 °C | 184.0 | 335.1 | 1.2539 | 1.2479 |
| sf/1.80 V/3.30 V/−40 °C | 231.4 | 342.8 | 1.2500 | 1.2470 |
| sf/1.98 V/2.97 V/−40 °C | 118.6 | 330.6 | 1.2512 | 1.2487 |
| sf/1.98 V/2.97 V/27 °C | 183.3 | 334.1 | 1.2536 | 1.2478 |
| fs/1.62 V/2.97 V/−40 °C | 312.9 | 339.4 | 1.7690 | 1.2481 |
| fs/1.62 V/2.97 V/27 °C | 265.0 | 342.9 | 1.9661 | 1.2471 |
| fs/1.62 V/2.97 V/125 °C | 166.6 | 347.8 | 2.1615 | 1.2452 |
| fs/1.80 V/3.30 V/125 °C | 304.3 | 358.3 | 1.8816 | 1.2423 |
| fs/1.62 V/3.63 V/27 °C | 342.9 | 361.6 | 1.7881 | 1.2432 |
| fs/1.62 V/3.63 V/125 °C | 128.4 | 366.0 | 2.5928 | 1.2403 |
| fs/1.98 V/2.97 V/125 °C | 318.9 | 348.3 | 1.4263 | 1.2449 |

The two worst corners the issue named: **condition 72** (`fs`/125 °C/1.62 V/
3.63 V) moves V_OD 128.4 → 366.0 mV and V_OS 2.5928 → 1.2403 V; the E1-worst
**`sf`/−40 °C/1.98 V/2.97 V** moves 118.6 → 330.6 mV. The worst *passing*
margin anywhere in the new grid is 79 mV of E1 (low edge, `ss`/1.98 V/2.97 V/
−40 °C, 329.7 mV) and 85.8 mV of E1 (high edge, `fs`/1.62 V/3.63 V/125 °C,
368.2 mV).

### The E8 observation is resolved as a side effect

The three conditions whose V_OS exceeded the 1.98 V thin-oxide ceiling
(2.593/2.342/2.162 V) no longer exist: the new V_OS maximum over the grid is
**1.2492 V** and the maximum single-ended pad node is **1.4244 V**. The
>1.98 V question this record carried is closed by the sizing change; a
per-device E8 verdict is still its own bench and is not claimed here.

### Negative control — re-run, still fails as designed

`VCMREF` 1.25 → 1.35 V at `tt`/27 °C/1.80 V/3.30 V, everything else unchanged
(`diag/request-negctl.json`, run with `klt sim --backend local`, ngspice 47,
the pinned sky130A models; report committed as `diag/negctl-report.json`).
`v_os_1` now carries the main bench's 1.175–1.325 V regulation-band limits
(spec row E2), so the control is graded rather than merely printed: V_OS
tracks to **1.345311 V**, **+99.916 mV** against the nominal-grid 1.245395 V
for +100 mV of `VCMREF`, which is **20.311 mV above the band edge** — the run
reports `status: fail`, 0 passed / 1 failed, `v_os_1 [fail]`. So `v_os_*` is
reading the regulated common mode. (An earlier revision of this record
quoted 1.3453 V / +95.9 mV from a request whose `v_os_1` had no limits, which
returned 1 passed / 0 failed; that +95.9 mV figure was wrong and that run did
not grade the control.)

### Provenance

| Field | Value |
|---|---|
| DUT netlist sha256 | `12ea39c7c8c9eda9bdd07d28a05915403e0734a23acee4de02c7a12d7c7904b9` (`design/driver/driver.spice`, regenerated with the pinned netlister, klt 0.8.0 / xschem per `docs/environment.md`) |
| Top-level netlist sha256 | `dfd3dfb201de5efa168da0b8dc96b6880ef6ce0b825084a1ea273125ed85b1a8` (`design/lvds_tx_analog.spice`, regenerated same) |
| Testbench + request | byte-identical to the #116 addendum's run (deck `c522327d…`, request `ae71cd45…`) |
| Model library sha256 | `17c208a699228f5acb87bf59c09c22a4c4d3937b6766b4957737d34e8e075f64` (unchanged) |
| Client | `klt 0.9.3.dev2575+g6bd18bbc8637`, klayout 0.30.13 |
| Engine | ngspice 47 on the batch worker (`env.engine_host: worker`), `options.ngspice_init` `wnflag=1`/`num_threads=1` unchanged — still load-bearing |
| Backend | `batch`, job `klt-sim-e46a2e558897`, 75 units, us-east-1 |

Reproduce (fleet; single-corner debug probes may run locally):

```console
PDK_ROOT=<pinned ciel root> klt sim sim/driver-dc/request.json \
    --backend batch --wait-for-capacity 600 \
    --report-out sim/driver-dc/results/issue-166-sizing/report.json
```

Results: `results/issue-166-sizing/summary.json` (per-condition values and
per-row pass flags) and `report.json`/`report.json.gz` (the full `klt sim`
report, committed verbatim).

### Probe method (the diagnosis evidence)

Internal nodes and device operating points are not `klt sim` measurements
(device-current probing through `klt sim` is
[klayout-tools#7067](https://github.com/2AMLogic/klayout-tools/issues/7067));
they were taken with two kinds of single-corner local probe, each committed
under `sim/driver-dc/diag/`:

- `request-diag.json` — the bench deck with ungraded observers on
  `xdrv1`'s internal nodes (`biasp`, `vcmfb`, `n1`, `tail`, `vcms`, `pgm`,
  `ngm`, the main slice's `top`/`bot`/`well`, `xsel_en.enh`, `v(iref1)`),
  corners pinned per probe (one condition per run, `--backend local`).
- `probe-fs125.cir`, `probe-ssm40.cir` — raw `ngspice -b` decks, run through
  `diag/run-probe.sh` (resolves the PDK library from `PDK_ROOT`, default
  `~/.ciel`, and sets `wnflag` before the netlist is read; no absolute paths
  in the decks). They probe whichever driver `DRIVER_SPICE` names — by default
  the **current** sizing. To reproduce the quoted *old-sizing* numbers use the
  post-#177, pre-resize driver:
  `git show 7be1ca4:design/driver/driver.spice > /tmp/driver-pre-resize.spice`
  then `DRIVER_SPICE=/tmp/driver-pre-resize.spice sim/driver-dc/diag/run-probe.sh probe-fs125.cir`
  (one operating point each, at `fs`/125 °C/1.62 V/3.63 V and `ss`/−40 °C/1.62 V/2.97 V on the
  *old* sizing) printing `@m…[id/vth/vgs/vds]` for the nine devices named in
  the diagnosis. Every number quoted above comes from one of these two probes
  or from `request-diag.json`.

### Stated limitations of this run

- **No Monte Carlo, no transient** — E1–E4's statistical halves, E4's V_OS(PP),
  E5/E9 and D2's ≥ 45° phase margin are all still open benches. D2's DC
  regulation half now passes at every G75 condition; the loop-gain/phase
  evidence is #168's to re-run **after** this change (its device sizes are
  invalidated by it, per #168's cross-reference).
- **The analog layout now lags the schematic.** `XMPS` ≈ ×9.7, `XMNS` ×5,
  `XMSNA/B` ×1.67 total width: the committed layout evidence (T1 items 2, 3,
  4, 11 analog) predates this change and LVS against the new netlist will not
  hold until the layout is reworked. That rework is filed as #185 and must be coordinated with the open analog-layout work
  #77 / PR #79, which already carries a layout delta. The item 1 analog
  attestation is re-made against the new sources (r5); items 2/3/4/11 analog
  are cited as *predating* this change, not as fresh.
- The poly sense resistors remain typical at all 75 conditions (unchanged
  limitation from the main record).

## Addendum 2026-12-25 — G75 rerun on the merged #166 driver

The integration uses `main` at `dee16ac2baab2706e0323702d42aa832292df514`
and the resized driver at PR #186 head
`61263892a34f3e8daa113cfcb9e69b6debae0247`. This includes the #177
sense resistors at L = 150 µm and the merged pad-tracking circuit, including
the `XMPS` bulk tie to `XMPW`. The November sizing report above predates
these netlists. The [P4/P4c reruns](../unpowered-pad/RECORD.md#addendum-2026-12-25--unpowered-pad-checks-after-integrating-the-166-resize)
include the complete pad path.

The [merged G75 report](results/issue-166-merged/resized-g75.json.gz) grades
74 of 75 conditions as passing. At `ss` / −40 °C / 1.62 V / 2.97 V, ngspice
reported a dynamic gmin stepping failure and returned V_OD = 896.46 and
897.02 mV for states 0 and 1. V_OS was 1.374377 and 1.367985 V. Both states
miss E1 and the D2 regulation band. The passing units span 329.705–368.186 mV
for V_OD and 1.239478–1.249138 V for V_OS. The November report's same
condition measured 331.469 mV and 1.249186 V in state 1 on the earlier
netlist. The merged circuit's 75/75 claim remains open.

A [single-condition repeat](results/issue-166-merged/cold-ss-repeat.json.gz)
using the production request reproduced the same failure and warning. Three
additional probes using `itl1=500`, `gminsteps=100 srcsteps=100`, and
`gminsteps=0 srcsteps=100` also returned excessive swing (895.87–897.02 mV
in state 1) with a convergence warning in every case.

The [internal-node probe](results/issue-166-merged/cold-ss-observed.json.gz)
puts `VCMFB` at 2.929 V, near the 2.97 V rail, and `TOP` at 2.564 V.
The two driver copies draw 19.740 mA from VDDIO. In the
[bulk-tie control](results/issue-166-merged/cold-ss-body-control.json.gz),
the only circuit edit ties the `XMPS` bulk back to VDDIO. V_OD returns to
331.833 mV and V_OS to 1.249188 V. `VCMFB` drops to 1.278 V, `TOP` to
1.817 V and the supply draw to 6.945 mA. This is consistent with the
[earlier export](results/issue-166-merged/cold-ss-earlier-design.json.gz)
and isolates the interaction with the floating-body tie. The control
does not model the power-off behavior of the merged tie. Issue #340
tracks whether the high-current point is reachable under physical
startup, and its resolution with powered and unpowered coverage.

The [resized + V9 G75 report](results/issue-166-merged/resized-v9-g75.json.gz)
grades 73 pass, one fail and one timeout. At `sf` / −40 °C / 1.98 V /
3.63 V the returned state-1 V_OD is 1033.815 mV after a convergence
warning. The `tt` / −40 °C / 1.80 V / 3.30 V unit timed out at 120 s.

The common-mode negative control at `tt` / 27 °C / 1.80 V / 3.30 V drives
`VCMREF` to 1.35 V and gives 1.345311 V at `v_os_1`, 20.311 mV above
the 1.325 V regulation limit. The
[control report](results/issue-166-merged/negative-control.json.gz)
grades that condition as a failure.

### Inputs and reproduction

| Circuit | `design/driver/driver.spice` SHA-256 | `design/lvds_tx_analog.spice` SHA-256 |
|---|---|---|
| #166 resize | `f478e74d71d625e560f0f289af3fac3681d5714233b1d2666e5ecefeaffd6811` | `0a9d14f8c920b8f8bec74aafd5126d26602ae014872e7e21eb9d18d32e851e33` |
| #166 resize + V9 | `c1d602e8622dbb2dfae003e91df7cff60b7342940e2ac803adca3e69f5a01611` | `083716d51db61b4daf7f38bae79d677f013dca4bedbd153e0d2dfe4b33f0db66` |

The batch client stopped before submitting any jobs because the fleet
provisioner was unavailable. The results use `local-parallel` with klt
`0.9.2.dev111+g978f7464fae1`, ngspice 47 and sky130A open_pdks
`f6eeac7dad085ffcc829ccfd721f7b4ce39edcf7`. The model library SHA-256 is
`17c208a699228f5acb87bf59c09c22a4c4d3937b6766b4957737d34e8e075f64`.
The reports include the netlist closure hashes, diagnostics and engine
identity. They omit the local ngspice launcher pathname. The scratch-copy
reports identify their inputs by SHA-256.

From the checkout root with `PDK_ROOT` set to the pinned installation:

```sh
klt sim sim/driver-dc/request.json --backend local-parallel --max-workers 3 --report-out g75.json
klt sim sim/driver-dc/diag/request-negctl.json --backend local-parallel --max-workers 1 --report-out negative-control.json
for bench in sweep-a sweep-b standoff; do
  klt sim "sim/unpowered-pad/request-$bench.json" --backend local-parallel --max-workers 2 --report-out "$bench.json"
done
```

For the V9 comparison, apply
[v9-spice.patch](../unpowered-pad/results/issue-166-merged/v9-spice.patch) in a
scratch checkout of the resized circuit and repeat G75 and the three
unpowered requests. The V9 patch copies the ten device geometries in #325's
graded candidate onto the two SPICE exports used by these benches. The
schematic source and active signoff evidence are for the resized circuit.

### Merged signoff

The pinned CI environment re-attested item 10 and reproduced `r39` byte for
byte. The workflow resolves the item 10 citation from the manifest. All
published item 10 revisions on `main` are preserved. The item 1 analog
`r8` envelope matched under the workflow's check, and the signoff verdict
record reproduced byte for byte.

A fresh LVS run over the merged scale-expanded driver reference reproduced
the committed analog `r8` report byte for byte. The layout's earlier widths
and sense-resistor length produce the documented mismatch. Analog items 4
and 11 remain unmet pending the layout refresh (#185).

## Addendum 2026-12-26 — the cold `ss` unit: where the 897 mV point lives (#340)

The unit is `ss` / −40 °C / 1.62 V / 2.97 V on the merged #166 driver
(`design/driver/driver.spice` `f478e74d…`, bench deck `c522327d…`, request
`ae71cd45…`, all unchanged). Everything below is simulated at schematic level
with ngspice 47 and the pinned sky130A library (`17c208a6…`), one process per
probe at one corner. No device, tie, spec row, grid or limit was changed, so
P4 and P4c were not re-run.

### Headline

**The high-current point is the operating-point solver's, not the circuit's.**
At this corner the engine's three DC homotopies fail in sequence and it
returns the end of its last-resort pseudo-transient ("Transient op started /
finished successfully"). That state is a slow quasi-steady point of the
floating well, not a DC solution: a Newton solve that converges gives the
expected point. In a fixed-supply transient, the floating well recharges from
the fallback state and V_OD is 332.3 mV at the 5 ms sample. Whether a ramped
supply and enable sequence reaches the fallback state remains open. The
start-up runs at this corner are recorded below.

### The two points, with the `XMPS` body and channel currents

`diag/run_probes.py` renders the production deck and runs it two ways; the
parsed outputs are committed in `results/issue-340/probes/` with the raw
engine logs. `solver-point` is the deck exactly as `klt sim` drives it (its
own 1.8 V / 3.3 V sources, `alter` to the corner, `op`) and reproduces the
committed report's 897.0199 mV; `expected-point` renders the two supplies at
the corner values with no `alter`. Instance 1, main slice (`m=11`, `W=124`,
`nf=2`):

| Quantity | Solver point | Expected point |
|---|---:|---:|
| Engine path | dynamic gmin, true gmin and source stepping all **failed**; "Transient op finished" | dynamic gmin failed; **true gmin stepping completed** |
| V_OD / V_OS, state 1 | 897.020 mV / 1.367985 V | 331.836 mV / 1.249188 V |
| OUTP / OUTN | 1.816495 / 0.919475 V | 1.415106 / 1.083270 V |
| I(VDDIO), both instances | 19.740 mA | 6.945 mA |
| `VCMFB` / `NG` | 2.929232 / 1.880021 V | 1.278258 / 1.278258 V |
| `TOP` (XMPS drain) | 2.563792 V | 1.817340 V |
| `XMPW` (XMPS bulk) | **2.320477 V** (0.650 V below VDDIO) | 2.969996 V (3.8 µV below VDDIO) |
| `XMPS` channel current `id` | **9.7127 mA** | 3.3233 mA |
| `XMPS` source–bulk junction `ibs` | **1.8125 nA** (forward-biased 0.6495 V) | 3.4e-17 A |
| `XMPS` drain–bulk junction `ibd` / `isub` | 2.68 pA / 1e-16 A | −12.7 pA / 4e-16 A |
| `XMPS` `vgs` / `vds` / `vbs` | 1.4819 / 0.4062 / **0.6495 V** | 1.4818 / 1.1527 / 0.0000 V |
| `XMPS` `vth` / `vdsat` | **0.8847** / 0.3657 V | **1.1986** / 0.2381 V |
| `XMPVA` (well pull-up) `id`, `\|vgs\|` vs `vth` | 37.4 pA; 0.406 V < 0.800 V — **off** | 13.8 pA; 1.153 V > 1.062 V — on, `vds` 3.8 µV |
| `XMNP` (NG pass) `vgs`, `id` | 0.041 V, 3.7 nA — cut off | 1.692 V, on |

The body current is not the excess current: it is 1.8 nA. The excess is
channel current that a **forward body bias** lets through. In the solver's
state `TOP` sits 0.406 V below VDDIO, so the well pull-up `XMPVA` is off and
`XMPW` floats 0.65 V under its rail; BSIM4 reports that as `vbs = +0.65 V`
and lowers `XMPS`'s threshold from 1.199 V to 0.885 V, which raises the
overdrive from 0.28 V to 0.60 V and the slice current from 3.3 mA to
9.7 mA. The sink cannot take it (the N switch starves at VCCD = 1.62 V),
V_OS rides to 1.37 V, the amplifier rails `VCMFB`, and `XMNP` cuts off so
`NG` floats at the 1.88 V its own leakage sets. Every step of that chain
depends on `XMPW` sitting below VDDIO, which only a not-yet-settled well does.

### The solver's point does not hold

With the supplies held at the corner values, ngspice runs `op` and then a
100 ms `tran` with a 20 µs maximum step. As the two stepping sequences in
`results/issue-340/probes/hold.json` show, `tran` solves its own initial
operating point. Its first V_OD sample is 896.8 mV, compared with 897.020 mV
in the standalone `op` probe.

| Time | V_OD | V_OS | `VCMFB` | `NG` | `TOP` | `XMPW` | I(VDDIO) |
|---|---:|---:|---:|---:|---:|---:|---:|
| 0 | 896.8 mV | 1.3706 V | 2.931 V | 1.880 V | 2.566 V | 2.319 V | 19.734 mA |
| 116 µs | 903.9 mV | 1.2530 V | 1.850 V | 1.881 V | 2.483 V | 2.353 V | 19.438 mA |
| 1.0 ms | 840.0 mV | 1.2521 V | 1.728 V | 1.728 V | 2.420 V | 2.420 V | 17.745 mA |
| 5.0 ms | 332.3 mV | 1.2492 V | 1.279 V | 1.279 V | 1.801 V | 2.970 V | 6.954 mA |
| 100 ms | 332.3 mV | 1.2492 V | 1.279 V | 1.279 V | 1.801 V | 2.970 V | 6.954 mA |

The well recharges through the forward-biased source–bulk junction and the
subthreshold `XMPVA`. At the 5 ms and 100 ms samples, V_OD and V_OS are
within E1, E2 and the D2 DC regulation band in both data states. Over 80–100 ms
the largest peak-to-peak variation among the sampled voltages is 81.2 µV
(state 1 V_OS). The 20 µs maximum step resolves the well's slow recovery but
cannot establish small-signal stability at the CMFB crossover. The D2
phase-margin measurement is in `sim/driver-cmfb/RECORD.md` (#339).
During recovery the sampled V_OD and supply current peak at 920 mV and
19.906 mA before falling as the well approaches VDDIO.

### Supply and enable sequencing — committed bench, no settled verdict yet

`startup.spice` is the production bench with sequenced sources only: the same
two instances, loads, pad cells and gate pattern. The high data inputs track
VCCD even while `EN` is low. The rail ammeters read positive current from
source to load, in amperes. The initial solve has both rails, `EN`, `VCMREF`
and both `IREF` sources at zero. The references switch to 1.25 V and 54.3 µA
per instance at the first sample strictly after `t_ref`.

`diag/gen_startup.py` writes `diag/request-startup.json` (36 rows: ramp
100 µs / 1 ms / 10 ms × order together / VDDIO first / VCCD first × enable
tracking / one ramp after both rails × references just after t = 0 / after
both rails). The request grades
E1, E2 and the D2 band at the end of each 100 ms run. The `settled` row
requires peak-to-peak variation of V_OD, V_OS, `XMPW` and `VCMFB` over the
last 40 ms ≤ 5 mV. `klt sim --dry-run` accepts it (36 units).

The two local attempts below used the earlier deck, in which the high data
inputs followed `EN`, the ammeters read load-to-source current and `u(0)`
applied half-strength references at the initial solve for `t_ref=0`.
Neither attempt reached the settling window
(`tran 10u … 0 20u`, default tolerances, klt `0.10.11.dev1174`):

| Sequence | Window | Outcome |
|---|---|---|
| VDDIO first, 10 ms ramps, EN one ramp after both rails, references after both rails | 3 ms | completed in 37 s wall; VDDIO had reached 0.9 V and both pads were still at millivolts |
| together, 1 ms ramps, EN tracking VCCD, references at t = 0 | 2.5 ms (also 100 ms) | **not completed**: 420 s (900 s) wall, run stopped; the time step collapses once the rails reach their values |

Neither row has an end-of-sequence V_OD, V_OS, supply current or settling
verdict. Whether a ramped start enters the well-low state, and what the
circuit does on that path, is open (next section).

### What this does not close

- **The sequencing grid** has to run somewhere that can afford the collapsed
  time step, or with a shorter window and a step that completes. Local
  single-sequence runs on a shared worker and a 300 s fleet unit budget are
  not enough. Nothing here says a ramped start is safe.
- **G75 with nonconvergence graded `inconclusive`.** `diag/request-g75-strict.json`
  is the production request plus `fail_on_diagnostic: ["nonconvergence",
  "singular_matrix"]` and five instance-1 observers. Its batch submission
  (`--submit-only --wait-for-capacity 600`) blocked past 900 s and no report
  was collected, so the 74/75 figure of the December 25 addendum is unchanged
  and this addendum re-grades nothing. The committed merged report carries 31
  `nonconvergence` warnings: the failing unit and 30 units graded `pass`; under
  the strict request those 30 would read `inconclusive`, not `pass`.
  The request selects three hosts, and klt 0.9.1 supports `--submit-only`
  for a single host. Run the blocking batch command from the checkout root
  with `PDK_ROOT` set to the pinned installation.

  ```console
  klt sim sim/driver-dc/diag/request-g75-strict.json \
      --backend batch --wait-for-capacity 600 --report-out g75-strict.json
  ```

  After the run, `jq -e '.corners | length == 75' g75-strict.json` verifies
  that the saved report contains all 75 corner results.

- **The engine's path is fragile, and that is the finding.** With the same
  circuit and corner, an `alter` before `op` ends in the pseudo-transient and
  a supply rendered at its final value converges by true gmin stepping. A
  failed dynamic-gmin attempt appears in both logs, so the strict policy
  flags both for `nonconvergence`. The subsequent solver messages distinguish
  true gmin recovery from the pseudo-transient fallback.
- **The floating well's margin is thin by design.** The well pull-up `XMPVA`
  needs `VDDIO − TOP > |V_th|` to hold `XMPW` at the rail: at this corner that
  is 1.153 V against 1.062 V. Raising `TOP` by about 91 mV at that threshold
  would reduce the overdrive to zero. A state that lifts `TOP` towards VDDIO
  (disable, a fast enable, an overshoot) puts the bulk tie in its deadband
  until the well recharges. Whether a design change is warranted is a decision
  for #340's follow-up. A change to the tie would need P4 and P4c re-run
  and a decision record beside `DR-008`.

### Provenance

| Field | Value |
|---|---|
| DUT / top-level netlist | `f478e74d…` / `0a9d14f8…` (unchanged from the December 25 addendum) |
| Deck / request | `driver_dc.spice` `c522327d…`, `request.json` `ae71cd45…` (unchanged) |
| Probes | `diag/probe-340-{solver,expected}-point.cir.in`, `diag/probe-340-hold.cir.in`, run by `diag/run_probes.py` |
| Engine | ngspice 47, local, `set wnflag=1` / `set num_threads=1` |
| Reproduce | `sim/driver-dc/diag/run_probes.py --out <dir>` (all three, one process each) |

## Addendum — 2026-12-26: G75 on the compensated CMFB driver (#339)

**Nothing above this section has been rewritten.** Issue #339 compensated the
CMFB loop (its phase margin was −50° at nominal) and asked that the DC bench be
re-run on the compensated netlist. This addendum records that run: the
**unchanged** bench over the full G75 grid on `design/driver/driver.spice`
sha256 `5a308c39b2e7bd2efebd7cae9e85e6a99ef527ed78437e6d45a77fa4aa2c7a75`
(embedded in `design/lvds_tx_analog.spice`, which this deck includes by path).
The *before* column is the #166 run above (`results/issue-166-merged/`), the
last grid on main before this one. Simulated, schematic level, against the
PROPOSED spec; E1–E4 stay statistical and no row is closed.

### Headline: 75 of 75 conditions pass every graded row

| Spec row | Before (#166 sizing) | This run (compensated CMFB) |
|---|---:|---:|
| E1 (V_OD 247–454 mV) | 74 / 75 | **75 / 75** |
| E2 window (1.125–1.375 V) | 75 / 75 | **75 / 75** |
| E2/D2 regulation band (1.175–1.325 V) | 74 / 75 | **75 / 75** |
| E3 (ΔV_OD ≤ 50 mV) | 75 / 75 | **75 / 75** |
| E4 DC half (ΔV_OS ≤ 50 mV) | 75 / 75 | **75 / 75** |
| any-miss | 1 / 75 | **0 / 75** |

0 errored, 0 inconclusive; the runner exits 0. Observed ranges: V_OD **329.7 –
368.2 mV** (unchanged on both ends: `ss/-40C/1.98/2.97` and
`ff/125C/1.98/3.63`), V_OS **1.2368 – 1.2488 V**, the whole grid inside the
±75 mV regulation band with a worst deviation from 1.25 V of 13.2 mV (10.5 mV
before), |ΔV_OD| ≤ 1.4 µV, |ΔV_OS| ≤ 7 nV (the E3/E4 structural caveat above
applies unchanged), pad shunt currents ≤ 2.2 nA. Nominal `tt`/27 °C/1.80 V/
3.30 V: V_OD **349.5 mV** (unchanged), V_OS **1.2441 V** (1.2454 V before: the
OTA's systematic offset grew 1.3 mV as its current fell to a quarter). `IREF`
stays 54.3 µA, frozen.

**The one earlier miss did not reproduce.** `ss/-40C/1.62/2.97`, the condition
#340 tracks, failed E1 and the regulation band in the #166 run at V_OD
0.8970 V and V_OS 1.3680 / 1.3744 V. On this netlist the same deck solves it
at V_OD **0.3318 V**, inside E1 and V_OS **1.2488 / 1.2488 V**, in
regulation. The unit carries a `nonconvergence` diagnostic (dynamic gmin
stepping failed) followed by `dc_homotopy_recovery` (recovered by true gmin
stepping); the #166 run's unit at this condition carried only the first and
settled on the high-current point. So this is the solver's DC answer at a
recovered operating point, not a claim about startup: the transient bench
still errors at that condition (`../driver-tran/RECORD.md`,
`r5-compensated`). The preceding #340 probes on the uncompensated #166 driver
show that its high-current point was the solver's pseudo-transient fallback
and decays as the well recharges. The 75/75 above uses the existing request;
the strict-diagnostic grid and the ramped-start study remain open. To replay
#340's probes on the original DUT, use `main` at `b496601` (the merge of #351,
with the diagnostic decks and the uncompensated #166 design).

### What did NOT change

`sim/driver-dc/request.json` (sha256 `ae71cd45…`) and `sim/driver-dc/driver_dc.spice`
(sha256 `c522327d…`) are byte-identical to the #166 run; `VCMREF` stays
1.25 V, the pad cells, loads and gate-drive pattern are untouched, and no spec
row, corner grid or limit moved. Inside `design/driver/` only the CMFB OTA
changed (`XMT` W 64 → 16, `XM1`/`XM2` W 40 → 10, `XML1`/`XML2` W 12 → 3) and
its `VCMFB` capacitor `XCC` (L=2 W=20 nf=1 → L=10 W=625 nf=32); the bias
branch, the source, the switches and the sink are the #166 sizing.

### Provenance

Fleet job `klt-sim-8476937004cd` (spot `m6i.4xlarge`, 75 units, 153 s, exit 0,
capacity wait 173 s over three attempts), client klt
`0.10.13.dev179+g1fd95869542b` / KLayout 0.30.14, fleet ngspice 47 binary
sha256 `b53a1e335ff21d2f323fcc433dc74e6d3f28f8e1004ed3525c8511c3cf784c9e`,
model library `17c208a6…`. Results:
[report](results/issue-339-compensated/compensated-g75.json.gz) and
[receipt](results/issue-339-compensated/batch-receipt.json); the table above
counts the report's own per-card statuses.

```sh
export PDK_ROOT="${PDK_ROOT:-$HOME/.ciel}"
klt sim sim/driver-dc/request.json --backend batch --wait-for-capacity 600 \
    -o <dir> --report-out <dir>/report.json.gz
```

## Addendum — 2026-12-27: G75 on the final CMFB capacitor (#339)

**Nothing above this section has been rewritten.** The #339 loop-margin work
ended by resizing one device: the `VCMFB` MOS capacitor `XCC` of the CMFB,
`L=10 W=625 nf=32` → `L=10 W=480 nf=32` (about 16 pF → 12 pF), which lifts the
three `fs` / 3.63 V loop-margin misses over 45° and completes the grid at
75 / 75 (`../driver-cmfb/RECORD.md`, addendum of 2026-12-27). The issue asks
that this bench be re-run on the final revision whenever the circuit changes;
this addendum records that run: the **unchanged** deck and request over the
full G75 grid. The deck includes `design/driver/driver.spice` (sha256
`4bb17385ec8a…261a`) and `design/pad_cell/pad_cell.spice` directly. The *before* column is the
compensated run above (`results/issue-339-compensated/`). Simulated, schematic
level, against the PROPOSED spec; E1–E4 stay statistical and no row is closed.

| Spec row | Before (16 pF capacitor) | This run (12 pF capacitor) |
|---|---:|---:|
| E1 (V_OD 247–454 mV) | 75 / 75 | **75 / 75** |
| E2 window (1.125–1.375 V) | 75 / 75 | **75 / 75** |
| E2/D2 regulation band (1.175–1.325 V) | 75 / 75 | **75 / 75** |
| E3 (ΔV_OD ≤ 50 mV) | 75 / 75 | **75 / 75** |
| E4 DC half (ΔV_OS ≤ 50 mV) | 75 / 75 | **75 / 75** |
| any-miss | 0 / 75 | **0 / 75** |

0 errored, 0 inconclusive; the runner exits 0. **All 750 card
grades are unchanged**; 110 of the 750 numerical values differ (|ΔV_OD| and
|ΔV_OS| floors, a few V_OD and pad shunt current readings), none by more than
1.9 µV on a voltage, as a capacitor across the amplifier output should leave
it: V_OD
329.7 – 368.2 mV at the same two conditions, V_OS 1.2368 – 1.2488 V at the same
two, nominal `tt`/27 °C/1.80 V/3.30 V V_OD 349.5 mV and V_OS 1.2441 V to the
microvolt, |ΔV_OD| and |ΔV_OS| at the same structural floors, pad shunt
currents ≤ 2.2 nA. `ss/-40C/1.62/2.97`, the condition #340 tracks, solves at
V_OD 0.3318 V and V_OS 1.2488 / 1.2488 V, in regulation, carrying the same
`nonconvergence` then `dc_homotopy_recovery` diagnostics as before (33
conditions carry the pair, against 31 in the run before); this is the solver's
recovered DC answer, not a claim about startup, and #340 remains open.

### Provenance

Fleet job `klt-sim-5bfc6d2b32b0` (75 units, launched 16:56 and collected
17:00 UTC on 2026-12-27, exit 0; its first submission at the 600 s capacity
wait was refused for `batch_no_capacity`, so it was resubmitted with a 3000 s
wait), client klt `0.10.14.dev890+g7f510ae0cc2a` / KLayout 0.30.14, fleet
ngspice 47 binary sha256 `b53a1e335ff21d2f323fcc433dc74e6d3f28f8e1004ed3525c8511c3cf784c9e`,
model library `17c208a6…`. `sim/driver-dc/request.json` (sha256 `ae71cd45…`)
and `sim/driver-dc/driver_dc.spice` are byte-identical to the runs above.
Results: [report](results/issue-339-final/final-g75.json.gz) and
[receipt](results/issue-339-final/batch-receipt.json); the table above counts
the report's own per-card statuses.

```sh
export PDK_ROOT="${PDK_ROOT:-$HOME/.ciel}"
klt sim sim/driver-dc/request.json --backend batch --wait-for-capacity 600 \
    -o <dir> --report-out <dir>/report.json.gz
```

## Addendum — 2026-12-28: the ramped-start grid and the strict G75 on the final netlist (#340)

**Nothing above this section has been rewritten.** The two items the December
26 addendum left open — the supply and enable sequencing grid with a settled
verdict, and G75 with nonconvergence graded `inconclusive` — are recorded here
on the final netlist, `design/driver/driver.spice` sha256
`4bb17385ec8a…261a` (the 12 pF `XCC` revision the December 27 addendum
graded), after #339 closed. Both requests keep their rows, limits and grid
unchanged; the one solver change is the integration rule, recorded below.
Simulated, schematic level, with ngspice 47 and the pinned sky130A library
(`17c208a6…`); no device, tie, spec row, corner grid or limit changed, so P4
and P4c were not re-run.

### Headline

**No sequenced start holds the high-current point.** All 36 sequences at
`ss` / −40 °C / 1.62 V / 2.97 V end on the operating point the DC grids solve
at this corner — V_OD 331.8 mV, V_OS 1.2488 V in both data states, 6.80 mA from
VDDIO, the `XMPS` well at the rail — and every `settled` row passes. The
897 mV state remains what the December 26 probes found, the operating-point
solver's pseudo-transient fallback; no physical start-up comes to rest in it.

**Most starts make an excursion on the way.** In 30 of the 36 sequences
V_OD peaks at 387–885 mV and I(VDDIO) at 7.9–19.5 mA before the run ends on
the point above. These are separate whole-run maxima: they do not show that
both were reached at the same instant, or that any row reached the solver's
897.0 mV / 19.74 mA operating point (which also has V_OS 1.368 V). Only the 6
rows with `EN` tracking VCCD, the references on from t = 0 and VDDIO not first
show no V_OD excursion. On the one row sampled locally V_OD is back within
3 mV of its final value about 100 µs after the enable step; recovery time was
not measured on the other rows. Every row passes the `settled` figure over
60–100 ms. The excursions are ungraded; they are listed below.

**Strict G75: 42 pass, 33 inconclusive, 0 fail, 0 error.** Every graded value
is within its limit at all 75 conditions. The 33 inconclusive units are
exactly the 33 that carry `nonconvergence` in the production report, and
their graded voltages agree with that report to the last digit.

### Why the earlier attempts stalled, and the one solver change

The December 26 attempts ran the uncompensated #166 driver, whose CMFB loop
had −50° of phase margin, and its time step collapsed. On the compensated
netlist the 100 ms window completes in 21.6–37.5 s per unit at the default
tolerances with no collapse. What did not go away depends on the integration
rule: under ngspice's default trapezoidal rule a short probe of
together / 1 ms showed V_OS alternating at every 20 µs step,
1.25185 ↔ 1.24590 V, 6.0 mV peak-to-peak, `TOP` 2.2 mV, `VCMFB` 0.6 mV, not
decaying over 3 ms. With `method=gear` the same sequence is flat and lands on
the DC operating point (V_OD 331.84 mV, V_OS 1.24884 V, the G75 figures for
this corner), so the alternation is the rule's ringing, not the circuit.

It does not follow that the trapezoidal rule fails the 5 mV `settled` row.
Replayed locally (`klt sim --backend local`, ngspice 47) with
`options.ngspice_options` removed from the request:

| Row (together / 1 ms, references at t = 0) | Run / window | Trapezoidal pp | Gear pp (fleet) |
|---|---|---:|---:|
| `EN` tracking VCCD | 3 ms / 2.5–3 ms | 5.91 mV (over the limit) | — |
| `EN` tracking VCCD | 100 ms / 60–100 ms | 0.820 mV (pass) | 22.27 nV |
| `EN` after both rails | 100 ms / 60–100 ms | 3.527 mV (pass) | 15.61 nV |

The 6 mV figure is therefore a short-run reading of the `EN`-tracking row, not
what the request grades. The other 34 sequences were not run under the
trapezoidal rule.
`diag/gen_startup.py` therefore sets `method=gear` through
`options.ngspice_options`, which the report echoes as
`environment.ngspice_options`; gear's numerical damping bears on a step
response, not on the end-of-sequence values or the settling figure the
request grades. The local probes and replays behind these figures are not
committed.

### The sequencing grid

`diag/request-startup.json` (`efe4afe5…`) is `diag/gen_startup.py`'s 36 rows:
ramp 100 µs / 1 ms / 10 ms × order together / VDDIO first / VCCD first ×
`EN` tracking VCCD / one ramp after both rails × references just after t = 0
/ after both rails, on `startup.spice` (`4ee82625…`), run by `klt sim` on the
fleet. Each row is the production deck's two instances, loads, pad cells and gate
pattern with sequenced sources; the graded rows read the end of the 100 ms run
against the production limits. Every row is `pass` with no corner-level
diagnostic; the report-level warning is described under Provenance. The
end-of-sequence values are the same to the digit in all 36
rows — V_OD 331.84 mV in both states, V_OS 1.24884 V, 6.803 mA from VDDIO,
`XMPW` 2.9700 V, `TOP` 1.817 V, `VCMFB` = `NG` 1.278 V — which are the strict
G75's values for this corner (next section); the settling figure is at most
30.95 nV peak-to-peak against the 5 mV row. Units ran 21.6–37.5 s each.

| Sequence | Status | V_OD 1 / 0 (mV) | V_OS 1 / 0 (V) | I(VDDIO) (mA) | XMPW (V) | pp (nV) | V_OD max (mV) | V_OS max (V) | I max (mA) | Wall (s) |
|---|---|---|---|---|---|---|---|---|---|---|
| together/100us/en-tracks-vccd/refs-at-t0 | pass | 331.8 / 331.8 | 1.249 / 1.249 | 6.803 | 2.9700 | 19.50 | 335.9 | 1.345 | 6.88 | 23.6 |
| together/100us/en-tracks-vccd/refs-after-both-rails | pass | 331.8 / 331.8 | 1.249 / 1.249 | 6.803 | 2.9700 | 18.73 | 850.2 | 2.953 | 17.70 | 23.6 |
| together/100us/en-after-both-rails/refs-at-t0 | pass | 331.8 / 331.8 | 1.249 / 1.249 | 6.803 | 2.9700 | 22.52 | 402.0 | 1.658 | 8.16 | 23.5 |
| together/100us/en-after-both-rails/refs-after-both-rails | pass | 331.8 / 331.8 | 1.249 / 1.249 | 6.803 | 2.9700 | 11.33 | 400.8 | 1.659 | 8.14 | 22.8 |
| vddio-first/100us/en-tracks-vccd/refs-at-t0 | pass | 331.8 / 331.8 | 1.249 / 1.249 | 6.803 | 2.9700 | 5.71 | 523.6 | 2.893 | 10.61 | 23.7 |
| vddio-first/100us/en-tracks-vccd/refs-after-both-rails | pass | 331.8 / 331.8 | 1.249 / 1.249 | 6.803 | 2.9700 | 19.14 | 645.0 | 2.949 | 13.08 | 23.6 |
| vddio-first/100us/en-after-both-rails/refs-at-t0 | pass | 331.8 / 331.8 | 1.249 / 1.249 | 6.803 | 2.9700 | 15.30 | 690.1 | 2.950 | 14.01 | 23.3 |
| vddio-first/100us/en-after-both-rails/refs-after-both-rails | pass | 331.8 / 331.8 | 1.249 / 1.249 | 6.803 | 2.9700 | 11.50 | 678.0 | 2.950 | 13.76 | 22.8 |
| vccd-first/100us/en-tracks-vccd/refs-at-t0 | pass | 331.8 / 331.8 | 1.249 / 1.249 | 6.803 | 2.9700 | 10.55 | 336.1 | 1.339 | 6.89 | 21.6 |
| vccd-first/100us/en-tracks-vccd/refs-after-both-rails | pass | 331.8 / 331.8 | 1.249 / 1.249 | 6.803 | 2.9700 | 5.83 | 810.7 | 2.952 | 16.71 | 22.7 |
| vccd-first/100us/en-after-both-rails/refs-at-t0 | pass | 331.8 / 331.8 | 1.249 / 1.249 | 6.803 | 2.9700 | 8.92 | 422.9 | 1.741 | 8.58 | 22.7 |
| vccd-first/100us/en-after-both-rails/refs-after-both-rails | pass | 331.8 / 331.8 | 1.249 / 1.249 | 6.803 | 2.9700 | 4.70 | 431.2 | 1.740 | 8.75 | 22.6 |
| together/1ms/en-tracks-vccd/refs-at-t0 | pass | 331.8 / 331.8 | 1.249 / 1.249 | 6.803 | 2.9700 | 22.27 | 331.8 | 1.331 | 6.80 | 24.5 |
| together/1ms/en-tracks-vccd/refs-after-both-rails | pass | 331.8 / 331.8 | 1.249 / 1.249 | 6.803 | 2.9700 | 11.20 | 836.0 | 2.953 | 17.31 | 23.5 |
| together/1ms/en-after-both-rails/refs-at-t0 | pass | 331.8 / 331.8 | 1.249 / 1.249 | 6.803 | 2.9700 | 15.61 | 387.0 | 1.611 | 7.86 | 22.8 |
| together/1ms/en-after-both-rails/refs-after-both-rails | pass | 331.8 / 331.8 | 1.249 / 1.249 | 6.803 | 2.9700 | 15.48 | 389.7 | 1.617 | 7.92 | 22.3 |
| vddio-first/1ms/en-tracks-vccd/refs-at-t0 | pass | 331.8 / 331.8 | 1.249 / 1.249 | 6.803 | 2.9700 | 18.40 | 477.6 | 2.882 | 9.77 | 23.0 |
| vddio-first/1ms/en-tracks-vccd/refs-after-both-rails | pass | 331.8 / 331.8 | 1.249 / 1.249 | 6.803 | 2.9700 | 4.47 | 712.1 | 2.950 | 14.48 | 21.9 |
| vddio-first/1ms/en-after-both-rails/refs-at-t0 | pass | 331.8 / 331.8 | 1.249 / 1.249 | 6.803 | 2.9700 | 11.02 | 691.7 | 2.950 | 14.03 | 23.3 |
| vddio-first/1ms/en-after-both-rails/refs-after-both-rails | pass | 331.8 / 331.8 | 1.249 / 1.249 | 6.803 | 2.9700 | 19.36 | 674.8 | 2.950 | 13.70 | 22.9 |
| vccd-first/1ms/en-tracks-vccd/refs-at-t0 | pass | 331.8 / 331.8 | 1.249 / 1.249 | 6.803 | 2.9700 | 12.98 | 331.8 | 1.355 | 6.80 | 23.0 |
| vccd-first/1ms/en-tracks-vccd/refs-after-both-rails | pass | 331.8 / 331.8 | 1.249 / 1.249 | 6.803 | 2.9700 | 20.00 | 834.3 | 2.952 | 17.28 | 22.4 |
| vccd-first/1ms/en-after-both-rails/refs-at-t0 | pass | 331.8 / 331.8 | 1.249 / 1.249 | 6.803 | 2.9700 | 30.95 | 411.3 | 1.755 | 8.35 | 23.0 |
| vccd-first/1ms/en-after-both-rails/refs-after-both-rails | pass | 331.8 / 331.8 | 1.249 / 1.249 | 6.803 | 2.9700 | 13.77 | 410.3 | 1.761 | 8.33 | 22.7 |
| together/10ms/en-tracks-vccd/refs-at-t0 | pass | 331.8 / 331.8 | 1.249 / 1.249 | 6.803 | 2.9700 | 8.44 | 331.8 | 1.335 | 6.80 | 37.5 |
| together/10ms/en-tracks-vccd/refs-after-both-rails | pass | 331.8 / 331.8 | 1.249 / 1.249 | 6.803 | 2.9700 | 8.77 | 787.2 | 2.951 | 16.20 | 22.6 |
| together/10ms/en-after-both-rails/refs-at-t0 | pass | 331.8 / 331.8 | 1.249 / 1.249 | 6.803 | 2.9700 | 9.80 | 737.1 | 2.951 | 15.04 | 21.7 |
| together/10ms/en-after-both-rails/refs-after-both-rails | pass | 331.8 / 331.8 | 1.249 / 1.249 | 6.803 | 2.9700 | 11.25 | 740.2 | 2.951 | 15.08 | 23.8 |
| vddio-first/10ms/en-tracks-vccd/refs-at-t0 | pass | 331.8 / 331.8 | 1.249 / 1.249 | 6.803 | 2.9700 | 10.65 | 420.8 | 2.851 | 8.89 | 25.0 |
| vddio-first/10ms/en-tracks-vccd/refs-after-both-rails | pass | 331.8 / 331.8 | 1.249 / 1.249 | 6.803 | 2.9700 | 6.64 | 885.3 | 2.944 | 19.46 | 24.3 |
| vddio-first/10ms/en-after-both-rails/refs-at-t0 | pass | 331.8 / 331.8 | 1.249 / 1.249 | 6.803 | 2.9700 | 21.90 | 728.6 | 2.951 | 14.83 | 23.7 |
| vddio-first/10ms/en-after-both-rails/refs-after-both-rails | pass | 331.8 / 331.8 | 1.249 / 1.249 | 6.803 | 2.9700 | 19.77 | 727.5 | 2.951 | 14.81 | 23.6 |
| vccd-first/10ms/en-tracks-vccd/refs-at-t0 | pass | 331.8 / 331.8 | 1.249 / 1.249 | 6.803 | 2.9700 | 9.57 | 331.8 | 1.716 | 6.80 | 22.5 |
| vccd-first/10ms/en-tracks-vccd/refs-after-both-rails | pass | 331.8 / 331.8 | 1.249 / 1.249 | 6.803 | 2.9700 | 11.49 | 820.7 | 2.952 | 16.95 | 23.8 |
| vccd-first/10ms/en-after-both-rails/refs-at-t0 | pass | 331.8 / 331.8 | 1.249 / 1.249 | 6.803 | 2.9700 | 10.54 | 748.3 | 2.951 | 15.29 | 24.1 |
| vccd-first/10ms/en-after-both-rails/refs-after-both-rails | pass | 331.8 / 331.8 | 1.249 / 1.249 | 6.803 | 2.9700 | 16.01 | 746.5 | 2.951 | 15.25 | 22.1 |

Three ungraded excursion rows record what the circuit does on the way (last
three columns). They fall into three groups:

- **`EN` tracking VCCD, references on from t = 0, VDDIO not first** (6 rows):
  no V_OD excursion — V_OD max 331.8–336.1 mV and I(VDDIO) max 6.80–6.89 mA,
  the end values; V_OS peaks at 1.33–1.72 V while the rails rise and the loop
  is outside its range.
- **`EN` tracking VCCD, references stepped on after both rails** (9 rows): the
  deepest transit. V_OS reaches 2.94–2.95 V, V_OD 645–885 mV and I(VDDIO)
  13.1–19.5 mA; the largest maxima are on `vddio-first` at 10 ms.
- **The other 21 rows** (`EN` one ramp after both rails at either reference
  timing, and `vddio-first` with the references at t = 0): V_OS max
  1.61–2.95 V, V_OD max 387–748 mV, I(VDDIO) max 7.9–15.3 mA.

`results/issue-340/startup/enable-step-samples.json` carries reduced samples
of one local run of `together/10ms/en-after-both-rails/refs-after-both-rails`
(not a fleet unit; its MAX rows read 734.9 mV and 14.98 mA against the fleet's
740.2 mV and 15.08 mA) and shows the transit on that row. With `EN` low the
outputs sit at 0.99 V with `XMPW` at the rail and `NG` at 0. The enable step
drops `TOP` to 0.39 V and `XMPW` with it to 2.51 V (0.46 V under the rail)
within 20 ns; the outputs then rise to the rail (2.95 V at 0.2 µs) while `NG`
is still low, the loop raises `NG` through 1.0 to 1.57 V, and the sink pulls
the outputs down through V_OD 735 mV at 15.0 mA (0.7 µs) with `XMPW` at
2.68 V, 0.29 V under the rail. From 2 µs the loop holds V_OS at 1.249–1.251 V
while V_OD stays at 583 mV until the well recharges; V_OD is back within 3 mV
of its final value 103 µs after the step, and the samples at 13 ms intervals
to 100 ms are identical to the microvolt. The well drops under the rail as in
the December 26 probes, but by less (0.46 V at most in these samples against
0.65 V), and on this row it recovers. The disabled-state voltages and the depth of the transit depend
on where the floating P-switch gate `PG` is left, which no row grades.

`diag/summarize_340.py startup <report>` prints the table from the committed
report.

### Strict G75

`diag/request-g75-strict.json` (`91dee5b3…`) is the production request plus
`fail_on_diagnostic: ["nonconvergence", "singular_matrix"]` and five
instance-1 observers, over the unchanged deck `driver_dc.spice`
(`c522327d…`). Under that policy a unit that emits `nonconvergence` is
`inconclusive` whatever its values read.

| Spec row | Production (December 27) | Strict (this run) |
|---|---:|---|
| E1 (V_OD 247–454 mV) | 75 / 75 | 42 pass, 33 in limits and inconclusive, 0 fail |
| E2 window (1.125–1.375 V) | 75 / 75 | 42 pass, 33 in limits and inconclusive, 0 fail |
| E2/D2 regulation band (1.175–1.325 V) | 75 / 75 | 42 pass, 33 in limits and inconclusive, 0 fail |
| E3 (ΔV_OD ≤ 50 mV) | 75 / 75 | 42 pass, 33 in limits and inconclusive, 0 fail |
| E4 DC half (ΔV_OS ≤ 50 mV) | 75 / 75 | 42 pass, 33 in limits and inconclusive, 0 fail |

The 33 inconclusive units are the same 33 as the production report's
`nonconvergence` set: every one reads "Dynamic gmin stepping failed" and is
recovered by true gmin stepping (`dc_homotopy_recovery`), and no other
corner-level code appears besides the `inconclusive` grade itself (the
report-level warning is described under Provenance). They are spread over every process corner
and every supply pair — 23 at −40 °C, 9 at 27 °C and 1 at 125 °C — with V_OD
329.7–361.6 mV and V_OS 1.2416–1.2488 V, `XMPW` at the rail and 6.76–7.40 mA
from VDDIO. The cold `ss` unit, `ss/-40C/1.62/2.97`, solves at V_OD 331.84 /
331.84 mV, V_OS 1.2488 / 1.2488 V, `XMPW` 2.9700 V, 6.80 mA, and is
inconclusive on that diagnostic alone. The production report's 75 / 75 stands
as a statement about values; as a statement about trusted solves the grid is
42 / 75. `diag/summarize_340.py strict <report>` lists the 33 with their codes
and values.

### What this does not close

- **The 33 `inconclusive` units are a solver-path condition, not a circuit
  miss, and whether a solve recovered by true gmin stepping is accepted as
  evidence is a ruling for the spec owner.** Their values agree with the
  production grid to the last digit and, at the cold unit, with the end of
  every ramped start; nothing here moves a limit or the policy.
- **The transient bench still errors at the cold unit** (`../driver-tran/RECORD.md`,
  `r6-final`); it starts from its own operating point and is not this deck.
- **The disabled state is not a designed potential.** With `EN` low and the
  rails up the outputs sit wherever the floating P-switch gate leaves them
  (0.99 V on the row probed locally), and the depth of the enable transient
  depends on it. It is outside every row this bench grades and is recorded
  as an observation for the unpowered-behaviour decision record (`DR-008`),
  not as a verdict.
- **The start-up excursions** (whole-run maxima up to 885 mV and 19.5 mA;
  about 100 µs on the one sampled row) is not graded by any row; E4's dynamic half is measured on
  data transitions in the transient bench.
- **E1–E4 stay statistical**; no Monte Carlo ran here.

### Provenance

Both reports carry one report-level diagnostic,
`batch_ngspice_init_unverified`: the worker reports do not confirm that
ngspice applied `options.ngspice_init` (`ngspice_init.sha256` is null). It is
the caveat recorded above for the #339 fleet runs, and it bears on `wnflag=1`
("The wnflag trap"). The evidence that the init was honored here is indirect:
every unit exited without the `Pclm` fatal that a dropped `wnflag` is recorded
to cause, and the cold-corner values agree between the two runs and with the
production grid.

| Field | Value |
|---|---|
| DUT | `design/driver/driver.spice` `4bb17385ec8a…261a`, `design/pad_cell/pad_cell.spice` `11be4ca2…` |
| Startup deck / request | `startup.spice` `4ee82625…`, `diag/request-startup.json` `efe4afe5…` (rows, limits and grid as committed in #351; `ngspice_options.method=gear` added) |
| Startup fleet run | jobs `klt-sim-26869039a93f`, `klt-sim-3b39c628eeb3`, `klt-sim-85e147ce384f`, `klt-sim-f85fe4c98a8b` (spot `m6i.4xlarge`, 9 units each, 55–58 s each, exit 0), first launched 02:16 and last collected 02:41 UTC on 2026-12-28; capacity waits 295–948 s (5–15 attempts) at the 600 s wait |
| DC deck / strict request | `driver_dc.spice` `c522327d…`, `diag/request-g75-strict.json` `91dee5b3…` (unchanged) |
| Strict fleet run | jobs `klt-sim-bca084a69156`, `klt-sim-dd19150a58b1`, `klt-sim-3decc610da9c` (spot `m6i.4xlarge`, 25 units each, 65–68 s each, exit 4 on the `inconclusive` verdict), submitted 01:30 and collected 02:07 UTC on 2026-12-28; capacity waits 64 s, 85 s and 754 s (13 attempts) |
| Client / engine | klt `0.10.14.dev1254+g7a6dc17f8b51` / KLayout 0.30.14; fleet ngspice 47 binary sha256 `b53a1e335ff21d2f323fcc433dc74e6d3f28f8e1004ed3525c8511c3cf784c9e`; model library `17c208a6…` |
| Results | [startup](results/issue-340/startup/startup.json.gz) and [receipt](results/issue-340/startup/batch-receipt.json); [strict G75](results/issue-340/g75-strict/g75-strict.json.gz) and [receipt](results/issue-340/g75-strict/batch-receipt.json) |

```sh
export PDK_ROOT="${PDK_ROOT:-$HOME/.ciel}"
klt sim sim/driver-dc/diag/request-g75-strict.json --backend batch --wait-for-capacity 600 \
    -o <dir> --report-out <dir>/report.json.gz
klt sim sim/driver-dc/diag/request-startup.json --backend batch --wait-for-capacity 600 \
    -o <dir> --report-out <dir>/report.json.gz
```

## Addendum — 2026-12-29, DC operating-point qualification (#375)

Both data states have independent 60 ms hold checks on the current 12 pF
driver. `request.json` records the original OP before comparing every
transient sample against the corresponding terminal voltages in that OP.
The maximum permitted voltage movement is 5 mV at any wired MOS terminal
relative to the saved solve, including the CMFB capacitor node and the
floating wells. The check uses the [E7 hold duration and tolerance](../driver-zout-short/RECORD.md#hold-and-tolerance).
E1, E2 and the D2 regulation band require a qualified state. Each E3/E4
difference requires both states. A still frame at the end cannot hide an
earlier excursion.

The nominal [clamp-release negative control](results/issue-375/negctl-clamp.json.gz)
clamped state 1 VCMFB at 0.500029 V for the graded OP and the first 100 ns
of the transient. Opening the testbench switch let VCMFB reach 1.226241 V
at 60 ms. The largest terminal movement was **2.702178 V** in state 1 and
**0.000000560489 V** in the untouched state 0. State 1 and the two-state
differences are unqualified. To regenerate this control, run
`python3 sim/driver-zout-short/probe_equilibrium.py <directory>` then
`klt sim <directory>/clamp/probe.json --backend local`.

The [previous G75 report](results/issue-339-final/final-g75.json.gz) and
its [original OP request](request-op.json) preserve the raw grades. The
strict diagnostic policy and findings in the #340 addendum remain separate.

### Local G75 replay

All **150/150** state operating points qualified across **75/75** conditions.
Every one of the 600 voltage and 150 current readings matches the previous
fleet report at its recorded precision. E1 spans 329.7097–368.2251 mV and
V_OS spans 1.236752–1.248842 V. Both states pass E1, E2 and the D2 band at
each condition, and all 75 paired E3 and E4 DC readings pass.

The largest movement at any of the 43 checked nodes was **1.517767 mV**
(state 0, `sf`, −40 °C, VCCD 1.62 V, VDDIO 3.63 V). All 75 solves report
homotopy recovery. All 33 with a `nonconvergence` diagnostic passed the
hold on both states. The #340 strict run retains its separate diagnostic
veto. [Local G75 report](results/issue-375/local-g75.json.gz) ·
[Qualified counts and extrema](../driver-characterization/RECORD.md#addendum--g75-operating-point-qualification-375)

The local run used klt 0.10.0, ngspice 47, pinned sky130A
`f6eeac7dad08` and two workers. Run this command from the repository root.

```sh
klt sim sim/driver-dc/request.json --backend local-parallel --max-workers 2 \
  --report-out sim/driver-dc/results/issue-375/local-g75.json.gz
```

The [fleet rerun](https://github.com/2AMLogic/sky130-lvds-tx/issues/375#issuecomment-8202585593)
awaits a submitter with the `batch-runner-submit` AWS profile.
