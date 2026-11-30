# Dynamic-gmin reproducer (issue #176)

Minimal, self-contained evidence for the "Dynamic gmin stepping failed"
diagnosis in the 2026-11-21 RECORD.md addendum. Three decks, one circuit
(Sweep B, `tt`/-40 °C, the isolation netlist at `45ebd2d3`), one variable:
the `.meas` set.

| Deck | `.meas` set | Result |
|---|---|---|
| `deck-sweepb-tt-m40-full.cir` | all 96 (as `klt sim` generates) | `Warning: Dynamic gmin stepping failed`, recovered by true gmin stepping, all measurements produced |
| `deck-sweepb-tt-m40-pari.cir` | exactly one: `.meas dc idiff_max MAX par('(i(vamp) - i(vamn)) / 2')` | same warning — the minimal trigger |
| `deck-sweepb-tt-m40-nomeas.cir` | none | no stepping attempted, clean solve |

Logs from the committed decks (same ngspice build as the addendum's
provenance table) are the accompanying `*.cir.log.txt` files.

## Run

From a scratch directory (the deck must be run with `wnflag=1` in force,
which the graded runs set through `klt`'s `.spiceinit` mechanism):

```sh
mkdir -p /tmp/gmin-repro && cd /tmp/gmin-repro
echo "set wnflag=1" > .spiceinit
ngspice -b <repo>/sim/unpowered-pad/repro-gmin/deck-sweepb-tt-m40-full.cir
grep -c "Dynamic gmin stepping failed" ngspice.log   # or redirect stdout
```

The `.lib` line pins the PDK install this repo uses (`/home/ubuntu/.ciel`,
see RECORD.md "Pinning the PDK root"); adjust it if your sky130A lives
elsewhere. Everything else resolves relative to the deck (`../tb_sweep_b.spice`
and, through it, `../../../design/lvds_tx_analog.spice`), so the decks run
from a clean checkout at `45ebd2d3` or later.

## Circuit-level probe (not committed as a deck)

The node-side half of the diagnosis: with the full `.meas` set restored,
insert a 1 GOhm anchor on the two floating predriver wells — inside the
`predriver` subckt of a throwaway copy of
`design/lvds_tx_analog.spice`, directly before its `.ends`:

```spice
RPWM PWM VSSIO 1e9
RPWE PWE VSSIO 1e9
```

and point the deck's `.include` at a `tb_sweep_b.spice` copy whose
`../../design` resolves to that copy. The warning disappears (Sweep B
`tt`/-40 °C and ramp `tt`/125 °C go clean; Sweep A `tt`/-40 °C drops from
four cold-start failures to one). This is a diagnostic probe only — no
bleeder was landed; the design disposition belongs to #167.

## Sweep A `tt`/-40 °C — the ladder's lower rungs and the branch jump (issue #201)

The three decks above are all Sweep B, so their logs stop at
`True gmin stepping completed` and print no well node. The two Sweep A
figures the 2026-11-21 addendum cites — the lower rungs of its ladder quote
and the `VPSRC` 0.30 → 0.31 V branch jump — came from a single-corner probe
that was never committed. These two decks are that probe, committed
(issue #201). Same circuit as the graded Sweep A `tt`/-40 °C unit
(`tb_sweep_a` `f6c6e439…`, `tb_unpowered` `5a5923ef…`, design `1885eec5…`),
built from the deck `klt sim` generated for that unit with one line added
to the control block, `print xtb.xpre.pwm xtb.xpre.pwe xtb.xpre.gim`, and
`.include` made relative. The `print` is inert on the solve: with and
without it the ladder output and all 96 measurements are identical, and the
full deck's 96 values equal the `tt`/-40 °C unit of
`results/issue-176/summary-sweep-a.json` to the printed digits.

| Deck | `.meas` set | Result |
|---|---|---|
| `deck-sweepa-tt-m40-full.cir` | all 96 (as `klt sim` generates) | `Warning: Dynamic gmin stepping failed` four times, each falling through `True gmin stepping failed` and `source stepping failed` to `Transient op finished successfully` — the lower rungs of the RECORD's ladder quote, and the base row's four failures in its shunt-probe table. Its well trace folds at `VPSRC` 0.06 → 0.07 V (`v(pwm)` 7.59e-3 → 3.84e-4 V). |
| `deck-sweepa-tt-m40-pari.cir` | exactly one: `.meas dc idiff_max MAX par('(i(vamp) - i(vamn)) / 2')` — the minimal trigger above | the fold lands at `VPSRC` 0.30 → 0.31 V: `v(pwm)` 4.575e-2 → 2.268e-3, `v(pwe)` 5.885e-2 → 1.344e-3, `v(gim)` 2.201e-2 → 4.473e-4 V — the RECORD's "Branch jumping" figures to three digits. The solver restarts the operating point at 0.30 V (dynamic gmin failed, true gmin completed) and the next point lands on the other solution. |

Where the fold lands depends on the deck form; that it lands does not. By
0.31 V both decks sit on the same solution, within 0.05 % on all three nodes
(full deck at 0.31 V: 2.268e-3 / 1.345e-3 / 4.472e-4 V).

Run as above — same scratch directory and `.spiceinit`, deck path swapped.
In the logs the `print` table is indexed by sweep point: `dc VPSRC 0 2.4 0.01`
makes index *k* ↔ `VPSRC` = 0.01·*k* V, which the `v-sweep` column repeats;
index 30 and 31 are the quoted pair. Logs are from the ngspice build of the
addendum's provenance table (banner creation date 2026-11-13 23:19:32 UTC).
A control re-run of `deck-sweepb-tt-m40-full.cir` on the same host reproduced
the committed log's ladder and all 96 measurements byte-for-byte; only the
positions of ngspice's `Reference value` trace differ.
