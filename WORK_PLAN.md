# Work Plan

Roadmap generated from GitHub label state by the Guide role. Only the region between the markers is machine-generated. **Those rows are a point-in-time snapshot from when the region was last regenerated, not live state — some may since have closed or changed label. To recover the generation time, run `git log -1 --format=%cI -- WORK_PLAN.md`; the live labels are authoritative.**

<!-- guide:plan-body:start -->
_Generated: 2026-12-24T08:06:31Z (snapshot; compare against live labels)_
## Operator Attention: Merge-Risk-Hold Pileup

Judge-approved PRs under a hold (`loom:blocked` or `loom:operator`) — a human merge decision, or the prerequisite shown, is missing.

- **#317**: Bump Repo Skills 0.29.20 -> 0.29.29 *(held: champion merge-risk hold)*

## Very Important

`loom:very-important` (one counts per workspace); every stage takes these first.

- **#166**: design: close driver V_OD / V_OS (spec rows E1, E2, D2) at the 24 G75 conditions the driver-dc bench records as misses

## Important

`loom:important`; taken before unlabelled work.

- **#181**: Update the klt pin when serializer SDF evidence is portable
- **#185**: layout: rework driver pad layout for the #166 sizing closure (XMPS x9.7, XMNS x5, N-switches x1.67) and refresh analog layout evidence *(held)*

## Ready

Human-approved issues (`loom:issue`) ready for implementation — excluding held (`loom:blocked`/`loom:operator`/`loom:frozen`), `loom:building`, and issues with an open linked PR (native admission `OPEN_PR`; listed under Issues with Open PRs).

_None._

## Issues with Open PRs (Not Dispatchable)

`loom:issue` issues an open linked PR already holds — native admission would refuse them (`OPEN_PR`); listed with the PR and its stage, not counted above.

- **#166**: design: close driver V_OD / V_OS (spec rows E1, E2, D2) at the 24 G75 conditions the driver-dc bench records as misses — open PR #186 (held)

## In Progress

Issues currently being built (`loom:building`).

- **#174**: Unpowered pad: bring P4 pad current within ±20 µA on the merged driver (residual after #177)
- **#211**: spec: row P4a's junction enumeration does not name the n+/p-substrate class the bench grades under it
- **#277**: spec: enumerate P4a's reachable junctions and probe every one per device

## PRs Awaiting Review

PRs waiting on Judge (`loom:review-requested`).

_None._

## Approved (Awaiting Merge)

PRs that passed review (`loom:pr`); unmarked PRs are queued for Champion auto-merge, PRs marked `*(held …)*` are not (the hold decides).

- **#317**: Bump Repo Skills 0.29.20 -> 0.29.29 *(held: champion merge-risk hold)*

## Proposed

Issues carrying `loom:curated`.

- **#6**: Track the gap to T1 (klayout-tools design-evidence-tiers.md) *(curated)*
- **#166**: design: close driver V_OD / V_OS (spec rows E1, E2, D2) at the 24 G75 conditions the driver-dc bench records as misses *(curated)*
- **#169**: T1 items 5 and 7 (digital): produce klt functional-verification reports for the serializer (RTL bit-exact suite, and SDF-annotated post-route gate level) *(curated)* *(held)*
- **#174**: Unpowered pad: bring P4 pad current within ±20 µA on the merged driver (residual after #177) *(curated)*
- **#181**: Update the klt pin when serializer SDF evidence is portable *(curated)*
- **#211**: spec: row P4a's junction enumeration does not name the n+/p-substrate class the bench grades under it *(curated)*
- **#277**: spec: enumerate P4a's reachable junctions and probe every one per device *(curated)*

## Proposed (Architect / Hermit)

_None._

## Epics

_None._

## Backlog Balance

| Bucket | Count |
|------|-------|
| Operator merge-risk holds | 1 |
| Very important | 1 |
| Important | 2 |
| Ready (`loom:issue`, net of holds/building/open-linked-PRs) | 0 |
| In Progress (`loom:building`) | 3 |
| Held, no other bucket | 2 |
| PRs awaiting review | 0 |
| Approved PRs awaiting merge | 1 |
| Curated | 7 |
| Architect / Hermit proposals | 0 |
| Active epics | 0 |
<!-- guide:plan-body:end -->
