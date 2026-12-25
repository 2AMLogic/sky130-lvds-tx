# Work Plan

Roadmap generated from GitHub label state by the Guide role. Only the region between the markers is machine-generated. **Those rows are a point-in-time snapshot from when the region was last regenerated, not live state — some may since have closed or changed label. To recover the generation time, run `git log -1 --format=%cI -- WORK_PLAN.md`; the live labels are authoritative.**

<!-- guide:plan-body:start -->
_Generated: 2026-12-25T17:50:11Z (snapshot; compare against live labels)_
## Operator Attention: Merge-Risk-Hold Pileup

Judge-approved PRs under a hold (`loom:blocked` or `loom:operator`) — a human merge decision, or the prerequisite shown, is missing.

_None._

## Very Important

`loom:very-important` (one counts per workspace); every stage takes these first.

- **#166**: design: close driver V_OD / V_OS (spec rows E1, E2, D2) at the 24 G75 conditions the driver-dc bench records as misses

## Important

`loom:important`; taken before unlabelled work.

- **#181**: Update the klt pin when serializer SDF evidence is portable
- **#185**: layout: rework driver pad layout for the #166 sizing closure (XMPS x9.7, XMNS x5, N-switches x1.67) and refresh analog layout evidence *(held)*
- **#333**: Add a CMFB loop-gain and phase-margin bench for spec row D2
- **#339**: design: CMFB loop is unstable at the nominal point (spec row D2 phase margin miss) *(held)*

## Ready

Human-approved issues (`loom:issue`) ready for implementation — excluding held (`loom:blocked`/`loom:operator`/`loom:frozen`), `loom:building`, and issues with an open linked PR (native admission `OPEN_PR`; listed under Issues with Open PRs).

- **#333**: Add a CMFB loop-gain and phase-margin bench for spec row D2
- **#335**: Measure output impedance (E6) and short-circuit current (E7): neither spec row has a bench
- **#336**: Measure the DDR mux input timing so the serializer output ports can be constrained in STA

## Issues with Open PRs (Not Dispatchable)

`loom:issue` issues an open linked PR already holds — native admission would refuse them (`OPEN_PR`); listed with the PR and its stage, not counted above.

- **#166**: design: close driver V_OD / V_OS (spec rows E1, E2, D2) at the 24 G75 conditions the driver-dc bench records as misses — open PR #186 (in review)

## In Progress

Issues currently being built (`loom:building`).

- **#211**: spec: row P4a's junction enumeration does not name the n+/p-substrate class the bench grades under it
- **#277**: spec: enumerate P4a's reachable junctions and probe every one per device
- **#334**: Exercise the four pre-emphasis codes and grade D3, E1 and E2 at each one

## PRs Awaiting Review

PRs waiting on Judge (`loom:review-requested`).

- **#186**: analog: resize driver bias/tail/sink/switches to pass E1/E2/D2 at all 75 G75 conditions

## Approved (Awaiting Merge)

PRs that passed review (`loom:pr`); unmarked PRs are queued for Champion auto-merge, PRs marked `*(held …)*` are not (the hold decides).

_None._

## Proposed

Issues carrying `loom:curated`.

- **#6**: Track the gap to T1 (klayout-tools design-evidence-tiers.md) *(curated)*
- **#166**: design: close driver V_OD / V_OS (spec rows E1, E2, D2) at the 24 G75 conditions the driver-dc bench records as misses *(curated)*
- **#169**: T1 items 5 and 7 (digital): produce klt functional-verification reports for the serializer (RTL bit-exact suite, and SDF-annotated post-route gate level) *(curated)* *(held)*
- **#181**: Update the klt pin when serializer SDF evidence is portable *(curated)*
- **#211**: spec: row P4a's junction enumeration does not name the n+/p-substrate class the bench grades under it *(curated)*
- **#277**: spec: enumerate P4a's reachable junctions and probe every one per device *(curated)*
- **#333**: Add a CMFB loop-gain and phase-margin bench for spec row D2 *(curated)*
- **#334**: Exercise the four pre-emphasis codes and grade D3, E1 and E2 at each one *(curated)*
- **#335**: Measure output impedance (E6) and short-circuit current (E7): neither spec row has a bench *(curated)*
- **#336**: Measure the DDR mux input timing so the serializer output ports can be constrained in STA *(curated)*
- **#339**: design: CMFB loop is unstable at the nominal point (spec row D2 phase margin miss) *(curated)* *(held)*
- **#340**: Resolve the cold ss operating-point miss on the merged driver resize *(curated)* *(held)*

## Proposed (Architect / Hermit)

_None._

## Epics

_None._

## Backlog Balance

| Bucket | Count |
|------|-------|
| Operator merge-risk holds | 0 |
| Very important | 1 |
| Important | 4 |
| Ready (`loom:issue`, net of holds/building/open-linked-PRs) | 3 |
| In Progress (`loom:building`) | 3 |
| Held, no other bucket | 1 |
| PRs awaiting review | 1 |
| Approved PRs awaiting merge | 0 |
| Curated | 12 |
| Architect / Hermit proposals | 0 |
| Active epics | 0 |
<!-- guide:plan-body:end -->
