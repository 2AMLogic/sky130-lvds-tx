# DR-012: Row P4a's 0.3 V forward limit at 125 °C is an iso-current bound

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

## Decision

### 1. The question, made precise

"Below conduction" can only mean below conduction **relative to the row
that binds current**: row P4's ±20 µA per pad. The 0.3 V limit is justified
at 125 °C as an **iso-current bound** if the forward current of every
pad-reachable junction at 0.3 V is below that budget. That is a question
about the pinned models, so it is answered by simulation, not by a hand
formula: `sim/unpowered-pad/gen_isocurrent.py` derives the 26 distinct
junction geometries of `DR-011`'s list from the netlist and renders a deck
that forward-biases each of them with its channel held off
(`tb_isocurrent.spice`, `request-isocurrent.json`), run on the P4 corner
grid (`results/issue-277/report-isocurrent.json.gz`, 10 of 10 units
converged). `p4a_isocurrent.py` renders the appendix below from that
report, and `test_p4a_evidence.py` holds this record to it.

### 2. What the models say at 125 °C

- **Ideality factors.** Two-point fits on either side of 0.3 V agree to
  three decimals, so each junction is a single exponential there, with the
  ideality factor of its model card: **1.077** for `nfet_g5v0d10v5`, the
  ESD NFET and the pad diode (`njs`/`n` 1.0773); **1.293** for `nfet_01v8`
  (1.2928); **1.363** for both pfet flavours (1.3632). So the issue's
  "0.3 V ≈ 6.3 × 10³ × I_S", which assumes n = 1, overstates: 0.3 V is
  **3.4 × 10³ × I_S** on the n+/p-substrate junctions of the thick-oxide
  devices and the diode, **880 × I_S** on `nfet_01v8`'s, and **620 × I_S**
  on every p+/n-well junction.
- **Current at the limit.** Per diffusion, 107 pA to **2.19 µA** (the ESD
  clamp's drain, `m` = 4). Per junction, summing the diffusions that share
  a node pair because they are forward-biased together, up to **2.67 µA**
  on `VSSIO–PADx`: the ESD clamp, the pad diode and the four slices'
  bottom-switch drains. Over all 106 modelled junctions at once,
  **11.1 µA, 0.56 × the budget**. No single junction and no node pair
  reaches 20 µA at the limit.
- **The iso-current voltages.** On each junction's own exponential, the
  bias at which it carries 20 µA is **0.38–0.87 V**, and the bias at which
  it carries 1 µA is **0.27–0.73 V**. So 0.3 V is **tighter than a
  20 µA-per-junction limit for every junction**, by 82 mV (the ESD clamp)
  to 568 mV (the smallest pfet diffusion), and looser than a
  1 µA-per-junction limit for two: the ESD clamp's drain (2.19 µA at 0.3 V;
  1 µA at 0.271 V) and the main slice's pull-down drain (1.26 µA; 1 µA at
  0.292 V).
- **Process and temperature.** The junction parameters do not bin on
  process (`jss`, `jsws` and `njs` are identical in the five corner files),
  and the simulated spread at 125 °C is at most 1.5 ×. At −40 °C every
  MOSFET junction reads 0.30 pA per instance, which is ngspice's gmin floor
  (gmin · 0.3 V), so the junction current there is below it; the pad diode
  reads 1.48 pA. The limit at −40 °C therefore bounds every diffusion to
  about a picoampere, five orders below the same junction's 125 °C reading,
  and the iso-current question is a 125 °C one.

### 3. Conclusion

**At 125 °C the 0.3 V limit is justified as an iso-current bound: it holds
every modelled pad-reachable junction to at most 2.2 µA, 11 % of row P4's
per-pad budget, and every junction node pair to at most 2.7 µA, 13 %.** It
is not "below conduction" in an absolute sense, since the largest diffusion
carries microamperes at the limit, so the limit stays what `DR-008` and
PR #234 call it: a **screening threshold on signed forward bias**, with
row P4 the binding check on current at 125 °C. No replacement is proposed.
The iso-current voltages above are recorded so the operator can set a
per-junction limit instead, if a tighter one is wanted: 0.27 V would make
every junction an iso-current bound at 1 µA.

### 4. What this does not cover

- **The 12 n-well/p-substrate junctions are not modelled.** The sky130
  subcircuits have no element for a pfet's well to the substrate, and a
  well's area is a layout property the netlist does not carry, so no
  forward current can be derived for them. Their bound is empirical: at
  every converged unit of the #277 run their forward bias is at most
  6.5 × 10⁻¹⁸ V (Sweep A) and −3.4 × 10⁻⁴ V (Sweep B), so they are
  reverse-biased wherever the bench converged; at the open −40 °C units the
  largest reading is 0.361 V, at a solution the solver did not converge.
  They stay open there, not passed.
- **The pad-facing `VSSIO–PADx` pairs cannot be forward-biased under the
  P4 stimulus** (V_pad ≥ 0 with VSSIO = 0), as PR #234 notes. Their 2.67 µA
  is the model's statement about the junctions, not a bench reading, and
  matters to #278's reverse standoff only as context.
- **Channel-type currents are excluded by construction.** Subthreshold and
  gate-induced leakage are rows P4 and P4b's, and the method note below is
  about keeping them out of the reading.
- **The iso-current voltages extrapolate the pinned models' exponentials.**
  They are the models' numbers over 0.25–0.35 V, not silicon's.

## Method note: the gate offset, and a discarded run

A MOSFET's physical source is its highest-potential terminal for a pfet and
its lowest for an nfet. The first iso-current deck tied each gate to the
driven drain, which for the pfet puts the gate on the physical source: the
device then sits at Vgs = 0 with Vds ≠ 0 and conducts at its subthreshold
point. That reading scales with Vth (a 65 × spread over the process corners
for the thin-oxide pfets at 125 °C, 55 × the junction's own current at
`ff`) and is not a junction current. The deck now holds the pfet gate at a
fixed +0.9 V and the nfet gate at −0.9 V, both hard off relative to the
physical source, with no gate-drain or drain-bulk pair that GIDL needs. The
control is a Vds = 0 bias of the same device (both diffusions forward, the
channel unable to conduct), which reads twice the single-junction current at
`ad` = `as`: 96.8 nA against 2 × 49.6 nA at `ff`, 114 against 2 × 57.2 at
`tt`, 132 against 2 × 65.9 at `ss` (`pfet_01v8`, 0.522 µm², `m` = 11). The
first deck's run (`klt-sim-efb0eb4f2e27`) is discarded and not committed;
the committed report is from the corrected deck (`klt-sim-458302f91cd7`).

## Alternatives considered

- **Replace 0.3 V with per-junction iso-current limits.** Not proposed: the
  evidence shows the single number already holds every junction below the
  budget, a per-junction set would loosen the limit for every junction (to
  0.38 V or more at 20 µA), add over a hundred limits to each request, and
  make the row depend on the netlist's diffusion areas.
- **Justify 0.3 V by hand from `js`, `jss` and `njs`.** Rejected: BSIM4's
  junction temperature equations and per-bin parameters are intricate, and
  the repo's rule is no claim without a testbench. The simulation reproduces
  the model cards' ideality factors, which is the check a hand derivation
  would have needed anyway.
- **Argue from the first iso-current deck.** Rejected: its thin-oxide pfet
  readings were subthreshold current (method note).

## Consequences

- Nothing moves: not the 0.3 V limit, not `DR-008`, not a verdict. The
  limit stays a screening threshold until the operator rules.
- The iso-current bench is reproducible and guarded: `gen_isocurrent.py`
  renders the deck and request from the netlist, `test_gen_isocurrent.py`
  fails when they are stale, and `test_p4a_evidence.py` fails when this
  record's appendix or `DR-011`'s binding corners drift from the committed
  reports.
- #278 (reverse standoff) is not touched.

## Status notes

Proposed. It lands with `DR-011`, whose list it is the arithmetic of.

## Appendix: the iso-current evidence

The output of `python3 sim/unpowered-pad/p4a_isocurrent.py` against the
committed report, held to the evidence by `test_p4a_evidence.py`. The first
table is per junction geometry (`tt` unless a range is given); the second
per junction of `DR-011`'s list, largest first, and leaves out the 12
n-well/p-substrate junctions.

<!-- p4a_isocurrent.py:begin -->
Report `report-isocurrent.json.gz`, status `pass`. V_T = 34.31 mV at 125 °C and 20.09 mV at −40 °C; 0.3 V / V_T(125 °C) = 8.74, exp = 6.27e+03.

| Inst. | Model (L × W µm, nf) | Area µm² | Perim. µm | I at 0.3 V, 125 °C (tt) | 125 °C spread over process | n below / above 0.3 V | I at 0.3 V, −40 °C (tt) | ×I_S at 0.3 V | V at 20 µA, 125 °C | V at 1 µA, 125 °C |
|---|---|---:|---:|---:|---|---|---:|---:|---:|---:|
| j1 | `nfet_01v8` 0.15 × 2.7, nf 3 | 0.522 | 4.76 | 17.4 nA | 16.7 n–18.2 nA | 1.290 / 1.292 | 305 fA | 878 | 0.612 V | 0.479 V |
| j2 | `nfet_01v8` 0.15 × 2.7, nf 3 | 5.742 | 52.36 | 192 nA | 184 n–200 nA | 1.290 / 1.292 | 3.36 pA | 878 | 0.506 V | 0.373 V |
| j3 | `diode_pw2nd_11v0` pad diode | 64 | 32 | 272 nA | 272 n–272 nA | 1.077 / 1.077 | 1.48 pA | 3.36e+03 | 0.459 V | 0.348 V |
| j4 | `esd_nfet_g5v0d10v5` 0.55 × 21.5, nf 1 | 24.94 | 174.32 | 2.19 µA | 2.19 µ–2.19 µA | 1.077 / 1.078 | 1.25 pA | 3.36e+03 | 0.382 V | 0.271 V |
| j5 | `nfet_g5v0d10v5` 0.5 × 10, nf 1 | 2.9 | 20.58 | 188 nA | 188 n–188 nA | 1.077 / 1.077 | 305 fA | 3.36e+03 | 0.472 V | 0.362 V |
| j6 | `nfet_g5v0d10v5` 0.5 × 0.5, nf 1 | 0.145 | 1.58 | 12.9 nA | 12.5 n–13.4 nA | 1.077 / 1.077 | 300 fA | 3.37e+03 | 0.571 V | 0.461 V |
| j7 | `nfet_g5v0d10v5` 1 × 6, nf 1 | 1.74 | 12.58 | 114 nA | 114 n–115 nA | 1.077 / 1.077 | 302 fA | 3.37e+03 | 0.491 V | 0.380 V |
| j8 | `nfet_g5v0d10v5` 1 × 6, nf 1 | 19.14 | 138.38 | 1.26 µA | 1.25 µ–1.26 µA | 1.077 / 1.077 | 3.33 pA | 3.37e+03 | 0.402 V | 0.292 V |
| j9 | `nfet_g5v0d10v5` 0.5 × 1, nf 1 | 0.29 | 2.58 | 22.2 nA | 21.7 n–22.6 nA | 1.077 / 1.077 | 300 fA | 3.37e+03 | 0.551 V | 0.441 V |
| j10 | `nfet_01v8` 0.15 × 0.5, nf 1 | 0.145 | 1.58 | 6.84 nA | 6.58 n–7.09 nA | 1.290 / 1.292 | 302 fA | 878 | 0.653 V | 0.521 V |
| j11 | `nfet_01v8` 0.15 × 5.5, nf 1 | 1.595 | 11.58 | 52.5 nA | 52.2 n–52.7 nA | 1.290 / 1.292 | 314 fA | 878 | 0.563 V | 0.430 V |
| j12 | `pfet_g5v0d10v5` 8 × 0.5, nf 1 | 0.145 | 1.58 | 107 pA | 104 p–111 pA | 1.364 / 1.364 | 300 fA | 607 | 0.868 V | 0.728 V |
| j13 | `pfet_g5v0d10v5` 0.5 × 4, nf 1 | 1.16 | 8.58 | 623 pA | 619 p–627 pA | 1.360 / 1.362 | 300 fA | 620 | 0.784 V | 0.644 V |
| j14 | `pfet_01v8` 0.15 × 3.6, nf 4 | 0.522 | 4.76 | 5.2 nA | 4.4 n–6.33 nA | 1.359 / 1.361 | 301 fA | 623 | 0.685 V | 0.545 V |
| j15 | `pfet_g5v0d10v5` 0.5 × 0.5, nf 1 | 0.145 | 1.58 | 107 pA | 104 p–111 pA | 1.364 / 1.364 | 300 fA | 608 | 0.868 V | 0.728 V |
| j16 | `pfet_01v8` 0.15 × 3.6, nf 4 | 5.742 | 52.36 | 57.2 nA | 48.4 n–69.7 nA | 1.359 / 1.361 | 3.3 pA | 623 | 0.573 V | 0.433 V |
| j17 | `pfet_g5v0d10v5` 1 × 12.8, nf 2 | 3.712 | 26.76 | 1.95 nA | 1.95 n–1.96 nA | 1.359 / 1.362 | 302 fA | 621 | 0.731 V | 0.591 V |
| j18 | `pfet_g5v0d10v5` 1 × 12.8, nf 2 | 40.832 | 294.36 | 21.5 nA | 21.4 n–21.6 nA | 1.359 / 1.362 | 3.33 pA | 621 | 0.619 V | 0.479 V |
| j19 | `pfet_g5v0d10v5` 0.5 × 2, nf 1 | 0.58 | 4.58 | 328 pA | 325 p–332 pA | 1.361 / 1.362 | 300 fA | 617 | 0.814 V | 0.675 V |
| j20 | `pfet_g5v0d10v5` 0.5 × 20, nf 1 | 5.8 | 40.58 | 2.98 nA | 2.98 n–2.98 nA | 1.359 / 1.362 | 302 fA | 622 | 0.711 V | 0.571 V |
| j21 | `pfet_01v8` 0.15 × 3.6, nf 4 | 0.783 | 7.14 | 15.8 nA | 15 n–16.9 nA | 1.359 / 1.362 | 302 fA | 622 | 0.633 V | 0.494 V |
| j22 | `pfet_g5v0d10v5` 1 × 12.8, nf 2 | 1.856 | 13.38 | 607 pA | 599 p–614 pA | 1.360 / 1.362 | 302 fA | 620 | 0.785 V | 0.646 V |
| j23 | `pfet_01v8` 0.15 × 3.6, nf 4 | 8.613 | 78.54 | 173 nA | 165 n–186 nA | 1.359 / 1.362 | 3.33 pA | 622 | 0.521 V | 0.382 V |
| j24 | `pfet_g5v0d10v5` 1 × 12.8, nf 2 | 20.416 | 147.18 | 6.68 nA | 6.59 n–6.76 nA | 1.360 / 1.362 | 3.33 pA | 620 | 0.674 V | 0.534 V |
| j25 | `pfet_01v8` 0.15 × 1, nf 1 | 0.29 | 2.58 | 7.03 nA | 6.79 n–7.31 nA | 1.359 / 1.362 | 301 fA | 622 | 0.671 V | 0.531 V |
| j26 | `pfet_01v8` 0.15 × 11, nf 2 | 1.595 | 11.58 | 2.76 nA | 2.23 n–3.33 nA | 1.359 / 1.361 | 298 fA | 622 | 0.715 V | 0.575 V |

Modelled junctions: 106; not modelled (n-well/p-substrate, no element in the sky130 subcircuits): 12.

| Junction | Class | Probe | Geometries | I at 0.3 V, 125 °C (tt) | Share of the 20 µA budget |
|---|---|---|---|---:|---:|
| `vssio` – `padn` | n+/p-substrate | `ja_nsub_padn` | j1, j2, j3, j4 | 2.67 µA | 13.3% |
| `vssio` – `padp` | n+/p-substrate | `ja_nsub_padp` | j1, j2, j3, j4 | 2.67 µA | 13.3% |
| `vssio` – `xtb.xdrv.xsl_main.bot` | n+/p-substrate | `ja_main_mbn` | j2, j6, j8 | 1.46 µA | 7.31% |
| `vssio` – `xtb.xpre.in_3nma` | n+/p-substrate | `ja_ntgn_nm_nma` | j11, j5 | 240 nA | 1.2% |
| `vssio` – `xtb.xpre.in_3nmb` | n+/p-substrate | `ja_ntgn_nm_nmb` | j11, j5 | 240 nA | 1.2% |
| `vssio` – `xtb.xpre.in_3pma` | n+/p-substrate | `ja_tgn_m_pma` | j11, j5 | 240 nA | 1.2% |
| `vssio` – `xtb.xpre.in_3pmb` | n+/p-substrate | `ja_tgn_m_pmb` | j11, j5 | 240 nA | 1.2% |
| `vssio` – `xtb.xpre.in_3nea` | n+/p-substrate | `ja_ntgn_nx_nea` | j10, j5 | 195 nA | 0.974% |
| `vssio` – `xtb.xpre.in_3neb` | n+/p-substrate | `ja_ntgn_nx_neb` | j10, j5 | 195 nA | 0.974% |
| `vssio` – `xtb.xpre.in_3pea` | n+/p-substrate | `ja_tgn_e_pea` | j10, j5 | 195 nA | 0.974% |
| `vssio` – `xtb.xpre.in_3peb` | n+/p-substrate | `ja_tgn_e_peb` | j10, j5 | 195 nA | 0.974% |
| `vssio` – `xtb.gna` | n+/p-substrate | `ja_ntgn_nm_gna` | j5 | 188 nA | 0.94% |
| `vssio` – `xtb.gnb` | n+/p-substrate | `ja_ntgn_nm_gnb` | j5 | 188 nA | 0.94% |
| `vssio` – `xtb.gpa` | n+/p-substrate | `ja_tgn_m_gpa` | j5 | 188 nA | 0.94% |
| `vssio` – `xtb.gpb` | n+/p-substrate | `ja_tgn_m_gpb` | j5 | 188 nA | 0.94% |
| `vssio` – `xtb.xna` | n+/p-substrate | `ja_ntgn_nx_xna` | j5 | 188 nA | 0.94% |
| `vssio` – `xtb.xnb` | n+/p-substrate | `ja_ntgn_nx_xnb` | j5 | 188 nA | 0.94% |
| `vssio` – `xtb.xpa` | n+/p-substrate | `ja_tgn_e_xpa` | j5 | 188 nA | 0.94% |
| `vssio` – `xtb.xpb` | n+/p-substrate | `ja_tgn_e_xpb` | j5 | 188 nA | 0.94% |
| `xtb.xdrv.xsl_main.top` – `xtb.xdrv.xsl_main.well` | p+/n-well | `ja_main_msp_s` | j12, j23 | 173 nA | 0.867% |
| `vssio` – `xtb.xdrv.xsl_e0.bot` | n+/p-substrate | `ja_e0_mbn` | j1, j6, j7 | 145 nA | 0.723% |
| `vssio` – `xtb.xdrv.xsl_e1a.bot` | n+/p-substrate | `ja_e1a_mbn` | j1, j6, j7 | 145 nA | 0.723% |
| `vssio` – `xtb.xdrv.xsl_e1b.bot` | n+/p-substrate | `ja_e1b_mbn` | j1, j6, j7 | 145 nA | 0.723% |
| `padn` – `xtb.xdrv.xsl_main.well` | p+/n-well | `ja_main_mspb_d` | j12, j13, j15, j16 | 58 nA | 0.29% |
| `padp` – `xtb.xdrv.xsl_main.well` | p+/n-well | `ja_main_mspa_d` | j12, j13, j15, j16 | 58 nA | 0.29% |
| `vssio` – `xtb.xpre.gie` | n+/p-substrate | `ja_gie_nsub` | j9 | 22.2 nA | 0.111% |
| `vssio` – `xtb.xpre.gim` | n+/p-substrate | `ja_gim_nsub` | j9 | 22.2 nA | 0.111% |
| `vssio` – `xtb.xpre.gin` | n+/p-substrate | `ja_gin_nsub` | j9 | 22.2 nA | 0.111% |
| `vssio` – `xtb.xpre.gix` | n+/p-substrate | `ja_gix_nsub` | j9 | 22.2 nA | 0.111% |
| `vddio` – `xtb.xdrv.xsl_main.xmpw` | p+/n-well | `ja_mpx_v_main` | j15, j18 | 21.6 nA | 0.108% |
| `xtb.xdrv.xsl_e0.top` – `xtb.xdrv.xsl_e0.well` | p+/n-well | `ja_e0_msp_s` | j12, j21 | 15.9 nA | 0.0793% |
| `xtb.xdrv.xsl_e1a.top` – `xtb.xdrv.xsl_e1a.well` | p+/n-well | `ja_e1a_msp_s` | j12, j21 | 15.9 nA | 0.0793% |
| `xtb.xdrv.xsl_e1b.top` – `xtb.xdrv.xsl_e1b.well` | p+/n-well | `ja_e1b_msp_s` | j12, j21 | 15.9 nA | 0.0793% |
| `vssio` – `xtb.xdrv.xsl_e0.nbr` | n+/p-substrate | `ja_e0_nbr` | j6 | 12.9 nA | 0.0647% |
| `vssio` – `xtb.xdrv.xsl_e1a.nbr` | n+/p-substrate | `ja_e1a_nbr` | j6 | 12.9 nA | 0.0647% |
| `vssio` – `xtb.xdrv.xsl_e1b.nbr` | n+/p-substrate | `ja_e1b_nbr` | j6 | 12.9 nA | 0.0647% |
| `vssio` – `xtb.xdrv.xsl_main.nbr` | n+/p-substrate | `ja_main_nbr` | j6 | 12.9 nA | 0.0647% |
| `xtb.xpre.in_3nea` – `vccd` | p+/n-well | `ja_pre_xna` | j25 | 7.03 nA | 0.0351% |
| `xtb.xpre.in_3neb` – `vccd` | p+/n-well | `ja_pre_xnb` | j25 | 7.03 nA | 0.0351% |
| `xtb.xpre.in_3pea` – `vccd` | p+/n-well | `ja_pre_xpa` | j25 | 7.03 nA | 0.0351% |
| `xtb.xpre.in_3peb` – `vccd` | p+/n-well | `ja_pre_xpb` | j25 | 7.03 nA | 0.0351% |
| `xtb.xdrv.xsl_main.top` – `xtb.xdrv.xsl_main.xmpw` | p+/n-well | `ja_mpx_t_main` | j15, j24 | 6.78 nA | 0.0339% |
| `padn` – `xtb.xdrv.xsl_e0.well` | p+/n-well | `ja_e0_mspb_d` | j12, j13, j14, j15 | 6.04 nA | 0.0302% |
| `padn` – `xtb.xdrv.xsl_e1a.well` | p+/n-well | `ja_e1a_mspb_d` | j12, j13, j14, j15 | 6.04 nA | 0.0302% |
| `padn` – `xtb.xdrv.xsl_e1b.well` | p+/n-well | `ja_e1b_mspb_d` | j12, j13, j14, j15 | 6.04 nA | 0.0302% |
| `padp` – `xtb.xdrv.xsl_e0.well` | p+/n-well | `ja_e0_mspa_d` | j12, j13, j14, j15 | 6.04 nA | 0.0302% |
| `padp` – `xtb.xdrv.xsl_e1a.well` | p+/n-well | `ja_e1a_mspa_d` | j12, j13, j14, j15 | 6.04 nA | 0.0302% |
| `padp` – `xtb.xdrv.xsl_e1b.well` | p+/n-well | `ja_e1b_mspa_d` | j12, j13, j14, j15 | 6.04 nA | 0.0302% |
| `xtb.gna` – `xtb.xpre.pwn` | p+/n-well | `ja_ntg_nm_gna` | j15, j20 | 3.09 nA | 0.0154% |
| `xtb.gnb` – `xtb.xpre.pwn` | p+/n-well | `ja_ntg_nm_gnb` | j15, j20 | 3.09 nA | 0.0154% |
| `xtb.gpa` – `xtb.xpre.pwm` | p+/n-well | `ja_tg_m_gpa` | j15, j20 | 3.09 nA | 0.0154% |
| `xtb.gpb` – `xtb.xpre.pwm` | p+/n-well | `ja_tg_m_gpb` | j15, j20 | 3.09 nA | 0.0154% |
| `xtb.xna` – `xtb.xpre.pwx` | p+/n-well | `ja_ntg_nx_xna` | j15, j20 | 3.09 nA | 0.0154% |
| `xtb.xnb` – `xtb.xpre.pwx` | p+/n-well | `ja_ntg_nx_xnb` | j15, j20 | 3.09 nA | 0.0154% |
| `xtb.xpa` – `xtb.xpre.pwe` | p+/n-well | `ja_tg_e_xpa` | j15, j20 | 3.09 nA | 0.0154% |
| `xtb.xpb` – `xtb.xpre.pwe` | p+/n-well | `ja_tg_e_xpb` | j15, j20 | 3.09 nA | 0.0154% |
| `xtb.xpre.in_3nea` – `xtb.xpre.pwx` | p+/n-well | `ja_ntg_nx_nea` | j20 | 2.98 nA | 0.0149% |
| `xtb.xpre.in_3neb` – `xtb.xpre.pwx` | p+/n-well | `ja_ntg_nx_neb` | j20 | 2.98 nA | 0.0149% |
| `xtb.xpre.in_3nma` – `xtb.xpre.pwn` | p+/n-well | `ja_ntg_nm_nma` | j20 | 2.98 nA | 0.0149% |
| `xtb.xpre.in_3nmb` – `xtb.xpre.pwn` | p+/n-well | `ja_ntg_nm_nmb` | j20 | 2.98 nA | 0.0149% |
| `xtb.xpre.in_3pea` – `xtb.xpre.pwe` | p+/n-well | `ja_tg_e_pea` | j20 | 2.98 nA | 0.0149% |
| `xtb.xpre.in_3peb` – `xtb.xpre.pwe` | p+/n-well | `ja_tg_e_peb` | j20 | 2.98 nA | 0.0149% |
| `xtb.xpre.in_3pma` – `xtb.xpre.pwm` | p+/n-well | `ja_tg_m_pma` | j20 | 2.98 nA | 0.0149% |
| `xtb.xpre.in_3pmb` – `xtb.xpre.pwm` | p+/n-well | `ja_tg_m_pmb` | j20 | 2.98 nA | 0.0149% |
| `xtb.xpre.in_3nma` – `vccd` | p+/n-well | `ja_pre_gna` | j26 | 2.76 nA | 0.0138% |
| `xtb.xpre.in_3nmb` – `vccd` | p+/n-well | `ja_pre_gnb` | j26 | 2.76 nA | 0.0138% |
| `xtb.xpre.in_3pma` – `vccd` | p+/n-well | `ja_pre_gpa` | j26 | 2.76 nA | 0.0138% |
| `xtb.xpre.in_3pmb` – `vccd` | p+/n-well | `ja_pre_gpb` | j26 | 2.76 nA | 0.0138% |
| `vddio` – `xtb.xdrv.xsl_e0.xmpw` | p+/n-well | `ja_mpx_v_e0` | j15, j17 | 2.06 nA | 0.0103% |
| `vddio` – `xtb.xdrv.xsl_e1a.xmpw` | p+/n-well | `ja_mpx_v_e1a` | j15, j17 | 2.06 nA | 0.0103% |
| `vddio` – `xtb.xdrv.xsl_e1b.xmpw` | p+/n-well | `ja_mpx_v_e1b` | j15, j17 | 2.06 nA | 0.0103% |
| `xtb.xdrv.xsl_e0.top` – `xtb.xdrv.xsl_e0.xmpw` | p+/n-well | `ja_mpx_t_e0` | j15, j22 | 714 pA | 0.00357% |
| `xtb.xdrv.xsl_e1a.top` – `xtb.xdrv.xsl_e1a.xmpw` | p+/n-well | `ja_mpx_t_e1a` | j15, j22 | 714 pA | 0.00357% |
| `xtb.xdrv.xsl_e1b.top` – `xtb.xdrv.xsl_e1b.xmpw` | p+/n-well | `ja_mpx_t_e1b` | j15, j22 | 714 pA | 0.00357% |
| `xtb.gpa` – `xtb.xdrv.xsl_main.well` | p+/n-well | `ja_main_mgta_d` | j13 | 623 pA | 0.00312% |
| `xtb.gpb` – `xtb.xdrv.xsl_main.well` | p+/n-well | `ja_main_mgtb_d` | j13 | 623 pA | 0.00312% |
| `xtb.xpa` – `xtb.xdrv.xsl_e0.well` | p+/n-well | `ja_e0_mgta_d` | j13 | 623 pA | 0.00312% |
| `xtb.xpa` – `xtb.xdrv.xsl_e1a.well` | p+/n-well | `ja_e1a_mgta_d` | j13 | 623 pA | 0.00312% |
| `xtb.xpa` – `xtb.xdrv.xsl_e1b.well` | p+/n-well | `ja_e1b_mgta_d` | j13 | 623 pA | 0.00312% |
| `xtb.xpb` – `xtb.xdrv.xsl_e0.well` | p+/n-well | `ja_e0_mgtb_d` | j13 | 623 pA | 0.00312% |
| `xtb.xpb` – `xtb.xdrv.xsl_e1a.well` | p+/n-well | `ja_e1a_mgtb_d` | j13 | 623 pA | 0.00312% |
| `xtb.xpb` – `xtb.xdrv.xsl_e1b.well` | p+/n-well | `ja_e1b_mgtb_d` | j13 | 623 pA | 0.00312% |
| `xtb.xdrv.xsl_e0.bot` – `xtb.xdrv.xsl_e0.well` | p+/n-well | `ja_e0_mbta_d` | j12, j19 | 436 pA | 0.00218% |
| `xtb.xdrv.xsl_e1a.bot` – `xtb.xdrv.xsl_e1a.well` | p+/n-well | `ja_e1a_mbta_d` | j12, j19 | 436 pA | 0.00218% |
| `xtb.xdrv.xsl_e1b.bot` – `xtb.xdrv.xsl_e1b.well` | p+/n-well | `ja_e1b_mbta_d` | j12, j19 | 436 pA | 0.00218% |
| `xtb.xdrv.xsl_main.bot` – `xtb.xdrv.xsl_main.well` | p+/n-well | `ja_main_mbta_d` | j12, j19 | 436 pA | 0.00218% |
| `xtb.gna` – `xtb.xdrv.xsl_main.well` | p+/n-well | `ja_main_mgna_d` | j19 | 328 pA | 0.00164% |
| `xtb.gnb` – `xtb.xdrv.xsl_main.well` | p+/n-well | `ja_main_mgnb_d` | j19 | 328 pA | 0.00164% |
| `xtb.xna` – `xtb.xdrv.xsl_e0.well` | p+/n-well | `ja_e0_mgna_d` | j19 | 328 pA | 0.00164% |
| `xtb.xna` – `xtb.xdrv.xsl_e1a.well` | p+/n-well | `ja_e1a_mgna_d` | j19 | 328 pA | 0.00164% |
| `xtb.xna` – `xtb.xdrv.xsl_e1b.well` | p+/n-well | `ja_e1b_mgna_d` | j19 | 328 pA | 0.00164% |
| `xtb.xnb` – `xtb.xdrv.xsl_e0.well` | p+/n-well | `ja_e0_mgnb_d` | j19 | 328 pA | 0.00164% |
| `xtb.xnb` – `xtb.xdrv.xsl_e1a.well` | p+/n-well | `ja_e1a_mgnb_d` | j19 | 328 pA | 0.00164% |
| `xtb.xnb` – `xtb.xdrv.xsl_e1b.well` | p+/n-well | `ja_e1b_mgnb_d` | j19 | 328 pA | 0.00164% |
| `vccd` – `xtb.xdrv.xsl_e0.well` | p+/n-well | `ja_e0_mwv_s` | j15 | 107 pA | 0.000537% |
| `vccd` – `xtb.xdrv.xsl_e1a.well` | p+/n-well | `ja_e1a_mwv_s` | j15 | 107 pA | 0.000537% |
| `vccd` – `xtb.xdrv.xsl_e1b.well` | p+/n-well | `ja_e1b_mwv_s` | j15 | 107 pA | 0.000537% |
| `vccd` – `xtb.xdrv.xsl_main.well` | p+/n-well | `ja_main_mwv_s` | j15 | 107 pA | 0.000537% |
| `vccd` – `xtb.xpre.pwe` | p+/n-well | `ja_pwe_vccd` | j15 | 107 pA | 0.000537% |
| `vccd` – `xtb.xpre.pwm` | p+/n-well | `ja_pwm_vccd` | j15 | 107 pA | 0.000537% |
| `vccd` – `xtb.xpre.pwn` | p+/n-well | `ja_pwn_vccd` | j15 | 107 pA | 0.000537% |
| `vccd` – `xtb.xpre.pwx` | p+/n-well | `ja_pwx_vccd` | j15 | 107 pA | 0.000537% |
| `xtb.xpre.gie` – `xtb.xpre.pwe` | p+/n-well | `ja_gie_pwe` | j15 | 107 pA | 0.000537% |
| `xtb.xpre.gim` – `xtb.xpre.pwm` | p+/n-well | `ja_gim_pwm` | j15 | 107 pA | 0.000537% |
| `xtb.xpre.gin` – `xtb.xpre.pwn` | p+/n-well | `ja_gin_pwn` | j15 | 107 pA | 0.000537% |
| `xtb.xpre.gix` – `xtb.xpre.pwx` | p+/n-well | `ja_gix_pwx` | j15 | 107 pA | 0.000537% |

exp(0.3 V / (n V_T)) at 125 °C by ideality: n+/p-substrate, n = 1.077: 3.35e+03, nfet_01v8 drain/source, n = 1.293: 866, p+/n-well, n = 1.363: 610, n = 1: 6.27e+03.

On the single exponential through each junction's 0.3 V reading, the bias at which it carries the 20 µA budget is 0.382–0.868 V and the bias at which it carries 1 µA is 0.271–0.728 V. Junctions above 1 µA at 0.3 V: j4, j8; above the budget at 0.3 V: none.

Largest single junction at the limit: 2.19 µA (11% of the budget); largest node pair 2.67 µA (13.3%); sum over every modelled pair 11.1 µA (0.56 × the budget); pairs above the budget on their own: 0.
<!-- p4a_isocurrent.py:end -->
