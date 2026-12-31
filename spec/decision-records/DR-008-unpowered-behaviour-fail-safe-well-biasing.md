# DR-008: Unpowered behaviour (P4) is a joint pad-and-driver requirement

- **Status**: proposed; carries an **operator ruling** (below)
- **Date**: 2026-10-20
- **Author**: independent spec reviewer (PR #9), recording the operator's ruling
- **Ratifies against / input to**: `spec/target-spec.md` rows P4, P4a, P4b, D4, E8; amends `DR-001` (deciding observation) and `DR-002` (device list and consequences)
- **Supersedes**: none (amends `DR-001` and `DR-002`; neither is replaced)

## Context

`DR-001` rejects the stock `sky130_ef_io__analog_esd_pad` as the baseline
because its pad-to-VDDIO diode back-powers an unpowered chip when a partner
drives the pad (spec row P4). The independent review of PR #9 found that the
driver of `DR-002` carries the same path on its own: the top PMOS switches
(`pfet_01v8`) have their drains at the pad, and with VCCD = VDDIO = 0 V their
p+ drain-to-n-well junctions, wells tied to a 0 V rail, conduct from
V_pad ≈ 0.6 V exactly as the stock diode would. Removing the diode is
therefore necessary for P4 but not sufficient, and the review put the choice
to the operator:

- (a) keep P4 as a target and require a fail-safe driver, keeping the custom
  pad with its rationale intact;
- (b) move P4 to its fallback column and keep the custom pad for seam
  learning;
- (c) move P4 to its fallback column and take the stock pad as the baseline.

## Ruling

**Operator ruling (rjwalters, 2026-10-20, attended `/fleet:decide`, question
3, answer 2): keep P4** — no back-power while unpowered — **as a joint pad and
driver requirement, use fail-safe well biasing and proceed to ratification.**
The #166 resize failed P4. Verification on the current design remains open
([P4 current evidence](#p4-current-evidence)).

The `DR-001` custom-pad decision stands on its original argument. `DR-002` gains
the fail-safe mechanism below as part of the driver it specifies. Reviewer
calls 2–6 of the same review stay recommendations, recorded in
`target-spec.md` under *Open items*, not rulings.

## Decision (the mechanism, at spec level)

Each of the four driver slices has a pair of top PMOS switches and a pair
of bottom NMOS switches with drains at the pads. The bottom switches' n+
drains sit in the grounded p-substrate and are reverse-biased for positive
pad voltages. With VCCD absent, `XMGNA` and `XMGNB` pull their gates toward
the slice's BOT node.

1. **Floating n-well for the pad-facing PMOS switches.** The n-well of each
   top switch pair is biased through PMOS switches. For each pad, one PMOS
   connects VCCD to the well with its gate at the pad, and another connects
   the pad to the well with its gate at VCCD. Both pads share one WELL per
   slice. P4b requires WELL to track max(VCCD, PADP, PADN)
   within 0.3 V, the reference used by `VREFMAX` in
   [the DC bench](../../sim/unpowered-pad/tb_unpowered.spice). At the
   Sweep B endpoints the pads differ by 0.7 V. With VCCD at zero, the
   reference is the higher pad. When powered, VCCD (1.62–1.98 V) biases the
   well. When unpowered, the pads bias the well, and P4a limits the signed
   drain-to-well forward bias, V_pad − V(WELL), to ≤ 0.3 V. In the #166
   resize Sweep B at fs/125 °C, the main slice's `XMSPA` reached +0.247153 V
   on `ja_main_mspa_d` and passed the P4a check while forward-biased.
   [Resize Sweep B report](../../sim/unpowered-pad/results/issue-166-merged/resized-sweep-b.json.gz)

   The circuit uses VCCD as its reference to limit reverse body bias in
   normal operation. A 3.3 V reference would put ~1.8 V of reverse body
   bias on the thin-oxide switches, outside the intended use of `DR-002`'s
   ≤ 1.98 V terminal rule. A design record may choose another reference
   if it shows acceptable body-bias stress and meets rows P4–P4b.
2. **Gate tracking for the switch gates.** With VCCD = 0 V, the tracking
   PMOS devices pull each top-switch gate toward WELL. P4b limits the
   magnitude of the gate-to-well voltage to 0.3 V. PMOS channel conduction
   depends on the gate voltage relative to the higher of the pad and TOP.
   The gate can track WELL while the pad still drives current into the
   switch. On the earlier #177 DUT (`1885eec5…`), the
   [Sweep B trace](../../sim/unpowered-pad/results/issue-177/trace/request-trace-b/report.json)
   recorded 124.11 µA at the main `XMSPA` pad terminal (`t_main_mspa_hi`)
   at fs/125 °C. P4 checks total pad current separately.
3. **Device class of the auxiliary devices.** The well-switch and
   gate-tracking devices use `pfet_g5v0d10v5` (thick oxide) because the
   2.4 V power-off test can put 2.4 V across their gate and source, above
   the 1.98 V thin-oxide limit of D4. In the unpowered differential sweep,
   `XMWPA` and `XMWPB` have both gates at VCCD = 0 V and connect opposite
   pads through the same slice well. Their channels can conduct from the
   higher pad through WELL to the lower pad.
4. **Current paths to TOP.** The drain of the current source `XMPS` connects
   to TOP, the common source node of the top switches. In the current netlist,
   diode-connected `XMQTA`/`XMQTB` provide parallel paths from the pads to
   TOP even if the top switches are off. The bulk of `XMPS` connects to
   its own floating well, `XMPW`.
5. **The ESD network** connects only to VSSIO, as `DR-001` requires. The P4
   budget applies to total current at each pad and includes the ESD diode's
   reverse leakage, the snapback NMOS's off-state leakage, leakage through
   the well-switch, gate-tracking and thin-oxide devices, and pad-to-pad
   paths including channel current through the shared well and current
   through the sense network. The #166 resize fails P4, and compliance of
   the current netlist is open. [P4 current evidence](#p4-current-evidence)
6. **Budget.** The well-switch drains add to the pad node; they count under
   P1's *LVDS driver drains ≤ 0.5 pF* allocation, not as new budget. The
   two top switches in each slice share one well.

The technique is the standard fail-safe / "floating-well" I/O method
(Pelgrom and Dijkstra, "A 3/5 V compatible I/O buffer", IEEE J. Solid-State
Circuits, vol. 30, no. 7, 1995, is the public reference the reviewer knows
for it; cited from memory, not re-read for this record). The leakage limit's
public anchor is TI SLLS261N (§7.6 for the SN65LVDS31, §7.5 for the SN55LVDS31;
section attribution corrected by `DR-014`): I_O(OFF) ±1 µA (SN65) to ±4 µA
(SN55) at VCC = 0 V, V_O = 2.4 V. Whether TIA/EIA-644 itself sets a power-off
limit was **not verified** (the standard's text is licensed); the P4 figure of
20 µA is this repo's own, loose against the datasheets by 5–20×.

## Verification (rows added to `target-spec.md`)

| Row | What | Limit | Conditions |
|---|---|---|---|
| P4 | Pad current, unpowered | ≤ ±20 µA per pad | VCCD = VDDIO = 0 V; both pads of a pair swept 0–2.4 V together and in the partner's differential pattern (one pad at 0.9–1.6 V, the other at its complement about 1.25 V); 125 °C and −40 °C; all five process corners; **driver and pad cell attached** |
| P4a | Junction forward bias | every p+/n-well, n-well/p-substrate and n+/p-substrate junction of the pad-facing devices (switches, well-switch and gate-tracking devices, ESD diode) reverse-biased or ≤ 0.3 V forward over the P4 sweep, reported per device | same sweep |
| P4b | Well and gate tracking | each slice's shared top-switch n-well within 0.3 V of max(VCCD, PADP, PADN) over the sweep; every top-switch gate within 0.3 V of its well when VCCD = 0 V; every thin-oxide terminal pair ≤ 1.98 V in the unpowered state (gate-referenced and channel pairs only: see the amendment of 2026-11-23 below); a 1 ms ramp of VCCD and VDDIO from 0 to nominal and back, with the pad held at 1.25 V, shows no pad-current excursion above ±1 mA | same corners, DC sweep plus one ramp transient |

These rows are measurable by DC and transient simulation of the driver with
the pad cell, then post-layout; silicon confirms them in `measurements/`. They
are **deterministic** over the process grid; no Monte Carlo is needed because
the limits are leakage bounds, not matching.

## Alternatives considered

- **Move P4 to the fallback column** (options b and c above): rejected by the
  ruling. The record keeps the reasoning that would have supported it — the
  custom pad's remaining argument without P4 is seam learning and capacitance
  margin — so that a later reversal is a decision, not a rediscovery.
- **Series isolation element** between pad and switch drains (a thick-oxide
  pass device): keeps the switches' wells grounded but adds series resistance
  and capacitance in the 1 Gb/s path and a second device class at the pad.
  Rejected for the baseline; allowed as the "equivalent the design justifies"
  if the floating well proves unworkable in layout.
- **Well tied to max(VDDIO, V_pad)**: the usual textbook form; rejected here
  because the pad-facing switches are 1.8 V devices and a 3.3 V well would
  reverse-bias their bodies by ~1.8 V in normal operation (item 1 above).
- **Thick-oxide switches, so the well may sit at VDDIO**: this is `DR-002`'s
  rejected "3.3 V switches with level shifters" alternative; speed, not
  stress, rules it out.

## Consequences

- `DR-002`'s device list gains the well-switch and gate-tracking
  `pfet_g5v0d10v5` devices; D4 names them; E8's disabled-state check and P4's
  unpowered check are both run on the same netlist.
- `DR-001`'s custom-pad decision keeps its deciding argument, now stated as
  one half of a joint requirement.
- The floating well's capacitance and the auxiliary devices' leakage become
  part of the T1 evidence (issue #6); a miss on P4–P4b is recorded as a miss,
  and a change to these rows is a new decision record.
- Nothing here touches the clock, serializer or low-swing records.

## Status notes

Proposed; records the operator's ruling of 2026-10-20 and ratifies with the
PR. The mechanism is specified by behaviour (rows P4–P4b) and a reference
implementation; the design records may substitute an equivalent that meets
the same rows, with the body-bias justification above.

**Amendment, operator ruling 2026-12-01 (rjwalters, attended `/fleet:decide`
round 20261201-r23, question r23-lvds211; issue #211): row P4a's junction
list is widened, in this record and in `target-spec.md`, to name the
n+/p-substrate class, and `target-spec.md`'s device list is aligned to this
record's "switches" so that it reaches the bottom NMOS switches.**
[December 1 ruling](https://github.com/2AMLogic/sky130-lvds-tx/issues/211#issuecomment-7331227542)

The unpowered-pad requests (`sim/unpowered-pad/request-sweep-a.json` and
`request-sweep-b.json`) grade the n+/p-substrate junctions at ≤ 0.3 V
forward under P4a. The pad probes `ja_nsub_padp` and `ja_nsub_padn`
measure `V(VSSIO) − V(PAD)` on their respective pads. Each pad connects
to a bottom-switch drain in every slice (`XMSNA` on PADP, `XMSNB` on
PADN), the n+ cathode of the pad diode `XD1` (p-side anode at VSSIO),
and the drain of the grounded-gate clamp `XMESD`. In each slice, four NMOS
terminals connect to the BOT node, each with its body at VSSIO: the `XMSNA`
and `XMSNB` sources, the `XMBN1` drain and the `XMNS` drain. That slice's
`ja_<slice>_mbn` probe therefore reads the signed forward bias of all four
junctions, `V(VSSIO) − V(BOT)`. The `XMNS` source and body both connect to
VSSIO, so that junction is at zero bias by topology.

### P4a probe coverage (2026-12-04 review)

This section lists which probes exist and which readings are missing. It does
not extend row P4a's device list. For devices named as candidates under
[open points](#open-points-recorded-with-the-2026-12-01-amendment-2026-12-29),
[#277](https://github.com/2AMLogic/sky130-lvds-tx/issues/277) decides
inclusion, and an individual report named here is required only if #277
includes the device.

Each DC request grades 69 junction probes against the 0.3 V forward limit.
Eight `ja_pre_*` probes read the individual drain-to-body biases of the
predriver output PMOS devices. Eight `ja_tg*` /
`ja_ntg*` probes each report the worst forward bias across four diffusion
nodes in their group (two outer nodes and two predriver outputs). The P-side isolation
originated in [DR-010](DR-010-predriver-isolation-amends-dr008.md).

The three source-switch probes use the floating well `XMPW` of `XMPS`.
`ja_mpx_t` measures V(TOP) − V(XMPW), `ja_mpx_v` measures V(VDDIO) −
V(XMPW), and `ja_mpx_n` measures V(VSSIO) − V(XMPW). Each reports the
maximum across the four distinct slice wells (main, e0, e1a, e1b). The
report therefore cannot identify which slice produced the 0.642272 V
`ja_mpx_t` reading at the inconclusive sf/−40 °C corner in Sweep B (pinned
#271 and #262 runs; 0.642290 V in the historical #202 rerun).

In each slice the `XMBN1` source and `XMBN2` drain share NBR. Both DC
requests omit their signed forward bias, V(VSSIO) − V(NBR). The four
isolation wells (PWM, PWE, PWN, PWX) likewise lack a substrate-to-well
reading, V(VSSIO) − V(well). Each isolation-gate control inverter has a
PMOS (`XMGI_P_*`) and an NMOS (`XMGI_N_*`) whose drains meet at its
output (`GIM`, `GIE`, `GIN` or `GIX`, respectively). If #277 includes these
inverters, P4a would need individual drain readings, V(output) − V(well) and
V(VSSIO) − V(output). Both DC requests lack these eight readings. The missing and pooled readings
remain open under [#277](https://github.com/2AMLogic/sky130-lvds-tx/issues/277).

Neither DC request grades the signed forward bias at deeper predriver
diffusions on `g_*`, `s1_*` and `s2_*`, or at selector output diffusions
on `pgm`, `ngm`, `pge0`, `nge0`, `pge1` and `nge1`. For example, individual
coverage of the predriver node `s1_ma` would take separate readings for the
`XMP_1ma` drain-to-well junction, V(s1_ma) − V(VCCD), and the
`XMN_1ma` substrate-to-drain junction, V(VSSIO) − V(s1_ma).
`core_max` pools absolute node voltages and supplies neither signed
reading. [#277](https://github.com/2AMLogic/sky130-lvds-tx/issues/277) is to
establish which of these junctions the pads can bias and whether row P4a
includes them; each included junction would be graded at converged P4
corners.

### P4a forward-bias evidence

The table gives the largest signed forward bias over converged corners
in the issue #202 reports. Sweep A used the
development client klt `0.9.3.dev6167+g368d3dedaf37` and Sweep B used
the pinned client `0.9.1`. Both ran ngspice 47 with sky130A open_pdks
`f6eeac7d`, the same model deck (`17c208a6…`), shared testbench
(`77a0a0e7…`) and DUT netlist (`4acd14d6…`).

Both pads connect to ideal voltage sources through 0 V ammeters. With
VSSIO at 0 V, the minimum pad voltage is 0 V in A and +0.9 V in B. The
maximum of `V(VSSIO) − V(PAD)` is therefore 0 V in A and −0.9 V in B.
The `XMSNA`/`XMSNB` drain-substrate, `XD1` cathode-to-substrate and `XMESD`
drain-substrate junctions are at zero or reverse bias by topology for the
P4 stimulus. Row P4a requires per-device reporting of the `XMSNA`/`XMSNB`
and `XD1` junctions; an individual `XMESD` report would be required if #277
includes that clamp. `ja_nsub_padp` and `ja_nsub_padn` each read all the
pad-connected junctions on one pad through one node voltage. The four BOT
readings depend on the solved circuit, and the corner diagnostics determine
which readings the reports grade. Forward-clamp characterization of `XD1`
would use V_pad below VSSIO. Proposed row P4c tests reverse standoff at
2.4 V per device. [DR-013](DR-013-pad-nplus-reverse-standoff.md)

| Junction probe | Sweep A maximum (V) | Sweep B maximum (V) |
|---|---:|---:|
| `ja_nsub_padp`, `ja_nsub_padn` | 0 | −0.900 |
| `ja_main_mbn` | ≈ 0 | −0.393322 |
| `ja_e0_mbn`, `ja_e1a_mbn`, `ja_e1b_mbn` (each) | ≈ 0 | −0.416166 |

Each BOT maximum in Sweep A is within 10⁻¹⁶ V of zero. All four Sweep B
maxima occurred at sf/125 °C. All six probes passed at every converged
corner, four in A and five in B. Each probe's aggregate is
`inconclusive` in both reports. All five −40 °C corners in each sweep
and sf/125 °C in A reported nonconvergence and remain open.
[Issue #202 Sweep A](../../sim/unpowered-pad/results/issue-202/report-sweep-a.json.gz)
and [Sweep B](../../sim/unpowered-pad/results/issue-202/report-sweep-b.json.gz).

Across the n+/p-substrate probes, the largest returned forward bias was
0.284924 V on the N-side isolation NMOS probe `ja_ntgn_e` (B, tt/−40 °C)
in the #202 reports, a superseded-bench reading. In the pinned Sweep B
(#271 and #262), the largest reading over the n+/p-substrate probes
(`ja_nsub_*`, `*_mbn`, `ja_tgn_*`, `ja_ntgn_*`) is 0.290008 V on `ja_tgn_e`
(fs/−40 °C), 10 mV below the limit, at an inconclusive corner. The
0.336727 V excursion at ss/−40 °C is not in this group: `ja_ntg_e` takes
the maximum diffusion voltage minus the well voltage PWX, so it measures
p+/n-well forward bias on the PMOS isolation gates (the N-side probe on
the same nodes, `ja_ntgn_e`, reads −0.00422269 V at that corner). It
reads 0.289613 V at tt/−40 °C and exceeds the limit at ss/−40 °C; that
corner stays inconclusive. The predriver
and source-switch groups also returned values above 0.3 V at sf/−40 °C,
including 0.438366 V on `ja_pre_xpa` in A and 0.642272 V on `ja_mpx_t`
in B (pinned #271 and #262; the superseded #202 bench reads 0.438420 V and
0.642290 V). Those corners likewise remain open.

**The 0.3 V limit at 125 °C (reading, no limit change).** The 0.3 V forward
bound is one number over the whole −40 to 125 °C range. At 125 °C
kT/q = 34.3 mV, so a junction at 0.3 V forward carries about
exp(0.3 / (n × 0.0343)) times its saturation current I_S: about 6.3 × 10³
for unity ideality (n = 1, an illustration) and about 3.35 × 10³ for the
n = 1.0773 of the
[`XD1` diode model](https://github.com/google/skywater-pdk-libs-sky130_fd_pr/blob/f62031a1be9aefe902d6d54cddd6f59b57627436/cells/diode_pw2nd_11v0/sky130_fd_pr__diode_pw2nd_11v0.model.spice).
I_S itself also rises with temperature. For the larger
diffusions that is not "below conduction", and the row does not claim an
iso-current bound: 0.3 V is a screening threshold on signed forward
bias, not a per-junction current limit, and it is not argued here to be
consistent with P4's ±20 µA total. At 125 °C the pad-current limit of P4
is the binding check on conduction, and P4 currently fails there, so no
passing check bounds junction conduction at 125 °C; the junction-area-scaled (iso-current)
reading of 0.3 V is owed with the enumerated junction list at
[#277](https://github.com/2AMLogic/sky130-lvds-tx/issues/277). This note
changes no limit, verdict or ruling.

**Reverse standoff: split out of P4a, not ratified here.** An earlier
revision added to P4a a clause that pad-connected n+/p-substrate junctions
withstand 2.4 V reverse while meeting the P4 total current limit per pad.
That clause is removed from P4a. Its only evidence path is total pad
current, which includes every attached device and cannot attribute
breakdown to `XMSNA`/`XMSNB` (`nfet_01v8`) or `XMESD`
(`esd_nfet_g5v0d10v5`), and that condition currently fails (below).
[DR-013](DR-013-pad-nplus-reverse-standoff.md) records proposed row P4c and
its per-device bench at 2.4 V. The ungraded diagnostics
`tox_nsub_padp` and `tox_nsub_padn` record the applied reverse bias,
2.400 V in A and 1.600 V in B.

### P4 current evidence

**P4 FAIL on the #166 resize (`0a9d14f8…`).** At fs/125 °C the graded
peaks were 39.514 µA in Sweep A and 215.873 µA in Sweep B against the
±20 µA per-pad target. All five graded Sweep B corners failed. Five of ten
corners in each sweep remain ungraded. Full-grid pad-current verification
on the later DUT, `43c5adcf…`, remains open. See the
[2026-12-25 bench record](../../sim/unpowered-pad/RECORD.md#addendum-2026-12-25--unpowered-pad-checks-after-integrating-the-166-resize).

The pre-change #177 Sweep B trace on DUT `1885eec5…` (the #175 baseline)
at ff/−40 °C measured 33.49 µA out of PADP (1.595 V) through the four
`XMWPA`/`XMWPB` well-switch paths to PADN (0.905 V).
[Archived #177 trace](../../sim/unpowered-pad/results/issue-177/trace/request-trace-b/report.json)

The earlier pinned issue #271 and #262 runs (DUT `4acd14d6…`) also miss P4
at converged 125 °C corners. In both runs, the largest absolute pad
currents at the converged corners are 3.72, 15.66 and 31.09 µA in A (tt, ff, fs at 125 °C;
fs is 1.55× the limit) and 207.15, 166.21, 258.71 and 286.10 µA in B (tt,
sf, ff, fs at 125 °C; 8.3–14.3×). The #202 reports, retained as historical
evidence, give the same A fs/125 °C peak and 166.21–286.10 µA across B's
five converged corners. The pinned runs leave −40 °C open. See the
[open-corner disposition](#p4a-open-corner-disposition-2026-12-06) and
the leakage investigation in [#177](https://github.com/2AMLogic/sky130-lvds-tx/issues/177).

### Historical P4a verdict

The base run recorded a P4a **FAIL** on the superseded DUT and bench
(netlist closure `e4e96a1b` and `b1bb6c53`; the later #271 and #262 runs use
design and testbench inputs that hash to `4acd14d6` and `80edfed1`): at converged corners in its Sweep A,
`ja_main_mspa_d` reached 0.503630 V and `ja_pre_xpa` 0.972861 V against the
0.3 V limit. Both n+/p-substrate pad probes, `ja_nsub_padp` and
`ja_nsub_padn`, passed at 0 V forward. Of that report's 38 P4a probes, 26
passed at every one of its seven converged corners (for example
`ja_main_msp_s`, peak 0.0508765 V). [Base run record](../../sim/unpowered-pad/RECORD.md#row-p4a--junction-forward-bias-per-device-fail)

On DUT netlist `4acd14d6…`, the pinned #271 reports
give all 69 P4a probes an `inconclusive` aggregate in each sweep, with
3/10 and 4/10 corners converged (the issue #202 reports likewise give every
P4a probe an `inconclusive` aggregate, with 4/10 and 5/10 corners converged). P4b
grades gate and channel stress separately.

SkyWater lists lower breakdown limits of 10.7 V for the N+ diode test
structure (BVN) and 9.5 V for the N+ peripheral test structure (BVNE).
The 12.636 V breakdown parameter belongs to the separate `XD1` diode
model. These figures provide breakdown-voltage context. For simulated
per-device leakage and the limits of the breakdown models, see
[DR-013](DR-013-pad-nplus-reverse-standoff.md). [SkyWater diode
e-test limits](https://github.com/google/skywater-pdk/blob/7198cf647113f56041e02abf3eb623692820c5e1/docs/rules/device-details/diodes/diodes-table0.rst)
and [pad diode model](https://github.com/google/skywater-pdk-libs-sky130_fd_pr/blob/f62031a1be9aefe902d6d54cddd6f59b57627436/cells/diode_pw2nd_11v0/sky130_fd_pr__diode_pw2nd_11v0.model.spice).

### P4a open-corner disposition (2026-12-06)

**Evidence on DUT `4acd14d6…`: the pinned issue #271 and #262 runs (added 2026-12-07).**
The #271 candidate and the #262 baseline both use the checked-in bench
(SHA-256 `80edfed1…`, read from `environment.netlist_closure` of the
pinned reports; `provenance.input.content_hash` hashes only the
`tb_sweep_a.spice`/`tb_sweep_b.spice` top file and is identical across the
#202, #271 and #262 reports, so it does not distinguish the benches)
under the pinned klt 0.9.1. The #202 reports below use
an earlier bench (`77a0a0e7…`) and are retained as historical evidence only.
In the pinned runs, [Sweep A](../../sim/unpowered-pad/results/issue-271/report-sweep-a.json.gz)
converged at 3 of 10 corners and [Sweep B](../../sim/unpowered-pad/results/issue-271/report-sweep-b.json.gz)
at 4 of 10 (#202: 4 and 5). Open corners: all five −40 °C corners in both
sweeps, sf/125 °C and ss/125 °C in A, and ss/125 °C in B. ss/125 °C is
inconclusive in both pinned sweeps. At the −40 °C corners, 50 signed P4a
readings in A and nine in B exceed 0.3 V (#202: 50 and six). All 69 P4a
probes in every pinned report remain `inconclusive`. The #202 prose
that follows is accurate for those reports; read its corner counts as
historical.

**Later evidence on the #166 resize, DUT `0a9d14f8…` (2026-12-25).** In
[Sweep A](../../sim/unpowered-pad/results/issue-166-merged/resized-sweep-a.json.gz)
and [Sweep B](../../sim/unpowered-pad/results/issue-166-merged/resized-sweep-b.json.gz),
all 69 P4a probes passed at every graded corner (five of 10 in each sweep),
including B at fs/−40 °C, where the unit failed P4. The other corners were
inconclusive or timed out, so every full-grid P4a probe aggregate is `error`.
The netlist on `main` has changed again since that resize (`43c5adcf…`), and
the [bench record](../../sim/unpowered-pad/RECORD.md#addendum-2026-12-25--unpowered-pad-checks-after-integrating-the-166-resize) reports no run on it.

P4a remains proposed. Each pad probe reports a single signed voltage shared
by several junctions. [#277](https://github.com/2AMLogic/sky130-lvds-tx/issues/277)
owns the junction inventory and per-device attribution, including attribution
of the shared pad voltages. Closing P4a requires graded per-device results
for both DC sweeps at all ten P4 corners on the design proposed for acceptance.
The #271 and #262 runs leave every cold corner open, including the sf/−40 °C
readings above 0.3 V on `ja_pre_xpa` and `ja_mpx_t`.

In the issue #202 DC reports, all five −40 °C corners in both sweeps and
sf/125 °C in Sweep A remain open pending a converged rerun. Every P4a probe
has an aggregate status of `inconclusive` in both reports. At the
nonconverged −40 °C corners, 50 signed junction readings in A and six in B
exceed 0.3 V. The largest is 0.642 V on `ja_mpx_t` in B. Per-device
coverage also remains open for the missing and pooled probes described
under [P4a probe coverage](#p4a-probe-coverage-2026-12-04-review).

**Reading of `core_max` 2.082 V (Sweep B, sf/−40 °C).** It occurs at a corner that did not converge, and the report cannot show whether it is a solver artifact or real thin-oxide overstress of the 1.8 V predriver/selector nodes with every rail at 0 V; it is ungraded: it is a maximum of absolute node voltages, and P4b's 1.98 V limit applies to terminal-pair differences, so 2.082 V is not by itself a P4b miss. It is a reason to check the individual terminal pairs. A pinned rerun at the same corner disagrees: #202 returned 2.08182 V, while both the #271 baseline and candidate (klt 0.9.1, [RECORD addendum](../../sim/unpowered-pad/RECORD.md)) returned 0.314092 V, and all three runs were inconclusive at that corner. Device stress there stays unresolved, not passed, until a converged −40 °C rerun with per-node attribution. The two sweeps also used different clients (A: klt `0.9.3.dev6167`, klayout 0.30.13; B: pinned `0.9.1`, klayout 0.28.17) and ngspice 47 binaries that differ by sha256, so nonconvergence in the #202 runs may be solver-dependent. That does not explain the pinned runs: #271 and #262 ran both sweeps on one client (klt 0.9.1, klayout 0.30.14, per the RECORD addenda) and all five −40 °C corners still did not converge in either sweep.

The base run's near-zero `core_max` cannot establish that the deeper core
is unstressed at those corners. In #202, `core_max` spans 0.427–0.660 V
over the five −40 °C corners in A and reaches 2.082 V at sf/−40 °C in B.
It pools absolute node voltages and has no grading limit or `spec_row`.
The reported maximum identifies neither its contributing node nor the
signed forward bias of an individual junction.

The emphasis bias nodes `nge0` and `nge1` and the emphasis predriver
nodes `g_ea`, `g_eb`, `s1_ea` and `s1_eb` are also outside `core_max`.

The widening preserves the P4a limit of 0.3 V, the P4 leakage limit of
±20 µA per pad, and the recorded verdicts. Any change to a number or verdict
requires a new decision record (Consequences above). This amendment
proposes the junction list and device scope only; it is ratified, if at all,
only on human merge approval of the pull request that carries it.

The December 1 ruling in #211 adds the n+/p-substrate class and aligns the
switch lists. The December 7 follow-up asks for a structural junction
inventory, individual probes and a new decision record to propose the
resulting coverage. [Issue #277](https://github.com/2AMLogic/sky130-lvds-tx/issues/277)

## Amendment: 2026-11-23 ruling (junction reading of P4b)

**Operator ruling (rjwalters, 2026-11-23, attended `/fleet:decide` session,
round 20261121-r19, r19-q315, slate r19-s29; issue #178,
[comment 7110164522](https://github.com/2AMLogic/sky130-lvds-tx/issues/178#issuecomment-7110164522)):
P4b covers gate-referenced and channel pairs only.** The ruling does not
change the P4b limit "every thin-oxide terminal pair ≤ 1.98 V in the
unpowered state"; it says which pairs that limit reads. It is recorded
here (issue #203) because until now it lived only on #178, while this
record and `target-spec.md` carried the unqualified text. The P4b row
above is left as written; this section says how to read it.

- **P4b quantities, graded at ≤ 1.98 V.** Of every thin-oxide device
  (`pfet_01v8`, `nfet_01v8`) in the unpowered state: the
  **gate-referenced pairs** (gate to source, gate to drain, gate to
  bulk) and the **channel pair** (drain to source).
- **Junction pairs, graded by forward bias only.** The **drain-bulk and
  source-bulk pairs** of the same devices are junctions, not oxide
  stress. They carry no magnitude limit under P4b: a reverse-biased
  junction reports a negative forward bias and passes, and a magnitude
  above 1.98 V on such a pair is not a P4b miss. The unpowered-pad bench
  grades them as junction measurements at ≤ 0.3 V forward, classed
  p+/n-well, n-well/p-substrate or n+/p-substrate in
  `sim/unpowered-pad/RECORD.md`. Row P4a's text names only the first two
  classes, and its device list in `target-spec.md` names the top switches
  but not the bottom NMOS switches, so the n+/p-substrate pairs (the
  bottom NMOS switch's n+ drain-to-p-substrate junction, the ESD diode
  anode, the ESD NMOS drain) are not yet named by P4a. Widening P4a's
  enumeration is a change to ratified row text and is **remaining work,
  not made here**.
- **Why the reading matters.** The bottom switch's drain is the pad and
  its bulk is the substrate at VSSIO, so with a pad driven to 2.4 V that
  pair is 2.400 V by construction and no tracking arrangement can
  reduce it: under a literal reading P4b could never pass. The junction
  is reverse-biased there (forward bias −2.4 V), which is what the
  forward-bias junction grading reads.
- **Unchanged.** The numeric limits (1.98 V, 0.3 V, ±1 mA), the
  well-tracking and gate-tracking criteria of P4b, the wording of rows
  P4 and P4a, and the powered-state statement of the 1.98 V terminal
  rule (spec row E8, `DR-002` item 2) are not touched. This amendment
  ratifies with the pull request that carries it, as the rest of the
  record does.

The reading is the one the unpowered-pad bench already draws in
`sim/unpowered-pad/tb_unpowered.spice` (its row-P4b "worst thin-oxide
terminal pair" comment): gate-referenced and drain-source pairs are the
P4b stress readings, and drain-bulk and source-bulk pairs are reported as
junction measurements. The amendment makes the spec say what
the bench grades; it changes no bench, request or recorded result.

## Cross-reference: 2026-12-07 (issue #278, `DR-013` proposed)

The n+/p-substrate junctions the amendment above grades by forward bias only
carry a reverse-standoff bound of their own in row P4c (`DR-013`), read per
device at V_pad = 2.4 V. Nothing in this record or in rows P4–P4b changes;
widening row P4a's enumeration stays separate work.

## Open points recorded with the 2026-12-01 amendment (2026-12-29)

This section changes no row, limit or verdict. It supersedes the statements in
the two sections above that row P4a does not yet name the n+/p-substrate class.

- **No unpowered-pad run on the current netlist.** `design/lvds_tx_analog.spice`
  hashes `43c5adcf…`. The cited reports use the base-run netlist or earlier
  DUTs including `1885eec5…` (#177 trace), `57d2db97…` (#174 ramp),
  `4acd14d6…` (#271 and #262) and `0a9d14f8…` (#166 resize).
  P4, P4a and P4b remain unverified on the current design.
- **P4 has a recorded FAIL** ([P4 current evidence](#p4-current-evidence)). The
  ±20 µA target is unchanged.
- **Grid coverage.** The historical base run's Sweep B graded all ten corners
  and failed P4 at all ten, on a superseded DUT and bench
  ([bench record](../../sim/unpowered-pad/RECORD.md#row-p4--pad-current-fail)).
  No P4 or P4a run cited here on a later DUT grades its full corner grid, and
  `43c5adcf…` has no committed P4 sweeps. `gf180-tmds-tx` DR-0027, a
  **proposed** power-sequencing restriction that excludes a powered sink on an
  unpowered transmitter, returns all 45 points of its grid. It illustrates grid
  coverage and is not a ratified power-off leakage limit.
- **Junction grading.** The 2026-11-23 amendment's statement that the bench
  grades drain-bulk and source-bulk pairs as junctions does not hold for every
  such pair. For example, neither DC request grades `V(VSSIO) − V(s1_ma)`, the
  drain junction of `XMN_1ma`; `s1_ma` enters only the ungraded absolute
  maximum `core_max`. Pairs in row P4a's scope require the signed ≤ 0.3 V
  check; individual coverage is open under
  [#277](https://github.com/2AMLogic/sky130-lvds-tx/issues/277).
- **Well tracking (P4b).** The tracking criterion does not cover `XMPW`, the
  bulk of `XMPS`, or the four isolation wells (PWM, PWE, PWN, PWX). No row
  sets a tracking criterion for them.
- **Device list.** A device-by-device enumeration for P4a is left to
  [#277](https://github.com/2AMLogic/sky130-lvds-tx/issues/277), with the
  probes and converged grid it depends on. Reviews of this amendment named
  these candidates beyond the row's device list: `XMBTA`, `XMBTB`, `XMBN1`,
  `XMBN2`, `XMNS`, `XMQTA`, `XMQTB`, the predriver output stages, the
  isolation transmission gates and their four control inverters, the source
  switch and its floating-well network, and `XMESD`.

### P4b terminal-pair evidence

The two DC requests grade the predriver output stages with `tox_pre_ox`
and `tox_pre_ds`. Both requests omit the first-stage gate-to-drain
magnitude `abs(V(g_ma) − V(s1_ma))` for `XMP_1ma` and `XMN_1ma`. Both devices
also need graded gate-to-source, gate-to-bulk and drain-to-source
magnitudes using VCCD for the PMOS source and bulk and
VSSIO for the NMOS source and bulk. The second stage uses `s1_ma` as the
gate and `s2_ma` as the drain. The same checks are owed for the `mb`, `ea`
and `eb` chains. `core_max` reports an ungraded maximum of absolute node
voltages. The terminal-pair magnitudes require their own grades.

Closing P4b requires graded results for both DC sweeps, including
thin-oxide terminal-pair coverage, and the ±1 mA rail-ramp check at all ten
corners on the design proposed for acceptance. The
[#271](../../sim/unpowered-pad/results/issue-271/report-ramp.json.gz) and
[#174](../../sim/unpowered-pad/results/issue-174/report-ramp.json.gz) ramp
reports each pass eight corners and leave tt/−40 °C and sf/−40 °C
inconclusive. Both predate the #166 resize, and the
[bench record](../../sim/unpowered-pad/RECORD.md#addendum-2026-12-25--unpowered-pad-checks-after-integrating-the-166-resize)
reports no ramp on the resize or on `43c5adcf…`.
