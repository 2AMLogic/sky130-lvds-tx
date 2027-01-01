# Work Log

Chronological record of merged PRs and closed issues. Maintained by the Guide role.

## Archives

- [2026-11](work_log/WORK_LOG_2026-11.md)
- [2026-10](work_log/WORK_LOG_2026-10.md)

## Entries

### 2026-12-31

- **PR #234**: docs(spec): widen row P4a's junction list to name n+/p-substrate
- **PR #386**: Remove the unused bits argument from bit_sample in the driver eye probe
- **PR #387**: Verify the serializer response and GDS with one place-and-route run
- **PR #385**: Use one report path per E6 and E7 coverage bench
- **PR #382**: Inline lowercase comparisons in the CMFB probe generator
- **PR #383**: Remove unused inputs from E7 measurement card helpers
- **Issue #211** (closed): spec: row P4a's junction enumeration does not name the n+/p-substrate class the bench grades under it
- **Issue #368** (closed): Remove the unused bits argument from bit_sample in the driver eye probe
- **Issue #376** (closed): Reuse one serializer place-and-route run for both freshness checks
- **Issue #369** (closed): Simplify E6 and E7 coverage loading to one report path per bench
- **Issue #377** (closed): Inline the redundant _fold wrapper in the CMFB probe generator
- **Issue #374** (closed): Narrow the E7 generator inputs for top-level measurement cards

### 2026-12-30

- **PR #381**: feat: qualify driver DC and E7 short-circuit operating points

### 2026-12-29

- **Issue #372** (closed): sim: E6 bench controls miss at 21 of 75 G75 conditions, so those impedances are not qualified
- **PR #378**: sim: qualify E6 bench controls: AC-only control, reference, settle check, nodeset (#372)
- **PR #379**: chore(loom): resync installed Loom to v0.20.203
- **Issue #169** (closed): T1 items 5 and 7 (digital): produce klt functional-verification reports for the serializer (RTL bit-exact suite, and SDF-annotated post-route gate level)
- **PR #373**: feat: cite SDF-annotated serializer reports for T1 item 7 digital (#169)
- **Issue #335** (closed): Complete the E6 output-impedance G75 characterization
- **PR #371**: sim: complete the E6 output-impedance G75 characterization
- **PR #367**: chore(loom): resync installed Loom to v0.20.200
- **Issue #348** (closed): Route the E6 fleet submission to a batch-capable host runtime

### 2026-12-28

- **PR #366**: chore(loom): resync installed Loom to v0.20.199
- **PR #365**: chore(loom): resync installed Loom to v0.20.196
- **PR #364**: build: move the klt pin from 0.9.1 to 0.10.0 and re-attest items 9 and 10 (#181)
- **PR #363**: sim(unpowered-pad): derive the trace decks from the production sweep decks
- **PR #361**: sim(driver-dc): record the ramped-start grid and the strict G75 on the final netlist (#340)
- **PR #360**: layout: regenerate the driver pad GDS from the #166/#177/#339 netlist; re-attest analog items 2, 3, 4, 11 (#185)
- **Issue #181** (closed): Update the klt pin when serializer SDF evidence is portable
- **Issue #362** (closed): Generate unpowered-pad trace stimuli from the production sweep decks
- **Issue #340** (closed): Resolve the cold ss operating-point miss on the merged driver resize
- **Issue #185** (closed): layout: rework driver pad layout for the #166 sizing closure (XMPS x9.7, XMNS x5, N-switches x1.67) and refresh analog layout evidence

### 2026-12-27

- **PR #358**: design(driver): final CMFB capacitor closes G75 loop margin 75/75; 1 us step deck graded from its request (#339)
- **Issue #339** (closed): design: finish CMFB phase-margin closure across G75 and grade the compensated step response (D2)

### 2026-12-26

- **PR #356**: chore(loom): resync installed Loom to v0.20.187
- **PR #354**: design: compensate the CMFB loop and re-grade it over G75 (#339)
- **PR #355**: fix: remove the retired worktree:return npm script
- **PR #347**: sim: explain the nominal pad-eye height loss after the #166 resize
- **Issue #352** (closed): Remove the retired worktree:return package script
- **Issue #343** (closed): Explain the nominal pad-eye height loss after the #166 driver resize
- **PR #351**: sim(driver-dc): the cold ss 897 mV point is the engine's last-resort state, not a circuit operating point
- **PR #350**: sim(ddr-mux-timing): measure the DDR mux input aperture and state the serializer output constraints
- **PR #344**: sim(driver-cmfb): CMFB loop-gain bench for row D2 (Tian series injection)
- **PR #346**: chore(loom): resync installed Loom to v0.20.186
- **PR #345**: sim: bench output impedance (E6) and short-circuit current and stress (E7) (#335)
- **Issue #333** (closed): Add a CMFB loop-gain and phase-margin bench for spec row D2

### 2026-12-25

- **PR #342**: chore(loom): resync installed Loom to v0.20.184
- **PR #186**: analog: resize driver bias/tail/sink/switches to pass E1/E2/D2 at all 75 G75 conditions
- **Issue #166** (closed): design: close driver V_OD / V_OS (spec rows E1, E2, D2) at the 24 G75 conditions the driver-dc bench records as misses

### 2026-12-24

- **PR #331**: sim: deck-grade the V9 candidate for row P4 on the fleet — met at every converged unit, not adopted (#325)
- **Issue #325** (closed): Unpowered pad: grade the V9 sizes on the full decks and adopt them only if row P4 holds
- **PR #329**: docs: record the V9 candidate's fleet submission, not admitted for capacity (follow-up to #328)
- **PR #328**: docs(sim): trace the unpowered pad-current miss (row P4), add fleet receipts and a hot-corner candidate (#174)
- **PR #317**: Bump Repo Skills 0.29.20 -> 0.29.29
- **PR #326**: chore(loom): resync installed Loom to v0.20.176
- **Issue #174** (closed): Unpowered pad: bring P4 pad current within ±20 µA on the merged driver (residual after #177)
- **PR #322**: test: add negative controls for the trace-deck freshness gate
- **Issue #321** (closed): generate_trace.py --check is a CI gate with no negative-control test
- **PR #320**: feat: add --check to expand-scale.py and gate derived netlists in CI
- **Issue #318** (closed): CI does not check that derived netlists (trace decks, scale-expanded LVS reference) are current
- **PR #183**: analog: raise CM sense resistors 10x to cut unpowered pad-to-pad current; trace the residual paths
- **Issue #177** (closed): Bring differential and hot-corner unpowered pad currents within the P4 limit

### 2026-12-23

- **PR #316**: refactor(sim): drop live netlist hashes from coverage record
- **Issue #157** (closed): layout: tie the pad-cell p-tub and deep-n-well ring (the 4 erc.missing_tie DR-009 defers), and fix DR-009's #24 cross-reference
- **Issue #315** (closed): simplify: stop writing live design-netlist hashes into the generated driver coverage record

### 2026-12-22

- **PR #313**: docs: look up signoff evidence revisions in the block manifest
- **Issue #312** (closed): manifests/README.md: read the cited envelope revisions from the block manifest instead of restating them
- **PR #310**: chore(loom): resync installed Loom to v0.20.165
- **PR #308**: chore(loom): resync installed Loom to v0.20.164

### 2026-12-21

- **PR #305**: docs: align README status with the signoff and STA records
- **Issue #304** (closed): README.md: T1 met count (13 of 22) and ss_n40C_1v60 slack (+0.093 ns) are behind the signoff and STA records
- **PR #303**: docs: refresh the roadmap to 2026-12-21
- **PR #301**: feat(layout): route the predriver and tie its DR-010 floating wells
- **Issue #180** (closed): Implement the predriver isolation wells in layout and refresh analog signoff evidence
- **PR #299**: feat(layout): label floating wells, tie the pad body to its rails and refresh analog signoff evidence
- **Issue #77** (closed): layout: label the DR-008 floating WELL net and tie the pad-pair substrate to VSSIO so item 11 analog ERC can declare both
- **Issue #114** (closed): Document (and file upstream) the two klt/host toolchain frictions worked around in PR #111

### 2026-12-17

- **PR #297**: Bump Repo Skills 0.26.1 -> 0.29.20

### 2026-12-16

- **PR #295**: chore(loom): resync installed Loom to v0.20.144

### 2026-12-13

- **PR #290**: chore(loom): resync installed Loom to v0.20.125
- **PR #292**: feat(sim): add driver E1/E2/D2 coverage table generator by load
- **Issue #291** (closed): T1 item 8 — summarize differential swing and common-mode coverage by load

### 2026-12-10

- **PR #289**: fix(verification): fail RTL lint when rtl/ has no Verilog sources
- **Issue #172** (closed): Retire the RTL lint harness's empty-directory success path

### 2026-12-08

- **PR #287**: chore(loom): resync installed Loom to v0.20.112
- **PR #284**: docs(spec): cite SLLS261N §7.6 for the SN65LVDS31 power-off leakage in DR-013
- **PR #286**: docs(spec): cite SLLS261N §7.6 for the SN65LVDS31 in DR-008 and target-spec, recorded as DR-014
- **Issue #282** (closed): Correct the SN65LVDS31 leakage citation in DR-013
- **Issue #285** (closed): Correct the SN65LVDS31 SLLS261N section citation in DR-008 and target-spec (ratified text)
- **PR #281**: feat(sim): add row P4c, a per-device reverse-standoff bench for the pad junctions (DR-013)
- **Issue #278** (closed): spec: reverse-standoff row and per-device bench for pad n+/p-substrate junctions (split out of P4a)

### 2026-12-07

- **PR #280**: chore(loom): resync installed Loom to v0.20.108
- **PR #276**: chore(loom): resync installed Loom to v0.20.103
- **PR #275**: docs(unpowered-pad): record TOP-to-WELL sharing as not adopted
- **PR #274**: fix(signoff): retire the hand-kept deck-provenance copy and its check
- **PR #273**: refactor(sim): share slice terminal-pair reductions as .func
- **PR #272**: fix(signoff): read the attest --check envelopes from the block manifest (item-10 r34)
- **PR #267**: chore(sim): generate the unpowered-pad Sweep B request from Sweep A
- **PR #268**: fix(signoff): derive the check-driver-pad-gds stage-2 device table from driver.spice
- **Issue #262** (closed): Share TOP-to-WELL calculations across P4a device reports
- **Issue #270** (closed): verification/README.md: retire the hand-kept deck-provenance restatement and the 85-line hygiene check that re-derives it
- **Issue #271** (closed): Share the P4b terminal-pair formulas across driver slices
- **Issue #269** (closed): signoff.yml: read the four --check envelope paths from the block manifest instead of restating them
- **Issue #266** (closed): check-driver-pad-gds.sh: derive the stage-2 driver device table from driver.spice instead of hand-syncing it
- **Issue #264** (closed): unpowered-pad: generate the Sweep B request from Sweep A instead of hand-syncing two 1,151-line files
- **PR #263**: chore(loom): resync installed Loom to v0.20.101

### 2026-12-05

- **PR #259**: docs: record klt 0.10.0 SDF portability probe and the pin hold
- **PR #258**: chore(loom): resync installed Loom to v0.20.92
- **PR #207**: chore(sim): drop gt2_* duplicates of gw_*_a in unpowered-pad sweeps
- **Issue #204** (closed): Unpowered-pad sweeps: gt2_* duplicates gw_*_a, spending 4 of 11 remaining par() slots

### 2026-12-04

- **PR #257**: chore(loom): resync installed Loom to v0.20.87
- **PR #256**: chore(loom): resync installed Loom to v0.20.86
- **PR #255**: fix(driver-tran): hash the request already loaded for grading (item-9 r17)
- **Issue #254** (closed): Hash the driver-tran request already loaded for grading
- **PR #253**: chore(loom): resync installed Loom to v0.20.84

### 2026-12-03

- **PR #252**: fix(driver-tran): share strict supply-rail pairing (item-9 r16)
- **Issue #251** (closed): Share strict supply-rail pairing between the driver transient graders
- **PR #247**: chore(loom): resync installed Loom to v0.20.69
- **PR #205**: docs(spec): record the 2026-11-23 P4b junction reading in DR-008
- **Issue #203** (closed): spec: fold the 2026-11-23 P4b junction-reading ruling into DR-008 so the ratified text matches the graded benches

### 2026-12-02

- **PR #244**: fix(driver-tran): reject reserved --after-label keys (item-9 r15)
- **Issue #243** (closed): Reserve occupied JSON keys in the isolation comparator after-label option
- **PR #240**: fix: remove unused L_LICON, MET5_MIN_W_UM and MET5_MIN_AREA_UM2 constants from pad generator
- **Issue #239** (closed): Remove unused L_LICON, MET5_MIN_W_UM, and MET5_MIN_AREA_UM2 constants from layout/gen_driver_pad.py
- **PR #238**: fix(serializer): remove --good-only/--broken-only so both bench legs always run (item-9 r14)
- **PR #237**: fix(signoff): restore the direct item-1 digital freshness argv and re-attest as r3
- **Issue #236** (closed): Remove obsolete PATH override from verification/signoff/item-1-digital-inventory.json
- **Issue #227** (closed): Remove the serializer runner's unused --good-only/--broken-only flags

### 2026-12-01

- **PR #232**: fix(signoff): fail check-hygiene.sh closed on a failed git ls-files or inventory read
- **Issue #231** (closed): check-hygiene.sh: the item-9 completeness check silently passes when `git ls-files` cannot run
- **PR #230**: fix(signoff): fail check-hygiene.sh on an unlisted sim/driver-tran .py (item-10 r28)
- **PR #229**: chore: drop six .gitignore rules for paths that never existed
- **Issue #228** (closed): Remove the initial-commit sim/harness block from .gitignore: six rules for paths that have never existed
- **Issue #226** (closed): Nothing enforces the item-9 sim/driver-tran/*.py completeness rule
- **PR #225**: fix(signoff): inventory every sim/driver-tran .py in item 9 (r13)
- **Issue #224** (closed): Settle item-9 inventory scope for sim/driver-tran helper scripts and their tests
- **PR #223**: fix(driver-tran): pin compare_isolation's before-leg meta to the archived r2 copy
- **PR #222**: fix(signoff): hash cold-start.sh in the item-9 inventory (r12)
- **Issue #221** (closed): compare_isolation.py pins the before leg's request to the r2 archive but its metadata to the live bench
- **Issue #220** (closed): Item 9 inventory does not hash cold-start.sh, so the cold-start script can change without re-attestation
- **PR #219**: refactor(driver-tran): drop the dead VSW window gate and v(sw) save from the bench
- **PR #218**: fix(signoff): pin cold-start uv run to Python 3.12
- **Issue #217** (closed): cold-start.sh: uv run has no Python pin and resolves 3.14 on dispatch workers, which cocotb 2.0.1 refuses
- **PR #216**: docs(unpowered-pad): addendum corrects item-10 envelope to r24
- **Issue #215** (closed): docs(record): unpowered-pad addendum for #202 names item-10 envelope r23, but the tree binds r24
- **Issue #214** (closed): Remove dead VSW window-gate source and v(sw) vector capture in sim/driver-tran/gen_bench.py
- **PR #213**: fix(driver): scale six drv_slice diffusion annotations to their W
- **PR #212**: refactor(driver-tran): drop unused out_md dump and dead plumbing
- **Issue #210** (closed): Remove unused out_md dump and dead binding/report plumbing in compare_isolation.py
- **PR #209**: sim(driver-dc): re-record the G75 grid on the XMPW-bulk netlist
- **PR #208**: docs(design): pin klt per cell in the netlist regeneration example
- **Issue #202** (closed): design: six driver devices added by #178 carry SPICE diffusion/resistance annotations that do not match their W
- **Issue #196** (closed): Correct the klt pins in the analog netlist regeneration example
- **Issue #193** (closed): Re-run and record the powered driver-dc G75 grid on the XMPW revision

### 2026-11-30

- **PR #206**: docs(unpowered-pad): complete 30-unit table, add Sweep A gmin decks
- **Issue #201** (closed): RECORD.md 2026-11-21 addendum: complete the 30-unit table and re-attribute the Sweep A gmin evidence
- **PR #200**: chore(loom): resync installed Loom to v0.20.59
- **PR #187**: fix: define TOP against the pads and float XMPS's bulk to close P4b gate tracking
- **PR #182**: Diagnose unpowered-bench dynamic gmin failures to floating-well cold starts
- **Issue #178** (closed): Resolve P-side gate tracking and N-side thin-oxide stress under P4b
- **Issue #176** (closed): Diagnose dynamic gmin failures across both unpowered sweeps and the rail ramp
- **PR #175**: feat: isolate predriver P-side outputs with floating-well transmission gates (proposed DR-010)
- **Issue #167** (closed): design: fix the unpowered fail-safe path (findings F3 then F2, and F5) so spec rows P4, P4a, P4b pass on the unpowered-pad bench

### 2026-11-29

- **PR #199**: refactor(driver-tran): drive isolation leg grades from grade_step
- **Issue #198** (closed): Consolidate compare_isolation.py per-corner grading onto summarize.grade_step
- **PR #197**: chore: resync installed Loom surfaces

### 2026-11-26

- **PR #195**: fix(driver-tran): grade the isolation pairing's E9 eyes with the step grader
- **Issue #194** (closed): Reuse the E9 eye grader in the isolation comparison

### 2026-11-23

- **PR #192**: refactor(driver-tran): import corner_key and fmt_c from summarize
- **PR #191**: ci(signoff): share one byte-exact verdict-record check between CI and check:signoff
- **Issue #190** (closed): Dedupe corner_key/fmt_c: compare_isolation.py re-defines helpers it can import from summarize.py
- **PR #189**: Pair pre/post-isolation 1 Gb/s G75 pad-eye runs in driver-tran
- **PR #188**: chore(signoff): unvendor design-evidence-tiers.md and use pinned klt checklist
- **Issue #179** (closed): Measure the isolation gates’ effect on the 1 Gb/s pad eye across G75
- **Issue #173** (closed): Share CI's verdict-record comparison with the local signoff check
- **Issue #101** (closed): Remove manifests/design-evidence-tiers.md: a byte-identical copy of the pinned klt wheel's own package data

### 2026-11-22

- **PR #184**: sim: powered driver transient bench over G75 (E5/E9/E4-dynamic/W1)
- **Issue #168** (closed): sim: driver transient bench over G75 for rows E5 (rise/fall), E9 (PRBS-7 eye), E4 dynamic V_OS(PP) and W1 (power per lane)

### 2026-11-21

- **PR #170**: feat: add serializer RTL functional-verification evidence and post-route SDFs; cite item 5 digital

### 2026-11-20

- **PR #171**: fix(layout): remove free-end met5 DRC findings and disclose the stock-cell met4 exception
- **Issue #165** (closed): T1 item 3 (analog): apply the disclosed foundry-cell DRC exception to the stock pad frame (klayout-tools#4530 shipped in the pinned 0.9.1)
- **PR #164**: fix: re-attest item 10 repo hygiene as r11 (stale r10 spec/README.md hash)
- **Issue #163** (closed): signoff gate red on main: item-10 attestation r10 is stale after PR #117 edited spec/README.md

### 2026-11-19

- **PR #117**: docs(spec): state the decision-record placement rule semantically
- **Issue #103** (closed): spec/ has two decision-record directories under a rule its README states wrongly

### 2026-11-18

- **PR #160**: ci: add merge_group trigger to ci.yml and signoff.yml
- **Issue #159** (closed): Merge queue: add the merge_group trigger to the required-check workflow(s)

### 2026-11-17

- **PR #155**: chore(loom): resync installed Loom to v0.19.1306

### 2026-11-16

- **PR #95**: docs: roadmap as of 2026-11-13
- **PR #148**: chore(loom): resync installed Loom to v0.19.1302
- **PR #150**: fix: existence-check in_tree[].decision pointers in the reuse-lock gate
- **Issue #146** (closed): reuse.lock.json's in_tree[].decision pointers are not existence-checked by the new reuse-lock gate
- **PR #147**: fix(verification): bind item-3 DRC deck provenance to its envelopes
- **Issue #145** (closed): verification/README.md item-3 deck provenance: analog r3 hash mislabeled and 'released: false' stale
- **PR #144**: Re-close the digital physical flow against the r2 serializer netlist
- **Issue #119** (closed): Re-close the digital physical flow (routed GDS + items 2/3/4/11 digital) against #115's regenerated serializer netlist
- **PR #142**: ci: gate reuse.lock local_sha256 drift; refresh vendored setup-env hash; re-derive 0002 edit list
- **Issue #141** (closed): reuse.lock.json's local_sha256 for the vendored scripts/setup-env.sh is stale, and 0002's edit list no longer covers the file's divergences
- **PR #140**: env: provision a dedicated .venv-pnr for place-and-route on a klayout 0.30.13 pin
- **Issue #120** (closed): Module pin for the digital P&R re-closure (#119): split venv vs upstream vs full 0.30.x re-pin

### 2026-11-15

- **PR #137**: docs: scope sim provenance-correction clause to pinned vs addendum blocks
- **Issue #136** (closed): sim/README.md provenance convention: 'corrected by annotation, not rewrite' is stated unconditionally, but the current addendum block may be edited in place
- **PR #135**: docs(sim): correct unpowered-pad klayout provenance figures; state canonical-figure convention
- **PR #132**: sim(unpowered-pad): re-run the grid against the ESD-fixed pad cell (cd0c89a)
- **PR #131**: docs: state WORK_PLAN snapshot semantics in header, name generation-time recovery
- **PR #129**: sim(driver-dc): instantiate the corrected pad_cell and re-grade E1/E2 at the pad node
- **PR #127**: fix: remove unused SLOT_DEPTH_UM constant from pad generator
- **PR #126**: docs: cite klayout-tools#5780 cause beside #5798 in TMPDIR friction record
- **PR #123**: docs(signoff): re-record serializer P&R artifact digests and enforce the binding
- **PR #122**: docs: disclose klt TMPDIR-length yosys deadlock and inventory PATH-pin rationale in the verification record
- **PR #121**: fix(signoff): regenerate the serializer netlist under the pinned yosys; re-close item 1 digital as r2 (stacked on #112)
- **PR #118**: docs(layout): state the pad-seam deferral reason from live status, not issue #24
- **PR #107**: sim: add unpowered-pad DC bench for the fail-safe well biasing
- **PR #102**: sim: add driver DC bench recording V_OD and V_OS over the G75 grid
- **Issue #134** (closed): sim/unpowered-pad/RECORD.md: recorded klayout client version disagrees with the committed reports (both blocks)
- **Issue #128** (closed): WORK_PLAN.md's generated region carries no generated-at timestamp, so a stale snapshot reads as current truth
- **Issue #125** (closed): Re-run sim/unpowered-pad bench against the ESD-fixed pad cell (cd0c89a)
- **Issue #124** (closed): verification/README.md: cross-reference klayout-tools#5780 (traced cause) alongside #5798 for the TMPDIR-length yosys deadlock
- **Issue #116** (closed): driver-dc bench: re-run the G75 grid with the corrected pad_cell instantiated
- **Issue #115** (closed): Re-close the digital flow under the pinned toolchain (serializer_synth.v is not pin-reproducible; item-1 digital envelope cannot be regenerated under klt 0.9.1)
- **Issue #113** (closed): flow/serializer/PNR.md: restore the committed-artifact hash table — the routed SPEF is now pinned by nothing
- **Issue #110** (closed): layout: the pad-seam deferral row still cites closed #24 as its live reason
- **Issue #109** (closed): layout: SLOT_DEPTH_UM in gen_driver_pad.py is defined and never read
- **Issue #104** (closed): layout: the driver-pad GDS freshness gate fails because the klt pin is stale and the klayout binary is unpinned
- **Issue #97** (closed): sim: unpowered-pad DC bench for the fail-safe well biasing (spec rows P4, P4a, P4b; DR-008)
- **Issue #96** (closed): sim: driver DC bench for V_OD and V_OS (spec rows E1, E2) across the G75 grid

### 2026-11-14

- **PR #111**: fix(digital): close serializer setup timing at the in-spec ss corners
- **PR #108**: fix(pad_cell): size the ESD diode junction from the P1 budget, not 400 m²
- **PR #105**: refactor: generate the ESD clamp through the shared klt_gen wrapper
- **Issue #100** (closed): design: pad_cell ESD diode area is 400x the model default and shunts 107 mA at 1.25 V DC
- **Issue #99** (closed): Remove gen_esd(): klt_gen() is the same klt gen wrapper, generalised
- **Issue #98** (closed): Serializer S3: close setup timing at the 1.60 V and 1.76 V ss corners with 10 % clock uncertainty

### 2026-11-12

- **PR #91**: Bump Repo Skills 0.25.10 -> 0.26.1

### 2026-11-07

- **PR #87**: Bump Repo Skills 0.25.1 -> 0.25.10

### 2026-11-06

- **PR #85**: refactor(verification): fold run_bench into serializer runner and remove smoke dir
- **Issue #84** (closed): Relocate verification/smoke runner into the serializer bench and drop the importlib shim
- **PR #83**: docs: record post-route serializer STA at all hd corners (S3 not met)
- **Issue #82** (closed): Serializer spec S3: post-route klt sta at every sky130_fd_sc_hd corner with 10 % uncertainty

### 2026-11-02

- **PR #78**: feat: add analog ERC well/substrate ties and regenerate item 11 analog evidence
- **Issue #26** (closed): T1 item 11 (power delivery, structural): klt erc supply specs for VCCD/VDDIO/VSSIO across both partitions
- **Issue #74** (closed): Route VCCD/VDDIO/VSSIO across pad frame, driver and predriver in driver_pad layout
- **PR #75**: feat: strap supplies across pad frame, driver, ddr_mux and predriver
- **PR #73**: feat: add klt erc supply specs and item 11 evidence (digital met, analog unmet)
- **Issue #25** (closed): T1 item 4 (LVS clean): LVS of the analog cells against their schematics and of the serializer with power_connectivity
- **PR #72**: feat: cite klt lvs reports for T1 item 4 on both partitions
- **Issue #49** (closed): T1 item 4 prerequisite (digital): diagnose and fix the VNB power.inconsistent_pin_net finding in the routed serializer
- **PR #71**: docs: record digital LVS r2 report with power_connectivity match

