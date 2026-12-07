# Work Plan

Roadmap generated from GitHub label state by the Guide role. Only the region between the markers is machine-generated. **Those rows are a point-in-time snapshot from when the region was last regenerated, not live state — some may since have closed or changed label. To recover the generation time, run `git log -1 --format=%cI -- WORK_PLAN.md`; the live labels are authoritative.**

<!-- guide:plan-body:start -->
_Generated: 2026-12-07T01:06:07Z (snapshot; compare against live labels)_
## Operator Attention: Merge-Risk-Hold Pileup

Judge-approved PRs under a hold (`loom:blocked` or `loom:operator`) — a human merge decision, or the prerequisite shown, is missing.

_None._

## Very Important

`loom:very-important` (one counts per workspace); every stage takes these first.

- **#177**: Bring differential and hot-corner unpowered pad currents within the P4 limit

## Important

`loom:important`; taken before unlabelled work.

- **#166**: design: close driver V_OD / V_OS (spec rows E1, E2, D2) at the 24 G75 conditions the driver-dc bench records as misses

## Ready

Human-approved issues (`loom:issue`) ready for implementation — excluding held (`loom:blocked`/`loom:operator`/`loom:frozen`), `loom:building`, and issues with an open linked PR (native admission `OPEN_PR`; listed under Issues with Open PRs).

- **#264**: unpowered-pad: generate the Sweep B request from Sweep A instead of hand-syncing two 1,151-line files

## Issues with Open PRs (Not Dispatchable)

`loom:issue` issues an open linked PR already holds — native admission would refuse them (`OPEN_PR`); listed with the PR and its stage, not counted above.

- **#166**: design: close driver V_OD / V_OS (spec rows E1, E2, D2) at the 24 G75 conditions the driver-dc bench records as misses — open PR #186 (held)
- **#177**: Bring differential and hot-corner unpowered pad currents within the P4 limit — open PR #183 (unlabeled)

## In Progress

Issues currently being built (`loom:building`).

- **#77**: layout: label the DR-008 floating WELL net and tie the pad-pair substrate to VSSIO so item 11 analog ERC can declare both
- **#211**: spec: row P4a's junction enumeration does not name the n+/p-substrate class the bench grades under it

## PRs Awaiting Review

PRs waiting on Judge (`loom:review-requested`).

_None._

## Approved (Awaiting Merge)

PRs that passed review (`loom:pr`); unmarked PRs are queued for Champion auto-merge, PRs marked `*(held …)*` are not (the hold decides).

- **#234**: docs(spec): widen row P4a's junction list to name n+/p-substrate — closes #211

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

## Proposed (Architect / Hermit)

- **#172**: Retire the RTL lint harness's empty-directory success path *(hermit)* *(held)*
- **#262**: Share TOP-to-WELL calculations across P4a device reports *(hermit)* *(held)*

## Epics

_None._

## Backlog Balance

| Bucket | Count |
|------|-------|
| Operator merge-risk holds | 0 |
| Very important | 1 |
| Important | 1 |
| Ready (`loom:issue`, net of holds/building/open-linked-PRs) | 1 |
| In Progress (`loom:building`) | 2 |
| Held, no other bucket | 5 |
| PRs awaiting review | 0 |
| Approved PRs awaiting merge | 1 |
| Curated | 8 |
| Architect / Hermit proposals | 2 |
| Active epics | 0 |
<!-- guide:plan-body:end -->
