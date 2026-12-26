# DR-008: Unpowered behaviour (P4) is a joint pad-and-driver requirement, met by fail-safe well biasing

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
driver requirement, met with fail-safe well biasing, and then ratify.** The
`DR-001` custom-pad decision stands on its original argument; `DR-002` gains
the fail-safe mechanism below as part of the driver it specifies. Reviewer
calls 2–6 of the same review stay recommendations, recorded in
`target-spec.md` under *Open items*, not rulings.

## Decision (the mechanism, at spec level)

The pad-facing devices are the two top PMOS switches of each H-bridge (drains
at the pad) and, through them, the PMOS current source; the bottom NMOS
switches' n+ drains sit in the grounded p-substrate and are reverse-biased for
any positive pad voltage, so they need no measure beyond a gate held low.

1. **Floating n-well for the pad-facing PMOS switches.** The n-well of each
   top switch pair is not tied to a rail. It is tied to **max(VCCD, V_pad)**
   through two small well-switch PMOS devices: one from VCCD to the well,
   gated by the pad; one from the pad to the well, gated by VCCD. Powered,
   the well sits at VCCD (1.62–1.98 V) and the switch sees a body bias of at
   most a few hundred millivolts, inside the 1.8 V device's normal operating
   region. Unpowered, the well follows the pad, so the drain-to-well junction
   never forward-biases. The well-to-substrate junction is reverse-biased in
   both cases. The reference is VCCD rather than VDDIO on purpose: a well at
   3.3 V would put ~1.8 V of reverse body bias on thin-oxide devices in
   normal operation, which is outside what `DR-002`'s ≤ 1.98 V terminal rule
   intends for the switch devices. (A design record may choose another
   reference if it shows the body-bias stress is acceptable; the spec
   requirement is the behaviour in rows P4–P4b, not the reference node.)
2. **Gate tracking for the switch gates.** When VCCD = 0 V the predriver
   output is undefined and would otherwise leave a PMOS switch on with its
   gate at 0 V. A gate-tracking PMOS from the well to each top-switch gate,
   gated by VCCD, pulls the gate to the well potential when VCCD is absent,
   so the switch is off and the pad-to-source-node path is open. Powered,
   that device is off (its gate is at VCCD, above the well by at most the
   well-switch drop) and does not load the predriver.
3. **Device class of the auxiliary devices.** The well-switch and
   gate-tracking devices are `pfet_g5v0d10v5` (thick oxide): in the 2.4 V
   power-off test their gate-to-source voltage reaches 2.4 V, above the
   1.98 V thin-oxide limit of D4. They carry no signal current and can be
   minimum-size, so their speed does not matter.
4. **The current source needs no measure of its own** (historical
   topology; superseded for the source switch by the 2026-12-06 probe
   coverage below, where `ja_mpx_t` measures V(TOP) − V(XMPW) in the
   reviewed netlist). The original claim, that its drain is the switch source
   node with no DC path from the pad while both switches are off, and that the
   device's own n-well is at VDDIO = 0 V, is struck whole. In the reviewed
   netlist `XMQTA`/`XMQTB` connect the pads to TOP independently of the
   switches' state, `XMPWA`/`XMPVA` drive the floating well XMPW, `XMPS`'s
   bulk is XMPW and its drain is TOP, so TOP is reachable from the pad and
   `ja_mpx_t` reads 0.642272 V (at the inconclusive sf/−40 °C corner).
5. **The ESD network** stays as `DR-001` decides: to VSSIO only. Its reverse
   leakage (diode) and off-state leakage (snapback NMOS) are inside the P4
   limit, together with the well-switch and gate-tracking devices'
   subthreshold leakage and the thin-oxide switches' off leakage.
6. **Budget.** The well-switch drains add to the pad node; they count under
   P1's *LVDS driver drains ≤ 0.5 pF* allocation, not as new budget. The
   floating well is per switch pair, so each lane's two top switches share
   one well.

The technique is the standard fail-safe / "floating-well" I/O method
(Pelgrom and Dijkstra, "A 3/5 V compatible I/O buffer", IEEE J. Solid-State
Circuits, vol. 30, no. 7, 1995, is the public reference the reviewer knows
for it; cited from memory, not re-read for this record).

P4 sets a target of ±20 µA per pad, claimed over −40 to 125 °C. At VCC = 0 V and V_O = 2.4 V,
TI specifies ±4 µA for SN55LVDS31 (−55 to +125 °C,
§7.5) and ±1 µA for SN65LVDS31 (−40 to +85 °C, §7.6); the section
attribution is corrected by `DR-014`. P4 allows five
times the SN55 limit at the shared 125 °C endpoint. TI specifies ±20 µA
for DS90LV047A at V_OUT = 0 or 3.6 V, VCC = 0 V or open, but only over −40
to +85 °C. TI DS90LV049Q (AEC-Q100 Grade 1, −40 to +125 °C) specifies
I_OFF ±20 µA maximum (TI SNLS300D rev D, electrical characteristics table and
recommended operating conditions, p. 2–3); that table was fetched and read by
the market-key review of 2026-12-07, which is the provenance of this anchor in
both this record and `target-spec.md`. It makes the ±20 µA target defensible at 125 °C
without resting on the saturation-current argument below. For scale, the silicon junction saturation-current model
I_S ∝ T³·exp(−E_g/kT), with E_g fixed at 1.12 eV, gives
I_S(398.15 K) / I_S(358.15 K) ≈ 53. The DS90LV047A datasheet provides no 125 °C
pad-current limit for that part. Analog Devices specifies ±10 µA for the
ADN4661 through +85 °C with VCC = 0 V and VOUT at VCC or GND. The ±20 µA
target is this repo's own, 5–20× looser than the SN55 and SN65 limits at
their respective endpoints. P4 applies to both pads swept together and to
a differential pair as specified below. Whether TIA/EIA-644 sets a
power-off limit remains unverified.
[TI SLLS261N, §§7.3, 7.5–7.6](https://www.ti.com/lit/ds/symlink/sn65lvds31.pdf),
[TI SNLS044D, §§6.3, 6.5](https://www.ti.com/lit/ds/symlink/ds90lv047a.pdf)
and [ADN4661, Table 1](https://www.analog.com/media/en/technical-documentation/data-sheets/ADN4661.pdf).

## Verification (rows added to `target-spec.md`)

| Row | What | Limit | Conditions |
|---|---|---|---|
| P4 | Pad current, unpowered | ≤ ±20 µA per pad | VCCD = VDDIO = 0 V; both pads of a pair swept 0–2.4 V together and in the partner's differential pattern (one pad at 0.9–1.6 V, the other at its complement about 1.25 V); 125 °C and −40 °C; all five process corners; **driver and pad cell attached** |
| P4a | No forward-biased junction | Every p+/n-well, n-well/p-substrate and n+/p-substrate junction reachable from the pads (a junction that can conduct appreciably: its terminals are joined to a pad through a device channel or junction that can itself be on or forward biased with every rail at 0 V over the P4 sweep, not merely a junction with some diffusion path to a pad; the list below is illustrative, not exhaustive) must stay at or below 0.3 V forward over the P4 sweep, reported per device. These junctions include those of the bridge switches, well-switch and gate-tracking devices, predriver output stages and isolation transmission gates, the source switch and its floating-well network, and the ESD diode and grounded-gate NMOS. | same sweep. Coverage exceptions, which do not relax the per-device requirement: probes that pool nodes (`ja_tg*`, `ja_ntg*`, `ja_mpx_*`) report only the pooled worst case, and the substrate-to-well junctions of the four isolation wells (PWM/PWE/PWN/PWX) and the isolation-gate-driver drains have no probe. This exception list is itself partial: the `XMBN1` source and `XMBN2` drain, which share NBR, also have no P4a measurement, and deeper diffusions remain open pending reachability analysis, tracked at [#277](https://github.com/2AMLogic/sky130-lvds-tx/issues/277); the extent of P4a is its ratified text, the #277 list is evidence for it, and a change to that extent needs a new decision record (see **P4a probe coverage** and the 2026-12-06 disposition below). Those junctions are open, not passed. For the current open corners see the [2026-12-06 open-corner disposition](#p4a-open-corner-disposition-2026-12-06). |
| P4b | Well and gate tracking | the floating well within 0.3 V of max(VCCD, V_pad) over the sweep; every top-switch gate within 0.3 V of its well when VCCD = 0 V; every thin-oxide terminal pair ≤ 1.98 V in the unpowered state (gate-referenced and channel pairs only: see the amendment of 2026-11-23 below); a 1 ms ramp of VCCD and VDDIO from 0 to nominal and back, with the pad held at 1.25 V, shows no pad-current excursion above ±1 mA | same corners, DC sweep plus one ramp transient |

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

Proposed; records the operator's ruling of 2026-10-20 and is ratified, if at
all, only on human merge approval of the PR. The mechanism is specified by behaviour (rows P4–P4b) and a reference
implementation; the design records may substitute an equivalent that meets
the same rows, with the body-bias justification above.

**Amendment, operator ruling 2026-12-01 (rjwalters, attended `/fleet:decide`
round 20261201-r23, question r23-lvds211; issue #211): row P4a's junction
list is widened, in this record and in `target-spec.md`, to name the
n+/p-substrate class, and `target-spec.md`'s device list is aligned to this
record's "switches" so that it reaches the bottom NMOS switches.**

The unpowered-pad requests (`sim/unpowered-pad/request-sweep-a.json` and
`request-sweep-b.json`) grade the n+/p-substrate junctions at ≤ 0.3 V
forward under P4a. The pad probes `ja_nsub_padp` and `ja_nsub_padn`
measure `V(VSSIO) − V(PAD)` on their respective pads. Each pad connects
to a bottom-switch drain in every slice (`XMSNA` on PADP, `XMSNB` on
PADN), the n+ cathode of the pad diode `XD1` (p-side anode at VSSIO),
and the drain of the grounded-gate clamp `XMESD`. Both bottom-switch sources
connect to their slice's BOT node and their bodies to VSSIO. The
`ja_<slice>_mbn` probe therefore measures their source/body forward bias,
`V(VSSIO) − V(BOT)`.

**P4a probe coverage (2026-12-04 review).** Each DC request grades 69
junction probes against the 0.3 V forward limit. Eight `ja_pre_*` probes
read the individual predriver output PMOS drains. Eight `ja_tg*` /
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
reading, V(VSSIO) − V(well). The isolation gate drivers (GIM, GIE, GIN,
GIX, respectively) also lack individual PMOS and NMOS drain readings,
V(driver output) − V(well) and V(VSSIO) − V(driver output). These gaps
and the pooled readings leave P4a's per-device verification incomplete.

**Forward-bias evidence.** The table gives the largest signed forward bias
over converged corners in the issue #202 reports. Sweep A used the
development client klt `0.9.3.dev6167+g368d3dedaf37` and Sweep B used
the pinned client `0.9.1`. Both ran ngspice 47 with sky130A open_pdks
`f6eeac7d`, the same model deck (`17c208a6…`), shared testbench
(`77a0a0e7…`) and DUT netlist (`4acd14d6…`).

Both pads connect to ideal voltage sources through 0 V ammeters. With
VSSIO at 0 V, the minimum pad voltage is 0 V in A and +0.9 V in B. Each pad's
signed forward-bias probe, `V(VSSIO) − V(PAD)`, therefore returns a
maximum of 0 V in all ten A units and −0.9 V in all ten B units.
The four BOT readings depend on the solved circuit.

**The two pad probes are satisfied by construction under the present P4
stimulus.** `ja_nsub_padp` and `ja_nsub_padn` are `MAX par('v(VSSIO) −
v(PAD)')` (`request-sweep-a.json`). VSSIO is an ideal 0 V source and each
pad reaches its source through a 0 V ammeter, so V(PAD) equals the swept
value (`.dc VPSRC 0 2.4` in A, `0.9 1.6` in B). The probe is therefore
`−V(PAD) ≤ 0` for any circuit and cannot approach +0.3 V. Their 0 V and
−0.9 V readings are unconditional passes. With V_pad ≥ 0 and VSSIO = 0 the
`XMSNA`/`XMSNB` drain-substrate, `XD1` cathode and `XMESD` drain junctions are
reverse biased or at zero bias throughout the sweep, so the 0.3 V forward
limit holds for them by topology. Proposed row P4c tests reverse standoff
with a separate per-device bench. [DR-013](DR-013-pad-nplus-reverse-standoff.md)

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

**The P4 current condition fails at converged corners.** In the pinned
issue #271 and #262 runs (identical in both), `max |ipad*|` at the
converged corners is 3.72, 15.66 and 31.09 µA in A (tt, ff, fs at 125 °C;
fs is 1.55× the limit) and 207.15, 166.21, 258.71 and 286.10 µA in B (tt,
sf, ff, fs at 125 °C; 8.3–14.3×). The #202 reports, retained as historical
evidence, give the same A fs/125 °C peak and 166.21–286.10 µA across B's
five converged corners. The P4 leakage failure remains open. Its investigation and
verification are tracked separately. [Issue #177](https://github.com/2AMLogic/sky130-lvds-tx/issues/177).
The base record's
[Row P4a](../../sim/unpowered-pad/RECORD.md#row-p4a--junction-forward-bias-per-device-fail)
is a **FAIL**, not a pass, historical to the superseded DUT and bench
(netlist closure `e4e96a1b` and `b1bb6c53`; the reviewed head's design and
testbench hash to `4acd14d6` and `80edfed1`): at converged corners in its Sweep A,
`ja_main_mspa_d` reached 0.503630 V and `ja_pre_xpa` 0.972861 V against the
0.3 V limit. Both n+/p-substrate pad probes, `ja_nsub_padp` and
`ja_nsub_padn`, passed at 0 V forward. Of that report's 38 P4a probes, 26
passed at every one of its seven converged corners (for example
`ja_main_msp_s`, peak 0.0508765 V); the measured failures above establish
the row verdict. The current P4a evidence is the pinned #271 reports, which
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

**Current evidence: the pinned issue #271 and #262 runs (added 2026-12-07).**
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

This disposition proposes the P4a text for ratification with less corner coverage than the
nearest sibling precedent. `2AMLogic/gf180-io-ring@d733285`
`spec/decisions/0008-core-rail-clamp-budget.md` checks `v_peak` at all 15
PVT corners of its DR-0002 and names the binding corner (3.881 V at `ss`,
125 °C). Here no −40 °C corner converged in any current sweep and all 69
P4a probes are `inconclusive`, so the evidence standard is lower. The
amendment records the widened junction list and carries the open corners
forward as open, not passed. It changes no limit and no verdict.

In the issue #202 DC reports, all five −40 °C corners in both sweeps and
sf/125 °C in Sweep A remain open pending a converged rerun. Every P4a probe
has an aggregate status of `inconclusive` in both reports. At the
nonconverged −40 °C corners, 50 signed junction readings in A and six in B
exceed 0.3 V. The largest is 0.642 V on `ja_mpx_t` in B. Per-device
coverage also remains open for the missing and pooled probes described
under **P4a probe coverage** above.

**Reading of `core_max` 2.082 V (Sweep B, sf/−40 °C).** It occurs at a corner that did not converge, and the report cannot show whether it is a solver artifact or real thin-oxide overstress of the 1.8 V predriver/selector nodes with every rail at 0 V; it is ungraded: it is a maximum of absolute node voltages, and P4b's 1.98 V limit applies to terminal-pair differences, so 2.082 V is not by itself a P4b miss. It is a reason to check the individual terminal pairs. A pinned rerun at the same corner disagrees: #202 returned 2.08182 V, while both the #271 baseline and candidate (klt 0.9.1, [RECORD addendum](../../sim/unpowered-pad/RECORD.md)) returned 0.314092 V, and all three runs were inconclusive at that corner. Device stress there stays unresolved, not passed, until a converged −40 °C rerun with per-node attribution. The two sweeps also used different clients (A: klt `0.9.3.dev6167`, klayout 0.30.13; B: pinned `0.9.1`, klayout 0.28.17) and ngspice 47 binaries that differ by sha256, so nonconvergence in the #202 runs may be solver-dependent. That does not explain the pinned runs: #271 and #262 ran both sweeps on one client (klt 0.9.1, klayout 0.30.14, per the RECORD addenda) and all five −40 °C corners still did not converge in either sweep.

The base run's near-zero `core_max` cannot establish that the deeper core
is unstressed at those corners. In #202, `core_max` spans 0.427–0.660 V
over the five −40 °C corners in A and reaches 2.082 V at sf/−40 °C in B.
It pools absolute node voltages and has no grading limit or `spec_row`.
The reported maximum identifies neither its contributing node nor the
signed forward bias of an individual junction.

Neither DC request grades the diffusions on the predriver's `g_*`, `s1_*`
and `s2_*` nets or the selector output diffusions on the `pgm`, `ngm`,
`pge0` and `pge1` bias nets that feed the slice switches (`XMPS` and
`XMNS`). The emphasis slices' `nge0` and `nge1` also lack junction probes
and are outside `core_max`, as are the emphasis predriver’s `g_ea`, `g_eb`,
`s1_ea` and `s1_eb`. Closing this gap requires establishing which
of these junctions the pads can bias and reporting the signed forward bias
per reachable device at converged P4 corners.

The widening preserves the P4a limit of 0.3 V, the P4 leakage limit of
±20 µA per pad, and the recorded verdicts. Any change to a number or verdict
requires a new decision record (Consequences above). This amendment
proposes the junction list and device scope only; it is ratified, if at all,
only on human merge approval of the pull request that carries it.

**Dispositions of ratification-review findings on the P4a widening.**
These are written down so they are not raised again unanswered; none moves a
number, limit or verdict.

- *Ratified on topology, not measurement (corners).* No −40 °C corner has
  converged in any current sweep (the pinned #271 and #262 runs and the #202
  reruns), so the widened row has no current −40 °C measurement; the
  superseded base run's converged −40 °C corners are on the superseded DUT
  and bench and do not establish it. It is proposed on the topology argument
  above where it says so, and the unconverged corners are open, not passed.
  The row in `target-spec.md` states this without counts.
- *Reachability inventory and reverse standoff.* The P4a inventory remains
  open under [#277](https://github.com/2AMLogic/sky130-lvds-tx/issues/277).
  Issue #278 delivered the separate proposed row P4c and its bench.
  [DR-013](DR-013-pad-nplus-reverse-standoff.md)
- *Volatile evidence kept out of the ratified cell.* Corner counts, probe
  inventories and run pointers live in this record and in
  `sim/unpowered-pad/RECORD.md`; the `target-spec.md` row carries only the
  stable statements and the #277 and DR-013 pointers.
- *Extent of "reachable" (disputed as an edit to this PR).* Issue #211's
  ruling placed the enumeration at #277. The row's extent therefore stays the
  ratified text, with the enumeration as its evidence, and a change to that
  extent needs a new decision record (Consequences). Whether to restate
  "reachable" structurally rather than by what can be on or forward biased is
  a ruling for the ratification review or the operator, not a Doctor edit.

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
  `sim/unpowered-pad/RECORD.md`. At the time of the 2026-11-23 ruling, row
  P4a named only the first two classes, and its device list in
  `target-spec.md` named only the top switches. The 2026-12-01 amendment
  in Status notes widened P4a to include the n+/p-substrate class and the
  bottom NMOS switches.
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
  is ratified, if at all, only on human merge approval of the pull request that carries it, as the rest of the
  record does.

The reading is the one the unpowered-pad bench already draws in
`sim/unpowered-pad/tb_unpowered.spice` (its row-P4b "worst thin-oxide
terminal pair" comment): gate-referenced and drain-source pairs are the
P4b stress readings, and drain-bulk and source-bulk pairs are reported as
junction measurements. The amendment makes the spec say what
the bench grades; it changes no bench, request or recorded result.

## Cross-reference: 2026-12-07 (issue #278, `DR-013` proposed)

The 2026-12-01 amendment above includes the pad-connected n+/p-substrate
junctions in P4a's 0.3 V forward-bias criterion. Proposed row P4c reads their
reverse current per device at V_pad = 2.4 V. Its committed report passes
eight corners and leaves `sf`/125 °C and `ss`/125 °C inconclusive.
[DR-013](DR-013-pad-nplus-reverse-standoff.md)
