# DR-012: Current at P4a’s 0.3 V screen for the 106 modelled junction pairs at 125 °C

- **Status**: proposed. Agents do not ratify; the 0.3 V limit, `DR-008` and every recorded verdict are **unchanged**, and the limit **stays a screening threshold** until the operator rules on this record.
- **Date**: 2026-12-07
- **Author**: builder agent (issue #277, EE-key finding F4 of PR #234)
- **Ratifies against / input to**: `spec/target-spec.md` row P4a's limit ("reverse-biased or ≤ 0.3 V forward"); `DR-008` ("i.e. reverse-biased or below conduction"); the junction list of `DR-011`
- **Supersedes**: none

## Context

Row P4a asks that every pad-reachable junction be reverse-biased or at most
0.3 V forward, and `DR-008` glosses that as "below conduction". At 125 °C
kT/q = 34.3 mV, so 0.3 V is 8.7 thermal voltages: on a unit-ideality
junction it is exp(8.74) ≈ 6.3 × 10³ times the saturation current I_S, and
I_S itself rises about two orders of magnitude between 85 and 125 °C (the
≈ 53 × of PR #234's reading). PR #234 drew the consequence and stopped
there: 0.3 V "is a screening threshold on signed forward bias, not a
per-junction current limit, and it is not argued here to be consistent with
P4's ±20 µA total", and it owed the iso-current reading to #277.

**Netlist.** Every current and voltage this record takes from the #277 runs,
including the appendix, is for the export `4acd14d6…`
(`sim/unpowered-pad/results/issue-277/lvds_tx_analog.spice`). The committed
`design/lvds_tx_analog.spice` is `43c5adcf…`, which resizes several
pad-reachable devices. The iso-current bench has not been re-run on it, so
these figures do not bound the committed circuit's junction currents. The
five-corner 125 °C current bound for `43c5adcf…` is **open**.

## Decision

### 1. The question, made precise

How much forward current does a modelled junction carry at 0.3 V and
125 °C? Row P4's ±20 µA per pad supplies the comparison. P4 itself
measures current at each pin with the driver and pad connected, and fails
on this run (§3). Of the 118 pad-reachable pairs, 106 have current models.
`sim/unpowered-pad/gen_isocurrent.py` derives their 26 distinct
junction geometries from the archived export and renders the forward-bias deck
(`tb_isocurrent.spice`, `request-isocurrent.json`). The corrected request
reads the BSIM4 drain/body diode current (`ibd`) on the 25 MOS geometries and
the series ammeter on the two-terminal pad diode. All ten P4 grid units
converged. The appendix is generated from those readings.
[Corrected report](../../sim/unpowered-pad/results/issue-277/report-isocurrent-junction.json.gz)

### 2. What the models say at 125 °C

- **Ideality factors.** All 130 geometry/process combinations meet both
  fit tolerances. The largest difference between the idealities fitted over
  0.25–0.30 V and 0.30–0.35 V is 0.002626 (tolerance 0.003). The largest
  difference between the lower-interval fit and its model card is 0.003993
  (tolerance 0.01). Both occur at j21, `tt`. The model idealities are
  **1.077** for `nfet_g5v0d10v5`, the
  ESD NFET and the pad diode (`njs`/`n` 1.0773); **1.293** for `nfet_01v8`
  (1.2928); **1.363** for both pfet flavours (1.3632). So the issue's
  "0.3 V ≈ 6.3 × 10³ × I_S", which assumes n = 1, overstates: 0.3 V is
  **3.4 × 10³ × I_S** on the n+/p-substrate junctions of the thick-oxide
  devices and the diode, **870 × I_S** on `nfet_01v8`'s, and **610 × I_S**
  on every p+/n-well junction.
- **Current at the limit.** Every per-geometry current and crossing bias
  here is **per schematic device terminal, including multiplicity**: the
  deck instantiates the terminal with its `m`, so the reading is the total
  of all `m` parallel copies, not the current of one unit diffusion. Across
  the five process corners the modelled terminals draw 104 pA to
  **2.19 µA** (the ESD clamp's drain, all `m` = 4 copies, at `fs`). The largest pair current is **2.72 µA** on `VSSIO–PADx` at
  `fs` (2.70 µA at `tt`), summing the ESD clamp, the pad diode and the
  four bottom-switch drains at the same process corner. Summing all 106
  modelled pairs at the imposed bias gives **11.82 µA at `ss`**, the
  largest total over the five corners (11.73 µA at `tt`).
- **The iso-current voltages, per device terminal (multiplicity
  included).** On each terminal's own exponential, the bias at which it carries 20 µA is
  **0.38–0.87 V**, and the bias at which it carries 1 µA is
  **0.27–0.73 V**. So 0.3 V is **tighter than a 20 µA-per-terminal limit
  for every device terminal**, by 82 mV (the ESD clamp) to 568 mV (the
  smallest pfet terminal), and looser than a 1 µA-per-terminal limit for
  two: the ESD clamp's drain (`m` = 4; 2.19 µA at 0.3 V; 1 µA at 0.271 V)
  and the main slice's pull-down drain (`m` = 11; 1.26 µA; 1 µA at
  0.292 V). Neither figure says that one copy of either device exceeds
  1 µA. This record proposes no per-unit-device limit and records no
  one-copy reading.
- **The iso-current voltages, per node pair.** A junction in `DR-011`'s
  sense is a node pair, and the device terminals on it conduct in parallel,
  so the pair's bounds come from the sum of its members' exponentials, the
  lowest over the five process corners: 20 µA at **0.375–0.866 V**
  (`VSSIO–PADx`, `fs`, lowest) and 1 µA at **0.262–0.726 V**. These are
  extrapolations from the 0.25–0.35 V readings; only the 0.25, 0.30 and
  0.35 V readings are committed, and the 0.3 V result stands on those
  directly. Three pairs exceed 1 µA at 0.3 V: `VSSIO–PADp` and `VSSIO–PADn`
  (2.72 µA) and `VSSIO–xsl_main.bot` (1.68 µA).
- **Process and temperature.** The five pinned `pfet_01v8` corner cards use
  the same area and sidewall saturation-current densities (`jss` =
  2.1483e−5 A/m², `jsws` = 8.04e−10 A/m) and ideality (`njs` = 1.3632).
  Effective junction geometry varies with process. For example, the
  width correction `dwc` ranges from −32.175 nm (`fs`) to +32.175 nm
  (`sf`), affecting the sidewall perimeter in this model. The simulated
  j26 junction current ranges from 2.19 to 3.33 nA at those corners.
  The largest ratio of maximum to minimum current across process is
  1.562 at j14 (6.33433 nA at `sf`, 4.05623 nA at `fs`).
  At −40 °C every geometry/corner has at least one of its three readings
  (0.25, 0.30, 0.35 V) within ten times ngspice's gmin floor (gmin · V · `m`,
  0.30 pA per unit of instance multiplicity `m` at 0.3 V; j2, `m` = 11,
  reads 3.35 pA at `tt` against a floor of 3.3 pA, 1.02 floors, and the pad
  diode j3, `m` = 1, 1.48 pA, 4.9 floors). Not every reading is: j3 at
  0.35 V reads 12.24 pA, about 35 floors, in all five corners. The
  numerical conductance is a substantial part of what is read. The readings are kept as upper bounds and no ideality factor,
  saturation current or crossing bias is derived from them: an exponential
  fitted through them is a property of the floor, not the junction. The limit at −40 °C therefore bounds every
  device terminal (all its copies) to a few picoamperes. At typical process, the hot/cold current ratio
  ranges from 358 at j12 to 1.8 × 10⁶ at j4, the ESD clamp.
- **Cold is the adverse direction for the voltage screen.** The small current
  at −40 °C is not a margin. I_S falls by several decades from 125 °C, so a
  floating node held by a balance of leakage currents has to forward-bias
  further to carry the same current. `DR-011` §5 gives the evidence: over-limit
  readings at 3 of the 5 open −40 °C units of each sweep (up to 0.4246 V in A
  and 0.6423 V in B) and none at the open 125 °C units. −40 °C is the expected
  binding corner for P4a.

### 3. Conclusion

**P4a retains its 0.3 V screening threshold on signed forward bias.**
For the 106 modelled pairs at 125 °C, the maximum is 2.19 µA per
device terminal (multiplicity included) or 2.72 µA per pair on `4acd14d6…`; the bound for the committed
`43c5adcf…` is open. The largest sum over all 106 pairs at
the imposed bias is 11.82 µA (`ss`). That sum spans junctions on different
paths and is not a per-pad current.

The 2.72 µA headline carries a caveat. **The pad-facing `VSSIO–PADx` pairs
cannot be forward-biased under the P4 stimulus** (V_pad ≥ 0 with VSSIO = 0),
as PR #234 notes. Their 2.72 µA is the model's statement about the junctions,
not a bench reading, and matters to #278's reverse standoff only as context.
The largest pair other than these two is 1.68 µA (`VSSIO–xsl_main.bot`).

**P4 fails**, on the netlist of this run and on the later ones measured.
Peak per-pad current at the converged 125 °C units:

| Netlist | Common-mode sweep | Differential sweep |
|---|---:|---:|
| `4acd14d6…` (this run) | 31.09 µA | 286.10 µA (`fs`; 166.21 at `sf`, 258.71 at `ff`) |
| `57d2db97…` (10× sense resistors, #177) | 31.09 µA | 206.324 µA (`fs`) |
| #166 resize (PR #186 at `61263892`) | 39.514 µA | 215.873 µA |

No P4 sweep of the committed `43c5adcf…` is recorded in this bench. These pin
readings include all current paths; P4a's isolated junction currents cannot
establish compliance with P4. Sources: [endpoint evidence](../../sim/unpowered-pad/RECORD.md#p4-pad-current-at-the-240-v-endpoint-issue-277-review),
[#166 resize sweeps](../../sim/unpowered-pad/RECORD.md#addendum-2026-12-25--unpowered-pad-checks-after-integrating-the-166-resize).

The iso-current voltages above are recorded so the operator can set a
per-junction limit instead, if a tighter one is wanted: 0.27 V would make
every device terminal, all copies included, an iso-current bound at 1 µA
(the lowest is 0.271 V), but not every node pair: the `VSSIO–PADx` pairs reach 1 µA at
0.262 V, so a per-pair 1 µA limit would sit at 0.26 V.

### 4. What this does not cover

- **The 12 n-well/p-substrate junctions are not modelled.** The sky130
  subcircuits have no element for a pfet's well to the substrate, and a
  well's area is a layout property the netlist does not carry, so no
  forward current can be derived for them. Their bound is empirical: at
  every converged unit of the #277 run their forward bias is at most
  6.5 × 10⁻¹⁸ V (Sweep A) and −3.4 × 10⁻⁴ V (Sweep B), so they are
  reverse-biased wherever the bench converged; at the open −40 °C units the
  largest reading is 0.361 V, at a solution the solver did not converge.
  The wells float. The reachability rule traces connections without solving
  the multi-terminal MOS currents, so nonnegative applied pad voltages
  alone do not prove a lower bound on these internal well voltages.
  Their bias at the open units still needs converged evidence.
- **Gate-edge sidewall current.** The pinned ESD NFET card sets
  `permod=1` and supplies no separate gate-edge saturation-current density
  (`jswgs` or `jswgd`). BSIM4 removes the effective gate width from the
  perimeter used for ordinary sidewall current. For j4, each of the four
  instances has nominal width 21.5 µm and drain perimeter 43.58 µm.
  The 2.19 µA result therefore cannot bound an unmodelled gate-edge
  contribution in silicon.
- **Observable.** The MOS fits use the model's drain/body diode branch at
  the imposed bias. The alternative current path between source and drain
  is measurable even with the offset gate bias. The control below resolves
  those currents independently.
- **Extrapolation.** The fits use readings at 0.25, 0.30 and 0.35 V.
  Crossings outside that range extrapolate the pinned models.

## Measurement correction, 2026-12-29

The December 7 deck measured current at each driven terminal. Its fixed gate
biases (+0.9 V for PFETs, −0.9 V for NFETs) reduced channel conduction but
left a measurable drain-to-source path. Its raw report, deck, request and
fitted numbers are archived together. `p4a_isocurrent.py --terminal`
replays that measurement. [December 7 report](../../sim/unpowered-pad/results/issue-277/report-isocurrent.json.gz)

The new deck keeps the same device parameters and node potentials. At j14,
four independent 0 V meters measure current entering the drain and leaving
the well, source and gate. At `fs` and 125 °C the drain readings reproduce
the original report and the well meter agrees with the intrinsic `ibd`
reading at each sampled voltage.

| Bias (V) | Drain in (nA) | Well out (nA) | Source out (nA) | Gate out (nA) | BSIM4 `ibd` (nA) |
|---:|---:|---:|---:|---:|---:|
| 0.25 | 1.48909 | 1.38841 | 0.100682 | 0 | 1.38841 |
| 0.30 | 4.40019 | 4.05623 | 0.343957 | 0 | 4.05623 |
| 0.35 | 12.9454 | 11.8265 | 1.11891 | 0 | 11.8265 |

At 0.30 V the drain reads 8.48% above the junction branch. Fitting
the first two voltages gives 1.34502 from the drain and 1.35931 from the
junction, against 1.3632 in the card. The seven tolerance misses in the
December 7 terminal-current fits disappear when the measured quantity is the
junction current. The full corrected fits include all 26 geometries and
five process corners. [Fits and pair sums](../../sim/unpowered-pad/results/issue-277/p4a-isocurrent-junction.json)

## Alternatives considered

- **Replace 0.3 V with per-junction iso-current limits.** At 125 °C,
  0.3 V already holds all 106 modelled pairs below 20 µA. A 20 µA limit
  per modelled pair would permit about 0.375 V or more, add 106 limits to each
  request, and leave the 12 well/substrate pairs without a current criterion.
- **Justify 0.3 V by hand from `js`, `jss` and `njs`.** Rejected: BSIM4's
  junction temperature equations and per-bin parameters are intricate, and
  the repo's rule is no claim without a testbench. The simulation reproduces
  the model cards' ideality factors, which is the check a hand derivation
  would have needed anyway.
- **Argue from the first iso-current deck.** Rejected: its thin-oxide pfet
  readings included subthreshold current. The terminal-current control above
  shows why the diode branch is needed even with offset gates.

## Consequences

- Nothing moves: not the 0.3 V limit, not `DR-008`, not a verdict. The
  limit stays a screening threshold until the operator rules.
- The iso-current bench is reproducible and guarded: `gen_isocurrent.py`
  renders the deck and request from the netlist, `test_gen_isocurrent.py`
  fails when they are stale, and `test_p4a_evidence.py` fails when this
  record's appendix or `RECORD.md`'s hot-half table drifts from the committed
  reports.
- #278 (reverse standoff) is not touched.

## Status notes

Proposed. It lands with `DR-011`, whose list it is the arithmetic of.

## Appendix — corrected junction-current evidence

The output of `python3 sim/unpowered-pad/p4a_isocurrent.py` against the
committed report, held to the evidence by `test_p4a_evidence.py`. The first
table is per junction geometry (`tt` unless a range is given); the second
per junction of `DR-011`'s list, largest first, and leaves out the 12
n-well/p-substrate junctions.

<!-- p4a_isocurrent.py:begin -->
Report `report-isocurrent-junction.json.gz`, status `pass`. Measured BSIM4 ibd for MOS diffusions, two-terminal anode current for the pad diode. V_T = 34.31 mV at 125 °C and 20.09 mV at −40 °C; 0.3 V / V_T(125 °C) = 8.74, exp = 6.27e+03.

Each geometry row's currents and crossing biases are per schematic device terminal, including multiplicity (the total of all m parallel copies), not per unit device.

| Inst. | Model (L × W µm, nf) | Area µm² | Perim. µm | I at 0.3 V, 125 °C (tt) | 125 °C spread over process | n below / above 0.3 V | I at 0.3 V, −40 °C (tt) | ×I_S at 0.3 V | V at 20 µA, 125 °C | V at 1 µA, 125 °C |
|---|---|---:|---:|---:|---|---|---:|---:|---:|---:|
| j1 | `nfet_01v8` 0.15 × 2.7, nf 3 | 0.522 | 4.76 | 17.4 nA | 16.7 n–18.2 nA | 1.290 / 1.292 | 305 fA | 878 | 0.612 V | 0.479 V |
| j2 | `nfet_01v8` 0.15 × 2.7, nf 3 | 5.742 | 52.36 | 192 nA | 184 n–200 nA | 1.290 / 1.292 | 3.35 pA | 878 | 0.506 V | 0.373 V |
| j3 | `diode_pw2nd_11v0` pad diode | 64 | 32 | 272 nA | 272 n–272 nA | 1.077 / 1.077 | 1.48 pA | 3.36e+03 | 0.459 V | 0.348 V |
| j4 | `esd_nfet_g5v0d10v5` 0.55 × 21.5, nf 1 | 24.94 | 174.32 | 2.19 µA | 2.19 µ–2.19 µA | 1.077 / 1.078 | 1.23 pA | 3.36e+03 | 0.382 V | 0.271 V |
| j5 | `nfet_g5v0d10v5` 0.5 × 10, nf 1 | 2.9 | 20.58 | 188 nA | 188 n–188 nA | 1.077 / 1.077 | 305 fA | 3.36e+03 | 0.472 V | 0.362 V |
| j6 | `nfet_g5v0d10v5` 0.5 × 0.5, nf 1 | 0.145 | 1.58 | 12.9 nA | 12.5 n–13.4 nA | 1.077 / 1.077 | 300 fA | 3.37e+03 | 0.571 V | 0.461 V |
| j7 | `nfet_g5v0d10v5` 1 × 6, nf 1 | 1.74 | 12.58 | 114 nA | 114 n–115 nA | 1.077 / 1.077 | 303 fA | 3.37e+03 | 0.491 V | 0.380 V |
| j8 | `nfet_g5v0d10v5` 1 × 6, nf 1 | 19.14 | 138.38 | 1.26 µA | 1.25 µ–1.26 µA | 1.077 / 1.077 | 3.33 pA | 3.37e+03 | 0.402 V | 0.292 V |
| j9 | `nfet_g5v0d10v5` 0.5 × 1, nf 1 | 0.29 | 2.58 | 22.2 nA | 21.7 n–22.6 nA | 1.077 / 1.077 | 301 fA | 3.37e+03 | 0.551 V | 0.441 V |
| j10 | `nfet_01v8` 0.15 × 0.5, nf 1 | 0.145 | 1.58 | 6.84 nA | 6.58 n–7.09 nA | 1.290 / 1.292 | 302 fA | 878 | 0.653 V | 0.521 V |
| j11 | `nfet_01v8` 0.15 × 5.5, nf 1 | 1.595 | 11.58 | 52.5 nA | 52.2 n–52.7 nA | 1.290 / 1.292 | 314 fA | 878 | 0.563 V | 0.430 V |
| j12 | `pfet_g5v0d10v5` 8 × 0.5, nf 1 | 0.145 | 1.58 | 107 pA | 104 p–111 pA | 1.364 / 1.364 | 300 fA | 607 | 0.868 V | 0.728 V |
| j13 | `pfet_g5v0d10v5` 0.5 × 4, nf 1 | 1.16 | 8.58 | 623 pA | 619 p–627 pA | 1.360 / 1.362 | 300 fA | 620 | 0.784 V | 0.644 V |
| j14 | `pfet_01v8` 0.15 × 3.6, nf 4 | 0.522 | 4.76 | 5.2 nA | 4.06 n–6.33 nA | 1.359 / 1.362 | 301 fA | 622 | 0.685 V | 0.545 V |
| j15 | `pfet_g5v0d10v5` 0.5 × 0.5, nf 1 | 0.145 | 1.58 | 107 pA | 104 p–111 pA | 1.364 / 1.364 | 300 fA | 607 | 0.868 V | 0.728 V |
| j16 | `pfet_01v8` 0.15 × 3.6, nf 4 | 5.742 | 52.36 | 57.1 nA | 44.6 n–69.7 nA | 1.359 / 1.362 | 3.31 pA | 622 | 0.573 V | 0.433 V |
| j17 | `pfet_g5v0d10v5` 1 × 12.8, nf 2 | 3.712 | 26.76 | 1.95 nA | 1.95 n–1.96 nA | 1.359 / 1.362 | 300 fA | 621 | 0.731 V | 0.591 V |
| j18 | `pfet_g5v0d10v5` 1 × 12.8, nf 2 | 40.832 | 294.36 | 21.5 nA | 21.4 n–21.6 nA | 1.359 / 1.362 | 3.3 pA | 621 | 0.619 V | 0.479 V |
| j19 | `pfet_g5v0d10v5` 0.5 × 2, nf 1 | 0.58 | 4.58 | 328 pA | 325 p–332 pA | 1.361 / 1.362 | 300 fA | 617 | 0.814 V | 0.675 V |
| j20 | `pfet_g5v0d10v5` 0.5 × 20, nf 1 | 5.8 | 40.58 | 2.98 nA | 2.98 n–2.98 nA | 1.359 / 1.362 | 300 fA | 622 | 0.711 V | 0.571 V |
| j21 | `pfet_01v8` 0.15 × 3.6, nf 4 | 0.783 | 7.14 | 15.8 nA | 14.6 n–16.9 nA | 1.359 / 1.362 | 303 fA | 622 | 0.633 V | 0.494 V |
| j22 | `pfet_g5v0d10v5` 1 × 12.8, nf 2 | 1.856 | 13.38 | 607 pA | 599 p–614 pA | 1.360 / 1.362 | 300 fA | 620 | 0.785 V | 0.646 V |
| j23 | `pfet_01v8` 0.15 × 3.6, nf 4 | 8.613 | 78.54 | 173 nA | 161 n–186 nA | 1.359 / 1.362 | 3.33 pA | 622 | 0.521 V | 0.382 V |
| j24 | `pfet_g5v0d10v5` 1 × 12.8, nf 2 | 20.416 | 147.18 | 6.68 nA | 6.59 n–6.76 nA | 1.360 / 1.362 | 3.3 pA | 620 | 0.674 V | 0.534 V |
| j25 | `pfet_01v8` 0.15 × 1, nf 1 | 0.29 | 2.58 | 7.03 nA | 6.74 n–7.31 nA | 1.359 / 1.362 | 301 fA | 622 | 0.671 V | 0.531 V |
| j26 | `pfet_01v8` 0.15 × 11, nf 2 | 1.595 | 11.58 | 2.76 nA | 2.19 n–3.33 nA | 1.359 / 1.362 | 300 fA | 622 | 0.715 V | 0.575 V |

Modelled junctions: 106; not modelled (n-well/p-substrate, no element in the sky130 subcircuits): 12.

| Junction | Class | Probe | Geometries | I at 0.3 V, 125 °C (max over process; corner) | Share of the 20 µA budget | Pair V at 20 µA | Pair V at 1 µA |
|---|---|---|---|---:|---:|---:|---:|
| `vssio` – `padn` | n+/p-substrate | `ja_nsub_padn` | j1, j2, j3, j4 | 2.72 µA (`fs`) | 13.6% | 0.375 V | 0.262 V |
| `vssio` – `padp` | n+/p-substrate | `ja_nsub_padp` | j1, j2, j3, j4 | 2.72 µA (`fs`) | 13.6% | 0.375 V | 0.262 V |
| `vssio` – `xtb.xdrv.xsl_main.bot` | n+/p-substrate | `ja_main_mbn` | j2, j6, j8 | 1.68 µA (`fs`) | 8.38% | 0.395 V | 0.280 V |
| `xtb.xdrv.xsl_main.top` – `xtb.xdrv.xsl_main.well` | p+/n-well | `ja_main_msp_s` | j12, j23 | 372 nA (`sf`) | 1.86% | 0.486 V | 0.346 V |
| `vssio` – `xtb.xpre.in_3nma` | n+/p-substrate | `ja_ntgn_nm_nma` | j11, j5 | 241 nA (`fs`) | 1.21% | 0.468 V | 0.354 V |
| `vssio` – `xtb.xpre.in_3nmb` | n+/p-substrate | `ja_ntgn_nm_nmb` | j11, j5 | 241 nA (`fs`) | 1.21% | 0.468 V | 0.354 V |
| `vssio` – `xtb.xpre.in_3pma` | n+/p-substrate | `ja_tgn_m_pma` | j11, j5 | 241 nA (`fs`) | 1.21% | 0.468 V | 0.354 V |
| `vssio` – `xtb.xpre.in_3pmb` | n+/p-substrate | `ja_tgn_m_pmb` | j11, j5 | 241 nA (`fs`) | 1.21% | 0.468 V | 0.354 V |
| `vssio` – `xtb.xpre.in_3nea` | n+/p-substrate | `ja_ntgn_nx_nea` | j10, j5 | 196 nA (`fs`) | 0.978% | 0.472 V | 0.361 V |
| `vssio` – `xtb.xpre.in_3neb` | n+/p-substrate | `ja_ntgn_nx_neb` | j10, j5 | 196 nA (`fs`) | 0.978% | 0.472 V | 0.361 V |
| `vssio` – `xtb.xpre.in_3pea` | n+/p-substrate | `ja_tgn_e_pea` | j10, j5 | 196 nA (`fs`) | 0.978% | 0.472 V | 0.361 V |
| `vssio` – `xtb.xpre.in_3peb` | n+/p-substrate | `ja_tgn_e_peb` | j10, j5 | 196 nA (`fs`) | 0.978% | 0.472 V | 0.361 V |
| `vssio` – `xtb.gna` | n+/p-substrate | `ja_ntgn_nm_gna` | j5 | 188 nA (`fs`) | 0.942% | 0.472 V | 0.362 V |
| `vssio` – `xtb.gnb` | n+/p-substrate | `ja_ntgn_nm_gnb` | j5 | 188 nA (`fs`) | 0.942% | 0.472 V | 0.362 V |
| `vssio` – `xtb.gpa` | n+/p-substrate | `ja_tgn_m_gpa` | j5 | 188 nA (`fs`) | 0.942% | 0.472 V | 0.362 V |
| `vssio` – `xtb.gpb` | n+/p-substrate | `ja_tgn_m_gpb` | j5 | 188 nA (`fs`) | 0.942% | 0.472 V | 0.362 V |
| `vssio` – `xtb.xna` | n+/p-substrate | `ja_ntgn_nx_xna` | j5 | 188 nA (`fs`) | 0.942% | 0.472 V | 0.362 V |
| `vssio` – `xtb.xnb` | n+/p-substrate | `ja_ntgn_nx_xnb` | j5 | 188 nA (`fs`) | 0.942% | 0.472 V | 0.362 V |
| `vssio` – `xtb.xpa` | n+/p-substrate | `ja_tgn_e_xpa` | j5 | 188 nA (`fs`) | 0.942% | 0.472 V | 0.362 V |
| `vssio` – `xtb.xpb` | n+/p-substrate | `ja_tgn_e_xpb` | j5 | 188 nA (`fs`) | 0.942% | 0.472 V | 0.362 V |
| `vssio` – `xtb.xdrv.xsl_e0.bot` | n+/p-substrate | `ja_e0_mbn` | j1, j6, j7 | 164 nA (`fs`) | 0.822% | 0.482 V | 0.369 V |
| `vssio` – `xtb.xdrv.xsl_e1a.bot` | n+/p-substrate | `ja_e1a_mbn` | j1, j6, j7 | 164 nA (`fs`) | 0.822% | 0.482 V | 0.369 V |
| `vssio` – `xtb.xdrv.xsl_e1b.bot` | n+/p-substrate | `ja_e1b_mbn` | j1, j6, j7 | 164 nA (`fs`) | 0.822% | 0.482 V | 0.369 V |
| `padn` – `xtb.xdrv.xsl_main.well` | p+/n-well | `ja_main_mspb_d` | j12, j13, j15, j16 | 70.6 nA (`sf`) | 0.353% | 0.563 V | 0.424 V |
| `padp` – `xtb.xdrv.xsl_main.well` | p+/n-well | `ja_main_mspa_d` | j12, j13, j15, j16 | 70.6 nA (`sf`) | 0.353% | 0.563 V | 0.424 V |
| `xtb.xdrv.xsl_e0.top` – `xtb.xdrv.xsl_e0.well` | p+/n-well | `ja_e0_msp_s` | j12, j21 | 34 nA (`sf`) | 0.17% | 0.597 V | 0.458 V |
| `xtb.xdrv.xsl_e1a.top` – `xtb.xdrv.xsl_e1a.well` | p+/n-well | `ja_e1a_msp_s` | j12, j21 | 34 nA (`sf`) | 0.17% | 0.597 V | 0.458 V |
| `xtb.xdrv.xsl_e1b.top` – `xtb.xdrv.xsl_e1b.well` | p+/n-well | `ja_e1b_msp_s` | j12, j21 | 34 nA (`sf`) | 0.17% | 0.597 V | 0.458 V |
| `vssio` – `xtb.xdrv.xsl_e0.nbr` | n+/p-substrate | `ja_e0_nbr` | j6 | 26.7 nA (`fs`) | 0.134% | 0.544 V | 0.434 V |
| `vssio` – `xtb.xdrv.xsl_e1a.nbr` | n+/p-substrate | `ja_e1a_nbr` | j6 | 26.7 nA (`fs`) | 0.134% | 0.544 V | 0.434 V |
| `vssio` – `xtb.xdrv.xsl_e1b.nbr` | n+/p-substrate | `ja_e1b_nbr` | j6 | 26.7 nA (`fs`) | 0.134% | 0.544 V | 0.434 V |
| `vssio` – `xtb.xdrv.xsl_main.nbr` | n+/p-substrate | `ja_main_nbr` | j6 | 26.7 nA (`fs`) | 0.134% | 0.544 V | 0.434 V |
| `vssio` – `xtb.xpre.gie` | n+/p-substrate | `ja_gie_nsub` | j9 | 22.6 nA (`fs`) | 0.113% | 0.551 V | 0.440 V |
| `vssio` – `xtb.xpre.gim` | n+/p-substrate | `ja_gim_nsub` | j9 | 22.6 nA (`fs`) | 0.113% | 0.551 V | 0.440 V |
| `vssio` – `xtb.xpre.gin` | n+/p-substrate | `ja_gin_nsub` | j9 | 22.6 nA (`fs`) | 0.113% | 0.551 V | 0.440 V |
| `vssio` – `xtb.xpre.gix` | n+/p-substrate | `ja_gix_nsub` | j9 | 22.6 nA (`fs`) | 0.113% | 0.551 V | 0.440 V |
| `vddio` – `xtb.xdrv.xsl_main.xmpw` | p+/n-well | `ja_mpx_v_main` | j15, j18 | 21.7 nA (`sf`) | 0.108% | 0.618 V | 0.479 V |
| `xtb.xpre.in_3nea` – `vccd` | p+/n-well | `ja_pre_xna` | j25 | 7.31 nA (`sf`) | 0.0366% | 0.669 V | 0.529 V |
| `xtb.xpre.in_3neb` – `vccd` | p+/n-well | `ja_pre_xnb` | j25 | 7.31 nA (`sf`) | 0.0366% | 0.669 V | 0.529 V |
| `xtb.xpre.in_3pea` – `vccd` | p+/n-well | `ja_pre_xpa` | j25 | 7.31 nA (`sf`) | 0.0366% | 0.669 V | 0.529 V |
| `xtb.xpre.in_3peb` – `vccd` | p+/n-well | `ja_pre_xpb` | j25 | 7.31 nA (`sf`) | 0.0366% | 0.669 V | 0.529 V |
| `padn` – `xtb.xdrv.xsl_e0.well` | p+/n-well | `ja_e0_mspb_d` | j12, j13, j14, j15 | 7.29 nA (`sf`) | 0.0365% | 0.669 V | 0.530 V |
| `padn` – `xtb.xdrv.xsl_e1a.well` | p+/n-well | `ja_e1a_mspb_d` | j12, j13, j14, j15 | 7.29 nA (`sf`) | 0.0365% | 0.669 V | 0.530 V |
| `padn` – `xtb.xdrv.xsl_e1b.well` | p+/n-well | `ja_e1b_mspb_d` | j12, j13, j14, j15 | 7.29 nA (`sf`) | 0.0365% | 0.669 V | 0.530 V |
| `padp` – `xtb.xdrv.xsl_e0.well` | p+/n-well | `ja_e0_mspa_d` | j12, j13, j14, j15 | 7.29 nA (`sf`) | 0.0365% | 0.669 V | 0.530 V |
| `padp` – `xtb.xdrv.xsl_e1a.well` | p+/n-well | `ja_e1a_mspa_d` | j12, j13, j14, j15 | 7.29 nA (`sf`) | 0.0365% | 0.669 V | 0.530 V |
| `padp` – `xtb.xdrv.xsl_e1b.well` | p+/n-well | `ja_e1b_mspa_d` | j12, j13, j14, j15 | 7.29 nA (`sf`) | 0.0365% | 0.669 V | 0.530 V |
| `xtb.xdrv.xsl_main.top` – `xtb.xdrv.xsl_main.xmpw` | p+/n-well | `ja_mpx_t_main` | j15, j24 | 6.87 nA (`sf`) | 0.0343% | 0.672 V | 0.532 V |
| `xtb.xpre.in_3nma` – `vccd` | p+/n-well | `ja_pre_gna` | j26 | 3.33 nA (`sf`) | 0.0166% | 0.706 V | 0.566 V |
| `xtb.xpre.in_3nmb` – `vccd` | p+/n-well | `ja_pre_gnb` | j26 | 3.33 nA (`sf`) | 0.0166% | 0.706 V | 0.566 V |
| `xtb.xpre.in_3pma` – `vccd` | p+/n-well | `ja_pre_gpa` | j26 | 3.33 nA (`sf`) | 0.0166% | 0.706 V | 0.566 V |
| `xtb.xpre.in_3pmb` – `vccd` | p+/n-well | `ja_pre_gpb` | j26 | 3.33 nA (`sf`) | 0.0166% | 0.706 V | 0.566 V |
| `xtb.gna` – `xtb.xpre.pwn` | p+/n-well | `ja_ntg_nm_gna` | j15, j20 | 3.1 nA (`sf`) | 0.0155% | 0.709 V | 0.570 V |
| `xtb.gnb` – `xtb.xpre.pwn` | p+/n-well | `ja_ntg_nm_gnb` | j15, j20 | 3.1 nA (`sf`) | 0.0155% | 0.709 V | 0.570 V |
| `xtb.gpa` – `xtb.xpre.pwm` | p+/n-well | `ja_tg_m_gpa` | j15, j20 | 3.1 nA (`sf`) | 0.0155% | 0.709 V | 0.570 V |
| `xtb.gpb` – `xtb.xpre.pwm` | p+/n-well | `ja_tg_m_gpb` | j15, j20 | 3.1 nA (`sf`) | 0.0155% | 0.709 V | 0.570 V |
| `xtb.xna` – `xtb.xpre.pwx` | p+/n-well | `ja_ntg_nx_xna` | j15, j20 | 3.1 nA (`sf`) | 0.0155% | 0.709 V | 0.570 V |
| `xtb.xnb` – `xtb.xpre.pwx` | p+/n-well | `ja_ntg_nx_xnb` | j15, j20 | 3.1 nA (`sf`) | 0.0155% | 0.709 V | 0.570 V |
| `xtb.xpa` – `xtb.xpre.pwe` | p+/n-well | `ja_tg_e_xpa` | j15, j20 | 3.1 nA (`sf`) | 0.0155% | 0.709 V | 0.570 V |
| `xtb.xpb` – `xtb.xpre.pwe` | p+/n-well | `ja_tg_e_xpb` | j15, j20 | 3.1 nA (`sf`) | 0.0155% | 0.709 V | 0.570 V |
| `xtb.xpre.in_3nea` – `xtb.xpre.pwx` | p+/n-well | `ja_ntg_nx_nea` | j20 | 2.98 nA (`sf`) | 0.0149% | 0.711 V | 0.571 V |
| `xtb.xpre.in_3neb` – `xtb.xpre.pwx` | p+/n-well | `ja_ntg_nx_neb` | j20 | 2.98 nA (`sf`) | 0.0149% | 0.711 V | 0.571 V |
| `xtb.xpre.in_3nma` – `xtb.xpre.pwn` | p+/n-well | `ja_ntg_nm_nma` | j20 | 2.98 nA (`sf`) | 0.0149% | 0.711 V | 0.571 V |
| `xtb.xpre.in_3nmb` – `xtb.xpre.pwn` | p+/n-well | `ja_ntg_nm_nmb` | j20 | 2.98 nA (`sf`) | 0.0149% | 0.711 V | 0.571 V |
| `xtb.xpre.in_3pea` – `xtb.xpre.pwe` | p+/n-well | `ja_tg_e_pea` | j20 | 2.98 nA (`sf`) | 0.0149% | 0.711 V | 0.571 V |
| `xtb.xpre.in_3peb` – `xtb.xpre.pwe` | p+/n-well | `ja_tg_e_peb` | j20 | 2.98 nA (`sf`) | 0.0149% | 0.711 V | 0.571 V |
| `xtb.xpre.in_3pma` – `xtb.xpre.pwm` | p+/n-well | `ja_tg_m_pma` | j20 | 2.98 nA (`sf`) | 0.0149% | 0.711 V | 0.571 V |
| `xtb.xpre.in_3pmb` – `xtb.xpre.pwm` | p+/n-well | `ja_tg_m_pmb` | j20 | 2.98 nA (`sf`) | 0.0149% | 0.711 V | 0.571 V |
| `vddio` – `xtb.xdrv.xsl_e0.xmpw` | p+/n-well | `ja_mpx_v_e0` | j15, j17 | 2.07 nA (`sf`) | 0.0104% | 0.728 V | 0.588 V |
| `vddio` – `xtb.xdrv.xsl_e1a.xmpw` | p+/n-well | `ja_mpx_v_e1a` | j15, j17 | 2.07 nA (`sf`) | 0.0104% | 0.728 V | 0.588 V |
| `vddio` – `xtb.xdrv.xsl_e1b.xmpw` | p+/n-well | `ja_mpx_v_e1b` | j15, j17 | 2.07 nA (`sf`) | 0.0104% | 0.728 V | 0.588 V |
| `xtb.gpa` – `xtb.xdrv.xsl_main.well` | p+/n-well | `ja_main_mgta_d` | j13 | 1.25 nA (`sf`) | 0.00627% | 0.752 V | 0.612 V |
| `xtb.gpb` – `xtb.xdrv.xsl_main.well` | p+/n-well | `ja_main_mgtb_d` | j13 | 1.25 nA (`sf`) | 0.00627% | 0.752 V | 0.612 V |
| `xtb.xpa` – `xtb.xdrv.xsl_e0.well` | p+/n-well | `ja_e0_mgta_d` | j13 | 1.25 nA (`sf`) | 0.00627% | 0.752 V | 0.612 V |
| `xtb.xpa` – `xtb.xdrv.xsl_e1a.well` | p+/n-well | `ja_e1a_mgta_d` | j13 | 1.25 nA (`sf`) | 0.00627% | 0.752 V | 0.612 V |
| `xtb.xpa` – `xtb.xdrv.xsl_e1b.well` | p+/n-well | `ja_e1b_mgta_d` | j13 | 1.25 nA (`sf`) | 0.00627% | 0.752 V | 0.612 V |
| `xtb.xpb` – `xtb.xdrv.xsl_e0.well` | p+/n-well | `ja_e0_mgtb_d` | j13 | 1.25 nA (`sf`) | 0.00627% | 0.752 V | 0.612 V |
| `xtb.xpb` – `xtb.xdrv.xsl_e1a.well` | p+/n-well | `ja_e1a_mgtb_d` | j13 | 1.25 nA (`sf`) | 0.00627% | 0.752 V | 0.612 V |
| `xtb.xpb` – `xtb.xdrv.xsl_e1b.well` | p+/n-well | `ja_e1b_mgtb_d` | j13 | 1.25 nA (`sf`) | 0.00627% | 0.752 V | 0.612 V |
| `xtb.xdrv.xsl_e0.bot` – `xtb.xdrv.xsl_e0.well` | p+/n-well | `ja_e0_mbta_d` | j12, j19 | 887 pA (`sf`) | 0.00443% | 0.768 V | 0.628 V |
| `xtb.xdrv.xsl_e1a.bot` – `xtb.xdrv.xsl_e1a.well` | p+/n-well | `ja_e1a_mbta_d` | j12, j19 | 887 pA (`sf`) | 0.00443% | 0.768 V | 0.628 V |
| `xtb.xdrv.xsl_e1b.bot` – `xtb.xdrv.xsl_e1b.well` | p+/n-well | `ja_e1b_mbta_d` | j12, j19 | 887 pA (`sf`) | 0.00443% | 0.768 V | 0.628 V |
| `xtb.xdrv.xsl_main.bot` – `xtb.xdrv.xsl_main.well` | p+/n-well | `ja_main_mbta_d` | j12, j19 | 887 pA (`sf`) | 0.00443% | 0.768 V | 0.628 V |
| `xtb.xdrv.xsl_e0.top` – `xtb.xdrv.xsl_e0.xmpw` | p+/n-well | `ja_mpx_t_e0` | j15, j22 | 726 pA (`sf`) | 0.00363% | 0.777 V | 0.637 V |
| `xtb.xdrv.xsl_e1a.top` – `xtb.xdrv.xsl_e1a.xmpw` | p+/n-well | `ja_mpx_t_e1a` | j15, j22 | 726 pA (`sf`) | 0.00363% | 0.777 V | 0.637 V |
| `xtb.xdrv.xsl_e1b.top` – `xtb.xdrv.xsl_e1b.xmpw` | p+/n-well | `ja_mpx_t_e1b` | j15, j22 | 726 pA (`sf`) | 0.00363% | 0.777 V | 0.637 V |
| `xtb.gna` – `xtb.xdrv.xsl_main.well` | p+/n-well | `ja_main_mgna_d` | j19 | 332 pA (`sf`) | 0.00166% | 0.814 V | 0.674 V |
| `xtb.gnb` – `xtb.xdrv.xsl_main.well` | p+/n-well | `ja_main_mgnb_d` | j19 | 332 pA (`sf`) | 0.00166% | 0.814 V | 0.674 V |
| `xtb.xna` – `xtb.xdrv.xsl_e0.well` | p+/n-well | `ja_e0_mgna_d` | j19 | 332 pA (`sf`) | 0.00166% | 0.814 V | 0.674 V |
| `xtb.xna` – `xtb.xdrv.xsl_e1a.well` | p+/n-well | `ja_e1a_mgna_d` | j19 | 332 pA (`sf`) | 0.00166% | 0.814 V | 0.674 V |
| `xtb.xna` – `xtb.xdrv.xsl_e1b.well` | p+/n-well | `ja_e1b_mgna_d` | j19 | 332 pA (`sf`) | 0.00166% | 0.814 V | 0.674 V |
| `xtb.xnb` – `xtb.xdrv.xsl_e0.well` | p+/n-well | `ja_e0_mgnb_d` | j19 | 332 pA (`sf`) | 0.00166% | 0.814 V | 0.674 V |
| `xtb.xnb` – `xtb.xdrv.xsl_e1a.well` | p+/n-well | `ja_e1a_mgnb_d` | j19 | 332 pA (`sf`) | 0.00166% | 0.814 V | 0.674 V |
| `xtb.xnb` – `xtb.xdrv.xsl_e1b.well` | p+/n-well | `ja_e1b_mgnb_d` | j19 | 332 pA (`sf`) | 0.00166% | 0.814 V | 0.674 V |
| `vccd` – `xtb.xdrv.xsl_e0.well` | p+/n-well | `ja_e0_mwv_s` | j15 | 222 pA (`sf`) | 0.00111% | 0.834 V | 0.694 V |
| `vccd` – `xtb.xdrv.xsl_e1a.well` | p+/n-well | `ja_e1a_mwv_s` | j15 | 222 pA (`sf`) | 0.00111% | 0.834 V | 0.694 V |
| `vccd` – `xtb.xdrv.xsl_e1b.well` | p+/n-well | `ja_e1b_mwv_s` | j15 | 222 pA (`sf`) | 0.00111% | 0.834 V | 0.694 V |
| `vccd` – `xtb.xdrv.xsl_main.well` | p+/n-well | `ja_main_mwv_s` | j15 | 222 pA (`sf`) | 0.00111% | 0.834 V | 0.694 V |
| `vccd` – `xtb.xpre.pwe` | p+/n-well | `ja_pwe_vccd` | j15 | 222 pA (`sf`) | 0.00111% | 0.834 V | 0.694 V |
| `vccd` – `xtb.xpre.pwm` | p+/n-well | `ja_pwm_vccd` | j15 | 222 pA (`sf`) | 0.00111% | 0.834 V | 0.694 V |
| `vccd` – `xtb.xpre.pwn` | p+/n-well | `ja_pwn_vccd` | j15 | 222 pA (`sf`) | 0.00111% | 0.834 V | 0.694 V |
| `vccd` – `xtb.xpre.pwx` | p+/n-well | `ja_pwx_vccd` | j15 | 222 pA (`sf`) | 0.00111% | 0.834 V | 0.694 V |
| `xtb.xpre.gie` – `xtb.xpre.pwe` | p+/n-well | `ja_gie_pwe` | j15 | 111 pA (`sf`) | 0.000556% | 0.866 V | 0.726 V |
| `xtb.xpre.gim` – `xtb.xpre.pwm` | p+/n-well | `ja_gim_pwm` | j15 | 111 pA (`sf`) | 0.000556% | 0.866 V | 0.726 V |
| `xtb.xpre.gin` – `xtb.xpre.pwn` | p+/n-well | `ja_gin_pwn` | j15 | 111 pA (`sf`) | 0.000556% | 0.866 V | 0.726 V |
| `xtb.xpre.gix` – `xtb.xpre.pwx` | p+/n-well | `ja_gix_pwx` | j15 | 111 pA (`sf`) | 0.000556% | 0.866 V | 0.726 V |

Node-pair currents sum the member diffusions within each process corner and take the largest over the five corners; the corner is the one named in the table. Pair biases sum the members' single exponentials (fitted through 0.25 and 0.30 V) and take the lowest bias over the corners.

Ideality fits at 125 °C (130 geometry/corner combinations): at `tt` the largest split between the fits below and above 0.3 V is 0.002626 (tolerance 0.003) and the largest difference from the model card is 0.003993 (tolerance 0.01). Over all five corners the largest split is 0.002626 (j21 tt) and the largest difference from the model card 0.003993 (j21 tt); All combinations meet both tolerances.

At −40 °C every geometry has a reading within 10 × ngspice's gmin floor (gmin · V · m, 0.30 pA at 0.3 V per unit multiplicity), so no ideality, saturation current or bias estimate is reported there; the readings stand as upper bounds on the junction.

exp(0.3 V / (n V_T)) at 125 °C by ideality: n+/p-substrate, n = 1.077: 3.35e+03, nfet_01v8 drain/source, n = 1.293: 866, p+/n-well, n = 1.363: 610, n = 1: 6.27e+03.

Per schematic device terminal, including multiplicity (not per unit device or node pair), on the single exponential through its 0.3 V reading, the bias at which it carries the 20 µA budget is 0.382–0.868 V and the bias at which it carries 1 µA is 0.271–0.728 V. Geometries whose terminal is above 1 µA at 0.3 V: j4, j8; above the budget at 0.3 V: none. Per node pair, with its members in parallel, 20 µA lies at 0.375–0.866 V and 1 µA at 0.262–0.726 V.

Largest single device terminal (multiplicity included) at the limit: 2.19 µA (11% of the budget); largest node pair 2.72 µA (13.6%, `fs`); sum over every modelled pair 11.8 µA (`ss`; `tt` 11.7 µA); pairs above the budget on their own: 0.
<!-- p4a_isocurrent.py:end -->
