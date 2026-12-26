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
klt sim request-step-nominal.json --backend local --report-out "$out/step-nominal-r2.json"
klt sim "$out/request-step-worst.json" --backend local --report-out "$out/step-worst.json"
./run-ac.sh request-posctl.json --backend local --report-out "$out/matched-positive.json"
./run-ac.sh request-negctl.json --backend local --report-out "$out/matched-negative.json"
```

Reproduce the tables from the committed reports below. Set `reports="$out"`
to reduce a fresh grid and its corresponding steps and controls.

```sh
reports=results
python3 summarize.py "$reports/report.json.gz" \
    --step "$reports/step-nominal-r2.json" --step "$reports/step-worst.json" \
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
`python3 summarize.py results/rising-control-ac.json.gz --step results/rising-control-step.json.gz --tables`.

## What this record does not say

- It does not close row D2, in whole or in part: D2 is statistical and its
  Monte Carlo half, its pre-emphasis settings and its transient evidence at
  two rates are all still owed.
- It does not propose a fix. Changing the CMFB or its compensation is out of
  scope here; the Bode table above says where the poles are for whoever does.
- It does not speak for post-layout, where the sense resistors' parasitic
  capacitance and the `VCMS` routing add to the pole this bench shows.
- The spec is **PROPOSED**: every comparison against 45° is provisional.
