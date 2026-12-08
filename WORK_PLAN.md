# Work Plan

Roadmap generated from GitHub label state by the Guide role. Only the region between the markers is machine-generated. **Those rows are a point-in-time snapshot from when the region was last regenerated, not live state — some may since have closed or changed label. To recover the generation time, run `git log -1 --format=%cI -- WORK_PLAN.md`; the live labels are authoritative.**

<!-- guide:plan-body:start -->
_Generated: 2026-12-08T03:56:35Z (snapshot; compare against live labels)_
## Operator Attention: Merge-Risk-Hold Pileup

Judge-approved PRs under a hold (`loom:blocked` or `loom:operator`) — a human merge decision, or the prerequisite shown, is missing.

- **#234**: docs(spec): widen row P4a's junction list to name n+/p-substrate *(held: champion ratification hold)*
- **#279**: feat(sim): derive P4a's reachable junctions, probe each per pair, record DR-011 and DR-012 *(held: champion ratification hold)*

## Very Important

`loom:very-important` (one counts per workspace); every stage takes these first.

- **#177**: Bring differential and hot-corner unpowered pad currents within the P4 limit

## Important

`loom:important`; taken before unlabelled work.

- **#166**: design: close driver V_OD / V_OS (spec rows E1, E2, D2) at the 24 G75 conditions the driver-dc bench records as misses

## Ready

Human-approved issues (`loom:issue`) ready for implementation — excluding held (`loom:blocked`/`loom:operator`/`loom:frozen`), `loom:building`, and issues with an open linked PR (native admission `OPEN_PR`; listed under Issues with Open PRs).

_None._

## Issues with Open PRs (Not Dispatchable)

`loom:issue` issues an open linked PR already holds — native admission would refuse them (`OPEN_PR`); listed with the PR and its stage, not counted above.

- **#166**: design: close driver V_OD / V_OS (spec rows E1, E2, D2) at the 24 G75 conditions the driver-dc bench records as misses — open PR #186 (held)
- **#177**: Bring differential and hot-corner unpowered pad currents within the P4 limit — open PR #183 (held)

## In Progress

Issues currently being built (`loom:building`).

- **#77**: layout: label the DR-008 floating WELL net and tie the pad-pair substrate to VSSIO so item 11 analog ERC can declare both
- **#211**: spec: row P4a's junction enumeration does not name the n+/p-substrate class the bench grades under it
- **#277**: spec: enumerate P4a's reachable junctions and probe every one per device

## PRs Awaiting Review

PRs waiting on Judge (`loom:review-requested`).

- **#183**: analog: raise CM sense resistors 10x to cut unpowered pad-to-pad current; trace the residual paths *(held)*

## Approved (Awaiting Merge)

PRs that passed review (`loom:pr`); unmarked PRs are queued for Champion auto-merge, PRs marked `*(held …)*` are not (the hold decides).

- **#234**: docs(spec): widen row P4a's junction list to name n+/p-substrate — closes #211 *(held: champion ratification hold)*
- **#279**: feat(sim): derive P4a's reachable junctions, probe each per pair, record DR-011 and DR-012 — closes #277 *(held: champion ratification hold)*

## Proposed

Issues carrying `loom:curated`.

- **#6**: Track the gap to T1 (klayout-tools design-evidence-tiers.md) *(curated)*
- **#77**: layout: label the DR-008 floating WELL net and tie the pad-pair substrate to VSSIO so item 11 analog ERC can declare both *(curated)*
- **#114**: Document (and file upstream) the two klt/host toolchain frictions worked around in PR #111 *(curated)* *(held)*
- **#166**: design: close driver V_OD / V_OS (spec rows E1, E2, D2) at the 24 G75 conditions the driver-dc bench records as misses *(curated)*
- **#169**: T1 items 5 and 7 (digital): produce klt functional-verification reports for the serializer (RTL bit-exact suite, and SDF-annotated post-route gate level) *(curated)* *(held)*
- **#177**: Bring differential and hot-corner unpowered pad currents within the P4 limit *(curated)*
- **#181**: Update the klt pin when serializer SDF evidence is portable *(curated)* *(held)*
- **#211**: spec: row P4a's junction enumeration does not name the n+/p-substrate class the bench grades under it *(curated)*
- **#277**: spec: enumerate P4a's reachable junctions and probe every one per device *(curated)*
- **#282**: Correct the SN65LVDS31 leakage citation in DR-013 *(curated)*

## Proposed (Architect / Hermit)

- **#172**: Retire the RTL lint harness's empty-directory success path *(hermit)* *(held)*

## Epics

_None._

## Backlog Balance

| Bucket | Count |
|------|-------|
| Operator merge-risk holds | 2 |
| Very important | 1 |
| Important | 1 |
| Ready (`loom:issue`, net of holds/building/open-linked-PRs) | 0 |
| In Progress (`loom:building`) | 3 |
| Held, no other bucket | 5 |
| PRs awaiting review | 1 |
| Approved PRs awaiting merge | 2 |
| Curated | 10 |
| Architect / Hermit proposals | 1 |
| Active epics | 0 |
<!-- guide:plan-body:end -->
