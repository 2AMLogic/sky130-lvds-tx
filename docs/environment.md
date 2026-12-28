# Environment

One command provisions the pinned verification environment from a fresh
clone:

```
./scripts/setup-env.sh [--pdk-root=/path]    # PDK_ROOT defaults to ~/.ciel
source .venv/bin/activate                    # pinned klt and Yosys lead $PATH
```

It creates **two** repo-local venvs, `.venv/` and `.venv-pnr/` (see
"Two venvs" below), installs the pinned `klt` into both, installs the
pinned Yosys into `.venv`, installs the pinned sky130A PDK with
`sky130_fd_pr`, `sky130_fd_io` and `sky130_fd_sc_hd`, and exits non-zero if
the installed tree's `SOURCES` does not name the pinned open_pdks revision
or one of the three libraries is absent. Negative control:
`SETUP_ENV_EXPECTED_OPEN_PDKS_REV=000… ./scripts/setup-env.sh` exits 1.

The script is vendored from `2AMLogic/sky130-modexp@18f4d8f`; see
`reuse.lock.json` and `spec/decisions/0002-vendored-setup-env-edits.md`.
`iverilog` and `openroad` are host tools: the script reports them if missing
and does not install them.

## Cold-start check

Item 9's third-party cold start (digital serializer bench with negative control, then the
analog smoke through `klt sim`; needs `uv`, `iverilog` and the PDK above):

```
sh verification/signoff/cold-start.sh
```

Inventory: `verification/signoff/item-9-inventory.json`.

## Pinned versions

| Constant | Value |
|---|---|
| `KLT_VERSION` | `0.10.0` (both venvs) |
| `KLAYOUT_VERSION` | `0.28.17.post1` (`.venv`, attest/CI) |
| `PNR_KLAYOUT_VERSION` | `0.30.13` (`.venv-pnr`, P&R) |
| `CIEL_VERSION` | `2.6.1` |
| `CIEL_SKY130_VERSION` | `f6eeac7dad085ffcc829ccfd721f7b4ce39edcf7` |
| `CIEL_LIBRARIES` | `sky130_fd_pr sky130_fd_io sky130_fd_sc_hd` |
| `YOWASP_YOSYS_VERSION` | `0.68.0.0.post1208` |
| `YOWASP_YOSYS_WASM_SHA256` | `e37a7e65e3fa4efbbd64a9c1b0e906be16cdc6c4d5273109d17537f78449f38c` |

## Two venvs

`scripts/setup-env.sh` provisions two venvs
(`spec/decisions/0005-split-pnr-venv-pin.md`):

- **`.venv`** — the attest/CI pair: `klayout==0.28.17.post1` first, then
  `klayout-tools==0.10.0` with `--no-deps` (deliberately violating klt's own
  `klayout>=0.30` floor, issue #104), with klt's two other runtime
  dependencies (`jsonschema>=4.0`, `pyyaml>=6`) installed explicitly —
  without pyyaml klt 0.10.x exits 1 at start-up — plus the pinned Yosys.
  Use it for `klt signoff --attest`, evidence regeneration and CI parity.
- **`.venv-pnr`** — the place-and-route pair: `klayout==0.30.13` (pinned
  exactly, `PNR_KLAYOUT_VERSION`) with `klayout-tools==0.10.0` installed
  normally (no `--no-deps`), so klt's `klayout>=0.30` floor is satisfied.
  Use it for `klt place-and-route` **and for the DRC/LVS/ERC gates run on
  its outputs** (`klt drc`, `klt lvs`, `klt erc`). Until klt 0.10.0 it was
  the only provisioned environment in which P&R ran at all
  (`Layout.read_bytes` is 0.30.x-only; upstream
  `2AMLogic/klayout-tools#5768`); at 0.10.0 the std-cell GDS merge no
  longer needs the 0.30 module, but the split stays until
  `spec/decisions/0005-split-pnr-venv-pin.md` is revisited on its own, and
  it is the module every committed digital DRC/LVS/ERC envelope was produced
  under (those envelopes record `klayout_version_mismatch: true` against the
  attest pin). The attest venv is not able to run P&R itself.
  `klt sta` on P&R outputs also runs under `.venv-pnr` in practice.

```
source .venv-pnr/bin/activate
klt place-and-route flow/serializer/pnr.request.json --format json
```

`verification/signoff/check-serializer-pnr.sh` invokes bare `klt` from
`$PATH` — no venv path is hardcoded into the gate — so activating
`.venv-pnr` is what selects the P&R toolchain for it. The PDK is consumed
through `PDK_ROOT`, which is venv-independent.

**Reversal condition**: the split collapses to one venv when
`2AMLogic/klayout-tools#5768` lands — met at klt 0.10.0, where the P&R GDS
merge runs under either module; collapsing it is a separate decision.

## Notes

- The venv's `klt` is `0.10.0` (PyPI, wheel sha256
  `7318120b43cbb86075d43ce064bf6aac7be2610bc732004a91fd20a62e0d9393`),
  installed `--no-deps` so the venv can carry `klayout==0.28.17.post1` next
  to it: klt declares `klayout>=0.30`, but the older module is what
  serialises the committed driver-pad GDS to its attested bytes (a 0.30.x
  module re-encodes two TEXT `MAG` records in the stock pad-frame cell;
  issue #104). klt's envelope output does not depend on the module version.
  `KLT_SIM_BACKEND` is read from 0.7.0 on, so this client honours the host's
  batch default; the item-9 cold start passed at the pin with its `klt sim`
  leg on the batch fleet from this client (the same request run standalone
  was job `klt-sim-990d179c90eb`, runner klt `0.10.0`,
  `runner_compatibility: match`; #181).
- **The committed driver-pad GDS reproduces under klt 0.9.1, not 0.10.0.**
  `klt gen` at 0.10.0 draws the device cells differently: a fresh
  `layout/gen_driver_pad.py` run differs in 251 of the GDS's 365 cells (145
  of them at another size; top cell 852.26 x 630.74 um against the committed
  850.52 x 584.5 um), so `verification/signoff/check-driver-pad-gds.sh` exits
  1 at this pin (`local_only`, not run in CI). The GDS and the item 3, 4 and
  11 analog evidence bound to its hash stay as produced under 0.9.1 (#185)
  until the GDS is regenerated at this pin and those items are re-closed
  together (`layout/README.md`).
- A batch worker's image carries its own sky130A (`open_pdks c6d73a35…`,
  not this pin). A `klt sim` request that must run on the pinned models sets
  `options.stage_model_inputs: true` so the pinned library ships with the job.
