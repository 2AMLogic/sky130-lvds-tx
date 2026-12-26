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

**The loop is unstable at the nominal point, and the G75 grid did not run.**
At `tt` / 27 °C / 1.80 V / 3.30 V — run first, as the issue asks — the return
ratio has **−50.5° of phase margin** and **−14.9 dB of gain margin** in both
data states: the phase crosses −180° at 70.7 MHz with 14.9 dB of gain still
above 0 dB, and reaches −230.5° at the 155.8 MHz unity-gain crossing. The
closed-loop step agrees: a 20 mV step on `VCMREF` grows into a sustained
**1.70 V peak-to-peak oscillation at 70.0 MHz**, the frequency at which the AC
bench says the phase crosses −180°. Row D2's phase-margin half **misses at the
nominal point**.

It is **not graded at the other 74 conditions**. Every launch of the 75-unit
grid on the Spot batch fleet was refused for capacity (`batch_no_capacity`)
for the whole session (see "Provenance"), and the host rules forbid running
the grid on the dispatch worker. So the record is one miss and 74 missing,
**not 1 of 75**: row D2 is not closed, and nothing below says how the other
conditions behave. The re-run is one command once the fleet admits a launch.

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
to equal a fresh generation. The bench therefore re-runs unchanged on a
re-sized driver, and a stale probe cannot survive the item-9 inventory, which
hashes it.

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

`summarize.py` reads the `klt sim` report and sorts every condition into one
of four outcomes. A condition **passes** only if its DC common mode is inside
the 1.175–1.325 V regulation band **and** the phase margin is ≥ 45° in both
data states. A condition in regulation whose margin is below 45° in either
state **fails**. A condition whose common mode is outside the band is **out of
regulation**: its margin is printed but not counted as a pass, because the
linearised loop at a saturated operating point is not the loop that runs. A
condition with no margin at all (an errored or inconclusive solve, or no
falling 0 dB crossing because the loop gain never reaches 0 dB) is an
**error** and is listed.

## Provenance

| Field | Value |
|---|---|
| Repo base commit | `e324dc37350ee060db03d80c8d257ad05dd64758` (`main` with PR #186 merged; the files below are content-hashed) |
| DUT netlist sha256 | `f478e74d71d625e560f0f289af3fac3681d5714233b1d2666e5ecefeaffd6811` (`design/driver/driver.spice`, read by `gen_probe.py` by path, never copied by hand) |
| Probe driver sha256 | `30059875c10431bab10f73e9e619b6702d2ccd7ec4b32d79f74b91281c3d4b75` (`driver_cmfb_probe.spice`, generated; differs from the DUT by the cut and three pins only) |
| Testbench sha256 | `c4c6eacb7f845ac28930ae91792a76c3dc5425d2adbce9b313ebb4fb0a9f74a8` (`cmfb_loop.spice`), `92657995da7d205f40f55a9c14483cf092763101df7612feed7a06afbe4f782d` (`cmfb_step.spice`) |
| Pad cell sha256 | `11be4ca2e27e2f1fa4968792dd61a3af6a8bad9f7f755e344a306ff54f18e116` (`design/pad_cell/pad_cell.spice`, `.include`d by path) |
| PDK | sky130A, open_pdks `f6eeac7dad085ffcc829ccfd721f7b4ce39edcf7` (`~/.ciel`) |
| Model library sha256 | `17c208a699228f5acb87bf59c09c22a4c4d3937b6766b4957737d34e8e075f64` (`sky130.lib.spice`) |
| Client | `klt 0.10.12.dev16+g9ff9a5764e1a`, klayout 0.30.14 |
| Engine | ngspice 47, local, binary sha256 `39ca1adb826660324c3626f72bd946ec40704f0f3fc8e243c623f76e24b3eee2` |
| ngspice init | `set wnflag=1`, `set num_threads=1`, declared in the request (`options.ngspice_init`) |
| Backend | `local`, one unit per request — the batch fleet refused every launch (below) |
| Grid job | `klt-sim-170a15e2d1dc`, submitted 2026-12-25T23:50Z with `--wait-for-capacity 2400`, never launched; earlier attempts `klt-sim-bce2d3d55563` (failed after its 600 s wait) and `klt-sim-68244ddc6aae` / `klt-sim-8f461b931ffd` (cancelled, superseded by the final deck) |

The fleet's refusal, in the client's words at every attempt: `launch refused
[batch_no_capacity] -- batch-fleet-provision.sh launch failed (exit 75): ...
N vCPU already running + M vCPU in flight (launches admitted but not yet in
the inventory, 2am#9936) ...`. `klt sim --list-jobs` showed the shared budget
over-reserved throughout — at 23:46Z, 96 vCPU in use and 448 vCPU reserved by
14 launch reservations against a 224 vCPU budget, the oldest 21 h 40 min old.
That is an infrastructure fault, not a property of this bench; it is recorded
as harness friction.

Reproduce — the grid, when the fleet admits a launch, then the reduction of
whatever reports are committed (`summarize.py` takes the loop report, any
number of `--step` and `--negctl` reports, and prints the tables below):

```console
PDK_ROOT=~/.ciel klt sim sim/driver-cmfb/request.json \
    --backend batch --wait-for-capacity 600 \
    --report-out sim/driver-cmfb/results/report.json.gz
cd sim/driver-cmfb && python3 summarize.py results/nominal-local.json \
    --step results/step-nominal-local.json \
    --negctl results/nominal-local.json --negctl results/negctl-10p-local.json \
    --negctl results/negctl-3n-local.json --negctl results/posctl-local.json \
    --out results/summary.json --tables
```

The nominal point and every control below are single-unit requests and ran
locally, as the host rules allow:

```console
cd sim/driver-cmfb
klt sim request-nominal.json --backend local -o /tmp/cmfb/nom \
    --report-out results/nominal-local.json
klt sim request-step-nominal.json --backend local -o /tmp/cmfb/step \
    --report-out results/step-nominal-local.json
klt sim request-posctl.json --backend local -o /tmp/cmfb/pos \
    --report-out results/posctl-local.json
```

Results, each committed as `klt sim` wrote it: `results/nominal-local.json`
(the loop gain at the nominal point), `results/step-nominal-local.json` (the
closed-loop step), `results/posctl-local.json` and
`results/negctl-{10p,3n}-local.json` (the controls; the two `negctl` files
are two `cextra` values of `request-negctl.json`, run one unit at a time by
the same deck through `corners.params`). `results/summary.json` is
`summarize.py`'s reduction of them; every table below is its output verbatim,
and `test_summarize.py` holds this record to it.

## Results

Every table in this section is `summarize.py --tables` output.

| Outcome at the condition | Conditions |
|---|---:|
| in regulation, phase margin ≥ 45° in both states (**pass**) | 0 |
| in regulation, phase margin < 45° in at least one state (**fail**) | 1 |
| DC common mode outside 1.175–1.325 V (**out of regulation**; margin shown, not counted as a pass) | 0 |
| no margin at all (errored or inconclusive solve, or no unity-gain crossing) | 0 |

| Condition | V_OS (V) | T at 1 Hz (dB) | f_180 (MHz) | f_ug (MHz) | phase at f_ug (°) | PM state 1 (°) | PM state 0 (°) | GM (dB) | Outcome |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---|
| `tt/27C/1.80/3.30` | 1.2454 | 81.44 | 70.7 | 155.8 | -230.5 | -50.5 | -50.5 | -14.9 | fail |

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

The two data states agree to within 1 × 10⁻⁷ relative on every scalar: they
are mirror images, and the common-mode loop sees the same circuit in both.

### What is not in this table

The other 74 G75 conditions. The last committed DC grid, on the driver
before the one now on `main` (`fa2255fba8d8…`,
`sim/driver-dc/results/issue-325/`), puts 9 of the 75 outside the regulation
band; on this driver they are ungraded. How
the regulation band, the loop gain and the margin move together across
process, temperature and supply is exactly what the grid exists to measure,
and it has not been measured.

## Cross-check: closed-loop step on VCMREF

`cmfb_step.spice` includes the committed `driver` by path, unmodified: the
loop is closed and the deck is the real circuit, which also checks that the
probe driver's cut did not alter the loop. `VCMREF` steps +20 mV at 20 ns and
the common mode is read on a 10 ps grid over two fixed windows. "Well damped"
is defined before the fact: the late ripple under a tenth of the step and the
overshoot under 30 % (a second-order loop at 45° of phase margin overshoots
about 23 %). The ringing column counts the late window's mean crossings.

Only the nominal point is stepped. The issue also asks for the worst-margin
condition of the grid, which cannot be named until the grid runs; that step
is owed, not skipped.

| Condition | AC: PM state 1 / state 0 (°) | AC verdict | AC f_180 (MHz) | step settled to (mV) | ripple 30–80 ns (mV) | ripple 190–240 ns (mV) | overshoot (%) | ringing (MHz) | Transient verdict | Agrees? |
|---|---:|---|---:|---:|---:|---:|---:|---:|---|---|
| `tt/27C/1.80/3.30`, state 1 | -50.5 / -50.5 | rings | 70.7 | 53.98 | 1709.25 | 1696.59 | 4925 | 70.0 | rings | yes |
| `tt/27C/1.80/3.30`, state 0 | -50.5 / -50.5 | rings | 70.7 | 53.98 | 1709.25 | 1696.59 | 4925 | 70.0 | rings | yes |

## Negative control

The issue asks for a negative control: enough extra capacitance on `VCMS` to
spoil the margin, and a failure reported. At the nominal point the committed
loop already fails, so the control was run to show two things one number
cannot: that the bench's margin *moves* with the `VCMS` pole, and that the
bench is not a machine that says fail. Each row is one unit of the same deck
with `corners.params` setting `cextra` (on `VCMS`) or `cvcm` (on the
amplifier output `VCMFB_A`); `request-negctl.json` holds the nine-point
`cextra` sweep for the fleet, `request-posctl.json` the one `cvcm` unit.

| Condition | C on VCMS (pF) | C on VCMFB_A (nF) | PM state 1 / state 0 (°) | GM state 1 (dB) | f_ug (MHz) | Outcome |
|---|---:|---:|---:|---:|---:|---|
| `tt/27C/1.80/3.30` | 0 | 0 | -50.5 / -50.5 | -14.9 | 155.8 | fail |
| `tt/27C/1.80/3.30` | 0 | 30 | 60.2 / 60.2 | 69.0 | 0.2 | pass |
| `tt/27C/1.80/3.30` | 10 | 0 | -20.0 / -20.0 | -49.3 | 24.4 | fail |
| `tt/27C/1.80/3.30` | 3000 | 0 | -24.2 / -24.2 | -21.9 | 2.0 | fail |Read the rows:

- **Extra capacitance on `VCMS` does not bring the loop to 45°, at either
  value.** It pulls the `VCMS` pole down until it is the dominant one: the
  phase crossover falls from 70.7 MHz to 1.9 MHz (10 pF) and 0.67 MHz (3 nF)
  with the gain there still tens of dB above unity, and the phase margin
  stays negative (−20.0°, −24.2°). The gain margin is what spoils: −14.9 dB
  as committed, −49.3 dB at 10 pF. The bench reports **fail** at every
  `cextra`, which is the control the issue asks for. The curator's caution
  that the margin can recover once the pole is dominant shows up here as the
  phase margin becoming *less* negative, never positive: with 81 dB of loop
  gain the unity-gain crossing would have to fall below about 20 kHz to
  clear the amplifier's own pole, which takes microfarads on `VCMS`.
- **The bench reports a pass for a damped loop.** 30 nF on the amplifier
  output makes that pole dominant — unity-gain at 232 kHz with −119.8° of
  phase there, **60.2° of phase margin**, 69 dB of gain margin — and the same
  bench, request shape and grader say **pass**. It is a bench control, not a
  proposal: 30 nF is not a value this block can build, and a 232 kHz loop
  would not hold the common mode against data. It is here so the failures
  above are known to be the loop's and not the bench's.

## What this record does not say

- It does not close row D2, in whole or in part: D2 is statistical and its
  Monte Carlo half, its pre-emphasis settings and its transient evidence at
  two rates are all still owed.
- It does not propose a fix. Changing the CMFB or its compensation is out of
  scope here; the Bode table above says where the poles are for whoever does.
- It does not speak for post-layout, where the sense resistors' parasitic
  capacitance and the `VCMS` routing add to the pole this bench shows.
- The spec is **PROPOSED**: every comparison against 45° is provisional.
