# DDR mux input-timing record

**Simulated, not measured.** No silicon exists. Every number below is an
ngspice result on the committed `ddr_mux` netlist (`design/ddr_mux/ddr_mux.spice`,
sha256 `8ca584c8d54b…`), loaded by the committed `predriver`
(`design/predriver/predriver.spice`, `2f6e4f0c4e9c…`) and wired as in
`design/lvds_tx_analog.spice`. The clock and data sources are **ideal**
(unit-rail ramps scaled by the corner's VCCD) and are labelled so here, as
`DR-007` requires. The spec is PROPOSED, not ratified.

**It changes no device size, bias, schematic, spec row or STA constraint.**
`flow/serializer/STA.md` gives the proposed physical bounds at the ports.

## Headline

- **The mux is a multiplexer with no latch, and it needs each data pin stable
  for the whole phase in which it is selected.** `Q` follows `D0` while `CLK`
  is high and `D1` while `CLK` is low (`design/ddr_mux/ddr_mux.spice`). At the
  nominal condition the latest data arrival that still gives a clean output is
  0 to +10 ps after the edge that selects the pin, and the earliest change that
  does not disturb it is −10 to 0 ps before the edge that releases it. Over
  the 45 G75 points (2 ps step) the two run from −30 to +20 ps and from −30
  to +10 ps: tens of picoseconds against a 1000 ps phase, and at the fast
  corners the arrival limit is *negative*, data must be there before the
  edge.
- **No `set_output_delay` pair closes for the serializer as it launches
  today.** `rtl/serializer.v` launches both `dout` bits from the same rising
  edge of `clk`, one clock-to-Q later (0.55–0.64 ns at `ss_n40C_1v60`,
  estimated). At that instant the mux is always selecting one of the two bits,
  whichever phase the mux `CLK` has: with the mux clock in phase with the
  launch edge, `dout[0]` changes inside its selected phase; with the mux clock
  inverted, `dout[1]` does. The previous-bit tap fails the same way in both
  cases. The retiming or clocking change is filed separately (#349) and is
  not made here.
- **The tap narrows each bit's change window to a clock edge.** In the top
  level each `dout` bit feeds both instances and is selected in both phases.
  On the 10 ps offset sweep, the passing brackets share no sampled offset
  at 5 of the 45 points for `dout[0]` and 17 for `dout[1]`. A focused check
  found a passing offset between samples for one of those `dout[0]` points.
- **`word_clk` is a word-rate output with no such requirement.** It is the
  registered ÷4 word boundary (125 MHz at 1 Gb/s, spec row S1), driven straight
  from flop `_131_` to the port, and nothing in this block samples it.

## Method

`mux.spice` instantiates the committed cells exactly as `lvds_tx_analog` does:
`xmux` takes `D0 D0B D1 D1B CLK` and drives `Q QB`; `xmuxp` takes the data
inputs swapped (`D1 D1B D0 D0B`) and drives `PREV PREVB`; `xpre` takes
`Q QB PREVB PREV` on its `Q QB PQ PQB` pins, so the two muxes see the two
different predriver inputs they see in the top level. The predriver's `EN` is
tied to VCCD (enabled) and its eight gate-drive outputs are unloaded. The
predriver's 5 V devices are powered from VCCD here (VDDIO does not reach the
mux, and their bias is not on the path being measured).

**Stimulus** (`bench.py` → `stimulus.spice`). A 500 MHz `CLK` whose half-rail
crossings fall at 1, 2, 3, … ns. Data pins `D0`, `D1` are set up one cycle
ahead and one of them changes at (clock edge + offset); the complements `D0B`,
`D1B` are the ideal inverses of their true pins (zero delay, zero skew). One
trial per 2 ns period, 16 patterns (pin × edge × old value × other pin's
value) × 29 offsets (−500 … +500 ps, 10 ps steps from −100 to +100) = 464
trials, 964.9 ns per corner. Clock slew 40 ps and data slew 50 ps, full rail
(20–80 %: about 24 and 30 ps). The two slews differ on purpose: ngspice 47
aborts with `timestep too small` when a data source and the clock source change
PWL segment at the same instant, which an equal slew makes happen at offsets 0
and ±50 (the first fleet run of this bench, jobs `klt-sim-12c6944f9607` and
`klt-sim-70c3f36c4d2c`, failed that way at 514.975 ns in all 45 units).

**Criteria** (`limits.py`). For a trial at edge time T, over
[T − 750 ps, T + 850 ps], each output rail (`Q`, `QB`; `PREV`, `PREVB`) must
have exactly the 20, 50 and 80 % crossings of `v(rail)/v(vccd)` that the
pattern implies — one crossing of the right direction when the output changes,
none when it does not — and, when it changes, the 50 % crossing must be
within **50 ps** of the reference trial's (data settled 500 ps early for a
setup-type arc, changed 500 ps late for a hold-type arc). A crossing the
pattern does not imply is the glitch criterion; the 50 ps figure is the
push-out. The two `other` values of each pattern give both output transition
directions, and both must pass.

- **Setup-type limit** of a pin at the edge that *selects* it: the latest
  arrival (largest offset) at which every pattern still passes, walking from
  early to late and stopping at the first failure. A positive value means data
  may arrive after the clock's 50 % crossing.
- **Hold-type limit** at the edge that *releases* it: the earliest change
  (smallest offset) that still passes, walking from late to early. A negative
  value means data may change before the clock's 50 % crossing.
- The CSV records the first failing offset in `fail_offset_ps` and the
  waveform explanation in `control`. The failure comes from the 2 ps run
  when both steps bracket the limit, or from the available run for a
  single-step result. Over several points the binding value is the smallest
  setup-type and the *largest* hold-type limit.
- The 10 ps offset grid sets the step-halving tolerance. A limit is
  `measured` when the 4 ps and 2 ps runs agree within 10 ps,
  `single-step` when one run brackets it and the other was omitted,
  `step-sensitive` when the two brackets disagree by more than 10 ps,
  `unmeasured` when a supplied run fails to bracket it, and `missing` when
  neither run was supplied at that point.

**Time step.** `.tran` with a maximum step of 4 ps and again of 2 ps
(`method=gear maxord=2`), the second being the first halved.

**PVT.** G75 with the supply axis collapsed to VCCD (VDDIO does not reach this
cell): 5 processes × −40, 27, 125 °C × 1.62, 1.80, 1.98 V = 45 points
(`request-grid-4ps.json`, `request-grid-2ps.json`).

## Results

**Coverage: all 45 points at the 2 ps step, from the fleet; the 4 ps half of
the step-halving check at two of them.** The 2 ps grid ran on 2026-12-26 as
batch jobs `klt-sim-e95cf9d03ead` (23 units, launched 10:50:36 UTC, 936 s)
and `klt-sim-82b8458c0ad7` (22 units, launched 11:02:00 UTC, 975 s), both
m6i.4xlarge spot with 8 workers: 45 of 45 units `pass`, 225–239 s each
(`results/fleet-2ps/report.json.gz`, shard map beside it), after about 16 and
28 minutes of launch refusals (`batch_no_capacity`, "shared vCPU budget
exceeded", `BATCH_MAX_VCPU=224`). The 4 ps grid was refused at all eight of
its launch attempts, through an exhausted 600 s and then 1800 s
`--wait-for-capacity` wait (job `klt-sim-43b2a2804b41`), so the 4 ps step
exists only as the two local probes, nominal and `ss`/−40 °C/1.62 V
(`results/nominal-4ps.json.gz`, `results/cold-4ps.json.gz`). At those two
points the limits are `measured`; at the other 43 they are `single-step`:
reported, one step short of the tolerance check, and not passes of it. The
fleet's 2 ps limits at the two probe points equal the local probes'. The
submit receipts were not retained (written to files removed before the
detached submits exited); the job facts above are from `klt sim --job-status`.
The first 2 ps submission, before the clock slew was changed, did launch
(jobs `klt-sim-12c6944f9607` and `klt-sim-70c3f36c4d2c`) and errored in all
45 units, as described under Method. Neither grid was run on this host (it is
not a simulation box).

| Data | Instance that selects it | Selected while `CLK` | Limit (edge) | Nominal, 4 / 2 ps | Cold (`ss`/−40 °C/1.62 V), 4 / 2 ps | Spread over the points each step covers (4 ps; 2 ps) |
|---|---|---|---|---|---|---|
| `dout[0]` | `main` | high | setup-type (rise) | +10 / +10 | +20 / +20 | +10 … +20 (2 points) / +0 … +20 (45 points); binding at `tt`/27 °C/1.8 V, `ff`/−40 °C/1.8 V at 2 ps |
| `dout[0]` | `main` | high | hold-type (fall) | −10 / −10 | −30 / −30 | −30 … −10 (2 points) / −30 … +0 (45 points); binding at `tt`/27 °C/1.8 V, `ff`/−40 °C/1.98 V at 2 ps |
| `dout[0]` | `previous` | low | setup-type (fall) | +0 / +0 | +20 / +20 | +0 … +20 (2 points) / −30 … +20 (45 points); binding at `tt`/27 °C/1.8 V, `ff`/125 °C/1.62 V at 2 ps |
| `dout[0]` | `previous` | low | hold-type (rise) | +0 / +0 | +0 / +0 | +0 … +0 (2 points) / −10 … +10 (45 points); binding at `ss`/−40 °C/1.62 V, `ff`/−40 °C/1.98 V at 2 ps |
| `dout[1]` | `main` | low | setup-type (fall) | +0 / +0 | +20 / +20 | +0 … +20 (2 points) / −30 … +20 (45 points); binding at `tt`/27 °C/1.8 V, `ff`/125 °C/1.62 V at 2 ps |
| `dout[1]` | `main` | low | hold-type (rise) | +0 / +0 | +0 / +0 | +0 … +0 (2 points) / −10 … +10 (45 points); binding at `ss`/−40 °C/1.62 V, `ff`/−40 °C/1.98 V at 2 ps |
| `dout[1]` | `previous` | high | setup-type (rise) | +10 / +10 | +20 / +20 | +10 … +20 (2 points) / +0 … +20 (45 points); binding at `tt`/27 °C/1.8 V, `ff`/−40 °C/1.8 V at 2 ps |
| `dout[1]` | `previous` | high | hold-type (fall) | −10 / −10 | −30 / −30 | −30 … −10 (2 points) / −30 … +0 (45 points); binding at `tt`/27 °C/1.8 V, `ff`/−40 °C/1.98 V at 2 ps |

**Step halving.** At the two points with both steps, nominal and cold, the
4 ps and 2 ps limits are the same on all 16 arcs (largest difference 0 ps
against the 10 ps tolerance), and no arc is `step-sensitive`. The other 43
points carry the 2 ps step only; their 4 ps half is still owed.

**Reading the table.** Each cell covers both data edges. For each step,
`limits.py --summary` reports the range for each data direction and names one
corner at the binding limit (minimum for setup, maximum for hold). The table
takes the stricter of the two directions for each bound.

- **The fast corners are the tight ones, and they shift the requirement
  earlier.** A pin selected by the falling edge must have arrived 30 ps before
  it at `ff`/125 °C/1.62 V (limit −30), and one released by the rising edge
  must stay 10 ps after it at `ff`/−40 °C/1.98 V (limit +10): a fast mux
  follows its edge before late data can, and lets go of its old data after
  early data has gone. At nominal and at the cold corner the limits sit within
  10 to 30 ps of their edges.
- Pins selected while `CLK` is high have arrival limits of 0 to +20 ps
  relative to the selecting rise and release limits of −30 to 0 ps
  relative to the releasing fall.
  The clock inverter inside the mux is why: at a rising edge the n-enable
  follows `CLK` at once and the p-enable follows `CLKB` a delay later, so the
  output responds to the edge slowly and data a few picoseconds late still
  wins; at a falling edge the p-enable follows `CLK` at once.
- **For one instance alone**, the main mux, each bit may change across about
  one whole phase: `dout[0]` from the `CLK` falling edge to the rising edge,
  `dout[1]` from 10 ps after the rising edge to 30 ps before the falling
  edge, taking the binding values.
- **For the port as wired in the top level**, each bit's sampled change
  interval runs from the tap's release limit to the main mux's latest arrival.
  Both limits refer to the rising edge for `dout[0]` and the falling edge
  for `dout[1]`. Subtracting the sampled release limit from the sampled
  arrival limit gives −10 to +30 ps for `dout[0]` and −30 to +50 ps for
  `dout[1]`. A negative difference means the passing brackets share no sampled
  offset. This occurs at `ff`/−40 °C/1.98 V and four `sf` points for `dout[0]`,
  and at 17 points for `dout[1]`. The difference is zero at four and seven
  points respectively. At nominal both intervals span 10 ps, and at the
  cold corner they span 20 ps and 50 ps.
- At `ff`/−40 °C/1.98 V the `dout[0]` 2 ps sweep puts the main arrival limit
  at 0 ps and the tap release limit at +10 ps. A focused rerun on the rising
  `CLK` edge found that +3 ps passes in both instances on both rails for both
  data directions and both `D1` levels at 2 ps and 4 ps. In the committed
  2 ps sweep, the tap failed at 0 ps and the main mux failed at +10 ps.
- The mux's own delays, for scale: a data edge on a selected pin reaches its
  output 45 ps (`QB`) to 71 ps (`Q`) later, and a clock edge reaches the
  output 29 ps to 96 ps later, at the nominal condition.

## Comparison with the serializer's clock-to-output delay

The serializer's `dout[0]` and `dout[1]` are `sr[0]` and `sr[1]`, launched by
flops `_116_` and `_117_` (`sky130_fd_sc_hd__dfxtp_1`) on the rising edge of
`clk`. What the committed layout gives at the ports, as an **estimate**:

| Corner | Committed SDF clock-to-Q of `_116_` / `_117_` (rise / fall, ns) | Basis |
|---|---|---|
| `ss_n40C_1v76` | 0.463 / 0.419 and 0.453 / 0.413 | committed SDF |
| `ff_n40C_1v95` | 0.176 / 0.175 and 0.171 / 0.172 | committed SDF |
| `ss_n40C_1v60` | 0.637 / 0.554 and 0.622 / 0.545 | Liberty, at the point that reproduces the SDF |
| `ss_100C_1v60` | 0.588 / 0.541 and 0.575 / 0.531 | same |
| `tt_025C_1v80` | 0.283 / 0.276 and 0.275 / 0.270 | same |
| `tt_100C_1v80` | 0.285 / 0.281 and 0.277 / 0.275 | same |

**How the 1.60 V figure was obtained** (`layout_delay.py`): the two committed
SDF files give the flops' CLK→Q at 1.76 V and 1.95 V; the `sky130_fd_sc_hd`
Liberty NLDM tables for the same cell reproduce those figures to within 3 ps
at a 15–20 ps clock slew and a 1–2 fF load, and the same cell is then read at
that point in `ss_n40C_1v60`. The ratio to the 1.76 V figure is 1.32 (fall) to
1.38 (rise). No Liberty corner exists at 125 °C (the spec's PVT note), so the
125 °C points of this record have no serializer figure.

The estimate stops at the flop's clock pin. It contains no clock insertion
delay, no skew between the serializer's clock tree and the mux `CLK` (that
needs the integrated top level, out of scope), and no wire from the `dout`
port to the mux, which is not drawn (`flow/serializer/PNR.md`).

## Does 1 Gb/s look feasible at `ss_n40C_1v60`?

With both bits launched on one edge, the launch instant is 0.55–0.64 ns after
the launch edge. The two phase assumptions, for the main mux and the tap:

| Mux `CLK` assumption | `dout[0]` | `dout[1]` | previous-bit tap |
|---|---|---|---|
| **A: rises with the launch edge.** `dout[0]` is selected 0–1 ns, `dout[1]` 1–2 ns; the tap reads `dout[1]` 0–1 ns and `dout[0]` 1–2 ns | selected from the launch edge; changes 0.55–0.64 ns into a 1.0 ns selected phase: **fails** (it must hold for the whole phase) | changes 0.36–0.45 ns before its selecting edge: passes | reads `dout[1]` while it changes: **fails** |
| **B: inverted.** `dout[1]` is selected 0–1 ns, `dout[0]` 1–2 ns; the tap reads `dout[0]` 0–1 ns and `dout[1]` 1–2 ns | changes 0.36–0.45 ns before its selecting edge: passes | selected from the launch edge; changes 0.55–0.64 ns into it: **fails** | reads `dout[0]` while it changes: **fails** |

**Neither assumption closes at 1 Gb/s, and the tap fails under both.** No
common clock shift closes both bits at nominal. The sampled change intervals
are [0, +10] ps from the rising edge for `dout[0]` and [−10, 0] ps from the
falling edge for `dout[1]`. With 1000 ps between edges, these intervals are
separated by at least 980 ps. The two flops launch on the same edge and their
estimated clock-to-Q delays differ by at most 13 ps across both polarities
at `tt_025C_1v80` (`layout_delay.py`). A common shift preserves that small
separation between the data transitions.

The 400 Mb/s fallback (200 MHz clock, 2.5 ns phases) has the same structure
and the same verdict; it was not simulated (the bench is built at 500 MHz).

## Negative control

Data moved past a reported limit must produce a wrong or late output, and the
check must flag it. At the nominal condition, `dout[0]` rising at the CLK
rising edge +20 ps (the first failing offset past the +10 ps setup-type limit):
`Q` should stay high for the whole phase (`other = 1`, new value 1) but dips
below 80 % 32 ps after the edge and recovers at +68 ps, because the mux
selected the old `D0 = 0` before the data arrived; the check reports
`q at 80% expected steady, saw fall/rise`. `test_limits.py` pins this on the
committed nominal report, and pins the two other things the control depends
on: a runt on one rail that has the right 50 % midpoint is still rejected, and
the bracket stops at the first failing offset even when farther offsets pass.

## Provenance

| Field | Value |
|---|---|
| DUT netlist sha256 | `8ca584c8d54bf321e50e8ead4dd6798ccc947fc8f0cd533aa2557ad186e73408` (`design/ddr_mux/ddr_mux.spice`, `.include`d, not copied) |
| Load sha256 | `2f6e4f0c4e9cdcef1d030f94da94fd213b546a4624b8c7c9948e4daed8fa047c` (`design/predriver/predriver.spice`) |
| Bench | `mux.spice` `e3d92edbc266…`, `stimulus.spice` `331ed3777fde…` |
| Client | `klt 0.10.13.dev142+g6772c82548e1`, klayout 0.30.14 |
| Engine | 2 ps grid: ngspice 47 on the fleet runners (klt 0.10.0, `environment.remote.fleet[]`); 4 ps probes: ngspice 47, `--backend local` (`environment.backend.resolved: local`) |
| Grid | 2 ps: `klt-sim-e95cf9d03ead` and `klt-sim-82b8458c0ad7`, both `done`, exit 0, 45 of 45 units `pass`; 4 ps: `klt-sim-43b2a2804b41` never launched, `batch_no_capacity` at all eight attempts |
| ngspice init | `set wnflag=1`, `set num_threads=1`, declared in each request (`options.ngspice_init`) |
| Models | pinned sky130A, `options.stage_model_inputs: true` |

`limits.py` refuses a report whose `environment.netlist_sha256` is not the
sha256 of this bench's `mux.spice` (the root deck that wires the two instances
and the predriver), whose `environment.netlist_closure` does not carry the
sha256 of `mux.spice`, the stimulus and the two design files as they are now,
and a report with a duplicate PVT point; `test_limits.py` pins the first two
on a tampered copy of the nominal report.

Reproduce the 4 ps probes (single corners, `--backend local`, about 4
minutes each on an unloaded core):

```console
for probe in nominal cold; do
    klt sim sim/ddr-mux-timing/request-$probe-4ps.json --backend local \
        --report-out sim/ddr-mux-timing/results/$probe-4ps.json.gz
done
```

Run the two 45-point grids when the fleet has capacity. The 2 ps one is two
shards so that each stays well inside the fleet's whole-job ceiling:

```console
cd sim/ddr-mux-timing
klt sim request-grid-4ps.json --backend batch --wait-for-capacity 600 \
    -o results/fleet-4ps --report-out results/fleet-4ps/report.json.gz
klt sim request-grid-2ps.json --backend batch --hosts 2 --submit-only \
    --wait-for-capacity 600 -o results/fleet-2ps
klt sim request-grid-2ps.json --backend batch --hosts 2 \
    --attach results/fleet-2ps/batch-shards.json -o results/fleet-2ps \
    --report-out results/fleet-2ps/report.json.gz
```

Reduce the committed reports. `--probe` allows missing PVT coverage while
requiring valid brackets from every supplied run and agreement within 10 ps
where both steps ran. Strict reduction exits 1 with 43 single-step points.
The first command below generates `results/limits.csv`. Once the 4 ps grid
exists, pass its report to `--coarse` in place of the two probes and drop
`--probe`.

```console
cd sim/ddr-mux-timing
python3 limits.py --coarse results/nominal-4ps.json.gz results/cold-4ps.json.gz \
    --fine results/fleet-2ps/report.json.gz --probe > results/limits.csv
python3 limits.py --coarse results/fleet-4ps/report.json.gz \
    --fine results/fleet-2ps/report.json.gz --summary
python3 layout_delay.py
python3 -m unittest discover -s .
```

## Not covered

- Clock-tree skew between the partitions and the `dout`-to-mux wire: both need
  the integrated top level.
- The complements `D0B`, `D1B` have no driver in the design; an inverter would
  add its delay to the complement arms and shift the limits of both rails by
  about that delay, counted against the serializer.
- The 4 ps step at 43 of the 45 points: the 4 ps grid was refused for
  capacity, so the step-halving check rests on the two probe points.
- Liberty data at 125 °C is not published, so no serializer figure exists at
  the 125 °C points of this grid.
- Applying the constraints, and re-running STA or place-and-route.
- The 400 Mb/s fallback and the stretch rates.
