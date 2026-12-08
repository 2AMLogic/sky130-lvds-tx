# DR-014: SLLS261N section citations corrected: the SN65LVDS31's limits are in §7.6, the SN55LVDS31's in §7.5

- **Status**: proposed. Agents do not ratify; it ratifies with the pull request that carries it, as the other records do. It is a **citation correction**: no limit, row or recorded verdict changes, and it needs no operator ruling.
- **Date**: 2026-12-08
- **Author**: builder agent (issue #285)
- **Ratifies against / input to**: `spec/target-spec.md` (*How to read this file*, *Standards*; rows E4, E7, P4) and `DR-008` (the paragraph that closes *Decision*, giving row P4's leakage limit its public anchor), citation text only; keeps `DR-013` decision 2 in step with both
- **Supersedes**: none (amends no decision; it corrects the section numbers that five citations give)
- **Number**: `main` ends at `DR-013`; open PR #79 proposes `DR-009` and open PR #279 proposes `DR-011` and `DR-012`, so this takes `DR-014`. Renumber at merge if those land differently.

## Context

TI SLLS261N (July 1997 – April 2021) is one datasheet for four parts:
SN55LVDS31, SN65LVDS31, SN65LVDS3487 and SN65LVDS9638. Its electrical
characteristics are two tables with consecutive section numbers:

- **§7.5, "Electrical Characteristics: SN55LVDS31"**: the SN55LVDS31 alone.
- **§7.6, "Electrical Characteristics: SN65LVDSxxxx"**: the SN65LVDS31,
  SN65LVDS3487 and SN65LVDS9638.

The two tables carry the same rows and, except for one, the same figures.
The exception is the power-off output current, `I_O(OFF)` at VCC = 0 V,
V_O = 2.4 V: **±1 µA** in §7.6, **±4 µA** in §7.5.

Five citations in this repo attributed the SN65LVDS31's limits to §7.5:
the *Standards* paragraph of `target-spec.md`, rows E4, E7 and P4, and the
paragraph of `DR-008` that gives row P4's leakage limit its public anchor.
A reader following any of them lands on the SN55LVDS31 table, whose
`I_O(OFF)` is ±4 µA, not the ±1 µA the text says it is reading. Row P4's
20 µA per pad and row P4c's ±1 µA per junction (`DR-013`) are both sized
off that figure, so the citation is the only public anchor a reviewer can
check them against. `DR-013` carried the same inversion and was corrected
alone (PR #284, issue #282); the Curator ruled there that the other
occurrences are ratified text and need their own record, which is this one.
The figures the citations quote were never in dispute, only the section
each was attributed to.

Both sections were re-read from ti.com on 2026-12-08 (HTTP 200) before any
line was edited, and every cited parameter was found in §7.6:

| Parameter | §7.6 (SN65LVDSxxxx) | §7.5 (SN55LVDS31) | Cited by |
|---|---|---|---|
| ΔV_OD | −50 to 50 mV, R_L = 100 Ω | same | row E3 (*Standards*) |
| ΔV_OC(SS) | −50 to 50 mV | same | row E4 (±50 mV) |
| V_OC(PP) | 50 mV typ, 150 mV max | same | row E4 (150 mV max) |
| I_OS | V_O(Y) or V_O(Z) = 0: −4 mA typ, −24 mA max; V_OD = 0: ±12 mA | same | row E7 |
| I_O(OFF) | VCC = 0, V_O = 2.4 V: ±1 µA | VCC = 0, V_O = 2.4 V: ±4 µA | row P4, `DR-008`, `DR-013` (row P4c) |

Pages read: §7.6 at
<https://www.ti.com/document-viewer/lit/html/SLLS261N/GUID-AD9E5889-ED5D-4138-80D3-77D30BE55BA4>
and §7.5 at
<https://www.ti.com/document-viewer/lit/html/SLLS261N/GUID-DDF35D32-4F6E-4A80-81E2-106C469C0EE4>.
No cited parameter had to be moved to another section: the section swap
carries for all five places.

## Decision

1. **Each citation names the section its parameter is in.** The five places
   now cite §7.6 for the SN65LVDS31; the lines are listed below.
2. **Where one figure spans both parts, both sections are named.** `DR-008`'s
   "±1 µA (SN65) to ±4 µA (SN55)" and row P4's "±1 to ±4 µA" are one range
   across two tables: §7.6 for the SN65LVDS31's ±1 µA, §7.5 for the
   SN55LVDS31's ±4 µA. Neither is a single section's figure, and neither text
   said so before.
3. **No limit, row or recorded verdict changes.** Every numeric value in the
   edited rows and in `DR-008` is unchanged; only section numbers and the
   part each is attributed to change. As of this record no file outside
   `spec/` mentions SLLS261N or a section of it, so no bench, request or
   recorded result reads a section number.
4. **`DR-013` is kept in step.** Its decision 2 (as PR #284 words it)
   describes `DR-008` and row P4 as giving the SN65LVDS31 figure's section
   as §7.5, which item 1 makes untrue. The clause now records that this
   record corrected those two citations, so `DR-013` still shows that the
   inversion was there, which is what stops a later re-alignment to
   `DR-008` from reintroducing it.

## Changed lines

Line numbers are at `main` @ `4f9e573` (`DR-013`: at PR #284's head,
`15ac2a0`). The verbatim text is in the pull request's diff.

| Where | What it cites | Section given before | Section given now |
|---|---|---|---|
| `DR-008`, line 87 (*Decision*, closing paragraph) | `I_O(OFF)` ±1 µA (SN65) to ±4 µA (SN55) at VCC = 0 V, V_O = 2.4 V | one section, §7.5, for both parts, as "the SN65LVDS31 datasheet (TI SLLS261N …)" | §7.6 for the SN65LVDS31, §7.5 for the SN55LVDS31, with a pointer to this record |
| `target-spec.md`, line 42 (*Standards*) | the SN65LVDS31 datasheet, for ΔV_OD, ΔV_OC(SS), V_OC(PP) and the two short-circuit limits | §7.5 | §7.6 |
| `target-spec.md`, line 119 (row E4) | ΔV_OC(SS) ±50 mV, V_OC(PP) 150 mV max | §7.5 | §7.6 |
| `target-spec.md`, line 122 (row E7) | I_OS, −24 mA max at V_O = 0 and ±12 mA max at V_OD = 0 | §7.5 | §7.6 |
| `target-spec.md`, line 176 (row P4) | `I_O(OFF)` ±1 to ±4 µA at V_O = 2.4 V | §7.5 for both ends of the range | §7.6 for the SN65LVDS31 and §7.5 for the SN55LVDS31 |
| `DR-013`, decision 2 (lines 62–67) | the figure `DR-008` and row P4 cite | says those two give its section as §7.5 | says this record corrected the section they gave |

## Alternatives considered

- **Record the correction here and leave the text as written**, the form of
  `DR-008`'s amendment of 2026-11-23, which leaves the P4b row alone and
  says how to read it. Rejected: that amendment changes how a limit is read,
  so the original wording is the thing being interpreted. Here the wording
  is a pointer, and a pointer to the wrong table is wrong however it is
  read. Left alone it also keeps `DR-013` disagreeing with `DR-008` and the
  spec once PR #284 lands.
- **Edit the citations without a record.** Rejected: a change to this text
  goes through a decision record (the Curator's ruling on #282), and without
  one the next reader cannot tell a correction from a drift.
- **Re-state the figures while correcting the section.** Rejected: out of
  scope. The numbers were right, and restating them is how a citation
  correction turns into a limit change.

## Consequences

- `spec/README.md` indexes this record. That file is inventoried by signoff
  item 10, so the item-10 envelope is re-attested in the same change
  (revision 37) and the verdict of record is re-rendered under the pinned
  klt 0.9.1.
- No citation in `spec/` pairs the datasheet number with §7.5 any more: every
  §7.5 left there is tied to the SN55LVDS31 by the words around it.
- Rows P4, P4c, E4 and E7 keep their limits and their recorded verdicts; no
  bench, request or evidence file changes.
- Whether TIA/EIA-644 sets a power-off limit of its own is still **not
  verified** (`DR-008`); this record does not touch that question.
- Nothing here touches the clock, serializer or low-swing records.

## Status notes

Proposed. It ratifies with the pull request that carries it, as the other
records do. If a later edition of SLLS261N renumbers its sections, the
citations move by a new record, not by an edit in place.
