# CMFB loop-gain record — spec row D2, loop phase margin

**Simulated, not measured.** No silicon exists. Every number below is an
ngspice small-signal or transient result at **schematic level**, against the
**PROPOSED** spec (`spec/target-spec.md` is a proposal, not a ratified
datasheet). The external bias, reference and injection sources are **ideal**,
as `DR-007` requires every ideal source to be labelled.

**This bench closes no spec row.** Row D2 is *statistical*: the spec requires
G75 **plus** a local-mismatch Monte Carlo, and its common-mode half must hold
at every D3 pre-emphasis setting. What follows is the deterministic G75
evidence for the loop's phase margin at one bias setting (pre-emphasis off,
driver enabled), in both static data states, and nothing more. The Monte
Carlo half is not run, the pre-emphasis settings are not graded, and nothing
here is post-layout.

**It changes no device size, bias or schematic.** The committed `driver` is
read by path; the loop is cut in a generated copy that the test suite holds to
that committed netlist. A miss is recorded as a miss.

## Headline

**The nominal loop is unstable.** At `tt` / 27 °C / 1.80 V / 3.30 V both data
states have −50.5° phase margin and −14.9 dB gain margin. The open loop crosses
−180° at 70.7 MHz and reaches unity gain at 155.8 MHz. A +20 mV reference
step produces 1.70 V peak-to-peak late ripple. The corrected mean-crossing
count gives 90 MHz over 190–240 ns. The AC and transient results agree on
instability. The two frequencies describe different measurements.

The grid covers **75 distinct G75 conditions** in both static data states.
The AC probe's V_OS readings fall inside the DC regulation band in both
states throughout this run. Of the 75 conditions, 74 miss the 45° threshold
and one has no phase-margin measurement.
The lowest qualified margin is **-66.2°** at `ss/-40C/1.98/2.97`.

At `ss/−40C/1.62/2.97`, ngspice exited 0 and each injection pass returned
451 frequency samples. This probe solve reported V_OS of 1.2871 V and
1.2845 V for states 1 and 0. The [driver DC rerun on the same DUT](../driver-dc/RECORD.md#addendum-2026-12-25--g75-rerun-on-the-merged-166-driver)
reported 1.3680 V and 1.3744 V, outside the regulation band, and its
single-condition repeat reproduced the miss. Issue #340 tracks the
high-current DC operating point and whether startup can reach it.
The return ratio was already −23.9 dB at 1 Hz and had no falling 0 dB crossing
through 1 GHz in either state. The raw report gives `no_falling_unity_crossing`.
That condition has no numeric phase margin and is excluded from the worst-point
selection. The raw report also flags dynamic gmin stepping at 36 conditions.
The summary records each corner's klt status, AC solve qualification and
diagnostics.

> **Annotation (2026-12-26, #339; extended 2026-12-27).** Everything from here to the first
> `## Addendum` heading is the record of the **uncompensated** driver
> (`design/driver/driver.spice` sha256 `f478e74d…d6811`) and stays as written.
> The driver has since been compensated (sha256 `5a308c39…c7a75`); the
> compensated loop's evidence, and the pole-by-pole account of why this
> record's loop rang, are in the
> [addendum of 2026-12-26](#addendum--2026-12-26-the-compensated-loop-339) at
> the end of this file. On that netlist the nominal loop had 55.7° of phase
> margin in both states, and 72 of the 75 G75 conditions passed 45° (the three
> `fs` / 3.63 V conditions missed by under 0.7°). The **final** driver
> (sha256 `4bb17385…261a`, the same OTA with a smaller `VCMFB` capacitor)
> passes **75 of 75**, lowest margin 45.45°, and its closed-loop step is
> gradable in a 1 µs deck: the
> [addendum of 2026-12-27](#addendum--2026-12-27-the-final-capacitor-and-a-gradable-step-339).

## Method

### Where the loop is cut, and how the DUT is reached

The loop runs `VCMFB` (the error amplifier's output) → `NG` (the `drv_sel`
pass gate) → the slice tail sink `XMNS` → `OUTP`/`OUTN` → the sense resistors
`XRS1`/`XRS2` → `VCMS` → the amplifier (`XM1`/`XM2`, `XML1`/`XML2`) →
`VCMFB`. Of these only `OUTP`/`OUTN` are pins of `driver`, and no injection at
a pin breaks the loop: a step on `VCMREF` measures the closed-loop response,
and the loop gain cannot be recovered from it without assuming both amplifier
inputs match at every frequency, which the compensation capacitor on `VCMFB`
alone breaks.

So the bench simulates a **probe driver**. `gen_probe.py` reads
`design/driver/driver.spice` by path and writes
`driver_cmfb_probe.spice`, in which that one net is split at its single cut
point into `VCMFB_A` (the amplifier output: `XM2`, `XML2`, `XCC`) and
`VCMFB_B` (the `VCMFB` pin of the three `drv_sel` calls), and `VCMFB_A`,
`VCMFB_B` and the sense node `VCMS` are appended to the port list. Nothing
else differs. The generator refuses a driver in which any other element ties
`VCMFB`, in which a `BREAK` entry no longer does, or in which `VCMFB` has
moved to another node; `unsplit()` reverses the edit; `test_gen_probe.py`
requires the reversal to reproduce the committed bytes and the committed probe
to equal a fresh generation. The AC entry point, `run-ac.sh`, recomputes this
comparison against the current driver before passing the request to `klt sim`.
If the driver changes, regenerate the probe with `python3 gen_probe.py` in
this directory. CI exercises the freshness check and the record reducer.

### The injection: Middlebrook / Tian double injection

Per instance `VINJ` is a 0 V source bridging the cut (+ on `VCMFB_A`, − on
`VCMFB_B`) and `IINJ` a 0 A source driving the load node `VCMFB_B`. Two AC
passes at the same operating point set one of them to unit AC each — the
voltage pass and the current pass — and `klt sim` forms, per frequency,
`x = −v(VCMFB_B)`, `y = i(VINJ) + 1`, `T = 1/(x + y) − 1`: the Tian return
ratio `(Tv·Ti − 1)/(Tv + Ti + 2)` of `Tv = −v(VCMFB_A)/v(VCMFB_B)` and
`Ti = −i(VINJ)/(i(VINJ) + 1)`, which is exact whatever the impedances on the
two sides of the cut are.

Why both injections: neither alone is exact here. Re-derived from the kept
rawfiles of the local nominal run (`summarize.py --bode`), the voltage
injection alone never falls through 0 dB inside the sweep — 22.2 dB at
100 MHz, still +0.9 dB at 1 GHz — because both sides of the cut are
capacitive (the amplifier's output, its output resistance in parallel with the
MOS capacitor `XCC`, and the pass-gate gates), so on its own it reports no
crossover at all; the current injection alone reads a "DC gain" of 190 dB and
a phase margin of −60.7°. The Tian combination reproduces klt's `tian` scalars
to every printed digit from the same rawfiles.

Sign convention: `T` is positive and real at low frequency (81.4 dB at 1 Hz,
phase 0.0°), the negative-feedback convention the margins assume. Phase margin
is `180° + ∠T` at the first falling 0 dB crossing; gain margin is
`−20·log10|T|` at the first downward −180° crossing, so a negative gain margin
means the phase is already past −180° while the gain is still above 0 dB.

The injection pair leaves every impedance on both sides of the cut connected,
so the DC operating point is the closed-loop one and no loading is removed;
the two passes differ only in which injection is active.

### The load, the stimulus, and what is and is not graded

| Item | Value | Why |
|---|---|---|
| Load | 100 Ω differential, 1.0 pF from each pad to ground, `pad_cell` on all four pads (`.include`d by path) | row E5's load, as the issue asks |
| `IREF` | 54.3 µA, one source per instance | the driver DC bench's frozen bias (`sim/driver-dc/RECORD.md`) |
| `VCMREF` | 1.25 V | the regulation target |
| `EN`, `EM0`, `EM1` | VCCD, 0 V, 0 V | driver enabled, pre-emphasis off: the same setting every committed driver bench grades |
| Data states | two instances, state 1 (side A gates low) and state 0 (side A gates high), each with its own injection pair and load | the loop gain is taken in both static data states; the instances share no signal node |
| `CXTRA` on `VCMS` | 0 F | the probe pin's only attachment; it becomes the negative control's extra capacitance |

**Graded:** the G75 grid (process `tt, ff, ss, sf, fs` × −40, 27, 125 °C × the
five zipped (VCCD, VDDIO) pairs), both data states, pre-emphasis off, driver
enabled, schematic level.

**Not graded, and not implied by anything below:** the D3 pre-emphasis
settings (raising `EM0`/`EM1` adds three slices to the loop's plant); `EN` low
(the loop is off, `NG` pulled to VSSIO); the Monte Carlo half of D2; post-layout
loop gain; and the two data rates — this is the small-signal loop at a static
data state, which has no bit rate in it, while a running lane's steering
switches make the plant periodically time-varying; the spec's "at both rates"
clause is about that transient half of D2, which this bench does not attempt.

**Model corners:** the poly sense resistors `XRS1`/`XRS2` stay at typical
across all five process sections (every `sky130.lib.spice` section includes
`res_typical__cap_typical`), as in every committed driver bench
(`sim/driver-characterization/RECORD.md`, gap 2). At the committed `L = 150 µm`
each is about 230 Ω/sq × 150 / 1.41 + end resistance ≈ 24.7 kΩ, 12.4 kΩ at
`VCMS`.

### How each condition is graded

The reducer keeps klt's aggregate corner status and qualifies the AC solve
using the engine exit code, both injection passes and the solver diagnostics.
An inconclusive solve, a failed injection pass or an engine or analysis error
leaves both states ungradable. Measurement-only errors leave the solve
qualified and their diagnostics appear in the summary.

On a qualified solve, a V_OS value outside 1.175–1.325 V marks the condition
out of regulation, even when a phase margin is unavailable. An in-band
state passes at 45° or above. A missing V_OS or a missing in-band phase
margin leaves that state ungradable. Ungraded observers such as gain margin
and phase crossover appear as unavailable when their crossing is absent.
Both states must pass for the condition to pass. The lowest margin used for
the transient cross-check comes from the conditions with qualified
in-regulation measurements in both states.

## Provenance

| Field | Value |
|---|---|
| Original DUT base commit | `e324dc37350ee060db03d80c8d257ad05dd64758` (`main` with PR #186 merged; the files below are content-hashed) |
| DUT netlist sha256 | `f478e74d71d625e560f0f289af3fac3681d5714233b1d2666e5ecefeaffd6811` (`design/driver/driver.spice`, read by `gen_probe.py` by path, never copied by hand) |
| Probe driver sha256 | `30059875c10431bab10f73e9e619b6702d2ccd7ec4b32d79f74b91281c3d4b75` (`driver_cmfb_probe.spice`, generated; differs from the DUT by the cut and three pins only) |
| Testbench sha256 | `c4c6eacb7f845ac28930ae91792a76c3dc5425d2adbce9b313ebb4fb0a9f74a8` (`cmfb_loop.spice`), `a8237cda0a72111428e21e01460e1e472c30f6adbc0c94a0e59e9052735084d4` (`cmfb_step.spice`) |
| Pad cell sha256 | `11be4ca2e27e2f1fa4968792dd61a3af6a8bad9f7f755e344a306ff54f18e116` (`design/pad_cell/pad_cell.spice`, `.include`d by path) |
| PDK | sky130A, open_pdks `f6eeac7dad085ffcc829ccfd721f7b4ce39edcf7` (`~/.ciel`) |
| Model library sha256 | `17c208a699228f5acb87bf59c09c22a4c4d3937b6766b4957737d34e8e075f64` (`sky130.lib.spice`) |
| Client for the grid, corrected steps and matched controls | `klt 0.9.2.dev111+g978f7464fae1`, KLayout 0.30.14 |
| Engine for these runs | ngspice 47, binary sha256 `ac0358a190b4e7349223b0d49eb2e090a5a832275146ff7fa679e878e9ad39eb` |
| ngspice init | `set wnflag=1`, `set num_threads=1`, declared in the requests |
| Backend | Local verification container, `local-parallel` with four workers for G75 and `local` for the steps and controls |

The original nominal AC run and Bode cross-check used
`klt 0.10.12.dev16+g9ff9a5764e1a` and ngspice 47 (binary sha256
`39ca1adb826660324c3626f72bd946ec40704f0f3fc8e243c623f76e24b3eee2`).
The initial grid submissions were refused for capacity. On 2026-12-26 the
verification container could not upload batch submission `klt-sim-520cdf258c6d`
because the `batch-runner-submit` profile was unavailable. The grid report
identifies the backend that produced these measurements.

Run from `sim/driver-cmfb/` with the PDK pin above and a Tian-capable `klt`.
The nominal request keeps both pass rawfiles. Expect exit 3 for the nominal
phase margin miss. Use the voltage-pass path from the report to find the
corner directory for the independent Bode reduction.

```sh
export PDK_ROOT="${PDK_ROOT:-$HOME/.ciel}"
out=$(mktemp -d)
./run-ac.sh request-nominal.json --backend local -o "$out/bode" --report-out "$out/nominal-local.json"
voltage_pass=$(jq -er '.corners[0].passes[0].raw' "$out/nominal-local.json")
python3 summarize.py --bode "$(dirname "$voltage_pass")"
```

Submit the grid on a batch-enabled host. The recorded grid returned exit 4
for the missing crossover and contains all 75 conditions.

```sh
./run-ac.sh request.json --backend batch --wait-for-capacity 600 --report-out "$out/report.json.gz"
```

On a simulation host the recorded grid command uses
`./run-ac.sh request.json --backend local-parallel --max-workers 4 --report-out "$out/report.json.gz"`.
Generate the second step request from the complete grid. Both step runs
then use the same deck and measurement windows.

```sh
python3 summarize.py "$out/report.json.gz" --worst-step-request "$out/request-step-worst.json"
python3 summarize.py --run-step request-step-nominal.json --report-out "$out/step-nominal-r2.json"
python3 summarize.py --run-step "$out/request-step-worst.json" --report-out "$out/step-worst.json"
./run-ac.sh request-posctl.json --backend local --report-out "$out/matched-positive.json"
./run-ac.sh request-negctl.json --backend local --report-out "$out/matched-negative.json"
```

Reproduce the tables from the committed reports below. Set `reports="$out"`
to reduce a fresh grid and its corresponding steps and controls, and then
drop `--step-deck`: the commands above run today's committed request, while
the committed reports of this section ran the archived 240 ns one. The reducer
refuses a step report whose `.timing.json` sidecar names other timing. The
sidecars of reports committed before 2026-12-27 were written afterwards, from
the request history recorded here.

```sh
reports=results
python3 summarize.py "$reports/report.json.gz" \
    --step "$reports/step-nominal-r2.json" --step "$reports/step-worst.json" \
    --step-deck results/issue-339/request-step-nominal.json \
    --negctl "$reports/matched-positive.json" --negctl "$reports/matched-negative.json" \
    --tables
```

The earlier `step-nominal-local.json` counted crossings in the first 50 ns.
The corrected record uses `step-nominal-r2.json`. The historical single-capacitor
experiments remain in `results/`. The matched pair below supplies the control.

## Results

The table shows both states' DC common mode and phase margin. The gain,
crossover frequencies, unity-gain phase and gain margin are for state 1.
`results/summary.json` carries the same quantities for state 0.

| Outcome at the condition | Conditions |
|---|---:|
| in regulation, phase margin ≥ 45° in both states (**pass**) | 0 |
| in regulation, phase margin < 45° in at least one state (**fail**) | 74 |
| DC common mode outside 1.175–1.325 V (**out of regulation**; margin shown, not counted as a pass) | 0 |
| inconclusive solve | 0 |
| solver error or missing required measurement | 1 |

| Condition | V_OS 1 / 0 (V) | T at 1 Hz (dB) | f_180 (MHz) | f_ug (MHz) | phase at f_ug (°) | PM state 1 (°) | PM state 0 (°) | GM (dB) | Outcome |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---|
| `tt/-40C/1.62/2.97` | 1.2484 / 1.2484 | 84.22 | 76.2 | 177.7 | -235.4 | -55.4 | -55.4 | -16.3 | fail |
| `tt/27C/1.62/2.97` | 1.2475 / 1.2475 | 78.11 | 71.1 | 149.3 | -229.7 | -49.7 | -49.7 | -13.8 | fail |
| `tt/125C/1.62/2.97` | 1.2456 / 1.2456 | 71.05 | 65.5 | 117.1 | -219.7 | -39.7 | -39.7 | -10.3 | fail |
| `tt/-40C/1.80/3.30` | 1.2467 / 1.2467 | 86.27 | 74.5 | 184.4 | -236.5 | -56.5 | -56.5 | -17.6 | fail |
| `tt/27C/1.80/3.30` | 1.2454 / 1.2454 | 81.44 | 70.7 | 155.8 | -230.5 | -50.5 | -50.5 | -14.9 | fail |
| `tt/125C/1.80/3.30` | 1.2429 / 1.2429 | 75.13 | 65.3 | 125.0 | -222.8 | -42.8 | -42.8 | -11.8 | fail |
| `tt/-40C/1.98/3.63` | 1.2452 / 1.2452 | 87.86 | 73.8 | 184.2 | -235.6 | -55.6 | -55.6 | -17.7 | fail |
| `tt/27C/1.98/3.63` | 1.2436 / 1.2436 | 82.81 | 71.5 | 155.9 | -229.1 | -49.1 | -49.1 | -14.6 | fail |
| `tt/125C/1.98/3.63` | 1.2407 / 1.2407 | 75.81 | 68.1 | 125.3 | -219.5 | -39.5 | -39.5 | -11.0 | fail |
| `tt/-40C/1.62/3.63` | 1.2453 / 1.2453 | 87.99 | 75.4 | 180.3 | -233.0 | -53.0 | -53.0 | -16.7 | fail |
| `tt/27C/1.62/3.63` | 1.2437 / 1.2437 | 81.73 | 71.5 | 151.3 | -227.1 | -47.1 | -47.1 | -14.0 | fail |
| `tt/125C/1.62/3.63` | 1.2408 / 1.2408 | 74.16 | 66.7 | 117.9 | -216.9 | -36.9 | -36.9 | -10.1 | fail |
| `tt/-40C/1.98/2.97` | 1.2484 / 1.2484 | 83.87 | 74.3 | 181.1 | -238.1 | -58.1 | -58.1 | -17.4 | fail |
| `tt/27C/1.98/2.97` | 1.2474 / 1.2474 | 78.90 | 70.8 | 153.0 | -231.6 | -51.6 | -51.6 | -14.5 | fail |
| `tt/125C/1.98/2.97` | 1.2454 / 1.2454 | 72.31 | 66.5 | 122.9 | -221.9 | -41.9 | -41.9 | -11.0 | fail |
| `ff/-40C/1.62/2.97` | 1.2477 / 1.2477 | 82.68 | 82.2 | 190.4 | -232.6 | -52.6 | -52.6 | -16.1 | fail |
| `ff/27C/1.62/2.97` | 1.2465 / 1.2465 | 77.98 | 76.8 | 161.3 | -227.7 | -47.7 | -47.7 | -13.8 | fail |
| `ff/125C/1.62/2.97` | 1.2441 / 1.2441 | 71.90 | 70.0 | 129.8 | -220.6 | -40.6 | -40.6 | -11.1 | fail |
| `ff/-40C/1.80/3.30` | 1.2460 / 1.2460 | 85.03 | 81.2 | 193.4 | -232.2 | -52.2 | -52.2 | -16.6 | fail |
| `ff/27C/1.80/3.30` | 1.2445 / 1.2445 | 80.65 | 76.0 | 164.0 | -227.8 | -47.8 | -47.8 | -14.4 | fail |
| `ff/125C/1.80/3.30` | 1.2416 / 1.2416 | 74.71 | 69.9 | 133.7 | -221.6 | -41.6 | -41.6 | -11.8 | fail |
| `ff/-40C/1.98/3.63` | 1.2446 / 1.2446 | 86.09 | 82.5 | 191.7 | -230.2 | -50.2 | -50.2 | -16.0 | fail |
| `ff/27C/1.98/3.63` | 1.2428 / 1.2428 | 81.27 | 79.1 | 162.1 | -224.1 | -44.1 | -44.1 | -13.3 | fail |
| `ff/125C/1.98/3.63` | 1.2395 / 1.2395 | 74.73 | 74.0 | 131.2 | -216.1 | -36.1 | -36.1 | -10.2 | fail |
| `ff/-40C/1.62/3.63` | 1.2446 / 1.2446 | 86.19 | 80.8 | 193.2 | -231.6 | -51.6 | -51.6 | -16.6 | fail |
| `ff/27C/1.62/3.63` | 1.2428 / 1.2428 | 81.54 | 76.4 | 163.7 | -226.7 | -46.7 | -46.7 | -14.2 | fail |
| `ff/125C/1.62/3.63` | 1.2396 / 1.2396 | 75.16 | 70.3 | 131.3 | -219.3 | -39.3 | -39.3 | -11.3 | fail |
| `ff/-40C/1.98/2.97` | 1.2477 / 1.2477 | 82.55 | 83.2 | 188.8 | -231.5 | -51.5 | -51.5 | -15.6 | fail |
| `ff/27C/1.98/2.97` | 1.2464 / 1.2464 | 77.83 | 78.8 | 159.5 | -225.3 | -45.3 | -45.3 | -13.1 | fail |
| `ff/125C/1.98/2.97` | 1.2440 / 1.2440 | 71.57 | 73.0 | 128.9 | -217.3 | -37.3 | -37.3 | -10.1 | fail |
| `ss/-40C/1.62/2.97` | 1.2871 / 1.2845 | -23.92 | 460.6 | n/a | n/a | n/a | n/a | 101.1 | error (measurement, nonconvergence, missing pm_1, missing pm_0) |
| `ss/27C/1.62/2.97` | 1.2485 / 1.2485 | 77.00 | 63.9 | 134.5 | -232.8 | -52.8 | -52.8 | -13.9 | fail |
| `ss/125C/1.62/2.97` | 1.2471 / 1.2471 | 68.45 | 59.1 | 101.6 | -219.0 | -39.0 | -39.0 | -9.5 | fail |
| `ss/-40C/1.80/3.30` | 1.2474 / 1.2474 | 91.56 | 67.1 | 173.1 | -241.1 | -61.1 | -61.1 | -18.6 | fail |
| `ss/27C/1.80/3.30` | 1.2463 / 1.2463 | 81.96 | 64.2 | 146.2 | -235.0 | -55.0 | -55.0 | -15.7 | fail |
| `ss/125C/1.80/3.30` | 1.2443 / 1.2443 | 74.76 | 60.0 | 115.1 | -224.4 | -44.4 | -44.4 | -11.8 | fail |
| `ss/-40C/1.98/3.63` | 1.2459 / 1.2459 | 89.54 | 65.1 | 175.3 | -240.8 | -60.8 | -60.8 | -19.6 | fail |
| `ss/27C/1.98/3.63` | 1.2445 / 1.2445 | 84.09 | 63.7 | 148.4 | -234.5 | -54.5 | -54.5 | -16.2 | fail |
| `ss/125C/1.98/3.63` | 1.2419 / 1.2419 | 76.64 | 61.3 | 119.0 | -224.4 | -44.4 | -44.4 | -12.1 | fail |
| `ss/-40C/1.62/3.63` | 1.2459 / 1.2459 | 86.12 | 69.2 | 164.6 | -234.3 | -54.3 | -54.3 | -16.7 | fail |
| `ss/27C/1.62/3.63` | 1.2446 / 1.2446 | 80.39 | 65.6 | 136.2 | -227.4 | -47.4 | -47.4 | -13.6 | fail |
| `ss/125C/1.62/3.63` | 1.2422 / 1.2422 | 71.20 | 61.5 | 101.8 | -213.4 | -33.4 | -33.4 | -8.8 | fail |
| `ss/-40C/1.98/2.97` | 1.2491 / 1.2491 | 85.14 | 64.7 | 171.6 | -246.2 | -66.2 | -66.2 | -19.5 | fail |
| `ss/27C/1.98/2.97` | 1.2484 / 1.2484 | 79.69 | 62.2 | 144.8 | -239.5 | -59.5 | -59.5 | -16.3 | fail |
| `ss/125C/1.98/2.97` | 1.2469 / 1.2469 | 72.75 | 58.8 | 116.2 | -229.0 | -49.0 | -49.0 | -12.4 | fail |
| `sf/-40C/1.62/2.97` | 1.2487 / 1.2487 | 83.85 | 77.5 | 194.4 | -239.2 | -59.2 | -59.2 | -18.3 | fail |
| `sf/27C/1.62/2.97` | 1.2479 / 1.2479 | 79.13 | 72.8 | 165.4 | -234.2 | -54.2 | -54.2 | -15.9 | fail |
| `sf/125C/1.62/2.97` | 1.2461 / 1.2461 | 72.31 | 67.8 | 132.8 | -225.5 | -45.5 | -45.5 | -12.5 | fail |
| `sf/-40C/1.80/3.30` | 1.2470 / 1.2470 | 91.26 | 75.2 | 197.5 | -239.4 | -59.4 | -59.4 | -19.3 | fail |
| `sf/27C/1.80/3.30` | 1.2458 / 1.2458 | 82.76 | 71.4 | 167.8 | -234.6 | -54.6 | -54.6 | -16.6 | fail |
| `sf/125C/1.80/3.30` | 1.2435 / 1.2435 | 75.69 | 67.8 | 135.9 | -226.0 | -46.0 | -46.0 | -13.0 | fail |
| `sf/-40C/1.98/3.63` | 1.2456 / 1.2456 | 88.95 | 75.7 | 197.3 | -238.7 | -58.7 | -58.7 | -19.0 | fail |
| `sf/27C/1.98/3.63` | 1.2441 / 1.2441 | 82.90 | 75.1 | 165.9 | -230.4 | -50.4 | -50.4 | -15.2 | fail |
| `sf/125C/1.98/3.63` | 1.2413 / 1.2413 | 75.49 | 72.0 | 133.3 | -220.2 | -40.2 | -40.2 | -11.3 | fail |
| `sf/-40C/1.62/3.63` | 1.2456 / 1.2456 | 87.69 | 76.1 | 197.4 | -238.1 | -58.1 | -58.1 | -18.8 | fail |
| `sf/27C/1.62/3.63` | 1.2441 / 1.2441 | 82.93 | 72.3 | 167.9 | -233.1 | -53.1 | -53.1 | -16.3 | fail |
| `sf/125C/1.62/3.63` | 1.2414 / 1.2414 | 76.00 | 68.0 | 134.6 | -224.2 | -44.2 | -44.2 | -12.7 | fail |
| `sf/-40C/1.98/2.97` | 1.2487 / 1.2487 | 85.57 | 75.8 | 194.5 | -240.5 | -60.5 | -60.5 | -18.9 | fail |
| `sf/27C/1.98/2.97` | 1.2478 / 1.2478 | 79.44 | 74.6 | 163.4 | -232.0 | -52.0 | -52.0 | -15.1 | fail |
| `sf/125C/1.98/2.97` | 1.2460 / 1.2460 | 72.22 | 71.0 | 131.0 | -221.4 | -41.4 | -41.4 | -11.2 | fail |
| `fs/-40C/1.62/2.97` | 1.2481 / 1.2481 | 80.78 | 69.6 | 154.9 | -233.9 | -53.9 | -53.9 | -14.8 | fail |
| `fs/27C/1.62/2.97` | 1.2471 / 1.2471 | 75.39 | 64.6 | 127.4 | -226.7 | -46.7 | -46.7 | -12.2 | fail |
| `fs/125C/1.62/2.97` | 1.2452 / 1.2452 | 67.20 | 58.5 | 95.2 | -213.9 | -33.9 | -33.9 | -8.3 | fail |
| `fs/-40C/1.80/3.30` | 1.2464 / 1.2464 | 84.26 | 71.1 | 166.9 | -233.2 | -53.2 | -53.2 | -16.0 | fail |
| `fs/27C/1.80/3.30` | 1.2450 / 1.2450 | 79.83 | 66.5 | 141.1 | -228.6 | -48.6 | -48.6 | -13.8 | fail |
| `fs/125C/1.80/3.30` | 1.2423 / 1.2423 | 73.32 | 60.6 | 111.3 | -220.1 | -40.1 | -40.1 | -10.7 | fail |
| `fs/-40C/1.98/3.63` | 1.2449 / 1.2449 | 86.30 | 70.9 | 169.1 | -231.5 | -51.5 | -51.5 | -16.3 | fail |
| `fs/27C/1.98/3.63` | 1.2431 / 1.2431 | 81.97 | 66.6 | 143.9 | -227.7 | -47.7 | -47.7 | -14.2 | fail |
| `fs/125C/1.98/3.63` | 1.2400 / 1.2400 | 75.43 | 61.9 | 116.2 | -220.4 | -40.4 | -40.4 | -11.2 | fail |
| `fs/-40C/1.62/3.63` | 1.2449 / 1.2449 | 84.33 | 71.6 | 157.9 | -227.4 | -47.4 | -47.4 | -14.6 | fail |
| `fs/27C/1.62/3.63` | 1.2432 / 1.2432 | 78.57 | 67.4 | 129.3 | -220.4 | -40.4 | -40.4 | -11.6 | fail |
| `fs/125C/1.62/3.63` | 1.2403 / 1.2403 | 69.64 | 61.7 | 95.4 | -207.7 | -27.7 | -27.7 | -7.4 | fail |
| `fs/-40C/1.98/2.97` | 1.2481 / 1.2481 | 82.16 | 69.3 | 164.7 | -237.7 | -57.7 | -57.7 | -16.3 | fail |
| `fs/27C/1.98/2.97` | 1.2470 / 1.2470 | 77.83 | 64.2 | 139.8 | -233.3 | -53.3 | -53.3 | -14.3 | fail |
| `fs/125C/1.98/2.97` | 1.2449 / 1.2449 | 71.78 | 58.9 | 113.2 | -225.7 | -45.7 | -45.7 | -11.6 | fail |

### The loop's shape at the nominal point

Re-derived from the kept rawfiles of the local run (`summarize.py --bode
<corner dir>`, which reproduces every `tian` scalar above to the printed
digit), state 1:

| f (Hz) | |T| (dB) | phase (°) |
|---:|---:|---:|
| 1 | 81.44 | -0.0 |
| 3.162 | 81.44 | -0.0 |
| 10 | 81.44 | -0.0 |
| 31.62 | 81.44 | -0.0 |
| 100 | 81.44 | -0.0 |
| 316.2 | 81.44 | -0.1 |
| 1000 | 81.44 | -0.3 |
| 3162 | 81.44 | -1.0 |
| 1e+04 | 81.43 | -3.1 |
| 3.162e+04 | 81.34 | -9.9 |
| 1e+05 | 80.50 | -29.6 |
| 3.162e+05 | 75.90 | -68.8 |
| 1e+06 | 65.08 | -106.7 |
| 3.162e+06 | 50.72 | -120.5 |
| 1e+07 | 37.54 | -120.6 |
| 3.162e+07 | 25.58 | -141.3 |
| 1e+08 | 8.93 | -201.4 |
| 3.162e+08 | -17.09 | -278.0 |
| 1e+09 | -51.34 | -360.0 |

The return ratio is flat at 81.4 dB up to about 30 kHz and then rolls off.
−29.6° at 100 kHz and −106.7° at 1 MHz put the first two poles near 200 kHz
and 2 MHz; the phase then holds at −120° from 3 to 10 MHz, which needs a zero
somewhere in that decade; and it falls through −201° at 100 MHz to −278° at
316 MHz, where a pole above 30 MHz takes the rest. With 81 dB of DC gain the
unity-gain crossing lands at 156 MHz, by which point the phase is −230°. The
bench does not locate the poles or the zero by node; that is the first task
of whoever reworks the compensation (#339).

The two nominal data states give the same margins at the precision shown.

## Cross-check: closed-loop step on VCMREF

`cmfb_step.spice` includes the committed `driver` by path, unmodified: the
loop is closed and the deck is the real circuit, which also checks that the
probe driver's cut did not alter the loop. `VCMREF` steps +20 mV at 20 ns and
the common mode is read on a 10 ps grid over two fixed windows. The reducer
grades each state from its 190–240 ns window.

- **Late peak-to-peak range above 2 mV.** A single rise can span this range.
  The reducer grades `rings` when the trace crosses its late mean at least
  four times and the estimated period spans at least ten samples. Each
  crossing contributes 10 MHz to the frequency estimate in this 50 ns
  window. A large range with insufficient crossing evidence is `ungradable`.
- **Late range of 2 mV or less.** To use the late mean as the baseline for
  overshoot, its shift from the pre-step value must be 18–22 mV, and the
  window must span at least two periods at that state's unity-gain frequency
  with at least ten samples per period (40 MHz to 10 GHz). Once qualified,
  overshoot above 30% of the 20 mV step gives `rings`, and overshoot at or
  below 30% gives `well_damped`. A premature window is `ungradable`.

The AC verdict uses each state's phase margin and DC qualification. An
unqualified solve, a truncated trace, or missing evidence for either verdict
excludes that state from the agreement and disagreement counts. The proposed
D2 phase-margin limit is 45°.

The worst-margin step uses `ss/-40C/1.98/2.97`. There are 4 agreements,
0 disagreements and 0 ungradable state comparisons.

| Condition | AC PM (°) | AC verdict | AC f_180 (MHz) | late mean shift (mV) | range 30–80 ns (mV) | range 190–240 ns (mV) | overshoot (%) | late mean-crossing estimate (MHz) | Transient verdict | Agrees? |
|---|---:|---|---:|---:|---:|---:|---:|---:|---|---|
| `tt/27C/1.80/3.30`, state 1 | -50.5 | rings | 70.7 | 53.98 | 1709.25 | 1696.59 | 4925 | 90.0 | rings | yes |
| `tt/27C/1.80/3.30`, state 0 | -50.5 | rings | 70.7 | 53.98 | 1709.25 | 1696.59 | 4925 | 90.0 | rings | yes |
| `ss/-40C/1.98/2.97`, state 1 | -66.2 | rings | 64.7 | 30.17 | 1879.77 | 1864.53 | 5394 | 90.0 | rings | yes |
| `ss/-40C/1.98/2.97`, state 0 | -66.2 | rings | 64.7 | 30.17 | 1879.77 | 1864.53 | 5394 | 90.0 | rings | yes |

## Negative control

Both nominal controls add 30 nF at the amplifier output (`VCMFB_A`) to give a
passing baseline. The negative control adds only 3 nF at the sense node
(`VCMS`). This lowers both states' phase margin from 60.2° to 2.4° and changes
the grade from pass to fail. Both retain the same DC operating point, load,
temperature and supplies. These ideal capacitors are bench fixtures.

| Condition | C on VCMS (pF) | C on VCMFB_A (nF) | PM state 1 / state 0 (°) | GM state 1 (dB) | f_ug (kHz) | Outcome |
|---|---:|---:|---:|---:|---:|---|
| `tt/27C/1.80/3.30` | 0 | 30 | 60.2 / 60.2 | 69.0 | 231.6 | pass |
| `tt/27C/1.80/3.30` | 3000 | 30 | 2.4 / 2.4 | 5.3 | 25.2 | fail |

### Slow-response regression

The window check repeats the nominal step with the negative control's
30 nF on `VCMFB` and 3 nF on `VCMS` to ground in each driver. Both states
showed a late mean shift of **1.879 mV**, 0.634 mV peak-to-peak ripple and
1.62% overshoot. At 25.2 kHz the unity-gain period is about 39.6 µs. The
50 ns window covers only 0.13% of that period. The reducer marks both
comparisons `ungradable` and excludes them from the agreement counts.

With the same stimulus and load, extending the run to 120 µs gave V_OS
from 1.131098 to 1.385258 V over 60–120 µs in both states, a **254.16 mV**
peak-to-peak swing. The short-window values are regression inputs in
`test_summarize.py`. These local ngspice 47 checks used the grid's engine,
client and PDK above. The four comparisons in the step table use the
unmodified driver.

To reproduce the control, add these lines to a scratch copy of
`cmfb_step.spice` beside the original and point a copy of
`request-step-nominal.json` at it.

```spice
CXVCM1 xdrv1.vcmfb 0 30n
CXTRA1 xdrv1.vcms 0 3n
CXVCM0 xdrv0.vcmfb 0 30n
CXTRA0 xdrv0.vcms 0 3n
```

For the extended run, set `analysis.args` to `5n 120u 0 5n` and replace the
measurements with `vecmin((v(outp1)+v(outn1))[12000,24000])/2` and
`vecmax((v(outp1)+v(outn1))[12000,24000])/2`, repeating for state 0.

### Rising-response regression

At `fs/125C/1.62/3.63`, 2 nF on each amplifier output gives **+58.62°**
phase margin at **0.774 MHz** unity gain in both states. Over 190–240 ns,
V_OS rose from 1.248917 V to 1.251977 V. All 5,000 adjacent-sample changes
were positive. Across that 3.061 mV range, each trace crossed its mean once,
giving a 10 MHz crossing estimate. Both short traces grade `ungradable`. The
nominal and worst-margin traces in the table each crossed their late mean nine times.

Extending this control to 20 µs gave a peak of 1.262451 V. Over 10–20 µs
both states held 1.260279 V at the reported precision, giving 10.9%
overshoot relative to the settled level. To reproduce the control, set the
PVT above in copies of the positive AC and nominal step requests. Set
`cvcm=2e-9` in the AC request. Add `CXVCM1 xdrv1.vcmfb 0 2n` and
`CXVCM0 xdrv0.vcmfb 0 2n` to a scratch copy of the step deck and point
the step request at that copy. For the extended run use `1n 20u 0 1n`.
Measure the peak over indices 20–20000 and the settled minimum and maximum
over 10000–20000.

The regression reads the ngspice 47 AC and short-step reports directly.
To replay the grading from this directory, run
`python3 summarize.py results/rising-control-ac.json.gz --step results/rising-control-step.json.gz --step-deck results/issue-339/request-step-nominal.json --tables`.

## What this record does not say

- It does not close row D2, in whole or in part: D2 is statistical and its
  Monte Carlo half, its pre-emphasis settings and its transient evidence at
  two rates are all still owed.
- It does not propose a fix. Changing the CMFB or its compensation is out of
  scope here; the Bode table above says where the poles are for whoever does.
- It does not speak for post-layout, where the sense resistors' parasitic
  capacitance and the `VCMS` routing add to the pole this bench shows.
- The spec is **PROPOSED**: every comparison against 45° is provisional.

## Addendum — 2026-12-26: the compensated loop (#339)

**Simulated, not measured; schematic level; against the PROPOSED spec.**
Everything above records the uncompensated driver (`design/driver/driver.spice`
sha256 `f478e74d…d6811`). This addendum records the compensated one
(sha256 `5a308c39b2e7bd2efebd7cae9e85e6a99ef527ed78437e6d45a77fa4aa2c7a75`),
netlisted from `design/driver/driver.sch` with klt 0.9.1 and re-read by
`gen_probe.py` by path (probe sha256
`c6d4b1e5dd1f010f4206a555d7b8cf6aaa5821b7f2a0fab88b778888c1c70caf`).
The bench is unchanged: `cmfb_loop.spice`, `cmfb_step.spice`, every request and
the reducer's grading are the bytes the blocks above describe.

### What changed in the driver, and what did not

| Device | Before | After | Role |
|---|---|---|---|
| `XMT` | L=1 W=64 | L=1 W=16 | OTA tail current: 108.6 µA → 27.2 µA |
| `XM1`, `XM2` | L=1 W=40 each | L=1 W=10 each | OTA input pair |
| `XML1`, `XML2` | L=1 W=12 each | L=1 W=3 each | OTA mirror load |
| `XCC` | L=2 W=20 nf=1 (≈96 fF) | L=10 W=625 nf=32 (≈16 pF) | MOS capacitor at `VCMFB` |

The OTA is scaled by a quarter in width and in current together, so every
gate-source voltage, the tail voltage and the mirror's operating point are
unchanged; its transconductance falls to about a quarter and its output
resistance rises by the same factor, so its DC gain (43 dB) and the loop's DC
gain (81.4 → 79.1 dB) are kept. The compensation capacitor is the same
`nfet_g5v0d10v5` MOS capacitor at the same node, made about 170× larger. The
driver's output stage, the pass gates, the sense resistors, the bias mirror,
the pin list and the topology are untouched: no decision record is needed and
spec row D2 is not relaxed. The MOS capacitor's value moves with `VCMFB`
(1.17 V at `ff/125C` to 1.28 V at `ss/-40C`, against a threshold near 0.8 V);
the G75 grid below is the evidence that this spread is harmless.

### Where the poles were (the uncompensated loop at nominal, by node)

`cmfb_nodes.spice` (`request-nodes.json`) cuts the loop for real — the OTA
output left open, the pass-gate side held at its closed-loop value by an ideal
source — and reads one excitation per AC pass at the nominal operating point.
Run it locally, never as a grid:

```sh
export PDK_ROOT="${PDK_ROOT:-$HOME/.ciel}"
out=$(mktemp -d)
klt sim request-nodes.json --backend local -o "$out/nodes" --report-out "$out/nodes.json"
python3 summarize.py --nodes "$out"/nodes/*
```

On the uncompensated driver (same deck, `VVCMFBB` at its 1.226190 V), with each
figure the impedance's magnitude @ phase:

| Node | At DC | Where it turns | What sets it |
|---|---:|---|---|
| `VCMFB_A` (OTA output) | 224.5 kΩ @ 0° | 221 kΩ @ −12° at 1 MHz, 191 kΩ @ −33° at 3 MHz, 96.5 kΩ @ −65° at 10 MHz: 150 fF | `XML2`‖`XM2` output resistance |
| `NG` (pass-gate output) | 961.5 Ω @ 0° | 806 Ω @ −30° at 100 MHz, 472 Ω @ −58° at 300 MHz | the `drv_sel` NMOS pass gate's on-resistance into the sink-gate capacitance (≈0.9 pF over 14 slices) |
| `OUTP` (common mode) | 5.69 kΩ @ 0° | 5.46 kΩ @ −14° at 100 kHz, 4.30 kΩ @ −36° at 300 kHz, 1.99 kΩ @ −53° at 1 MHz, 0.94 kΩ @ −45° at 3 MHz, 0.59 kΩ @ −28° at 10 MHz | 5.7 kΩ falling to 0.5 kΩ between 300 kHz and 3 MHz |
| `VCMS` (sense node) | 23.08 kΩ @ 0° | 19.0 kΩ @ −5° at 1 MHz, 18.3 kΩ @ −10° at 10 MHz, 16.5 kΩ @ −26° at 30 MHz, 9.75 kΩ @ −56° at 100 MHz | two 24.7 kΩ resistors in parallel into ≈0.1 pF |
| `N1` (mirror node) | 3.63 kΩ @ 0° | flat to 10 MHz | `1/gm` of `XML1` |
| `TAIL` | 576 Ω @ 0° | flat | the pair's common source |

The forward path with 1 V on `VCMFB_B`: `NG` 0 dB (−3.6 dB at 10 MHz); the
sink drain 19.0 dB @ 180°; the output common mode 38.4 dB @ 180°, i.e. 83×,
flat to 30 kHz, then 36.0 dB @ −35° at 300 kHz, 29.3 dB @ −53° at 1 MHz,
23.0 dB @ −44° at 3 MHz, 19.2 dB @ −30° at 10 MHz and 17.7 dB @ −35° at
30 MHz — a pole near 300 kHz with a zero near 3.4 MHz that leaves a floor a
tenth of the DC gain; `VCMS` 38.4 dB (the sense divider is flat); `N1` 37.0 dB
(0.85× of `VCMS`); `VCMFB_A` 81.4 dB @ 180°, which is the OTA's 43.0 dB
(gm 622 µS × 224.5 kΩ) on top of the plant's 38.4 dB.

Three consequences, each checked by re-running the probe with one ideal
element added:

- **The low-frequency roll-off is two poles close together.** At the OTA
  output node, the OTA side is 224.5 kΩ with 0.13 pF and the pass-gate side,
  read from the current into `VVCMFBB` in pass 0, is a further 1.91 pF at low
  frequency, falling to about 1.0 pF above 1 MHz. Joined, the node impedance
  is 3 dB down at 331 kHz. The plant has its own pole near 300 kHz (next
  item). The product, the return ratio with the load-side divider restored,
  is 3 dB down at **209 kHz** (363 kHz without the divider). The probe
  measures the load-side capacitance but not how it divides between the sink
  gates and other parts of that side, so it is not attributed further.
  (`results/issue-339/cap-sweep/request-nodes.json`, run locally on the
  uncompensated netlist. From its pass 0 take Y_B = −i(VVCMFBB)/v(VCMFBB1) and
  A = v(VCMFBA1)/v(VCMFBB1), from pass 1 Z_A = v(VCMFBA1); the node impedance
  is 1/(1/Z_A + Y_B) and the loaded return ratio A/(Y_B · (Z_A + 1/Y_B)),
  neglecting reverse transmission.)
- **The plant's pole-zero pair is the saturated low-side switch
  bootstrapping the sink.** `XMSNB` carries 3.5 mA at V_DS 0.40 V against a
  0.19 V V_dsat (gm 17.8 mS, gds 2.17 mS), so the sink's own output resistance
  is multiplied at DC; a few MHz up, the sink-drain node's ≈66 fF defeats the
  bootstrap and the output node falls to the switch's 1/gds (≈0.5 kΩ). 100 pF
  at the sink drain removed the floor (the response kept falling at −20 dB/dec
  from 300 kHz); 100 pF at the floating well, or another 1 pF at each pad,
  moved it by under 0.5 dB.
- **The three highest poles are the pad node (≈0.5 kΩ × 2.6 pF, ≈120 MHz), the
  sense node (70–100 MHz) and `NG` (≈180 MHz).** With 81 dB of DC gain the
  return ratio rolled off from its 209 kHz −3 dB point (at more than
  20 dB/dec above 1 MHz), crossed 0 dB at 156 MHz and was already −230°
  there.

**Capacitor alone, without resizing the OTA.** Above the low-frequency
roll-off the return ratio is approximately gm_OTA · |P(f)| / (2π f C) with |P|
the plant's gain, so the OTA's current, the capacitor and the plant set the
unity-gain frequency. An ideal capacitor at `VCMFB` on the uncompensated driver
(sha256 `f478e74d…`, 1.80 V / 3.30 V) gave this phase margin:

| C at `VCMFB` | `tt/27C` | `ss/-40C` | `ss/125C` | `ff/125C` | `ff/-40C` |
|---|---:|---:|---:|---:|---:|
| 33 pF | 38.9° | 27.5° | 45.0° | 42.8° | 32.7° |
| 68 pF | 49.7° | 47.8° | 52.6° | **46.39°** (A) | 45.1° |
| 150 pF | **49.95°** (B) | 57.5° | 51.6° | **43.80°** (C) | 46.6° |

**Only the three bold cells have a retained run**, all in
`results/issue-339/cap-sweep/` (local single-corner probes, both states):
(A) `report-ff125-68p.json`, (B) `report-tt27-150p.json`, (C)
`report-ff125-150p.json`, each with its `request-*.json`. Every other cell, and
a 50.9° reading at `tt/27C` with 100 pF, comes from earlier local probes whose
outputs were not kept. An earlier version of this table gave 57.4° at `tt/27C`
with 150 pF; no run produced it. The 36-unit sweep that would retain the other
cells (`cap-sweep/request.json`, job `klt-sim-ceac330a555d`) was refused for
fleet capacity (`batch_no_capacity`) through its 600 s wait.

**What this shows.** A 68 pF capacitor alone read 45° or better at all five
sampled points (the `ff/125C` one retained); 150 pF fell below 45° at
`ff/125C`. A capacitor-only compensation is therefore **not ruled out**: 68 pF
was never run on G75, so whether it passes there is unknown. What the OTA
resize buys on this evidence is area: it compensates with 16 pF instead of
about 68 pF, roughly a quarter of the capacitor, with the crossover at 11 MHz.

### The compensated loop at nominal (local)

| Quantity | State 1 | State 0 |
|---|---:|---:|
| DC output common mode V_OS | 1.2441 V | 1.2441 V |
| T at 1 Hz | 79.06 dB | 79.06 dB |
| Unity-gain frequency f_ug | 11.32 MHz | 11.32 MHz |
| Phase at f_ug | −124.3° | −124.3° |
| **Phase margin** | **55.74°** | **55.74°** |
| −180° crossing f_180 | 68.75 MHz | 68.75 MHz |
| Gain margin | 19.68 dB | 19.68 dB |

V_OS moved from 1.2454 V to 1.2441 V: the OTA's systematic offset grew 1.3 mV
with its current. The node probe on this netlist:

Forward path, 1 V on VCMFB_B (gain relative to VCMFB_B):
| f (Hz) | NG / VCMFB_B | sink drain / VCMFB_B | VCM / VCMFB_B | VCMS / VCMFB_B | N1 / VCMFB_B | VCMFB_A / VCMFB_B | TAIL / VCMFB_B |
|---:|---:|---:|---:|---:|---:|---:|---:|
| 100 | -0.0 dB @ -0° | 19.0 dB @ 180° | 38.4 dB @ 180° | 38.4 dB @ 180° | 35.3 dB @ 1° | 79.1 dB @ 180° | 33.5 dB @ 180° |
| 1000 | -0.0 dB @ -0° | 19.0 dB @ 180° | 38.4 dB @ 180° | 38.4 dB @ 180° | 35.4 dB @ 5° | 79.0 dB @ 175° | 33.5 dB @ 178° |
| 10000 | -0.0 dB @ -0° | 19.0 dB @ 179° | 38.4 dB @ 179° | 38.4 dB @ 179° | 39.2 dB @ 20° | 77.0 dB @ 140° | 32.3 dB @ 167° |
| 30200 | -0.0 dB @ -0° | 18.9 dB @ 176° | 38.4 dB @ 175° | 38.4 dB @ 175° | 41.6 dB @ 7° | 70.8 dB @ 108° | 30.3 dB @ 164° |
| 100000 | -0.0 dB @ -0° | 18.6 dB @ 167° | 38.0 dB @ 165° | 38.0 dB @ 165° | 41.7 dB @ -11° | 60.7 dB @ 83° | 29.2 dB @ 161° |
| 301995 | -0.0 dB @ -0° | 16.6 dB @ 148° | 35.9 dB @ 144° | 35.9 dB @ 144° | 39.7 dB @ -35° | 49.1 dB @ 56° | 26.9 dB @ 143° |
| 1000000 | -0.0 dB @ -0° | 10.4 dB @ 137° | 29.2 dB @ 127° | 29.2 dB @ 127° | 32.9 dB @ -53° | 31.9 dB @ 37° | 20.2 dB @ 126° |
| 3019952 | -0.0 dB @ -1° | 5.8 dB @ 150° | 22.8 dB @ 136° | 22.8 dB @ 134° | 26.6 dB @ -46° | 16.0 dB @ 44° | 13.8 dB @ 134° |
| 10000000 | -0.0 dB @ -4° | 3.9 dB @ 162° | 19.0 dB @ 150° | 19.0 dB @ 146° | 22.8 dB @ -35° | 1.8 dB @ 55° | 10.0 dB @ 146° |
| 30199517 | -0.2 dB @ -11° | 3.2 dB @ 157° | 17.7 dB @ 145° | 17.5 dB @ 133° | 21.3 dB @ -50° | -9.3 dB @ 41° | 8.5 dB @ 133° |
| 100000000 | -1.5 dB @ -30° | 0.1 dB @ 128° | 13.8 dB @ 104° | 12.0 dB @ 69° | 15.6 dB @ -124° | -25.4 dB @ -30° | 3.0 dB @ 67° |

Node impedances, 1 A into one node at a time (voltage per amp):
| f (Hz) | Z at VCMFB_A | Z at NG | Z at OUTP | OUTN per amp into OUTP | sink drain per amp into OUTP | Z at VCMS | Z at N1 | Z at TAIL |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 100 | 703.5 kΩ @ -0° | 0.9615 kΩ @ -0° | 5.694 kΩ @ -0° | 5.676 kΩ @ -0° | 0.5576 kΩ @ -0° | 23.08 kΩ @ -0° | 14.02 kΩ @ 0° | 2.377 kΩ @ -0° |
| 1000 | 701.4 kΩ @ -4° | 0.9615 kΩ @ -0° | 5.694 kΩ @ -0° | 5.676 kΩ @ -0° | 0.5576 kΩ @ -0° | 23.08 kΩ @ -0° | 14.06 kΩ @ 2° | 2.377 kΩ @ -0° |
| 10000 | 553.1 kΩ @ -38° | 0.9615 kΩ @ -0° | 5.692 kΩ @ -2° | 5.674 kΩ @ -2° | 0.5574 kΩ @ -2° | 23.08 kΩ @ -0° | 16.37 kΩ @ 10° | 2.376 kΩ @ -0° |
| 30200 | 273.1 kΩ @ -67° | 0.9615 kΩ @ -0° | 5.672 kΩ @ -5° | 5.654 kΩ @ -5° | 0.5554 kΩ @ -5° | 23.05 kΩ @ -1° | 18.85 kΩ @ 6° | 2.375 kΩ @ 0° |
| 100000 | 88.79 kΩ @ -83° | 0.9613 kΩ @ -0° | 5.463 kΩ @ -15° | 5.446 kΩ @ -15° | 0.535 kΩ @ -15° | 22.72 kΩ @ -3° | 19.51 kΩ @ 2° | 2.375 kΩ @ 0° |
| 301995 | 29.61 kΩ @ -88° | 0.9607 kΩ @ -0° | 4.275 kΩ @ -36° | 4.261 kΩ @ -36° | 0.4186 kΩ @ -36° | 21.02 kΩ @ -7° | 19.58 kΩ @ 1° | 2.379 kΩ @ 0° |
| 1000000 | 8.949 kΩ @ -89° | 0.9599 kΩ @ -0° | 1.96 kΩ @ -54° | 1.954 kΩ @ -54° | 0.1919 kΩ @ -54° | 18.67 kΩ @ -5° | 19.58 kΩ @ 0° | 2.383 kΩ @ 0° |
| 3019952 | 2.964 kΩ @ -90° | 0.9594 kΩ @ -1° | 0.9209 kΩ @ -45° | 0.9179 kΩ @ -45° | 0.09017 kΩ @ -45° | 18.12 kΩ @ -3° | 19.58 kΩ @ -0° | 2.386 kΩ @ 0° |
| 10000000 | 0.895 kΩ @ -90° | 0.9569 kΩ @ -4° | 0.5767 kΩ @ -28° | 0.5747 kΩ @ -28° | 0.05644 kΩ @ -29° | 17.95 kΩ @ -5° | 19.57 kΩ @ -2° | 2.391 kΩ @ 0° |
| 30199517 | 0.2964 kΩ @ -90° | 0.9386 kΩ @ -11° | 0.4958 kΩ @ -24° | 0.4934 kΩ @ -26° | 0.04835 kΩ @ -27° | 17.46 kΩ @ -13° | 19.46 kΩ @ -5° | 2.408 kΩ @ 0° |
| 100000000 | 0.0895 kΩ @ -90° | 0.8061 kΩ @ -30° | 0.3604 kΩ @ -43° | 0.3551 kΩ @ -48° | 0.03416 kΩ @ -50° | 14.18 kΩ @ -36° | 18.55 kΩ @ -14° | 2.515 kΩ @ -2° |

The OTA output now turns at 12.7 kHz (703.5 kΩ into 17.6 pF: the 16 pF
capacitor, the sink-gate capacitance behind the pass gate and the OTA's own
0.04 pF); the plant's 38.4 dB and its 300 kHz / 3 MHz pair are unchanged, as
they should be.

### The G75 grid on the compensated driver

Fleet job `klt-sim-04d5fd827a44` (spot `m6i.4xlarge`, 75 units, 202 s, runner exit 3; the first two submissions were refused for capacity through their 600 s waits, `batch_no_capacity`). **72 of 75 conditions pass 45° in both states; 3 miss, all `fs` with VDDIO 3.63 V, by 0.03° to 0.63°:** `fs/125C/1.62/3.63` at **44.37°**, `fs/125C/1.98/3.63` at 44.61° and `fs/27C/1.98/3.63` at 44.97°. Every condition is in regulation (V_OS 1.2368 – 1.2488 V), every solve is qualified, and no engine or measurement error occurred. Per process, the lowest margin on the grid is `fs` 44.4°, `ff` 48.0°, `tt` 50.9°, `ss` 52.0°, `sf` 53.3°; the unity-gain frequency runs from 5.7 MHz (`ss/125C/1.62/2.97`) to 20.4 MHz (`sf/-40C/1.98/3.63`). The acceptance criterion of #339, 45° at all 75 points, is therefore **not yet met**; the `fs` corners were not among the five process/temperature points of the capacitor exploration above, and the direction of the fix (a slightly smaller capacitor lifts the `fs` crossover out of the plant's pole-zero lag, at about a degree of margin per 25 % of capacitance) is a next iteration, not a result of this one.

| Outcome at the condition | Conditions |
|---|---:|
| in regulation, phase margin ≥ 45° in both states (**pass**) | 72 |
| in regulation, phase margin < 45° in at least one state (**fail**) | 3 |
| DC common mode outside 1.175–1.325 V (**out of regulation**; margin shown, not counted as a pass) | 0 |
| inconclusive solve | 0 |
| solver error or missing required measurement | 0 |

| Condition | V_OS 1 / 0 (V) | T at 1 Hz (dB) | f_180 (MHz) | f_ug (MHz) | phase at f_ug (°) | PM state 1 (°) | PM state 0 (°) | GM (dB) | Outcome |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---|
| `tt/-40C/1.62/2.97` | 1.2479 / 1.2479 | 82.11 | 71.6 | 14.0 | -117.2 | 62.8 | 62.8 | 17.6 | pass |
| `tt/27C/1.62/2.97` | 1.2467 / 1.2467 | 75.91 | 63.3 | 10.1 | -119.6 | 60.4 | 60.4 | 19.7 | pass |
| `tt/125C/1.62/2.97` | 1.2442 / 1.2442 | 68.81 | 54.2 | 6.8 | -123.2 | 56.8 | 56.8 | 22.6 | pass |
| `tt/-40C/1.80/3.30` | 1.2458 / 1.2458 | 84.00 | 76.2 | 15.8 | -123.9 | 56.1 | 56.1 | 17.4 | pass |
| `tt/27C/1.80/3.30` | 1.2441 / 1.2441 | 79.06 | 68.8 | 11.3 | -124.3 | 55.7 | 55.7 | 19.7 | pass |
| `tt/125C/1.80/3.30` | 1.2410 / 1.2410 | 72.70 | 59.2 | 7.8 | -126.9 | 53.1 | 53.1 | 22.1 | pass |
| `tt/-40C/1.98/3.63` | 1.2440 / 1.2440 | 85.45 | 76.7 | 16.8 | -128.0 | 52.0 | 52.0 | 17.1 | pass |
| `tt/27C/1.98/3.63` | 1.2419 / 1.2419 | 80.27 | 70.1 | 12.0 | -127.9 | 52.1 | 52.1 | 19.6 | pass |
| `tt/125C/1.98/3.63` | 1.2383 / 1.2383 | 73.18 | 61.2 | 8.3 | -129.1 | 50.9 | 50.9 | 22.3 | pass |
| `tt/-40C/1.62/3.63` | 1.2440 / 1.2440 | 85.62 | 80.0 | 15.2 | -127.1 | 52.9 | 52.9 | 18.3 | pass |
| `tt/27C/1.62/3.63` | 1.2420 / 1.2420 | 79.22 | 71.8 | 11.1 | -127.1 | 52.9 | 52.9 | 20.5 | pass |
| `tt/125C/1.62/3.63` | 1.2384 / 1.2384 | 71.59 | 62.0 | 7.3 | -128.8 | 51.2 | 51.2 | 23.4 | pass |
| `tt/-40C/1.98/2.97` | 1.2478 / 1.2478 | 81.74 | 68.9 | 15.6 | -119.3 | 60.7 | 60.7 | 16.4 | pass |
| `tt/27C/1.98/2.97` | 1.2466 / 1.2466 | 76.67 | 62.0 | 11.0 | -120.8 | 59.2 | 59.2 | 18.9 | pass |
| `tt/125C/1.98/2.97` | 1.2441 / 1.2441 | 70.03 | 53.7 | 7.6 | -124.0 | 56.0 | 56.0 | 21.7 | pass |
| `ff/-40C/1.62/2.97` | 1.2469 / 1.2469 | 80.43 | 81.5 | 14.3 | -121.3 | 58.7 | 58.7 | 18.8 | pass |
| `ff/27C/1.62/2.97` | 1.2454 / 1.2454 | 75.64 | 72.8 | 10.6 | -123.4 | 56.6 | 56.6 | 20.8 | pass |
| `ff/125C/1.62/2.97` | 1.2424 / 1.2424 | 69.52 | 62.4 | 7.6 | -126.4 | 53.6 | 53.6 | 23.0 | pass |
| `ff/-40C/1.80/3.30` | 1.2449 / 1.2449 | 82.64 | 84.7 | 15.5 | -126.9 | 53.1 | 53.1 | 18.8 | pass |
| `ff/27C/1.80/3.30` | 1.2429 / 1.2429 | 78.15 | 75.9 | 11.6 | -127.8 | 52.2 | 52.2 | 20.7 | pass |
| `ff/125C/1.80/3.30` | 1.2393 / 1.2393 | 72.15 | 65.6 | 8.4 | -129.9 | 50.1 | 50.1 | 22.8 | pass |
| `ff/-40C/1.98/3.63` | 1.2432 / 1.2432 | 83.56 | 84.7 | 16.2 | -130.6 | 49.4 | 49.4 | 18.7 | pass |
| `ff/27C/1.98/3.63` | 1.2409 / 1.2409 | 78.60 | 76.7 | 12.0 | -131.0 | 49.0 | 49.0 | 20.8 | pass |
| `ff/125C/1.98/3.63` | 1.2368 / 1.2368 | 71.99 | 66.7 | 8.6 | -131.4 | 48.6 | 48.6 | 23.2 | pass |
| `ff/-40C/1.62/3.63` | 1.2432 / 1.2432 | 83.68 | 87.5 | 15.7 | -130.1 | 49.9 | 49.9 | 19.2 | pass |
| `ff/27C/1.62/3.63` | 1.2409 / 1.2409 | 78.91 | 79.1 | 11.7 | -130.5 | 49.5 | 49.5 | 21.2 | pass |
| `ff/125C/1.62/3.63` | 1.2369 / 1.2369 | 72.48 | 68.3 | 8.3 | -132.0 | 48.0 | 48.0 | 23.5 | pass |
| `ff/-40C/1.98/2.97` | 1.2469 / 1.2469 | 80.29 | 79.0 | 14.8 | -122.1 | 57.9 | 57.9 | 18.4 | pass |
| `ff/27C/1.98/2.97` | 1.2453 / 1.2453 | 75.47 | 70.5 | 11.0 | -124.2 | 55.8 | 55.8 | 20.5 | pass |
| `ff/125C/1.98/2.97` | 1.2423 / 1.2423 | 69.16 | 60.7 | 7.9 | -126.2 | 53.8 | 53.8 | 22.8 | pass |
| `ss/-40C/1.62/2.97` | 1.2488 / 1.2488 | 80.32 | 58.3 | 13.9 | -115.6 | 64.4 | 64.4 | 15.8 | pass |
| `ss/27C/1.62/2.97` | 1.2480 / 1.2480 | 74.93 | 51.3 | 9.6 | -116.5 | 63.5 | 63.5 | 18.2 | pass |
| `ss/125C/1.62/2.97` | 1.2462 / 1.2462 | 66.35 | 44.2 | 5.7 | -119.6 | 60.4 | 60.4 | 22.2 | pass |
| `ss/-40C/1.80/3.30` | 1.2467 / 1.2467 | 89.42 | 65.8 | 16.4 | -122.7 | 57.3 | 57.3 | 15.5 | pass |
| `ss/27C/1.80/3.30` | 1.2453 / 1.2453 | 79.70 | 59.3 | 11.4 | -121.5 | 58.5 | 58.5 | 17.9 | pass |
| `ss/125C/1.80/3.30` | 1.2427 / 1.2427 | 72.45 | 51.0 | 7.4 | -123.3 | 56.7 | 56.7 | 21.1 | pass |
| `ss/-40C/1.98/3.63` | 1.2448 / 1.2448 | 87.25 | 66.8 | 18.2 | -128.0 | 52.0 | 52.0 | 14.9 | pass |
| `ss/27C/1.98/3.63` | 1.2430 / 1.2430 | 81.68 | 61.6 | 12.5 | -125.1 | 54.9 | 54.9 | 17.7 | pass |
| `ss/125C/1.98/3.63` | 1.2398 / 1.2398 | 74.12 | 54.1 | 8.2 | -126.4 | 53.6 | 53.6 | 20.8 | pass |
| `ss/-40C/1.62/3.63` | 1.2449 / 1.2449 | 83.85 | 70.3 | 14.9 | -124.6 | 55.4 | 55.4 | 17.1 | pass |
| `ss/27C/1.62/3.63` | 1.2431 / 1.2431 | 78.01 | 62.5 | 10.4 | -123.8 | 56.2 | 56.2 | 19.5 | pass |
| `ss/125C/1.62/3.63` | 1.2401 / 1.2401 | 68.76 | 54.3 | 6.1 | -124.8 | 55.2 | 55.2 | 23.7 | pass |
| `ss/-40C/1.98/2.97` | 1.2488 / 1.2488 | 83.13 | 56.1 | 17.3 | -122.2 | 57.8 | 57.8 | 13.6 | pass |
| `ss/27C/1.98/2.97` | 1.2479 / 1.2479 | 77.60 | 51.2 | 11.5 | -119.1 | 60.9 | 60.9 | 16.6 | pass |
| `ss/125C/1.98/2.97` | 1.2459 / 1.2459 | 70.61 | 45.0 | 7.5 | -121.8 | 58.2 | 58.2 | 19.9 | pass |
| `sf/-40C/1.62/2.97` | 1.2482 / 1.2482 | 81.53 | 78.2 | 16.9 | -112.4 | 67.6 | 67.6 | 17.0 | pass |
| `sf/27C/1.62/2.97` | 1.2471 / 1.2471 | 76.73 | 70.6 | 11.8 | -111.7 | 68.3 | 68.3 | 19.2 | pass |
| `sf/125C/1.62/2.97` | 1.2448 / 1.2448 | 69.88 | 62.2 | 7.6 | -114.6 | 65.4 | 65.4 | 22.2 | pass |
| `sf/-40C/1.80/3.30` | 1.2461 / 1.2461 | 88.83 | 78.6 | 18.4 | -120.2 | 59.8 | 59.8 | 16.5 | pass |
| `sf/27C/1.80/3.30` | 1.2445 / 1.2445 | 80.20 | 71.8 | 12.9 | -118.4 | 61.6 | 61.6 | 18.8 | pass |
| `sf/125C/1.80/3.30` | 1.2415 / 1.2415 | 73.09 | 64.5 | 8.3 | -119.2 | 60.8 | 60.8 | 21.9 | pass |
| `sf/-40C/1.98/3.63` | 1.2443 / 1.2443 | 86.35 | 75.3 | 20.4 | -126.7 | 53.3 | 53.3 | 15.3 | pass |
| `sf/27C/1.98/3.63` | 1.2423 / 1.2423 | 80.18 | 71.4 | 13.5 | -122.2 | 57.8 | 57.8 | 18.7 | pass |
| `sf/125C/1.98/3.63` | 1.2389 / 1.2389 | 72.72 | 64.9 | 8.6 | -122.5 | 57.5 | 57.5 | 22.1 | pass |
| `sf/-40C/1.62/3.63` | 1.2443 / 1.2443 | 85.12 | 82.5 | 17.7 | -122.6 | 57.4 | 57.4 | 17.3 | pass |
| `sf/27C/1.62/3.63` | 1.2424 / 1.2424 | 80.25 | 75.5 | 12.7 | -121.2 | 58.8 | 58.8 | 19.5 | pass |
| `sf/125C/1.62/3.63` | 1.2389 / 1.2389 | 73.27 | 67.2 | 8.3 | -121.7 | 58.3 | 58.3 | 22.5 | pass |
| `sf/-40C/1.98/2.97` | 1.2482 / 1.2482 | 83.16 | 71.1 | 19.9 | -119.4 | 60.6 | 60.6 | 15.0 | pass |
| `sf/27C/1.98/2.97` | 1.2470 / 1.2470 | 77.02 | 66.6 | 12.7 | -114.0 | 66.0 | 66.0 | 18.3 | pass |
| `sf/125C/1.98/2.97` | 1.2447 / 1.2447 | 69.77 | 59.8 | 7.9 | -116.0 | 64.0 | 64.0 | 21.8 | pass |
| `fs/-40C/1.62/2.97` | 1.2475 / 1.2475 | 78.85 | 55.3 | 12.2 | -129.3 | 50.7 | 50.7 | 17.1 | pass |
| `fs/27C/1.62/2.97` | 1.2463 / 1.2463 | 73.38 | 48.4 | 8.9 | -130.9 | 49.1 | 49.1 | 19.4 | pass |
| `fs/125C/1.62/2.97` | 1.2439 / 1.2439 | 65.17 | 40.9 | 5.8 | -132.5 | 47.5 | 47.5 | 23.0 | pass |
| `fs/-40C/1.80/3.30` | 1.2454 / 1.2454 | 82.17 | 68.2 | 13.9 | -131.3 | 48.7 | 48.7 | 17.7 | pass |
| `fs/27C/1.80/3.30` | 1.2437 / 1.2437 | 77.64 | 59.7 | 10.5 | -132.6 | 47.4 | 47.4 | 19.4 | pass |
| `fs/125C/1.80/3.30` | 1.2404 / 1.2404 | 71.06 | 49.6 | 7.5 | -134.4 | 45.6 | 45.6 | 21.7 | pass |
| `fs/-40C/1.98/3.63` | 1.2436 / 1.2436 | 84.08 | 72.8 | 14.8 | -134.5 | 45.5 | 45.5 | 18.0 | pass |
| `fs/27C/1.98/3.63` | 1.2415 / 1.2415 | 79.62 | 64.0 | 11.4 | -135.0 | 45.0 | 45.0 | 19.6 | fail |
| `fs/125C/1.98/3.63` | 1.2376 / 1.2376 | 72.96 | 53.9 | 8.3 | -135.4 | 44.6 | 44.6 | 21.6 | fail |
| `fs/-40C/1.62/3.63` | 1.2437 / 1.2437 | 82.12 | 71.8 | 13.5 | -134.3 | 45.7 | 45.7 | 18.8 | pass |
| `fs/27C/1.62/3.63` | 1.2416 / 1.2416 | 76.24 | 63.0 | 9.7 | -134.8 | 45.2 | 45.2 | 21.0 | pass |
| `fs/125C/1.62/3.63` | 1.2380 / 1.2380 | 67.26 | 53.2 | 6.2 | -135.6 | 44.4 | 44.4 | 24.8 | fail |
| `fs/-40C/1.98/2.97` | 1.2475 / 1.2475 | 80.22 | 57.0 | 13.3 | -129.5 | 50.5 | 50.5 | 16.4 | pass |
| `fs/27C/1.98/2.97` | 1.2462 / 1.2462 | 75.80 | 50.3 | 10.2 | -131.2 | 48.8 | 48.8 | 18.2 | pass |
| `fs/125C/1.98/2.97` | 1.2435 / 1.2435 | 69.68 | 42.8 | 7.5 | -132.6 | 47.4 | 47.4 | 20.4 | pass |

### Closed-loop step on the compensated driver

`cmfb_step.spice` and its windows are unchanged, so the deck's 240 ns run
covers 2.7 periods at nominal (f_ug 11.3 MHz) and 1.5 at the lowest-margin
condition (6.2 MHz). The reducer's window qualification needs two periods of
the unity-gain frequency in its 50 ns window, i.e. f_ug ≥ 40 MHz, so both
steps are `ungradable` by the bench's own criterion — the window was sized for
the uncompensated loop's 156 MHz. The raw readings are in the table: at nominal
the loop has settled (late range 0.04 mV, 20 % overshoot, well inside the
2 mV and 30 % limits); at `fs/125C/1.62/3.63` it is still settling at 240 ns,
with a 33 % overshoot against the 30 % limit and 0.66 mV of late range. The
AC and transient readings agree that this point is the marginal one. A longer
step deck (about 1 µs) is owed before the step criterion can be graded on a
loop of this bandwidth.

| Condition | AC PM (°) | AC verdict | AC f_180 (MHz) | late mean shift (mV) | range 30–80 ns (mV) | range 190–240 ns (mV) | overshoot (%) | late mean-crossing estimate (MHz) | Transient verdict | Agrees? |
|---|---:|---|---:|---:|---:|---:|---:|---:|---|---|
| `tt/27C/1.80/3.30`, state 1 | 55.7 | well_damped | 68.8 | 20.05 | 14.55 | 0.04 | 20 | 10.0 | ungradable | ungradable |
| `tt/27C/1.80/3.30`, state 0 | 55.7 | well_damped | 68.8 | 20.05 | 14.55 | 0.04 | 20 | 10.0 | ungradable | ungradable |
| `fs/125C/1.62/3.63`, state 1 | 44.4 | rings | 53.2 | 19.20 | 21.09 | 0.66 | 33 | 10.0 | ungradable | ungradable |
| `fs/125C/1.62/3.63`, state 0 | 44.4 | rings | 53.2 | 19.20 | 21.09 | 0.66 | 33 | 10.0 | ungradable | ungradable |

### Controls on the compensated driver

Both matched controls of the uncompensated record were re-run unchanged on
this netlist (local, nominal): the stabilising control's 30 nF at `VCMFB`
gives **80.2°** in both states (`pass`), and the negative control's further
3 nF at `VCMS` lowers it to **9.2°** (`fail`). The bench still discriminates:

| Condition | C on VCMS (pF) | C on VCMFB_A (nF) | PM state 1 / state 0 (°) | GM state 1 (dB) | f_ug (kHz) | Outcome |
|---|---:|---:|---:|---:|---:|---|
| `tt/27C/1.80/3.30` | 0 | 30 | 80.2 / 80.2 | 83.6 | 66.3 | pass |
| `tt/27C/1.80/3.30` | 3000 | 30 | 9.2 / 9.2 | 17.6 | 12.3 | fail |
75 conditions: pass 72, fail 3, inconclusive 0, error 0, out_of_regulation 0

### Provenance

| Field | Value |
|---|---|
| DUT netlist sha256 | `5a308c39b2e7bd2efebd7cae9e85e6a99ef527ed78437e6d45a77fa4aa2c7a75` (`design/driver/driver.spice`, netlisted from `driver.sch` by klt 0.9.1, read by `gen_probe.py` by path) |
| Probe driver sha256 | `c6d4b1e5dd1f010f4206a555d7b8cf6aaa5821b7f2a0fab88b778888c1c70caf` |
| Testbench sha256 | unchanged: `c4c6eacb…a9f74a8` (`cmfb_loop.spice`), `a8237cda…5084d4` (`cmfb_step.spice`); the node probe is `cmfb_nodes.spice` with `request-nodes.json` |
| Pad cell sha256 | unchanged: `11be4ca2…f18e116` |
| PDK, model library | unchanged: sky130A `f6eeac7d…`, `sky130.lib.spice` `17c208a6…` |
| Client | `klt 0.10.13.dev179+g1fd95869542b`, KLayout 0.30.14 |
| Engine | ngspice 47, binary sha256 `39ca1adb826660324c3626f72bd946ec40704f0f3fc8e243c623f76e24b3eee2` (local runs); fleet ngspice 47 binary sha256 `b53a1e335ff21d2f323fcc433dc74e6d3f28f8e1004ed3525c8511c3cf784c9e` (the grid) |
| Backends | `batch` for the grid (job `klt-sim-04d5fd827a44`); `local` for the nominal run, both steps, both controls and the node probe |

Reproduce: `results/issue-339/` holds the grid report, the two step reports,
the two controls, the node-probe report and `summary.json`:

```sh
export PDK_ROOT="${PDK_ROOT:-$HOME/.ciel}"
out=$(mktemp -d)
./run-ac.sh request.json --backend batch --wait-for-capacity 600 --report-out "$out/report.json.gz"
python3 summarize.py "$out/report.json.gz" --worst-step-request "$out/request-step-worst.json"
python3 summarize.py --run-step request-step-nominal.json --report-out "$out/step-nominal.json"
python3 summarize.py --run-step "$out/request-step-worst.json" --report-out "$out/step-worst.json"
./run-ac.sh request-posctl.json --backend local --report-out "$out/matched-positive.json"
./run-ac.sh request-negctl.json --backend local --report-out "$out/matched-negative.json"
python3 summarize.py "$out/report.json.gz" --step "$out/step-nominal.json" --step "$out/step-worst.json" \\
    --negctl "$out/matched-positive.json" --negctl "$out/matched-negative.json" --tables
```

### What this addendum does not say

- It does not close row D2: the Monte Carlo half, the D3 pre-emphasis settings
  and the transient evidence at two rates are still owed, exactly as above.
- It grades the loop with the driver enabled and pre-emphasis off, in both
  static data states. With `EM0`/`EM1` raised, three more slices hang on `NG`
  and the sink's gm rises; that is not simulated here.
- The OTA now slews at 27.2 µA into 17.6 pF, about 1.5 V/µs. The loop's
  small-signal step settles inside the bench's 240 ns window (the step table);
  the driver transient benches were re-run on this netlist
  (`../driver-tran/RECORD.md`) and the DC bench with them
  (`../driver-dc/RECORD.md`).
- The layout does not yet contain the resized OTA or the capacitor (about
  6 250 µm² of gate): #185 carries the driver layout refresh.
- Nothing here is post-layout; the capacitor adds its own parasitics to the
  node the compensation relies on.

### Note for layout (#185): `XCC` diffusion annotations

`XCC` has 32 fingers, hence 16 drain and 17 source diffusions. Its netlist
annotations give the source the drain's figures (`as` = `ad` = 90.625 µm²,
`ps` = `pd` = 634.28 µm); the pinned xschem symbol's convention gives
`as` = 96.2891 µm² and `ps` = 673.9225 µm. The intended geometry is the 32-finger
one. Drain, source and body are all on `VSSIO`, so these junctions have no
voltage across them and the results above are not affected. The annotation is
left as simulated; correct it with the next netlist revision.

## Addendum — 2026-12-27: the final capacitor and a gradable step (#339)

**Simulated, not measured; schematic level; against the PROPOSED spec.** The
addendum above left two things open on the compensated driver
(sha256 `5a308c39…c7a75`): three `fs` / 3.63 V conditions under 45° of phase
margin, and a step deck whose 50 ns window could not grade a 6–20 MHz loop.
This addendum closes both on the **final** driver (`design/driver/driver.spice`
sha256 `4bb17385ec8a546aa02d367459fc769c8ea9763e74864322e862bb2eb149261a`,
netlisted from `driver.sch` with klt 0.9.1; probe sha256
`dcc4087f7e6b6084b65874f83dfc4da2c02dd5c8de5aa51e7c54026d7bdda313`). The AC
bench (`cmfb_loop.spice`, `request.json`, the reducer's grading) is unchanged.

### What changed in the driver, and why that and not more

| Device | Before | After | Role |
|---|---|---|---|
| `XCC` | L=10 W=625 nf=32 (≈16 pF) | L=10 W=480 nf=32 (≈12.3 pF) | MOS capacitor at `VCMFB` |

One device moved. The OTA, the output stage, the bias, the pins and the
topology are the compensated design's, so no decision record is needed and
spec row D2 is not relaxed. The netlist annotations of `XCC` now follow the
pinned symbol's convention, which the note for layout below asked the next
revision to do: `as` = 17 × (W/32) × 0.29 and `ps` = 34 × (W/32 + 0.29) for
the 17 source diffusions, where the 625 µm card carried the drain's figures.

**The choice is a grid, not a guess.** Above the OTA's first pole the return
ratio is gm_OTA · |plant| / (2π f C), so the capacitor sets where the loop
crosses unity, and the phase there is the plant's. The capacitor was swept on
the **previous** netlist by an ideal capacitor at `VCMFB_A` (`cvcm`, negative
values subtract), G75 × {−4, −3, −2, −1, +1, +2} pF, fleet job
`klt-sim-a8ecf196259c` (450 units, 2026-12-27, `results/issue-339/final/cap-exploration/`),
with the committed `results/issue-339/report.json.gz` as its 0 pF column. The
lowest margins, both states equal:

| Condition | f_ug at 0 pF (MHz) | −4 pF | −3 pF | −2 pF | −1 pF | 0 pF | +1 pF | +2 pF |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| `fs/125C/1.62/3.63` | 6.2 | 45.53 | 45.22 | 44.92 | 44.64 | 44.37 | 44.12 | 43.88 |
| `fs/125C/1.98/3.63` | 8.3 | 45.49 | 45.29 | 45.08 | 44.85 | 44.61 | 44.37 | 44.12 |
| `fs/27C/1.98/3.63` | 11.4 | 45.55 | 45.47 | 45.34 | 45.17 | 44.97 | 44.75 | 44.52 |
| `fs/27C/1.62/3.63` | 9.7 | 46.23 | 45.99 | 45.74 | 45.46 | 45.18 | 44.89 | 44.60 |
| `fs/125C/1.80/3.30` | 7.5 | 46.29 | 46.13 | 45.96 | 45.77 | 45.58 | 45.38 | 45.18 |
| `fs/-40C/1.98/3.63` | 14.8 | **45.44** | 45.56 | 45.60 | 45.57 | 45.49 | 45.36 | 45.20 |
| `fs/-40C/1.62/3.63` | 13.5 | 46.09 | 46.08 | 46.01 | 45.89 | 45.73 | 45.54 | 45.33 |
| `ff/125C/1.62/3.63` | 8.3 | 49.37 | 49.03 | 48.69 | 48.35 | 48.01 | 47.67 | 47.34 |
| `tt/27C/1.80/3.30` | 11.3 | 55.28 | 55.52 | 55.66 | 55.73 | 55.74 | 55.71 | 55.64 |
| `ss/-40C/1.98/2.97` | 17.3 | 51.10 | 53.05 | 54.81 | 56.40 | 57.84 | 59.15 | 60.34 |
| **lowest of the 75** | | **45.44** | **45.22** | 44.92 | 44.64 | 44.37 | 44.12 | 43.88 |
| conditions under 45° | | **0** | **0** | 1 | 2 | 3 | 4 | 4 |

Two `fs` conditions pull against each other. The loop's phase is flattest
and worst around 6–7 MHz for `fs`, so `fs/125C/1.62/3.63` (the slowest
crossover) gains about 0.3° per pF removed as its crossover rises; but
`fs/-40C/1.98/3.63` already crosses near 15 MHz and loses margin once more
than about 3 pF is removed. Between them the passing window is narrow, and its
floor is **45.4° at −4 pF**: a quarter of the capacitance. The 480 µm width
is that point (16 pF × 480/625 ≈ 12.3 pF, about −3.7 pF against the ideal
sweep, the difference being the ≈2 pF at the node that does not scale). The
margin is thin by construction — the two binding conditions are 45.4° apart
from the limit in opposite directions — and it is a deterministic G75 result;
the Monte Carlo half of D2 is still not run.

### The G75 grid on the final driver

Fleet job `klt-sim-5681c5fb50bf` (75 units, launched 16:56:51, done 17:00:29
UTC; its first submission at the 600 s capacity wait was refused, so it was
resubmitted with a 3000 s wait). **75 of 75 conditions pass 45° in both
states.** Every condition is in regulation (V_OS 1.2368 – 1.2488 V, the same
band as before: the capacitor does not move the operating point), every solve
is qualified, and no engine or measurement error occurred; 31 conditions carry
the dynamic-gmin-stepping recovery diagnostic the earlier grids also carried.
Per process, the lowest margin is `fs` 45.4°, `ss` 48.1°, `sf` 49.0°, `ff`
49.1°, `tt` 50.2°; the unity-gain frequency runs from 6.9 MHz
(`ss/125C/1.62/2.97`) to 25.2 MHz (`sf/-40C/1.98/3.63`); gain margin 11.5 –
22.7 dB. The lowest qualified in-regulation margin, and the point the step is
taken at, is **`fs/-40C/1.98/3.63` at 45.45°**.

The four points the criterion names, before and after (state 0 equals state 1
at every one of them):

| Condition | PM before, state 1 / 0 (°) | PM final, state 1 / 0 (°) | f_ug before → final (MHz) | GM final (dB) | V_OS final (V) |
|---|---:|---:|---:|---:|---:|
| `fs/27C/1.98/3.63` | 44.97 / 44.97 | **45.55 / 45.55** | 11.36 → 13.74 | 17.5 | 1.2415 |
| `fs/125C/1.98/3.63` | 44.61 / 44.61 | **45.47 / 45.47** | 8.25 → 9.89 | 19.5 | 1.2376 |
| `fs/125C/1.62/3.63` | 44.37 / 44.37 | **45.51 / 45.51** | 6.16 → 7.29 | 22.7 | 1.2380 |
| `fs/-40C/1.98/3.63` | 45.49 / 45.49 | **45.45 / 45.45** | 14.78 → 18.01 | 15.9 | 1.2436 |
| `tt/27C/1.80/3.30` (nominal) | 55.74 / 55.74 | **55.24 / 55.24** | 11.32 → 14.01 | 17.6 | 1.2441 |

The grid lands where the sweep said it would (45.44° predicted at the binding
condition, 45.45° measured; 45.53° / 45.49° predicted at the two 125 °C
points, 45.51° / 45.47° measured). The fourth row is the price: the condition
that was the best of the four becomes the worst of the grid as its crossover
rises to 18 MHz. The nominal point, re-read locally from the kept rawfiles with
`--bode` (which reproduces every `tian` scalar to the printed digit), is 55.24°
at 14.01 MHz, −124.8° there, −180° at 69.1 MHz and 17.6 dB of gain margin.

| Outcome at the condition | Conditions |
|---|---:|
| in regulation, phase margin ≥ 45° in both states (**pass**) | 75 |
| in regulation, phase margin < 45° in at least one state (**fail**) | 0 |
| DC common mode outside 1.175–1.325 V (**out of regulation**; margin shown, not counted as a pass) | 0 |
| inconclusive solve | 0 |
| solver error or missing required measurement | 0 |

| Condition | V_OS 1 / 0 (V) | T at 1 Hz (dB) | f_180 (MHz) | f_ug (MHz) | phase at f_ug (°) | PM state 1 (°) | PM state 0 (°) | GM (dB) | Outcome |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---|
| `tt/-40C/1.62/2.97` | 1.2479 / 1.2479 | 82.11 | 72.0 | 17.6 | -120.2 | 59.8 | 59.8 | 15.5 | pass |
| `tt/27C/1.62/2.97` | 1.2467 / 1.2467 | 75.91 | 63.7 | 12.6 | -120.6 | 59.4 | 59.4 | 17.6 | pass |
| `tt/125C/1.62/2.97` | 1.2442 / 1.2442 | 68.81 | 54.6 | 8.3 | -122.7 | 57.3 | 57.3 | 20.5 | pass |
| `tt/-40C/1.80/3.30` | 1.2458 / 1.2458 | 84.00 | 76.5 | 19.7 | -126.0 | 54.0 | 54.0 | 15.2 | pass |
| `tt/27C/1.80/3.30` | 1.2441 / 1.2441 | 79.06 | 69.1 | 14.0 | -124.8 | 55.2 | 55.2 | 17.6 | pass |
| `tt/125C/1.80/3.30` | 1.2410 / 1.2410 | 72.70 | 59.5 | 9.5 | -126.1 | 53.9 | 53.9 | 20.0 | pass |
| `tt/-40C/1.98/3.63` | 1.2440 / 1.2440 | 85.45 | 77.1 | 20.8 | -129.8 | 50.2 | 50.2 | 15.0 | pass |
| `tt/27C/1.98/3.63` | 1.2419 / 1.2419 | 80.27 | 70.4 | 14.7 | -128.0 | 52.0 | 52.0 | 17.5 | pass |
| `tt/125C/1.98/3.63` | 1.2383 / 1.2383 | 73.18 | 61.6 | 10.1 | -128.3 | 51.7 | 51.7 | 20.2 | pass |
| `tt/-40C/1.62/3.63` | 1.2440 / 1.2440 | 85.62 | 80.3 | 18.8 | -128.0 | 52.0 | 52.0 | 16.2 | pass |
| `tt/27C/1.62/3.63` | 1.2420 / 1.2420 | 79.22 | 72.1 | 13.6 | -126.8 | 53.2 | 53.2 | 18.4 | pass |
| `tt/125C/1.62/3.63` | 1.2384 / 1.2384 | 71.59 | 62.4 | 8.9 | -127.5 | 52.5 | 52.5 | 21.3 | pass |
| `tt/-40C/1.98/2.97` | 1.2478 / 1.2478 | 81.74 | 69.3 | 19.6 | -123.3 | 56.7 | 56.7 | 14.3 | pass |
| `tt/27C/1.98/2.97` | 1.2466 / 1.2466 | 76.67 | 62.4 | 13.7 | -122.3 | 57.7 | 57.7 | 16.8 | pass |
| `tt/125C/1.98/2.97` | 1.2441 / 1.2441 | 70.03 | 54.1 | 9.3 | -124.0 | 56.0 | 56.0 | 19.6 | pass |
| `ff/-40C/1.62/2.97` | 1.2469 / 1.2469 | 80.43 | 81.9 | 17.9 | -122.7 | 57.3 | 57.3 | 16.7 | pass |
| `ff/27C/1.62/2.97` | 1.2454 / 1.2454 | 75.64 | 73.1 | 13.1 | -123.4 | 56.6 | 56.6 | 18.7 | pass |
| `ff/125C/1.62/2.97` | 1.2424 / 1.2424 | 69.52 | 62.7 | 9.2 | -125.6 | 54.4 | 54.4 | 20.9 | pass |
| `ff/-40C/1.80/3.30` | 1.2449 / 1.2449 | 82.64 | 85.1 | 19.2 | -127.6 | 52.4 | 52.4 | 16.7 | pass |
| `ff/27C/1.80/3.30` | 1.2429 / 1.2429 | 78.15 | 76.2 | 14.2 | -127.4 | 52.6 | 52.6 | 18.6 | pass |
| `ff/125C/1.80/3.30` | 1.2393 / 1.2393 | 72.15 | 65.9 | 10.1 | -128.8 | 51.2 | 51.2 | 20.7 | pass |
| `ff/-40C/1.98/3.63` | 1.2432 / 1.2432 | 83.56 | 85.1 | 19.8 | -130.9 | 49.1 | 49.1 | 16.6 | pass |
| `ff/27C/1.98/3.63` | 1.2409 / 1.2409 | 78.60 | 77.1 | 14.6 | -130.3 | 49.7 | 49.7 | 18.7 | pass |
| `ff/125C/1.98/3.63` | 1.2368 / 1.2368 | 71.99 | 67.2 | 10.4 | -130.3 | 49.7 | 49.7 | 21.1 | pass |
| `ff/-40C/1.62/3.63` | 1.2432 / 1.2432 | 83.68 | 87.8 | 19.3 | -130.2 | 49.8 | 49.8 | 17.1 | pass |
| `ff/27C/1.62/3.63` | 1.2409 / 1.2409 | 78.91 | 79.5 | 14.3 | -129.6 | 50.4 | 50.4 | 19.1 | pass |
| `ff/125C/1.62/3.63` | 1.2369 / 1.2369 | 72.48 | 68.7 | 10.0 | -130.5 | 49.5 | 49.5 | 21.4 | pass |
| `ff/-40C/1.98/2.97` | 1.2469 / 1.2469 | 80.29 | 79.4 | 18.5 | -123.8 | 56.2 | 56.2 | 16.3 | pass |
| `ff/27C/1.98/2.97` | 1.2453 / 1.2453 | 75.47 | 70.9 | 13.5 | -124.5 | 55.5 | 55.5 | 18.4 | pass |
| `ff/125C/1.98/2.97` | 1.2423 / 1.2423 | 69.16 | 61.1 | 9.6 | -125.8 | 54.2 | 54.2 | 20.7 | pass |
| `ss/-40C/1.62/2.97` | 1.2488 / 1.2488 | 80.32 | 58.7 | 17.5 | -120.9 | 59.1 | 59.1 | 13.7 | pass |
| `ss/27C/1.62/2.97` | 1.2480 / 1.2480 | 74.93 | 51.6 | 12.0 | -119.4 | 60.6 | 60.6 | 16.1 | pass |
| `ss/125C/1.62/2.97` | 1.2462 / 1.2462 | 66.35 | 44.6 | 7.1 | -119.8 | 60.2 | 60.2 | 20.1 | pass |
| `ss/-40C/1.80/3.30` | 1.2467 / 1.2467 | 89.42 | 66.1 | 20.6 | -126.8 | 53.2 | 53.2 | 13.4 | pass |
| `ss/27C/1.80/3.30` | 1.2453 / 1.2453 | 79.70 | 59.6 | 14.2 | -123.5 | 56.5 | 56.5 | 15.9 | pass |
| `ss/125C/1.80/3.30` | 1.2427 / 1.2427 | 72.45 | 51.4 | 9.1 | -123.3 | 56.7 | 56.7 | 19.0 | pass |
| `ss/-40C/1.98/3.63` | 1.2448 / 1.2448 | 87.25 | 67.2 | 22.6 | -131.9 | 48.1 | 48.1 | 12.9 | pass |
| `ss/27C/1.98/3.63` | 1.2430 / 1.2430 | 81.68 | 61.9 | 15.5 | -126.8 | 53.2 | 53.2 | 15.6 | pass |
| `ss/125C/1.98/3.63` | 1.2398 / 1.2398 | 74.12 | 54.4 | 10.0 | -126.1 | 53.9 | 53.9 | 18.8 | pass |
| `ss/-40C/1.62/3.63` | 1.2449 / 1.2449 | 83.85 | 70.6 | 18.5 | -126.7 | 53.3 | 53.3 | 15.0 | pass |
| `ss/27C/1.62/3.63` | 1.2431 / 1.2431 | 78.01 | 62.9 | 12.8 | -124.4 | 55.6 | 55.6 | 17.4 | pass |
| `ss/125C/1.62/3.63` | 1.2401 / 1.2401 | 68.76 | 54.6 | 7.4 | -123.9 | 56.1 | 56.1 | 21.6 | pass |
| `ss/-40C/1.98/2.97` | 1.2488 / 1.2488 | 83.13 | 56.5 | 21.6 | -128.9 | 51.1 | 51.1 | 11.5 | pass |
| `ss/27C/1.98/2.97` | 1.2479 / 1.2479 | 77.60 | 51.6 | 14.4 | -123.0 | 57.0 | 57.0 | 14.5 | pass |
| `ss/125C/1.98/2.97` | 1.2459 / 1.2459 | 70.61 | 45.3 | 9.2 | -122.8 | 57.2 | 57.2 | 17.8 | pass |
| `sf/-40C/1.62/2.97` | 1.2482 / 1.2482 | 81.53 | 78.5 | 21.3 | -117.7 | 62.3 | 62.3 | 14.9 | pass |
| `sf/27C/1.62/2.97` | 1.2471 / 1.2471 | 76.73 | 70.9 | 14.9 | -114.9 | 65.1 | 65.1 | 17.1 | pass |
| `sf/125C/1.62/2.97` | 1.2448 / 1.2448 | 69.88 | 62.5 | 9.5 | -115.2 | 64.8 | 64.8 | 20.1 | pass |
| `sf/-40C/1.80/3.30` | 1.2461 / 1.2461 | 88.83 | 78.9 | 23.1 | -124.6 | 55.4 | 55.4 | 14.4 | pass |
| `sf/27C/1.80/3.30` | 1.2445 / 1.2445 | 80.20 | 72.1 | 16.2 | -120.7 | 59.3 | 59.3 | 16.7 | pass |
| `sf/125C/1.80/3.30` | 1.2415 / 1.2415 | 73.09 | 64.8 | 10.3 | -119.3 | 60.7 | 60.7 | 19.8 | pass |
| `sf/-40C/1.98/3.63` | 1.2443 / 1.2443 | 86.35 | 75.7 | 25.2 | -131.0 | 49.0 | 49.0 | 13.3 | pass |
| `sf/27C/1.98/3.63` | 1.2423 / 1.2423 | 80.18 | 71.8 | 16.8 | -124.1 | 55.9 | 55.9 | 16.6 | pass |
| `sf/125C/1.98/3.63` | 1.2389 / 1.2389 | 72.72 | 65.3 | 10.6 | -122.2 | 57.8 | 57.8 | 20.0 | pass |
| `sf/-40C/1.62/3.63` | 1.2443 / 1.2443 | 85.12 | 82.8 | 22.1 | -125.5 | 54.5 | 54.5 | 15.2 | pass |
| `sf/27C/1.62/3.63` | 1.2424 / 1.2424 | 80.26 | 75.8 | 15.8 | -122.4 | 57.6 | 57.6 | 17.4 | pass |
| `sf/125C/1.62/3.63` | 1.2389 / 1.2389 | 73.27 | 67.5 | 10.2 | -121.2 | 58.8 | 58.8 | 20.4 | pass |
| `sf/-40C/1.98/2.97` | 1.2482 / 1.2482 | 83.16 | 71.5 | 24.7 | -125.8 | 54.2 | 54.2 | 12.9 | pass |
| `sf/27C/1.98/2.97` | 1.2470 / 1.2470 | 77.02 | 67.0 | 16.0 | -117.8 | 62.2 | 62.2 | 16.2 | pass |
| `sf/125C/1.98/2.97` | 1.2447 / 1.2447 | 69.77 | 60.2 | 9.8 | -116.8 | 63.2 | 63.2 | 19.7 | pass |
| `fs/-40C/1.62/2.97` | 1.2475 / 1.2475 | 78.85 | 55.7 | 15.0 | -130.7 | 49.3 | 49.3 | 15.0 | pass |
| `fs/27C/1.62/2.97` | 1.2463 / 1.2463 | 73.38 | 48.8 | 10.8 | -131.2 | 48.8 | 48.8 | 17.3 | pass |
| `fs/125C/1.62/2.97` | 1.2439 / 1.2439 | 65.17 | 41.3 | 6.9 | -132.2 | 47.8 | 47.8 | 20.9 | pass |
| `fs/-40C/1.80/3.30` | 1.2454 / 1.2454 | 82.17 | 68.6 | 17.0 | -131.8 | 48.2 | 48.2 | 15.6 | pass |
| `fs/27C/1.80/3.30` | 1.2437 / 1.2437 | 77.64 | 60.1 | 12.8 | -132.2 | 47.8 | 47.8 | 17.3 | pass |
| `fs/125C/1.80/3.30` | 1.2404 / 1.2404 | 71.06 | 50.0 | 9.0 | -133.7 | 46.3 | 46.3 | 19.6 | pass |
| `fs/-40C/1.98/3.63` | 1.2436 / 1.2436 | 84.08 | 73.2 | 18.0 | -134.6 | 45.4 | 45.4 | 15.9 | pass |
| `fs/27C/1.98/3.63` | 1.2415 / 1.2415 | 79.62 | 64.4 | 13.7 | -134.5 | 45.5 | 45.5 | 17.5 | pass |
| `fs/125C/1.98/3.63` | 1.2376 / 1.2376 | 72.96 | 54.2 | 9.9 | -134.5 | 45.5 | 45.5 | 19.5 | pass |
| `fs/-40C/1.62/3.63` | 1.2437 / 1.2437 | 82.12 | 72.2 | 16.4 | -133.9 | 46.1 | 46.1 | 16.7 | pass |
| `fs/27C/1.62/3.63` | 1.2416 / 1.2416 | 76.24 | 63.4 | 11.7 | -133.8 | 46.2 | 46.2 | 19.0 | pass |
| `fs/125C/1.62/3.63` | 1.2380 / 1.2380 | 67.26 | 53.6 | 7.3 | -134.5 | 45.5 | 45.5 | 22.7 | pass |
| `fs/-40C/1.98/2.97` | 1.2475 / 1.2475 | 80.22 | 57.4 | 16.4 | -131.4 | 48.6 | 48.6 | 14.3 | pass |
| `fs/27C/1.98/2.97` | 1.2462 / 1.2462 | 75.80 | 50.6 | 12.5 | -132.0 | 48.0 | 48.0 | 16.1 | pass |
| `fs/125C/1.98/2.97` | 1.2435 / 1.2435 | 69.68 | 43.2 | 9.1 | -132.7 | 47.3 | 47.3 | 18.3 | pass |

### Closed-loop step: a deck long enough to grade this loop

The 240 ns deck was sized for the uncompensated loop's 156 MHz crossover. The
compensated loop crosses at 7–25 MHz, and the reducer's late window needs two
periods of that, so on the previous revision both steps were `ungradable` by
the bench's own criterion. The circuit, the load, the bias and the stimulus
are unchanged; the **request** changes. `request-step-nominal.json` now runs
**1 µs** on the same 10 ps grid — 100,001 samples, and the `npts` observer
must read exactly that — and reads its late window over **500–1000 ns**, 500 ns
wide: two periods of anything at 4 MHz or above, ten samples per period up to
10 GHz. The pre-step sample (19.99 ns), the early window (30–80 ns) and the
overshoot window (the step to the end of the run) keep their meaning; the
crossing observer counts the same adjacent-sample pairs of the late window at
1 MHz per crossing. `cmfb_step.spice` changes in its comment only.

The reducer reads the windows from the request (`StepDeck.from_request`)
instead of hard-coding 24,001 samples and 50 ns, and refuses a request whose
observers disagree with its own duration: an overshoot window that stops
early, a crossing observer off the late window or at the wrong scale, a
duration that is not a whole number of samples, a step of another size, two
states measuring different windows. The report's actual sample count must
equal the request's, so a run cut short at any length stays `ungradable`, as
does a trace still moving in its late window (3 mV of late range on a
monotonic rise, or a shift outside 18–22 mV). The 240 ns request that produced
every earlier step report is kept as
`results/issue-339/request-step-nominal.json`; the two earlier record sections
are graded against it (`--step-deck`, and in the tests), and their tables and
verdicts are byte-identical to before. Their summaries gained, additively, the
per-state window qualification that says why they were ungradable (0.31–0.57
of a period in a 50 ns window).

Window qualification at the two stepped conditions, from the final grid's
unity-gain frequencies (state 1; state 0 equal to four digits):

| Condition | AC PM (°) | f_ug (MHz) | period (ns) | late window | periods in window | samples per period | samples read (npts) |
|---|---:|---:|---:|---:|---:|---:|---:|
| `tt/27C/1.80/3.30` | 55.2 | 14.01 | 71.4 | 500 ns | 7.0 | 7137 | 100001 |
| `fs/-40C/1.98/3.63` | 45.4 | 18.01 | 55.5 | 500 ns | 9.0 | 5553 | 100001 |

Both steps are gradable, and both agree with the AC verdict: 4 agreements,
0 disagreements, 0 ungradable. The table rounds the overshoot to a whole
percent; the readings are **19.01 %** at nominal and **29.86 %** at the
worst-margin point against the 30 % limit, with late ranges of 1.5 µV and
0.4 nV and shifts of 19.97 mV. The worst point's crossing estimates (2172
and 9993 MHz) are the diagnostic observer counting solver-noise crossings of
the late mean on a trace flat to under a nanovolt; the reducer consults that
observer only when the late range exceeds 2 mV, so it does not enter the
verdict. For comparison, the previous netlist's worst point
(`fs/125C/1.62/3.63`, 44.4°) read 33 % in the 240 ns deck against a baseline
still 0.66 mV short of settled, and reads 28.83 % here on the final
netlist (`step-fs125-162-363-local.json`, local, same deck and windows): the
long window is what makes that reading a measurement rather than a bound.

| Condition | AC PM (°) | AC verdict | AC f_180 (MHz) | late mean shift (mV) | range 30–80 ns (mV) | range 500–1000 ns (mV) | overshoot (%) | late mean-crossing estimate (MHz) | Transient verdict | Agrees? |
|---|---:|---|---:|---:|---:|---:|---:|---:|---|---|
| `tt/27C/1.80/3.30`, state 1 | 55.2 | well_damped | 69.1 | 19.97 | 12.04 | 0.00 | 19 | 1.0 | well_damped | yes |
| `tt/27C/1.80/3.30`, state 0 | 55.2 | well_damped | 69.1 | 19.97 | 12.04 | 0.00 | 19 | 1.0 | well_damped | yes |
| `fs/-40C/1.98/3.63`, state 1 | 45.4 | well_damped | 73.2 | 19.97 | 10.21 | 0.00 | 30 | 2172.0 | well_damped | yes |
| `fs/-40C/1.98/3.63`, state 0 | 45.4 | well_damped | 73.2 | 19.97 | 10.21 | 0.00 | 30 | 9993.0 | well_damped | yes |

### Controls on the final driver

Both matched controls, unchanged, re-run locally at nominal on this netlist:
the stabilising control's 30 nF at `VCMFB` gives **80.18°** in both states
(`pass`), and the negative control's further 3 nF at `VCMS` lowers it to
**9.17°** (`fail`). The bench still discriminates.

### Provenance

| Field | Value |
|---|---|
| DUT netlist sha256 | `4bb17385ec8a546aa02d367459fc769c8ea9763e74864322e862bb2eb149261a` (`design/driver/driver.spice`, netlisted from `driver.sch` by klt 0.9.1, read by `gen_probe.py` by path; `design/lvds_tx_analog.spice` `43c5adcfdae07ef0315576f6e64c05ba78d3a19d071262e954018c1b5fbf60f1`) |
| Probe driver sha256 | `dcc4087f7e6b6084b65874f83dfc4da2c02dd5c8de5aa51e7c54026d7bdda313` |
| Testbench sha256 | `cmfb_loop.spice` unchanged (`c4c6eacb…a9f74a8`); `cmfb_step.spice` `a2d0841cefa19b8de3cbf3393637893ca20fd990582ff9539519090859611a75` (comment only) |
| Requests | `request.json` unchanged (`fa1647e9…162d`); `request-step-nominal.json` `54f41dcd512fdec80f10dd7eb58b230b34fb0e5a4ebc86e4de53d4e013d57845` (the 1 µs deck); the 240 ns one kept at `results/issue-339/request-step-nominal.json` (`7502193e…3444c`) |
| Pad cell, PDK, model library | unchanged: `11be4ca2…f18e116`; sky130A `f6eeac7d…`; `sky130.lib.spice` `17c208a6…` |
| Client | `klt 0.10.14.dev890+g7f510ae0cc2a`, KLayout 0.30.14 |
| Engine | local runs ngspice 47, binary sha256 `39ca1adb826660324c3626f72bd946ec40704f0f3fc8e243c623f76e24b3eee2`; the grids fleet ngspice 47 binary sha256 `b53a1e335ff21d2f323fcc433dc74e6d3f28f8e1004ed3525c8511c3cf784c9e` |
| Backends | `batch` for the G75 grid (job `klt-sim-5681c5fb50bf`, 75 units) and the capacitor sweep (`klt-sim-a8ecf196259c`, 450 units); `local` for the nominal Bode run, both steps, the controls and the extra step |

Results are in `results/issue-339/final/`: the grid report and its receipt,
`nominal-local.json` (the kept rawfiles of the Bode cross-check), both step
reports with the generated `request-step-worst.json`, the extra step at the
previous worst point, both controls, `summary.json` and the sweep under
`cap-exploration/`. Reproduce:

```sh
export PDK_ROOT="${PDK_ROOT:-$HOME/.ciel}"
out=$(mktemp -d)
./run-ac.sh request.json --backend batch --wait-for-capacity 600 --report-out "$out/report.json.gz"
python3 summarize.py "$out/report.json.gz" --worst-step-request "$out/request-step-worst.json"
python3 summarize.py --run-step request-step-nominal.json --report-out "$out/step-nominal.json"
python3 summarize.py --run-step "$out/request-step-worst.json" --report-out "$out/step-worst.json"
./run-ac.sh request-posctl.json --backend local --report-out "$out/matched-positive.json"
./run-ac.sh request-negctl.json --backend local --report-out "$out/matched-negative.json"
python3 summarize.py "$out/report.json.gz" --step "$out/step-nominal.json" --step "$out/step-worst.json" \
    --negctl "$out/matched-positive.json" --negctl "$out/matched-negative.json" --tables
```

The capacitor sweep ran on the previous (16 pF) netlist, so replaying it
needs that tree: `cap-exploration/request.json` names `cmfb_loop.spice` beside
itself and belongs in the bench directory of commit `fd4ed6b` (PR #354). The
extra step at the previous worst point runs the final driver and is replayed
in place:

```sh
base=$(mktemp -d)/base
git worktree add --detach "$base" fd4ed6b
cp results/issue-339/final/cap-exploration/request.json "$base/sim/driver-cmfb/request-cap-sweep.json"
(cd "$base/sim/driver-cmfb" && ./run-ac.sh request-cap-sweep.json --backend batch \
    --wait-for-capacity 600 --report-out "$out/cap-sweep.json.gz")
git worktree remove --force "$base"
python3 summarize.py --run-step results/issue-339/final/request-step-fs125-162-363.json \
    --report-out "$out/step-fs125-162-363.json"
```

The fleet refused the grid's first launch for capacity (`batch_no_capacity`,
`batch_concurrency_cap`: 50 instances, 42 waiting launches) through its 600 s
wait, and the DC and transient grids likewise; they were resubmitted with a
3000 s capacity wait and ran. That is a fleet condition, not a bench one.

### What this addendum does not say

- It closes no spec row. D2 remains statistical: the Monte Carlo half, the
  D3 pre-emphasis settings and the transient evidence at two rates are owed.
- **The margin is thin by construction.** The lowest G75 phase margin is
  45.45° and the worst-point overshoot 29.86 % against a 30 % limit; both are
  deterministic G75 readings inside their limits, with under 0.5° and 0.2
  points to spare. The capacitor is the only knob this topology has (above
  the OTA's first pole the return ratio is gm · |plant| / (2π f C), so C only
  chooses *where on the plant's phase curve* the loop crosses), and the two
  binding `fs` conditions pull that choice in opposite directions: of the
  sampled settings, the best has a G75 floor of 45.4°. Capacitances between
  the sampled values were not simulated, so this does not show that no
  capacitor does better, nor that a comfortable margin requires a topology
  change. A zero in the loop (a series resistance with `XCC`, or another
  compensation) is a candidate for one; it would need a decision record and
  is not attempted here.
- It grades the loop with the driver enabled and pre-emphasis off, in both
  static data states, schematic level. With `EM0`/`EM1` raised three more
  slices hang on `NG`; that is not simulated here. Nothing is post-layout.
- The capacitor adds its own parasitics to the node the compensation relies
  on; the sweep above was an ideal capacitor beside the previous MOS one,
  and the final grid is the evidence that the real device lands where the
  sweep said.

### Note for layout (#185): `XCC`

`XCC` is now `L=10 W=480 nf=32`: 32 fingers of 15 µm, 16 drain and 17 source
diffusions, about 4 800 µm² of gate (it was 6 250 µm², 19.53 µm fingers).
Its annotations now follow the pinned symbol's convention (`ad` = `pd` on the
16 drains, `as` = `ps` on the 17 sources: `ad=as` no longer), so the
discrepancy the 2026-12-26 note described is closed. Drain, source and body
are all on `VSSIO`.

### Driver benches re-run on the final netlist

The circuit changed, so the DC G75 grid and the transient G75 grids at
1 Gb/s and 400 Mb/s were re-run on this revision and appended to their
records: `../driver-dc/RECORD.md` (addendum of 2026-12-27) and
`../driver-tran/RECORD.md` (r6-final). The capacitor does not move the DC
operating point, and the DC grid is unchanged card for card; the transient
readings and their misses are recorded there.
