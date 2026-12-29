# Work Plan

Roadmap generated from GitHub label state by the Guide role. Only the region between the markers is machine-generated. **Those rows are a point-in-time snapshot from when the region was last regenerated, not live state — some may since have closed or changed label. To recover the generation time, run `git log -1 --format=%cI -- WORK_PLAN.md`; the live labels are authoritative.**

<!-- guide:plan-body:start -->
_Generated: 2026-12-29T08:06:44Z (snapshot; compare against live labels)_
## Operator Attention: Merge-Risk-Hold Pileup

Judge-approved PRs under a hold (`loom:blocked` or `loom:operator`) — a human merge decision, or the prerequisite shown, is missing.

_None._

## Very Important

`loom:very-important` (one counts per workspace); every stage takes these first.

_None._

## Important

`loom:important`; taken before unlabelled work.

- **#169**: T1 items 5 and 7 (digital): produce klt functional-verification reports for the serializer (RTL bit-exact suite, and SDF-annotated post-route gate level)
- **#336**: Measure the DDR mux input timing so the serializer output ports can be constrained in STA *(held)*
- **#349**: Retime the serializer-to-DDR-mux interface: the unlatched mux cannot select data launched one clock-to-Q after its edge *(held)*

## Ready

Human-approved issues (`loom:issue`) ready for implementation — excluding held (`loom:blocked`/`loom:operator`/`loom:frozen`), `loom:building`, and issues with an open linked PR (native admission `OPEN_PR`; listed under Issues with Open PRs).

_None._

## Issues with Open PRs (Not Dispatchable)

`loom:issue` issues an open linked PR already holds — native admission would refuse them (`OPEN_PR`); listed with the PR and its stage, not counted above.

_None._

## In Progress

Issues currently being built (`loom:building`).

- **#211**: spec: row P4a's junction enumeration does not name the n+/p-substrate class the bench grades under it
- **#277**: spec: enumerate P4a's reachable junctions and probe every one per device
- **#334**: Exercise the four pre-emphasis codes and grade D3, E1 and E2 at each one
- **#335**: Complete the E6 output-impedance G75 characterization

## PRs Awaiting Review

PRs waiting on Judge (`loom:review-requested`).

- **#234**: docs(spec): widen row P4a's junction list to name n+/p-substrate
- **#279**: feat(sim): derive P4a's reachable junctions, probe each per pair, record DR-011 and DR-012

## Approved (Awaiting Merge)

PRs that passed review (`loom:pr`); unmarked PRs are queued for Champion auto-merge, PRs marked `*(held …)*` are not (the hold decides), and PRs marked `*(draft: not queued)*` are drafts the Champion queue skips.

_None._

## Proposed

Issues carrying `loom:curated`.

- **#6**: Track the gap to T1 (klayout-tools design-evidence-tiers.md) *(curated)*
- **#169**: T1 items 5 and 7 (digital): produce klt functional-verification reports for the serializer (RTL bit-exact suite, and SDF-annotated post-route gate level) *(curated)*
- **#211**: spec: row P4a's junction enumeration does not name the n+/p-substrate class the bench grades under it *(curated)*
- **#277**: spec: enumerate P4a's reachable junctions and probe every one per device *(curated)*
- **#334**: Exercise the four pre-emphasis codes and grade D3, E1 and E2 at each one *(curated)*
- **#335**: Complete the E6 output-impedance G75 characterization *(curated)*
- **#336**: Measure the DDR mux input timing so the serializer output ports can be constrained in STA *(curated)* *(held)*

## Proposed (Architect / Hermit)

- **#368**: Remove the unused bits argument from bit_sample in the driver eye probe *(hermit)*
- **#369**: Simplify E6 and E7 coverage loading to one report path per bench *(hermit)*

## Epics

_None._

## Backlog Balance

| Bucket | Count |
|------|-------|
| Operator merge-risk holds | 0 |
| Very important | 0 |
| Important | 3 |
| Ready (`loom:issue`, net of holds/building/open-linked-PRs) | 0 |
| In Progress (`loom:building`) | 4 |
| Held, no other bucket | 1 |
| PRs awaiting review | 2 |
| Approved PRs awaiting merge | 0 |
| Curated | 7 |
| Architect / Hermit proposals | 2 |
| Active epics | 0 |
<!-- guide:plan-body:end -->
