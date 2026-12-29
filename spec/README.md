# spec

The target specification and its decision records. **Status: proposed, not
ratified.** Agents do not ratify their own spec; the status flips to ratified
only on human merge approval, recorded in the header of `target-spec.md`
(date, pull request).

| File | What it is |
|---|---|
| [`target-spec.md`](target-spec.md) | every parameter as target / fallback / stretch, with verification method, PVT corners, and deterministic/statistical marking; the clock-interface table against `sky130-pll`; the mixed-signal partition boundary |
| [`decision-records/DR-001-pdk-pad-vs-custom-pad-cell.md`](decision-records/DR-001-pdk-pad-vs-custom-pad-cell.md) | PDK pad vs custom pad cell, with the PDK I/O evidence |
| [`decision-records/DR-002-driver-device-flavours-and-supply.md`](decision-records/DR-002-driver-device-flavours-and-supply.md) | device flavours and supply per rail; common-mode regulation |
| [`decision-records/DR-003-serializer-ratio-and-clock-framing.md`](decision-records/DR-003-serializer-ratio-and-clock-framing.md) | 8:1 vs 7:1; DDR forwarded clock |
| [`decision-records/DR-004-serializer-reuse-from-gf180-tmds-tx.md`](decision-records/DR-004-serializer-reuse-from-gf180-tmds-tx.md) | serializer reuse from `gf180-tmds-tx` |
| [`decision-records/DR-005-low-swing-mode-driver-sharing.md`](decision-records/DR-005-low-swing-mode-driver-sharing.md) | low-swing stretch mode: separate slice |
| [`decision-records/DR-006-rate-lane-count-and-slow-corner-budget.md`](decision-records/DR-006-rate-lane-count-and-slow-corner-budget.md) | rate and lane targets; first-order slow-corner edge and timing budget |
| [`decision-records/DR-007-bit-clock-sourcing-and-pll-gap.md`](decision-records/DR-007-bit-clock-sourcing-and-pll-gap.md) | bit-clock requirement, the gap to `sky130-pll`, and the filed requirement |
| [`decision-records/DR-008-unpowered-behaviour-fail-safe-well-biasing.md`](decision-records/DR-008-unpowered-behaviour-fail-safe-well-biasing.md) | operator ruling (2026-10-20): P4 kept as a joint pad-and-driver requirement; fail-safe floating-well biasing specified; rows P4–P4b |
| [`decision-records/DR-010-predriver-isolation-amends-dr008.md`](decision-records/DR-010-predriver-isolation-amends-dr008.md) | proposed (issue #167): predriver P-side output stage isolated by thick-oxide transmission gates in floating wells; amends DR-008 §2/§4; rows unchanged |
| [`decision-records/DR-011-p4a-enumerated-junctions.md`](decision-records/DR-011-p4a-enumerated-junctions.md) | proposed (issue #277): 118 pad-reachable junction pairs derived from the netlist and probed individually. Applying the list to P4a depends on #234 adding the 30 n+/p-substrate pairs to the row’s scope |
| [`decision-records/DR-012-p4a-forward-limit-isocurrent-bound.md`](decision-records/DR-012-p4a-forward-limit-isocurrent-bound.md) | proposed (issue #277): on the as-run netlist `4acd14d6…`, at 0.3 V and 125 °C the 106 modelled pairs draw at most 2.72 µA per pair over five process corners; the bound for the committed netlist `43c5adcf…` is open (not re-run). The 12 well/substrate pairs have no current model. P4a retains its voltage screen and P4 fails its separate 20 µA per-pad check |
| [`decision-records/DR-013-pad-nplus-reverse-standoff.md`](decision-records/DR-013-pad-nplus-reverse-standoff.md) | proposed (issue #278), no operator ruling: row P4c, the reverse standoff of the pad-facing junctions to substrate read per device at V_pad = 2.4 V; rows P4–P4b unchanged |
| [`decision-records/DR-014-slls261n-section-citation-correction.md`](decision-records/DR-014-slls261n-section-citation-correction.md) | proposed (issue #285), citation correction only: the SN65LVDS31's limits are in TI SLLS261N §7.6 and the SN55LVDS31's in §7.5; corrects the section given in `DR-008` and rows E4, E7 and P4; no limit, row or verdict changes |

Placement follows what a record decides, not its date: a record that decides
something the target spec decides goes in [`decision-records/`](decision-records/)
as `DR-NNN`; a record that decides repository or verification housekeeping goes
in [`decisions/`](decisions/) as `NNNN`. Housekeeping records:

| File | What it decides |
|---|---|
| [`decisions/0001-verification-runner-kept-separate.md`](decisions/0001-verification-runner-kept-separate.md) | the cocotb/Icarus runner is written here, not vendored from `gf180-tmds-tx` |
| [`decisions/0002-vendored-setup-env-edits.md`](decisions/0002-vendored-setup-env-edits.md) | the local edits to the vendored `scripts/setup-env.sh` |
| [`decisions/0003-retire-smoke-placeholder-bench.md`](decisions/0003-retire-smoke-placeholder-bench.md) | the 4-bit counter placeholder bench retired once the serializer bench landed |
| [`decisions/0004-relocate-smoke-runner.md`](decisions/0004-relocate-smoke-runner.md) | `run_bench()` moved into `verification/serializer/runner.py`; `verification/smoke/` deleted |

Sibling references are by commit: `2AMLogic/gf180-tmds-tx`
`9a55961ab5e4608d42ffefb70308adcb4b42213e`; `2AMLogic/sky130-pll`
`76a4b68556f83ea0710e9fa16abf44e28f89d3bc`; `2AMLogic/sky130-adpll`
`6067a8a740f8ba448324fbcc70a5b3e1ecaad599`; `2AMLogic/2am` (REUSE.md)
`155fa0c156b14ffac6a8d39a4496a910de41aa67`. PDK revision read:
`open_pdks c6d73a35f524070e85faff4a6a9eef49553ebc2b`.

Records use the layout of the sibling `sky130-pll` repo
(`spec/decision-records/DR-NNN-<slug>.md`: Context, Decision, Alternatives
considered, Consequences, Status notes).
