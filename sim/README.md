# sim

ngspice testbenches and PVT corner results.

- `pdk-smoke/` — minimum-size inverter per MOS family at the PDK's tt/ff/ss
  corners. Proves the pinned models load; it is not the driver.
- `driver-dc/` — V_OD and V_OS of the current-steering driver in both static
  data states, pre-emphasis disabled, over the G75 PVT grid (spec rows E1-E4,
  DC only). Simulated, against a proposed spec; it closes no spec row on its
  own, because E1-E4 are statistical rows and the Monte Carlo is not run here.
  `startup.spice` and `diag/request-startup.json` sequence the supplies,
  enable and references of the same two instances at one corner and grade
  E1/E2/D2 at the end of each sequence (issue #340; committed, not yet run
  to a settled result). `diag/run_probes.py` runs the one-corner probes that
  read the engine's cold `ss` point against the circuit's own.
- `driver-cmfb/` — the common-mode feedback loop's return ratio (spec row
  D2, loop phase margin ≥ 45°): a Tian series-injection AC bench over the G75
  grid, a closed-loop VCMREF-step cross-check and a negative control, against
  the PROPOSED spec. The loop is cut at `VCMFB` inside a probe driver that
  `gen_probe.py` derives from the committed `driver.spice` by path. Simulated,
  schematic level; it closes no spec row, and its Monte Carlo half is not
  run here. The pinned blocks record the uncompensated driver, whose loop
  was unstable (−50.5° at nominal); the addendum of 2026-12-26 (#339) records
  the compensated driver (55.7° at nominal; 72 of 75 G75 conditions pass 45°,
  the three `fs` / 3.63 V conditions miss by under 0.7°; step cross-check) and
  `cmfb_nodes.spice`, the cut-loop node probe that located the poles.
  [CMFB loop record](driver-cmfb/RECORD.md).
- `pad-dc/` — the pad cell's DC shunt current and junction capacitance at the
  pad, over G75's process and temperature axes (the supply axis is collapsed:
  the cell has no supply pin). Evidence for `P1` and the pad-side spot check of
  `P4`; it is not an ESD qualification and does not claim `P1` met.
- `unpowered-pad/` — DC bench for the fail-safe well biasing with VCCD =
  VDDIO = 0 V (spec rows P4, P4a, P4b; `DR-008`). Both pads swept together
  0–2.4 V, the differential partner pattern, and the supply-ramp transient,
  over five process corners at −40 and 125 °C. **All three rows fail at the
  bench's pinned base commit** (`d7da34a8`, which predates the ESD-diode
  sizing fix `cd0c89a`); the four findings and what each still owes are in
  `unpowered-pad/RECORD.md`. Row P4c (`DR-013`, proposed, no operator ruling)
  adds one operating point at 2.4 V on both pads that reads each pad-facing
  junction's reverse current per device, over the same corners.
- `driver-zout-short/` — static benches for the driver's own differential
  output impedance (row E6: 1 µA differential AC at 1 MHz, V_OS swept across
  its window by `VCMREF`, the 100 Ω load removed on an admittance basis, a 2 kΩ
  inserted-resistor control) and for the output short-circuit current and
  per-device-class voltage stress (row E7: five shorts × two states in one
  operating point, a scaled-up-source negative control). Requests are
  rendered from the netlists by `gen_short_bench.py`/`gen_zout_request.py`.
  E7 has its G75 grid on the fleet; E6 is committed at the nominal condition
  only because its fleet run was refused for capacity (`batch_no_capacity`).
  [Output-impedance and short-circuit record](driver-zout-short/RECORD.md).
- `driver-tran/` — powered transient bench: PRBS-7 through one
  `lvds_tx_analog` into the 100 Ω ‖ 1 pF-per-side pad load, at 1 Gb/s and
  the 400 Mb/s fallback, over G75 (spec rows E5 edges, E9 eye, E4 dynamic
  V_OS(PP), W1 analog subtotal). The record gives per-pad slew times, folded
  differential eye openings, dynamic common-mode misses and the applicable
  power margins against the proposed spec. [Transient record](driver-tran/RECORD.md).
  `driver-tran/eye_loss.py` pairs two `design/` revisions at the one nominal
  condition to split an E9 height change into its sampling-phase and
  per-bit-spread parts and to carry the limiting bits through the chain's
  signal points (issue #343). It grades nothing and keeps the fixed E9 strobe.
- `ddr-mux-timing/` — input-timing bench for the custom 2:1 DDR mux: both
  instances of `design/ddr_mux/ddr_mux.spice`, loaded by
  `design/predriver/predriver.spice` and wired as in `lvds_tx_analog`, under a
  500 MHz `CLK` with swept data arrival on `D0`, `D1` and their complements.
  The record gives a setup-type and a hold-type limit for each pin at each
  `CLK` edge, compares them with the serializer's clock-to-output delay (an
  estimate), and finds that no output-delay pair closes for both bits launched
  on one edge. All 45 PVT points are committed at the 2 ps step (fleet); the
  4 ps half of the step-halving check ran at two of them because that grid
  was refused for capacity.
  [DDR mux input-timing record](ddr-mux-timing/RECORD.md).

**Provenance convention:** a `RECORD.md` provenance block's `Client` row
klayout figure is the run's own `provenance.klayout_version` — the `klayout`
Python module the run's `klt` imported, readable live via `klt version
--format json` — **not** the host CLI's `klayout -v` and **not** the
`docs/environment.md` venv pin. Where a record disagrees with its run's
committed report, the report is canonical. How the record is corrected
depends on the block. A **pinned** block — everything above a record's
`## Addendum …` heading, which that heading declares append-only — is
corrected by an annotation immediately below its table and never by editing
the cell. The **current addendum** block, being the record's newest text,
may have a provenance row corrected in place, provided an annotation
immediately below the table preserves the figure originally printed.
