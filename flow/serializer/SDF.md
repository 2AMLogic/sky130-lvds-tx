# Serializer post-route SDF — per-corner generation and the item-7 annotated run

Evidence record for T1 item 5's `sta` companion and the item 7 (digital)
attempt: two post-route SDFs written from the **committed** routed artifacts,
and the outcome of the SDF-annotated functional run against them. Request:
`sdf.request.json`; committed response: `sdf.response.json`.

## Method

- `klt sta`, `def` mode, `sdf: true`, on `serializer_routed.def` with
  `serializer_routed.spef` — one IEEE-1497 SDF per analyzed corner
  (`write_sdf -divider . -include_typ`, immediately after `read_spef`).
  This writes from the same DEF + SPEF as `sta.response.json`; **nothing was
  re-placed or re-routed** (`klt place-and-route`'s `post_route_sdf` was not
  used), so the routed bytes items 2, 3, 4 and 11 digital bind to are
  untouched. SPEF annotation at both corners: 93/93 design nets, 0 reader
  warnings (`annotation_complete: true`; `sdf.response.json` also records
  `unannotated_driver_count` 1 and `floating_driver_count` 1 (`clkload0/Y`),
  and `partially_unannotated_driver_count` 2 (`_116_/Q`, `_117_/Q`; `dout[0]`,
  `dout[1]`)).
- klt `0.9.1` (`.venv-pnr`, klayout `0.30.13` — the STA pin,
  `spec/decisions/0005-split-pnr-venv-pin.md`), OpenROAD `26Q3-1510-g6cb3f2b704`,
  PDK open_pdks `f6eeac7dad085ffcc829ccfd721f7b4ce39edcf7` (provenance in
  `sdf.response.json`).
- Committed SDF copies: `serializer_routed.ss_n40C_1v76.sdf`,
  `serializer_routed.ff_n40C_1v95.sdf` — byte-identical to the run's
  `.klt/sta/` outputs. Each corner's `sdf.content_hash` in `sdf.response.json`
  verifies the committed copy. OpenSTA writes the generation time into the
  `DATE` header, so a later run produces a different file hash. When comparing
  timing data across runs, exclude the `DATE` line from the diff.

### Generation input checks

The signoff check compares the routed DEF with the input hash in
`sdf.response.json`. klt 0.9.1 records only the SPEF path, so `sdf.sha256`
pins the response and the SPEF together. The SPEF digest matches the original
extraction recorded in `PNR.md`. Refresh this pair when regenerating the SDFs
from the routed inputs. From `flow/serializer`, run
`sha256sum sdf.response.json serializer_routed.spef > sdf.sha256`.

## Corner selection

The spec's core supply is 1.8 V ± 10 % = 1.62–1.98 V (row C5,
`spec/target-spec.md`; the S3 STA table's 16 corners span well below that
floor). Filtering the committed 16-corner STA table (`STA.md`) to libraries
inside that literal window, the setup extremes are:

| Corner | Setup WNS (ns) | Role |
|---|---|---|
| `ss_n40C_1v76` | +0.488 | slowest (binding) in-window corner |
| `ff_n40C_1v95` | +1.292 | fastest in-window corner |

`ss_100C_1v60` (1.60 V) is below the window floor — `STA.md` calls the 1.60 V
library a slow boundary proxy; it is not exercised here. The Liberty corner
name identifies each SDF; the SDF triplet selection (`corner: "max"` on the
`ss` file, `"min"` on the `ff` file) is recorded in the probe below.

## The first SDF-annotated run at 0.9.1: passed, but was not committable

The same cocotb suite (`verification/serializer/test_serializer.py`) ran
SDF-annotated against `serializer_routed.v` with the pinned PDK's
`sky130_fd_sc_hd` verilog models (`primitives.v` + `sky130_fd_sc_hd.v`) at
both corners — `ss_n40C_1v76` at `corner: "max"`, `ff_n40C_1v95` at
`corner: "min"`, seed 21, under klt `0.9.1` + Icarus 13.0:

- **4/4 tests passed at both corners**, `environment.sdf.annotated: true`,
  `partial: true` — the dropped classes are disclosed Icarus limitations,
  not silent losses: `timingcheck` (20; Icarus implements SDF
  delay annotation but not TIMINGCHECK), `zero_delay_alias_port_interconnect`
  (2) and `zero_delay_bus_port_source_interconnect` (8; both zero-delay
  entries, timing-neutral by construction).
- **The 2AMLogic/klayout-tools#5002 `vvp` abort does not reproduce** on this
  design (93 design nets as measured here; the SDF fixes #5296, #5705 and #6075 are in 0.9.1). No
  simulator abort, no refused SDF construct.

Those reports were **not committed**, because the release they ran under
(0.9.1) could not publish them portably:

1. `environment.sdf.file` in a 0.9.1 report is an **absolute host path**
   (2AMLogic/klayout-tools#5784, open) — the sole host-specific field in an
   otherwise repo-relative report.
2. A committed request cannot resolve the std-cell simulation models
   portably: `klt functional-verification`'s `pdk` block
   (2AMLogic/klayout-tools#6434) landed **after** 0.9.1, so the cell models
   would have to be named in `sources` by host-specific PDK paths.

Per #169 these are not papered over (no host paths in committed evidence, no
hand-written `$sdf_annotate` loader, no SDF stripping). The committed SDFs
and the STA request are available for the next item-7 run. The pin bump to a
release carrying #6434 and the #5784 fix is
[#181](https://github.com/2AMLogic/sky130-lvds-tx/issues/181), landed at
0.10.0 (below).

## Pin candidate 0.10.0: both portability gaps closed (probed 2026-12-05, pinned 2026-12-28)

The first PyPI release carrying both capabilities is `klayout-tools==0.10.0`
(wheel `klayout_tools-0.10.0-py3-none-any.whl`, sha256
`7318120b43cbb86075d43ce064bf6aac7be2610bc732004a91fd20a62e0d9393`; the
hashed `environment.sdf.file` envelope is 2AMLogic/klayout-tools#5784, PR
#5999, and the `pdk` block is 2AMLogic/klayout-tools#6434). It was probed
before pinning, as #181 requires.

**Probe.** Two clones of `5bbf8c4`, at
`/tmp/probe-181/ck/a/deep/nested/sky130-lvds-tx` and `/tmp/p181-b`, each
carrying the same two request files
(`verification/serializer/gate-ss_n40C_1v76.request.json` and
`gate-ff_n40C_1v95.request.json`, byte-identical in both). The `ss` request,
relative to that directory:

```json
{
  "schema": "klt.functional_verification.request/1",
  "engine": "icarus",
  "sources": ["../../flow/serializer/serializer_routed.v"],
  "hdl_toplevel": "serializer",
  "testbench": {"module": "test_serializer", "search_path": "."},
  "pdk": {"variant": "sky130A", "cell_library": "sky130_fd_sc_hd"},
  "options": {
    "timescale": ["1ns", "1ps"],
    "random_seed": 21,
    "build_args": ["-g2005"],
    "sdf": {
      "file": "../../flow/serializer/serializer_routed.ss_n40C_1v76.sdf",
      "corner": "max"
    }
  }
}
```

The `ff` request differs only in `options.sdf`: file
`../../flow/serializer/serializer_routed.ff_n40C_1v95.sdf`, `corner: "min"`.
Environment: a venv holding step 2's packages of `scripts/setup-env.sh` at
the candidate pin (klt 0.10.0 installed `--no-deps` on
`klayout==0.28.17.post1`, with `jsonschema`, `pyyaml` and cocotb 2.1.0;
CPython 3.12.3; Icarus 13.0), PDK sky130A at open_pdks
`f6eeac7dad085ffcc829ccfd721f7b4ce39edcf7`. Command, once per corner from
each clone's root:

```console
klt functional-verification verification/serializer/gate-ss_n40C_1v76.request.json \
    --pdk-root <root> --format json -o verification/serializer/.klt/gate-ss_n40C_1v76
```

`<root>` is the installed sky130A: `$HOME/.ciel` in the first clone and a
second path to the same install in the second, so the two runs differ in
checkout path, checkout depth and PDK root path.

| Run | Exit | Tests | `annotated` | `partial` | `environment.sdf.file` (`scope: repo`) |
|---|---|---|---|---|---|
| clone 1, `ss_n40C_1v76`, `max` | 0 | 4/4 pass | `true` | `true` | `flow/serializer/serializer_routed.ss_n40C_1v76.sdf`, sha256 `de1cdf64…eb1d` |
| clone 1, `ff_n40C_1v95`, `min` | 0 | 4/4 pass | `true` | `true` | `flow/serializer/serializer_routed.ff_n40C_1v95.sdf`, sha256 `793efb7f…46d2` |
| clone 2, `ss_n40C_1v76`, `max` | 0 | 4/4 pass | `true` | `true` | same as clone 1 |
| clone 2, `ff_n40C_1v95`, `min` | 0 | 4/4 pass | `true` | `true` | same as clone 1 |

- The reports were read as emitted. Each `environment.sdf.file` names the
  committed SDF by repository path, and its `sha256` equals that file's (the
  per-corner `sdf.content_hash` in `sdf.response.json`). No raw report
  contains the clone's path or the PDK root.
- `environment.sources` carries the models as two `scope: external` entries
  whose digests are the installed `primitives.v` and `sky130_fd_sc_hd.v`, then
  `flow/serializer/serializer_routed.v` (`0ee679da…`, the committed netlist).
- Dropped classes, identical in the four reports: `timingcheck` 20,
  `zero_delay_alias_port_interconnect` 2,
  `zero_delay_bus_port_source_interconnect` 8 and
  `zero_delay_internal_bus_net_interconnect` 24 (a fourth class, absent from
  the 0.9.1 record above). `entries: all`; SDF `timescale` and HDL `time_unit`
  are both 1 ns.
- Two things a re-run should know. The probe host carries a second sky130A
  install, so discovery without a pinned root refuses `pdk_ambiguous_install`
  (exit 1); `PDK_ROOT` alone does not pin it, `--pdk-root` or
  `request.pdk.root` does. And `provenance.input.content_hash` differs
  between the clones for identical inputs (`97ac8159…` and `a9b78132…`):
  `--check` of one clone's report from the other reports `drifted` on that
  field alone, because the combined digest concatenates per-file digests in
  absolute-path order (2AMLogic/klayout-tools#9036).

**The pin is now 0.10.0.** The bump was held from 2026-12-05 because, at
0.10.0, the item-9 cold start could not pass on the batch fleet: its `klt sim`
leg was refused by the fleet runner, which then ran klt 0.9.0 and accepted
only 0.9.x clients (`batch_job_failed`, job exit 87), while the same request
passed from a 0.9.1 client (job `klt-sim-15a3b606e701`). The hold lifted with
2AMLogic/2am#9238: on 2026-12-28 the runner reports klt `0.10.0` and
`runner_compatibility: "match"` for a 0.10.0 client. The leg passed as job
`klt-sim-990d179c90eb` (three corners, exit 0), and `klt signoff --attest 9
--update-tool-pin` re-attested the inventory at the new pin as
`item-9-testbenches-r30.json` (cold start exit 0, no `--skip-local-only`, no
`runner_version_check` relaxation). The pins moved together
(`scripts/setup-env.sh`, `signoff.yml`, the item 9 inventory); `pyyaml>=6`
is now installed beside the `--no-deps` klt, which exits 1 at start-up
without it (`docs/environment.md`). The committed reports are described below (#169).

## Committed annotated reports (#169, klt 0.10.0)

Run from the repository root at the pin (klt `0.10.0`, cocotb `2.0.1`, Icarus
`13.0`, PDK sky130A at open_pdks
`f6eeac7dad085ffcc829ccfd721f7b4ce39edcf7`), once per request in
`verification/serializer/`. The requests pass SHA-256 digests of
`sdf_serializer_bench.py` and `test_serializer.py` into cocotb through
`env`. The loader verifies both digests in the simulator and executes the
same suite bytes it hashed. klt records the values in each raw report's
`environment.env`.

When either Python file changes, use `sha256sum` to update
`SERIALIZER_LOADER_SHA256` and `SERIALIZER_SUITE_SHA256` in the four
requests, then rerun each leg. Keep the reports as emitted.

```console
klt functional-verification verification/serializer/<name>.request.json \
    --pdk-root <root> --format json \
    -o verification/serializer/.klt/<name> \
    > verification/serializer/<name>.report.json
```

Refresh the report byte pins after all four legs return their expected results.

```console
(cd verification/serializer && sha256sum gate-*.report.json > gate-reports.sha256)
```

| Report (`<name>`) | Netlist | SDF triplet | Exit | Result | `annotated` |
|---|---|---|---|---|---|
| `gate-ss_n40C_1v76` | routed | `max` | 0 | 4/4 pass | `true` (`partial`) |
| `gate-ff_n40C_1v95` | routed | `min` | 0 | 4/4 pass | `true` (`partial`) |
| `gate-negative-control-ss_n40C_1v76` | routed, fault injected | `max` | 3 | 2 pass, 2 fail | `true` (`partial`) |
| `gate-negative-control-ff_n40C_1v95` | routed, fault injected | `min` | 3 | 2 pass, 2 fail | `true` (`partial`) |

Each report drops the four classes listed for the probe above
(`timingcheck` 19, `zero_delay_alias_port_interconnect` 2,
`zero_delay_bus_port_source_interconnect` 8,
`zero_delay_internal_bus_net_interconnect` 24).
`verification/signoff/check-sdf-reports.py` (run by the CI `signoff` job)
re-hashes each report, its request, its netlist and its SDF. For each report
it also compares the recorded loader and suite digests with the current
Python files and the request. This detects a stale corner even if another
corner has been regenerated and the report byte pins have been refreshed.
Each report's SDF digest must equal its corner's
`sdf.content_hash` in `sdf.response.json`, at the triplet in the table above.
At both corners the checker requires all four named tests to pass on the
routed netlist. On the control it requires assertion failures in walking-ones
and back-to-back, with word-clock and reset passing. It checks the individual
results and summary counts, including zero skips.
Each report must name the netlist it ran (the routed netlist, or the faulted
copy for a control) as its one repository source, beside the two cell models at
their pinned digests. It must record `annotated: true` with `entries: all` and
exactly the four dropped classes above; the three zero-delay counts are exact
and `timingcheck` may be 19 or 20. The two passing reports are cited under
`7.digital`.

## Negative control

**RTL.** `rtl.report.json` passes 4/4; `negative-control.report.json` fails
3/4 (word-clock, walking-ones and back-to-back fail, reset passes).

**Annotated, gate level.**
`negative_control/serializer_routed_broken.v` is `serializer_routed.v` with
one injected fault: the two output aliases are exchanged
(`assign dout[0] = sr[1];`, `assign dout[1] = sr[0];`), so each pair of bits
leaves in the wrong order. No cell, instance or internal net changes, so the
committed SDFs apply unedited and nothing is re-synthesized or re-routed. At
both corners `test_bit_order_walking_ones` and
`test_no_dropped_or_repeated_bit_back_to_back` fail on their word-stream
assertions (walking ones arrive as `0x2, 0x1, 0x8, 0x4, ...`); word-clock and
reset pass, as expected for a fault on the data outputs only.

What this control does not show:

- It establishes that the annotated run checks the data stream of the netlist
  it is given. It does not inject a **timing** fault, so it says nothing about
  whether a delay violation would be caught, and it does not exercise the
  word-clock or reset tests.
- An interleaved cocotb log line can split one of the 20 timing-check
  warnings. klt 0.10.0 then reports 19 dropped entries
  (2AMLogic/klayout-tools#10257, 2AMLogic/klayout-tools#11810).
- A first attempt changed `_072_` from `nor2_1` to `nand2_1` (a counter
  fault). klt refused both runs (exit 1): the SDF's `CELLTYPE` no longer
  matched the instance, so annotation did not fully apply and no test verdict
  was produced. That is not a detection and no report is committed for it.

## Not covered

- Timing checks: every SDF TIMINGCHECK section is dropped by Icarus (see
  above); the annotated run proves functional behaviour under back-annotated
  *delays*, not $setup/$hold against the characterised limits.
- The three unconstrained output endpoints of `STA.md`'s completeness note
  (`dout[0]`, `dout[1]`, `word_clk`) are carried by the same DEF + Liberty —
  unchanged here.
- The standard-cell model files are outside the repository; CI records their
  digests but cannot re-hash them.
- Out of scope: re-routing, spec S3 ratification, a toolchain pin change.
