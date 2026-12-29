# DR-008: Unpowered behaviour (P4) requires a fail-safe pad and driver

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
driver requirement. Require fail-safe well biasing for ratification.**
The `DR-001` custom-pad decision stands on its original argument. `DR-002` gains
the fail-safe mechanism below as part of the driver it specifies. Reviewer
calls 2–6 of the same review stay recommendations, recorded in
`target-spec.md` under *Open items*, not rulings.

The ±20 µA per-pad target still has a recorded **FAIL**. See
[P4 current evidence](#p4-current-evidence).

## Decision (the mechanism, at spec level)

The top PMOS switches of each H-bridge have their drains at the pads. The
bottom NMOS pad-connected n+ drains sit in the grounded p-substrate, so a
positive pad voltage reverse-biases those junctions. Their gates are not held
low when unpowered: `XMGNA` and `XMGNB` connect them to their slice's BOT node,
which moves with the pads. P4a still requires per-device reporting for the
bottom switches.

1. **Floating n-well for the pad-facing PMOS switches.** Both top switches
   in each slice share one floating n-well. The reference design uses two
   well-switch PMOS devices per pad, a VCCD-to-well path gated by the pad
   and a pad-to-well path gated by VCCD. P4b checks the shared well against
   `max(VCCD, VPADP, VPADN)`. The design uses the 1.62–1.98 V core rail
   as the powered reference to keep the switch body bias within its 1.8 V
   device operating range. A 3.3 V well could put about 1.8 V of reverse
   body bias on the thin-oxide devices in normal operation. When unpowered,
   the well is intended to follow the higher pad and limit forward bias at
   the pad-connected drains. P4a grades junction bias and P4b grades well
   tracking over the sweep.
2. **Gate tracking for the switch gates.** When VCCD = 0 V the predriver
   output is undefined. The well-to-gate ties `XMGTA`/`XMGTB` and pad-to-gate
   ties `XMGT2A`/`XMGT2B` raise the top-switch gate voltage to reduce
   conduction through the switch channels. They are intended to release
   the gates to the predriver when VCCD is powered. In the unpowered
   differential sweep, the ties provide a path between the pads through
   the gate nodes and the shared `WELL`. The pad-to-well switches
   `XMWPA`/`XMWPB` provide another path through `WELL`.
3. **Device class of the auxiliary devices.** The well-switch and
   gate-tracking devices use `pfet_g5v0d10v5` (thick oxide). With VCCD off,
   pad-connected devices can see 2.4 V between gate and source, above the
   1.98 V thin-oxide limit. Size the devices for both tracking and pad
   current. At fs/125 °C in the December 7 #177 trace (DUT `57d2db97…`),
   the high pad at 1.600 V with its partner at 0.900 V supplied 33.580 µA
   through the `XMWP` branches and 123.502 µA through the `XMGT2` branches,
   summed over the four slices. Each group alone exceeded the ±20 µA
   per-pad limit. [Sweep B endpoint measurements](../../sim/unpowered-pad/RECORD.md#endpoint-current-balance-on-the-merged-circuit)
4. **The current source needs no measure of its own** (historical
   topology; superseded for the source switch by the 2026-12-06 probe
   coverage below, where `ja_mpx_t` measures V(TOP) − V(XMPW)). The
   original claim, that its drain is the switch source
   node with no DC path from the pad while both switches are off, and that the
   device's own n-well is at VDDIO = 0 V, is struck whole. In the netlist
   reviewed on 2026-12-06 (DUT `4acd14d6…`) `XMQTA`/`XMQTB` connect the pads to TOP independently of the
   switches' state, `XMPWA`/`XMPVA` drive the floating well XMPW, `XMPS`'s
   bulk is XMPW and its drain is TOP, so TOP is reachable from the pad and
   `ja_mpx_t` reads 0.642272 V on that DUT (at the inconclusive Sweep B
   sf/−40 °C corner of the pinned #271 and #262 runs).
5. **The ESD network** connects to VSSIO only, as required by `DR-001`.
   P4 applies the ±20 µA limit to the total current at each pad with the
   driver and pad cell attached. That current includes diode reverse leakage,
   off-state leakage through the clamp and switches, and pad-to-pad currents
   through the driver.
6. **Budget.** The well-switch drains add to the pad node; they count under
   P1's *LVDS driver drains ≤ 0.5 pF* allocation, not as new budget. The
   floating well is per switch pair: each of the four slices has its own
   well, shared by that slice's two top switches.

The technique is the standard fail-safe / "floating-well" I/O method
(Pelgrom and Dijkstra, "A 3/5 V compatible I/O buffer", IEEE J. Solid-State
Circuits, vol. 30, no. 7, 1995, is the public reference the reviewer knows
for it; cited from memory, not re-read for this record).

P4 sets a project simulation target of ±20 µA per pad over −40 to 125 °C.
The datasheet limits below apply under each part's specified conditions.
At VCC = 0 V and V_O = 2.4 V,
TI specifies ±4 µA for SN55LVDS31 (−55 to +125 °C,
§7.5) and ±1 µA for SN65LVDS31 (−40 to +85 °C, §7.6); the section
attribution is corrected by `DR-014`. P4 allows five
times the SN55 limit at the shared 125 °C endpoint. TI specifies ±20 µA
for DS90LV047A at V_OUT = 0 or 3.6 V, VCC = 0 V or open, but only over −40
to +85 °C. TI DS90LV049Q (AEC-Q100 Grade 1, −40 to +125 °C) specifies
I_OFF ±20 µA maximum at V_OUT = 0 V or 3.6 V with V_DD = 0 V or open
(TI SNLS300D rev D, electrical characteristics table and recommended
operating conditions, pp. 2–3, verified by the market-key review of
2026-12-07). This is a fixed-bias precedent for the target magnitude at
125 °C. Comparability under P4's complementary-pad sweep remains open.
For scale, the silicon junction saturation-current model
I_S ∝ T³·exp(−E_g/kT), with E_g fixed at 1.12 eV, gives
I_S(398.15 K) / I_S(358.15 K) ≈ 53. The DS90LV047A datasheet provides no 125 °C
pad-current limit for that part. Analog Devices specifies ±10 µA for the
ADN4661 through +85 °C with VCC = 0 V and VOUT at VCC or GND. The ±20 µA
target is this repo's own, 5–20× looser than the SN55 and SN65 limits at
their respective endpoints. P4 applies to both pads swept together and to
a differential pair as specified below. Whether TIA/EIA-644 sets a
power-off limit remains unverified.
[TI SLLS261N, §§7.3, 7.5–7.6](https://www.ti.com/lit/ds/symlink/sn65lvds31.pdf),
[TI SNLS044D, §§6.3, 6.5](https://www.ti.com/lit/ds/symlink/ds90lv047a.pdf),
[TI SNLS300D, recommended operating conditions and electrical characteristics](https://www.ti.com/lit/ds/symlink/ds90lv049q-q1.pdf)
and [ADN4661, Table 1](https://www.analog.com/media/en/technical-documentation/data-sheets/ADN4661.pdf).

## Verification (rows added to `target-spec.md`)

| Row | What | Limit | Conditions |
|---|---|---|---|
| P4 | Pad current, unpowered | ≤ ±20 µA per pad | VCCD = VDDIO = 0 V; both pads of a pair swept 0–2.4 V together and in the partner's differential pattern (one pad at 0.9–1.6 V, the other at its complement about 1.25 V); 125 °C and −40 °C; all five process corners; **driver and pad cell attached** |
| P4a | Junction forward bias | For each listed device, report the signed forward bias of every p+/n-well, n-well/p-substrate and n+/p-substrate junction over the P4 sweep, including junctions at zero or reverse bias. Each junction must stay at or below 0.3 V forward. The devices are the top and bottom bridge switches (including `XMSNA` and `XMSNB` in each slice), the well-switch and gate-tracking devices, the BOT bias network (`XMBTA`, `XMBTB`, `XMBN1` and `XMBN2` in each slice), the current sink (`XMNS` in each slice), the pad-to-TOP diode pair (`XMQTA` and `XMQTB` in each slice), the predriver output stages, the isolation transmission gates and the four isolation-gate control inverters (outputs `GIM`, `GIE`, `GIN` and `GIX`), the source switch and its floating-well network, the pad diode `XD1`, and the grounded-gate NMOS `XMESD`. | Proposed. Same sweep and corners as P4. A junction without a per-device reading or a corner without a converged run remains open. See [probe coverage](#p4a-probe-coverage-2026-12-04-review) and the [2026-12-06 open-corner disposition](#p4a-open-corner-disposition-2026-12-06). The `XMBN1`/`XMBN2` junctions at NBR have no reading and stay open under [#277](https://github.com/2AMLogic/sky130-lvds-tx/issues/277). |
| P4b | Well and gate tracking | Keep each slice's shared floating n-well within 0.3 V of `max(VCCD, VPADP, VPADN)` over the sweep. With VCCD = 0 V, keep every top-switch gate within 0.3 V of its well. In the unpowered state, each thin-oxide device's gate-to-source, gate-to-drain, gate-to-bulk and drain-to-source voltage magnitudes must be ≤ 1.98 V. A 1 ms ramp of VCCD and VDDIO from 0 V to nominal and back with the pad held at 1.25 V must keep the pad current within the project limit of ±1 mA. | Same corners as P4, DC sweep plus one ramp transient. See the [2026-11-23 ruling](#amendment-2026-11-23-ruling-junction-reading-of-p4b) for the terminal-pair scope and P4a for signed junction forward bias. See [P4b terminal-pair evidence](#p4b-terminal-pair-evidence) for the ungraded pairs. |

These rows are measurable by DC and transient simulation of the driver with
the pad cell, then post-layout; silicon confirms them in `measurements/`. They
are **deterministic** over the process grid; no Monte Carlo is needed because
the limits are leakage bounds, not matching.

P4b’s ±1 mA excursion during the 1 ms rail ramp is a project limit.
The cited transmitter datasheets provide no numerical limit for this ramp.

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
- **Well tied to `max(VDDIO, VPADP, VPADN)`.** The choice was rejected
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

Proposed; records the operator's ruling of 2026-10-20 and is ratified, if at
all, only on human merge approval of the PR. The mechanism is specified by behaviour (rows P4–P4b) and a reference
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
output (`GIM`, `GIE`, `GIN` or `GIX`, respectively). P4a needs individual
drain readings, V(output) − V(well) and V(VSSIO) − V(output). Both DC
requests lack these eight readings. The missing and pooled readings
remain open under [#277](https://github.com/2AMLogic/sky130-lvds-tx/issues/277).

Neither DC request grades the signed forward bias at deeper predriver
diffusions on `g_*`, `s1_*` and `s2_*`, or at selector output diffusions
on `pgm`, `ngm`, `pge0`, `nge0`, `pge1` and `nge1`. For example, the
predriver node `s1_ma` needs separate readings for the
`XMP_1ma` drain-to-well junction, V(s1_ma) − V(VCCD), and the
`XMN_1ma` substrate-to-drain junction, V(VSSIO) − V(s1_ma).
`core_max` pools absolute node voltages and supplies neither signed
reading. Closure under [#277](https://github.com/2AMLogic/sky130-lvds-tx/issues/277)
requires establishing which of these junctions the pads can bias and
grading each reachable junction at converged P4 corners.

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
P4 stimulus. They still require per-device reporting. The four BOT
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
exp(0.3 / 0.0343) ≈ 6.3 × 10³ times its saturation current I_S, and I_S
itself rises about 53× from 85 to 125 °C (above). For the larger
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

P4a remains proposed. The pad topology explains the two pad-probe values.
Closing P4a requires converged evidence across the P4 grid and individual
readings for the junctions in scope. The pinned runs leave every cold
corner open, including the sf/−40 °C readings above 0.3 V on `ja_pre_xpa`
and `ja_mpx_t`.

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
P4b covers gate-referenced and channel pairs only.** This ruling specifies
which terminal pairs the 1.98 V limit applies to in the unpowered state.
Issue #203 records it here and in `target-spec.md`.

- **P4b quantities, graded at ≤ 1.98 V.** Of every thin-oxide device
  (`pfet_01v8`, `nfet_01v8`) in the unpowered state: the
  **gate-referenced pairs** (gate to source, gate to drain, gate to
  bulk) and the **channel pair** (drain to source).
- **Junction pairs.** P4a applies the ≤ 0.3 V signed forward-bias limit
  to drain-bulk and source-bulk junctions in scope. The DC requests grade
  the junctions they probe. The [P4a probe coverage](#p4a-probe-coverage-2026-12-04-review)
  section identifies individual, missing and pooled readings. The
  2026-12-01 amendment in Status notes widened P4a to include the
  n+/p-substrate class and the bottom NMOS switches.
- **Why the reading matters.** The bottom switch's drain is the pad and
  its bulk is the substrate at VSSIO, so with a pad driven to 2.4 V that
  pair is 2.400 V by construction and no tracking arrangement can
  reduce it: under a literal reading P4b could never pass. The junction
  is reverse-biased there (forward bias −2.4 V), which is what the
  forward-bias junction grading reads.
- The ruling retains the numeric limits (1.98 V, 0.3 V, ±1 mA), the
  P4b tracking criteria and the powered-state rule in E8 (`DR-002` item 2).
  Human merge approval is required for ratification.

The unpowered-pad DC requests use gate-referenced and drain-source pairs
for the P4b stress readings and signed forward bias for the junctions they
probe under P4a. For P4b well tracking, every `wt_*` measurement compares
one slice's well with `VREFMAX`, defined in `tb_unpowered.spice` as
`max(VCCD, VPADP, VPADN)`. This uses the higher pad with VCCD at 0 V in the
differential sweep.

### P4b terminal-pair evidence

`tox_pre_ox` and `tox_pre_ds` grade the predriver output stages. The first
two inverter stages of each predriver chain still need graded measurements.
For `XMP_1ma` and `XMN_1ma`, the gate-to-drain magnitude is
`|V(g_ma) − V(s1_ma)|`. Both devices also need gate-to-source, gate-to-bulk and
drain-to-source magnitudes using VCCD for the PMOS source and bulk and
VSSIO for the NMOS source and bulk. The second stage uses `s1_ma` as the
gate and `s2_ma` as the drain. The same checks are owed for the `mb`, `ea`
and `eb` chains. `core_max` pools absolute node voltages and supplies no
grade for these differences. Closing P4b requires graded terminal-pair
coverage for the thin-oxide devices and converged evidence across both DC
sweeps on the design proposed for acceptance.

Closing P4b also requires the ±1 mA rail-ramp check at all ten corners. The
[#271](../../sim/unpowered-pad/results/issue-271/report-ramp.json.gz) and
[#174](../../sim/unpowered-pad/results/issue-174/report-ramp.json.gz) ramp
reports each pass eight corners and leave tt/−40 °C and sf/−40 °C
inconclusive. Both predate the #166 resize, and the
[bench record](../../sim/unpowered-pad/RECORD.md#addendum-2026-12-25--unpowered-pad-checks-after-integrating-the-166-resize)
reports no ramp on the resize or on `43c5adcf…`. A converged ten-corner ramp
on the design proposed for acceptance remains outstanding.

## Cross-reference: 2026-12-07 (issue #278, `DR-013` proposed)

The 2026-12-01 amendment above includes the pad-connected n+/p-substrate
junctions in P4a's 0.3 V forward-bias criterion. Proposed row P4c reads their
reverse current per device at V_pad = 2.4 V. Its committed report passes
eight corners and leaves `sf`/125 °C and `ss`/125 °C inconclusive.
[DR-013](DR-013-pad-nplus-reverse-standoff.md)
