# Serializer STA — spec S3 (post-route, all `sky130_fd_sc_hd` Liberty corners)

Evidence record for spec row S3: setup slack >= 0 with 10 % clock uncertainty at
every Liberty corner, 500 MHz (2.0 ns) clock. Request: `sta.request.json`;
committed response: `sta.response.json`.

## Method

- `klt sta`, `def` mode, on `serializer_routed.def` with `serializer_routed.spef`
  (91/91 design nets annotated at every corner), clock `clk` at 2.0 ns, ideal clock.
- **Uncertainty applied with `constraints.clock_uncertainty_ns: {"setup_ns": 0.2}`**
  (10 % of 2.0 ns), reported in the response as `clock_uncertainty.applied: true`.
  No period substitution was used; hold is timed with no uncertainty.
- **klt version: `0.9.1`** (`.venv-pnr`, the P&R venv pin, with `klayout==0.30.13`;
  `spec/decisions/0005-split-pnr-venv-pin.md`). The repo pin in
  `signoff.yml` is `0.8.0`, which predates `clock_uncertainty_ns`
  (klayout-tools#4240); the pin was **not** changed. The previous revision of
  this record ran on a host dev build (`0.9.2.dev1029+g76f47afa48f1`).
  OpenROAD `26Q3-1510-g6cb3f2b704`,
  PDK open_pdks `f6eeac7dad085ffcc829ccfd721f7b4ce39edcf7` (resolved from
  `PDK_ROOT=/home/ubuntu/.ciel`; provenance in `sta.response.json`).
- Corners: the 16 `sky130_fd_sc_hd` Liberty files in the pinned PDK, excluding the two
  `*_ccsnoise` variants (same corner, different noise model). Check: `sta.request.json`.
- Sanity: `tt_025C_1v80` shows +0.986 ns here; `PNR.md`'s P&R-corner figure is
  +0.794 ns at the 1.6 ns implementation clock (no uncertainty). Converting that
  figure to the 2.0 ns period and subtracting the 0.2 ns uncertainty accounts for
  the difference to within 10 ps (the remainder is the P&R-internal estimate's
  parasitics versus this record's SPEF annotation).
- The geometry behind this record changed twice: the #98 RTL restructure and
  repair-aimed P&R (previous revision), and the #119 re-route from the
  regenerated netlist (this revision — a different physical implementation of
  the same logic; see `PNR.md`). The STA method itself is unchanged.

## Per-corner results

| Corner | Setup WNS (ns) | Setup TNS (ns) | Setup viol. | Hold WNS (ns) | `constraint_completeness` (unconstrained) | Worst setup path | Setup |
|---|---|---|---|---|---|---|---|
| `ff_100C_1v65` | +1.141 | 0.00 | 0 | +0.346 | incomplete (3) | `_112_/Q` → `_125_/D` | pass |
| `ff_100C_1v95` | +1.282 | 0.00 | 0 | +0.275 | incomplete (3) | `_112_/Q` → `_125_/D` | pass |
| `ff_n40C_1v56` | +1.003 | 0.00 | 0 | +0.421 | incomplete (3) | `_112_/Q` → `_125_/D` | pass |
| `ff_n40C_1v65` | +1.102 | 0.00 | 0 | +0.372 | incomplete (3) | `_112_/Q` → `_125_/D` | pass |
| `ff_n40C_1v76` | +1.189 | 0.00 | 0 | +0.328 | incomplete (3) | `_112_/Q` → `_125_/D` | pass |
| `ff_n40C_1v95` | +1.292 | 0.00 | 0 | +0.275 | incomplete (3) | `_112_/Q` → `_125_/D` | pass |
| `ss_100C_1v40` | -0.586 | -8.13 | 20 | +1.182 | incomplete (3) | `_131_/Q` → `_131_/D` | FAIL |
| `ss_100C_1v60` | +0.173 | 0.00 | 0 | +0.845 | incomplete (3) | `_131_/Q` → `_131_/D` | pass |
| `ss_n40C_1v28` | -4.055 | -74.16 | 20 | +2.297 | incomplete (3) | `_112_/Q` → `_124_/D` | FAIL |
| `ss_n40C_1v35` | -2.246 | -40.29 | 20 | +1.706 | incomplete (3) | `_112_/Q` → `_124_/D` | FAIL |
| `ss_n40C_1v40` | -1.488 | -25.92 | 20 | +1.433 | incomplete (3) | `_112_/Q` → `_124_/D` | FAIL |
| `ss_n40C_1v44` | -1.011 | -17.08 | 20 | +1.273 | incomplete (3) | `_112_/Q` → `_124_/D` | FAIL |
| `ss_n40C_1v60` | +0.035 | 0.00 | 0 | +0.862 | incomplete (3) | `_112_/Q` → `_124_/D` | pass |
| `ss_n40C_1v76` | +0.488 | 0.00 | 0 | +0.661 | incomplete (3) | `_112_/Q` → `_125_/D` | pass |
| `tt_025C_1v80` | +0.986 | 0.00 | 0 | +0.435 | incomplete (3) | `_112_/Q` → `_125_/D` | pass |
| `tt_100C_1v80` | +0.986 | 0.00 | 0 | +0.433 | incomplete (3) | `_112_/Q` → `_125_/D` | pass |

Hold is met (positive, no violations) at every corner; the tightest margin is
+0.275 ns at `ff_n40C_1v95`, the corner the previous revision of this record
already flagged as the hold-critical one.

## Constraint completeness

`constraint_completeness.status` is `incomplete` at every corner, for the same three
unconstrained endpoints: `dout[0]`, `dout[1]`, `word_clk`. These are output ports with
no output delay constraint; unclocked registers: 0. The clock-to-register paths are
fully timed, but output-port timing is not covered by this record.

## Verdict for S3: NOT MET — but met at every corner inside the spec's supply range

Setup now passes with 10 % uncertainty at every `tt_*` and `ff_*` corner **and at the
three `ss` corners inside the spec's core-supply window**; it still fails at the five
slowest `ss` libraries. The row says "every Liberty corner", so the verdict stays
NOT MET until that wording is revisited — which is a ratification question (out of
scope here, see `spec/target-spec.md`); the spec row itself is unchanged.

- **Spec-grid reference corner `ss_100C_1v60`** (RECORD.md's S3 reference): WNS
  **+0.173 ns**, 0 violating endpoints (was −0.569 ns / 17 endpoints at the
  pre-#98 implementation; +0.192 ns at the previous, pre-#119 one).
- **`ss_n40C_1v60`** (the binding in-spec corner, 1.62 V supply floor): WNS
  **+0.035 ns**, 0 violating endpoints (was −0.876 ns / 18 endpoints at the
  pre-#98 implementation; +0.093 ns at the previous, pre-#119 one).
- **`ss_n40C_1v76`**: WNS **+0.488 ns**, 0 violating endpoints (was −0.147 ns).
- **Still failing: the 1.28–1.44 V `ss` libraries** (`ss_n40C_1v28/1v35/1v40/1v44`,
  `ss_100C_1v40`), worst **`ss_n40C_1v28` at −4.055 ns**. These sit well below the
  spec's 1.8 V ±10 % core supply (1.62 V floor, `spec/target-spec.md`); they are
  reported because the row says "every Liberty corner". Whether the row should
  cover libraries below the supply floor is left to ratification.
- What moved the paths: the `cnt` → decode → register-input critical path of the
  previous netlist (`_100_/Q` → `_086_/D`) is gone — the load/capture enables are
  held in flops (RTL change, `RECORD.md`) and P&R repair ran against the slow
  corner at a tightened implementation clock (`PNR.md`). The remaining worst
  paths are the counter's self-increment loop (`_131_/Q` → `_131_/D`) and the
  registered `capture` enable into the shift-register load muxes (`_112_/Q` →
  `_125_/D`, `_124_/D` after the #119 re-route renamed the load-mux instances),
  both with positive slack at the in-spec corners above.

This is a finding, not a spec change. The spec row and clock are unchanged; the
1.28–1.44 V libraries fail by construction of the ratified "every Liberty corner"
wording, and that wording is a ratification question, tracked separately.

## Output-port constraints (proposed, NOT applied)

The DDR mux's input timing is measured in `sim/ddr-mux-timing/RECORD.md`
(#336). The mux has no latch: `Q` follows `D0` for the whole `CLK`-high phase
and `D1` for the whole `CLK`-low phase, so a data pin must be stable from the
edge that selects it to the edge that releases it. The bounds below are the
binding values over all 45 G75 points at the 2 ps step, relative to the mux
`CLK` edges (50 % crossings), and assume the mux `CLK` is the serializer `clk`
with bit 0 on the rising edge. The 4 ps half of the step-halving check ran at
two of the points, so they are provisional until that grid runs.

| Port | `clk` edge | Physical bound at the port | Proposed constraint |
|---|---|---|---|
| `dout[0]` | rise (selects it) | latest arrival: at the edge (the limit runs from 0 to 20 ps after the edge, binding at `ff`/−40 °C/1.8 V) | `set_output_delay -max 0.000 -clock clk [get_ports dout[0]]` |
| `dout[0]` | fall (releases it) | earliest change: no earlier than the edge (the limit runs from 30 ps before the edge to 0, binding at `tt`/125 °C/1.98 V) | `set_output_delay -min 0.000 -clock clk -clock_fall [get_ports dout[0]]` |
| `dout[1]` | fall (selects it) | latest arrival: 30 ps before the edge (the limit runs from −30 to +20 ps, binding at `ff`/125 °C/1.62 V) | `set_output_delay -max 0.030 -clock clk -clock_fall [get_ports dout[1]]` |
| `dout[1]` | rise (releases it) | earliest change: 10 ps after the edge (the limit runs from −10 to +10 ps, binding at `ff`/−40 °C/1.98 V) | `set_output_delay -min -0.010 -clock clk [get_ports dout[1]]` |

In these commands `-clock_fall` selects the falling clock edge, and `-rise`
or `-fall` would select the *data* transition on the port, so neither is
given: both data polarities are meant, and the limits are the same for both
at the measured points to the 10 ps grid. The launch edge is the `clk` rising
edge, so the `dout[0]` `-max` check is a same-edge (zero-cycle) check and the
two `-clock_fall` checks are half-cycle checks. OpenSTA's defaults take the
next like edge for setup and the previous like edge for hold, so applying
these needs the edge relationships stated explicitly (a phase-shifted virtual
capture clock or multicycle exceptions). That is the implementer's step; the
physical bounds above are the requirement.

These cover the main mux alone. In the top level each bit also feeds the
previous-bit tap, selected in the other phase, and the two windows do not
always overlap: over the grid the window in which `dout[0]` may change is
−10 to +30 ps wide at the `clk` rising edge and `dout[1]`'s is −30 to +50 ps
at the falling edge, negative at 5 of the 45 points for `dout[0]` and 17 for
`dout[1]` (`sim/ddr-mux-timing/RECORD.md`, "Reading the table").

**No pair closes for the serializer as it launches today, under either mux
clock phase.** Both bits are launched by `_116_` and `_117_` on the rising
edge of `clk` and reach the ports 0.55–0.64 ns later at `ss_n40C_1v60`
(estimate from the committed SDF and Liberty, no clock insertion delay). With
`CLK` in phase, `dout[0]` reaches the port 0.55–0.64 ns after its selecting
edge, whose limit is 0 ps, so its `-max` check fails by that much, while
`dout[1]` passes both of its checks; with `CLK` inverted the two bits swap
and `dout[1]` fails by 0.58–0.67 ns (its limit is −30 ps). The tap fails in
both cases. Nor does any common clock shift help: the two bits change
together, `dout[0]` would have to change in the 10 ps after a rising edge and
`dout[1]` in the 10 ps before a falling edge 1000 ps later. The retiming or a
latching mux is #349; the values above are the requirement that change has to
meet, and are to be applied, with STA re-run, once it lands.

`word_clk` is a word-rate output with no such requirement: the registered ÷4
word boundary (spec row S1), driven from `_131_` straight to the port.
Nothing in this block samples it. A consumer would need an ordinary 125 MHz
output delay, which was not measured.

Nothing here is applied: `constraint_completeness` in `sta.response.json` is
still `incomplete (3)` and `sta.request.json` is unchanged.

## Not covered

- Liberty data above 100 °C is not published (spec PVT note). The spec's 125 °C
  `ss` / `ff` conditions are **not covered** by this record; `ss_100C_*` and
  `ff_100C_*` are the hottest corners checked, and they are not 125 °C evidence.
- Items out of scope: manifest item-5 citation, SDF re-run (item 7), P&R re-run.
