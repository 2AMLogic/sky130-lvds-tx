# Powered driver transient record

The schematic misses the proposed 1 Gb/s target and the 400 Mb/s fallback. These are **simulated** results over G75. The proposed spec awaits ratification, E4 still needs its Monte Carlo evidence, and W1 still needs the serializer contribution. T1 item 5 remains open.

## Results

The results below come from grading the corrected batch reports for per-pad E5 and folded E9. Each rate covers the 75 process, temperature and paired-rail tuples in the DC request, including both crossed supplies. The control runs at a separate corner outside those totals. [1 Gb/s fleet summary](results/r2/fleet-attempt/summary-1g.json) · [400 Mb/s fleet summary](results/r2/fleet-attempt/summary-400m.json) · [Control fleet summary](results/r2/fleet-attempt/summary-control.json)

| Binding limit | 1 Gb/s value (signed margin), corner | 400 Mb/s value (signed margin), corner |
|---|---|---|
| E5 100 ps minimum | 0.10 ps (-99.90) at `sf/-40C/1.62/3.63`, PADP bit 145 | 0.10 ps (-99.90) at `tt/-40C/1.62/3.63`, PADP bit 223 |
| E5 maximum (400 ps / 1 ns) | 662.50 ps (-262.50) at `ss/125C/1.62/2.97`, PADN bit 228 | 2197.40 ps (-1197.40) at `ff/-40C/1.98/3.63`, PADP bit 239 |
| E9 height minimum (150 / 120 mV) | 101.16 mV (-48.84) at `sf/-40C/1.62/2.97` | 103.81 mV (-16.19) at `sf/-40C/1.62/2.97` |
| E9 width minimum (0.75 / 1.50 ns) | 0.9083 ns (+0.1583) at `sf/-40C/1.62/2.97` | 2.4023 ns (+0.9023) at `sf/-40C/1.62/2.97` |
| E4 dynamic maximum (150 mV) | 1668.39 mV (-1518.39) at `sf/-40C/1.62/2.97` | 1666.97 mV (-1516.97) at `sf/-40C/1.62/2.97` |
| W1 subtotal, 30 mW at any corner | 14.40 mW (+15.60) at `ff/27C/1.98/3.63` | No applicable limit |
| W1 subtotal, 20 / 18 mW at nominal TT | 12.44 mW (+7.56) at `tt/27C/1.80/3.30` | 12.18 mW (+5.82) at `tt/27C/1.80/3.30` |

| Measure | 1 Gb/s | 400 Mb/s |
|---|---:|---:|
| E5 conditions passing all 128 pad edges | 0 / 75 | 0 / 75 |
| E5 edges in band | 3331 | 3071 |
| E5 edges below 100 ps | 5180 | 3636 |
| E5 edges above the maximum | 475 | 1538 |
| E5 edges unmeasurable | 614 | 1355 |
| E9 height passes | 73 / 75 | 73 / 75 |
| E9 folded width passes | 75 / 75 | 75 / 75 |
| E4 dynamic passes | 0 / 75 | 0 / 75 |
| E9 conditions passing both limits | 73 / 75 | 73 / 75 |
| W1 total power unverified | 75 / 75 | 75 / 75 |

Each rate has 9,600 expected E5 pad edges. The nine PRBS observers matched the expected bits at all 675 corner/sample combinations per rate. The 0.10 ps E5 minimum at 1 Gb/s comes from an interpolated crossing of a 0.264 mV local PADP excursion. The timestamps and endpoint levels identify this near-flat bit. The E4 excursion exceeds the 150 mV cap at every corner. The folded eye height is weakest at the low-core, low-I/O, cold SF corner at both rates.

## What was measured

One instance of `design/lvds_tx_analog.spice` includes both DDR muxes, predriver, driver with CMFB and both pad cells. The netlist at `e27999f` has SHA-256 `b90b61fd221bb1d46e3a4aad0b670331218d43be473d03a08ab84e86af19d28f`. The schematic predates the sizing work in #166. The design load is 100 Ω across the pair and 1.0 pF from each pad to ground. The ideal stimulus, load and references follow DR-007. IREF is 54.3 µA, VCMREF is 1.25 V, EN tracks VCCD and pre-emphasis is off, as in the [driver DC bench](../driver-dc/RECORD.md).

The PRBS-7 sequence uses x⁷ + x⁶ + 1 and seed `0x01`. Bit 0 launches at one unit interval (UI). Even bits use D0 on rising clock edges and odd bits use D1 on falling edges. After settling, bits 127–253 span one full period with 64 transitions. The UI is 1 ns or 2.5 ns. The fixed sampling time for bit *i* is `(i + 1.5) × UI + 360 ps`. The nominal chain latency sets the 360 ps offset. Nine signed differential samples per corner check the seeded sequence across word boundaries and the wrap.

- **E5** measures PADP and PADN independently. Each pad's voltages at the assigned launch and the following launch define its local starting and ending levels. The first 20% and 80% crossings must occur in order within that interval, with the expected polarity. The report retains the endpoint voltages and timestamps. A reversed excursion or unavailable crossing is an unmeasurable edge. The duration describes the achieved local swing and has to be interpreted with the eye height.
- **E9 width** uses every settled sign change of PADP − PADN, including recrossings. The grader linearly interpolates each zero between adjacent solver samples, then folds the crossing time modulo one UI relative to the launch clock. The common opening is `UI × (1 − latest_phase + earliest_phase)`. Each expected PRBS transition also needs a directed crossing within its assigned bit. The only width limits are the proposed minima of 0.75 ns and 1.50 ns.
- **E9 height** is the lowest differential one level minus the highest differential zero level over all 127 sample strobes. Each strobe has a 4 ps flat top and 0.5 ps ramps. The height minima are 150 and 120 mV.
- **E4 dynamic** measures the peak-to-peak value of (PADP + PADN)/2 over the settled period. The 150 mV cap applies at both rates. The DC bench covers static behavior. The local-mismatch Monte Carlo run is outstanding.
- **W1** reports the time average of −(I(VVCCD) × VCCD + I(VVDDIO) × VDDIO). The analog subtotal is available at every corner. At 1 Gb/s it is compared with 30 mW everywhere and 20 mW at nominal TT. At 400 Mb/s only nominal TT has a limit, 18 mW. Total lane power is marked `unverified` at every condition. The serializer estimate in `flow/serializer/sta.response.json` uses engine-default activity; a serializer contribution at matching activity, rate and core corner is outstanding.

The summaries enumerate the requested cards for each expected step and corner. A row passes only when every required measure is present and passes. A known violation yields a failed row, with missing counts also retained. With no known violation, an incomplete row is marked missing. Binding corners minimize the signed margin separately for each limit, in the quantity's own unit. For a lower limit the margin is value minus limit. For an upper limit it is limit minus value.

## Negative control

At nominal TT and 400 Mb/s the reference uses 2 pF per pad. The control increases only that capacitance to 22 pF. Detection requires the same bit on the same pad to move from inside 100–1000 ps to above 1000 ps, on both pads. The 2 pF reference itself has misses, so the comparison is paired by edge.

| Step | In band | Below 100 ps | Above 1 ns | Unmeasurable |
|---|---:|---:|---:|---:|
| Reference, 2 pF | 66 | 47 | 10 | 5 |
| Control, 22 pF | 12 | 0 | 116 | 0 |

**58 paired edges detect the load change**, 30 on PADP and 28 on PADN. For bit 139, PADP rise goes from 163.9 to 1084.8 ps and PADN fall goes from 112.2 to 1002.1 ps. The control summary lists all 58 edge IDs. [Fleet control report](results/r2/fleet-attempt/report-control.json.gz)

## Reproduction

The fleet and local r2 reports use ngspice 47 and record client klayout `0.30.12`. The fleet reports identify klt client `0.9.3.dev2586+g9bac82596e2f` and runner `0.9.0`. The local comparison reports identify klt `0.9.3.dev2575+g6bd18bbc8637`. The pinned sky130A PDK is open_pdks `f6eeac7dad085ffcc829ccfd721f7b4ce39edcf7`. Its `sky130.lib.spice` has SHA-256 `17c208a699228f5acb87bf59c09c22a4c4d3937b6766b4957737d34e8e075f64`. The requests use `set wnflag=1` and one ngspice thread. The sense-resistor models remain typical across G75. [Target spec](../../spec/target-spec.md)

Run from the repository root in Bash with `PDK_ROOT` pointing to the pinned ciel root. The generator writes to its current directory. The commands below keep simulation outputs in a fresh directory. The two grids use the local-parallel backend and the control uses local. Klt exits 3 for a spec miss and can exit 4 when a required measurement is unavailable. Both outcomes produce a report for inspection.

```bash
cd sim/driver-tran
python3 gen_bench.py --rate 1g --sample-phase-ps 360
python3 gen_bench.py --rate 400m --sample-phase-ps 360
out=$(mktemp -d)
for run in 1g 400m control; do
    options=(--backend local-parallel --max-workers 6)
    rate=$run
    label=$run
    if [[ $run == control ]]; then
        options=(--backend local)
        rate=400m
        label=400m-control
    fi
    rc=0
    klt sim "request-$run.json" "${options[@]}" -o "$out/$run" \
        --report-out "$out/report-$run.json.gz" --format json > /dev/null || rc=$?
    [[ $rc == 0 || $rc == 3 || $rc == 4 ]] || exit "$rc"
    python3 summarize.py "$out/report-$run.json.gz" "stim_meta_$rate.json" \
        "$label" "$out/summary-$run.json"
done
python3 -m unittest discover
```

For a fleet rerun, use `--backend batch --wait-for-capacity 600` in place of the local options. First dry-run each request with `--backend batch --dry-run` and check the expansions of 75, 75 and 1 units.

### Fleet evidence for the corrected requests

All three receipts record `failed` and the reports record `error` (runner exit 4). Within those reports each of the 152 analysis steps records `ok`. The grader uses the returned values and lists each missing measurement by corner and step. The runner diagnostic `expr_runner_may_predate` names expressions with missing values. The two design reports still provide 8,986 and 8,245 measurable pad edges respectively and a folded width at every corner. The control provides 58 matched pass-to-slow edges. [Runner diagnostic report](https://github.com/2AMLogic/klayout-tools/issues/7113)

| Request | Fleet job and receipt | Report | Request SHA-256 prefix | Steps with status `ok` | Missing measurements |
|---|---|---|---|---:|---:|
| 1 Gb/s | [`klt-sim-4df82c75d805`](results/r2/fleet-attempt/batch-receipt-1g.json) | [report](results/r2/fleet-attempt/report-1g.json.gz) | `eb705e41` | 75 | 621 |
| 400 Mb/s | [`klt-sim-1f98a90710b4`](results/r2/fleet-attempt/batch-receipt-400m.json) | [report](results/r2/fleet-attempt/report-400m.json.gz) | `63890e5d` | 75 | 1,373 |
| Control | [`klt-sim-3c3a4015e044`](results/r2/fleet-attempt/batch-receipt-control.json) | [report](results/r2/fleet-attempt/report-control.json.gz) | `3b267611` | 2 | 5 |

Each receipt's job ID matches `environment.remote.job_id` in its report. Its full SHA-256 matches the current request after dropping the top-level `batch` object and serializing sorted keys with compact JSON separators. Both rate reports cover the exact 75 tuples in the DC request. Running the grader on the three fleet reports reproduces every field of the corresponding local summary except `backend`. [1 Gb/s local summary](results/r2/summary-1g.json) · [400 Mb/s local summary](results/r2/summary-400m.json) · [Local control summary](results/r2/control/summary.json)

Run the following in `sim/driver-tran/` to reproduce the fleet summaries from the committed reports.

```bash
fleet=results/r2/fleet-attempt
out=$(mktemp -d)
for run in 1g 400m control; do
    rate=$run
    label=$run
    if [[ $run == control ]]; then rate=400m; label=400m-control; fi
    python3 summarize.py "$fleet/report-$run.json.gz" "stim_meta_$rate.json" \
        "$label" "$out/summary-$run.json"
    cmp "$out/summary-$run.json" "$fleet/summary-$run.json" || exit 1
done
```

## Nominal waveform check and eye

Both nominal captures use TT, 27 °C, 1.8 V and 3.3 V, with the same netlist, stimulus and pinned models as the grids. At each rate, `request-wave-{1g,400m}.json` saves the mux outputs `v(xtx.q)` and `v(xtx.qb)` along with the pads. The committed waveforms were produced locally with ngspice 47 and klt `0.9.2.dev111+g978f7464fae1`. The separate `request-nominal-{1g,400m}.json` observer requests read PADP − PADN through 11 measurement cards, adding bits 126 and 254 to the nine observed across G75.

`eye_plot.py` interpolates Q − QB at the specified sample time for each of bits 126–254 and compares its sign with the seeded PRBS-7 bit. It records the mux voltage and match alongside the downstream PADP − PADN voltage and match. Both signals match all 129 expected bits at each rate, including the word boundary at bits 127/128 and the sequence wrap at bits 253/254. The two-UI eye folds PADP − PADN over bits 127–252 and marks the sampling phase.

| Rate | Bit-order check | Folded eye (**simulated**) | Raw waveform |
|---|---|---|---|
| 1 Gb/s | [11 observers](results/r2/nominal/bit-order-report-1g.json.gz), [129 mux and pad samples](results/r2/nominal/bit-order-1g.json) | [eye-1g.svg](results/r2/nominal/eye-1g.svg) | [waveform](results/r2/nominal/waveform-1g.json.gz) |
| 400 Mb/s | [11 observers](results/r2/nominal/bit-order-report-400m.json.gz), [129 mux and pad samples](results/r2/nominal/bit-order-400m.json) | [eye-400m.svg](results/r2/nominal/eye-400m.svg) | [waveform](results/r2/nominal/waveform-400m.json.gz) |

```bash
cd sim/driver-tran
for r in 1g 400m; do
    klt sim request-wave-$r.json --backend local -o "$out/wave-$r" --format json > /dev/null || true
    klt sim request-nominal-$r.json --backend local -o "$out/nom-$r" \
        --report-out "$out/nom-$r/report.json.gz" --format json > /dev/null || true
    python3 eye_plot.py "$out"/wave-$r/tt_*/waveform.raw.json "stim_meta_$r.json" \
        "$out/eye-$r.svg" "$out/bit-order-$r.json"
done
```

(Klt exits 4 for the measurement-less waveform request and 3 or 4 for a spec miss; each still writes its output.)

## Earlier fleet evidence

The original reports, summaries and receipts remain under `results/` and `results/control/`. They used differential E5 crossings and isolated-pulse gaps. Use r2 for per-pad E5, folded E9, signed margins and W1 applicability. Across all 150 conditions, the original fleet values for height, common-mode excursion and analog power agree with r2 to the reports’ printed precision. Independently reconstructing the phase spread from the original differential crossing gaps agrees with the r2 folded width within 0.000004 UI at every corner. The original reports contain no per-pad edge timestamps. The three original job IDs were `klt-sim-c99eee14c6df` (1 Gb/s), `klt-sim-cdc1aae98ed2` (400 Mb/s) and `klt-sim-e4bd8b0658d2` (control).

The submit-only receipt hashes the parsed request after removing submission-only fields from `batch` and retaining the resulting empty object. Klt serializes sorted JSON keys with compact separators and hashes the UTF-8 bytes with SHA-256. From the repository root, the following compares each original request at the reviewed commit with its receipt.

```bash
python3 - <<'PY'
import hashlib, json, subprocess
from pathlib import Path

bench = Path("sim/driver-tran")
for run in ("1g", "400m", "control"):
    path = bench / f"request-{run}.json"
    request = json.loads(subprocess.check_output(["git", "show", f"6d2bf91:{path}"]))
    for field in ("capacity_wait_s", "max_concurrent_jobs"):
        request["batch"].pop(field, None)
    canonical = json.dumps(request, sort_keys=True, separators=(",", ":")).encode()
    digest = hashlib.sha256(canonical).hexdigest()
    receipt = ("control/batch-receipt.json" if run == "control"
               else f"batch-receipt-{run}.json")
    assert digest == json.loads((bench / "results" / receipt).read_text())["request_sha256"]
    print(run, digest)
PY
```

The matching prefixes are `7da33cac`, `8a20385a` and `0b97ead6`. The upstream issue records the klt eye-measurement and step-card limitations observed while developing this bench. [klayout-tools #7068](https://github.com/2AMLogic/klayout-tools/issues/7068)

## Isolation-gate paired run (r3, issue #179)

These are **simulated** paired results measuring the DR-010 floating-well transmission gates' effect on the loaded pad eye at 1 Gb/s over the same 75 G75 conditions. The **before** leg is the #168 fleet run above unchanged: netlist `e27999f`, SHA-256 `b90b61fd221bb1d46e3a4aad0b670331218d43be473d03a08ab84e86af19d28f`. The **after** leg is commit `45ebd2d3` (branch `feature/issue-167`, PR #175), whose `design/lvds_tx_analog.spice` has SHA-256 `1885eec576235f7be805b403ae0d6ff5b3bd8d0aa50ba89a4c579e122c601032`. Both legs share one bench: request `eb705e41…` (hash-verified against the #168 receipt), the same PRBS-7 stimulus, 100 Ω across the pads, 1.0 pF per side, IREF 54.3 µA, VCMREF 1.25 V and the 360 ps sample phase. The #166 driver sizing is **not** applied to either leg; both stay at the pre-#166 sizing, as the issue's dependencies require. Each rate has 9,600 expected E5 pad edges; the nine PRBS observers matched the expected bits at all 675 corner/sample combinations in the after leg too. No simulation failed, so no condition is inconclusive; unmeasurable edges (614 before, 629 after) leave their per-edge delta unreported by design.

| Measure (1 Gb/s, fixed 360 ps phase) | Before, `e27999f` | After, `45ebd2d3` | Signed change |
|---|---:|---:|---:|
| E5 conditions passing all 128 pad edges | 0 / 75 | 17 / 75 | +17 |
| E5 edges in band (100–400 ps) | 3331 | 7285 | +3954 |
| E5 edges below 100 ps | 5180 | 1212 | −3968 |
| E5 edges above 400 ps | 475 | 474 | −1 |
| E5 edges unmeasurable | 614 | 629 | +15 |
| E9 height passes (≥ 150 mV) | 73 / 75 | 72 / 75 | −1 |
| E9 height minimum | 101.16 mV at `sf/-40C/1.62/2.97` | −7.29 mV at `ss/-40C/1.62/2.97` | worst −493.06 mV at `ss/-40C/1.62/3.63` |
| E9 width passes (≥ 750 ps) | 75 / 75 | 75 / 75 | 0 |
| E9 width minimum | 908.3 ps at `sf/-40C/1.62/2.97` | 774.9 ps at `sf/-40C/1.62/2.97` | −133.4 ps at `sf/-40C/1.62/2.97` |
| Median E5 edge delta (8746 edges in both) | — | — | +53.2 ps (7611 slower, 1134 faster) |

The isolation gates turn most of the before leg's sub-100 ps near-flat excursions into in-band edges: 4338 edges recover into the band against 384 new out-of-band misses (158 too fast, 136 too slow, 90 becoming unmeasurable), and 240 previously measurable edges became unmeasurable while 225 newly resolved. The remaining 1264 out-of-band edges already missed before isolation. The slowest new edge is `m_e5_pr151` at `ss/-40C/1.62/2.97`, +619.6 ps; the fastest change is `m_e5_pf183` at `ff/-40C/1.98/3.63`, −535.9 ps. The before leg's E5 misses at every condition were an absolute failure of the 100 ps floor; isolation converts that row from 0/75 to 17/75 passing and shifts the binding edge from 0.10 ps to 0.20 ps (`ff/-40C/1.62/3.63`, `m_e5_nf139`), while the 400 ps ceiling is essentially unchanged (723.2 ps at `ss/125C/1.62/3.63`, `m_e5_pf222`, was 662.5 ps before).

**Eye height is the penalty.** The folded-eye nominal centre moves from 854.5 ps to 908.6 ps after the launch edge (+54.1 ps of chain latency), so the frozen 360 ps convention samples the after netlist off-centre at slow corners. A second after run at the re-centred 409 ps phase ([re-phased leg](results/r3-isolation/rephase-409ps/), labelled separately) reopens the worst corner from −7.29 mV to +88.96 mV, confirming the fixed-phase closure at `ss/-40C/1.62/2.97` is mostly sampling phase — but the re-centred value still misses the 150 mV floor where the before leg passed with 168.66 mV. That one corner is therefore a **measured penalty that became an absolute miss**: even sampled at its own eye centre the isolated driver loses more than half its eye at `ss` with low core and I/O rails at −40 °C (before 168.66 mV → after 88.96 mV). The other two height misses (`sf/-40C/1.62/2.97` at 102.77 mV and `sf/-40C/1.98/2.97` at 106.19 mV, re-phased values) already missed before isolation (101.16 and 108.57 mV) and are pre-existing. E9 width passes at every condition in both legs, but its margin at `sf/-40C/1.62/2.97` shrinks from +158.3 to +24.9 ps; width is crossing-based and identical to the reports' printed precision in the re-phased run (≤ 2.9 fs solver-timestep drift from the moved strobe PWL across 37 of 75 conditions), while all E5 edge categories and per-condition counts are identical (≤ 0.2 ps edge-duration drift across 285 of 9,600 edges).

Per-condition absolute values, signed deltas, edge transitions and both legs' binding corners are enumerated in the [paired comparison](results/r3-isolation/comparison.json) ([re-phased](results/r3-isolation/rephase-409ps/comparison.json)); [after summary](results/r3-isolation/summary-1g.json); [fleet receipts](results/r3-isolation/batch-receipt-1g.json) job `klt-sim-23c387e2a2b9` and `klt-sim-a9eacf891cfa`, 75 units each, request hashes `eb705e41…` (fixed phase) and `37ef1864…` (re-phased). The runner again records `error` overall (runner exit 4) with all 150 analysis steps `ok`, exactly as the #168 fleet runs do. Both `compare_isolation.py` invocations below run on defaults: the before leg's request and stimulus metadata are pinned to the archived r2 copies under `results/r2/fleet-attempt/` (`request-1g.json`, hash `eb705e41…`; `stim_meta_1g.json`, sha256 `f64370be…`, byte-identical to what `gen_bench.py --rate 1g --sample-phase-ps 360` emits), so the before leg does not follow the live bench when it is re-phased.

```bash
# after leg, fixed 360 ps phase (design/ at 45ebd2d3, bench at this revision)
klt sim request-1g.json --backend batch --wait-for-capacity 600 \
    -o out-1g --report-out out-1g/report-1g.json.gz --format json || rc=$?
[[ $rc == 0 || $rc == 3 || $rc == 4 ]] || exit $rc
python3 summarize.py out-1g/report-1g.json.gz stim_meta_1g.json 1g summary-1g.json
# re-phased leg: python3 gen_bench.py --rate 1g --sample-phase-ps 409, then the same run
python3 compare_isolation.py results/r2/fleet-attempt/report-1g.json.gz \
    results/r3-isolation/report-1g.json.gz results/r3-isolation/comparison.json
python3 compare_isolation.py results/r2/fleet-attempt/report-1g.json.gz \
    results/r3-isolation/rephase-409ps/report-1g.json.gz \
    results/r3-isolation/rephase-409ps/comparison.json \
    --request results/r3-isolation/rephase-409ps/request-1g.json \
    --meta results/r3-isolation/rephase-409ps/stim_meta_1g.json \
    --after-label after_409ps \
    --after-desc "results/r3-isolation/rephase-409ps/report-1g.json.gz (isolation commit 45ebd2d3, sample phase re-centred to 409 ps)"
```

## Paired run for the row-P4 candidate (r4, issue #325)

**Simulated, not measured; graded against the PROPOSED rows E5, E9, E4 and
W1. Append-only.** These are the powered transient legs #325 asked for beside
its unpowered grade: the V9 candidate (`design/lvds_tx_analog.spice`
`14cd1e4c…`, `sim/unpowered-pad/RECORD.md`, same day) against its base
`d714b3c` (`57d2db97…`, the `main` with the #166 sizing and the DR-010
isolation gates), on the live bench at both rates. Both legs of a pair share
one request, the 360 ps sample phase, the PRBS-7 stimulus, the 100 Ω ‖ 1 pF
per side load, IREF 54.3 µA and VCMREF 1.25 V; only `design/` differs. Nothing
is adopted and `design/` on `main` is unchanged. #325's criterion for this
bench is that no row passing on the base fails on the candidate, and that the
cost of doubling the pad switch's channel length is stated as numbers.

Four fleet decks make the comparison, both legs at both rates. The fleet
admitted one of them.

| Leg | `design/lvds_tx_analog.spice` | Outcome on the fleet |
|---|---|---|
| Base, 1 Gb/s | `57d2db97…` | ran: `klt-sim-26ef5c79bd38`, 75 units |
| Candidate, 1 Gb/s | `14cd1e4c…` | not admitted: 5 submissions, 19 refused launches |
| Base, 400 Mb/s | `57d2db97…` | not admitted: 5 submissions, 13 refused launches |
| Candidate, 400 Mb/s | `14cd1e4c…` | not admitted: 5 submissions, 20 refused launches |

So the G75 comparison is **not graded at either rate**, and "no row that
passes on the base fails on the candidate" is not tested over G75. What this
section carries is the base leg at 1 Gb/s, which the next attempt needs
anyway, and a paired single-condition probe at nominal.

### Base leg, 1 Gb/s, on the fleet

The first G75 run of the transient bench on `d714b3c`: batch job
`klt-sim-26ef5c79bd38` (Spot `m6i.4xlarge`, `us-east-1`, 75 units, 595 s of
run after a 26 s capacity wait; 55–62 s per unit), request `27f7dc02…`, the
runner's usual `error` with every analysis step `ok`.

| Measure (1 Gb/s, fixed 360 ps phase) | Base, `d714b3c` |
|---|---:|
| E5 conditions passing all 128 pad edges | 0 / 75 (at most 104 in band at any one) |
| E5 edges in band (100–400 ps) | 4968 |
| E5 edges below 100 ps | 2764 |
| E5 edges above 400 ps | 1053 |
| E5 edges unmeasurable | 815 |
| E9 height passes (≥ 150 mV) | 65 / 75 |
| E9 width passes (≥ 750 ps) | 75 / 75 |
| E4 dynamic passes | 0 / 75 |
| E5 minimum | 0.3 ps at `ff/27C/1.98/3.63`, `m_e5_nf171` |
| E5 maximum | 826.7 ps at `tt/27C/1.62/3.63`, `m_e5_nf196` |
| E9 height minimum | −272.78 mV at `ss/-40C/1.62/3.63` |
| E9 width minimum | 819.1 ps at `sf/-40C/1.62/2.97` |
| E4 maximum | 2161.3 mV at `sf/-40C/1.98/2.97` |
| W1 analog subtotal, any corner | 14.995 mW at `ff/125C/1.98/3.63` (+15.005 against 30 mW) |
| W1 analog subtotal, nominal | 12.747 mW at `tt/27C/1.80/3.30` (+7.253 against 20 mW) |

The nine PRBS observers matched the expected bits at 671 of 675
corner/sample combinations; the four misses are the two conditions whose eye
height is negative, `ss/-40C/1.62/2.97` (−112.27 mV) and `ss/-40C/1.62/3.63`
(−272.78 mV). The other eight E9 height misses are `ss/-40C/1.98/2.97`
(119.78 mV), `ss/27C/1.62/2.97` (61.98), `ss/27C/1.62/3.63` (52.41),
`ss/125C/1.62/2.97` (93.09), `ss/125C/1.62/3.63` (87.50),
`sf/-40C/1.62/2.97` (36.38), `sf/-40C/1.98/2.97` (67.28) and
`sf/27C/1.62/2.97` (126.35 mV). E9 width passes at every condition.

### Nominal paired probe, both rates (one condition, local)

One condition per leg, `tt`, 27 °C, 1.80 V / 3.30 V, run locally
(`--backend local`, one unit per run) because the fleet did not admit the
candidate decks in time; it is a probe, not a G75 grade. Each request is the
production G75 request with its corners reduced to that one condition, so
every measurement card of the bench is kept ([requests, reports and
`nominal-probe.json`](results/r4-v9/probe-nominal/)). The base probe's
readings equal the fleet base leg's nominal condition to the printed digit
(579.3448 mV, 967.0253 ps, 1.137543 V, 12.74738 mW), so the local solve
stands for the fleet's here.

| Measure | 1 Gb/s, base | 1 Gb/s, candidate | 400 Mb/s, base | 400 Mb/s, candidate |
|---|---:|---:|---:|---:|
| E9 eye height | 579.34 mV | 539.61 mV (−39.73) | 580.72 mV | 546.35 mV (−34.37) |
| E9 folded width | 967.03 ps | 969.99 ps (+2.96) | 2461.79 ps | 2464.78 ps (+2.99) |
| E4 dynamic V_OS(PP) | 1137.5 mV | 1260.2 mV (+122.7) | 1096.7 mV | 1277.0 mV (+180.3) |
| W1 analog subtotal | 12.747 mW | 12.423 mW (−0.325) | 12.300 mW | 11.963 mW (−0.337) |
| E5 edges in band | 75 | 88 | 42 | 41 |
| E5 edges below 100 ps | 48 | 34 | 42 | 37 |
| E5 edges above the maximum | 3 | 2 | 31 | 36 |
| E5 edges unmeasurable | 2 | 4 | 13 | 14 |
| Rows (E5, E9, E4) | fail, pass, fail | fail, pass, fail | fail, pass, fail | fail, pass, fail |

The candidate's cost at nominal, as numbers: the eye is 39.7 mV lower at
1 Gb/s and 34.4 mV lower at 400 Mb/s, the dynamic common-mode excursion is
122.7 and 180.3 mV larger, and the crossing phase moves 20.9 ps and 17.9 ps
later at 1 Gb/s (0.4358 / 0.4688 → 0.4567 / 0.4867 UI) and 20.5 ps and
17.5 ps at 400 Mb/s. Edges lengthen: over the edges measurable on both legs
the median paired edge moves +13.5 ps at 1 Gb/s (122 edges; 68 slower, 54
faster; −292.4 to +383.3 ps) and +8.9 ps at 400 Mb/s (105 edges; 56 slower,
49 faster; −1276.6 to +1424.4 ps). At 1 Gb/s that moves more edges into the
band than out of it: 30 fast and 2 slow edges come into band and 2
unmeasurable ones resolve, against 17 that leave for the fast side, 1 for the
slow side and 3 that become unmeasurable. At 400 Mb/s, 25 in-band edges leave
(8 fast, 14 slow, 3 unmeasurable) and 24 enter, so the count is unchanged.
No row passes on the base and fails on the
candidate at this condition. E5, E9 and E4 read the same verdicts on both
legs.

Fleet evidence for the base leg: [report](results/r4-v9/base-1g/report-1g.json.gz),
[summary](results/r4-v9/base-1g/summary-1g.json) and
[receipt](results/r4-v9/base-1g/batch-receipt.json), 75 units, 815 unmeasurable
edges out of 9,600. The three unadmitted legs left no report; their job
records were cancelled.

Reproduce a leg from its checkout with `PDK_ROOT` at the pinned install:
`klt sim request-<rate>.json --backend batch --wait-for-capacity 600 -o
<dir> --report-out <dir>/report-<rate>.json.gz`, accepting runner exit 3 or
4; grade with `python3 summarize.py <report> stim_meta_<rate>.json <rate>
<summary>`; pair two G75 legs with `python3 compare_isolation.py <base
report> <candidate report> <comparison.json> --before-request request-<rate>.json
--request request-<rate>.json --before-meta stim_meta_<rate>.json --meta
stim_meta_<rate>.json --after-label candidate` (`compare_isolation.py` refuses
a request whose grid is not the 75-tuple G75 set, so the nominal probe is read
from its summaries instead). Fleet submissions are in
[fleet-submissions.json](../../unpowered-pad/results/issue-325/fleet-submissions.json).

## Nominal eye-height loss across the #166 resize (r5, issue #343)

**Simulated, not measured; one nominal condition; append-only.** The r4
probe above put the pre-resize netlist at 579.34 mV of E9 height at this
condition, and PR #338 put the resized netlist at 264.96 mV on the same bench.
This section separates that 314.39 mV into what the fixed sampling phase
explains and what is a per-bit voltage spread, and follows the limiting bits
through the chain. It grades nothing: the fixed E9 convention is unchanged,
and the centred figures are labelled beside it. The tool is
`eye_loss.py`; the evidence is under [`results/issue-343/`](results/issue-343/).
Annotation to the r4 section: its base `d714b3c` **predates** the #166 merge
(`9de2936`, PR #186), so `57d2db97…` is the pre-resize netlist, not "the
`main` with the #166 sizing". Its numbers are unaffected.

### Revisions, hashes and the difference between them

| Leg | Revision | `design/lvds_tx_analog.spice` SHA-256 |
|---|---|---|
| Base (pre-#166) | `d714b3c`, `main` before `9de2936` | `57d2db973e4f67b9ff6a7c9fda1764e604d7ec6ac2db3bcbad02fd9829cdb0ff` |
| Resized (#166) | `12b9e38` on `main`, with the same netlist as `9de2936` | `0a9d14f8c920b8f8bec74aafd5126d26602ae014872e7e21eb9d18d32e851e33` |

Both legs run the same bench files from this directory: deck
`driver_tran_1g.spice` `b258e87d…`, stimulus `prbs7_stim_1g.spice` `88ea06d7…`
(stimulus metadata `f64370be…`) and the production single-condition request
`request-nominal-1g.json` `523d49ca…`. PR #338's comparison report at
`82eedfa` records the same deck and stimulus hashes. The later change to
`gen_bench.py` at `8427833` extracts the folded-crossing measurements into a
function. The only circuit difference is inside the driver subckt:
XMNS W 6 → 30, XMSNA/XMSNB W 2.7 → 4.5, XMPS W 12.8 → 124, XM1/XM2 W 10 → 40,
XML1/XML2 W 4 → 12, XMT W 4 → 64, XMNB1/XMNB2 W 2 → 32 and XMPB W 2 → 22, with
their junction-annotation follow-ons. Both DDR muxes, the predriver, the
select cells and the pad cells are byte-identical. Models: open_pdks
`f6eeac7d…`, `sky130.lib.spice` `17c208a6…`; ngspice 47, executable SHA-256
`b53a1e33…` (the launcher hashed in the reports is `ac0358a1…`).
Both legs used klt `0.10.13.dev113+g877f0c5f2e75`, local backend, one unit
per run.

Bias and stimulus are the bench's: IREF 54.3 µA, VCMREF 1.25 V, EN = VCCD,
EM0 = EM1 = 0 V (pre-emphasis off, code 0), ideal clock and PRBS-7 data (seed 0x01). The data
transition midpoint leads the capturing clock edge midpoint by 0.5 UI
(500 ps, one quarter of the two-UI clock period). Bit *i* is launched at (*i* + 1) × UI.
We sample settled bits 127–253 with 100 Ω across the pads and 1 pF per
side at `tt`, 27 °C, 1.80 V / 3.30 V. The phase reference is the
launch edge: the E9 strobe sits 860 ps after it (half a UI plus the frozen
360 ps).

### Which measurements are reliable

Both reports are `error` overall with engine exit 0 and the analysis step
`ok`. The errors are E5 cards without a value, 2 in the base and 29 in the
resized report: edges whose 20 % and 80 % crossings are not both in order
inside their own UI, which the bench marks unmeasurable by design and the
runner reports as exit 4. E9 height, E9 width and both crossing phases are
present and `pass` in both. The resized report adds one `implausible_solution`
warning: the ungraded bit-order observer `m_bit190` reads −0.504448 V, 4 mV
under the bench's −0.5 V node floor, and is graded `inconclusive`; it is a
zero bit at the low end of the spread described below, not a solver fault, and
it touches no E9 card. The re-run matches all 728 measurements shared with
the historical base report
[`r4-v9/probe-nominal/report-base-1g.json.gz`](results/r4-v9/probe-nominal/report-base-1g.json.gz).
The new base report also includes `m_bit126` and `m_bit254`. The resized run
matches the measurements in PR #338's report at `82eedfa`
([base](results/issue-343/report-base-1g.json.gz),
[resized](results/issue-343/report-resized-1g.json.gz)).

### Fixed phase against the centred phase

The centred phase is the midpoint of the open interval that runs from the
latest settled zero crossing to the earliest one a UI later, both from the
report's own cards. "Centred" below samples every settled bit there by linear
interpolation of the 10 ps capture; "fixed" is the report's strobe card, with
the same interpolation shown once to size the method's 0.2 mV error.

| Measure, 1 Gb/s nominal | Base, `57d2db97…` | Resized, `0a9d14f8…` | Signed change |
|---|---:|---:|---:|
| E9 height at the fixed 860 ps (report card) | 579.34 mV | 264.96 mV | −314.39 mV |
| same, point-sampled from the capture | 579.56 mV | 265.20 mV | −314.36 mV |
| E9 folded width (report card) | 967.03 ps | 953.24 ps | −13.79 ps |
| earliest / latest crossing after launch (report card) | 435.78 / 468.76 ps | 441.31 / 488.08 ps | +5.53 / +19.32 ps |
| midpoint of the open interval after launch | 952.27 ps | 964.70 ps | +12.43 ps |
| fixed strobe before that midpoint | 92.27 ps | 104.70 ps | +12.43 ps |
| minimum one at the midpoint | bit 241, 297.00 mV | bit 220, 124.04 mV | −172.96 mV |
| maximum zero at the midpoint | bit 131, −283.97 mV | bit 174, −140.70 mV | +143.27 mV |
| **E9 height at the midpoint** | **580.97 mV** | **264.74 mV** | **−316.23 mV** |
| largest height from 500 to 1000 ps after launch | 582.10 mV at 900 ps | 266.56 mV at 925 ps | −315.54 mV |

The **centred height loss is 316.2292 mV**. Taking loss as base minus
resized, this is **+1.8415 mV** above the fixed report-card loss of
314.3877 mV and **+1.8695 mV** above the fixed interpolated loss of
314.3597 mV. Recentring recovers none of the nominal loss. Even at each
leg’s best sampled phase the loss is 315.54 mV. At the midpoint the lowest
one falls by 172.96 mV and the highest zero rises by 143.27 mV.

### Where the extra bit-to-bit variation first appears

Spread is the max minus the min of a signal's per-bit sample over the 127
bits, the larger of the one-bit and zero-bit spread, at the midpoint.

| Signal point | Base spread | Resized spread |
|---|---:|---:|
| mux outputs Q, QB | 0.4 mV | 0.4 mV |
| predriver outputs GPA, GPB, GNA, GNB | 10–18 mV | 26–49 mV |
| select gates PG (head bias), NG (CMFB output) | 59 mV, 474 mV | 98 mV, 403 mV |
| head node TOP, tail node BOT | 667 mV, 189 mV | 842 mV, 622 mV |
| pad differential, one bits / zero bits | 82 mV / 95 mV | 372 mV / 376 mV |

The logic inputs are unchanged to within tens of millivolts, and the CMFB
output's own swing did not grow. The first large additional variation is at
the driver's head and tail nodes, and the differential follows it. The run of
six zero bits 127–132 brackets it: the sampled mux output states are flat
across the run in both legs (this describes the per-bit samples, not the
waveform between them, where QB moves), yet the differential moves from −149 mV at bit 129 to −486 mV at
bit 132 after the resize, against −336 mV to −290 mV before it. Over those
three bits the pad common mode falls from 2.27 to 1.00 V, TOP from 2.46 to
1.74 V and BOT from 0.85 to 0.51 V while NG rises from 1.07 to 1.38 V; the
head-switch current rises from 1.64 to 4.07 mA and the tail current from 1.50
to 5.77 mA. At bit 132 the head, tail and 100 Ω load-current magnitudes
are 4.073, 5.774 and 4.860 mA, respectively.

The limiting bits sit at the two ends of that swing. After the resize, the
lowest ones (220 `011000|1|10`, 163, 232, 140, 151) and the highest zeros
(174 `110101|0|01`, 197, 244, 129, 186) all have a high common mode (2.02 to
2.27 V, TOP 2.2 to 2.46 V) and NG near its low end (1.03 to 1.08 V), with a
head current of 1.6 to 2.3 mA and a tail current of 1.0 to 1.7 mA; the largest
amplitudes (zero 224 at −516.7 mV, one 247 at 496.0 mV) sit at the other end
(common mode 0.90 and 1.08 V, NG 1.42 and 1.40 V, head 4.2 and 4.0 mA, tail
6.3 and 6.1 mA, respectively). Before the resize the same pattern is a quarter the size: head
2.99 to 3.71 mA, tail 2.48 to 4.03 mA, differential 284 to 378 mV. Per bit,
|V_OD| at the midpoint correlates with the tail current (r 0.86 base, 0.93
resized) and the head current (0.79, 0.91).

The direct ngspice capture measures the main slice’s steering drain currents.
At the 127 centred strobes the largest off-side current is 2.6 µA (base) and
10.9 µA (resized). This bounds those switches at the sample times. Other
pad-connected branches and currents between strobes remain separate questions.

### Driver-state attribution and limits of the current balance

Across the centred samples, the least-squares slope of tail current against
NG rises from 2.77 to 11.6 mA/V. The slope of head current against TOP
changes from −1.05 to −3.33 mA/V. These slopes describe the trajectory of a
closed feedback loop. On the resized leg TOP and the head gate PGM have a
per-bit correlation of 0.995. The transient therefore cannot separate the
contributions of drain voltage, gate bias and device width.

The resize widened the tail and head devices by factors of 5 and 9.7,
respectively, and raised the head gate bias from about 1.09 to 1.97 V.
Lower overdrive is a candidate explanation for the increased current spread.
The CMFB devices XM1/XM2, XML1/XML2 and XMT also changed, and the peak-to-peak
pad common-mode excursion grew from 1.14 to 1.82 V. The paired run locates
the additional spread in the driver analog state. Assigning a fraction of
the loss to an individual device change would require varying it independently.

The partial balance is positive for net current into a pad. It includes the
main-slice steering drain currents into each pad (P minus N), the signed
100 Ω resistor current (out of PADP into PADN), and the external 1 pF
capacitor current out of each pad. XMWVA/B have their gates on OUTP/N and
their drains on WELL. Gate and other device terminal currents, the other
slices, the sense network and the pad cell are outside this sum.

| Partial balance at the centred strobes (mA) | Base min to max | Resized min to max |
|---|---:|---:|
| PADP | −0.358 to +0.123 | −0.463 to +0.283 |
| PADN | −0.234 to +0.240 | −0.505 to +0.271 |

Identifying a bypass path would require the omitted terminal currents.
At this nominal condition, the resized fixed-phase height of 264.96 mV passes
the proposed 150 mV E9 threshold there.

### Reproduction

From the repository root, select the pinned PDK with `prepare --pdk-root`,
`PDK_ROOT`, or the default `~/.ciel`, in that order. `prepare` records the
absolute root in the run manifest and uses it for both current-probe decks.
`run` passes that root to all four `klt sim` jobs. `prepare` needs a new
or empty directory, and `run` refuses one that already holds results, so
captures from an earlier comparison cannot be read as this one's. `run` and
`analyse` fail if a simulation did not solve (engine exit or step status),
while unmeasurable cards on a solved circuit remain acceptable. `prepare` writes
each leg's bench from the two revisions and the trace and current-probe
decks; `run` launches four single-unit local `klt sim` runs and, with the
flag, two single-unit `ngspice -b` captures (the PDK wraps its binned models
in subcircuits and ngspice expands subcircuits only at the first analysis, so
that deck runs one discarded transient before its `save`). With
`--current-probe`, `run` resolves `KLT_NGSPICE_BINARY` or the first `ngspice`
on `PATH` once and uses that executable for all six jobs. Before writing
combined evidence, `analyse` checks that the captures' differential and
common-mode pad voltages at every centred strobe agree within 10 µV absolute.
The comparison uses the per-bit voltages rounded to 1 µV. The capture files
are 17 to 50 MB and are not committed. Their SHA-256 values are in
`analysis.json`.

```bash
cd sim/driver-tran
out=$(mktemp -d)
python3 eye_loss.py prepare --out "$out"
python3 eye_loss.py run "$out" --current-probe
python3 eye_loss.py analyse "$out" results/issue-343/analysis.json --current-probe
python3 -m unittest discover
```

[`manifest.json`](results/issue-343/manifest.json) records both revisions and
the SHA-256 of every input per leg; [`request-trace-1g.json`](results/issue-343/request-trace-1g.json)
is the wave request of the record above with the internal nodes added to its
saved vectors and nothing else changed; [`analysis.json`](results/issue-343/analysis.json)
holds the per-bit levels at both phases, the spreads, the bathtub, the
currents and the paired losses. Two `klt sim` behaviours met on the way are
filed upstream ([klayout-tools #11331](https://github.com/2AMLogic/klayout-tools/issues/11331)):
a `save_vectors` entry for a subcircuit device's current comes back as an
empty vector, and a subcircuit voltage source's `i(...)` entry is dropped from
the generated `save` line without a diagnostic.

## Compensated CMFB run (r5-compensated, issue #339)

**Simulated** G75 results on the driver with its CMFB loop compensated
(`design/lvds_tx_analog.spice` sha256
`a7d7acd5f9a948e8da6e0a316ed578d718cf97c982ba3422e7bacdcd1d1e0d69`): the OTA
at a quarter of its earlier current and width, the `VCMFB` MOS capacitor grown
to about 16 pF (`../driver-cmfb/RECORD.md`, addendum of 2026-12-26, where the
loop's G75 phase margin is graded). The bench is the committed one, unchanged:
`request-1g.json` (sha256 `27f7dc02…689a0`, the 360 ps sample phase), the same
PRBS-7 stimulus, 100 Ω across the pads, 1.0 pF per side, IREF 54.3 µA, VCMREF
1.25 V. The row-#339 issue asked for this re-run because every earlier
transient leg carried the oscillating loop in its E4 and E9 readings.

**Read the comparison with care.** The earlier G75 legs (r2, r3, r4) predate the
#166 driver sizing, which widened the switches and the sink. The nominal
pair above (#343) isolates the #166 resize on the uncompensated driver;
this is the first full G75 transient grid including that sizing. The deltas
below therefore mix the #166 sizing with the compensation.
The same applies to the 400 Mb/s fallback. The r3 after leg (`45ebd2d`, fixed
360 ps phase) is the reference column.

| Measure (1 Gb/s, fixed 360 ps phase) | r3 after, `45ebd2d` (pre-#166) | r5-compensated, #166 sizing + compensated CMFB |
|---|---:|---:|
| E5 conditions passing all 128 pad edges | 17 / 75 | 0 / 75 |
| E5 edges in band (100–400 ps) | 7285 | 5617 |
| E5 edges below 100 ps | 1212 | 3610 |
| E5 edges above 400 ps | 474 | 293 |
| E5 edges unmeasurable | 629 | 80 |
| E9 height passes (≥ 150 mV) | 72 / 75 | 71 / 75 |
| E9 height minimum | −7.29 mV at `ss/-40C/1.62/2.97` | −269.83 mV at `ss/-40C/1.62/3.63` |
| E9 width passes (≥ 750 ps) | 75 / 75 | 75 / 75 |
| E9 width minimum | 774.9 ps at `ss/-40C/1.62/2.97` | 881.3 ps at `ss/-40C/1.62/2.97` |
| E4 dynamic V_OS(PP) passes (≤ 150 mV) | 0 / 75 | 0 / 75 |
| E4 dynamic V_OS(PP), grid range | 187 – 1653 mV | 196 – 1071 mV |
| E4 dynamic V_OS(PP) at nominal `tt/27C/1.80/3.30` | 723 mV | 336 mV |
| E9 height at nominal | 629 mV | 704 mV |
| W1 analog subtotal at nominal (20 mW) | 12.63 mW | 12.71 mW |

The loop no longer rings: the common-mode swing the E4 observer sees fell at
nominal from 723 mV to 336 mV peak-to-peak and at `tt/-40C/1.62/2.97` from
1354 mV to 465 mV, and the eye height at that condition rose from 317 mV to
659 mV. E4 still fails at every condition (its limit is 150 mV): what remains
is the common-mode movement that a data stream makes against a loop of about
11 MHz, not an oscillation. The row is still not met, and this run closes no
row. The four E9 height misses are the `ss` conditions with VCCD 1.62 V
(`ss/-40C` and `ss/27C`, at VDDIO 2.97 V and 3.63 V), including the
condition where #340 diagnosed the uncompensated driver's solver fallback.
The sub-100 ps edge count increased from 1212 to 3610, and E5 fell from
17/75 to 0/75. The separate effects of the sizing and compensation on E5
across G75 have yet to be measured.

Seven conditions errored rather than graded (`ss/-40C/1.62/2.97`,
`ss/27C/1.62/2.97`, `ss/125C/1.62/2.97`, `ss/-40C/1.62/3.63`,
`ss/27C/1.62/3.63`, `ss/125C/1.62/3.63` and `ss/125C/1.80/3.30`): the
measurement cards were missing, the first and fourth with a transient
nonconvergence, so the runner records `error` (exit 4). Their E5, E9 and E4
rows are graded from the cards that exist (12 E5 edges unmeasurable at each of
the three `ss`/1.62 V/2.97 V conditions) and fail on the cards that are
present. The compensated DC grid passes all 75 conditions under its
existing grading policy (#339, `../driver-dc/RECORD.md`); the transient
errors remain.

Fleet job `klt-sim-d32246ed069b` (spot `m6i.4xlarge`, 75 units, 635 s; the
runner's exit 4 is the errored-corner verdict above), client klt
`0.10.13.dev179+g1fd95869542b` / KLayout 0.30.14, fleet ngspice 47 binary
sha256 `b53a1e335ff21d2f323fcc433dc74e6d3f28f8e1004ed3525c8511c3cf784c9e`,
model library `17c208a6…`. Results: [report](results/r5-compensated/report-1g.json.gz),
[summary](results/r5-compensated/summary-1g.json), [receipt](results/r5-compensated/batch-receipt-1g.json).

**400 Mb/s fallback** (fleet job `klt-sim-88b7c0d14869`, 75 units, 839 s,
runner exit 3, no errored or inconclusive unit). The only earlier 400 Mb/s
leg is r2, which predates both the isolation gates (#179) and the #166 sizing;
its summary is the reference column, so this delta mixes three design changes.

| Measure (400 Mb/s) | r2 (pre-isolation, pre-#166) | r5-compensated, #166 sizing + compensated CMFB |
|---|---:|---:|
| E5 conditions passing all 128 pad edges | 0 / 75 | 0 / 75 |
| E9 height passes (≥ 120 mV) | 73 / 75 | **75 / 75** |
| E9 height minimum | 103.8 mV at `sf/-40C/1.62/2.97` | 649.7 mV at `sf/-40C/1.98/2.97` |
| E9 width passes (≥ 1.50 ns) | 75 / 75 | 75 / 75 |
| E9 width minimum | 2402.3 ps at `sf/-40C/1.62/2.97` | 2374.8 ps at `sf/-40C/1.62/2.97` |
| E4 dynamic V_OS(PP) passes (≤ 150 mV) | 0 / 75 | 0 / 75 |
| E4 dynamic V_OS(PP), grid range | 180 – 1667 mV | 193 – 707 mV |
| E4 dynamic V_OS(PP) at nominal `tt/27C/1.80/3.30` | 769 mV | 329 mV |
| E9 height at nominal | 623 mV | 696 mV |
| W1 analog subtotal at nominal (18 mW limit for the fallback) | 12.18 mW | 12.23 mW |

At the fallback rate the eye height now clears its floor at every condition
(the two earlier misses, both `sf/-40C/1.62/2.97` and `sf/-40C/1.98/2.97` at
about 104 mV, are 650 mV and more), E4's swing fell as at 1 Gb/s and still
misses its 150 mV limit everywhere, and E5 fails every condition on edges
below 100 ps (3978 of 9600). Results:
[report](results/r5-compensated/report-400m.json.gz),
[summary](results/r5-compensated/summary-400m.json),
[receipt](results/r5-compensated/batch-receipt-400m.json).


Reproduce from the repository root with `PDK_ROOT` at the pinned install:
`klt sim request-1g.json --backend batch --wait-for-capacity 600 -o <dir>
--report-out <dir>/report-1g.json.gz`, accepting runner exit 3 or 4; grade
with `python3 summarize.py <report> stim_meta_1g.json 1g <summary>` (and the
400 m pair likewise).

## Final-capacitor run (r6-final, issue #339)

**Simulated** G75 results on the driver with its CMFB loop compensated and
its `VCMFB` MOS capacitor at the final size (`design/lvds_tx_analog.spice`
sha256 `43c5adcfdae07ef0315576f6e64c05ba78d3a19d071262e954018c1b5fbf60f1`:
the quarter-current OTA of r5-compensated with `XCC` resized from about
16 pF to about 12 pF, the change that took the loop's G75 phase margin from
72 / 75 to 75 / 75, `../driver-cmfb/RECORD.md`, addendum of 2026-12-27). The
bench is the committed one, unchanged: `request-1g.json` (the 360 ps sample
phase) and `request-400m.json`, the same PRBS-7 stimulus, 100 Ω across the
pads, 1.0 pF per side, IREF 54.3 µA, VCMREF 1.25 V. Issue #339 asks for this
re-run whenever the circuit changes. The reference column is r5-compensated
directly above, the same sizing and OTA with the larger capacitor, so this
delta is the capacitor's alone.

**1 Gb/s, fixed 360 ps phase** (fleet job `klt-sim-6529f81a0598`, 75 units,
runner exit 4 for the seven errored units below; the first submission's 600 s
capacity wait was refused for `batch_concurrency_cap`, so it was resubmitted
with a 3000 s wait).

| Measure (1 Gb/s, fixed 360 ps phase) | r5-compensated (16 pF) | r6-final (12 pF) |
|---|---:|---:|
| E5 conditions passing all 128 pad edges | 0 / 75 | 0 / 75 |
| E5 edges in band (100–400 ps) | 5617 | 5616 |
| E5 edges below 100 ps | 3610 | 3611 |
| E5 edges above 400 ps | 293 | 295 |
| E5 edges unmeasurable | 80 | 78 |
| E9 height passes (≥ 150 mV) | 71 / 75 | 71 / 75 |
| E9 height minimum | −269.83 mV at `ss/-40C/1.62/3.63` | −270.68 mV at `ss/-40C/1.62/3.63` |
| E9 width passes (≥ 750 ps) | 75 / 75 | 75 / 75 |
| E9 width minimum | 881.3 ps at `ss/-40C/1.62/2.97` | 881.1 ps at `ss/-40C/1.62/2.97` |
| E4 dynamic V_OS(PP) passes (≤ 150 mV) | 0 / 75 | 0 / 75 |
| E4 dynamic V_OS(PP), grid range | 196 – 1071 mV | 197 – 1104 mV |
| E4 dynamic V_OS(PP) at nominal `tt/27C/1.80/3.30` | 336 mV | 337 mV |
| E9 height at nominal | 704 mV | 703 mV |
| W1 analog subtotal at nominal (20 mW) | 12.71 mW | 12.71 mW |

The transient behaviour is the compensated loop's, not the capacitor's: the
same four E9 height misses (`ss/-40C` and `ss/27C` at VCCD 1.62 V, at VDDIO
2.97 V and 3.63 V), the same seven errored conditions (`ss/-40C/1.62/2.97`,
`ss/27C/1.62/2.97`, `ss/125C/1.62/2.97`, `ss/-40C/1.62/3.63`,
`ss/27C/1.62/3.63`, `ss/125C/1.62/3.63` and `ss/125C/1.80/3.30`). All seven
errored on measurement errors (missing cards). Three of them,
`ss/-40C/1.62/2.97`, `ss/-40C/1.62/3.63` and `ss/27C/1.62/3.63`, also report
`nonconvergence`, which the diagnostic identifies as DC dynamic gmin stepping
failing before true gmin stepping recovered the operating point. E4 failing everywhere on the
common-mode movement a data stream makes against a loop of 7–25 MHz, and E5
failing everywhere on edges below 100 ps. The crossover moved up by about a
quarter, which changed E4's grid maximum from 1071 to 1104 mV
(`ss/125C/1.62/3.63`) and nothing else by more than a few edges. No row is
closed; full transient row closure is separate design work.

Fleet job `klt-sim-6529f81a0598` (spot `m6i.4xlarge`, 75 units), client klt
`0.10.14.dev890+g7f510ae0cc2a` / KLayout 0.30.14, fleet ngspice 47 binary
sha256 `b53a1e335ff21d2f323fcc433dc74e6d3f28f8e1004ed3525c8511c3cf784c9e`,
model library `17c208a6…`. Results:
[report](results/r6-final/report-1g.json.gz),
[summary](results/r6-final/summary-1g.json),
[receipt](results/r6-final/batch-receipt-1g.json).

**400 Mb/s fallback** (fleet job `klt-sim-1fb871e00d04`, 75 units, none
errored; same client and engine as the 1 Gb/s run).

| Measure (400 Mb/s, fixed 360 ps phase) | r5-compensated (16 pF) | r6-final (12 pF) |
|---|---:|---:|
| E5 conditions passing all 128 pad edges | 0 / 75 | 0 / 75 |
| E5 edges in band (100–400 ps) | 5622 | 5630 |
| E5 edges below 100 ps | 3978 | 3970 |
| E9 height passes (≥ 120 mV) | 75 / 75 | 75 / 75 |
| E9 height minimum | 649.7 mV at `sf/-40C/1.98/2.97` | 649.5 mV at `sf/-40C/1.98/2.97` |
| E9 width passes (≥ 1.50 ns) | 75 / 75 | 75 / 75 |
| E9 width minimum | 2374.8 ps at `sf/-40C/1.62/2.97` | 2374.7 ps at `sf/-40C/1.62/2.97` |
| E4 dynamic V_OS(PP) passes (≤ 150 mV) | 0 / 75 | 0 / 75 |
| E4 dynamic V_OS(PP), grid range | 193 – 707 mV | 194 – 703 mV |
| E4 dynamic V_OS(PP) at nominal `tt/27C/1.80/3.30` | 329 mV | 331 mV |
| E9 height at nominal | 696 mV | 696 mV |
| W1 analog subtotal at nominal (18 mW limit for the fallback) | 12.22906 mW | 12.22891 mW |

The capacitor changes no row result at the fallback rate and closes none.
Results: [report](results/r6-final/report-400m.json.gz),
[summary](results/r6-final/summary-400m.json),
[receipt](results/r6-final/batch-receipt-400m.json).
