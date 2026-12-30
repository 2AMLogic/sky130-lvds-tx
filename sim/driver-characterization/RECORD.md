# Driver differential swing (E1) and common-mode (E2, D2) coverage by load

> **Generated file — do not edit by hand.** Regenerate from a clean checkout with:
> ```bash
> python3 sim/driver-characterization/summarize_coverage.py
> ```
> Verify byte-identical reproducibility and load-validation regressions with:
> ```bash
> python3 sim/driver-characterization/summarize_coverage.py --check
> python3 -m unittest discover -s sim/driver-characterization
> ```

**Simulated, not measured.** Every figure below is extracted mechanically from committed ngspice reports, SPICE decks, requests, and records in this repository. All threshold comparisons are **provisional** against `spec/target-spec.md`, whose status is **`PROPOSED — not ratified`**. This table establishes a reproducible baseline across loads and revisions for T1 item 8 planning and #166 driver sizing; it closes no spec row and makes no T1 item 8 signoff or manifest citation claim.

## Provisional target-spec rows joined here

| Spec row | Parameter | Provisional target (`spec/target-spec.md`) | Verification & grid | Status in this baseline |
|---|---|---|---|---|
| **E1** | Differential output voltage `V_OD` (into 100 Ω diff) | `0.247–0.454 V` (nominal `0.350 V`, follows TIA/EIA-644; **provisional**) | Simulated DC/transient at the pad, G75 + local-mismatch MC (statistical) | DC fails `15 / 75` corners (latest pad-loaded DC, 0 missing); transient static `V_OD` missing; MC missing |
| **E2** | Output common mode `V_OS` (into 100 Ω diff) | `1.125–1.375 V` window; `1.175–1.325 V` regulation target (follows TIA/EIA-644; **provisional**) | Simulated DC/transient at the pad, G75 + local-mismatch MC (statistical) | DC fails `13 / 75` corners (0 missing); transient static `V_OS` missing; MC missing |
| **D2** | Common-mode feedback (CMFB) | `V_OS` within `1.175–1.325 V` at 1 Gb/s or `1.125–1.375 V` at 400 Mb/s, with loop phase margin `≥ 45°` at both rates (**provisional**) | Simulated AC loop gain + transient + offset under G75 + MC (statistical) | DC regulation band fails `13 / 75` corners (0 missing). AC loop gain & phase margin missing. MC missing |
| **E6** | Small-signal differential output impedance, at the V_OS window | `≥ 2 kΩ` (load error ≤ 5 %); fallback `≥ 1 kΩ` (**provisional**) | Simulated AC, G75 (deterministic) | `rout` 444/450 qualified, 424 pass at 2 kΩ, 20 below 2 kΩ, 0 below 1 kΩ, 6 unqualified (affected corners `ss/VVCCD=1.980_VVDDIO=2.970V/-40C`, `sf/VVCCD=1.620_VVDDIO=2.970V/-40C`). `zout` 444/450 qualified, 414 pass at 2 kΩ, 30 below 2 kΩ, 0 below 1 kΩ, 6 unqualified (affected corners `ss/VVCCD=1.980_VVDDIO=2.970V/-40C`, `sf/VVCCD=1.620_VVDDIO=2.970V/-40C`). E6 remains open. 75 of 75 conditions, `sim/driver-zout-short/results/report.json.gz` |
| **E7** | Output short-circuit current, no device over its rating | either output to ground `abs(I) ≤ 24 mA`; outputs together `abs(I) ≤ 12 mA`; thin-oxide terminal pairs `≤ 1.98 V`, `*_g5v0d10v5` within the PDK documentation's ranges (**provisional**) | Simulated DC, both shorts, G75 (deterministic) | load kept: ground-short current `300 / 300` pass, together `150 / 150`; partner open: ground-short current `300 / 300` pass. Stress, load kept: thin-oxide `1350 / 1350` / `1350 / 1350` pass; partner open: thin-oxide `600 / 900` / `450 / 900` pass; 75 of 75 conditions, `sim/driver-zout-short/results/report-short.json.gz` |
| *Context: E4 dynamic / E9 / P1 / P4* | Dynamic `V_OS(PP)`, PRBS-7 eye height `m_eye_h_v`, pad shunt/capacitance | `V_OS(PP) ≤ 0.150 V`; `E9 ≥ 0.150 V` (1 Gb/s) / `0.120 V` (400 Mb/s); `P1 ≤ 2.0 pF`; `P4 ≤ ±20 µA` (**provisional**) | Distinct measurement definitions from static E1/E2; kept separate below | `V_OS(PP)` fails `75 / 75` (r2, 1 Gb/s); `E9` height fails `2 / 75` (r2, 1 Gb/s) / `3 / 75` (r3, 1 Gb/s at 360 ps); `pad-dc` passes `15 / 15` (E1/E2/D2 inapplicable) |

DC grades span both data states. A corner fails if either state fails and passes only when both pass.

## Working-tree design revisions vs recorded artifacts

| Design netlist | Recorded DUT SHA-256 prefix | Current? |
|---|---|---|
| `design/driver/driver.spice` | `a8972a3e2c18` (#193 DC) | **No (historical)** |
| `design/lvds_tx_analog.spice` | `1885eec57623` (r3 transient) | **No (historical)** |
| `design/lvds_tx_analog.spice` | `b90b61fd221b` (r2 transient) | **No (historical)** |
| `design/pad_cell/pad_cell.spice` | `11be4ca2e27e` (pad-only) | **Yes** |

## Nominal pad-loaded DC cross-check (`tt`, 27 °C, VCCD 1.80 V, VDDIO 3.30 V)

Cross-checked directly against the raw pad-loaded DC report `sim/driver-dc/results/issue-193-regression/report.json` (`driver.spice` `a8972a3e2c18`, `pad_cell.spice` `11be4ca2e27e`, 100 Ω differential):

| Spec row | Measurement | State | Corner | Raw report value | Provisional limit | Graded status | Source report path |
|---|---|---|---|---|---|---|---|
| E1 | `v_od_1` | state 1 | `tt/VVCCD=1.800_VVDDIO=3.300V/27C` | **0.3499787 V** | 0.247-0.454 V (provisional) | `pass` | `sim/driver-dc/results/issue-193-regression/report.json` |
| E2 | `v_os_1` | state 1 | `tt/VVCCD=1.800_VVDDIO=3.300V/27C` | **1.253748 V** | 1.125-1.375 V (provisional) | `pass` | `sim/driver-dc/results/issue-193-regression/report.json` |
| D2 (DC band) | `v_os_reg_1` | state 1 | `tt/VVCCD=1.800_VVDDIO=3.300V/27C` | **1.253748 V** | 1.175-1.325 V (provisional) | `pass` | `sim/driver-dc/results/issue-193-regression/report.json` |

## Comparable-group overview (separated by attachment, termination, rate, phase, and revision)

| Group | Domain | Attachment | Load | Rate / mode | Design revision | Report status & missing count | Source path |
|---|---|---|---|---|---|---|---|
| Core-only DC (100 Ω diff, pre-#116 baseline) | DC (op) | core-only | 100 Ω differential (core driver outputs, no pad_cell) | static DC (state 1 & state 0, EM0=EM1=0) | design/driver/driver.spice `5f008c909faf` (deck `4e747a4881b5`, job `klt-sim-b415b94ced6d`) | `fail` (51P / 24F / 0E / 0I; 0 missing meas) | `sim/driver-dc/RECORD.md` |
| Pad-loaded DC (100 Ω diff, #116 pre-XMQT/XMPW baseline) | DC (op) | pad-loaded | 100 Ω differential + 4× pad_cell (shunt-only) | static DC (state 1 & state 0, EM0=EM1=0) | design/driver/driver.spice `5f008c909faf`, pad_cell `11be4ca2e27e` (job `klt-sim-0dc289f63be9`) | `fail` (51P / 24F / 0E / 0I; 0 missing meas) | `sim/driver-dc/results/report.json.gz` |
| Pad-loaded DC (100 Ω diff, #178 XMQT/XMPW pre-rewiring) | DC (op) | pad-loaded | 100 Ω differential + 4× pad_cell (shunt-only) | static DC (state 1 & state 0, EM0=EM1=0) | design/driver/driver.spice `7f862a88ce15`, pad_cell `11be4ca2e27e` (job `klt-sim-ae89befc54f3`) | `fail` (51P / 24F / 0E / 0I; 0 missing meas) | `sim/driver-dc/results/issue-178-regression/report.json` |
| Pad-loaded DC (100 Ω diff, #193 latest committed DC run) | DC (op) | pad-loaded | 100 Ω differential + 4× pad_cell (shunt-only) | static DC (state 1 & state 0, EM0=EM1=0) | design/driver/driver.spice `a8972a3e2c18`, pad_cell `11be4ca2e27e` (job `klt-sim-fe3f223d7a67`) | `fail` (51P / 24F / 0E / 0I; 0 missing meas) | `sim/driver-dc/results/issue-193-regression/report.json` |
| Pad-loaded Transient 1 Gb/s (100 Ω diff + 1.0 pF/pad, r2 pre-isolation) | Transient (PRBS-7) | pad-loaded | 100 Ω differential + 1 pF/pad (pad-loaded via lvds_tx_analog) | 1 Gb/s PRBS-7, UI=1.0 ns, 360 ps phase, G75 | design/lvds_tx_analog.spice `b90b61fd221b` (commit `e27999f`, pre-isolation, pre-#166, job `klt-sim-4df82c75d805`) | `error` (0P / 41F / 34E / 0I; 621 missing meas) | `sim/driver-tran/results/r2/fleet-attempt/report-1g.json.gz` (step `seq`) |
| Pad-loaded Transient 400 Mb/s (100 Ω diff + 1.0 pF/pad, r2 pre-isolation) | Transient (PRBS-7) | pad-loaded | 100 Ω differential + 1 pF/pad (pad-loaded via lvds_tx_analog) | 400 Mb/s PRBS-7, UI=2.5 ns, 360 ps phase, G75 | design/lvds_tx_analog.spice `b90b61fd221b` (commit `e27999f`, pre-isolation, pre-#166, job `klt-sim-1f98a90710b4`) | `error` (0P / 39F / 36E / 0I; 1373 missing meas) | `sim/driver-tran/results/r2/fleet-attempt/report-400m.json.gz` (step `seq`) |
| Pad-loaded Transient 400 Mb/s Control Reference (100 Ω diff + 2.0 pF/pad) | Transient (PRBS-7) | pad-loaded | 100 Ω differential + 2 pF/pad (pad-loaded via lvds_tx_analog) [NON-DESIGN CONTROL LOAD] | 400 Mb/s PRBS-7, nominal TT/27C/1.80V/3.30V only (control reference) | design/lvds_tx_analog.spice `b90b61fd221b` (commit `e27999f`, pre-isolation, pre-#166, job `klt-sim-3c3a4015e044`) | `error` (0P / 0F / 1E / 0I; 5 missing meas) | `sim/driver-tran/results/r2/fleet-attempt/report-control.json.gz` (step `ref`) |
| Pad-loaded Transient 400 Mb/s Negative Control (100 Ω diff + 22.0 pF/pad) | Transient (PRBS-7) | pad-loaded | 100 Ω differential + 22 pF/pad (pad-loaded via lvds_tx_analog) [NON-DESIGN CONTROL LOAD] | 400 Mb/s PRBS-7, nominal TT/27C/1.80V/3.30V only (22 pF slow-edge control) | design/lvds_tx_analog.spice `b90b61fd221b` (commit `e27999f`, pre-isolation, pre-#166, job `klt-sim-3c3a4015e044`) | `error` (0P / 0F / 1E / 0I; 0 missing meas) | `sim/driver-tran/results/r2/fleet-attempt/report-control.json.gz` (step `ctl`) |
| Pad-loaded Transient 1 Gb/s (100 Ω diff + 1.0 pF/pad, r3 isolation 360 ps) | Transient (PRBS-7) | pad-loaded | 100 Ω differential + 1 pF/pad (pad-loaded via lvds_tx_analog) | 1 Gb/s PRBS-7, UI=1.0 ns, fixed 360 ps phase, G75 | design/lvds_tx_analog.spice `1885eec57623` (commit `45ebd2d`, DR-010 isolation gates, pre-#166, job `klt-sim-23c387e2a2b9`) | `error` (0P / 41F / 34E / 0I; 630 missing meas) | `sim/driver-tran/results/r3-isolation/report-1g.json.gz` (step `seq`) |
| Pad-loaded Transient 1 Gb/s (100 Ω diff + 1.0 pF/pad, r3 isolation 409 ps) | Transient (PRBS-7) | pad-loaded | 100 Ω differential + 1 pF/pad (pad-loaded via lvds_tx_analog) | 1 Gb/s PRBS-7, UI=1.0 ns, re-centred 409 ps phase, G75 | design/lvds_tx_analog.spice `1885eec57623` (commit `45ebd2d`, DR-010 isolation gates, pre-#166, job `klt-sim-a9eacf891cfa`) | `error` (0P / 41F / 34E / 0I; 630 missing meas) | `sim/driver-tran/results/r3-isolation/rephase-409ps/report-1g.json.gz` (step `seq`) |
| Pad-only DC/AC shunt & capacitance probe (no 100 Ω load, no driver) | DC (op) + AC (1 MHz) | pad-only | no 100 Ω termination (VPAD directly drives single pad_cell to VSSIO, gmin=1e-15) | 15 corners (5 process × 3 temp, novdd) | design/pad_cell/pad_cell.spice `11be4ca2e27e` (job `klt-sim-8cfc383887b1`) | `pass` (15P / 0F / 0E / 0I; 0 missing meas) | `sim/pad-dc/results/report.json.gz` |
| Output impedance, E6 (100 Ω diff + 4× pad_cell, 1 µA differential AC at 1 MHz, V_OS swept by VCMREF) | AC (1 MHz) + 20 µs transient | pad-loaded | 100 Ω differential + 4× pad_cell (shunt-only) | static, 1 µA differential AC at 1 MHz, VCMREF 1.125/1.25/1.375 V; 75 of 75 G75 conditions | design/driver/driver.spice `4bb17385ec8a`, pad_cell `11be4ca2e27e` (batch backend) | `fail` (65P / 10F / 0E / 0I; 0 missing meas) | `sim/driver-zout-short/results/report.json.gz` |
| Short-circuit current and device stress, E7 (five shorts × two states, pad cells attached) | DC (op) | pad-loaded | 100 Ω differential + 4× pad_cell per loaded instance; none for the partner-open instances | static op, 10 instances: OUTP/OUTN to ground with load kept, outputs together, OUTP/OUTN to ground with partner open; 75 of 75 G75 conditions | design/driver/driver.spice `4bb17385ec8a`, pad_cell `11be4ca2e27e` (batch backend) | `fail` (0P / 75F / 0E / 0I; 0 missing meas) | `sim/driver-zout-short/results/report-short.json.gz` |

## Extrema and pass/fail/missing breakdown by comparable group

### Core-only DC (100 Ω diff, pre-#116 baseline)

- **Attachment / Load**: `core-only` — 100 Ω differential (core driver outputs, no pad_cell)
- **Rate / Mode**: static DC (state 1 & state 0, EM0=EM1=0)
- **Design revision**: design/driver/driver.spice `5f008c909faf` (deck `4e747a4881b5`, job `klt-sim-b415b94ced6d`) (historical)
- **Source**: `sim/driver-dc/RECORD.md`
- **E1/E2/D2 applicability**: Applicable (DC deterministic half only; core-only without pad_cell; no MC, no D2 AC)
- **Record note**: Original core-only G75 table (lines 381-457, 0.1 mV printed precision). `sim/driver-dc/results/report.json.gz` was overwritten in #116 (`811507e`) by the pad-loaded run (`klt-sim-0dc289f63be9`), so no core-only raw JSON report remains in the working tree.

| Spec row | Quantity | Definition | Provisional limit | Minimum (value, unit, corner, state/sample) | Maximum (value, unit, corner, state/sample) | Pass / Fail / Missing |
|---|---|---|---|---|---|---|
| E1 | `v_od_1` | static differential voltage v(outp1)-v(outn1), state 1 (0.1 mV table precision in RECORD.md) | 0.247-0.454 V (provisional) | 0.1171 V @ `sf/VVCCD=1.980_VVDDIO=2.970V/-40C` (state 1) | 0.3683 V @ `ss/VVCCD=1.620_VVDDIO=3.630V/-40C` (state 1) | 60 pass / 15 fail / 0 missing |
| E1 | `v_od_0` | static differential voltage v(outn0)-v(outp0), state 0 (0.1 mV table precision in RECORD.md) | 0.247-0.454 V (provisional) | 0.1171 V @ `sf/VVCCD=1.980_VVDDIO=2.970V/-40C` (state 0) | 0.3683 V @ `ss/VVCCD=1.620_VVDDIO=3.630V/-40C` (state 0) | 60 pass / 15 fail / 0 missing |
| E2 | `v_os_1` | static output common mode (v(outp1)+v(outn1))/2, state 1 (0.1 mV table precision in RECORD.md) | 1.125-1.375 V (provisional) | 1.2471 V @ `ff/VVCCD=1.980_VVDDIO=3.630V/-40C` (state 1) | 2.5929 V @ `fs/VVCCD=1.620_VVDDIO=3.630V/125C` (state 1) | 62 pass / 13 fail / 0 missing |
| E2 | `v_os_0` | static output common mode (v(outp0)+v(outn0))/2, state 0 (0.1 mV table precision in RECORD.md) | 1.125-1.375 V (provisional) | 1.2471 V @ `ff/VVCCD=1.980_VVDDIO=3.630V/-40C` (state 0) | 2.5929 V @ `fs/VVCCD=1.620_VVDDIO=3.630V/125C` (state 0) | 62 pass / 13 fail / 0 missing |
| D2 (DC band) | `v_os_reg_1` | static common mode state 1 graded against 1.25 V +/- 75 mV regulation band | 1.175-1.325 V (provisional) | 1.2471 V @ `ff/VVCCD=1.980_VVDDIO=3.630V/-40C` (state 1) | 2.5929 V @ `fs/VVCCD=1.620_VVDDIO=3.630V/125C` (state 1) | 62 pass / 13 fail / 0 missing |
| D2 (DC band) | `v_os_reg_0` | static common mode state 0 graded against 1.25 V +/- 75 mV regulation band | 1.175-1.325 V (provisional) | 1.2471 V @ `ff/VVCCD=1.980_VVDDIO=3.630V/-40C` (state 0) | 2.5929 V @ `fs/VVCCD=1.620_VVDDIO=3.630V/125C` (state 0) | 62 pass / 13 fail / 0 missing |
| D2 (AC stability) | `D2 AC loop gain & phase margin` | CMFB open-loop AC gain and phase margin across G75 | >= 45 deg (provisional) | missing | missing | 0 pass / 0 fail / 75 missing |

### Pad-loaded DC (100 Ω diff, #116 pre-XMQT/XMPW baseline)

- **Attachment / Load**: `pad-loaded` — 100 Ω differential + 4× pad_cell (shunt-only)
- **Rate / Mode**: static DC (state 1 & state 0, EM0=EM1=0)
- **Design revision**: design/driver/driver.spice `5f008c909faf`, pad_cell `11be4ca2e27e` (job `klt-sim-0dc289f63be9`) (historical)
- **Source**: `sim/driver-dc/results/report.json.gz`
- **E1/E2/D2 applicability**: Applicable (DC deterministic half at pad node; no MC, no D2 AC)
- **Record note**: Overwrote the original core-only `report.json.gz` in #116 (`811507e`). `sim/driver-dc/results/issue-167-regression/report.json.gz` (`klt-sim-9907ae717d56`) covers the same netlist closure (`5f008c909faf` + `11be4ca2e27e`) with matching extrema.

| Spec row | Quantity | Definition | Provisional limit | Minimum (value, unit, corner, state/sample) | Maximum (value, unit, corner, state/sample) | Pass / Fail / Missing |
|---|---|---|---|---|---|---|
| E1 | `v_od_1` | static differential voltage v(outp1)-v(outn1) at pad node, state 1 | 0.247-0.454 V (provisional) | 0.1171148 V @ `sf/VVCCD=1.980_VVDDIO=2.970V/-40C` (state 1) | 0.3682868 V @ `ss/VVCCD=1.620_VVDDIO=3.630V/-40C` (state 1) | 60 pass / 15 fail / 0 missing |
| E1 | `v_od_0` | static differential voltage v(outn0)-v(outp0) at pad node, state 0 | 0.247-0.454 V (provisional) | 0.1171223 V @ `sf/VVCCD=1.980_VVDDIO=2.970V/-40C` (state 0) | 0.3682871 V @ `ss/VVCCD=1.620_VVDDIO=3.630V/-40C` (state 0) | 60 pass / 15 fail / 0 missing |
| E2 | `v_os_1` | static output common mode (v(outp1)+v(outn1))/2 at pad node, state 1 | 1.125-1.375 V (provisional) | 1.247141 V @ `ff/VVCCD=1.980_VVDDIO=3.630V/-40C` (state 1) | 2.592883 V @ `fs/VVCCD=1.620_VVDDIO=3.630V/125C` (state 1) | 62 pass / 13 fail / 0 missing |
| E2 | `v_os_0` | static output common mode (v(outp0)+v(outn0))/2 at pad node, state 0 | 1.125-1.375 V (provisional) | 1.247141 V @ `ff/VVCCD=1.980_VVDDIO=3.630V/-40C` (state 0) | 2.592877 V @ `fs/VVCCD=1.620_VVDDIO=3.630V/125C` (state 0) | 62 pass / 13 fail / 0 missing |
| D2 (DC band) | `v_os_reg_1` | static common mode state 1 graded against 1.25 V +/- 75 mV regulation band | 1.175-1.325 V (provisional) | 1.247141 V @ `ff/VVCCD=1.980_VVDDIO=3.630V/-40C` (state 1) | 2.592883 V @ `fs/VVCCD=1.620_VVDDIO=3.630V/125C` (state 1) | 62 pass / 13 fail / 0 missing |
| D2 (DC band) | `v_os_reg_0` | static common mode state 0 graded against 1.25 V +/- 75 mV regulation band | 1.175-1.325 V (provisional) | 1.247141 V @ `ff/VVCCD=1.980_VVDDIO=3.630V/-40C` (state 0) | 2.592877 V @ `fs/VVCCD=1.620_VVDDIO=3.630V/125C` (state 0) | 62 pass / 13 fail / 0 missing |
| D2 (AC stability) | `D2 AC loop gain & phase margin` | CMFB open-loop AC gain and phase margin across G75 | >= 45 deg (provisional) | missing | missing | 0 pass / 0 fail / 75 missing |

### Pad-loaded DC (100 Ω diff, #178 XMQT/XMPW pre-rewiring)

- **Attachment / Load**: `pad-loaded` — 100 Ω differential + 4× pad_cell (shunt-only)
- **Rate / Mode**: static DC (state 1 & state 0, EM0=EM1=0)
- **Design revision**: design/driver/driver.spice `7f862a88ce15`, pad_cell `11be4ca2e27e` (job `klt-sim-ae89befc54f3`) (historical)
- **Source**: `sim/driver-dc/results/issue-178-regression/report.json`
- **E1/E2/D2 applicability**: Applicable (DC deterministic half at pad node; no MC, no D2 AC)
- **Record note**: PR #187 intermediate netlist (`XMQT`/`XMPW` added, `XMPS` bulk still tied to `VDDIO`).

| Spec row | Quantity | Definition | Provisional limit | Minimum (value, unit, corner, state/sample) | Maximum (value, unit, corner, state/sample) | Pass / Fail / Missing |
|---|---|---|---|---|---|---|
| E1 | `v_od_1` | static differential voltage v(outp1)-v(outn1) at pad node, state 1 | 0.247-0.454 V (provisional) | 0.1171327 V @ `sf/VVCCD=1.980_VVDDIO=2.970V/-40C` (state 1) | 0.368587 V @ `ss/VVCCD=1.620_VVDDIO=3.630V/-40C` (state 1) | 60 pass / 15 fail / 0 missing |
| E1 | `v_od_0` | static differential voltage v(outn0)-v(outp0) at pad node, state 0 | 0.247-0.454 V (provisional) | 0.1171377 V @ `sf/VVCCD=1.980_VVDDIO=2.970V/-40C` (state 0) | 0.3685869 V @ `ss/VVCCD=1.620_VVDDIO=3.630V/-40C` (state 0) | 60 pass / 15 fail / 0 missing |
| E2 | `v_os_1` | static output common mode (v(outp1)+v(outn1))/2 at pad node, state 1 | 1.125-1.375 V (provisional) | 1.247141 V @ `ff/VVCCD=1.980_VVDDIO=3.630V/-40C` (state 1) | 2.482236 V @ `fs/VVCCD=1.620_VVDDIO=3.630V/125C` (state 1) | 62 pass / 13 fail / 0 missing |
| E2 | `v_os_0` | static output common mode (v(outp0)+v(outn0))/2 at pad node, state 0 | 1.125-1.375 V (provisional) | 1.247141 V @ `ff/VVCCD=1.980_VVDDIO=3.630V/-40C` (state 0) | 2.482235 V @ `fs/VVCCD=1.620_VVDDIO=3.630V/125C` (state 0) | 62 pass / 13 fail / 0 missing |
| D2 (DC band) | `v_os_reg_1` | static common mode state 1 graded against 1.25 V +/- 75 mV regulation band | 1.175-1.325 V (provisional) | 1.247141 V @ `ff/VVCCD=1.980_VVDDIO=3.630V/-40C` (state 1) | 2.482236 V @ `fs/VVCCD=1.620_VVDDIO=3.630V/125C` (state 1) | 62 pass / 13 fail / 0 missing |
| D2 (DC band) | `v_os_reg_0` | static common mode state 0 graded against 1.25 V +/- 75 mV regulation band | 1.175-1.325 V (provisional) | 1.247141 V @ `ff/VVCCD=1.980_VVDDIO=3.630V/-40C` (state 0) | 2.482235 V @ `fs/VVCCD=1.620_VVDDIO=3.630V/125C` (state 0) | 62 pass / 13 fail / 0 missing |
| D2 (AC stability) | `D2 AC loop gain & phase margin` | CMFB open-loop AC gain and phase margin across G75 | >= 45 deg (provisional) | missing | missing | 0 pass / 0 fail / 75 missing |

### Pad-loaded DC (100 Ω diff, #193 latest committed DC run)

- **Attachment / Load**: `pad-loaded` — 100 Ω differential + 4× pad_cell (shunt-only)
- **Rate / Mode**: static DC (state 1 & state 0, EM0=EM1=0)
- **Design revision**: design/driver/driver.spice `a8972a3e2c18`, pad_cell `11be4ca2e27e` (job `klt-sim-fe3f223d7a67`) (historical)
- **Source**: `sim/driver-dc/results/issue-193-regression/report.json`
- **E1/E2/D2 applicability**: Applicable (DC deterministic half at pad node; no MC, no D2 AC)
- **Record note**: Latest committed DC G75 run (`XMPS` bulk wired to floating well `XMPW`, PR #187); still predates #202 diffusion annotation scaling (`74661ac9a742`). Report also records 10 `nonconvergence` warnings on passing corners (homotopy recovery; all 75 corners complete).

| Spec row | Quantity | Definition | Provisional limit | Minimum (value, unit, corner, state/sample) | Maximum (value, unit, corner, state/sample) | Pass / Fail / Missing |
|---|---|---|---|---|---|---|
| E1 | `v_od_1` | static differential voltage v(outp1)-v(outn1) at pad node, state 1 | 0.247-0.454 V (provisional) | 0.117134 V @ `sf/VVCCD=1.980_VVDDIO=2.970V/-40C` (state 1) | 0.3685868 V @ `ss/VVCCD=1.620_VVDDIO=3.630V/-40C` (state 1) | 60 pass / 15 fail / 0 missing |
| E1 | `v_od_0` | static differential voltage v(outn0)-v(outp0) at pad node, state 0 | 0.247-0.454 V (provisional) | 0.1171331 V @ `sf/VVCCD=1.980_VVDDIO=2.970V/-40C` (state 0) | 0.3685869 V @ `ss/VVCCD=1.620_VVDDIO=3.630V/-40C` (state 0) | 60 pass / 15 fail / 0 missing |
| E2 | `v_os_1` | static output common mode (v(outp1)+v(outn1))/2 at pad node, state 1 | 1.125-1.375 V (provisional) | 1.247141 V @ `ff/VVCCD=1.980_VVDDIO=3.630V/-40C` (state 1) | 2.482242 V @ `fs/VVCCD=1.620_VVDDIO=3.630V/125C` (state 1) | 62 pass / 13 fail / 0 missing |
| E2 | `v_os_0` | static output common mode (v(outp0)+v(outn0))/2 at pad node, state 0 | 1.125-1.375 V (provisional) | 1.247141 V @ `ff/VVCCD=1.980_VVDDIO=3.630V/-40C` (state 0) | 2.48224 V @ `fs/VVCCD=1.620_VVDDIO=3.630V/125C` (state 0) | 62 pass / 13 fail / 0 missing |
| D2 (DC band) | `v_os_reg_1` | static common mode state 1 graded against 1.25 V +/- 75 mV regulation band | 1.175-1.325 V (provisional) | 1.247141 V @ `ff/VVCCD=1.980_VVDDIO=3.630V/-40C` (state 1) | 2.482242 V @ `fs/VVCCD=1.620_VVDDIO=3.630V/125C` (state 1) | 62 pass / 13 fail / 0 missing |
| D2 (DC band) | `v_os_reg_0` | static common mode state 0 graded against 1.25 V +/- 75 mV regulation band | 1.175-1.325 V (provisional) | 1.247141 V @ `ff/VVCCD=1.980_VVDDIO=3.630V/-40C` (state 0) | 2.48224 V @ `fs/VVCCD=1.620_VVDDIO=3.630V/125C` (state 0) | 62 pass / 13 fail / 0 missing |
| D2 (AC stability) | `D2 AC loop gain & phase margin` | CMFB open-loop AC gain and phase margin across G75 | >= 45 deg (provisional) | missing | missing | 0 pass / 0 fail / 75 missing |

### Pad-loaded Transient 1 Gb/s (100 Ω diff + 1.0 pF/pad, r2 pre-isolation)

- **Attachment / Load**: `pad-loaded` — 100 Ω differential + 1 pF/pad (pad-loaded via lvds_tx_analog)
- **Rate / Mode**: 1 Gb/s PRBS-7, UI=1.0 ns, 360 ps phase, G75
- **Design revision**: design/lvds_tx_analog.spice `b90b61fd221b` (commit `e27999f`, pre-isolation, pre-#166, job `klt-sim-4df82c75d805`) (historical)
- **Source**: `sim/driver-tran/results/r2/fleet-attempt/report-1g.json.gz` (step `seq`)
- **E1/E2/D2 applicability**: Partial/indirect: E1 static V_OD and E2/D2 static V_OS are missing; eye height (E9), 9-bit signed samples, and V_OS(PP) (E4 dynamic) have distinct definitions.
- **Record note**: Report status `error` (0 pass, 41 fail, 34 errored corners). Step `seq` has 621 missing measurements, including 621 E5 edge cards. Request: `sim/driver-tran/results/r2/fleet-attempt/request-1g.json`.

| Spec row | Quantity | Definition | Provisional limit | Minimum (value, unit, corner, state/sample) | Maximum (value, unit, corner, state/sample) | Pass / Fail / Missing |
|---|---|---|---|---|---|---|
| E1 | `E1 static V_OD` | steady-state differential output voltage V_OD (not directly measured by transient PRBS-7 deck) | 0.247-0.454 V (provisional) | missing | missing | 0 pass / 0 fail / 75 missing |
| E9 (distinct from E1) | `seq.m_eye_h_v` | differential eye height m_eh - m_el across 127 strobes at fixed sampling phase (peak-to-peak opening, not single-polarity V_OD) | >= 0.150 V (provisional) | 0.1011621 V @ `sf/VVCCD=1.620_VVDDIO=2.970V/-40C` (step seq, 127-bit eye) | 0.7185297 V @ `fs/VVCCD=1.980_VVDDIO=3.630V/125C` (step seq, 127-bit eye) | 73 pass / 2 fail / 0 missing |
| E1 (proxy, limited time) | `abs(seq.m_bit*)` | magnitude of 9 signed differential PRBS-7 bit samples per corner at fixed strobe phase (ungraded observer; not DC V_OD) | ungraded (E1 DC window 0.247-0.454 V provisional) | 0.056532 V @ `sf/VVCCD=1.620_VVDDIO=2.970V/-40C` (seq.m_bit190 (signed -0.056532 V)) | 0.435332 V @ `ff/VVCCD=1.980_VVDDIO=3.630V/-40C` (seq.m_bit190 (signed -0.435332 V)) | ungraded (675/675 observed, 0 missing) |
| E2 / D2 | `E2/D2 static V_OS` | static/mean output common mode V_OS (not recorded in transient report; only peak-to-peak m_vos_pp is saved) | E2 window 1.125-1.375 V (regulation target 1.175-1.325 V), D2 1.175-1.325 V (provisional) | missing | missing | 0 pass / 0 fail / 75 missing |
| E4 dynamic (distinct from E2/D2) | `seq.m_vos_pp` | peak-to-peak (v(padp)+v(padn))/2 over settled PRBS-7 window (dynamic ripple, not static V_OS level) | <= 0.150 V (provisional) | 0.1964533 V @ `fs/VVCCD=1.620_VVDDIO=2.970V/125C` (step seq, settled PRBS-7) | 1.668386 V @ `sf/VVCCD=1.620_VVDDIO=2.970V/-40C` (step seq, settled PRBS-7) | 0 pass / 75 fail / 0 missing |

### Pad-loaded Transient 400 Mb/s (100 Ω diff + 1.0 pF/pad, r2 pre-isolation)

- **Attachment / Load**: `pad-loaded` — 100 Ω differential + 1 pF/pad (pad-loaded via lvds_tx_analog)
- **Rate / Mode**: 400 Mb/s PRBS-7, UI=2.5 ns, 360 ps phase, G75
- **Design revision**: design/lvds_tx_analog.spice `b90b61fd221b` (commit `e27999f`, pre-isolation, pre-#166, job `klt-sim-1f98a90710b4`) (historical)
- **Source**: `sim/driver-tran/results/r2/fleet-attempt/report-400m.json.gz` (step `seq`)
- **E1/E2/D2 applicability**: Partial/indirect: E1 static V_OD and E2/D2 static V_OS are missing; eye height (E9), 9-bit signed samples, and V_OS(PP) (E4 dynamic) have distinct definitions.
- **Record note**: Report status `error` (0 pass, 39 fail, 36 errored corners). Step `seq` has 1373 missing measurements, including 1373 E5 edge cards. Request: `sim/driver-tran/results/r2/fleet-attempt/request-400m.json`.

| Spec row | Quantity | Definition | Provisional limit | Minimum (value, unit, corner, state/sample) | Maximum (value, unit, corner, state/sample) | Pass / Fail / Missing |
|---|---|---|---|---|---|---|
| E1 | `E1 static V_OD` | steady-state differential output voltage V_OD (not directly measured by transient PRBS-7 deck) | 0.247-0.454 V (provisional) | missing | missing | 0 pass / 0 fail / 75 missing |
| E9 (distinct from E1) | `seq.m_eye_h_v` | differential eye height m_eh - m_el across 127 strobes at fixed sampling phase (peak-to-peak opening, not single-polarity V_OD) | >= 0.120 V (provisional) | 0.103808 V @ `sf/VVCCD=1.620_VVDDIO=2.970V/-40C` (step seq, 127-bit eye) | 0.7241116 V @ `ss/VVCCD=1.620_VVDDIO=3.630V/27C` (step seq, 127-bit eye) | 73 pass / 2 fail / 0 missing |
| E1 (proxy, limited time) | `abs(seq.m_bit*)` | magnitude of 9 signed differential PRBS-7 bit samples per corner at fixed strobe phase (ungraded observer; not DC V_OD) | ungraded (E1 DC window 0.247-0.454 V provisional) | 0.056574 V @ `sf/VVCCD=1.980_VVDDIO=2.970V/-40C` (seq.m_bit128 (signed -0.056574 V)) | 0.429389 V @ `ff/VVCCD=1.980_VVDDIO=3.630V/-40C` (seq.m_bit137 (signed -0.429389 V)) | ungraded (675/675 observed, 0 missing) |
| E2 / D2 | `E2/D2 static V_OS` | static/mean output common mode V_OS (not recorded in transient report; only peak-to-peak m_vos_pp is saved) | E2 window 1.125-1.375 V (regulation target 1.175-1.325 V), D2 1.125-1.375 V (provisional) | missing | missing | 0 pass / 0 fail / 75 missing |
| E4 dynamic (distinct from E2/D2) | `seq.m_vos_pp` | peak-to-peak (v(padp)+v(padn))/2 over settled PRBS-7 window (dynamic ripple, not static V_OS level) | <= 0.150 V (provisional) | 0.1798683 V @ `fs/VVCCD=1.620_VVDDIO=2.970V/125C` (step seq, settled PRBS-7) | 1.666973 V @ `sf/VVCCD=1.620_VVDDIO=2.970V/-40C` (step seq, settled PRBS-7) | 0 pass / 75 fail / 0 missing |

### Pad-loaded Transient 400 Mb/s Control Reference (100 Ω diff + 2.0 pF/pad)

- **Attachment / Load**: `pad-loaded` — 100 Ω differential + 2 pF/pad (pad-loaded via lvds_tx_analog) [NON-DESIGN CONTROL LOAD]
- **Rate / Mode**: 400 Mb/s PRBS-7, nominal TT/27C/1.80V/3.30V only (control reference)
- **Design revision**: design/lvds_tx_analog.spice `b90b61fd221b` (commit `e27999f`, pre-isolation, pre-#166, job `klt-sim-3c3a4015e044`) (historical)
- **Source**: `sim/driver-tran/results/r2/fleet-attempt/report-control.json.gz` (step `ref`)
- **E1/E2/D2 applicability**: Partial/indirect: E1 static V_OD and E2/D2 static V_OS are missing; eye height (E9), 9-bit signed samples, and V_OS(PP) (E4 dynamic) have distinct definitions.
- **Record note**: Report status `error` (0 pass, 0 fail, 1 errored corners). Step `ref` has 5 missing measurements, including 5 E5 edge cards. Request: `sim/driver-tran/results/r2/fleet-attempt/request-control.json`.

| Spec row | Quantity | Definition | Provisional limit | Minimum (value, unit, corner, state/sample) | Maximum (value, unit, corner, state/sample) | Pass / Fail / Missing |
|---|---|---|---|---|---|---|
| E1 | `E1 static V_OD` | steady-state differential output voltage V_OD (not directly measured by transient PRBS-7 deck) | 0.247-0.454 V (provisional) | missing | missing | 0 pass / 0 fail / 1 missing |
| E9 (distinct from E1) | `ref.m_eye_h_v` | differential eye height m_eh - m_el across 127 strobes at fixed sampling phase (peak-to-peak opening, not single-polarity V_OD) | >= 0.120 V (provisional) | 0.6050692 V @ `tt/VVCCD=1.800_VVDDIO=3.300V/27C` (step ref, 127-bit eye) | 0.6050692 V @ `tt/VVCCD=1.800_VVDDIO=3.300V/27C` (step ref, 127-bit eye) | 1 pass / 0 fail / 0 missing |
| E1 (proxy, limited time) | `abs(ref.m_bit*)` | magnitude of 9 signed differential PRBS-7 bit samples per corner at fixed strobe phase (ungraded observer; not DC V_OD) | ungraded (E1 DC window 0.247-0.454 V provisional) | 0.315059 V @ `tt/VVCCD=1.800_VVDDIO=3.300V/27C` (ref.m_bit127 (signed -0.315059 V)) | 0.364762 V @ `tt/VVCCD=1.800_VVDDIO=3.300V/27C` (ref.m_bit190 (signed -0.364762 V)) | ungraded (9/9 observed, 0 missing) |
| E2 / D2 | `E2/D2 static V_OS` | static/mean output common mode V_OS (not recorded in transient report; only peak-to-peak m_vos_pp is saved) | E2 window 1.125-1.375 V (regulation target 1.175-1.325 V), D2 1.125-1.375 V (provisional) | missing | missing | 0 pass / 0 fail / 1 missing |
| E4 dynamic (distinct from E2/D2) | `ref.m_vos_pp` | peak-to-peak (v(padp)+v(padn))/2 over settled PRBS-7 window (dynamic ripple, not static V_OS level) | <= 0.150 V (provisional) | 0.6004256 V @ `tt/VVCCD=1.800_VVDDIO=3.300V/27C` (step ref, settled PRBS-7) | 0.6004256 V @ `tt/VVCCD=1.800_VVDDIO=3.300V/27C` (step ref, settled PRBS-7) | 0 pass / 1 fail / 0 missing |

### Pad-loaded Transient 400 Mb/s Negative Control (100 Ω diff + 22.0 pF/pad)

- **Attachment / Load**: `pad-loaded` — 100 Ω differential + 22 pF/pad (pad-loaded via lvds_tx_analog) [NON-DESIGN CONTROL LOAD]
- **Rate / Mode**: 400 Mb/s PRBS-7, nominal TT/27C/1.80V/3.30V only (22 pF slow-edge control)
- **Design revision**: design/lvds_tx_analog.spice `b90b61fd221b` (commit `e27999f`, pre-isolation, pre-#166, job `klt-sim-3c3a4015e044`) (historical)
- **Source**: `sim/driver-tran/results/r2/fleet-attempt/report-control.json.gz` (step `ctl`)
- **E1/E2/D2 applicability**: Partial/indirect: E1 static V_OD and E2/D2 static V_OS are missing; eye height (E9), 9-bit signed samples, and V_OS(PP) (E4 dynamic) have distinct definitions.
- **Record note**: Report status `error` (0 pass, 0 fail, 1 errored corners). Step `ctl` has 0 missing measurements, including 0 E5 edge cards. Request: `sim/driver-tran/results/r2/fleet-attempt/request-control.json`.

| Spec row | Quantity | Definition | Provisional limit | Minimum (value, unit, corner, state/sample) | Maximum (value, unit, corner, state/sample) | Pass / Fail / Missing |
|---|---|---|---|---|---|---|
| E1 | `E1 static V_OD` | steady-state differential output voltage V_OD (not directly measured by transient PRBS-7 deck) | 0.247-0.454 V (provisional) | missing | missing | 0 pass / 0 fail / 1 missing |
| E9 (distinct from E1) | `ctl.m_eye_h_v` | differential eye height m_eh - m_el across 127 strobes at fixed sampling phase (peak-to-peak opening, not single-polarity V_OD) | >= 0.120 V (provisional) | 0.2342371 V @ `tt/VVCCD=1.800_VVDDIO=3.300V/27C` (step ctl, 127-bit eye) | 0.2342371 V @ `tt/VVCCD=1.800_VVDDIO=3.300V/27C` (step ctl, 127-bit eye) | 1 pass / 0 fail / 0 missing |
| E1 (proxy, limited time) | `abs(ctl.m_bit*)` | magnitude of 9 signed differential PRBS-7 bit samples per corner at fixed strobe phase (ungraded observer; not DC V_OD) | ungraded (E1 DC window 0.247-0.454 V provisional) | 0.120798 V @ `tt/VVCCD=1.800_VVDDIO=3.300V/27C` (ctl.m_bit190 (signed -0.120798 V)) | 0.3712971 V @ `tt/VVCCD=1.800_VVDDIO=3.300V/27C` (ctl.m_bit252 (signed 0.3712971 V)) | ungraded (9/9 observed, 0 missing) |
| E2 / D2 | `E2/D2 static V_OS` | static/mean output common mode V_OS (not recorded in transient report; only peak-to-peak m_vos_pp is saved) | E2 window 1.125-1.375 V (regulation target 1.175-1.325 V), D2 1.125-1.375 V (provisional) | missing | missing | 0 pass / 0 fail / 1 missing |
| E4 dynamic (distinct from E2/D2) | `ctl.m_vos_pp` | peak-to-peak (v(padp)+v(padn))/2 over settled PRBS-7 window (dynamic ripple, not static V_OS level) | <= 0.150 V (provisional) | 0.2097084 V @ `tt/VVCCD=1.800_VVDDIO=3.300V/27C` (step ctl, settled PRBS-7) | 0.2097084 V @ `tt/VVCCD=1.800_VVDDIO=3.300V/27C` (step ctl, settled PRBS-7) | 0 pass / 1 fail / 0 missing |

### Pad-loaded Transient 1 Gb/s (100 Ω diff + 1.0 pF/pad, r3 isolation 360 ps)

- **Attachment / Load**: `pad-loaded` — 100 Ω differential + 1 pF/pad (pad-loaded via lvds_tx_analog)
- **Rate / Mode**: 1 Gb/s PRBS-7, UI=1.0 ns, fixed 360 ps phase, G75
- **Design revision**: design/lvds_tx_analog.spice `1885eec57623` (commit `45ebd2d`, DR-010 isolation gates, pre-#166, job `klt-sim-23c387e2a2b9`) (historical)
- **Source**: `sim/driver-tran/results/r3-isolation/report-1g.json.gz` (step `seq`)
- **E1/E2/D2 applicability**: Partial/indirect: E1 static V_OD and E2/D2 static V_OS are missing; eye height (E9), 9-bit signed samples, and V_OS(PP) (E4 dynamic) have distinct definitions.
- **Record note**: Report status `error` (0 pass, 41 fail, 34 errored corners). Step `seq` has 630 missing measurements, including 630 E5 edge cards. Request: `sim/driver-tran/results/r2/fleet-attempt/request-1g.json`.

| Spec row | Quantity | Definition | Provisional limit | Minimum (value, unit, corner, state/sample) | Maximum (value, unit, corner, state/sample) | Pass / Fail / Missing |
|---|---|---|---|---|---|---|
| E1 | `E1 static V_OD` | steady-state differential output voltage V_OD (not directly measured by transient PRBS-7 deck) | 0.247-0.454 V (provisional) | missing | missing | 0 pass / 0 fail / 75 missing |
| E9 (distinct from E1) | `seq.m_eye_h_v` | differential eye height m_eh - m_el across 127 strobes at fixed sampling phase (peak-to-peak opening, not single-polarity V_OD) | >= 0.150 V (provisional) | -0.00729003 V @ `ss/VVCCD=1.620_VVDDIO=2.970V/-40C` (step seq, 127-bit eye) | 0.7230236 V @ `fs/VVCCD=1.980_VVDDIO=3.630V/125C` (step seq, 127-bit eye) | 72 pass / 3 fail / 0 missing |
| E1 (proxy, limited time) | `abs(seq.m_bit*)` | magnitude of 9 signed differential PRBS-7 bit samples per corner at fixed strobe phase (ungraded observer; not DC V_OD) | ungraded (E1 DC window 0.247-0.454 V provisional) | 0.04755395 V @ `ss/VVCCD=1.620_VVDDIO=2.970V/-40C` (seq.m_bit133 (signed 0.04755395 V)) | 0.434048 V @ `tt/VVCCD=1.980_VVDDIO=3.630V/-40C` (seq.m_bit190 (signed -0.434048 V)) | ungraded (675/675 observed, 0 missing) |
| E2 / D2 | `E2/D2 static V_OS` | static/mean output common mode V_OS (not recorded in transient report; only peak-to-peak m_vos_pp is saved) | E2 window 1.125-1.375 V (regulation target 1.175-1.325 V), D2 1.175-1.325 V (provisional) | missing | missing | 0 pass / 0 fail / 75 missing |
| E4 dynamic (distinct from E2/D2) | `seq.m_vos_pp` | peak-to-peak (v(padp)+v(padn))/2 over settled PRBS-7 window (dynamic ripple, not static V_OS level) | <= 0.150 V (provisional) | 0.1870681 V @ `fs/VVCCD=1.620_VVDDIO=2.970V/125C` (step seq, settled PRBS-7) | 1.652519 V @ `sf/VVCCD=1.620_VVDDIO=2.970V/-40C` (step seq, settled PRBS-7) | 0 pass / 75 fail / 0 missing |

### Pad-loaded Transient 1 Gb/s (100 Ω diff + 1.0 pF/pad, r3 isolation 409 ps)

- **Attachment / Load**: `pad-loaded` — 100 Ω differential + 1 pF/pad (pad-loaded via lvds_tx_analog)
- **Rate / Mode**: 1 Gb/s PRBS-7, UI=1.0 ns, re-centred 409 ps phase, G75
- **Design revision**: design/lvds_tx_analog.spice `1885eec57623` (commit `45ebd2d`, DR-010 isolation gates, pre-#166, job `klt-sim-a9eacf891cfa`) (historical)
- **Source**: `sim/driver-tran/results/r3-isolation/rephase-409ps/report-1g.json.gz` (step `seq`)
- **E1/E2/D2 applicability**: Partial/indirect: E1 static V_OD and E2/D2 static V_OS are missing; eye height (E9), 9-bit signed samples, and V_OS(PP) (E4 dynamic) have distinct definitions.
- **Record note**: Report status `error` (0 pass, 41 fail, 34 errored corners). Step `seq` has 630 missing measurements, including 630 E5 edge cards. Request: `sim/driver-tran/results/r3-isolation/rephase-409ps/request-1g.json`.

| Spec row | Quantity | Definition | Provisional limit | Minimum (value, unit, corner, state/sample) | Maximum (value, unit, corner, state/sample) | Pass / Fail / Missing |
|---|---|---|---|---|---|---|
| E1 | `E1 static V_OD` | steady-state differential output voltage V_OD (not directly measured by transient PRBS-7 deck) | 0.247-0.454 V (provisional) | missing | missing | 0 pass / 0 fail / 75 missing |
| E9 (distinct from E1) | `seq.m_eye_h_v` | differential eye height m_eh - m_el across 127 strobes at fixed sampling phase (peak-to-peak opening, not single-polarity V_OD) | >= 0.150 V (provisional) | 0.08896363 V @ `ss/VVCCD=1.620_VVDDIO=2.970V/-40C` (step seq, 127-bit eye) | 0.7234766 V @ `fs/VVCCD=1.980_VVDDIO=3.630V/125C` (step seq, 127-bit eye) | 72 pass / 3 fail / 0 missing |
| E1 (proxy, limited time) | `abs(seq.m_bit*)` | magnitude of 9 signed differential PRBS-7 bit samples per corner at fixed strobe phase (ungraded observer; not DC V_OD) | ungraded (E1 DC window 0.247-0.454 V provisional) | 0.05599732 V @ `sf/VVCCD=1.620_VVDDIO=2.970V/-40C` (seq.m_bit133 (signed 0.05599732 V)) | 0.432325 V @ `ff/VVCCD=1.980_VVDDIO=3.630V/-40C` (seq.m_bit190 (signed -0.432325 V)) | ungraded (675/675 observed, 0 missing) |
| E2 / D2 | `E2/D2 static V_OS` | static/mean output common mode V_OS (not recorded in transient report; only peak-to-peak m_vos_pp is saved) | E2 window 1.125-1.375 V (regulation target 1.175-1.325 V), D2 1.175-1.325 V (provisional) | missing | missing | 0 pass / 0 fail / 75 missing |
| E4 dynamic (distinct from E2/D2) | `seq.m_vos_pp` | peak-to-peak (v(padp)+v(padn))/2 over settled PRBS-7 window (dynamic ripple, not static V_OS level) | <= 0.150 V (provisional) | 0.1870682 V @ `fs/VVCCD=1.620_VVDDIO=2.970V/125C` (step seq, settled PRBS-7) | 1.652516 V @ `sf/VVCCD=1.620_VVDDIO=2.970V/-40C` (step seq, settled PRBS-7) | 0 pass / 75 fail / 0 missing |

### Pad-only DC/AC shunt & capacitance probe (no 100 Ω load, no driver)

- **Attachment / Load**: `pad-only` — no 100 Ω termination (VPAD directly drives single pad_cell to VSSIO, gmin=1e-15)
- **Rate / Mode**: 15 corners (5 process × 3 temp, novdd)
- **Design revision**: design/pad_cell/pad_cell.spice `11be4ca2e27e` (job `klt-sim-8cfc383887b1`) (matches HEAD)
- **Source**: `sim/pad-dc/results/report.json.gz`
- **E1/E2/D2 applicability**: Inapplicable (pad-only cell without driver or 100 Ω differential termination)
- **Record note**: Provides P1/P4 pad shunt and schematic junction-capacitance context only; E1, E2 and D2 are inapplicable.

| Spec row | Quantity | Definition | Provisional limit | Minimum (value, unit, corner, state/sample) | Maximum (value, unit, corner, state/sample) | Pass / Fail / Missing |
|---|---|---|---|---|---|---|
| E1, E2, D2 | `E1 / E2 / D2` | inapplicable to pad-only probe (no driver and no 100 Ω differential termination) | inapplicable | inapplicable | inapplicable | inapplicable |
| P4 / DC shunt context | `shunt_1v25` | pad_cell reverse shunt current at VPAD = 1.25 V (gmin=1e-15) | <= 1e-6 A bench check (P4 <= 20e-6 A) | 0 A @ `tt/novdd/-40C/options:gmin=1e-15` (op_1v25 (1.25 V)) | 2.039997e-09 A @ `sf/novdd/125C/options:gmin=1e-15` (op_1v25 (1.25 V)) | 15 pass / 0 fail / 0 missing |
| P4 (pad half) | `shunt_2v40` | pad_cell reverse shunt current at VPAD = 2.40 V (gmin=1e-15) | <= 20e-6 A (provisional P4) | 0 A @ `tt/novdd/-40C/options:gmin=1e-15` (op_2v40 (2.40 V)) | 2.481443e-09 A @ `sf/novdd/125C/options:gmin=1e-15` (op_2v40 (2.40 V)) | 15 pass / 0 fail / 0 missing |
| P1 (pad+ESD context) | `cpad_1v00` | pad_cell small-signal capacitance at 1 MHz, VPAD = 1.00 V (pre-layout schematic) | <= 1.39e-13 F ESD allocation (provisional P1) | 7.708708e-14 F @ `sf/novdd/-40C/options:gmin=1e-15` (ac_1v00 (1.00 V)) | 1.146006e-13 F @ `fs/novdd/125C/options:gmin=1e-15` (ac_1v00 (1.00 V)) | 15 pass / 0 fail / 0 missing |
| P1 (pad+ESD context) | `cpad_1v25` | pad_cell small-signal capacitance at 1 MHz, VPAD = 1.25 V (pre-layout schematic) | <= 1.39e-13 F ESD allocation (provisional P1) | 7.499775e-14 F @ `sf/novdd/-40C/options:gmin=1e-15` (ac_1v25 (1.25 V)) | 1.11088e-13 F @ `fs/novdd/125C/options:gmin=1e-15` (ac_1v25 (1.25 V)) | 15 pass / 0 fail / 0 missing |
| P1 (pad+ESD context) | `cpad_1v60` | pad_cell small-signal capacitance at 1 MHz, VPAD = 1.60 V (pre-layout schematic) | <= 1.39e-13 F ESD allocation (provisional P1) | 7.260829e-14 F @ `sf/novdd/-40C/options:gmin=1e-15` (ac_1v60 (1.60 V)) | 1.071404e-13 F @ `fs/novdd/125C/options:gmin=1e-15` (ac_1v60 (1.60 V)) | 15 pass / 0 fail / 0 missing |
| P2 / orientation check | `fwd_clamp_1v0` | pad_cell forward clamp current at VPAD = -1.0 V | >= 1e-3 A bench check | 0.03170546 A @ `fs/novdd/-40C/options:gmin=1e-15` (op_fwd (-1.0 V)) | 0.06586604 A @ `sf/novdd/125C/options:gmin=1e-15` (op_fwd (-1.0 V)) | 15 pass / 0 fail / 0 missing |

### Output impedance, E6 (100 Ω diff + 4× pad_cell, 1 µA differential AC at 1 MHz, V_OS swept by VCMREF)

- **Attachment / Load**: `pad-loaded` — 100 Ω differential + 4× pad_cell (shunt-only)
- **Rate / Mode**: static, 1 µA differential AC at 1 MHz, VCMREF 1.125/1.25/1.375 V; 75 of 75 G75 conditions
- **Design revision**: design/driver/driver.spice `4bb17385ec8a`, pad_cell `11be4ca2e27e` (batch backend) (matches HEAD)
- **Source**: `sim/driver-zout-short/results/report.json.gz`
- **E1/E2/D2 applicability**: Not applicable (E6 bench: differential small-signal impedance; E1/E2/D2 are graded by sim/driver-dc)
- **Record note**: Coverage: 75 of 75 G75 conditions in this report; fleet job `klt-sim-51de1af27e0d`.

| Spec row | Quantity | Definition | Provisional limit | Minimum (value, unit, corner, state/sample) | Maximum (value, unit, corner, state/sample) | Pass / Fail / Missing |
|---|---|---|---|---|---|---|
| E6 (resistive part) | `rout_lo_1, rout_lo_0, rout_mid_1, rout_mid_0, rout_hi_1, rout_hi_0` | 1/real(Y_drv): the resistive part of the driver's own differential output impedance, 100 Ω load removed on an admittance basis, at VCMREF 1.125/1.25/1.375 V (lo/mid/hi) in both states | >= 2000 ohm target, >= 1000 ohm fallback (provisional) | 1126.025 ohm @ `sf/VVCCD=1.980_VVDDIO=2.970V/-40C` (rout_hi_0) | 12383.64 ohm @ `tt/VVCCD=1.980_VVDDIO=3.630V/-40C` (rout_lo_1) | 424 pass / 20 fail / 0 missing / 6 unqualified |
| E6 (magnitude at 1 MHz) | `zout_lo_1, zout_lo_0, zout_mid_1, zout_mid_0, zout_hi_1, zout_hi_0` | 1/abs(Y_drv): magnitude of the driver's own differential output impedance at 1 MHz, same points and states; carries the output capacitance as well as the resistance | >= 2000 ohm target, >= 1000 ohm fallback (provisional) | 1121.031 ohm @ `sf/VVCCD=1.980_VVDDIO=2.970V/-40C` (zout_hi_0) | 7529.569 ohm @ `fs/VVCCD=1.980_VVDDIO=3.630V/-40C` (zout_lo_1) | 414 pass / 30 fail / 0 missing / 6 unqualified |
| E6 control (added admittance) | `gctl_lo_1, gctl_lo_0, gctl_mid_1, gctl_mid_0, gctl_hi_1, gctl_hi_0` | admittance the control instance (2 kΩ across its outputs, AC analysis only) has over the reading instance, times 2 kΩ | 1 +/- 0.01 (bench control) | 0.9978661 1 @ `ss/VVCCD=1.980_VVDDIO=2.970V/-40C` (gctl_lo_1) | 1.000584 1 @ `sf/VVCCD=1.620_VVDDIO=2.970V/-40C` (gctl_hi_1) | 450 pass / 0 fail / 0 missing |
| E6 control (recovered impedance) | `dctl_lo_1, dctl_lo_0, dctl_mid_1, dctl_mid_0, dctl_hi_1, dctl_hi_0` | driver impedance recovered with the 2 kΩ control in place over the E6 reading, minus 1 | 0 +/- 0.05 (bench control) | -0.000123306 1 @ `sf/VVCCD=1.620_VVDDIO=2.970V/-40C` (dctl_hi_1) | 0.000904717 1 @ `ss/VVCCD=1.980_VVDDIO=2.970V/-40C` (dctl_lo_1) | 450 pass / 0 fail / 0 missing |
| E6 control (reduction reference) | `ref_lo, ref_mid, ref_hi` | the reduction applied to a known 2 kΩ behind the 100 Ω load, over 2 kΩ, minus 1 | 0 +/- 0.001 (bench control) | -8.88178e-16 1 @ `tt/VVCCD=1.620_VVDDIO=2.970V/-40C` (ref_lo) | -8.88178e-16 1 @ `tt/VVCCD=1.620_VVDDIO=2.970V/-40C` (ref_lo) | 225 pass / 0 fail / 0 missing |
| E6 control (AC/transient bias agreement) | `settle_lo_1, settle_lo_0, settle_mid_1, settle_mid_0, settle_hi_1, settle_hi_0` | maximum of abs(ΔV_OD) + abs(ΔV_OS) from the saved AC operating point over the 20 µs transient | <= 5 mV (bench control) | 8.699361e-10 V @ `fs/VVCCD=1.980_VVDDIO=2.970V/-40C` (settle_hi_1) | 0.6377639 V @ `sf/VVCCD=1.620_VVDDIO=2.970V/-40C` (settle_hi_0) | 444 pass / 6 fail / 0 missing |
| E6 (V_OS reached) | `vos_lo_1, vos_lo_0, vos_mid_1, vos_mid_0, vos_hi_1, vos_hi_0` | DIAGNOSTIC OBSERVER: V_OS at the AC operating point for each VCMREF point (1.125/1.25/1.375 V asked) | ungraded observer (E2 window 1.125-1.375 V provisional) | 1.11219 V @ `ff/VVCCD=1.980_VVDDIO=3.630V/125C` (vos_lo_1) | 1.375581 V @ `sf/VVCCD=1.620_VVDDIO=2.970V/-40C` (vos_hi_0) | 450 pass / 0 fail / 0 missing |

### Short-circuit current and device stress, E7 (five shorts × two states, pad cells attached)

- **Attachment / Load**: `pad-loaded` — 100 Ω differential + 4× pad_cell per loaded instance; none for the partner-open instances
- **Rate / Mode**: static op, 10 instances: OUTP/OUTN to ground with load kept, outputs together, OUTP/OUTN to ground with partner open; 75 of 75 G75 conditions
- **Design revision**: design/driver/driver.spice `4bb17385ec8a`, pad_cell `11be4ca2e27e` (batch backend) (matches HEAD)
- **Source**: `sim/driver-zout-short/results/report-short.json.gz`
- **E1/E2/D2 applicability**: Not applicable (E7 bench: short-circuit operating points; E1/E2/D2 are graded by sim/driver-dc)
- **Record note**: Coverage: 75 of 75 G75 conditions in this report; fleet job `klt-sim-b2c77d54c56a`. 75 of 75 corners recovered their operating point through dynamic gmin stepping (`dc_homotopy_recovery`); every card produced a value.

| Spec row | Quantity | Definition | Provisional limit | Minimum (value, unit, corner, state/sample) | Maximum (value, unit, corner, state/sample) | Pass / Fail / Missing |
|---|---|---|---|---|---|---|
| E7 (current, load kept) | `i_pg1, i_pg0, i_ng1, i_ng0` | current through a ground short on OUTP or OUTN with the 100 Ω load kept across the pair, both data states | <= 24 mA (provisional) | 0.003356688 A @ `ss/VVCCD=1.980_VVDDIO=2.970V/-40C` (i_pg0) | 0.003777465 A @ `ff/VVCCD=1.620_VVDDIO=3.630V/125C` (i_pg1) | 300 pass / 0 fail / 0 missing |
| E7 (current, partner open) | `i_po1, i_po0, i_no1, i_no0` | current through a ground short on OUTP or OUTN with the other output open, both data states (harsher reading of 'either output shorted to ground') | <= 24 mA (provisional) | 0.001309945 A @ `sf/VVCCD=1.980_VVDDIO=2.970V/-40C` (i_no1) | 0.004974007 A @ `sf/VVCCD=1.620_VVDDIO=3.630V/-40C` (i_po0) | 300 pass / 0 fail / 0 missing |
| E7 (current, outputs together) | `i_pn1, i_pn0` | current through the short between OUTP and OUTN (V_OD = 0), 100 Ω load kept, both data states | <= 12 mA (provisional) | 0.003321904 A @ `ss/VVCCD=1.980_VVDDIO=2.970V/-40C` (i_pn1) | 0.003713316 A @ `ff/VVCCD=1.620_VVDDIO=3.630V/125C` (i_pn1) | 150 pass / 0 fail / 0 missing |
| E7 (stress n18, load kept) | `m_pg1_n18_gs, m_pg1_n18_gd, m_pg1_n18_ds, m_pg0_n18_gs, m_pg0_n18_gd, m_pg0_n18_ds, m_ng1_n18_gs, m_ng1_n18_gd, m_ng1_n18_ds, m_ng0_n18_gs, m_ng0_n18_gd, m_ng0_n18_ds, m_pn1_n18_gs, m_pn1_n18_gd, m_pn1_n18_ds, m_pn0_n18_gs, m_pn0_n18_gd, m_pn0_n18_ds` | largest abs(V_GS), abs(V_GD), abs(V_DS) over the n18 devices of each instance, shorts with load kept | <= 1.98 V (DR-002 item 2, row E8; provisional) | 1.619997 V @ `sf/VVCCD=1.620_VVDDIO=2.970V/125C` (m_pg1_n18_ds) | 1.98 V @ `tt/VVCCD=1.980_VVDDIO=3.630V/-40C` (m_pg1_n18_gs) | 1350 pass / 0 fail / 0 missing |
| E7 (stress p18, load kept) | `m_pg1_p18_gs, m_pg1_p18_gd, m_pg1_p18_ds, m_pg0_p18_gs, m_pg0_p18_gd, m_pg0_p18_ds, m_ng1_p18_gs, m_ng1_p18_gd, m_ng1_p18_ds, m_ng0_p18_gs, m_ng0_p18_gd, m_ng0_p18_ds, m_pn1_p18_gs, m_pn1_p18_gd, m_pn1_p18_ds, m_pn0_p18_gs, m_pn0_p18_gd, m_pn0_p18_ds` | largest abs(V_GS), abs(V_GD), abs(V_DS) over the p18 devices of each instance, shorts with load kept | <= 1.98 V (DR-002 item 2, row E8; provisional) | 1.618526 V @ `fs/VVCCD=1.620_VVDDIO=2.970V/125C` (m_pg1_p18_ds) | 1.98 V @ `tt/VVCCD=1.980_VVDDIO=3.630V/-40C` (m_pg1_p18_gs) | 1350 pass / 0 fail / 0 missing |
| E7 (stress nhv, load kept) | `m_pg1_nhv_gs, m_pg1_nhv_gd, m_pg1_nhv_ds, m_pg0_nhv_gs, m_pg0_nhv_gd, m_pg0_nhv_ds, m_ng1_nhv_gs, m_ng1_nhv_gd, m_ng1_nhv_ds, m_ng0_nhv_gs, m_ng0_nhv_gd, m_ng0_nhv_ds, m_pn1_nhv_gs, m_pn1_nhv_gd, m_pn1_nhv_ds, m_pn0_nhv_gs, m_pn0_nhv_gd, m_pn0_nhv_ds` | largest abs(V_GS), abs(V_GD), abs(V_DS) over the nhv devices of each instance, shorts with load kept | abs(V_GS),abs(V_GD) <= 5.5 V, abs(V_DS) <= 11.0 V (PDK documentation model-validity ranges) | 2.969881 V @ `sf/VVCCD=1.620_VVDDIO=2.970V/125C` (m_pg1_nhv_gs) | 3.63 V @ `tt/VVCCD=1.980_VVDDIO=3.630V/-40C` (m_pg1_nhv_gs) | 1350 pass / 0 fail / 0 missing |
| E7 (stress phv, load kept) | `m_pg1_phv_gs, m_pg1_phv_gd, m_pg1_phv_ds, m_pg0_phv_gs, m_pg0_phv_gd, m_pg0_phv_ds, m_ng1_phv_gs, m_ng1_phv_gd, m_ng1_phv_ds, m_ng0_phv_gs, m_ng0_phv_gd, m_ng0_phv_ds, m_pn1_phv_gs, m_pn1_phv_gd, m_pn1_phv_ds, m_pn0_phv_gs, m_pn0_phv_gd, m_pn0_phv_ds` | largest abs(V_GS), abs(V_GD), abs(V_DS) over the phv devices of each instance, shorts with load kept | abs(V_GS),abs(V_GD) <= 5.5 V, abs(V_DS) <= 11.0 V (PDK documentation model-validity ranges) | 2.969998 V @ `fs/VVCCD=1.620_VVDDIO=2.970V/125C` (m_pg1_phv_gs) | 3.63 V @ `tt/VVCCD=1.980_VVDDIO=3.630V/-40C` (m_pg1_phv_gs) | 1350 pass / 0 fail / 0 missing |
| E7 (stress esd_nfet_g5v0d10v5, load kept) | `m_p_pg1_esd_gs, m_p_pg1_esd_gd, m_p_pg1_esd_ds, m_n_pg1_esd_gs, m_n_pg1_esd_gd, m_n_pg1_esd_ds, m_p_pg0_esd_gs, m_p_pg0_esd_gd, m_p_pg0_esd_ds, m_n_pg0_esd_gs, m_n_pg0_esd_gd, m_n_pg0_esd_ds, m_p_ng1_esd_gs, m_p_ng1_esd_gd, m_p_ng1_esd_ds, m_n_ng1_esd_gs, m_n_ng1_esd_gd, m_n_ng1_esd_ds, m_p_ng0_esd_gs, m_p_ng0_esd_gd, m_p_ng0_esd_ds, m_n_ng0_esd_gs, m_n_ng0_esd_gd, m_n_ng0_esd_ds, m_p_pn1_esd_gs, m_p_pn1_esd_gd, m_p_pn1_esd_ds, m_n_pn1_esd_gs, m_n_pn1_esd_gd, m_n_pn1_esd_ds, m_p_pn0_esd_gs, m_p_pn0_esd_gd, m_p_pn0_esd_ds, m_n_pn0_esd_gs, m_n_pn0_esd_gd, m_n_pn0_esd_ds` | largest abs(V_GS), abs(V_GD), abs(V_DS) over each pad cell's esd_nfet_g5v0d10v5, shorts with load kept | abs(V_GS),abs(V_GD) <= 5.0 V, abs(V_DS) <= 11.0 V (PDK documentation model-validity ranges) | 0 V @ `tt/VVCCD=1.620_VVDDIO=2.970V/-40C` (m_p_pg1_esd_gs) | 1.24885 V @ `ss/VVCCD=1.620_VVDDIO=2.970V/-40C` (m_p_pn1_esd_gd) | 2700 pass / 0 fail / 0 missing |
| E7 (stress n18, partner open) | `m_po1_n18_gs, m_po1_n18_gd, m_po1_n18_ds, m_po0_n18_gs, m_po0_n18_gd, m_po0_n18_ds, m_no1_n18_gs, m_no1_n18_gd, m_no1_n18_ds, m_no0_n18_gs, m_no0_n18_gd, m_no0_n18_ds` | largest abs(V_GS), abs(V_GD), abs(V_DS) over the n18 devices of each instance, shorts with partner open | <= 1.98 V (DR-002 item 2, row E8; provisional) | 1.619997 V @ `sf/VVCCD=1.620_VVDDIO=2.970V/125C` (m_po1_n18_ds) | 3.253576 V @ `sf/VVCCD=1.980_VVDDIO=3.630V/-40C` (m_po0_n18_gd) | 600 pass / 300 fail / 0 missing |
| E7 (stress p18, partner open) | `m_po1_p18_gs, m_po1_p18_gd, m_po1_p18_ds, m_po0_p18_gs, m_po0_p18_gd, m_po0_p18_ds, m_no1_p18_gs, m_no1_p18_gd, m_no1_p18_ds, m_no0_p18_gs, m_no0_p18_gd, m_no0_p18_ds` | largest abs(V_GS), abs(V_GD), abs(V_DS) over the p18 devices of each instance, shorts with partner open | <= 1.98 V (DR-002 item 2, row E8; provisional) | 1.618526 V @ `fs/VVCCD=1.620_VVDDIO=2.970V/125C` (m_po1_p18_ds) | 3.298377 V @ `sf/VVCCD=1.980_VVDDIO=3.630V/-40C` (m_po0_p18_gs) | 450 pass / 450 fail / 0 missing |
| E7 (stress nhv, partner open) | `m_po1_nhv_gs, m_po1_nhv_gd, m_po1_nhv_ds, m_po0_nhv_gs, m_po0_nhv_gd, m_po0_nhv_ds, m_no1_nhv_gs, m_no1_nhv_gd, m_no1_nhv_ds, m_no0_nhv_gs, m_no0_nhv_gd, m_no0_nhv_ds` | largest abs(V_GS), abs(V_GD), abs(V_DS) over the nhv devices of each instance, shorts with partner open | abs(V_GS),abs(V_GD) <= 5.5 V, abs(V_DS) <= 11.0 V (PDK documentation model-validity ranges) | 2.969881 V @ `sf/VVCCD=1.620_VVDDIO=2.970V/125C` (m_po1_nhv_gs) | 3.63 V @ `tt/VVCCD=1.980_VVDDIO=3.630V/-40C` (m_po1_nhv_gs) | 900 pass / 0 fail / 0 missing |
| E7 (stress phv, partner open) | `m_po1_phv_gs, m_po1_phv_gd, m_po1_phv_ds, m_po0_phv_gs, m_po0_phv_gd, m_po0_phv_ds, m_no1_phv_gs, m_no1_phv_gd, m_no1_phv_ds, m_no0_phv_gs, m_no0_phv_gd, m_no0_phv_ds` | largest abs(V_GS), abs(V_GD), abs(V_DS) over the phv devices of each instance, shorts with partner open | abs(V_GS),abs(V_GD) <= 5.5 V, abs(V_DS) <= 11.0 V (PDK documentation model-validity ranges) | 2.969998 V @ `fs/VVCCD=1.620_VVDDIO=2.970V/125C` (m_po1_phv_gs) | 3.63 V @ `tt/VVCCD=1.980_VVDDIO=3.630V/-40C` (m_po1_phv_gs) | 900 pass / 0 fail / 0 missing |
| E7 (stress esd_nfet_g5v0d10v5, partner open) | `m_p_po1_esd_gs, m_p_po1_esd_gd, m_p_po1_esd_ds, m_n_po1_esd_gs, m_n_po1_esd_gd, m_n_po1_esd_ds, m_p_po0_esd_gs, m_p_po0_esd_gd, m_p_po0_esd_ds, m_n_po0_esd_gs, m_n_po0_esd_gd, m_n_po0_esd_ds, m_p_no1_esd_gs, m_p_no1_esd_gd, m_p_no1_esd_ds, m_n_no1_esd_gs, m_n_no1_esd_gd, m_n_no1_esd_ds, m_p_no0_esd_gs, m_p_no0_esd_gd, m_p_no0_esd_ds, m_n_no0_esd_gs, m_n_no0_esd_gd, m_n_no0_esd_ds` | largest abs(V_GS), abs(V_GD), abs(V_DS) over each pad cell's esd_nfet_g5v0d10v5, shorts with partner open | abs(V_GS),abs(V_GD) <= 5.0 V, abs(V_DS) <= 11.0 V (PDK documentation model-validity ranges) | 0 V @ `tt/VVCCD=1.620_VVDDIO=2.970V/-40C` (m_p_po1_esd_gs) | 3.253576 V @ `sf/VVCCD=1.980_VVDDIO=3.630V/-40C` (m_n_po0_esd_gd) | 1800 pass / 0 fail / 0 missing |

## Conditions controlling swing and common-mode extrema

The [DC bench record](../driver-dc/RECORD.md) attributes low swing at low VDDIO to tail-current headroom. It traces the high common mode at low VCCD and high temperature to limited NMOS sink gate drive.

- **Minimum DC differential swing (E1), #193** — 0.117134 V @ `sf/VVCCD=1.980_VVDDIO=2.970V/-40C` (state 1), 0.1171331 V @ `sf/VVCCD=1.980_VVDDIO=2.970V/-40C` (state 0).
- **Maximum DC differential swing (E1), #193** — 0.3685868 V @ `ss/VVCCD=1.620_VVDDIO=3.630V/-40C` (state 1), 0.3685869 V @ `ss/VVCCD=1.620_VVDDIO=3.630V/-40C` (state 0).
- **Minimum DC common mode (E2), #193** — 1.247141 V @ `ff/VVCCD=1.980_VVDDIO=3.630V/-40C` (state 1), 1.247141 V @ `ff/VVCCD=1.980_VVDDIO=3.630V/-40C` (state 0).
- **Maximum DC common mode (E2), #193** — 2.482242 V @ `fs/VVCCD=1.620_VVDDIO=3.630V/125C` (state 1), 2.48224 V @ `fs/VVCCD=1.620_VVDDIO=3.630V/125C` (state 0).
- **Minimum DC common mode (D2 regulation check), #193** — 1.247141 V @ `ff/VVCCD=1.980_VVDDIO=3.630V/-40C` (state 1), 1.247141 V @ `ff/VVCCD=1.980_VVDDIO=3.630V/-40C` (state 0).
- **Maximum DC common mode (D2 regulation check), #193** — 2.482242 V @ `fs/VVCCD=1.620_VVDDIO=3.630V/125C` (state 1), 2.48224 V @ `fs/VVCCD=1.620_VVDDIO=3.630V/125C` (state 0).
- **r2 1 Gb/s** — minimum E9 eye height 0.1011621 V @ `sf/VVCCD=1.620_VVDDIO=2.970V/-40C`. Maximum E4 common-mode excursion 1.668386 V @ `sf/VVCCD=1.620_VVDDIO=2.970V/-40C`.
- **r2 400 Mb/s** — minimum E9 eye height 0.103808 V @ `sf/VVCCD=1.620_VVDDIO=2.970V/-40C`. Maximum E4 common-mode excursion 1.666973 V @ `sf/VVCCD=1.620_VVDDIO=2.970V/-40C`.
- **r3 1 Gb/s at 360 ps** — minimum E9 eye height -0.00729003 V @ `ss/VVCCD=1.620_VVDDIO=2.970V/-40C`. Maximum E4 common-mode excursion 1.652519 V @ `sf/VVCCD=1.620_VVDDIO=2.970V/-40C`.
- **r3 1 Gb/s at 409 ps** — minimum E9 eye height 0.08896363 V @ `ss/VVCCD=1.620_VVDDIO=2.970V/-40C`. Maximum E4 common-mode excursion 1.652516 V @ `sf/VVCCD=1.620_VVDDIO=2.970V/-40C`.

## Remaining gaps before supporting T1 item 8

1. **Historical design-revision coverage** — Of the 12 driver groups, 2 match their working-tree DUT. See the revision comparison and per-group digests above. The original core-only run survives in the printed DC record.
2. **Missing pad-level and steady-state measurements**:
   - Transient reports (`sim/driver-tran/`) do not measure static/mean `V_OS` (E2/D2) or direct steady-state `V_OD` (E1); they report eye height (`m_eye_h_v`), 9-bit fixed-phase signed differential samples (`m_bit*`), and peak-to-peak `V_OS(PP)` (`m_vos_pp`), plus 621 (1 Gb/s r2), 1,373 (400 Mb/s r2), and 630 (1 Gb/s r3) missing requested measurement cards across the corresponding grids.
   - Pre-emphasis settings (D3: 0–2 dB, ≥ 4 settings) are unexercised (`EM0 = EM1 = 0 V` in all committed runs); `spec/target-spec.md` requires E1 and E2 to hold across every D3 setting.
   - All driver and pad results are pre-layout schematic simulations; post-layout extracted pad-level characterization (P1 extracted capacitance and post-layout E1/E2/E5/E9) and full-lane W1 power with serializer activity are missing.
   - Poly sense resistors (`XRS1`/`XRS2`) remain at typical corner across G75 because all five `sky130.lib.spice` process sections include `res_typical__cap_typical.spice`.
3. **Missing applicable Monte Carlo coverage**: `spec/target-spec.md` marks E1, E2, E3, E4, D2, and D3 as *statistical* rows requiring local-mismatch Monte Carlo (`N ≥ 200` proposed) at `tt`/27 °C/1.80 V/3.30 V, `ss`/125 °C/1.62 V/2.97 V, and `ff`/−40 °C/1.98 V/3.63 V. Zero local-mismatch Monte Carlo runs are committed.
4. **Missing D2 CMFB loop-gain and phase-margin evidence**: Row D2 requires simulated AC open-loop gain and phase margin `≥ 45°` across G75 + MC in addition to transient settling and offset. Only the DC regulation-band check (`v_os_reg_0/1` within `1.175–1.325 V`, 62 / 75 pass, 13 / 75 fail, 0 missing) is committed; no AC loop-stability simulation exists.
5. **Unresolved misses and unratified provisional specification**: Even deterministically at schematic level, E1 misses `15 / 75`, E2 misses `13 / 75`, D2 misses `13 / 75`, E4 dynamic `V_OS(PP)` misses `75 / 75` (r2, 1 Gb/s), and E9 eye height misses `2 / 75` (r2, 1 Gb/s) or `3 / 75` (r3, 1 Gb/s at 360 ps). Meanwhile `spec/target-spec.md` remains **`PROPOSED — not ratified`**, so every comparison above is provisional and cannot earn T1 item 8 signoff or a manifest citation.
6. **E6 and E7 coverage** (`sim/driver-zout-short/`, issues #335 and #372): both rows are graded from `sim/driver-zout-short/results/report.json.gz` and `sim/driver-zout-short/results/report-short.json.gz`, which cover 75 and 75 of the 75 G75 conditions respectively. E7 misses with the 100 Ω load kept: ground-short current `0 / 300`, together `0 / 150`, thin-oxide stress n18 `0 / 1350` / p18 `0 / 1350`; with the partner output open: current `0 / 300`, thin-oxide stress n18 `300 / 900` / p18 `450 / 900` (the unloaded pad rises to the current source's rail, the row E8 limitation reached by another route). E6 grades, extrema and fallback counts use readings with a gradable corner solve and passing `gctl`, `dctl`, `ref` and `settle` controls. `rout` 444/450 qualified, 424 pass at 2 kΩ, 20 below 2 kΩ, 0 below 1 kΩ, 6 unqualified (affected corners `ss/VVCCD=1.980_VVDDIO=2.970V/-40C`, `sf/VVCCD=1.620_VVDDIO=2.970V/-40C`). `zout` 444/450 qualified, 414 pass at 2 kΩ, 30 below 2 kΩ, 0 below 1 kΩ, 6 unqualified (affected corners `ss/VVCCD=1.980_VVDDIO=2.970V/-40C`, `sf/VVCCD=1.620_VVDDIO=2.970V/-40C`). E6 remains open. Both benches are pre-layout schematic simulations.

## Addendum — G75 operating-point qualification (#375)

The preceding DC and E7 tables preserve the raw historical grades. The qualified grades use the 60 ms holds on the 12 pF driver. A flagged instance contributes to neither electrical verdict nor extremum. A DC difference requires both states to qualify.

### Driver DC (local-parallel)

150 of 150 instance operating points qualified across 75 conditions. [G75 report](../../sim/driver-dc/results/issue-375/local-g75.json.gz)

| Electrical reading | Pass | Fail | Unqualified | Missing | Qualified minimum | Qualified maximum |
|---|---:|---:|---:|---:|---|---|
| E1 | 150 | 0 | 0 | 0 | 0.3297097 V @ `ss/VVCCD=1.980_VVDDIO=2.970V/-40C` (v_od_1) | 0.3682251 V @ `ff/VVCCD=1.980_VVDDIO=3.630V/125C` (v_od_1) |
| E2 window | 150 | 0 | 0 | 0 | 1.236752 V @ `ff/VVCCD=1.980_VVDDIO=3.630V/125C` (v_os_1) | 1.248842 V @ `ss/VVCCD=1.620_VVDDIO=2.970V/-40C` (v_os_1) |
| D2 regulation band | 150 | 0 | 0 | 0 | 1.236752 V @ `ff/VVCCD=1.980_VVDDIO=3.630V/125C` (v_os_reg_1) | 1.248842 V @ `ss/VVCCD=1.620_VVDDIO=2.970V/-40C` (v_os_reg_1) |
| E3 | 75 | 0 | 0 | 0 | -1.69235e-06 V @ `ss/VVCCD=1.620_VVDDIO=2.970V/-40C` (dv_od) | 1.092809e-09 V @ `sf/VVCCD=1.980_VVDDIO=2.970V/27C` (dv_od) |
| E4 (DC) | 75 | 0 | 0 | 0 | -8.42741e-09 V @ `ss/VVCCD=1.620_VVDDIO=2.970V/-40C` (dv_os) | 1.477551e-10 V @ `tt/VVCCD=1.620_VVDDIO=3.630V/125C` (dv_os) |

### E7 shorts (local-parallel)

750 of 750 instance operating points qualified across 75 conditions. [G75 report](../../sim/driver-zout-short/results/issue-375/local-g75.json.gz)

| Electrical reading | Pass | Fail | Unqualified | Missing | Qualified minimum | Qualified maximum |
|---|---:|---:|---:|---:|---|---|
| E7 (current, load kept) | 300 | 0 | 0 | 0 | 0.003356688 A @ `ss/VVCCD=1.980_VVDDIO=2.970V/-40C` (i_pg0) | 0.003777465 A @ `ff/VVCCD=1.620_VVDDIO=3.630V/125C` (i_pg1) |
| E7 (current, partner open) | 300 | 0 | 0 | 0 | 0.001309945 A @ `sf/VVCCD=1.980_VVDDIO=2.970V/-40C` (i_no1) | 0.004974007 A @ `sf/VVCCD=1.620_VVDDIO=3.630V/-40C` (i_po0) |
| E7 (current, outputs together) | 150 | 0 | 0 | 0 | 0.003321904 A @ `ss/VVCCD=1.980_VVDDIO=2.970V/-40C` (i_pn1) | 0.003713316 A @ `ff/VVCCD=1.620_VVDDIO=3.630V/125C` (i_pn1) |
| E7 (stress n18, load kept) | 1350 | 0 | 0 | 0 | 1.619997 V @ `sf/VVCCD=1.620_VVDDIO=2.970V/125C` (m_pg1_n18_ds) | 1.98 V @ `tt/VVCCD=1.980_VVDDIO=3.630V/-40C` (m_pg1_n18_gs) |
| E7 (stress p18, load kept) | 1350 | 0 | 0 | 0 | 1.618526 V @ `fs/VVCCD=1.620_VVDDIO=2.970V/125C` (m_pg1_p18_ds) | 1.98 V @ `tt/VVCCD=1.980_VVDDIO=3.630V/-40C` (m_pg1_p18_gs) |
| E7 (stress nhv, load kept) | 1350 | 0 | 0 | 0 | 2.969881 V @ `sf/VVCCD=1.620_VVDDIO=2.970V/125C` (m_pg1_nhv_gs) | 3.63 V @ `tt/VVCCD=1.980_VVDDIO=3.630V/-40C` (m_pg1_nhv_gs) |
| E7 (stress phv, load kept) | 1350 | 0 | 0 | 0 | 2.969998 V @ `fs/VVCCD=1.620_VVDDIO=2.970V/125C` (m_pg1_phv_gs) | 3.63 V @ `tt/VVCCD=1.980_VVDDIO=3.630V/-40C` (m_pg1_phv_gs) |
| E7 (stress esd_nfet_g5v0d10v5, load kept) | 2700 | 0 | 0 | 0 | 0 V @ `tt/VVCCD=1.620_VVDDIO=2.970V/-40C` (m_p_pg1_esd_gs) | 1.24885 V @ `ss/VVCCD=1.620_VVDDIO=2.970V/-40C` (m_p_pn1_esd_gd) |
| E7 (stress n18, partner open) | 600 | 300 | 0 | 0 | 1.619997 V @ `sf/VVCCD=1.620_VVDDIO=2.970V/125C` (m_po1_n18_ds) | 3.253576 V @ `sf/VVCCD=1.980_VVDDIO=3.630V/-40C` (m_po0_n18_gd) |
| E7 (stress p18, partner open) | 450 | 450 | 0 | 0 | 1.618526 V @ `fs/VVCCD=1.620_VVDDIO=2.970V/125C` (m_po1_p18_ds) | 3.298377 V @ `sf/VVCCD=1.980_VVDDIO=3.630V/-40C` (m_po0_p18_gs) |
| E7 (stress nhv, partner open) | 900 | 0 | 0 | 0 | 2.969881 V @ `sf/VVCCD=1.620_VVDDIO=2.970V/125C` (m_po1_nhv_gs) | 3.63 V @ `tt/VVCCD=1.980_VVDDIO=3.630V/-40C` (m_po1_nhv_gs) |
| E7 (stress phv, partner open) | 900 | 0 | 0 | 0 | 2.969998 V @ `fs/VVCCD=1.620_VVDDIO=2.970V/125C` (m_po1_phv_gs) | 3.63 V @ `tt/VVCCD=1.980_VVDDIO=3.630V/-40C` (m_po1_phv_gs) |
| E7 (stress esd_nfet_g5v0d10v5, partner open) | 1800 | 0 | 0 | 0 | 0 V @ `tt/VVCCD=1.620_VVDDIO=2.970V/-40C` (m_p_po1_esd_gs) | 3.253576 V @ `sf/VVCCD=1.980_VVDDIO=3.630V/-40C` (m_n_po0_esd_gd) |

Fleet evidence pending for Driver DC, E7 shorts.
