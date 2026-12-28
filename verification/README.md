# verification

Cold-start digital verification harness: cocotb + Icarus Verilog, PDK-free.

## Layout

    verification/
      lint_rtl.sh                 Verilator lint of rtl/*.v
      serializer/                 serializer bench (`pnpm test`): runner.py hosts run_bench(),
                                  requirements.txt pins cocotb; has a negative control

Later benches follow `verification/<bench>/{runner.py,requirements.txt,test_<bench>.py,negative_control/}`
and call `run_bench()` from `serializer/runner.py` rather than copying it
(or first move it to a neutrally named shared module; see `spec/decisions/0004-relocate-smoke-runner.md`).

## Cold start

    pip install -r verification/serializer/requirements.txt
    python3 verification/serializer/runner.py   # serializer bench (what `pnpm test` runs); works from any directory
    verification/lint_rtl.sh

Prerequisites: `iverilog`, `verilator` (apt). Exit status is 0 only if the good
DUT passes every test **and** the negative control fails.

## Pinned toolchain

| Tool | Version |
|---|---|
| cocotb | 2.0.1 (`requirements.txt`) |
| Icarus Verilog | 13.0 (CI prints `iverilog -V`; Ubuntu apt may differ) |
| Verilator | 5.x (CI prints `verilator --version`) |

## Re-running the local_only checks

Two toolchain frictions affect the checks marked `local_only` (run on a
workstation, not in CI). Both surfaced in PR #111 and were disclosed only
in that PR's body; recorded here so the repo carries them.

**`TMPDIR` must be a short path.** `klt synthesize`'s yosys → `yosys-abc`
invocation deadlocks when the `TMPDIR` path is longer than ~35 characters:
yosys blocks reading abc's stdout while abc polls stdin, with no diagnostic
and no timeout on this host —
[#5780](https://github.com/2AMLogic/klayout-tools/issues/5780) reports the
300 s yosys watchdog firing in its own configuration. The trigger is the
path *length*, not that `TMPDIR` is
non-default — a short custom `TMPDIR` is fine. Measured 2026-11-15 against
klt `0.9.2.dev1029+g76f47afa48f1` and host yosys `0.67+post` (git
`b8e7da6f`): `/tmp` (4 characters), a 10-character and a 35-character
`TMPDIR` pass in ~4 s; 36 and 65 characters hang. The harness's per-session
`TMPDIR` is ~64 characters, so it hangs. Remedy: `TMPDIR=/tmp` — it works
because it is *short*, not because it is the default. Filed upstream as
[2AMLogic/klayout-tools#5798](https://github.com/2AMLogic/klayout-tools/issues/5798)
alongside
[#5780](https://github.com/2AMLogic/klayout-tools/issues/5780), the filing
that carries the traced cause: readline's wrapped echo of the
`source <abc.script>` line breaks yosys's ABC `source` handshake, so both
sides block (adjacent:
[#5773](https://github.com/2AMLogic/klayout-tools/issues/5773),
the yosys watchdog, which did not fire on the multi-hour hangs observed).
The same `TMPDIR` warning is repeated at the call site in
`verification/signoff/check-serializer-netlist.sh`.

**The item 1 digital freshness check runs under whatever `klt` and `yosys`
`PATH` resolves, and `klt signoff --attest` strips its own venv from that
`PATH`.** `verification/signoff/item-1-digital-inventory.json` runs
`sh verification/signoff/check-serializer-netlist.sh` directly (its form at
`e4167d4`). The `PATH="$HOME/.local/bin:$PATH"` wrapper that PR #111 added so a
pinned-klt attestation could run the pre-#115 host-yosys netlist was removed in
#236, as this section scheduled: since #115 the committed netlist is the pinned
`yowasp-yosys` build, and `klt synthesize` shells out to `yosys` by name, so a
host `yosys` re-synthesizes a different netlist and the check reports the
committed one stale. klt 0.9.1's `signoff_attest._command_env` removes the
`bin` directory of the venv klt itself runs in from every declared command's
`PATH` (so a bare `python3` resolves to the repo's interpreter), and there is no
knob to keep it. Running the attest as `.venv/bin/klt` therefore hides the
pinned `yosys` beside it and the check falls through to the host tools. Run the
attest through `uvx` with the pinned `.venv` active instead:

    source .venv/bin/activate
    TMPDIR=/tmp uvx --from klayout-tools==0.10.0 klt signoff --attest 1 \
        --inventory verification/signoff/item-1-digital-inventory.json \
        -o verification/signoff/evidence/item-1-design-sources-digital-rN.json

Measured 2026-12-02 at `42bac7f` (klt `0.9.1`, `yowasp-yosys`
`0.68.0.0.post1208`, host `yosys` `0.67+post`): `.venv/bin/klt` → `fail`, 3/4;
`uvx` klt without `.venv` on `PATH` → `fail`, 3/4; `uvx` klt with `.venv`
active → `pass`, 4/4, byte-identical across runs. The same recipe holds at
klt `0.10.0` (#181: `pass`, 4/4, same input digest as the cited `r3`). 0.10.0
still strips the venv `bin`; it only prepends a shim that resolves a bare
`klt` to the attesting klt, which covers the item 9 and item 1 analog
commands (`.venv/bin/klt` suffices there) but not `yosys`.

## Negative-control rule

A bench that has never failed is not known to be able to. Each bench ships a
broken DUT with the same module name and ports; the exact, unmodified test
module must fail against it. The runner exits non-zero if it passes.

## Result file

`results/serializer.json` (gitignored; `--out` to change): per-test pass/fail for
both legs of the bench, cocotb seed (`COCOTB_RANDOM_SEED` overrides), python/cocotb/iverilog
versions, `git rev-parse HEAD`, and `overall`.

Reuse decision for the sibling's runner: `spec/decisions/0001-verification-runner-kept-separate.md`.

## Item 3 DRC

T1 checklist item 3, one `klt drc` report per partition, committed under
`verification/signoff/evidence/` and cited from `manifests/sky130-lvds-tx.json`.

### Deck provenance

Each report carries its deck, klt and PDK provenance in its own `provenance`
block; print it with:

    python3 - <<'EOF'
    import glob, json, os
    for f in sorted(glob.glob(os.path.join("verification/signoff/evidence", "item-3-drc-*.json"))):
        p = json.load(open(f))["provenance"]
        print(os.path.basename(f), p["klt_version"], p["deck"]["content_hash"], p["deck"]["released"], (p.get("pdk") or {}).get("name"))
    EOF

The manifest cites `item-3-drc-analog-r8.json` and `item-3-drc-digital-r3.json`;
the earlier reports are kept append-only. `item-3-drc-analog-r2.json`
records `gf180mcuA` (uncited by the manifest, not investigated).

    export PDK_ROOT=~/.ciel PDK=sky130A
    klt drc --deck sky130 --pdk-root "$PDK_ROOT" --format json \
        flow/serializer/serializer_routed.gds > verification/signoff/evidence/item-3-drc-digital-r3.json
    klt drc --check verification/signoff/evidence/item-3-drc-digital-r3.json --pdk-root "$PDK_ROOT"

(`klt drc` exits 3 on violations; the report is still written.) `--check` is `local_only`:
it needs the PDK and is not run in CI. **Since issue #165 the analog leg has its own
commands** (free-end met5 completions in the GDS, disclosed foundry-cell exception; the
full-deck runs must not subset rules, and the pinned `klt` needs a satisfied
`klayout>=0.30` floor for `drc` — the repo runs them under `.venv-pnr`):

    klt drc --deck sky130 --pdk-root "$PDK_ROOT" --top sky130_lvds_tx_driver_pad --format json \
        layout/sky130_lvds_tx_driver_pad.gds > verification/signoff/evidence/item-3-drc-analog-r8.json
    klt drc --check verification/signoff/evidence/item-3-drc-analog-r8.json --pdk-root "$PDK_ROOT"
    klt drc --deck sky130 --pdk-root "$PDK_ROOT" --top bare_pad_frame --format json \
        layout/bare_pad_frame.gds > verification/signoff/evidence/item-3-drc-analog-r8-bare.json

| Partition | Status | Violations |
|---|---|---|
| digital (`serializer_routed.gds`) | `clean` | 0 |
| analog (`sky130_lvds_tx_driver_pad.gds`) | `violations` | 458 |

**Analog is not `clean`, and nothing was waived or relaxed.** The r3-era state
(486, later 484: 458 `met4` + 26 `met5`) changed in two steps, both in issue #165:

- The 26 `met5.width.1` + 2 `met5.area.1` free-end findings are **removed in the
  design**: parent-level met5 boxes extend every stock edge stripe at the pair's
  two free ends to 1.8 um width / 4.4 um^2 (`complete_met5_edges` in
  `layout/gen_driver_pad.py`; the stock cell is unmodified — `layout/README.md`).
  The r4 report has **zero `met5`** findings.
- The remaining 458 are all `met4` with `source_cell`
  `sky130_ef_io__simple_pad_and_busses` (`met4.space.1` 216,
  `met4.enclosing.via3.1` 160, `met4.holes_area.1` 40, `met4.width.1` 40,
  `met4.area.1` 2), i.e. the stock cell instantiated twice in the pad pair. They
  are covered by the **disclosed foundry-cell exception** of the operator ruling
  on #44, applied per issue #165 via `foundry_cell_exceptions` on the manifest's
  `3.analog` entry (klayout-tools#4530, in klt 0.9.1): cell
  `sky130_ef_io__simple_pad_and_busses`, `cell_hash`
  `sha256:a27d049e…28ca`, rules = the bare-cell report's exact `rule_counts`,
  `bare_cell_layout` `layout/bare_pad_frame.gds` (two unmodified instances at the
  75 um pitch, generated by `layout/gen_bare_pad_frame.py`), `bare_cell_report`
  `item-3-drc-analog-r8-bare.json` (458, identical per-rule counts, input hash =
  the bare layout's sha256 `8cd5fc0a…1bca`; the #165 record is `r4-bare`, same
  counts). The grader applies the exception only because the
  record's rules equal the bare counts, the block's `rule_counts` equal their
  sum, and every violation's `source_cell` is the excepted cell; the citation
  carries `foundry_cell_exceptions` and `input_verified: true`.

`klt signoff` grades the analog row `met` on that exception, **not** on
`status: clean` — the report is `violations` (458), cited as evidence. The
classification of what the findings are (issue #44) and the exception's full
record are in
[`layout/README.md`](../layout/README.md#foundry-cell-drc-exception-applied-issue-165).
The earlier reports through `item-3-drc-analog-r7.json`
are kept (append-only); the manifest now cites `item-3-drc-analog-r8.json`, the
full-deck re-run with klt 0.9.1 (klayout 0.30.13) on the GDS issue #185
regenerated from the resized driver
(`sha256:c65e19903d745af1a3c29d27fcfc3fa5bd95c8e46ebc0b601db6f92152278c24`, the
committed file; same 458, same five rules, every
`source_cell` still the stock frame, `coverage` block identical to `r7`). The
`r7` report is the issue-#180 run on the previous stream
(`sha256:67fd2a4f…0bd7`), with the same numbers. The upstream gap that no `klt`
subcommand prints a cell's geometry digest is filed as
2AMLogic/klayout-tools#6946.

**Coverage, quoted verbatim from each report's `coverage` block** (quote the committed report,
not this copy, if they differ):

- `deck_scope` (both): `["cap2m", "capm", "ct", "difftap", "li", "licon", "m1", "m2", "m3", "m4", "m5", "npc", "nsdm", "nwell", "poly", "psdm", "rpm", "urpm", "via", "via2", "via3", "via4", "x"]`
- `layers_in_stream_without_rules`, analog: `["66/13", "70/5", "70/16", "71/5", "71/16", "72/5", "72/16"]`
- `layers_in_stream_without_rules`, digital: `["64/5", "64/16", "64/59", "67/5", "67/16", "68/5", "68/16", "69/5", "69/16", "72/5", "72/16", "81/4", "83/44", "122/16", "235/4", "236/0"]`
- `rules_skipped`, analog (42; the r4 GDS draws via4, so the via4 family and `met4`/`met5.enclosing.via4.1` are checked, not skipped — r3's 48-entry list is in that report): `areaid_re.ongrid.1`, `capm.*`/`capm2.*` (8), `hvntm`, `hvtp`, `hvtr`, `lvtn`, `mf`, `ncm`, `nsm`, `pad`, `pwbm`, `pwde`, `pwell_rs`, `tunm`, `uhvi`, `vhvi`, `vpp` `.angle.1`/`.ongrid.1` (30), `urpm.width.1`, `met3.enclosing.capm.1`, `met4.enclosing.capm2.1`. Full list in the report.
- `rules_skipped`, digital (48): the analog list without `hvtp.*`, `met4.enclosing.via4.1`, `met5.enclosing.via4.1` and the four `via4.*` rules, plus `dnwell.angle.1`, `dnwell.ongrid.1`, `hvi.angle.1`, `hvi.ongrid.1`, `nwell.enclosed.hvi.1`, `rpm.angle.1`, `rpm.ongrid.1`, `rpm.width.1`. Full list in the report.
- Skipped rules are `inapplicable` / `no_applicable_geometry` in the report, and `unmodeled_rules` lists DRM rules the curated deck does not transcribe at all.
- Analog `voltage_domain_warnings`: the `hvi` (75/20) thick-oxide marker is modelled only for device recognition and `nwell.enclosed.hvi.1`; geometry drawn inside it is checked at general-case thresholds, not the medium-voltage ones (`difftap.14` etc.). Pad/ESD and 5 V device layers are therefore **not** fully covered by this deck.

### Pad-body DRC comparison

The pinned PDK's default native deck (`sky130A.lydrc`) flagged each junction
where a 2 µm met4 bar met a wider pickup. Extending each bar to both pickup
edges removed all eight added `m4.5ab` markers. The full native violation
records, including cells and bounding boxes, match the base layout.

| Driver-pad layout | Native findings | Native `m4.5ab` | Curated `sky130` findings |
|---|---:|---:|---:|
| Base (`d8a54aa`) | 235 | 20 | 458 |
| 2 µm bars (`4b1e82f`) | 243 | 28 | 458 |
| Full pickup width (GDS `eccbf4b3…b010`) | 235 | 20 | 458 |

Run this comparison from the repository root with the pinned tools.

```sh
gds=layout/sky130_lvds_tx_driver_pad.gds
scratch=$(mktemp -d)
git show "d8a54aa:$gds" > "$scratch/base.gds"
cp "$gds" "$scratch/current.gds"
for rev in base current; do
    .venv-pnr/bin/klt drc --engine klayout --pdk sky130A --pdk-root "${PDK_ROOT:-$HOME/.ciel}" \
        --top sky130_lvds_tx_driver_pad --format json "$scratch/$rev.gds" \
        > "$scratch/$rev.json" || [ "$?" -eq 3 ] || exit 1
done
jq -es 'all(.[]; .provenance.deck.name == "sky130A.lydrc" and .violation_count == 235)
        and (.[0].violations | sort) == (.[1].violations | sort)' "$scratch/base.json" "$scratch/current.json"
```

## T1 item 4: LVS (`klt lvs`): digital `match`, analog `match` (scale-expanded reference)

Three probe runs with `engine: klayout` and the curated `sky130` deck: the
analog driver, the analog predriver (issue #180) and the digital serializer.
Requests: `verification/signoff/lvs/item-4-{analog,predriver,digital}.request.json`
(the analog citation uses `item-4-analog-scale-expanded.request.json`);
reports: `verification/signoff/evidence/item-4-lvs-{analog,predriver,digital}*.json`.
The manifest cites `item-4-lvs-digital-r4.json` (`4.digital`) and, as a list,
`item-4-lvs-analog-r9-scale-expanded.json` and `item-4-lvs-predriver-r2.json`
(`4.analog`). The item is `met` only when every cited report matches, and both
analog reports do since issue #185.

**Analog item 4 is `met` since #185** (klt `0.9.1`, klayout `0.30.13`, under
`.venv-pnr`). The driver GDS is regenerated from `design/driver/driver.spice`
(`sha256:4bb17385ec8a546aa02d367459fc769c8ea9763e74864322e862bb2eb149261a`) as
it stands after the #166 resize, the #177 sense resistors and the #339 CMFB
compensation, with `gen_driver_pad.py` unchanged. On that stream
(`sha256:c65e19903d745af1a3c29d27fcfc3fa5bd95c8e46ebc0b601db6f92152278c24`)
the scale-expanded compare `item-4-lvs-analog-r9-scale-expanded.json` is
`match`: 137/137 devices, 58/58 nets, 26 layout pin labels against 18
reference pins (the extra eight name the driver's floating-well rails;
`strict_top_level_pin_count` is false), `body_verification: verified`,
`input_verified: true`, `mismatch_count` 7 with `error_count` 0. The request
compares `res_high_po` `L` (`compare_parameters: {"res_high_po": ["L"]}`), so
both 150 µm sense resistors are verified in length (their drawn poly body is
150.78 µm including the end caps). `python3 -I
verification/signoff/lvs/expand-scale.py --check` passes on that reference.

**What the analog `match` does not verify**, quoted from the report's own
`device_parameter_coverage` and warnings: for `res_high_po` (2 devices each
side) `L` is compared and `R` is `placeholder_value` (the reference is a
`subckt-call` conversion, so its `R` is the literal 0; the layout side reads
34828.03 Ω), `W`, `A` and `P` are `secondary` parameters that KLayout's
comparer never compares — a resistor that differed in width would still
`match`. The remaining warnings are three `topology` notes (`xsl_e1a/XMPW` and
`xsl_e1b/XMPW` paired ambiguously but resolved structurally; an empty `pnp`
class) and `topology.flattened` (4 reference circuits collapsed into 1).
`power_connectivity.status` is `unchecked` because the reference is a SPICE
netlist whose supply nets take part in the ordinary compare — "does not
apply", never "verified". Pad/ESD devices are outside both analog tops and are
not covered by this LVS. Reports are append-only; earlier ones are kept.

**Negative control.** The current request, with only the GDS input switched back
to the previous stream (`sha256:67fd2a4f…0bd7`, the pre-#166 widths and 15 µm
sense resistors) and the same reference (`sha256:f190f243…`), is
`item-4-lvs-analog-r9-negative-control.json`: `mismatch`, 219 findings of which
214 errors (`device.unmatched` 164, `net.merged` 21, `net.split` 21,
`device.property` 8). The property errors include both sense-resistor lengths
(15 vs 150 µm) and the `XCC` capacitor (W 20 vs 480 µm, L 2 vs 10 µm). To
reproduce it, put that stream at the request's layout path
(`git show dc1aa3d:layout/sky130_lvds_tx_driver_pad.gds`) and run the request;
restore the file afterwards. The report records the in-repo path, so
`klt lvs --check` on it fails against the current GDS by design.

`item-4-lvs-analog-r8-scale-expanded.json` is historical, not the current
control: it compared the same stream with the pre-#339 reference
(`sha256:b7e05b11…`, from `aa06581`) and recorded 233 findings, 228 errors.
That stream's reports stayed `match` through `r6` only because resistor geometry was not compared then; #177 added
`compare_parameters` and `r7` went `mismatch` on the sense-resistor `l_um`,
#166 on the device widths. The table below describes the reports up to `r6`.

**The analog citation compares against a derived netlist, not `design/driver/driver.spice`:**
`verification/signoff/lvs/expand-scale.py` substitutes the `SCALE=11` value into `m={SCALE}`
because the converter does not evaluate it (klayout-tools#4406). The unmodified-netlist report
`item-4-lvs-analog-r2.json` stays `mismatch` (8 unmatched devices, all the `SCALE` slice) and is
kept as append-only evidence. The pad/ESD devices are outside both analog tops
and are not covered by this LVS. Reports are append-only; earlier ones are kept.

| Partition | `status` | `power_connectivity.status` | Why |
|---|---|---|---|
| Analog (`sky130_lvds_tx_driver` vs `design/driver/driver.spice`) | `match` scale-expanded (cited `r9`); `mismatch` unmodified netlist and on the pre-#185 GDS (`r9-negative-control`; historical `r8`) | `unchecked` (not applicable to `subckt-call`) | `item-4-lvs-analog.json` (placement-only layout): 309 devices and 500 nets extracted against 11 and 29, 0 matched. Re-run as `item-4-lvs-analog-r2.json` after routing (#48), with `flatten_*`, `combine_devices` and `compare_mos_flavour`: 89/89 devices, 50/50 nets, 81 and 37 matched; the 8 unmatched are the `SCALE=11` slice, whose `m={SCALE}` the converter does not evaluate (klayout-tools#4406). With the scale substituted into a derived netlist (`item-4-lvs-analog-r2-scale-expanded.json`) the same layout is `match` (89/89, 50/50, 18/18 pins). Issue #165 re-ran it on the met5-completed GDS as `item-4-lvs-analog-r3-scale-expanded.json` (klt `0.9.1` under `.venv-pnr`), same `match`, hash-bound to that GDS (`input_verified: true`). Issue #77 re-ran it on the regenerated GDS against the scale-expanded current `driver.spice` as `item-4-lvs-analog-r5-scale-expanded.json`: `match`, 137/137 devices, 58/58 nets, 26 layout pin labels against 18 reference pins (the extra eight name the driver's floating-well rails; `strict_top_level_pin_count` is false), `body_verification: verified`; the manifest cited the `r5` report. Issue #180 re-ran it on the GDS with the routed predriver as `item-4-lvs-analog-r6-scale-expanded.json`: the same `match` and counts, hash-bound to that GDS. The `r7` and `r8` reports on that same GDS, after #177 and #166 changed the netlist, are `mismatch` (`r8` with resistor `L` compared). Issue #185 regenerated the GDS from the current netlist: `item-4-lvs-analog-r9-scale-expanded.json` is `match`, 137/137, 58/58, 26 labels against 18 pins, `body_verification: verified`, `res_high_po` `L` compared. |
| Analog, predriver (`sky130_lvds_tx_predriver` vs `design/predriver/predriver.spice`) | `match` (cited `r2`) | `unchecked` (not applicable to `subckt-call`) | `item-4-lvs-predriver.json`, the first LVS of the predriver cell (issue #180, klt `0.9.1` under `.venv-pnr`, schema 3), on the GDS with the block routed completely: 90/90 devices, 48/48 nets, `body_verification: verified`, 19 layout pin labels against 15 reference pins (the extra four name `PWM`, `PWE`, `PWN` and `PWX`). Issue #185 re-ran it on the regenerated GDS, where the predriver cell is geometrically identical, as `item-4-lvs-predriver-r2.json`: the same `match` and counts. Details and negative controls: "Predriver LVS" below. |
| Digital (`serializer_routed.gds` vs `serializer_routed.v`, `gate-level-verilog`) | `match` | `match` | `item-4-lvs-digital-r4.json` (re-run on the issue-#119 re-closure GDS against the same P&R run's routed verilog, klt `0.9.1` under `.venv-pnr`, schema 3): signal compare matches, `power_connectivity.status: "match"`, no error findings, `reference.form: "gate-level-verilog"`. The `VNB`/`VPB` well-layer LEF pins (274 instances each) are **excluded and disclosed** by the tool, not verified: substrate continuity is not modelled in abstract-cell extraction. The `r3` report (the issue-#98 netlist, 275 instances), the first report `item-4-lvs-digital.json` (`mismatch`, `VNB` finding) and the `r2` report (the #4363-fix re-run, 248 instances) are kept as append-only evidence. |

**Digital `VNB` finding: diagnosed (#49), tool gap, not a flow defect.** Record:
`verification/signoff/evidence/item-4-lvs-digital-diagnosis.md`. A transistor-level
`klt extract` of the same GDS (no `--abstract-cells`) puts all 359 NMOS bodies on
`VGND|VSS` and all 360 PMOS bodies on `VCCD|VPB|VPWR`, and the routed DEF ties `VNB`
to `VSS` in `SPECIALNETS`. The two outliers come from how abstract extraction
probes the LEF `pwell` pin at its bounding-box centre, where parent routing
(`word_clk` met1 over `a21oi_1_0`, the `VCCD` met5 strap over `a22o_1_1`) is picked up.
Tracked upstream as 2AMLogic/klayout-tools#4363. The report therefore stays
`power_connectivity: mismatch`; the finding is not waived and `options.power_connectivity`
stays `true`. #4363 has since landed (klayout-tools PR #4366, `6f28dd6`; no PyPI release includes it yet, 0.8.0 predates it), and the re-run is `item-4-lvs-digital-r2.json`, `match`. `VNB`/`VPB` are now reported under `excluded_pins` rather than checked, so the PDN tie of `VNB` rests on the DEF `SPECIALNETS` and transistor-level extraction evidence in the diagnosis record.

Warnings only, digital: `topology` x3 (empty `nfet`/`pfet`/`pnp` classes, not real),
`topology.power_only_pruned`, `topology.reference_port_alias_joined` x3
(`word_clk`, `dout[0]`, `dout[1]`), `topology.top_level_pins_anchored`.
Analog driver, `r9`: `device.geometry_not_compared` (`res_high_po` `W`/`A`/`P`
secondary), `device.parameter_excluded` (`res_high_po` `R`, by the request's
`compare_parameters`), `device.placeholder_value` (`RES_HIGH_PO` `R`), three
`topology` pairing notes and `topology.flattened`; `device.body_unverified` is
gone since `r5` (the floating-well rail labels name the PMOS bodies). `r5` and
`r6` carried the same list without `device.parameter_excluded`. Predriver: one
`topology` warning (an empty `pnp` class, not real) and nothing else.

The deck does distinguish `g5v0d10v5` from `01v8` (`compare_mos_flavour`: a
swapped reference card gives `device.class`). Pad/ESD devices (the clamp, `D1`,
the pad frame) are outside both analog tops and remain not established; the
`met` grade for item 4 covers the driver, the predriver and the serializer. The
unmodified-netlist analog `r2` report is `mismatch` only because of the
converter gap above (klayout-tools#4406); the manifest cites the scale-expanded
`match` report instead (the `r9` report on the issue-#185 GDS) beside the
predriver `match`, and grades `4.analog` and `4.digital` `met`.

Digital needs `layout.abstract_cells` (`sky130_fd_sc_hd__*`) plus the library LEF;
without it the routed GDS extracts 719 flat transistors against a 0-device
reference. Re-run with:

    export PDK_ROOT=~/.ciel PDK=sky130A
    klt lvs --format json verification/signoff/lvs/item-4-digital.request.json > verification/signoff/evidence/item-4-lvs-digital-r4.json
    klt lvs --check verification/signoff/evidence/item-4-lvs-digital-r4.json   # drift check

The digital `r2` report was produced with
`uvx --from git+https://github.com/2AMLogic/klayout-tools@6f28dd6d74de81845995045c87689961092df924 klt`
(0.8.1.dev350), since the fix is not yet in a release.

The digital request names the LEF by absolute path; edit it for your `PDK_ROOT`.

### Predriver LVS (issue #180)

`item-4-lvs-predriver-r2.json` (the #185 re-run on the current stream; the
issue-#180 first report, `item-4-lvs-predriver.json`, is kept beside it) compares
`sky130_lvds_tx_predriver` with
`design/predriver/predriver.spice` (`verification/signoff/lvs/item-4-predriver.request.json`,
the driver request's options), klt `0.9.1` under `.venv-pnr`:

    klt lvs --format json verification/signoff/lvs/item-4-predriver.request.json \
        > verification/signoff/evidence/item-4-lvs-predriver-r2.json
    klt lvs --check verification/signoff/evidence/item-4-lvs-predriver-r2.json   # layout and reference hashes

What it is bound to, by hash (`environment.layout_sha256` and
`environment.reference_sha256`, both re-verified by `--check`):

- Layout: the committed `layout/sky130_lvds_tx_driver_pad.gds`,
  `sha256:c65e19903d745af1a3c29d27fcfc3fa5bd95c8e46ebc0b601db6f92152278c24`
  (issue #185). The predriver cell has the same `cell_geometry_digest`
  (`sha256:a75defa7…`) as on the issue-#180 GDS `sha256:67fd2a4f…0bd7`, which
  the first report is bound to.
- Reference netlist: `design/predriver/predriver.spice`,
  `sha256:2f6e4f0c4e9cdcef1d030f94da94fd213b546a4624b8c7c9948e4daed8fa047c`.
- Reference schematic: `design/predriver/predriver.sch`,
  `sha256:19dc27fc219da37fcdd9040355655e35d9f777abc49002f43c41a54c2898b74b`.
  Both files were last changed in `304428e` (the N-side isolation, 2026-11-21)
  and carry the same bytes on `main` at `d63ddf4`, the base of issue #180, and
  at `dc1aa3d`, the base of issue #185; the netlist is the one the item-1
  inventory derives from the schematic.

Before #180 the block routed only its supplies, and this compare on that GDS
(`eccbf4b3…b010`) pairs nothing: 90 devices against 90 and 218 layout nets
against 48, 0 matched (`mismatch`, 356 errors), so it could not have said
anything about the wells. Routing the four well nets alone was tried too and
still pairs 0 devices (174 nets against 48, `mismatch`, 312 errors), because
every device keeps an unrouted signal terminal. With the block routed
completely the report is `match`: 90/90 devices, 48/48 nets, `body_verification: verified`, and 19
layout pin labels against 15 reference pins (`strict_top_level_pin_count` is
false; the extra four name the wells). That is the statement the issue asks
for: the devices, bodies and well connections of the DR-010 schematic as
netlisted are what the GDS draws, and `PWM`, `PWE`, `PWN` and `PWX` are distinct
from each other and from `VCCD` and `VSSIO`.

Negative controls. `check-pad-well-ties.py --short OUT.gds A B` writes a copy
of the GDS whose predriver has a met3 path between the labelled rails of `A`
and `B`; the compare runs on a copy of the request with absolute layout and
reference paths (a scratch request's relative paths resolve against its own
directory):

| Scratch layout | `status` | Errors | What it shows |
|---|---|---:|---|
| `PWM` joined to `PWE` | `mismatch` | 16 | `net.merged` for `PWM` and `PWE`; 14 devices unmatched |
| `PWM` joined to `VCCD` | `mismatch` | 165 | the path crosses other met3 wires on its way (41 nets merged, 37 split): LVS fails, but not as a `PWM`-`VCCD` diagnosis in particular |

The specific form of the second control is the geometric check's own
(`check-pad-well-ties.py`: `PWM and VCCD are one island`), which
`check-driver-pad-gds.sh` runs with its negative controls on every pass.

## T1 item 9: testbenches shipped (`klt signoff` attestation)

Inventory: `verification/signoff/item-9-inventory.json`; envelopes
`verification/signoff/evidence/item-9-testbenches-r*.json` (append-only; the
manifest cites the latest), produced by `klt signoff --attest 9` at the pinned
klt (`0.10.0` since #181, envelope `r30`; `0.9.1` before). Its `cold_start`
(`verification/signoff/cold-start.sh`) is `local_only`, so CI re-hashes the
inventoried files but does not re-run it.

**Scope rule for `sim/driver-tran/`:** every `.py` file in that directory is
item-9 inventoried -- bench generators (`gen_bench.py`), analysis helpers
(`summarize.py`, `eye_plot.py`, `compare_isolation.py`) and their unit tests
(`test_*.py`) alike -- so an unlisted `.py` file there is a bug, not a scope
call (issue #224). The item-9 attest `--check` cannot see an unlisted file
(it re-hashes only what the inventory lists), so the rule is enforced
mechanically by item 10: `verification/signoff/check-hygiene.sh` runs the
`comm -23` of `git ls-files 'sim/driver-tran/*.py'` against the inventory's
`testbenches` and fails naming every unlisted file, which turns `signoff.yml`
red (issue #226). The manual form of the same check, for reference:

    comm -23 <(git ls-files 'sim/driver-tran/*.py' | sort) \
             <(python3 -c "import json; [print(p) for p in json.load(open('verification/signoff/item-9-inventory.json'))['testbenches']]" | sort)

which prints nothing while the inventory is complete.

**The same rule covers `sim/driver-cmfb/`** (issue #333): its loop-probe
generator (`gen_probe.py`, which derives the broken-loop driver from
`design/driver/driver.spice` by path), its record reducer (`summarize.py`) and
their unit tests are inventoried, as are the Tian series-injection bench
with its G75, nominal and control requests and the closed-loop VCMREF-step
bench with its request, and `check-hygiene.sh` runs the same `comm -23` over
`git ls-files 'sim/driver-cmfb/*.py'`. The inventoried `run-ac.sh` checks the
probe against the current driver before submitting an AC request. CI runs the
same generator's freshness and reversal tests alongside the CMFB grading tests.

## T1 item 11: power delivery (`klt erc` supply spec)

Specs: `verification/signoff/erc/{analog,digital}.supply-spec.json`. Reports: `verification/signoff/evidence/item-11-erc-{analog,digital}*.json` (the analog `r6` report is the issue-#185 run on the GDS regenerated from the resized driver, with the spec re-derived from that stream: same verdict, the same ten `erc.floating_gate`, no `erc.missing_tie` in 17 ties; the analog `r5` report is the issue-#180 run on the GDS with the predriver routed and its four wells declared: same verdict, the same ten `erc.floating_gate`, no `erc.missing_tie` in 17 ties; the analog `r4` report is the issue-#77 run with full-width pad-body bars on the regenerated GDS: same verdict, the same ten `erc.floating_gate`, no `erc.missing_tie`; the analog `r2` report is the issue-#165 re-run on the met5-completed GDS with klt `0.9.1` under `.venv-pnr` — same verdict, same ten `erc.floating_gate` findings, hash-bound to the #165 GDS; the first analog report and the earlier digital one were produced with `klayout-tools==0.8.0`, where `klt erc --check` passes; the digital `r2` report is the re-run on the issue-#98 netlist with klt `0.9.2.dev1029+g76f47afa48f1`; the cited digital `r3` report is the issue-#119 re-run on the re-closure GDS with klt `0.9.1` under `.venv-pnr`, same verdict and the same 7.3 % uncovered tap fraction).

- **Digital: met.** Serializer `VCCD` and `VSS` each resolve to one island, zero findings, `erc_coverage.skipped` empty.
  Ties: `nwell_tap` (drawn n-well, dedicated tap layer) and `p_substrate_tap` (native substrate, four asserted
  `well_boxes` strips, so it is named in `checked_by_well_assertion`; 7.3 % of drawn tap area falls outside the boxes).
  Negative control: moving that tie's `tap_boxes` away gives `erc.missing_tie` per strip. LVS `power_connectivity` is `match`; P&R `pdn: true`.
- **Analog: met.** `item-11-erc-analog-r6.json` (klt `0.9.1` under `.venv-pnr`, on the
  GDS issue #185 regenerated from the resized driver, `sha256:c65e1990…8c24`; the
  issue-#180 run on the previous stream `sha256:67fd2a4f…0bd7` is `r5`, same
  readings): the top `sky130_lvds_tx_driver_pad` has one island each for `VCCD`, `VDDIO` and `VSSIO`
  (no `erc.unconnected_net`, no `erc.supply_short`), `erc_coverage.skipped` is empty, and no tie reports `erc.missing_tie`. The spec
  is derived from the generator (`layout/README.md`, "Floating wells and pad-body ties"), and its 17 ties partition the n-well layer:
  `nwell_vccd` (1.8 V PMOS bodies: predriver, `ddr_mux`, `drv_sel_XMP_sb`; 37 boxes) and `nwell_vddio` (thick-oxide PMOS bodies on
  VDDIO; 15 boxes); one tie per DR-008 floating well, each on its own labelled rail (`xsl_{main,e0,e1a,e1b}/WELL`, 16 boxes each,
  and `…/XMPW`, 3 each); one per DR-010 predriver well (`PWE`, `PWM`, `PWN`, `PWX`, 7 boxes each, issue #180); and the pad body
  as the stock frame draws it: `pad_dnw_ring_vddio` (the n-well ring around each pad cell's
  deep n-well, tied to VDDIO), `pad_ptub_vssio` (the p-tub inside the deep n-well, `64/18`, p+ taps only: `tap ∩ psdm`, because the
  deep n-well's edge also carries the ring's n+ taps) and `substrate_vssio` (the complement of `64/20` and `64/18`, the pad pair
  included; it replaces `p_substrate_blocks`). The class and box counts are the same as before #185; the re-derivation changed
  every one of the 156 well-selector boxes (the driver's are resized or re-placed, the `ddr_mux` and predriver ones translated
  exactly +188.36 um with their blocks' new x-origin), and only the two pad-ring boxes are unchanged. The box-selected ties are named in `checked_by_well_assertion`. The class selection
  is boxes, and the n-well ties use the dedicated tap layer un-narrowed: an implant narrowing (`tap_requires`) there is graded
  `degenerate_tap_declaration` by klt 0.9.1 on this layout, because every tap in those wells is already n+.
  The tool gap that the p-tub tie exposes only through a negative control is filed as
  2AMLogic/klayout-tools#10120.
  Negative controls, measured on the issue-#77 GDS: a scratch GDS without the pad-body geometry gives four `erc.missing_tie` (`pad_dnw_ring_vddio` 2,
  `pad_ptub_vssio` 2); re-pointing a tie at another net gives `nwell_xsl_e0_WELL` 16, `nwell_xsl_main_XMPW` 3,
  `pad_dnw_ring_vddio` 2, `pad_ptub_vssio` 2, `substrate_vssio` 1.
  - **Predriver wells (issue #180).** Until #180 the predriver routed only `VCCD` and `VSSIO`, so its four DR-010 wells were left
    undeclared: with ties for them added to the spec, the pre-#180 GDS (`eccbf4b3…b010`) reports 24 `erc.missing_tie`, six of
    seven leaves per well (reproduced before the change). The block is now routed completely and each well is one island of its
    seven bodies and the well-switch terminals; `item-11-erc-analog-r5.json` and the `r6` re-run report none, and the derive script now refuses a
    floating well the generator has not routed instead of leaving it undeclared. The report's `gate_count` fell from 140 to 104
    because the routing joins the predriver's gate stubs into nets, and stays 104 on the #185 stream. The predriver's supplies and wells are also checked
    geometrically by `check-pad-well-ties.py` (`layout/README.md`, "Predriver wells").
- The ten `erc.floating_gate` findings in the analog report are the two ESD clamps' gate fingers (five per pad cell), whose
  grounded-gate connection is not drawn; they are not this item's subject.

### Item 11 spec coverage: layers in the stream without a declaration

`erc_coverage.layers_in_stream_without_declaration` is non-empty in both reports, so it is stated here (the item 11 text in the
`klayout-tools==0.9.1` checklist in force when these reports were produced, [`docs/design-evidence-tiers.md`](https://github.com/2AMLogic/klayout-tools/blob/v0.9.1/docs/design-evidence-tiers.md), requires it). Both reports have `provenance.deck: null`: no curated routing-stack deck was
used. The stackup is the hand-written one in each spec (`poly`, `li1`, `met1`-`met5`, `licon1`..`via4`), not a narrowed deck.
Layer names are from `sky130A.lyp` in the pinned PDK.

- **Digital (17):** `64/5` nwell.label, `64/16` nwell.pin, `64/59` pwell.label, `67/16` li1.pin, `68/16` met1.pin, `69/16` met2.pin,
  `72/16` met5.pin, `122/16` pwell.pin, `83/44` text.drawing, `235/4` prBoundary.boundary, `236/0` boundary, `81/4` areaid.standardc,
  `78/44` hvtp.drawing, `93/44` nsdm.drawing, `94/20` psdm.drawing, `95/20` npc.drawing, `65/20` diff.drawing.
- **Analog (9, issue #77; 13 before, when `64/18`, `64/20`, `65/44` and `94/20` were undeclared):** `65/20` diff.drawing,
  `66/13` poly.res, `70/16` met3.pin, `71/16` met4.pin, `72/16` met5.pin, `75/20` hvi.drawing, `86/20` rpm.drawing,
  `93/44` nsdm.drawing, `95/20` npc.drawing.

Why these are not supply-carrying, in the digital partition (the one graded met):

- `*.pin`, `*.label`, `text.drawing`: annotation shapes drawn over metal that is already in the stackup. They add no conductor.
  The rail names are read from the declared `label_layer`s (`67/5`, `68/5`, `69/5`, `72/5`).
- `prBoundary`, `boundary`, `areaid.standardc`: outline and marker layers.
- `hvtp`, `nsdm`, `psdm`, `npc`: implant and nitride-poly-contact masks. They set device type, not connectivity.
- `diff.drawing` (`65/20`) is the one real conductor on the list. It is not walked as a connectivity layer. Supply reaches
  it through `licon` contacts to `li1`, and the check evaluates islands at `li1` and above, where the rails are routed. A
  rail connection that exists only through diffusion would not be seen. I did not look for one, and the standard-cell rows
  take VCCD and VSS on `li1`/`met1`. The `tap.drawing` shapes (`65/44`) are declared as `tap_layer` in both digital ties.

No digital layer in the list carries routing, so the digital stackup needs no addition. This is a reading of layer purposes,
not a measurement: I did not check per layer whether it overlaps rail geometry.

For the analog partition the well and tap layers are declared since issue #77: `64/18` is `pad_ptub_vssio`'s well layer
and half of `substrate_vssio`'s complement, `64/20` the n-well ties' well layer, `65/44` every tie's `tap_layer`, and `94/20`
the p+ narrowing of `pad_ptub_vssio`. What remains is pin, resistor-marker, implant and `hvi` layers with the same purposes
as above. `diff.drawing` is treated the same way as in the digital partition.
