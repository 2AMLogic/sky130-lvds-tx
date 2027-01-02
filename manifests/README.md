# Block manifest and tier-verdict record

`klt signoff` input and committed output for this block's T1 tier. The
manifest declares what is cited; the `.signoff.json` is the **verdict of
record**, produced by the regeneration command below. Never hand-edit it.

## Files

- [**`sky130-lvds-tx.json`**](sky130-lvds-tx.json) — block manifest: `kind: mixed-signal`, plus
  per-item evidence citations. `partition_boundary` is the boundary sentence of
  the PROPOSED spec (`spec/target-spec.md`), used for both partitions; it moves
  at ratification (#2). From the repository root, print each evidence key
  and the path of each file it cites.

  ```sh
  python3 -I -c 'import json
  for key, value in json.load(open("manifests/sky130-lvds-tx.json"))["evidence"].items():
      for entry in value if isinstance(value, list) else [value]:
          print(key, entry["file"])'
  ```

  - **Item 1, analog (`evidence."1.analog"`)** cites the design-source
    attestation produced by `klt signoff --attest 1` from
    [`verification/signoff/item-1-analog-inventory.json`](../verification/signoff/item-1-analog-inventory.json)
    (schematics, symbols, derived netlists; see [`design/README.md`](../design/README.md)).
    The manifest's `content_hash` is the envelope's `provenance.input.content_hash`
    (the input-set digest over the inventoried files; klt 0.9.1 expands an
    `--inventory` into `provenance.input.paths` and pins the set digest, no longer
    the inventory file's own sha256). Revision 10 (issue #339) re-attests the
    set after the `VCMFB` MOS capacitor `CC` was resized from `W=625` to
    `W=480` (about 16 pF to about 12 pF, the final compensation that brings
    the three `fs` / 3.63 V loop-margin misses over 45°; `sim/driver-cmfb/RECORD.md`,
    addendum of 2026-12-27); r9 (issue #339: the CMFB OTA of `design/driver/`
    compensated — its tail, input pair and mirror load scaled to a quarter, the
    `VCMFB` MOS capacitor grown to about 16 pF) and r8 stay as history.
  - **Item 1, digital (`evidence."1.digital"`)** cites the design-source
    attestation produced by `klt signoff --attest 1` from
    [`verification/signoff/item-1-digital-inventory.json`](../verification/signoff/item-1-digital-inventory.json)
    (serializer RTL, synthesis request, committed gate-level netlist) with the
    direct freshness argv, under the pinned `yowasp-yosys` (#236; the
    re-attestation recipe, and why it must not run as `.venv/bin/klt`, is in
    [`verification/README.md`](../verification/README.md#re-running-the-local_only-checks)).
    The earlier envelopes are kept as history: `r2`, the #115 pinned-toolchain
    re-closure whose freshness leg ran through a `$HOME/.local/bin` `PATH`
    wrapper, and `item-1-design-sources-digital.json`, bound to a host-yosys
    netlist build.
  - **Item 2, digital (`evidence."2.digital"`)** cites the layout attestation
    produced by `klt signoff --attest 2 --input flow/serializer/serializer_routed.gds`
    (the item 2 producer, klayout-tools#4188) under the pinned attest pair
    (`klt 0.9.1` + `klayout 0.28.17.post1`), bound to the routed GDS
    `flow/serializer/serializer_routed.gds` re-closed against the current
    netlist by #119 (`regenerated_hash`
    `sha256:f5de09887d17301b9e8fe89fbdf97f84ec97d78ce362900790783e058d158f25`;
    the P&R that produced those bytes ran under `.venv-pnr`, disclosed in
    the envelope's `regeneration.generator`).
    Its `regeneration` claim is backed by
    `verification/signoff/check-serializer-pnr.sh` (`local_only`), which
    reproduces the GDS byte-identically at seed 1; see
    [`flow/serializer/PNR.md`](../flow/serializer/PNR.md). The P&R backend
    is net-name-sensitive: regenerating the netlist again would change the
    routed bytes even at identical connectivity, so the byte-compare is only
    expected to hold for the committed netlist (the check script's contract
    states this). The hand-written r2 envelope
    (`item-2-layout-digital-r2.json`, bound to the pre-#115 netlist's
    `sha256:1cecbc447…`) stays as history.
    `flow/serializer/RECORD.md` carries the netlist-regeneration context.
  - **Item 2, analog (`evidence."2.analog"`)** cites the layout attestation
    produced by `klt signoff --attest 2 --input layout/sky130_lvds_tx_driver_pad.gds`
    (the item 2 producer, klayout-tools#4188) under the then-pinned pair
    (`klt 0.9.1` + `klayout 0.28.17.post1`, issue #104), bound to
    `layout/sky130_lvds_tx_driver_pad.gds` (revision 9, issue #185: the GDS
    regenerated from `design/driver/driver.spice` after the #166 resize, the
    #177 sense resistors and the #339 CMFB compensation, with the generator
    unchanged; `sha256:c65e1990…8c24`, driver 341.1 x 584.5 um in an
    850.5 x 584.5 um top cell; r8, the #180 GDS `sha256:67fd2a4f…0bd7`, stays
    as history). Its `regeneration` claim is backed by
    `verification/signoff/check-driver-pad-gds.sh` (`local_only`); see
    [the generator setup](../layout/README.md#reproduce-the-shipped-driver-pad-gds).
    The gate uses the recorded 0.9.1 generator. At the 0.10.0 signoff pin,
    `klt gen` draws 251 of 365 cells differently. Item 3 DRC and item 4 LVS
    use the 0.10.0 deck on the shipped stream. The manifest's `content_hash` is the
    sha256 of the GDS. Earlier envelopes retain the GDS hashes and tool pins
    from those runs. The driver (#48) and the predriver (#180) are routed, and
    `ddr_mux` is placement-only.
  - **Item 3, digital (`evidence."3.digital"`)** cites the `klt drc --deck sky130`
    report on `flow/serializer/serializer_routed.gds`. The run under `.venv-pnr`
    on the #119 re-closure GDS reports `status: clean` with 0 violations.
    The manifest's `content_hash` is the sha256 of the GDS.
    Coverage disclosure (verbatim from the report's `coverage` block) is in
    [`verification/README.md`](../verification/README.md#item-3-drc).
  - **Item 3, analog (`evidence."3.analog"`)** cites the
    `klt drc --deck sky130 --top sky130_lvds_tx_driver_pad` report on
    `layout/sky130_lvds_tx_driver_pad.gds`. The run with klt `0.10.0` (klayout
    `0.30.13`) under `.venv-pnr` on the #185 GDS reports **`status: violations`,
    458 violations**, all `met4` inside `sky130_ef_io__simple_pad_and_busses`,
    zero `met5` (the stock cells' free-end met5 findings are removed in the
    design, issue #165); the resized driver adds none. The row grades **`met` through the disclosed
    foundry-cell exception** (operator ruling on #44, applied per issue #165;
    klayout-tools#4530) carried in the entry's `foundry_cell_exceptions`: one
    record — cell `sky130_ef_io__simple_pad_and_busses`, `cell_hash`
    `sha256:a27d049e…28ca`, rules `met4.space.1` 216 / `met4.enclosing.via3.1`
    160 / `met4.holes_area.1` 40 / `met4.width.1` 40 / `met4.area.1` 2,
    `bare_cell_layout` `layout/bare_pad_frame.gds` (two unmodified stock
    instances at the 75 um pitch, generated by `layout/gen_bare_pad_frame.py`),
    and `bare_cell_report` `item-3-drc-analog-r9-bare.json` (458 violations,
    identical per-rule counts, input hash = the bare layout's sha256).
    Nothing is waived beyond geometry inside that unmodified cell; the report is
    cited as evidence, not declared clean. Full record and grading conditions:
    [`layout/README.md`](../layout/README.md#foundry-cell-drc-exception-applied-issue-165).
  - **Item 4 (LVS)** is cited per partition with `klt lvs` reports (`engine: klayout`, `status: match`); the manifest's `content_hash` is the sha256 of the layout GDS.
    `evidence."4.digital"` cites the `gate-level-verilog` comparison of the
    #119 re-closure GDS against the same run's routed Verilog under `.venv-pnr`.
    It reports `power_connectivity.status: "match"` and excludes `VNB` and `VPB` from verification.
    `evidence."4.analog"` lists the driver and predriver reports. The driver
    comparison uses the #185 GDS and a reference
    derived from `design/driver/driver.spice` by substituting `SCALE` (klayout-tools#4406).
    Under `.venv-pnr`, klt `0.10.0` reports `match` for 137/137 devices and
    58/58 nets, with `body_verification: verified` and `input_verified: true`,
    comparing `res_high_po` `L` (`compare_parameters`), so the two 150 um sense
    resistors are verified in length; resistor `R`, `W`, `A` and `P` are not
    compared and the report says so (`verification/README.md`).
    The historical `item-4-lvs-analog-r2.json` records the `mismatch` against
    the unmodified netlist, and `r7`/`r8` the `mismatch` of the previous GDS
    against the #177 and #166 netlists. The second report is
    [`item-4-lvs-predriver-r3.json`](../verification/signoff/evidence/item-4-lvs-predriver-r3.json)
    (0.10.0 deck on the #185 GDS; `sky130_lvds_tx_predriver` against `design/predriver/predriver.spice`, `match`, 90/90 devices, 48/48 nets, `body_verification: verified`, 19 layout pin labels against 15 reference pins, the extra four naming the DR-010 wells; the issue-#180 first report `item-4-lvs-predriver.json` stays as history).
    The item is `met` only when every cited report matches. Pad/ESD devices are outside both analog tops.
    Details: [`verification/README.md`](../verification/README.md#t1-item-4-lvs-klt-lvs-digital-match-analog-match-scale-expanded-reference)
    and its "Predriver LVS" section.
  - **Item 11 (power delivery, structural)** is cited per partition as an array (`klt erc` supply report + LVS report, digital also the P&R response).
    Both ERC runs use the klt 0.10.0 `sky130` deck to measure substrate
    continuity. Both item 11 citations record `checked: true` and
    `by_assertion: false` for that check.
    `evidence."11.digital"` is **met**. The ERC report finds one island each
    for `VCCD` and `VSS` and checks n-well and asserted p-substrate ties.
    The digital LVS report records `power_connectivity: match`, and
    `flow/serializer/pnr.response.json` records `pdn: true` and names the tapcell.
    The P&R response citation is current: #119 re-ran P&R from the committed
    netlist, so the response's `provenance.input.content_hash` names
    `serializer_synth.v`
    (`sha256:c9760e742c2d3979b42795345cce86394152de8d4a1bb0dd17c5328a79025353`)
    and `klt place-and-route --check` reports `match` (the response was
    regenerated at klt 0.10.0 for additive schema fields, same input digest,
    GDS, Verilog and DEF byte-identical; `flow/serializer/PNR.md`). The earlier r2
    envelopes and response (bound to the pre-#115 netlist,
    `sha256:a353a87b…`) stay as history.
    `evidence."11.analog"` is **met**. It pairs the analog ERC report with
    the scale-expanded driver LVS report from item 4. On the #185 GDS, ERC
    finds one island per rail and no `erc.missing_tie` among the 17 ties
    derived from 156 well-selector boxes, including the predriver's four
    DR-010 wells. No supply-spec gap is declared any more
    (until #180 the predriver's isolation wells were labelled but unrouted); see [`verification/README.md`](../verification/README.md#t1-item-11-power-delivery-klt-erc-supply-spec).
  - **Item 10 (repo hygiene, `evidence."10"`)** cites one attestation for both
    partitions, produced by `klt signoff --attest 10` from
    [`verification/signoff/item-10-inventory.json`](../verification/signoff/item-10-inventory.json).
    When an inventoried file changes, keep the earlier envelopes and commit
    a new attestation with a message explaining why it changed.
    Revision 44 covers the ERC deck regression in the signoff workflow and
    the updated verdict-check script. Revision 43 covered the deck check
    for the cited DRC and LVS reports.
    Revision 42 (issue #181) re-attested after `.github/workflows/signoff.yml`
    moved the klt pin to 0.10.0 and began installing `pyyaml` beside the
    `--no-deps` klt; it differs from `r41` only in that file's hash and the
    attesting klt version (0.10.0). Revision 41 (PR #360 review) re-attests after the top-level `README.md`
    status paragraph was scoped to the two cells compared; it differs from
    `r40` only in that file's hash. Revision 40 (issue #185) re-attests after the top-level `README.md`
    status paragraph changed (the analog LVS now matches; 14 of 22 items met);
    it differs from `r39` only in that file's hash.
    The #177 envelopes superseded in that branch are archived under
    issue-specific names:
    [analog r4](../verification/signoff/evidence/item-1-analog-design-sources-r4-issue-177.json),
    [hygiene r17](../verification/signoff/evidence/item-10-repo-hygiene-r17-issue-177.json)
    and [hygiene r34](../verification/signoff/evidence/item-10-repo-hygiene-r34-issue-177.json).
    The original r19 filename holds the version from #195 on main. The other
    r19 envelopes came from [#175](../verification/signoff/evidence/item-10-repo-hygiene-r19-issue-167.json)
    and [#187](../verification/signoff/evidence/item-10-repo-hygiene-r19-issue-178.json).
    The original r20 filename holds the version from #175. The
    [r20 from #187](../verification/signoff/evidence/item-10-repo-hygiene-r20-issue-178.json)
    preserves the five-check inventory used before the branches were reconciled.
    The manifest's `content_hash` for item 10 is the sha256 of the inventory
    file (`item-10-inventory.json`), not of the envelope.
  - **Item 9 (testbenches shipped, `evidence."9"`)** cites the attestation
    produced by `klt signoff --attest 9` from
    [`verification/signoff/item-9-inventory.json`](../verification/signoff/item-9-inventory.json)
    for the corrected transient measurements, stimulus metadata, grading
    regression test and nominal mux and pad waveform checks.
    Revision 18 (issue #333) adds the CMFB loop-gain bench to the inventory:
    the Tian series-injection deck and its G75, nominal, negative-control and
    stabilising-control requests, the closed-loop VCMREF-step deck and its
    nominal request, the generated loop-probe driver, and the generator,
    reducer and their unit tests; revision 17 bound 34 checks, revision 18
    binds 46. The cold start's analog smoke in the revision 18 run was
    executed on the local backend, three inverter corners, because the batch
    fleet refused every launch that session (`batch_no_capacity`); the
    command, its argv and the cold-start wrapper are unchanged from
    revision 17. Revision 19 includes the AC submission script's probe freshness
    check, the corrected step windows, the matched capacitor controls, and the
    per-state grader and its regressions. Its three-corner cold-start smoke
    used the local backend on the verification worker.
    Revision 20 binds the separate AC solve and measurement grading, its
    regression tests, and the nominal request that retains the AC pass
    rawfiles. Its three-corner cold-start smoke also used the local backend.
    Revision 21 binds the CMFB step reducer's settling and window checks
    and the slow-response regression. Its three-corner analog smoke used
    the local backend. Revision 22 adds the measured rising-response
    regression and the late mean-crossing criterion for grading ringing.
    Its three-corner analog smoke used the local backend.
    The parallel revision 23 (issue #339, preserved as
    [r23-issue-339](../verification/signoff/evidence/item-9-testbenches-r23-issue-339.json))
    adds the cut-loop node probe to the inventory
    (`sim/driver-cmfb/cmfb_nodes.spice` with `request-nodes.json`, which
    located the poles behind the CMFB compensation) and binds the regenerated
    loop-probe driver, the reducer's new `--nodes` decimation and the
    compensated-record regressions. Its three-corner analog smoke used the
    local backend: the batch fleet refused every launch that session
    (`batch_no_capacity`, a shared vCPU budget held by stale launch reservations).
    Revisions 23–26 on the #343 branch bind `eye_loss.py` and its regression
    tests. Revision 27 combines both sets of changes (48 inventoried
    testbenches, 51 attestation checks, up from 46 and 49 on each branch).
    Its cold start passed with the three-corner analog smoke on the local
    backend. Revision 28 (issue #339) re-attests the set after the CMFB step
    deck's request grew to 1 µs with a 500 ns late window, the reducer learned
    to read a step request's timing (`StepDeck`) and its tests grew to cover
    it, and the loop-probe driver was regenerated for the final `VCMFB`
    capacitor (`sim/driver-cmfb/RECORD.md`, addendum of 2026-12-27); the
    inventory is unchanged (51 checks, same input digest). Its cold start
    passed with the three-corner analog smoke on the local backend.
    Revision 29 (the #339 review fixes) re-attests after the CMFB reducer and
    its tests changed to refuse step windows past the end of the trace and to
    require each step report's timing sidecar; the inventory is unchanged and
    its cold start passed, run with `KLT_SIM_BACKEND=batch`. Revision 30
    (issue #181) re-attests at the klt 0.10.0 pin through
    `--attest 9 --update-tool-pin`, which moved `pins.tools.klt` to 0.10.0 and
    recorded `provenance.tool_pin_bump` in the envelope; the testbench list is
    unchanged. Its cold start passed in full, with the three-corner analog
    smoke on the batch fleet from the 0.10.0 client (runner klt 0.10.0,
    `runner_compatibility: match`; the same request as a standalone run was
    job `klt-sim-990d179c90eb`), without `--skip-local-only` or a
    `runner_version_check` relaxation. The 0.10.0 attestation carries 100
    checks against 0.9.1's 51: one `dependency_binding` check per testbench
    and a `tool_version` pin check beside the two pin-form checks. The
    earlier envelopes remain as history. Revision 31 (issue #169) adds the four
    SDF-annotated serializer requests (two routed legs and two controls)
    and the fault-injected routed netlist to the inventory. Revision
    32 adds the digest-checking cocotb loader and refreshes the four requests.
    Revision 33 re-attests after `gen_probe.py` in `sim/driver-cmfb` had its
    lowercase comparisons inlined. Revision 34 (issue #368) re-attests after the
    unused `bits` argument was removed from `bit_sample` in `eye_loss.py` and
    its test; the inventory is unchanged and its cold start passed, run with
    `KLT_SIM_BACKEND=batch`. Revision 35 (issue #388) updates only the hashes
    of `eye_loss.py` and its tests. The paired E9 probe now reads the bits
    saved with each capture. The cold start passed with the three-corner
    analog smoke on the local backend using ngspice 46.
    When an inventoried file changes, keep the earlier envelopes and commit
    a new attestation with a message explaining why it changed.
    The #177 envelopes superseded in that branch are archived under
    issue-specific names:
    [analog r4](../verification/signoff/evidence/item-1-analog-design-sources-r4-issue-177.json),
    [hygiene r17](../verification/signoff/evidence/item-10-repo-hygiene-r17-issue-177.json)
    and [hygiene r34](../verification/signoff/evidence/item-10-repo-hygiene-r34-issue-177.json).
    Item 9 is kind-independent: the bare key `"9"` serves both partitions, so
    one inventory lists the analog and digital benches together. The
    `content_hash` is the sha256 of the inventory file. Its `cold_start` is
    [`verification/signoff/cold-start.sh`](../verification/signoff/cold-start.sh)
    (digital serializer bench with negative control, then the analog smoke through
    `klt sim`, which goes to the batch fleet on a dispatch worker).
    The cold start is `local_only`. CI skips its execution and re-hashes the
    inventoried files, including the wrapper and every `.py` file in
    `sim/driver-tran/` and `sim/driver-cmfb/`.
    [Item 9 verification](../verification/README.md#t1-item-9-testbenches-shipped-klt-signoff-attestation)
    documents the inventory scope.
  - **Item 5, digital (`evidence."5.digital"`)** cites
    [`verification/serializer/rtl.report.json`](../verification/serializer/rtl.report.json),
    a `klt functional-verification` report of the serializer bit-exact suite
    (4/4 pass, seed 21, `environment.sdf: null` — the RTL, unannotated run;
    request beside it). The row stays `unmet` / `partial_coverage` with
    `detail.missing_kinds: ["sta"]` by construction: the Digital column needs
    a `klt sta` report **plus** this one, and the STA half is not citable
    until spec S3's "every Liberty corner" wording is settled
    (`flow/serializer/STA.md` records setup failing at the five slowest `ss`
    libraries — a ratification question, out of scope of #169). Item 7 digital is
    cited separately, below.
  - **Item 7, digital (`evidence."7.digital"`)** cites two SDF-annotated
    `klt functional-verification` reports of the same suite against the routed
    netlist (#169):
    [`gate-ss_n40C_1v76`](../verification/serializer/gate-ss_n40C_1v76.report.json)
    (`max` triplet) and
    [`gate-ff_n40C_1v95`](../verification/serializer/gate-ff_n40C_1v95.report.json)
    (`min`), each 4/4 pass with `environment.sdf.annotated: true`. The row is
    `met`. The annotation is `partial`: Icarus applies no SDF `TIMINGCHECK`, so
    this is functional behaviour under back-annotated delays, not a setup/hold
    check, and it does not settle the STA failures recorded for item 5. The
    `content_hash` of each entry is the report's
    `provenance.input.content_hash`, which is what klt 0.10.0 compares; it
    binds neither the report bytes nor the inputs on disk. CI uses
    [`check-sdf-reports.py`](../verification/signoff/check-sdf-reports.py)
    to verify those bytes, the SDF against its generation record, and the
    cocotb loader and suite digests recorded in each report. The report byte
    pins are in
    [`gate-reports.sha256`](../verification/serializer/gate-reports.sha256),
    and the checker runs from `check-verdict-record.sh`. The annotated
    negative control and its limits are in
    [`flow/serializer/SDF.md`](../flow/serializer/SDF.md). With
    the PDK installed, `klt functional-verification <request> --pdk-root <root>
    --check <report>` also re-hashes the installed cell models; the checker
    only compares each report's recorded model digests with pinned values. It
    also requires the expected netlist as the report's repository source and
    cell-plus-interconnect annotation with only the documented dropped classes.
  - Every other item is uncited and renders `unmet` / `no_evidence`; the
    evidence lands under #2, #3, #4 and the design issues, tracked in #6.
- **T1–T4 checklist (bundled in pinned `klayout-tools`)** — `klt signoff` reads
  the T1–T4 checklist directly from the pinned `klayout-tools==0.10.0` wheel's
  own package data (`docs/design-evidence-tiers.md`; upstream reference at tag
  [`2AMLogic/klayout-tools@v0.10.0`](https://github.com/2AMLogic/klayout-tools/blob/v0.10.0/docs/design-evidence-tiers.md)).
  The checklist is not vendored in-tree and `--tiers-doc` is not passed; the
  pinned `klt` release alone selects the checklist
  ([`spec/decisions/0006-unvendor-design-evidence-tiers.md`](../spec/decisions/0006-unvendor-design-evidence-tiers.md)).
- **`sky130-lvds-tx.signoff.json`** — the verdict of record.

## klt pin

`klt signoff --attest` (klayout-tools#2844), the `local_only` check flag and
the item 2 attest producer (`--input <layout stream>`; klayout-tools#4188) are
in the PyPI release `klayout-tools==0.10.0`, which is the pin (#181; wheel
sha256 `7318120b43cbb86075d43ce064bf6aac7be2610bc732004a91fd20a62e0d9393`).
0.10.0 is the first release whose `klt functional-verification` report is
portable — the hashed `environment.sdf.file` (klayout-tools#5784) and the
`pdk` model resolver (klayout-tools#6434) — and the pin was moved only after
the item 9 cold start passed on the batch fleet from a 0.10.0 client
(`docs/environment.md`). klt 0.10.0 declares `pyyaml>=6`, which the
`--no-deps` install skips, so both `scripts/setup-env.sh` and
`.github/workflows/signoff.yml` install it explicitly; without it klt exits 1
at start-up. The pins live in `scripts/setup-env.sh` (`KLT_VERSION`, plus
`KLAYOUT_VERSION` for the klayout module, which serialises the layout bytes)
and `.github/workflows/signoff.yml` (both). A git build reports a dev version
and does not satisfy `==0.10.0` (klayout-tools#2823). The pin `0.8.0` was
wrong for item 2 analog: it predates the attested driver-pad GDS and its
`klt gen` renames 114 of the GDS's 237 cells, so it could not regenerate the
artifact at all (issue #104); at 0.10.0 `klt gen` draws 251 of the current
GDS's 365 cells differently. Item 2 records the 0.9.1 generator for that
stream. The current DRC, LVS and ERC reports use the 0.10.0 sky130 deck.

## Regenerate

For a new attestation, replace `N` in each `-rN` output path you use with
the next unused revision for that envelope. Keep the earlier files.

After writing a new envelope and before running `klt signoff --manifest`,
update [`sky130-lvds-tx.json`](sky130-lvds-tx.json) so that it cites the new
path. Change the `file` of every evidence entry that names the earlier
revision; an LVS report can be cited under both item 4 and item 11. For the
bare-cell DRC report, change `bare_cell_report`. Do this even when the
`content_hash` stays the same. Until then the manifest, the CI `--check`
steps and the rendered record still select the earlier envelope.

```console
signoff_klt() { uvx --from klayout-tools==0.10.0 klt "$@"; }
signoff_klt signoff --attest 9 --inventory verification/signoff/item-9-inventory.json \
             -o verification/signoff/evidence/item-9-testbenches-rN.json   # runs the cold start using KLT_SIM_BACKEND
# when the klt pin itself moves, add --update-tool-pin to the item 9 attest: it
# re-attests against the inventory with pins.tools.klt set to the running klt
# and publishes both only on a pass (r30, #181)
signoff_klt signoff --attest 10 --inventory verification/signoff/item-10-inventory.json \
             -o verification/signoff/evidence/item-10-repo-hygiene-rN.json
# if the inventory changed, copy its sha256 (provenance.input.content_hash) into the manifest
signoff_klt signoff --attest 1 --inventory verification/signoff/item-1-analog-inventory.json \
             -o verification/signoff/evidence/item-1-analog-design-sources-rN.json
# item 1 digital: the freshness leg runs `yosys` by name, and klt strips its own
# venv's bin from the child PATH -- so the pinned .venv must be active and klt
# must come from uvx, not from .venv (verification/README.md)
source .venv/bin/activate
TMPDIR=/tmp signoff_klt signoff --attest 1 --inventory verification/signoff/item-1-digital-inventory.json \
             -o verification/signoff/evidence/item-1-design-sources-digital-rN.json
deactivate
# Item 2 analog: install the recorded generator in .venv-gds (layout/README.md).
# Run the byte, footprint, placement and well checks before issuing an envelope.
# The gate hashes the scratch GDS and passes that digest to the item 2 producer.
scratch=$(mktemp -d)
GEN_WELL_SIDECAR="$scratch/wells.json" sh verification/signoff/check-driver-pad-gds.sh \
    --attest verification/signoff/evidence/item-2-layout-analog-rN.json &&
    .venv/bin/python verification/signoff/erc/derive-analog-ties.py "$scratch/wells.json" \
        verification/signoff/erc/analog.supply-spec.json --check
# item 3 analog (issue #165): full deck, never a rule subset, and the pinned
# klt needs its klayout>=0.30 floor satisfied for `drc`, so run these
# under .venv-pnr; then the bare-cell leg of the foundry-cell exception
source .venv-pnr/bin/activate
export PDK_ROOT="${PDK_ROOT:-$HOME/.ciel}" PDK=sky130A
klt drc --deck sky130 --pdk-root "$PDK_ROOT" --top sky130_lvds_tx_driver_pad --format json \
    layout/sky130_lvds_tx_driver_pad.gds > verification/signoff/evidence/item-3-drc-analog-rN.json
klt drc --deck sky130 --pdk-root "$PDK_ROOT" --top bare_pad_frame --format json \
    layout/bare_pad_frame.gds > verification/signoff/evidence/item-3-drc-analog-rN-bare.json
klt lvs --format json verification/signoff/lvs/item-4-analog-scale-expanded.request.json \
    > verification/signoff/evidence/item-4-lvs-analog-rN-scale-expanded.json
klt lvs --format json verification/signoff/lvs/item-4-predriver.request.json \
    > verification/signoff/evidence/item-4-lvs-predriver-rN.json
# Item 11 uses the deck's isolation layers to check for substrate supply shorts.
# On the shipped GDS the analog run exits 3 (ten floating ESD clamp gates).
klt erc --deck sky130 --top sky130_lvds_tx_driver_pad --format json \
    layout/sky130_lvds_tx_driver_pad.gds verification/signoff/erc/analog.supply-spec.json \
    > verification/signoff/evidence/item-11-erc-analog-rN.json
# Digital ERC is clean. The run exits 4 because antenna limits were not requested.
klt erc --deck sky130 --top serializer --format json \
    flow/serializer/serializer_routed.gds verification/signoff/erc/digital.supply-spec.json \
    > verification/signoff/evidence/item-11-erc-digital-rN.json
klt erc --check verification/signoff/evidence/item-11-erc-analog-rN.json --rerun
klt erc --check verification/signoff/evidence/item-11-erc-digital-rN.json --rerun
deactivate
# the foundry-cell exception's cell_hash (no klt subcommand prints it yet,
# klayout-tools#6946): identical from the block GDS, the bare layout or the
# stock GDS
.venv/bin/python3 -c 'from klayout_tools._provenance import cell_geometry_digest; \
    print(cell_geometry_digest("layout/sky130_lvds_tx_driver_pad.gds", \
                               "sky130_ef_io__simple_pad_and_busses"))'
signoff_klt signoff --manifest manifests/sky130-lvds-tx.json \
             --format json > manifests/sky130-lvds-tx.signoff.json
```

`--manifest` exits `3` when some T1 item is `unmet` (a clean run; the honest
state today) and `0` when all are met. The item 10 envelope records the hash
of every inventoried file (including the workflow), so editing any of them
requires re-attesting, then re-rendering the record, in the same PR. Any GDS
change refreshes the item 2 / 3 / 4 / 11 analog evidence in the same PR
(append-only records; issue #165 is the worked example).

## Freshness is CI-enforced

`.github/workflows/signoff.yml` re-attests item 1 (digital), item 10, item 1
(analog) and item 9 with `--check` against the envelope the manifest cites for each
item, and re-renders the report, failing on any byte difference
from the committed record. Item 2 (digital and analog) is not re-attested: the
analog regeneration claim is backed by the `local_only` PDK gate, and the
digital one by the `local_only` PnP check; the producer itself exists since
0.9.1 (klayout-tools#4188) and produced the analog r5 record. Both item 2
envelopes are hash-bound by that full-record comparison.

That comparison is `verification/signoff/check-verdict-record.sh`, shared by the CI
step and the local `pnpm check:signoff`: it renders `klt signoff` and requires the
bytes to equal the committed record (render exit 0 or 3 only). The local check is
therefore as strict as CI; klt's semantic `--check` is no longer used, so even a
whitespace or checklist-wording change needs a regenerated record.

The same script compares the installed sky130 deck hash with each DRC, LVS and ERC
report cited in items 3, 4 and 11, including the bare-cell exception report.
Run `python3 -I verification/signoff/check-layout-deck.py manifests/sky130-lvds-tx.json`
with the pinned klt on PATH. This digest check runs without the PDK. Full
DRC, LVS and ERC reruns use `.venv-pnr`.

## Repo-local disclosure notes (items 2 and 11)

Moved here when `manifests/design-evidence-tiers.md` was unvendored
([`spec/decisions/0006-unvendor-design-evidence-tiers.md`](../spec/decisions/0006-unvendor-design-evidence-tiers.md)):

- **Item 2 — Regeneration-freshness note (repo-local)**: a `regeneration`
  claim on this item is only as fresh as the netlist its generator runs on.
  The serializer digital partition was re-closed against the current
  `serializer_synth.v` — the pinned-`yowasp-yosys` regeneration of
  2AMLogic/sky130-lvds-tx#115 — by 2AMLogic/sky130-lvds-tx#119:
  `item-2-layout-digital-r3.json` records `regenerated_hash: sha256:f5de0988…`,
  reproduced byte-identically by `verification/signoff/check-serializer-pnr.sh`
  at seed 1 (the r2 envelope, bound to the pre-regeneration netlist's
  `sha256:1cecbc44…`, stays as history). The P&R backend is
  net-name-sensitive: a future regeneration of the netlist changes the routed
  GDS bytes even at identical connectivity, because OpenROAD's resizer and CTS
  follow net and instance names. A byte-compare failure after a netlist
  regeneration therefore means the digital evidence must be re-closed — as #119
  did — not that the flow broke; the analog partition's driver-pad GDS is
  unaffected.
- **Item 11 — Citation-freshness note (repo-local)**: a `klt place-and-route`
  response cited for this item pins its input netlist by content hash. The
  serializer digital partition's response is current: it was re-run from the
  regenerated netlist by 2AMLogic/sky130-lvds-tx#119, and its
  `provenance.input.content_hash` names the committed `serializer_synth.v`
  (`sha256:c9760e74…`, the pinned-`yowasp-yosys` regeneration of
  2AMLogic/sky130-lvds-tx#115), so `klt place-and-route --check` reports
  `match` and the `power.pdn`/tapcell facts it records describe the routed GDS
  the digital envelopes bind. The backend is net-name-sensitive, so a future
  netlist regeneration is expected to drift the response again; re-run P&R and
  the digital envelopes that cite it — as #119 did — rather than suppressing
  the check.

## Current verdict

Not T1: 15 of 22 T1 items met (item 10 once per partition; item 9, both partitions;
item 1, both partitions; item 2, both partitions; item 3, both partitions —
analog through the disclosed foundry-cell exception of issue #165; item 4,
both partitions; item 11, both partitions; item 7, digital only). Since issue #185 the four analog
layout rows (2, 3, 4 and 11) cite envelopes produced on one GDS hash
(`sha256:c65e1990…8c24`): the driver LVS (`item-4-lvs-analog-r10-scale-expanded.json`)
is `match` against the scale-expanded reference of the current
`design/driver/driver.spice` with the sense-resistor `L` compared, so item 4
analog and, through it, item 11 analog are `met`. The earlier state (12 of 22,
items 4 and 11 analog `unmet` on the `r8` `mismatch`) is recorded in the
previous revision of this section and in the `r7`/`r8` reports, kept as
history. Item 5 digital is cited but
`unmet` / `partial_coverage` (the STA half and spec S3 ratification are
pending, above); item 7 digital is `met` on the two SDF-annotated reports
(#169; `flow/serializer/SDF.md`). All others are `unmet` /
`no_evidence`. The klt 0.10.0 record (#181) cites the updated attestations
and deck-based layout checks, including measured substrate continuity for
both item 11 rows.
