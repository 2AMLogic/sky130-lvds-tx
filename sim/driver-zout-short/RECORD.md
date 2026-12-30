# Driver output-impedance (E6) and short-circuit (E7) record

**Simulated, not measured.** No silicon exists. Every number below is an
ngspice result on the committed `driver` netlist (`design/driver/driver.spice`
sha256 `f478e74d71d6…`, the sizing merged in #166; `pad_cell.spice`
`11be4ca2e27e`) against the **PROPOSED** spec (`spec/target-spec.md` is a
proposal, not a ratified datasheet). External bias and reference sources are
**ideal**, as `DR-007` requires every ideal source to be labelled.

**It changes no device size, bias or schematic, and no spec row.** A miss is
recorded as a miss.

## Headline

| Spec row | What this bench grades | Limits | Conditions graded | Result |
|---|---|---|---|---|
| E6 | the driver's own small-signal differential output impedance, both states, V_OS moved across its window | ≥ 2 kΩ target, ≥ 1 kΩ fallback | **1 of 75** (nominal, local) | resistive part 6 / 6 readings pass; 1 MHz magnitude 6 / 6 pass; 0 below the fallback |
| E6 control | a known 2 kΩ across the outputs | added admittance × 2 kΩ = 1 ± 1 %; recovered impedance within ±5 % | 1 of 75 | 6 / 6 and 6 / 6 pass |
| E7, 100 Ω load kept | OUTP to ground, OUTN to ground, outputs together; both states; current and per-class terminal stress | 24 mA, 12 mA; thin oxide ≤ 1.98 V; `g5v0d10v5` per PDK documentation | **75 of 75** (fleet job `klt-sim-5078fdfd47da`) | current passes every reading: ground shorts 300 / 300 (max 9.70 mA), together 150 / 150 (max 10.87 mA); `g5v0d10v5` and ESD classes pass; **thin-oxide stress fails at 2 of 75 conditions** (`sf`/−40 °C/1.62 V/2.97 V, `ss`/−40 °C/1.98 V/2.97 V): 2.62 V on a `pfet_01v8` switch with the outputs together |
| E7, partner output open | OUTP to ground or OUTN to ground with the other output unloaded; both states | same | **75 of 75** | current passes every reading (max 8.82 mA); **thin-oxide stress fails at 75 of 75 conditions** in the shorts where the sinking output is shorted: the unloaded pad rises to 2.34–3.30 V and the `*_01v8` switches see the same |

**E7 has its G75 grid; E6 does not.** The E7 grid ran on the fleet as job
`klt-sim-5078fdfd47da` (m6i.4xlarge spot, us-east-1, launched 2026-12-26
00:52 UTC, 75 units, `results/report-short.json.gz`, 0 errored, 0
inconclusive; submit receipt beside it). Both requests were first refused for
capacity for most of the session — `batch_no_capacity`: "shared vCPU budget
exceeded … N vCPU already running + M vCPU in flight … exceeds
BATCH_MAX_VCPU=224" — through two 600 s `--wait-for-capacity` waits per
request; the E7 resubmit got through on a third, 1500 s wait, and the E6
resubmit was still being refused when this was written. E6's committed report
is therefore the nominal condition only (`tt`/27 °C/1.80 V/3.30 V,
`--backend local`, ngspice 47): `results/local-nominal-zout.json.gz`. It is
evidence at one condition, not a G75 grade; the other 74 conditions are
**missing evidence, not passes**. Neither grid was run on this host (it is
not a simulation box).

Reproduce the E6 grid when the fleet has capacity (the report then replaces
the local probe at `results/report.json.gz`, and
`sim/driver-characterization/summarize_coverage.py` picks it up):

```console
klt sim sim/driver-zout-short/request.json --wait-for-capacity 600 --timeout-s 300 \
    --report-out sim/driver-zout-short/results/report.json.gz
klt sim sim/driver-zout-short/request-short.json --wait-for-capacity 600 --timeout-s 600 \
    --report-out sim/driver-zout-short/results/report-short.json.gz
```

Single-condition probes (the E6 evidence committed here):

```console
klt sim <request with one corner> --backend local --report-out results/local-nominal-<zout|short>.json
```

## Provenance of the committed probes

| Field | Value |
|---|---|
| DUT netlist sha256 | `f478e74d71d625e560f0f289af3fac3681d5714233b1d2666e5ecefeaffd6811` (`design/driver/driver.spice`, `.include`d, not copied) |
| Pad cell sha256 | `11be4ca2e27e2f1fa4968792dd61a3af6a8bad9f7f755e344a306ff54f18e116` (`design/pad_cell/pad_cell.spice`) |
| Decks | `driver_zout.spice` `bd6e07f08d2a…`, `driver_short.spice` `f0e1421e0b59…` |
| Client | `klt 0.10.12.dev16+g9ff9a5764e1a`, klayout 0.30.14 |
| Engine | E7 grid: ngspice 47 on the fleet runner (klt 0.10.0, `environment.remote.job_id` `klt-sim-5078fdfd47da`); local probes: ngspice 47 on this host (`environment.backend.resolved: local`) |
| ngspice init | `set wnflag=1`, `set num_threads=1`, declared in each request (`options.ngspice_init`) |
| Models | pinned sky130A, `options.stage_model_inputs: true` |

Both local probes report one recovered `nonconvergence` warning each, and 73
of the E7 grid's 75 corners do ("Dynamic gmin stepping failed", then
`dc_homotopy_recovery`: the operating point was recovered and every card
produced a value). The grade is on the recovered point, as the #193 DC run's
was. The E7 grid was submitted with `--timeout-s 600`, which klt folds into
the staged request, so its receipt's request digest is not that of the
committed `request-short.json`; the receipt is bound to the report by job id
and deck digest.

## E6 — method and what the reading is

`driver_zout.spice` is `sim/driver-dc/driver_dc.spice` plus, per instance, an
ideal 1 µA differential AC current source (`IAC`) and a control resistor
(`RCTL`) across the outputs. The AC analysis is linearised about the DC
operating point the 100 Ω load holds, so the source sees the driver in
parallel with that load. `request.json` removes the load on an admittance
basis, complex part by complex part, in the step's own expressions:
`Z_meas = (v(outp) − v(outn)) / 1 µA`, `Y_drv = 1/Z_meas − 1/100 Ω − 1/RCTL`,
and reports two figures:

- **`rout` = 1/real(Y_drv)** — the resistive part. This is the figure the
  row's rationale ("≥ 2 kΩ, load error ≤ 5 %": 100 Ω against 2 kΩ steals
  4.8 % of the current) is about, and it is the headline reading.
- **`zout` = 1/abs(Y_drv)** — the magnitude at the reading frequency. It is
  smaller than `rout` because the output capacitance shunts too.

**Frequency: 1 MHz**, the frequency `sim/pad-dc/request.json` reads the pad
capacitance at. The imaginary part of the loaded reading is committed beside
each value (`zim_*`) so the reactive share is visible; at nominal it is
1.5–2.2 Ω against 98 Ω, i.e. the pad pair looks like ~31 pF across the
outputs, which is why `zout` < `rout`. A lower frequency would move `zout`
toward `rout`; a higher one would move it below the threshold. Neither is
claimed; the row states no frequency, so the reading frequency is stated here
and both figures are graded.

**V_OS window**: `VVCMREF`, the CMFB target, is altered to 1.125, 1.25 and
1.375 V (the window edges and centre) and an `op` step before each AC step
records the V_OS the loop actually settles at. Both data states are
instantiated; they agree to every printed digit (the deck is a mirror).

Nominal condition, both states identical:

| VCMREF | V_OS reached | V_OD | `rout` = 1/real(Y) | `zout` = 1/abs(Y) at 1 MHz | loaded reading abs(Z_meas) | imaginary part |
|---|---:|---:|---:|---:|---:|---:|
| 1.125 V | 1.1205 V | 351.1 mV | **8468.1 Ω** | **5064.9 Ω** | 98.821 Ω | −1.545 Ω |
| 1.25 V | 1.2454 V | 333.0 mV | **6728.5 Ω** | **4087.6 Ω** | 98.517 Ω | −1.886 Ω |
| 1.375 V | 1.3703 V | 331.1 mV | **5522.3 Ω** | **3463.1 Ω** | 98.197 Ω | −2.169 Ω |

The impedance falls as V_OS rises: the N-side sink and switch sit at a larger
V_DS and the P-side source at a smaller one. The lowest figure, 3463 Ω, is
1.73× the 2 kΩ target and 3.46× the 1 kΩ fallback, at one condition.

### E6 control — the bench removes the load correctly

With `RCTL` altered from 1 TΩ (open) to 2 kΩ, the AC source sees the driver,
the 100 Ω load and the 2 kΩ in parallel; the loaded reading drops from
98.82 Ω to 94.18 Ω. Two cards grade the arithmetic at every reading:

- **`gctl`** — the admittance the 2 kΩ adds, `abs(Y_meas,ctl − Y_meas)`,
  times 2 kΩ. It must be 1 within ±1 %. Nominal: **0.99674 / 0.99685 /
  0.99567** (lo/mid/hi) — the known resistor is recovered to 0.43 %.
- **`dctl`** — the driver impedance recovered with the 2 kΩ in place, over the
  E6 reading, minus 1. It must be within ±5 %. Nominal: **+1.28 % / +1.12 % /
  +1.04 %**.

`dctl` is held at ±5 % and not tighter for a stated reason: the 2 kΩ sits
directly across the outputs, so it also loads the DC operating point (100 Ω in
parallel with 2 kΩ), the devices sit at a different V_DS, and their own
impedance legitimately moves about 1 % between the two readings. The figure
is also a small difference of large admittances (the driver's ~2 × 10⁻⁴ S
against the load's 10⁻² S), so the AC solve's own run-to-run reproducibility —
measured at ~10⁻⁴ relative of the loaded reading on this deck — is amplified
about fiftyfold in it. A bench that forgot to remove the 2 kΩ would read
`dctl` ≈ −50 %; the control separates that from a 1 % operating-point shift.

## E7 — method and what the reading is

`driver_short.spice` holds **ten** `driver` instances in one operating point:
five shorts × two data states, each with the DC bench's supplies, `VCMREF`,
per-instance `IREF`, gate-drive pattern and a `pad_cell` on every pad node.
Each short is an ideal 0 V source used as an ammeter, so the shorted pad sits
at exactly 0 V and `i(vsh_*)` is the current through the short itself.

| Suffix | Short | 100 Ω load | Why |
|---|---|---|---|
| `pg`, `ng` | OUTP, then OUTN, to ground | kept across the pair | `spec/target-spec.md` "Electrical" opens with "All outputs measured into a 100 Ω differential load across the pair": the termination sits at the receiver, across the pair, and stays there when one wire shorts |
| `pn` | OUTP and OUTN together (V_OD = 0) | kept | the row's second short; the load carries no current at V_OD = 0 |
| `po`, `no` | OUTP, then OUTN, to ground | **other output open** | the harsher reading of "either output shorted to ground": with the partner unloaded the common-mode loop runs to an extreme and the floating pad goes to a rail |

Per instance the request grades the short current and, **per device class**,
the largest gate-source, gate-drain and drain-source voltage over every
device of that class below the instance (135 FETs: 11 `nfet_01v8`, 11
`pfet_01v8`, 30 `nfet_g5v0d10v5`, 83 `pfet_g5v0d10v5`), plus each pad cell's
`esd_nfet_g5v0d10v5` and its diode. The cards are rendered by
`gen_short_bench.py` from the netlists themselves — it resolves every FET to
its simulator node names — and `gen_short_bench.py --check` fails if the
committed request differs, so the request cannot drift from the design tree.
Terminal voltages are differences of node voltages, not the simulator's
`[vgs]`/`[vds]` device parameters: for a PMOS, and for any device whose source
and drain the model swaps in reverse mode, those are relative to the model's
own choice of source, which is not the wired terminal.

### Ratings, and where they come from

| Class | abs(V_GS), abs(V_GD) | abs(V_DS) | Source |
|---|---:|---:|---|
| `nfet_01v8`, `pfet_01v8` | ≤ 1.98 V | ≤ 1.98 V | `DR-002` item 2 and row E8: every thin-oxide terminal pair ≤ 1.98 V. (The PDK documentation gives 1.95 V as the top of the range in which its models are valid; 1.98 V is the spec's figure and is the one graded.) |
| `nfet_g5v0d10v5` | ≤ 5.5 V | ≤ 11.0 V | SkyWater sky130 PDK documentation, *Device Details*, "Operating Voltages where SPICE models are valid": V_GS 0 to 5.5 V, V_DS 0 to 11.0 V, V_BS 0 to −5.5 V |
| `pfet_g5v0d10v5` | ≤ 5.5 V | ≤ 11.0 V | same table: V_GS 0 to −5.5 V, V_DS 0 to −11.0 V, V_BS 0 to +5.5 V |
| `esd_nfet_g5v0d10v5` | ≤ 5.0 V | ≤ 11.0 V | same page, ESD NMOS FET table: V_GS 0 to 5.0 V, V_DS 0 to 11.0 V |

<https://skywater-pdk.readthedocs.io/en/main/rules/device-details.html>, read
2026-12-25. Two things that page does not say, stated as this bench's
reading of it: the tables give a gate-source range only, and the gate-drain
pair is graded against the same figure because it is the same gate oxide;
and the tables are model-validity ranges, not absolute-maximum ratings. The
pad diode (`diode_pw2nd_11v0`) is an ungraded observer; the page's diode
table gives 5.0 V as its model-validity range and the P4c row (`DR-013`)
already treats that standoff.

### E7 at the nominal condition

Currents through the short (limit 24 mA to ground, 12 mA together), pad
voltages, the loop's state, and the class maxima in V (n18 / p18 / nhv / phv
as abs(V_GS) / abs(V_GD) / abs(V_DS)):

| Instance | abs(I) | OUTP | OUTN | VCMFB | NG | n18 | p18 | nhv | phv |
|---|---:|---:|---:|---:|---:|---|---|---|---|
| `pg1` | 3.573 mA | 0.000 | 0.000 | 0.000 | 0.000 | 1.80 / 1.80 / 1.80 | 1.80 / 1.80 / 1.80 | ≤ 3.30 | ≤ 3.30 |
| `ng1` | 3.565 mA | 0.356 | 0.000 | 0.000 | 0.000 | 1.80 / 1.80 / 1.80 | 1.80 / 1.80 / 1.80 | ≤ 3.30 | ≤ 3.30 |
| `pn1` | 3.522 mA | 1.245 | 1.245 | 1.227 | 1.227 | 1.80 / 1.80 / 1.80 | 1.80 / 1.80 / 1.80 | ≤ 3.30 | ≤ 3.30 |
| `po1` | 3.573 mA | 0.000 | 0.000 | 0.000 | 0.000 | 1.80 / 1.80 / 1.80 | 1.80 / 1.80 / 1.80 | ≤ 3.30 | ≤ 3.30 |
| `no1` | 3.049 mA | **2.735** | 0.000 | 3.232 | 2.655 | 1.80 / **2.74** / **2.74** | **2.77** / **2.74** / **2.77** | ≤ 3.30 | ≤ 3.30 |
| `pg0` | 3.565 mA | 0.000 | 0.356 | 0.000 | 0.000 | 1.80 / 1.80 / 1.80 | 1.80 / 1.80 / 1.80 | ≤ 3.30 | ≤ 3.30 |
| `ng0` | 3.573 mA | 0.000 | 0.000 | 0.000 | 0.000 | 1.80 / 1.80 / 1.80 | 1.80 / 1.80 / 1.80 | ≤ 3.30 | ≤ 3.30 |
| `pn0` | 3.522 mA | 1.245 | 1.245 | 1.227 | 1.227 | 1.80 / 1.80 / 1.80 | 1.80 / 1.80 / 1.80 | ≤ 3.30 | ≤ 3.30 |
| `po0` | 3.049 mA | 0.000 | **2.735** | 3.232 | 2.655 | 1.80 / **2.74** / **2.74** | **2.77** / **2.74** / **2.77** | ≤ 3.30 | ≤ 3.30 |
| `no0` | 3.573 mA | 0.000 | 0.000 | 0.000 | 0.000 | 1.80 / 1.80 / 1.80 | 1.80 / 1.80 / 1.80 | ≤ 3.30 | ≤ 3.30 |

**The current clause passes every short by a wide margin.** A current-steering
driver into a ground short delivers its tail current and no more: with the
sinking output shorted to ground, the sink's own path is ground-to-ground and
carries nothing, so the short reads only what the top source delivers (3.5 mA
through the load, or 3.0 mA through the partly-on "off" P switch when the
partner is open). With the outputs shorted together the loop still regulates
V_OS to 1.245 V and the short carries the normal 3.5 mA. The largest reading
is 3.573 mA against 24 mA, and 3.522 mA against 12 mA.

**The stress clause passes with the load kept and fails with the partner
open, in the two shorts where the sinking output is shorted.** With the 100 Ω
across the pair, the other pad is held at 0.356 V (the source current through
the load) or at the regulated 1.245 V, and every class is inside its rating.
With the partner open, the sourcing pad floats to 2.735 V (`TOP` to 2.768 V):
the off `nfet_01v8` switch sees abs(V_GD) = abs(V_DS) = 2.735 V and the on
`pfet_01v8` switch abs(V_GS) = 2.768 V — **2.74–2.77 V against the 1.98 V
thin-oxide rating, a recorded miss.** The `g5v0d10v5` classes stay at or
below the rail (≤ 3.30 V) and pass. This is row E8's documented limitation
(a pad above 1.98 V on a thin-oxide switch, `DR-002`) reached through a short
to ground rather than a short to VDDIO; it is recorded here as the E7 stress
result of that stimulus, and the row E8 analysis is unchanged.

The two shorts that short the *sourcing* output with the partner open
(`po1`, `no0`) pass everything: the unloaded sinking pad falls to 0 V.

### E7 over G75

Every short current is inside its limit at every condition, with the margin
narrowest on the outputs-together short:

| Short | Readings | Largest current | Condition | Limit |
|---|---:|---:|---|---:|
| OUTP or OUTN to ground, load kept | 300 / 300 pass | 9.70 mA | `sf`/−40 °C/1.62 V/2.97 V | 24 mA |
| OUTP or OUTN to ground, partner open | 300 / 300 pass | 8.82 mA | `ss`/−40 °C/1.98 V/2.97 V | 24 mA |
| outputs together | 150 / 150 pass | **10.87 mA** | `sf`/−40 °C/1.62 V/2.97 V | 12 mA |

The together-short current is the tail current at the cold slow corners, where
the loop regulates V_OS with the outputs tied and the whole current goes
through the short: 10.87 mA against 12 mA is 1.13 mA of margin, the row's
narrowest. It is a current-steering result, not a fault current.

The stress clause does not pass everywhere:

| Stimulus | Class | Readings failing | Worst | Condition |
|---|---|---:|---:|---|
| load kept | `pfet_01v8` | 23 / 1350 | **2.62 V** abs(V_GS), `pn1` | `ss`/−40 °C/1.98 V/2.97 V |
| load kept | `nfet_01v8` | 3 / 1350 | 1.980025 V (at the limit) | `ss`/−40 °C/1.98 V/2.97 V |
| load kept | `nfet_g5v0d10v5`, `pfet_g5v0d10v5`, ESD | 0 | ≤ 3.63 V | — |
| partner open | `pfet_01v8` | 458 / 900 | **3.30 V** abs(V_GS), abs(V_DS), `po0` | `sf`/−40 °C/1.98 V/3.63 V |
| partner open | `nfet_01v8` | 300 / 900 | 3.25 V abs(V_GD), abs(V_DS), `no1` | `sf`/−40 °C/1.98 V/3.63 V |
| partner open | `nfet_g5v0d10v5`, `pfet_g5v0d10v5`, ESD | 0 | ≤ 3.63 V | — |

**A miss with the load kept, at two cold low-VDDIO conditions.** With the
outputs shorted together — and, marginally, with one of them shorted to
ground — the on `pfet_01v8` switch's source node `TOP` rises to 2.62 V at
`ss`/−40 °C/1.98 V/2.97 V: the top current source sits in triode with less
V_SD there, and the switch, gated at 0 V, sees abs(V_GS) = V(TOP) = 2.62 V
against 1.98 V. `sf`/−40 °C/1.62 V/2.97 V reads 2.55 V the same way. The
`g5v0d10v5` classes never exceed the rail. This is a recorded miss of E7's
stress clause under the spec's own load condition, and it is **an observation
for row E8**: `TOP` is an internal node in normal operation, so the same
switch may be over its rating there at these conditions; the E8 per-device
check is its own bench and is not claimed here.

**A miss with the partner open, at every condition, in the shorts that short
the sinking output.** The unloaded sourcing pad floats to the current
source's rail — 2.34 V to 3.30 V across G75 — and the thin-oxide switches on
it see the same voltage on gate-source, gate-drain and drain-source. This is
row E8's documented limitation (a pad above 1.98 V on a thin-oxide switch,
`DR-002`) reached through a short to ground rather than a short to VDDIO;
it is recorded as the E7 stress result of that stimulus, and the row E8
analysis is unchanged.



`negctl/` holds a scratch copy of the driver whose current source `XMPS`
carries 8× its multiplier (`mult={8*SCALE} m={8*SCALE}`, one line changed;
`gen_negctl.py` renders it from the design netlist and `--check` fails if the
design netlist moves without the control being re-run), run through the same
deck and the same graded cards at the nominal condition. The short currents
become 8.0–28.4 mA and the grader reports failures: `i_pg1` **28.44 mA**
(limit 24 mA), `i_po1` 25.31 mA, `i_pn1` **13.14 mA** (limit 12 mA), plus the
thin-oxide stress cards. Report: `negctl/report.json.gz`, `status: fail`, 0
passed / 1 failed; its `netlist_closure` records the scratch copy's digest
(`6575aae25ba5…`). A bench that still passed these cards would not be grading
the short-circuit current.

## Checks run on the benches themselves

- `python3 sim/driver-zout-short/gen_short_bench.py --check`,
  `gen_zout_request.py --check`, `negctl/gen_negctl.py --check`: the
  committed requests are what the netlists render.
- `python3 sim/driver-characterization/summarize_coverage.py --check` and
  `python3 -m unittest discover -s sim/driver-characterization` (28 tests):
  the coverage record is regenerated from these reports (E7 at 75 of 75, E6
  at 1 of 75), both rows appear in it with their status, and a report bound
  to another deck, DUT or request is refused.
- The E6 deck's AC arithmetic was cross-checked on a linear reference circuit
  beside it in one probe (100 Ω in parallel with 4 kΩ, a 2 kΩ control branch
  across it): the 2 kΩ inserted 0.0005 S exactly, so the control's 0.3 %
  residual at nominal is the driver's operating-point shift described above,
  not the extraction.

## Stated limitations

- **E6 is one condition.** Everything in the E6 section is `tt`/27 °C/1.80 V/
  3.30 V. Across G75 the impedance falls at fast corners and low VDDIO
  (higher device g_ds); none of that is measured. The 74 ungraded conditions
  are the row's open item.
- **Schematic, pre-layout.** No extracted parasitics; the ~31 pF seen across
  the pads is the devices' own capacitance and will grow with extraction,
  which lowers `zout` at 1 MHz further.
- **Deterministic.** E6 and E7 are deterministic rows and need no Monte
  Carlo, but the deck is perfectly matched: the two data states agree to
  every digit by construction.
- **Solver reproducibility.** `rout` and `zout` are a small difference of
  large admittances; two AC solves of the same deck differed by ~10⁻⁴ relative
  in the loaded reading, about 1 % in the extracted impedance. The 1.73×
  margin at nominal is far outside that; a reading within a few percent of
  2 kΩ should be read with it in mind.
- **ngspice evaluates nested function calls in exponential time**: a chain of
  eight nested `max()` calls took seconds and twelve took over a minute
  (measured, ngspice 47). The class maxima are therefore folded as chains of
  flat intermediate lets (4220 per corner), not as one nested expression.

## Tool friction

- The batch fleet refused both G75 submits for most of this work
  (`batch_no_capacity`, `limit: shared_vcpu_budget`: 64–112 vCPU running and
  192–640 vCPU "in flight" against `BATCH_MAX_VCPU=224`, with launch
  reservations up to 22 h old). Two `--wait-for-capacity 600` cycles per
  request drained nothing; a 1500 s cycle let the E7 job through and was
  still refusing E6 when this was written. Filed with
  `loom-daemon report-friction`; the E6 grid is owed.
- `klt sim --op-lint` does not expand the sky130 device wrappers on this
  deck (`model_bin_range: could not find a valid modelname` on every wrapped
  FET, `unexpanded_instance_count: 40`), so it cannot lint the E7 deck's
  operating point; the graded cards were checked by running them instead.

## Addendum — 2026-12-26: both grids re-run on the compensated CMFB driver (#339)

**Nothing above this section has been rewritten.** The driver netlist changed
in #339 (the CMFB OTA at a quarter of its current and width, its `VCMFB`
capacitor grown to about 16 pF; `design/driver/driver.spice` sha256
`5a308c39b2e7bd2efebd7cae9e85e6a99ef527ed78437e6d45a77fa4aa2c7a75`), so the
E6 and E7 evidence above, which was bound to `f478e74d…`, is historical and
is kept under `results/issue-335/` (and `negctl/report-335.json.gz`). The
committed requests, decks and generators are byte-identical to #335's
(`gen_short_bench.py --check`, `gen_zout_request.py --check` and
`negctl/gen_negctl.py --check` pass); only the design netlist they read moved.

Both grids ran on the fleet this time, so **E6 has its G75 grid** at last:
`results/report.json.gz` (job `klt-sim-9c61f2c9f43d`, 75 units, runner exit 4,
2 inconclusive units) and `results/report-short.json.gz` (job
`klt-sim-acd3d887d517`, 75 units, runner exit 3, 0 errored); the negative
control re-ran locally (`negctl/report.json.gz`, `fail` as it must). Per-card
counts over the 75 conditions:

| Row | Readings | Pass | Fail | Observed |
|---|---:|---:|---:|---|
| E6 resistive part (≥ 2 kΩ target) | 450 | 426 | 24 | 549 Ω to 12.4 kΩ |
| E6 magnitude at 1 MHz (≥ 2 kΩ target) | 450 | 416 | 34 | 549 Ω to 7.5 kΩ |
| E6 control (added admittance × 2 kΩ = 1 ± 1 %) | 450 | 370 | 80 | 0.745 to 2.71 |
| E7 current, ground shorts | 300 | 300 | 0 | ≤ 3.8 mA |
| E7 current, partner open | 300 | 300 | 0 | ≤ 5.0 mA |
| E7 current, outputs together | 150 | 150 | 0 | ≤ 3.7 mA |
| E7 stress `nfet_01v8`, partner open | 900 | 600 | 300 | ≤ 3.25 V |
| E7 stress `pfet_01v8`, partner open | 900 | 450 | 450 | ≤ 3.30 V |
| E7 stress, all other classes and the load-kept shorts | 6 750 | 6 750 | 0 | — |

E6 misses the 2 kΩ target at 24 (resistive part) and 34 (1 MHz) of its 450
readings each. Of those, 4 and 4 are also below the 1 kΩ fallback: both data
states at mid V_OS in `ss/-40C/1.62/2.97` (731 Ω) and `sf/-40C/1.98/2.97`
(549 Ω). All 8 sub-1 kΩ readings also fail the matched admittance control
(`gctl` 0.745 and 1.32, against 1 ± 1 %), and the 4 at `ss` belong to a
condition the runner marked inconclusive, so none of the 8 is a qualified
measurement of the driver's impedance. The row had no grid before, so this is
its first G75 evidence, not a regression the compensation introduced or cured.
E7's
short-circuit currents pass everywhere and the thin-oxide stress still fails
in the partner-open shorts that short the sinking output (300 `nfet_01v8` and
450 `pfet_01v8` readings against 300 and 458 before); the load-kept shorts
that failed 3 and 23 stress readings in #335 now pass all of theirs. At
nominal the E6 readings moved with V_OS (resistive part 5.31 kΩ and 3.39 kΩ
at the top of the window against 5.52 and 3.46 kΩ) and the E7 currents are
unchanged to 0.03 % (`i_pg1` 3.573 mA, `i_no1` 3.049 mA). No row is closed.

## Addendum — 2026-12-27: both grids re-run on the final CMFB capacitor (#339)

**Nothing above this section has been rewritten.** The driver netlist changed
once more in #339 — `XCC`, the `VCMFB` MOS capacitor, from `W=625` to `W=480`
(about 16 pF to 12 pF; `design/driver/driver.spice` sha256
`4bb17385ec8a546aa02d367459fc769c8ea9763e74864322e862bb2eb149261a`), the
change that took the CMFB loop's G75 phase margin to 75 / 75
(`../driver-cmfb/RECORD.md`, addendum of 2026-12-27) — so the E6 and E7
evidence above, bound to `5a308c39…`, is historical and is kept under
`results/issue-339/` (and `negctl/report-339.json.gz`). The committed
requests, decks and generators are byte-identical (`gen_short_bench.py
--check`, `gen_zout_request.py --check` and `negctl/gen_negctl.py --check`
pass); only the design netlist they read moved, and with it the negative
control's scratch copy `negctl/driver_xmps8.spice`.

Both grids ran on the fleet: `results/report.json.gz` (job
`klt-sim-d23b3a9a49fe`, 75 units, runner exit 4, the same 2 inconclusive
units as before) and `results/report-short.json.gz` (job
`klt-sim-b2c77d54c56a`, 75 units, runner exit 3, 0 errored); the negative
control re-ran locally (`negctl/report.json.gz`, `fail` as it must). The
fleet refused the E6 grid three times for capacity (`batch_no_capacity`, its
600 s and two 3000 s waits exhausted by a fleet at its instance cap) before
this launch. Per-card counts over the 75 conditions, with the previous run
in brackets:

| Row | Readings | Pass | Fail | Observed |
|---|---:|---:|---:|---|
| E6 resistive part (≥ 2 kΩ target) | 450 | 426 | 24 [426 / 24] | 1.02 kΩ to 12.4 kΩ [549 Ω to] |
| E6 magnitude at 1 MHz (≥ 2 kΩ target) | 450 | 416 | 34 [416 / 34] | 1.01 kΩ to 7.5 kΩ [549 Ω to] |
| E6 control (added admittance × 2 kΩ = 1 ± 1 %) | 450 | 372 | 78 [370 / 80] | 0.962 to 3.7 [0.745 to 2.71] |
| E7 current, ground shorts | 300 | 300 | 0 | ≤ 3.8 mA |
| E7 current, partner open | 300 | 300 | 0 | ≤ 5.0 mA |
| E7 current, outputs together | 150 | 150 | 0 | ≤ 3.7 mA |
| E7 stress `nfet_01v8`, partner open | 900 | 600 | 300 | ≤ 3.25 V |
| E7 stress `pfet_01v8`, partner open | 900 | 450 | 450 | ≤ 3.30 V |
| E7 stress, all other classes and the load-kept shorts | 11 700 | 11 700 | 0 | — |

(The last row's count also corrects the 6 750 printed in the table of the
addendum above; the report holds 13 500 graded stress readings in all.)

E6's pass and fail counts are unchanged, and its eight sub-1 kΩ readings are
gone: the lowest resistive part is now 1.02 kΩ (`sf/-40C/1.62/2.97`, both
states, at mid and top V_OS), where the previous run read 549 Ω and 731 Ω.
Those readings sat in the two conditions the runner marks inconclusive and
failed the matched admittance control, so neither value is a qualified
measurement of the driver's impedance; the capacitor is not in that path, and
the move is within what the control says about those conditions. At nominal
the E6 readings moved with V_OS (resistive part 5.36, 6.57 and 8.32 kΩ at
the three V_OS points in state 1, against 5.31, 6.52 and 8.27 kΩ). The 750
E7 current readings move by at most 1.03 µA: nominal `i_pg1` and `i_no1` are
3.573280 and 3.049017 mA, and their grid maxima are 3.777 mA
(`ff/125C/1.62/3.63`) and 4.973 mA (`sf/-40C/1.62/3.63`).
No row is closed. Client klt `0.10.14.dev890+g7f510ae0cc2a` / KLayout
0.30.14, fleet ngspice 47 binary sha256 `b53a1e335ff21d2f323fcc433dc74e6d3f28f8e1004ed3525c8511c3cf784c9e`.

## Addendum — 2026-12-29: why two E6 units are inconclusive (#335)

**Nothing above this section has been rewritten.** The E6 grid was re-run
with a corrected request: `results/report.json.gz` and
`results/batch-receipt.json` are now fleet job `klt-sim-a50e8d103d92`
(75 units, c6i.4xlarge spot, runner klt 0.10.0, ngspice 47 binary sha256
`b53a1e335ff2…`, client klt `0.10.15.dev961+ged0128f4ade4`): **54 pass,
21 fail, 0 errored, 0 inconclusive, no missing reading**. Runner exit 3. The
previous pair (`klt-sim-d23b3a9a49fe`) is kept under
`results/issue-339-final/`. Two earlier submits this day, with 600 s and
4200 s capacity waits, were refused (`batch_no_capacity`) and ran nothing.

### Why the previous run had two inconclusive units

A bench fault in the request. `options.node_voltage_bounds` (−0.5 V to 4.0 V)
applies to every measurement with unit `V`, which includes the V_OD
observers. V_OD is a difference of two nodes and is negative in data state 0.
At `ss`/−40 °C/1.62 V/2.97 V and `sf`/−40 °C/1.98 V/2.97 V it reaches
−0.85 V and −0.95 V, so the runner rejected those readings while accepting
the mirrored positive ones in state 1. `gen_zout_request.py` now gives the
V_OD cards their own `plausible_range` of ±4.5 V, the widest difference two
in-bounds nodes can have. No limit, node bound, deck or netlist changed, and
every reading equals the previous run's; only the grading of those two units
moved, from `inconclusive` to `fail`.

### What those two conditions show

They are misses (data state 1; state 0 mirrors):

| Condition | VCMREF | V_OS reached | V_OD | `rout` | `zout` | `gctl` | `dctl` |
|---|---:|---:|---:|---:|---:|---:|---:|
| `ss`/−40/1.62/2.97 | 1.125 V | 1.124 V | 0.333 V | 1980 Ω | 1788 Ω | 2.72 | −58 % |
| | 1.25 V | **1.461 V** | **0.850 V** | 1475 Ω | 1355 Ω | 2.41 | −45 % |
| | 1.375 V | 1.462 V | 0.849 V | 1226 Ω | 1154 Ω | 2.15 | −35 % |
| `sf`/−40/1.98/2.97 | 1.125 V | 1.123 V | 0.332 V | 2131 Ω | 2110 Ω | 2.81 | −66 % |
| | 1.25 V | 1.248 V | 0.315 V | 1491 Ω | 1482 Ω | 0.976 | +1.8 % |
| | 1.375 V | 1.374 V | **0.954 V** | 1126 Ω | 1121 Ω | 3.70 | −60 % |

Every `gctl` reading in this table misses 1 ± 1 %, so none of these
impedances is a qualified measurement. The operating points were reached
through `true_gmin_stepping`. Whether the large V_OD readings are a real
second operating point or a solver artefact is not established here.

### E6 over G75

Achieved V_OS:

| VCMREF asked | V_OS reached | Readings outside 1.125–1.375 V |
|---:|---:|---:|
| 1.125 V | 1.112–1.124 V | 150 / 150 (all 1–13 mV below the window edge) |
| 1.25 V | 1.237–1.461 V | 2 / 150 (`ss`/−40/1.62/2.97) |
| 1.375 V | 1.361–1.462 V | 2 / 150 (`ss`/−40/1.62/2.97) |

Grades against the provisional limits (450 readings each):

| Figure | Below 2 kΩ target | Below 1 kΩ fallback | Observed |
|---|---:|---:|---:|
| resistive part `rout` | 24 (6 conditions) | 0 | 1.02–12.4 kΩ |
| magnitude at 1 MHz `zout` | 34 (10 conditions) | 0 | 1.01–7.5 kΩ |

| 2 kΩ control | Readings missing its band | Conditions |
|---|---:|---:|
| added admittance `gctl`, 1 ± 1 % | 78 / 450 | 21 of 75, mostly at 1.62 V VCCD or 2.97 V VDDIO |
| recovered impedance `dctl`, ± 5 % | 12 / 450 | 3 of 75 (`ss`/−40/1.62/2.97, `sf`/−40/1.98/2.97, `fs`/125/1.62/3.63) |

The impedance counts include readings whose control misses. No row is closed.

## Addendum — 2026-12-29: why the E6 controls missed, and the qualified bench (#372)

**Nothing above this section has been rewritten.** Simulated, not measured.
The bench changed (deck, request, controls); no device size, bias, schematic
or spec row did, and `GCTL_TOL` (1 %) and `DCTL_TOL` (5 %) are unchanged.
The previous grid (`klt-sim-a50e8d103d92`) is kept under
`results/issue-335-final/`.

### Two causes

Probes: local, ngspice 47, single conditions.

**1. Bench construction (the marginal `gctl` misses).** `RCTL` was in the DC
circuit, so the reading and the control were taken at different device bias,
and the driver's own change in admittance was counted as error in the added
2 kΩ. With the 2 kΩ in the AC analysis only (`ac=2000`, on a second instance
with the same DC circuit), `gctl` reads 1.000 to within 0.1 % and `dctl`
under 0.03 % at `sf`/−40 °C/1.98 V/2.97 V, including points where the old
bench missed.

**2. Solver behaviour (the large misses, V_OD 0.85–0.95 V, V_OS 1.461 V).**
The `.op` of some conditions ends away from any equilibrium of the circuit,
through true gmin stepping or ngspice's transient-op fallback, and `klt sim`
reports the step `ok` (klayout-tools#11993). Evidence:

| Start of a 20 ms transient | `sf`/−40/1.98/2.97, VCMREF 1.375 V: OUTP / OUTN | `ss`/−40/1.62/2.97, VCMREF 1.25 V: OUTP / OUTN |
|---|---|---|
| supplies ramped from 0 | 1.5377 / 1.2085 V | 1.4148 / 1.0829 V |
| the large-V_OD state (OUTP 1.87, OUTN 0.877, TOP 2.62 V) as `.ic` | 1.5377 / 1.2085 V | 1.4148 / 1.0829 V |

Both starts end on one point, V_OD 0.329 V and 0.332 V. The 0.85–1.0 V V_OD
and 1.46 V V_OS readings are therefore **solver artefacts**, not a second
operating point, at these two conditions.

### The bench now

- `.nodeset` seeds the DC solve near the settled point, the same guess at
  every condition. Tighter tolerances (`reltol=1e-4`, `itl1=1000`) were tried
  first and still left `ss`/−40/1.62/2.97 off equilibrium, so solver options
  stay at their defaults.
- Controls per reading: `gctl`, `dctl` (bands unchanged), `ref` (the reduction
  applied to a known 2 kΩ, ±0.1 %) and `settle` (maximum |ΔV_OD| + |ΔV_OS|
  between the AC bias and the samples of a separate 20 µs transient, ≤ 5 mV).
  A numeric reading from a gradable solve is *qualified* when all four pass.
- `ref` exists because `gctl` and `dctl` are differences in which the load
  cancels: they cannot see a load left in the reduction. `settle` exists
  because two instances on the same wrong point agree with each other.

Negative controls (`gen_zout_request.py --negctl DIR`, then
`klt sim DIR/<name>.json --backend local --timeout-s 600`), all at
`sf`/−40/1.98/2.97; reports under `results/issue-372/`:

| Deliberate fault | Rejected by | Reading | Others |
|---|---|---|---|
| inserted resistance 2.2 kΩ, 2 kΩ removed (`wrong-rctl`) | `gctl`, `dctl` | `gctl` 0.909 | `ref`, `settle` pass |
| 100 Ω load left in the reduction (`load-kept`) | `ref` | −95 % | `gctl`, `dctl`, `settle` pass |
| no `.nodeset` (`no-nodeset`) | `settle` | 28–33 mV | `gctl`, `dctl`, `ref` pass |

### AC operating point and solve qualification (review of #378)

The revised deck saves the operating point ngspice uses for each AC
linearisation (`.option keepopinfo`). Its V_OD and V_OS observers read that
point. At each transient sample the bench compares both voltages with that AC
bias and grades the largest sum of absolute differences over 20 µs against
the existing 5 mV limit.

At `sf`/−40 °C/1.98 V/2.97 V without the nodeset, a diagnostic standalone
`.op` at VCMREF 1.125 V gives V_OD **1.054208 V** in state 1. The following
AC analysis uses **0.331849 V**. The maximum transient deviation from the AC
bias is **724.384 mV**, so this reading fails the settle control. With the
nodeset in place, the same reading passes. The 2.2 kΩ insertion still fails
`gctl` and `dctl`, and retaining the 100 Ω load fails `ref`.
[No-nodeset replay](results/issue-372/ac-bias/negctl-no-nodeset.json.gz) ·
[Wrong insertion](results/issue-372/ac-bias/negctl-wrong-rctl.json.gz) ·
[Load retained](results/issue-372/ac-bias/negctl-load-kept.json.gz)

These single-condition simulations used klt 0.10.0 and ngspice 47. Each
cell below gives qualified readings / 6, followed by the qualified counts
below 2 kΩ and below 1 kΩ.

| Condition and grading | Resistive part | 1 MHz magnitude |
|---|---|---|
| [`tt`/27 °C/1.80 V/3.30 V](results/issue-372/ac-bias/nominal.json.gz) | 6/6, 0, 0 | 6/6, 0, 0 |
| [`sf`/−40 °C/1.98 V/2.97 V](results/issue-372/ac-bias/sf.json.gz) | 6/6, 4, 0 | 6/6, 4, 0 |
| [Same `sf` corner with `--fail-on-diagnostic nonconvergence`](results/issue-372/ac-bias/sf-strict.json.gz) | 0/6, 0, 0 | 0/6, 0, 0 |

Both `sf` reports retain identical measurement cards. In the strict run,
klt grades the solve `inconclusive`, which disqualifies all six readings
per figure even though each bench control passed. The ordinary run grades
the corner `fail` on the four qualified target misses per figure.

The corrected G75 fleet run and its 450-reading tallies are pending. E6
remains open. The preceding G75 report and receipt are archived in
[issue-335-final](results/issue-335-final/).

### G75 fleet run of the corrected bench (2026-12-29)

This supersedes the "pending" note above. Simulated, not measured. Fleet job
`klt-sim-51de1af27e0d` (ngspice 47, runner klt 0.10.9), submitted with
`--wait-for-capacity 600` and no other override of `request.json`.
[Report](results/report.json.gz) · [receipt](results/batch-receipt.json)

All 75 conditions returned (65 `pass`, 10 `fail`, 0 errored, 0
inconclusive).

| Figure | Qualified / 450 | Qualified below 2 kΩ | Qualified below 1 kΩ | Qualified minimum |
|---|---|---|---|---|
| `rout` (resistive part) | 444 | 20 | 0 | 1126.025 Ω |
| `zout` (1 MHz magnitude) | 444 | 30 | 0 | 1121.031 Ω |

`gctl`, `dctl` and `ref` pass at every reading. The 6 unqualified readings per
figure fail `settle` only, in both data states:

| Condition | VCMREF points | V_OD at the AC point | `settle` (limit 5 mV) |
|---|---|---|---|
| `ss`/−40 °C/1.98 V/2.97 V | 1.125 V | 1.004 V | 22 mV |
| `sf`/−40 °C/1.62 V/2.97 V | 1.125 V | 1.040 V | 31 mV |
| `sf`/−40 °C/1.62 V/2.97 V | 1.375 V | 0.966 V | 638 mV |

The saved AC bias and the separate transient disagree by more than 5 mV at
these readings. At `sf`/−40 °C/1.62 V/2.97 V with VCMREF 1.375 V in state 1,
the AC bias has V_OD 0.9655707 V. The transient replay has V_OD 0.330402 V at
both the first sample and 20 µs. The sum of the V_OD and V_OS differences
is already 637.559 mV at the first sample. The six impedances per figure
are excluded from all E6 grades. The stability of the high-bias point at
either corner remains open and requires a transient initialized from that
point. [Review replay](https://github.com/2AMLogic/sky130-lvds-tx/pull/378#issuecomment-8194398555)

At `ss`/−40 °C/1.62 V/2.97 V, where the previous grid read V_OS 1.461 V and
V_OD 0.850 V, this run reads 1.374 V and 0.330 V at VCMREF 1.375 V and
`settle` passes. **E6 remains open** with six unqualified readings per figure
and qualified readings below the 2 kΩ target.

### Correction -- 2026-12-29: load, start state and settling time of the historical points (review of #378)

Simulated, not measured. This corrects the 20 ms table under "Two causes"
above; that text is left as written.

- **Load.** The end points given there, V_OD 0.329 V and 0.332 V, match the
  historical AC solves with the control shunt open. The high-V_OD readings in
  the two tabled states were not recorded that way. Each step's predecessor had
  set both `RCTL` to 2 kΩ and the next `op` step altered only VCMREF, so
  `op_mid` and `op_hi` were solved with the 2 kΩ shunts (and the 100 Ω loads)
  connected.
- **Start state.** The replay below starts from all 97 circuit-node voltages
  saved at the recorded step, VCMFB included, with those loads connected.
- **Settling time.** The high swing is not gone after 20 ms at `sf`.

| Historical condition, data state 1 | Step | Initial V_OD | V_OD at 20 ms | Later |
|---|---|---:|---:|---|
| `ss`/−40 °C/1.62/2.97 V, VCMREF 1.25 V | `op_mid` | 0.849623 V | 0.316177 V | not run |
| `sf`/−40 °C/1.98/2.97 V, VCMREF 1.375 V | `op_hi` | 0.954492 V | 0.674616 V | 0.313708 V at 40, 60 and 120 ms |

The maximum timestep was 5 µs. At `sf`, 1 µs gave 0.674625 V at 20 ms, within
10 µV of the 5 µs value.

This supports calling the recorded high readings non-equilibrium points: the
circuit leaves them with the recorded load connected. It also shows that the
elevated swing can persist for tens of milliseconds. The replay covers these
two states only; it says nothing about the two conditions left unqualified in
the corrected G75 run.

Testbench: [replay_historical_op.py](replay_historical_op.py)
(`replay_historical_op.py <new empty directory>`; klt `--backend local`,
ngspice 47, historical deck and request from commit `7ee329f`).

## Addendum — 2026-12-29, E7 operating-point qualification (#375)

The first two simulations used the final 12 pF driver (`4bb17385ec8a`),
the original shorts and the original solver settings. Every original card in
both replays equals its value in the [previous fleet report](results/report-short.json.gz)
at the precision ngspice printed. Each of the ten instances at each corner
passed its voltage and current hold checks. The table shows `pn1`.

| Process at −40 °C, VCCD / VDDIO | OUTP (V) | VCMFB (V) | Main TOP (V) | Maximum node movement (mV) | Maximum short-current change (µA) |
|---|---:|---:|---:|---:|---:|
| [sf, 1.62 / 2.97 V](results/issue-375/sf.json.gz) | 1.248224 | 1.159468 | 1.749614 | 2.524 | 0.0213 |
| [ss, 1.98 / 2.97 V](results/issue-375/ss.json.gz) | 1.248788 | 1.271300 | 1.822219 | 0.272 | 0.00183 |

The 2.624 V observation belongs to the [#335 report](results/issue-335/report-short.json.gz)
on `f478e74d71d6`. Its classification remains open. The archive contains
neither a rawfile nor the complete node state. A local ngspice 47 replay
substituted `git show f812cc3:design/driver/driver.spice` in the E7 deck,
used the same PDK, temperature and initialization, altered both supplies,
and ran `op`. At `ss` it returned OUTP 1.401114 V, VCMFB 2.934618 V and TOP
2.525391 V. The recorded values were 1.777899, 1.786521 and 2.624363 V.
At `sf` the replay timed out (600 s) during transient OP recovery.
Neither replay establishes the stability of the archived high-stress state.

### Hold and tolerance

After recording the `short` operating point, the request holds all sources,
shorts and loads constant for 60 ms with a maximum step of 20 µs. Every
sample, including the transient's initial solution, is compared to the
saved **graded** OP plot. Each `settle_<instance>` is the largest absolute
voltage change at any of the 43 distinct MOS terminal nodes outside ground,
the supply rails and ideal VCMREF. These include body nodes and disabled
slices. Each shunt pad pin follows its output through a 0 V ammeter.
Each `settle_i_<instance>` compares signed current through the short ammeter. A different transient start flags the point even
if the transient then stays stationary. The 60 ms observation extends past
the 40 ms relaxation seen in the historical E6 replay. The 20 µs step cap
also resolved the slow well recovery in the #340 DC hold. The verdict covers
the samples in this interval. D2 small-signal stability has its own AC bench.

The 5 mV per-node budget comes from the earlier E6 control and is one tenth
of the 50 mV E3/E4 change allowance. It bounds the change in a terminal
difference by 10 mV (about 0.5% of the 1.98 V thin-oxide limit). Using the
same budget across the nominal 100 Ω termination gives a 50 µA current
budget, about 0.42% of the tighter 12 mA E7 limit. These budgets apply to
all corners and faults, including partner-open shorts. They grade movement,
separately from the original electrical limits.

To reproduce the two single-condition probes, run
`python3 sim/driver-zout-short/probe_equilibrium.py <directory>`, then
`klt sim <directory>/sf/probe.json --backend local` and the same command
with `ss/probe.json`. The full G75 request is `request-short.json`.

The [oversized-XMPS control with the hold](results/issue-375/negctl-xmps.json.gz)
qualifies all ten instances at nominal. Its `pg1` short carries 28.43927 mA
against 24 mA and `pn1` carries 13.14376 mA against 12 mA. Both remain
electrical failures after qualification. Reproduce with
`klt sim sim/driver-zout-short/negctl/request-negctl.json --backend local`.

### Local G75 replay

All **750/750** short-instance operating points qualified at **75/75**
conditions. All 19,500 voltage and 2,250 current readings matched the
previous fleet report at its recorded precision. The largest node movement
was 2.524161 mV at the first cold probe (`pn1`, `sf`, −40 °C, 1.62 / 2.97 V).
The largest change in signed short current was 1.129301 µA (`no1`, `sf`,
−40 °C, 1.62 / 3.63 V). All 75 conditions reported DC homotopy recovery,
including 36 with a nonconvergence warning. Each completed the 60 ms hold.

All 750 short-current grades pass, as do all load-kept stress readings.
Partner-open thin-oxide stress still fails at all 75 conditions, with 300
nMOS and 450 pMOS terminal-pair limits exceeded. These failures account
for the E7 report's overall `fail` status. The known partner-open fault
remains the only electrical failure in this grid.
[Local G75 report](results/issue-375/local-g75.json.gz) ·
[Qualified counts and extrema](../driver-characterization/RECORD.md#addendum--g75-operating-point-qualification-375)

The replay used klt 0.10.0, ngspice 47, pinned sky130A `f6eeac7dad08` and
four local workers. From the repository root, run

```sh
klt sim sim/driver-zout-short/request-short.json --backend local-parallel --max-workers 4 \
  --report-out sim/driver-zout-short/results/issue-375/local-g75.json.gz
```

The two G75 fleet submissions stopped before input upload because the
`batch-runner-submit` AWS profile was unavailable. Both fleet reruns and
their receipts remain open. [Fleet commands and handoff](https://github.com/2AMLogic/sky130-lvds-tx/issues/375#issuecomment-8202585593)
