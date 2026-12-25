# DR-013: Reverse standoff of the pad-facing junctions, read per device (proposed; adds row P4c)

- **Status**: proposed. Agents do not ratify; rows P4, P4a and P4b are **unchanged**, and no operator ruling covers this record.
- **Date**: 2026-12-07
- **Author**: builder agent (issue #278)
- **Ratifies against / input to**: `spec/target-spec.md` row P4c (new); supplies the reverse-standoff clause the `DR-008` amendment of 2026-11-23 left open; uses the pad cell of `DR-001` and the device flavours of `DR-002`
- **Supersedes**: none
- **Number**: `main` ends at `DR-010`; PR #79 proposes `DR-009` and PR #279 proposes `DR-011` and `DR-012`, so this takes `DR-013`. Renumber at merge if those land differently.

## Context

Row P4 bounds the current a pad draws while the chip is unpowered (≤ ±20 µA per
pad over 0–2.4 V) and row P4a bounds the forward bias of the pad-facing
junctions (≤ 0.3 V). Neither says whether those junctions *stand off* the
reverse bias the pad applies to them. Three kinds sit in the grounded
substrate with the pad 2.4 V above them at the end of the P4 sweep: the bottom
switches' n+ drains (`XMSNA`/`XMSNB`, `nfet_01v8`), the ESD clamp's drain
(`XMESD`, `esd_nfet_g5v0d10v5`) and the pad diode (`XD1`).

The three kinds are the n+ junctions a schematic bench can read. They are not
every junction the pad faces: the pad-facing PMOS floating n-well, held within
0.3 V of V_pad by P4b, is also an n-well/p-substrate junction at about 2.4 V
reverse. The PDK pfet subckt is a bare BSIM4 instance with no well/substrate
diode, so no schematic bench reads that junction per device; it is **excluded
from row P4c and owed to extraction** (post-layout), not covered by it.
(EE ratification review of PR #281, finding F1.)

Two readings in the P4 bench look as if they cover this and do not:

- `ja_nsub_padp` / `ja_nsub_padn` read `V(VSSIO) − V(PAD)`, which is ≤ 0 at
  every point of a sweep that holds V_pad ≥ 0 with VSSIO = 0 V. They pass for
  any circuit.
- The pad ammeter sums every pad terminal. A pad current above its limit does
  not say which device conducts, and one inside it bounds no single device.

A clause binding the 1.8 V bottom switches' drains to 2.4 V of reverse standoff
was considered for row P4a and withdrawn (issue #278, filed from the PR #234
review, finding F3): a pad-current limit cannot attribute breakdown per device.
`DR-008`'s amendment of 2026-11-23 had already recorded that the n+/p-substrate
class carries no magnitude bound. This record supplies the replacement as a
row of its own, so that neither row P4 nor row P4a has to change.

## Decision

1. **A new row, P4c, graded per device.** At V_pad = 2.4 V with VCCD = VDDIO =
   0 V, the current of every pad-facing junction to the grounded substrate is
   read per device and bounded both ways: **within ±1 µA**. The junctions are
   the `XMSNA`/`XMSNB` drains of the four driver slices, `XMESD` and `XD1`:
   twelve over the pad pair. The reading is signed, positive when the junction
   is reverse-biased, and the bound is two-sided so that a junction conducting
   in breakdown and one driven forward both fail.
2. **The limit is proposed, and its basis is a public one.** 1 µA is the
   power-off leakage the SN65LVDS31 datasheet allows a whole output
   (I_O(OFF) ±1 µA at VCC = 0 V, V_O = 2.4 V): the anchor `DR-008` records for
   row P4, whose 20 µA per pad is "this repo's own". Granted to one junction
   it is 20× tighter than row P4 per device, and six junctions at the limit sum
   to 6 µA, inside row P4's 20 µA budget. **That sum is six times the anchor
   itself**: granting the whole-output figure to each junction loosens the
   anchor six-fold. The alternative is about ±0.17 µA per junction (the anchor
   divided by six); it was not taken because the figure is proposed for
   ratification and the operator may set it (Status notes). The datasheet
   figure is the one `DR-008` and row P4 cite. In SLLS261N, §7.6 is the
   SN65LVDSxxxx table, which carries the SN65LVDS31's ±1 µA, and §7.5 the
   SN55LVDS31 table (±4 µA). Both sections were read for this correction on
   2026-12-08 (issue #282) and again for `DR-014` (issue #285), which
   corrects the §7.5 that `DR-008` and row P4 gave for the SN65LVDS31. It is
   a bound on conduction, not a leakage budget matched to this design.
3. **The standoff margin is a statement about the PDK's model figures, not a
   simulated result.** The installed sky130A models state 11.7 V as the
   breakdown voltage of the `nfet_01v8` junction (`bvs`: 180 bins in each of
   the five process corners) and 12.636 V for `esd_nfet_g5v0d10v5` (`bvs`, 11
   bins) and for the diode (`bv`, with `ibv` = 1.06 mA). The 2.4 V bias is
   21 % and 19 % of those. Three qualifications are recorded with the figures:
   - `bvs` is the source-junction parameter and the models set no `bvd`.
     The pad-side drain is the same n+/p-substrate junction type as the
     source, so the same figure is read for it (the models' `ad` = `as`,
     `pd` = `ps` make the two junctions geometrically symmetric, which does
     not by itself transfer a breakdown voltage). That is an inference from
     the junction's type, not a characterized drain-junction breakdown.
   - ngspice-47's BSIM4 evaluates no reverse breakdown from `bvs` or `bvd`:
     with either forced to 3 V on the bin a device uses, its drain-junction
     current is bit-identical to the model's at every point of a 0–8 V sweep.
     Row P4c therefore shows leakage. A device whose junction broke down well
     below its model's figure would not be caught by simulation, and snapback
     of `XMESD` is not modelled at all.
   - The diode model does evaluate its `bv`: its reverse current is flat to
     11 V and turns over between 12.0 V and 12.5 V.
4. **How the bench reads a device.** The simulator's per-device quantities
   are read rather than adding sources to the design: `ibd` is a MOSFET's
   drain-junction current and the row's reading is `−ibd`; `id`, `ibd`,
   `ibs` and `isub` give each pad terminal's whole current
   (`tb_standoff.spice` states each expression). Each was checked against a
   0 V ammeter in every lead of its device class on a standalone deck.
5. **Attribution is checked, not assumed.** The request sums the pad-side
   terminal current of every device with a current-carrying terminal on the
   pad and grades its difference from the pad ammeter, **within ±100 pA**.
   Only while that closure holds are the per-device readings an attribution
   of the measured pad current. A device added to a pad without being added
   to the sum fails the row at run time, and `test_gen_standoff.py` fails
   earlier, against the netlist.
6. **One operating point, not a sweep.** Each of these junctions is
   reverse-biased by V_pad − V(VSSIO) alone, so both pads at 2.4 V, the
   endpoint of row P4's sweep, is the one point at which they have to stand
   off. The differential pattern of Sweep B keeps the pads at 0.9–1.6 V and
   cannot bias a junction further. The bench holds the committed top level
   through the shared core, so each device's gate is what the unpowered
   circuit holds it at.

## Verification (row added to `target-spec.md`)

| Row | What | Limit | Conditions |
|---|---|---|---|
| P4c | Reverse standoff of the pad-facing junctions to substrate | each junction's current within ±1 µA, read per device, and the per-device sum within ±100 pA of the pad ammeter | VCCD = VDDIO = 0 V, both pads of the pair at 2.4 V; −40 and 125 °C; all five process corners; **driver and pad cell attached** |

Evidence grade: the committed report grades 8 of the 10 units. `sf`/125 °C
and `ss`/125 °C are `inconclusive` under the bench's standing
`fail_on_diagnostic: nonconvergence` policy, so the claim over all five process
corners at −40 and 125 °C is graded at 8 units; this is a recorded policy
exception, not a re-run. 125 °C is where every reading is largest.

Deterministic over the process grid: the limits bound leakage, not matching.
The currents depend on the junction areas and perimeters as netlisted, so the
schematic bench is the row's evidence. Silicon confirms the row in
`measurements/`, where it is the only way to see a breakdown the models omit.

## Alternatives considered

- **Widen row P4a with the standoff clause** (the withdrawn approach): the
  pad ammeter cannot attribute current to a device, and row P4a is ratified
  text carrying an operator ruling. Rejected; nothing in rows P4–P4b moves.
- **A negative-pad leg on the P4 sweep** (the issue's other option): it
  changes the stimulus of rows P4–P4b, and a pad below VSSIO forward-biases
  these n+ junctions, which row P4a's forward bound already reads. It says
  nothing about reverse standoff. Rejected.
- **0 V ammeters inserted in the design netlist**: the bench would no longer
  run the committed top level as netlisted. The simulator's per-device
   quantities read the same currents without touching the design. Rejected.
- **A limit sized to the present design** (a multiple of the worst reading):
  circular, and it would move whenever the design moved. The datasheet anchor
  was taken instead.

## Consequences

- `target-spec.md` gains row P4c beside P4–P4b; `spec/README.md` indexes this
  record. The `spec/README.md` edit is inventoried by signoff item 10, so the
  envelope is re-attested in the same change.
- `sim/unpowered-pad/` gains `tb_standoff.spice`, `request-standoff.json`
  (rendered by `gen_standoff.py`, guarded by `test_gen_standoff.py`) and the
  grid's evidence under `results/issue-278/`; `RECORD.md` gains an addendum.
- Row P4c is **proposed without an operator ruling**, unlike rows P4–P4b.
  Whether 1 µA per junction is the figure the project wants is a call for
  ratification, and the row is listed under *Open items* until then.
- Nothing is relaxed: the P4 limit, the P4a forward limit, the P4b criteria
  and their recorded verdicts stand as they are.

## Status notes

Proposed. It ratifies with the pull request that carries it, as the other
records do; the operator may set another per-junction figure at ratification
by editing decision 1 and `JUNCTION_LIMIT_A` in `gen_standoff.py`, then
regenerating the request and re-running the bench. The row's evidence at the
base commit, including the units the bench grades inconclusive under its
standing `nonconvergence` policy, is in `sim/unpowered-pad/RECORD.md`
(addendum 2026-12-07, issue #278).
