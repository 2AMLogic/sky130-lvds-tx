# Unpowered-pad DC bench — record

**Simulated, not measured.** Graded **against a PROPOSED spec**: rows P4, P4a
and P4b of `spec/target-spec.md` are proposed figures carrying the operator
ruling of `DR-008` (2026-10-20); they are not ratified silicon limits. Nothing
here is a measurement, and nothing here is post-layout.

**Verdict: rows P4, P4a and P4b all FAIL at this record's base commit.** The
failures are recorded as findings. No schematic, device size or `spec/` text was
changed to make a row pass — see *Findings* below for the four defects this
bench surfaced and the follow-up work each one owes.

**Base commit vs. current main:** the base commit `d7da34a8` predates `cd0c89a`
(main, #100), which fixed finding **F1** — the pad cell's ESD diode is now
`area=64 perim=32`, an 8.0 × 8.0 µm junction sized from row P1's budget; that
commit cites the same 107.4 mA / 0.25 F evidence as F1 below, so the same
defect was found independently. Everything here is pinned to the base commit
and is deliberately not restated for the fixed netlist. F1's geometry
investigation is discharged; what remains owed from it is only the re-run of
this bench against the fixed cell (#125). The P4/P4a/P4b verdicts stand
independent of the fix: F2 and F3 alone exceed row P4's limit by ~500× at the
−40 °C corners where F1 is negligible, and F3's gate-clamping and F5's
2.400 V are topology results the diode sizing cannot affect. *(Re-run
delivered 2026-11-15: the fenced-off figures are re-measured in the addendum
at the end of this record, on base `de214b2` — the verdicts stand and the
VSSIO column collapses to leakage scale.)*

| Field | Value |
|---|---|
| Repo base commit | `d7da34a8c017a4fedbe845816668cdb4bbf5653a` (inputs below are content-hashed) |
| PDK | sky130A, open_pdks `f6eeac7dad085ffcc829ccfd721f7b4ce39edcf7` (ciel 2.6.1; `docs/environment.md`) |
| PDK root (client) | `~/.ciel` — pinned with `$PDK_ROOT`; see *Pinning the PDK root* below |
| Model library sha256 | `17c208a699228f5acb87bf59c09c22a4c4d3937b6766b4957737d34e8e075f64` (`sky130.lib.spice`) |
| Design netlist sha256 | `e4e96a1bb634c5055f5289e70e0e630b60123820a562c6695623cecfc980b74e` (`design/lvds_tx_analog.spice`) |
| Testbench sha256 | `b1bb6c5339777d783b3bfe342059c99acce98b7f79a7403761e7c05a90d042c8` (`tb_unpowered.spice`, the shared core) |
| | `f6c6e439092aec839a6c4a7699a968563c6529cde563b66ec3144780c432c0b9` (`tb_sweep_a.spice`) |
| | `3dd141d7f6dc9850151a43c4064a90cde2065dc97c8aa8bb998011553244ead2` (`tb_sweep_b.spice`) |
| | `8f45d4aca36ab0dcfb5466039e5c18637db78fda20d60aa7e67be08d968197d9` (`tb_ramp.spice`) |
| Client | `klt 0.9.2.dev1022+g2a9c52b27ce7`, klayout 0.30.10 |
| Engine | ngspice-47 on the batch worker (`engine_version: "47"`, build of 2026-11-13 23:19:32 UTC — byte-identical banner to this host's client ngspice) |
| Backend | `batch`, `options.stage_model_inputs: true` (319 staged model inputs, pinned library) |
| Jobs | `klt-sim-816401017acb` (Sweep A), `klt-sim-13d4789e5ccc` (Sweep B), `klt-sim-ee92c54c9c19` (ramp); 10 units each, 30 total |
| Corner grid | `tt`/`sf`/`ff`/`ss`/`fs` × −40 / 125 °C, rails at 0 V, no supply axis (rows P4–P4b) |

**[Annotated 2026-11-15 (issue #134): the `Client` row's klayout figure is
wrong. This run's committed reports
(`results/report-{sweep-a,sweep-b,ramp}.json.gz`) all carry
`provenance.klayout_version` `0.30.13`, not the 0.30.10 printed above;
`0.30.13` is the canonical figure (see `sim/README.md` for the convention).
The row's `klt` figure matches its artifacts exactly and stands. The table
is kept byte-stable; this annotation is the correction.]**

## What ran

One `klt sim` request per condition, submitted as one set:

```bash
PDK_ROOT=~/.ciel klt sim --batch-set sim/unpowered-pad/request-sweep-a.json \
                                     sim/unpowered-pad/request-sweep-b.json \
                                     sim/unpowered-pad/request-ramp.json \
        --wait-for-capacity 600 --capacity-retries 2 -o <outdir> --report-out <path>
```

| Request | Condition | Analysis | Units | Aggregate |
|---|---|---|---|---|
| `request-sweep-a.json` | both pads of the pair swept together, 0 → 2.4 V | `dc VPSRC 0 2.4 0.01` (241 pts) | 10 | `inconclusive` (7 fail, 3 inconclusive) |
| `request-sweep-b.json` | row P4's differential partner pattern, V_padn = 2.5 − V_padp | `dc VPSRC 0.9 1.6 0.005` (141 pts) | 10 | `fail` (10 fail) |
| `request-ramp.json` | VCCD/VDDIO 0 → nominal → 0 over 1 ms each way, pads held at 1.25 V | `tran 2u 2.4m` | 10 | `fail` (5 pass, 5 fail) |

Results: `results/summary-{sweep-a,sweep-b,ramp}.json` (per-corner values) and
`results/report-{sweep-a,sweep-b,ramp}.json.gz` (the full `klt sim` reports).
Every one of the 30 units returned a value for every declared measurement
(`valueless = 0`); no corner errored or timed out.

### The device under test, and why the top level

The benches `.include` `design/lvds_tx_analog.spice` and instantiate
`lvds_tx_analog` whole — the committed subcircuits, included rather than
copied. The top level rather than `driver` plus `pad_cell` separately, because
the P-side top-switch gates are driven by DR-008's gate-tracking devices and
the N-side gates by the predriver's off devices: a bench that invented a value
for `GPA`/`GPB`/`XPA`/`XPB`/`GNA`/`GNB`/`XNA`/`XNB` would either defeat the
gate tracking rows P4a/P4b are about or fabricate a pass. As it turns out, the
predriver's own output stage is where two of the four findings live, so a bench
that had cut it off would have reported a very different — and wrong — result.

`WELL`, `TOP` and `BOT` are local nets inside `drv_slice`, not ports, and
`driver` instantiates `drv_slice` four times, so there are **four independent
floating wells**. All four are probed and reported separately, as are all eight
(gate, well) pairs — `XPA`/`XPB` are shared by three slices whose wells are
separate nets.

Each pad is fed through its own 0 V ammeter source, so each pad's current is
graded on its own against P4's per-pad limit; in Sweep B the two are not equal
and opposite.

### Convergence, and no bleeder was needed

The curated guidance anticipated that the N-side gates would be
high-impedance enough to need a bleeder resistor, with a sensitivity check on
its value. **It was not needed and none was added**: 27 of 30 units solved with
no convergence diagnostic at all. The N-side gates are not in fact floating —
each is the drain of a `pfet_01v8` whose n-well sits on VCCD = 0 V and of an
`nfet_01v8` whose bulk sits on VSSIO = 0 V, so the node is clamped to the 0 V
rails by two junctions rather than left open. Because no bleeder exists, there
is no bleeder-value sensitivity check to report; adding a resistor purely to
have something to sweep would have been a fabricated check. `.nodeset`/`.ic`
were not used either — they would preempt the well voltage row P4b measures.

Three Sweep A units (`tt`, `sf`, `ss` at −40 °C) emitted
`nonconvergence: "Warning: Dynamic gmin stepping failed"`. The request declares
`options.fail_on_diagnostic: ["nonconvergence"]`, so those three are graded
**`inconclusive`, not `fail`** — their solves are not trusted and their pad
currents are excluded from every range quoted below. That grading is not
cosmetic: `tt`/−40 °C returned a pad current of **4271.4 A**, which is
physically impossible and is a solver artifact of finding F1 below. The other
two returned 4.95 mA and 5.27 mA, consistent with their trusted neighbours, but
are still reported as inconclusive rather than cherry-picked. *(The re-run
re-tests these three units on the fixed netlist: they still do not converge —
now recorded as finding F7, since F1 is no longer a candidate cause — and
remain excluded from the addendum's ranges too.)*

The requests also declare `options.node_voltage_bounds: {min: -3.63, max: 3.63}`
as a trust guard on every measurement in volts: nothing in this bench can
legitimately leave that window (the DC sweeps drive at most 2.4 V against 0 V
rails; the ramp's powered hold reaches VDDIO = 3.30 V, and 3.63 V is the G75
window top). No unit tripped it — **every voltage result below, including at the
three inconclusive corners, is inside the plausible window and varies smoothly
with corner and temperature.** The pads are driven by ideal sources, so the
pathological current of F1 does not move the well or gate nodes; the row
P4a/P4b voltage evidence stands at all 10 Sweep A corners even where the
current magnitude does not.

## Row P4 — pad current: **FAIL**

Limit: ≤ ±20 µA per pad for 0 ≤ V_pad ≤ 2.4 V with VCCD = VDDIO = 0 V.
Graded on `ipadp_max`/`ipadp_min`/`ipadn_max`/`ipadn_min` (current into each
pad). **FAIL at all 17 graded corners** — 7 of 10 in Sweep A (3 inconclusive)
and 10 of 10 in Sweep B.

Sweep A, worst pad current per corner, with the rail it returns to:

| Corner | i_padp worst | → VSSIO | → VDDIO | → VCCD | Status |
|---|---|---|---|---|---|
| tt/−40 °C | 4271.4 A | 8542.7 A | 14.9 mA | 0.189 mA | **inconclusive** |
| sf/−40 °C | 4.95 mA | 13.62 µA | 9.76 mA | 0.122 mA | **inconclusive** |
| ss/−40 °C | 5.27 mA | 13.62 µA | 10.39 mA | 0.131 mA | **inconclusive** |
| ff/−40 °C | 9.99 mA | 13.62 µA | 19.72 mA | 0.253 mA | fail |
| fs/−40 °C | 10.43 mA | 13.62 µA | 20.58 mA | 0.265 mA | fail |
| tt/125 °C | 443.75 A | 887.48 A | 24.6 mA | 0.162 mA | fail |
| sf/125 °C | 443.75 A | 887.48 A | 18.7 mA | 0.108 mA | fail |
| ff/125 °C | 443.76 A | 887.48 A | 29.0 mA | 0.214 mA | fail |
| ss/125 °C | 443.75 A | 887.48 A | 18.6 mA | 0.114 mA | fail |
| fs/125 °C | 443.76 A | 887.48 A | 27.6 mA | 0.223 mA | fail |

The rail decomposition is what makes this diagnosable, and it separates two
independent defects:

- **The VSSIO column is finding F1** — the pad-cell ESD diode's area
  parameter. It is violently temperature-dependent (13.62 µA at −40 °C,
  887.48 A at 125 °C for the pair) because it is a junction reverse saturation
  current, and at 125 °C it is not a physically meaningful number at all.
- **The VDDIO and VCCD columns are findings F2 and F3** — the driver's own
  back-power — and they are **not** dominated by F1. At −40 °C, where the F1
  term collapses to 13.62 µA, the pad still draws **9.99–10.43 mA** at the
  trusted corners, essentially all of it into VDDIO. That is **500× the ±20 µA
  limit from the driver alone**, independent of the pad-cell defect.

Sweep B (all 10 graded, all fail). At −40 °C, where F1 is negligible, the worst
pad current is **0.235–1.75 mA**, still 12×–87× the limit; at 125 °C it is
443.74 A. `vcms` sits at exactly 1.25 V at every corner, confirming the
common-mode sense resistors are an active pad-to-pad divider (finding F4).

The mildest condition measured anywhere is the ramp's static state (both pads
at 1.25 V, −40 °C): 8.03–72.4 µA per pad (both pads carry the same current
there, by symmetry). It is also the only place in this bench where the ±20 µA
limit is met at any corner — `sf` (8.03 µA), `ss` (8.82 µA) and `tt` (14.23 µA)
come in under it, while `ff` (37.10 µA) and `fs` (72.39 µA) do not. Row P4's own
graded conditions are the two DC sweeps, which fail at every graded corner.

## Row P4a — junction forward bias, per device: **FAIL**

Limit: every p+/n-well and n-well/p-substrate junction of the pad-facing
devices reverse-biased or ≤ 0.3 V forward, reported per device. Ranges are over
the 7 trusted Sweep A corners and all 10 Sweep B corners; `xsl_main` is quoted,
with the e-slice spread in the last column.

| Device(s) | Junction | Measurement | Sweep A | Sweep B | Limit | Verdict |
|---|---|---|---|---|---|---|
| `XMSPA` drain, `XMWPA` source | p+/n-well, pad to WELL | `ja_<s>_mspa_d` | 0.440–0.504 V | 0.255–0.489 V | 0.3 V | **FAIL** |
| `XMSPB` drain, `XMWPB` source | p+/n-well, pad to WELL | `ja_<s>_mspb_d` | 0.440–0.504 V | 0.255–0.489 V | 0.3 V | **FAIL** |
| `XMSPA`/`XMSPB` source | p+/n-well, TOP to WELL | `ja_<s>_msp_s` | 0.011–0.051 V | ≤ 0.051 V | 0.3 V | pass |
| `XMWVA`/`XMWVB` source | p+/n-well, VCCD to WELL | `ja_<s>_mwv_s` | ≈ 0 (< 1e-18 V) | ≈ 0 | 0.3 V | pass |
| `XMGTA` drain | p+/n-well, GPA to WELL | `ja_<s>_mgta_d` | ≈ 0 (< 2e-18 V) | ≈ 0 | 0.3 V | pass |
| `XMGTB` drain | p+/n-well, GPB to WELL | `ja_<s>_mgtb_d` | ≈ 0 | ≈ 0 | 0.3 V | pass |
| all WELL-bulk devices | n-well/p-substrate | `ja_<s>_nwsub` | ≈ 0 | ≈ 0 | 0.3 V | pass |
| `XMSNA`/`XMSNB` drains (×4 slices), pad-cell `XD1` anode, `XMESD` drain | n+/p-substrate | `ja_nsub_padp`, `ja_nsub_padn` | 0 V | −0.9 V | 0.3 V | pass |
| predriver `XMP_3pma`/`XMP_3pmb` drains | p+/n-well, GPA/GPB to VCCD | `ja_pre_gpa`, `ja_pre_gpb` | 0.410–0.675 V | 0.306–0.614 V | 0.3 V | **FAIL** |
| predriver `XMP_3pea`/`XMP_3peb` drains | p+/n-well, XPA/XPB to VCCD | `ja_pre_xpa`, `ja_pre_xpb` | 0.683–0.973 V | 0.550–0.737 V | 0.3 V | **FAIL** |
| predriver `XMP_3nma`/`XMP_3nmb`/`XMP_3nea`/`XMP_3neb` drains | p+/n-well, N-side gates to VCCD | `ja_pre_gna` etc. | ≈ 0 | ≈ 0 | 0.3 V | pass |

Two things are worth separating here.

**What DR-008 got right.** Every n+/p-substrate junction stays reverse-biased
at every corner — 0 V forward in Sweep A, −0.9 V in Sweep B. That is exactly
DR-008's claim that "the bottom NMOS switches' n+ drains sit in the grounded
p-substrate and are reverse-biased for any positive pad voltage, so they need
no measure beyond a gate held low", and it covers the ESD diode and snapback
NMOS too. The well-switch and gate-tracking devices' own junctions, and every
n-well/p-substrate junction, are likewise clean to within numerical noise.

**What it did not cover.** The pad-to-WELL junction misses 0.3 V by
0.14–0.20 V at every corner, because the well follows the pad one PMOS V_T
behind it rather than exactly (row P4b, below). And the predriver's output-stage
PMOS devices — whose drains *are* the eight switch-gate nets, and whose n-wells
sit on VCCD = 0 V — are forward-biased by up to 0.973 V. Those devices are not
in DR-008's pad-facing device list at all; this bench says they belong there.

## Row P4b — well and gate tracking: **FAIL**

### Floating well within 0.3 V of max(VCCD, V_pad): **FAIL**

| Quantity | Sweep A (7 trusted) | Sweep B (10) | Limit | Verdict |
|---|---|---|---|---|
| `wt_main` (xsl_main) | 0.440–0.504 V | 0.255–0.489 V | 0.3 V | **FAIL** |
| `wt_e0` / `wt_e1a` / `wt_e1b` | 0.422–0.517 V | 0.253–0.498 V | 0.3 V | **FAIL** |
| `well_main_max` at V_pad = 2.4 V | 1.896–1.960 V | — | (reported) | — |
| `well_e0_max` at V_pad = 2.4 V | 1.883–1.979 V | — | (reported) | — |

**The mechanism works; the tolerance does not.** The well does follow the pad —
it reaches 1.88–1.98 V when the pad is at 2.4 V, and in the ramp it rises to
1.42–1.80 V when VCCD reaches 1.80 V, so the `XMWVA`/`XMWVB`/`XMWPA`/`XMWPB`
pair tracks max(VCCD, V_pad) in both directions as DR-008 §1 specifies. It
tracks it through a PMOS source follower, so it lags by roughly a threshold,
and 0.44–0.52 V of lag misses a 0.3 V criterion. This is a tolerance miss on a
working mechanism, not a broken mechanism, and it is the mildest of the four
findings.

The three e-slices' wells agree to every reported digit at every corner. The
curated guidance flagged that `XPA`/`XPB` are shared by three slices with
separate wells and that a divergence between them would be the interesting
result; there is no divergence.

### Every top-switch gate within 0.3 V of its well: **FAIL**

All eight (gate, well) pairs, reported individually:

| Pair | Gate net | Sweep A (7 trusted) | Sweep B (10) | Limit | Verdict |
|---|---|---|---|---|---|
| `gw_main_a`, `gw_main_b` | GPA, GPB | 1.285–1.498 V | 0.637–0.831 V | 0.3 V | **FAIL** |
| `gw_e0_a`, `gw_e0_b` | XPA, XPB | 0.997–1.261 V | 0.489–0.646 V | 0.3 V | **FAIL** |
| `gw_e1a_a`, `gw_e1a_b` | XPA, XPB | 0.997–1.261 V | 0.489–0.646 V | 0.3 V | **FAIL** |
| `gw_e1b_a`, `gw_e1b_b` | XPA, XPB | 0.997–1.261 V | 0.489–0.646 V | 0.3 V | **FAIL** |

This is finding F3 and it is the most consequential result in this record:
**DR-008's gate tracking is defeated as netlisted.** The gate-tracking PMOS
does its job — `ja_<s>_mgta_d` shows GPA never rises above its well — but it
cannot pull the gate up to the well, because the predriver's output PMOS has
its n-well on VCCD = 0 V and its p+ drain/n-well junction clamps the gate at
0.41–0.68 V (GPA/GPB) or 0.68–0.97 V (XPA/XPB) while the well is at 1.9 V. The
gate therefore sits 1.3–1.5 V *below* its well, the top switch is not off, and
the pad has a path through it to TOP — which is where the 10 mA into VDDIO of
finding F2 comes from. DR-008 §2 specifies the gate-tracking device but its
device list gives the predriver output stage no floating well and no isolation,
so the mechanism has nothing to hold the gate against.

### Every thin-oxide terminal pair ≤ 1.98 V: **FAIL in Sweep A, pass in Sweep B**

The curated guidance flagged a genuine reading ambiguity in "every thin-oxide
terminal pair": taken literally it includes bulk-referenced pairs, which are
reverse-biased junctions rather than oxide stress. **Both readings are reported
and both agree on the verdict**, so the ambiguity does not need settling:

| Reading | Measurement | Sweep A | Sweep B | Limit | Verdict |
|---|---|---|---|---|---|
| gate-referenced (oxide stress): g-s, g-d, g-b of `XMSPA`/`XMSPB`/`XMSNA`/`XMSNB` | `tox_<s>_ox` | 2.400 V | 1.600 V | 1.98 V | **FAIL** / pass |
| channel pair: drain-source of the same four | `tox_<s>_ds` | 2.293–2.400 V | 1.534–1.600 V | 1.98 V | **FAIL** / pass |
| bulk-referenced, p-side | `tox_<s>_db` | 0.719–0.931 V | ≤ 0.489 V | 1.98 V | pass |
| bulk-referenced, N-side drain-bulk | `tox_nsub_padp`, `tox_nsub_padn` | 2.400 V | 1.600 V | 1.98 V | **FAIL** / pass |
| predriver output stage, gate-referenced | `tox_pre_ox` | 0.683–0.973 V | 0.550–0.737 V | 1.98 V | pass |
| predriver output stage, drain-to-rail | `tox_pre_ds` | 0.683–0.973 V | 0.550–0.737 V | 1.98 V | pass |

The worst gate-referenced pair is 2.400 V at every Sweep A corner, flat across
process and temperature because it is set by the stimulus: it is
|V(GNA) − V(PADP)| with `GNA` clamped at 0 V and the pad at its 2.4 V endpoint,
on `XMSNA OUTP GNA BOT VSSIO sky130_fd_pr__nfet_01v8` — a thin-oxide drain on
the pad with an untracked gate. That is exactly the exposure the curated
guidance predicted by hand (finding F5), now confirmed in simulation.
DR-008's gate tracking covers only the P-side gates; there is no N-side
equivalent in the committed netlist.

Because the criterion is driven by the pad endpoint, Sweep B — which only
reaches 1.6 V — passes it at every corner. The row's condition is the full
0–2.4 V range, so the Sweep A result is the governing one.

**Device scope of this check.** The thin-oxide devices able to see a nonzero
terminal voltage in the unpowered state are the pad-reachable ones: the four
slices' top switches and pull-downs, and the predriver output stage whose
drains are the switch gates. That is asserted as evidence rather than argument:
`core_max`, the worst voltage on the predriver's pre-output thin-oxide chain
(`g_ma`, `g_mb`, `s1_*`, `s2_*`) and the three `drv_sel` bias outputs, is
**≤ 1.04e-18 V at the 7 trusted Sweep A corners and ≤ 2.54e-13 V in Sweep B**
— zero to numerical noise. At the three inconclusive Sweep A corners it reaches
0.32–0.48 mV, which is still five orders below any stress of interest and is
consistent with those solves' own residual rather than with a real bias.
Nothing deeper in the core is stressed.

### Supply ramp, ±1 mA excursion: **covered — passes on the excursion reading**

The ramp was run, not omitted. VCCD 0 → 1.80 V and VDDIO 0 → 3.30 V over 1 ms,
a 0.2 ms hold at nominal, 1 ms back down, pads held at 1.25 V throughout
(nominal rails per `spec/target-spec.md` lines 60–62).

The row bounds the pad-current **excursion** over the ramp, so two numbers are
reported: the graded absolute current, and the excursion above the static
pre-ramp current at t = 0.

| Corner | static i_padp (t = 0) | worst i_padp | excursion, pad P | excursion, pad N | WELL at hold | Graded |
|---|---|---|---|---|---|---|
| tt/−40 °C | 14.23 µA | 14.23 µA | 0 | 8.82 µA | 1.541 V | pass |
| sf/−40 °C | 8.03 µA | 8.03 µA | 60 pA | 77.3 nA | 1.415 V | pass |
| ff/−40 °C | 37.10 µA | 37.10 µA | 0 | 43.8 µA | 1.774 V | pass |
| ss/−40 °C | 8.82 µA | 8.83 µA | 3.13 nA | 1.21 µA | 1.425 V | pass |
| fs/−40 °C | 72.39 µA | 72.39 µA | 0 | 167.6 µA | 1.798 V | pass |
| tt/125 °C | 443.73 A | 443.73 A | 0 | 0 | 1.799 V | **fail** |
| sf/125 °C | 443.73 A | 443.73 A | 0 | 0 | 1.788 V | **fail** |
| ff/125 °C | 443.73 A | 443.73 A | 0 | 0 | 1.800 V | **fail** |
| ss/125 °C | 443.73 A | 443.73 A | 0 | 0 | 1.794 V | **fail** |
| fs/125 °C | 443.73 A | 443.73 A | 0 | 0 | 1.797 V | **fail** |

**On the excursion reading the criterion passes at all 10 corners**: the worst
excursion anywhere is 167.6 µA, against a ±1 mA bound. The five 125 °C failures
are the *static* 443.73 A offset of finding F1 — the ramp contributes exactly
zero excursion there — so they are a restatement of the P4 failure, not a
separate dynamic problem. The ramp also gives the clearest positive evidence
for DR-008 §1: the floating well rises to 1.42–1.80 V at the powered hold,
tracking VCCD = 1.80 V, and returns on the way down.

## Findings

Recorded as evidence. **No fix is applied here** — the issue's Out of Scope
list forbids changing the schematics, device sizes or `spec/`, and the repo
rule is that agents do not relax a ratified spec to make a row pass. Each
finding names the follow-up it owes.

### F1 — pad-cell ESD diode area/perimeter are ~11 orders of magnitude out (blocking; fixed on main)

At the base commit, `design/pad_cell/pad_cell.spice` (and `pad_cell.sch`, where
it originates) carried:

```
XD1 VSSIO PAD sky130_fd_pr__diode_pw2nd_11v0 area=4e14 perim=8e7
```

sky130's diode model carries the unit conversions internally —
`cj = '0.0008512*1e-12*…'` F/m² and `cjsw = '8.5204e-011*1e-6*…'` F/m in
`sky130_fd_pr__diode_pw2nd_11v0.model.spice` — so the instance parameters are
in **µm² and µm**. `area=4e14` is therefore 4 × 10¹⁴ µm² = 4 × 10⁸ mm².

Measured consequences (single-corner local probes at `tt`, 27 °C, plus the
recorded grid):

| `area` / `perim` | reverse current at V = 2.4 V | junction capacitance at 1.25 V |
|---|---|---|
| `4e14` / `8e7` (committed) | **107.4 mA** | **0.252 F** |
| `4` / `8` (a ~4 µm² junction) | 2.40 pA (at ngspice's gmin floor) | — |
| `1400` / `150` (~1400 µm², sized to row P1's 1.2 pF pad+ESD allocation) | 2.78 pA (gmin floor) | 0.894 pF |

Across the recorded grid the committed value gives 13.62 µA at −40 °C and
887.48 A at 125 °C for the pad pair — a junction reverse saturation current's
exponential temperature dependence, not a leakage spec.

This defect is not confined to row P4. A 0.252 F pad capacitance is 11 orders
above row **P1**'s 1.2 pF pad + ESD allocation, so any P1 result computed from
this netlist is also void. And it is what makes three Sweep A units
numerically untrustworthy: driving a ~10²–10³ A ideal junction from an ideal
voltage source is what "Dynamic gmin stepping failed" and the 4271.4 A artifact
are about.

**Fixed on main**: `cd0c89a` (#100) re-sized the diode to `area=64 perim=32` —
an 8.0 × 8.0 µm junction sized from row P1's budget — and closed the geometry
question this finding opens; that commit cites the same 107.4 mA / 0.25 F
measured here, so the two efforts found the same defect independently. What
remains owed is only the **re-run** of this bench against the fixed netlist,
filed as #125. Until it runs, the *magnitudes* in the P4 table above describe
the base-commit netlist and are not usable as leakage figures — though the
**verdicts** stand, because F2 and F3 alone exceed the limit by 500× at the
corners where F1 is negligible. *(That re-run has now run: the addendum at
the end of this record re-measures the magnitudes on the fixed netlist and
confirms the verdicts.)*

### F2 — the driver back-powers VDDIO through the current source's grounded n-well

At −40 °C, where F1 contributes 13.62 µA, each pad still draws 9.99–10.43 mA at
the trusted corners and `i(VDDIO)` carries 19.72–20.58 mA — the whole of it.

The path: the top switch is not off (F3), so the pad drives the switch source
node `TOP`; `XMPS TOP PG VDDIO VDDIO sky130_fd_pr__pfet_g5v0d10v5` has its
n-well on VDDIO = 0 V, so its p+ drain/n-well junction conducts from `TOP` into
the grounded rail. DR-008 §4 states that "the current source needs no measure
of its own … with both switches off that node has no DC path from the pad, and
the device's own n-well is at VDDIO = 0 V with its drain floating". The premise
"with both switches off" does not hold, so neither does the conclusion. In
`xsl_main` the device is `mult=11`, so this is the largest single path.

**Owed**: an amendment to `DR-008` (a new decision record, per the repo rule
that a change to these rows is a new decision record) addressing the current
source's well in the unpowered state — or establishing that fixing F3 alone
closes it, since with the switches genuinely off the premise is restored.

### F3 — gate tracking is defeated by the predriver's grounded output-stage n-well

All eight (gate, well) pairs miss the 0.3 V criterion by 0.7–1.5 V. The
gate-tracking PMOS pulls each P-side gate toward its well, but the predriver's
output PMOS (`XMP_3pma`/`XMP_3pmb`/`XMP_3pea`/`XMP_3peb`, all `pfet_01v8`) has
its n-well on VCCD = 0 V, and its p+ drain/n-well junction clamps that same
gate node 0.41–0.97 V above ground. The gate cannot reach the well, the top
switch stays on, and 0.11–0.27 mA flows into VCCD through the clamp.

DR-008 §2 specifies the gate-tracking device; its device list does not give the
predriver output stage a floating well or any isolation from the lifted gate
node. This is the root cause of the P4b gate criterion, and — through F2 — of
most of the P4 current at the corners where F1 is negligible.

**Owed**: the same `DR-008` amendment. This is the one to fix first: it is
upstream of F2.

### F4 — the common-mode sense resistors are a real pad-to-pad path, but not the dominant one (confirmed, minor)

The curated guidance traced `XRS1`/`XRS2` (`res_high_po_1p41`, `L=15`) by hand
to ≈ 3.71 kΩ each, ≈ 7.41 kΩ pad to pad, giving ≈ 94 µA at Sweep B's 0.7 V
differential. The mechanism is confirmed: `vcms` sits at exactly 1.25 V at every
Sweep B corner, which is the resistive divider's mid node and could not happen
otherwise.

The magnitude is not the limiting term. `idiff` — the differential half of the
pad current, (i_padp − i_padn)/2, in which anything returning to a rail cancels
and only a pad-to-pad path survives — measures **0.165–0.929 mA at −40 °C** and
18.3–19.7 mA at 125 °C, against the ≈ 94 µA the resistors alone predict. The
rest is pad-to-pad leakage through the switch devices (PADP–TOP–PADN and
PADP–BOT–PADN), i.e. F3 again. In Sweep A `idiff` is ≤ 3.7e-13 A, zero by
symmetry, which is the cross-check that the decomposition is sound.

**Owed**: nothing on its own. It is subsumed by the F3 follow-up; recorded so
the hand-traced prediction is marked confirmed-but-not-dominant rather than
left open.

### F5 — N-side thin-oxide exposure (confirmed)

Confirmed as predicted: the worst gate-referenced thin-oxide pair is 2.400 V at
every Sweep A corner, set by |V(GNA) − V(PADP)| on `XMSNA` with `GNA` at 0 V
and the pad at 2.4 V, against the 1.98 V ceiling. Covered by the F3/DR-008
amendment, which has to decide whether the N-side gates get tracking of their
own.

### F6 — an untracked `~/.spiceinit` was deciding device sizing (evidence hygiene, fixed here)

Not a design finding, but it nearly produced a wrong record and it affects
other benches in this repo.

ngspice's `wnflag` decides whether a BSIM device's `W` is the total width
(divided among `nf` fingers) or the width of each finger. This host had
`set wnflag=1` in an untracked `~/.spiceinit`, so the first local run of this
bench passed while a batch unit on a **byte-identical ngspice-47 build** aborted
with `Fatal: Vsat at current temperature = -4117.03 is not positive` during
BSIM4v5.5.0 parameter checking — the wrong value selects a different model bin
for `sky130_fd_pr__esd_nfet_g5v0d10v5`, and that bin's `vsat_diff` drives
`vsat` negative.

`wnflag=1` is this netlist's own convention, established from the committed
geometry rather than from documentation: `XMSPA` (`W=3.6`, `nf=4`) carries
`ad=0.522 as=0.783 pd=4.76 ps=7.14`, which is exactly 0.29 µm of diffusion
extension on a 3.6/4 = 0.9 µm finger — the per-finger reading of `W` overstates
all four by 4×. `XMPS` (`W=12.8`, `nf=2`) agrees at 2×, and the `nf=1` devices
pin the 0.29 µm extension itself. All three requests therefore declare
`options.ngspice_init: ["set wnflag=1"]`, which `klt sim` materializes as a
per-corner `.spiceinit`. With it declared, the bench gives identical results on
a local run with `$HOME` neutralized and on the fleet.

**Owed**: a follow-up to declare the same setting in `sim/pdk-smoke/request.json`.
That bench's recorded numbers are **not** affected — every device in it is
`nf=1`, where the two readings coincide — but the omission is latent for any
future multi-finger bench that copies it as a template.

### F7 — the −40 °C Sweep A nonconvergence is not F1 (found by the #125 re-run; open)

The re-run of this bench against the ESD-fixed cell (addendum below) shows the
same three Sweep A units — `tt`, `sf`, `ss` at −40 °C — still emitting
`nonconvergence: "Warning: Dynamic gmin stepping failed"`. F1 is no longer a
candidate explanation: the 0.252 F junction and the 4271.4 A artifact it
produced are gone from the netlist, and the three failing units' own results
are now physically plausible and in family with their neighbours (7.55 /
4.94 / 5.26 mA pad currents). The same corners solve cleanly at 27 °C (local
probe) and 125 °C (trusted fleet units), so the failure is specific to the
−40 °C solves.

The grading consequence is unchanged: `fail_on_diagnostic:
["nonconvergence"]` makes the three units `inconclusive`, and their pad
currents remain excluded from every range quoted in this record and its
addendum. Unlike the base record's three inconclusive units, these can no
longer be attributed to a known defect — this finding is the acknowledgment
that their nonconvergence cause is **not identified**.

**Owed**: a bench-level convergence investigation at −40 °C (solver option
probes, source-stepping alternatives, or an operating-point pre-solve) before
any −40 °C Sweep A pad-current figure from this bench is trusted. Not
investigated here — the re-run is evidence only.

## Tool notes

Three corrections to the curated guidance, recorded because they cost time and
because the first is the opposite of what the issue predicted.

**`klt sim` does stage the netlist's own `.include` closure.** The issue
expected it might not, and provided for a `build-deck.sh` fallback plus a
friction filing at `2AMLogic/klayout-tools`. Neither is needed and neither was
done. The batch report's `environment.netlist_closure` lists all three files,
two levels deep and resolved against each file's own directory:

```
sim/unpowered-pad/tb_sweep_a.spice      f6c6e439…
sim/unpowered-pad/tb_unpowered.spice    b1bb6c53…
design/lvds_tx_analog.spice             e4e96a1b…
```

The dry-run observation behind the concern was sound but misread:
`staged_files` reports the `options.stage_model_inputs` closure only (319
entries, all `models.lib`), while the netlist closure is a separate mechanism
reported under `environment.netlist_closure`. `docs/cli/sim.md` documents it as
"Off-host backends stage the netlist's `.include` closure".

**Pinning the PDK root: `$PDK_ROOT`, not `models.pdk_root`.** Two installs on
this host provide variant `sky130A` (`~/.ciel`, the pinned one, and
`~/.volare`) and `klt` resolves first-match-wins, so the root does need
pinning. But `models.pdk_root` — and the `--pdk-root` flag that folds into it —
is **refused on the batch backend** (`models_pdk_root_host_path`): it is a
submitting-host path and is forwarded verbatim to a runner where it does not
exist. The client-side pin that backend accepts is the `$PDK_ROOT` environment
variable, which is why the reproduce command above sets it and the request
files do not carry the field. `klt` still warns about the skipped install on
every run; the warning is expected and the pinned library's sha256 in the table
above is the check that matters.

**`environment.ngspice_init` is not echoed** in this `klt` version's report
(the field is `null` even when the setting is in force and demonstrably
effective). Provenance for finding F6's setting is therefore the committed
`request-*.json` files and their content hashes, not the report.

## Caveats

- **Simulated, pre-layout, and against a proposed spec.** Schematic netlist
  (`netlist_source: "schematic"`); no extraction, no post-layout, no silicon.
  Rows P4–P4b are proposed figures under `DR-008`, not ratified limits.
- **The P4 current magnitudes are not usable leakage figures** until finding
  F1 is corrected, and three Sweep A units are graded `inconclusive` for that
  reason. The P4/P4a/P4b **verdicts** do not depend on F1: findings F2 and F3
  exceed the P4 limit by 500× at the corners where F1 is negligible, and every
  P4a/P4b voltage result is inside the declared plausibility window at all 10
  corners. *(The magnitudes have since been re-measured on the fixed netlist —
  see the addendum at the end of this record; the three units still do not
  converge, now as finding F7, and the verdicts stand.)*
- **Row P2 (ESD adequacy) is untouched** — not provable by simulation, per the
  spec's own verification column.
- **The worker image carries its own sky130A** at a different open_pdks
  revision than the pin. `options.stage_model_inputs: true` ships the pinned
  `sky130.lib.spice` and its 319-file closure with every job, so the executed
  models are the pinned ones. This `klt` version's report does not populate a
  `pdk_stamp_comparison` field; the evidence that staging took effect is
  `environment.staged_model_inputs` (319 entries, `source_sha256`
  `17c208a6…e075f64` matching the pinned library) in each
  `results/report-*.json.gz`.
- **No Monte Carlo.** Rows P4–P4b are deterministic over the process grid;
  DR-008 says so explicitly ("the limits are leakage bounds, not matching").
- **Reproducibility checked.** The grid was run twice on the fleet, in
  independent job sets, and the two runs agree on **all 2000 recorded values
  bit-for-bit** (890 + 890 + 220). The second run is the one recorded here;
  the first differed only in `options.timeout_s`, which was lowered from
  900/3600 s to 120 s so the fleet's conservative whole-job bound
  (timeout × units + 120 s) fits inside its 3600 s ceiling. Observed per-unit
  runtime is 11–12 s.
- Reproduce: `PDK_ROOT=~/.ciel klt sim --batch-set sim/unpowered-pad/request-sweep-a.json
  sim/unpowered-pad/request-sweep-b.json sim/unpowered-pad/request-ramp.json
  --wait-for-capacity 600 --capacity-retries 2 -o <outdir> --report-out <path>`.
  Exit 4 (Sweep A, `inconclusive`) and exit 3 (Sweep B, ramp, `fail`) are the
  expected codes, not errors.

## Addendum 2026-11-15 — re-run against the ESD-fixed pad cell (`cd0c89a`; issue #125)

**Append-only.** Everything above this heading is the base-commit record at
`d7da34a8` and stays exactly as written; this section is the re-run that record
fences off (#125). It replaces the five figures F1 contaminated — F1's own
numbers, the 125 °C current magnitudes, the three `inconclusive` Sweep A
units' status, the "voids row P1" corollary, and the ramp's graded absolute
reading — with measured ones. It changes no verdict and no limit, and touches
no `spec/` text.

### Why every delta below is attributable to the diode

A canonical per-instance comparison of `design/lvds_tx_analog.spice` between
the base record's commit `d7da34a8` and this addendum's base `de214b2`
(`git show` of each; `+` continuation lines joined, tokens sorted, comments
stripped; all 116 instance lines) reports **exactly one** differing instance —
`XD1 PAD VSSIO sky130_fd_pr__diode_pw2nd_11v0 area=4e14 perim=8e7` →
`area=64 perim=32` — and **zero** differences in instance names, node
connectivity or model names. No `W`, `L`, `nf`, `ad`, `as`, `pd`, `ps`, `nrd`,
`nrs`, `sa`, `sb`, `sd`, `mult` or `m` value moved anywhere. The raw
`git diff` reads as 428 changed lines; that is `klt netlist` re-wrapping
continuation lines, not device changes. The four testbenches are
**byte-identical** to the ones the base record graded — the re-run's sha256s
match the header table's pins — so the re-run is a true single-variable A/B.

### Provenance

| Field | Value |
|---|---|
| Repo base commit | `de214b2155d103133b2f6b07fa076e1344814b04` (post-`cd0c89a`, post-#107) |
| PDK | sky130A, same pinned install (`~/.ciel`), same model library as the base record |
| Model library sha256 | `17c208a699228f5acb87bf59c09c22a4c4d3937b6766b4957737d34e8e075f64` (`sky130.lib.spice` — unchanged) |
| Design netlist sha256 | `b90b61fd221bb1d46e3a4aad0b670331218d43be473d03a08ab84e86af19d28f` (`design/lvds_tx_analog.spice`; base record pinned `e4e96a1b…c980b74e`) |
| Testbench sha256s | identical to the header table's four pins (`b1bb6c53…`, `f6c6e439…`, `3dd141d7…`, `8f45d4ac…`) |
| Client | `klt 0.9.3.dev3+gd5d57daf9a14`, klayout 0.30.13 (base record: `klt 0.9.2.dev1022+g2a9c52b27ce7`, klayout 0.30.13 — the same klayout module both runs; corrected 2026-11-15, issue #134) |
| Engine | ngspice-47 on the batch worker, creation date 2026-11-13 23:19:32 UTC, binary sha256 `39ca1adb826660324c3626f72bd946ec40704f0f3fc8e243c623f76e24b3eee2` — **the same build as the recorded run** |
| Backend | `batch`, `options.stage_model_inputs: true` (319 staged model inputs, pinned library) |
| Jobs | `klt-sim-2bb9e8aa16f1` (Sweep A), `klt-sim-955510835321` (Sweep B), `klt-sim-7e38da4564be` (ramp); 10 units each, 30 total |
| Corner grid | unchanged: `tt`/`sf`/`ff`/`ss`/`fs` × −40 / 125 °C |
| Completeness | every unit returned a value for every declared measurement (89 / 89 / 22, `valueless` = 0); no corner errored or timed out; `node_voltage_bounds` (±3.63 V) never tripped |
| Artifacts | `results/de214b2/summary-{sweep-a,sweep-b,ramp}.json` and `results/de214b2/report-{sweep-a,sweep-b,ramp}.json.gz` (the base-commit artifacts in `results/` are untouched) |

**[Annotated 2026-11-15 (issue #134): the `Client` row above was corrected in
place — it originally printed klayout 0.30.12 (and the base record 0.30.10),
but both runs' own reports (`results/de214b2/report-*.json.gz`,
`results/report-*.json.gz`) carry `provenance.klayout_version` `0.30.13`,
which is canonical; see `sim/README.md` for the convention. The `klt`
figures were already correct.]**

The three requests were re-run **unchanged** — no edit to any `request-*.json`
or `tb_*.spice` — with the base record's own reproduce line. Exit codes:
Sweep A 4 (`inconclusive`), Sweep B 3, ramp 3; the `--batch-set` envelope
exits 4.

| Request | Aggregate (this re-run) | Aggregate (base record) |
|---|---|---|
| `request-sweep-a.json` | `inconclusive` (7 fail, 3 inconclusive) | `inconclusive` (7 fail, 3 inconclusive) |
| `request-sweep-b.json` | `fail` (10 fail) | `fail` (10 fail) |
| `request-ramp.json` | `fail` (7 pass, 3 fail) | `fail` (5 pass, 5 fail) |

### Single-corner local probe (host rule; run before the grid)

Sweep A at `tt`/27 °C with `--backend local` (one corner; a throwaway request
outside the repo — the committed requests were not touched). The deck
elaborates against the fixed cell and solves with no diagnostic: `ivssio_max`
= **105.7 pA**, against **107.4 mA** from the F1-era probe at the same corner
(F1's own table above) — the pad current has collapsed to leakage scale. The
unit still fails limits on F2/F3 (`ipadp_max` 9.54 mA, `ivddio_max` 18.9 mA),
as every corner below does.

### F1 recheck — reverse current and junction capacitance at `area=64 perim=32`

Not re-derived here: `sim/pad-dc/RECORD.md` measures the corrected cell on its
own grid and is the measurement of record — worst reverse shunt at the LVDS
common mode **2.04 nA** (`sf`, 125 °C), **2.48 nA** at 2.4 V, `D1`
**54.1 fF** at 64 µm², `XMESD` 60.5 fF, `pad_cell` total **114.6 fF** against
row P1's 139 fF allocation (24.4 fF reserve). This bench cross-checks the
current side with the **VSSIO rail ammeter** (the pad pair's return into the
grounded rail): **94–95 pA** at −40 °C at the trusted corners (base: 13.62 µA)
and **3.25–10.34 nA** at 125 °C across the five corners (base: 887.48 A). Same
leakage scale as `sim/pad-dc`'s 1.0–2.5 nA; the up-to-~4× excess over the bare
cell is the additional paths a top-level bench — where the pad also feeds the
driver's switch and well devices — opens into VSSIO beyond D1 itself. No
disagreement in scale or sign. The capacitance side is not measurable by this
bench (DC and transient analyses only) and is taken from `sim/pad-dc/` as-is.

### Row P4 — pad current, re-measured: **FAIL** (unchanged)

Sweep A, worst pad current per corner, same columns as the base table:

| Corner | i_padp worst | → VSSIO | → VDDIO | → VCCD | Status |
|---|---|---|---|---|---|
| tt/−40 °C | 7.55 mA | 5.24 nA | 14.90 mA | 0.189 mA | **inconclusive** |
| sf/−40 °C | 4.94 mA | 95.4 pA | 9.76 mA | 0.122 mA | **inconclusive** |
| ss/−40 °C | 5.26 mA | 94.5 pA | 10.39 mA | 0.131 mA | **inconclusive** |
| ff/−40 °C | 9.98 mA | 95.1 pA | 19.72 mA | 0.253 mA | fail |
| fs/−40 °C | 10.42 mA | 94.5 pA | 20.58 mA | 0.265 mA | fail |
| tt/125 °C | 12.36 mA | 5.52 nA | 24.56 mA | 0.162 mA | fail |
| sf/125 °C | 9.39 mA | 10.34 nA | 18.67 mA | 0.108 mA | fail |
| ff/125 °C | 14.58 mA | 8.57 nA | 28.95 mA | 0.214 mA | fail |
| ss/125 °C | 9.33 mA | 3.72 nA | 18.55 mA | 0.114 mA | fail |
| fs/125 °C | 13.93 mA | 3.25 nA | 27.63 mA | 0.223 mA | fail |

**The VSSIO column — F1's signature — is gone.** Base: 13.62 µA at −40 °C,
887.48 A at 125 °C (the physically impossible number the base record flags).
Re-run: 94–95 pA at −40 °C (trusted corners) and 3.25–10.34 nA at 125 °C —
~145× down at −40 °C and ~11 orders down at 125 °C, smooth across corners and
following a junction-leakage temperature law instead of exploding. The
→ VDDIO and → VCCD columns reproduce the base record's printed digits exactly
(F2 and F3 unchanged), and `i_padp` worst shifts only at its last digit where
the diode's own pA-scale loading of the pad node reaches (e.g. ff/−40 °C
9.99 → 9.98 mA). `i_padp` worst at 125 °C correspondingly collapses
443.75 A → 9.33–14.58 mA: that figure was never anything but F1's artifact
riding the pad ammeter.

Sweep B, all 10 graded, all **fail** (unchanged aggregate). At −40 °C the
worst pad current is **0.228–1.74 mA** (base: 0.235–1.75 mA — unchanged within
the diode's last-digit loading; still 12×–87× the limit from F2/F3 alone). At
125 °C it is **2.51–5.27 mA** (base: 443.74 A). `idiff` at −40 °C measures
**0.165–0.929 mA — the base record's range to every reported digit** (the
F4/F3 pad-to-pad decomposition is untouched); at 125 °C it is 1.30–2.72 mA
(base: 18.3–19.7 mA — the F1 term, gone). `vcms` still sits at exactly 1.25 V
at every corner (F4, unchanged).

### Convergence at −40 °C: the same three units still do not solve — **finding F7**

`tt`, `sf` and `ss` at −40 °C emit
`nonconvergence: "Warning: Dynamic gmin stepping failed"` again, on the fixed
netlist. F1 can no longer explain this: the 4271.4 A artifact and the 0.252 F
junction it sprang from are gone, and these three units' own results are now
physically plausible — 7.55 / 4.94 / 5.26 mA pad currents, in family with
their neighbours — but the request's `fail_on_diagnostic:
["nonconvergence"]` still grades them `inconclusive` and their pad currents
stay excluded from every range above. The same corner solves cleanly at 27 °C
(the local probe) and at 125 °C (trusted). Recorded as **finding F7** below:
the −40 °C nonconvergence has a cause distinct from F1 that this re-run does
not identify.

### Rows P4a / P4b — voltage evidence unchanged

Every topology-driven voltage in the base tables reproduces **to the digits
the base record printed** (ranges over the 7 trusted Sweep A corners):

| Quantity | Base record (7 trusted) | This re-run (7 trusted) |
|---|---|---|
| `ja_*_mspa_d` / `wt_main` | 0.440–0.504 V | 0.440–0.504 V |
| `gw_main_a` / `gw_main_b` | 1.285–1.498 V | 1.285–1.498 V |
| `gw_e0_*` / `gw_e1a_*` / `gw_e1b_*` | 0.997–1.261 V | 0.997–1.261 V |
| `ja_pre_gpa` / `ja_pre_gpb` | 0.410–0.675 V | 0.410–0.675 V |
| `ja_pre_xpa` / `ja_pre_xpb` | 0.683–0.973 V | 0.683–0.973 V |
| `tox_*_ox` worst (Sweep A) | 2.400 V | 2.400 V |
| `well_main_max` at V_pad = 2.4 V | 1.896–1.960 V | 1.896–1.960 V |
| `core_max` (trusted) | ≤ 1.04e-18 V | ≤ 9.4e-14 V (still ≈ 0, sub-0.1 nV) |
| `core_max` (3 inconclusive corners) | 0.32–0.48 mV | ≤ 0.483 mV (same residual scale) |

At the three still-inconclusive corners every voltage is likewise in family
(`wt_main` ≤ 0.416 V, `gw_main` ≤ 1.332 V). **F2, F3, F4 and F5 stand as
written; nothing about them moves.** Row P4a: **FAIL**. Row P4b: **FAIL** —
both unchanged, as the base record predicted from topology.

### The "voids row P1" corollary of F1 — resolved

F1 voided any row P1 figure computed from the `area=4e14` netlist (a 0.252 F
junction against P1's 1.2 pF pad + ESD allocation). With the cell at
`area=64 perim=32`, a P1 figure computed from this netlist **is meaningful**:
`sim/pad-dc/RECORD.md` measures `pad_cell` at **114.6 fF** against the 139 fF
allocation with 24.4 fF reserve, and is the measurement of record. The base
record's **0.252 F** figure is superseded: it describes the base-commit
netlist only, and is retained above solely as F1's evidence.

### Ramp — graded absolute re-reported; excursion reading confirmed unchanged

| Corner | static i_padp (t = 0) | worst i_padp | excursion, pad P | excursion, pad N | WELL at hold | Graded |
|---|---|---|---|---|---|---|
| tt/−40 °C | 7.42 µA | 7.42 µA | 0 | 8.82 µA | 1.541 V | pass |
| sf/−40 °C | 1.22 µA | 1.22 µA | 0 | 77.2 nA | 1.415 V | pass |
| ff/−40 °C | 30.29 µA | 30.29 µA | 0 | 43.8 µA | 1.774 V | pass |
| ss/−40 °C | 2.02 µA | 2.02 µA | 0 | 1.21 µA | 1.425 V | pass |
| fs/−40 °C | 65.58 µA | 65.58 µA | 0 | 167.6 µA | 1.798 V | pass |
| tt/125 °C | 1.122 mA | 1.122 mA | 0 | 0 | 1.799 V | **fail** |
| sf/125 °C | 520.4 µA | 520.4 µA | 0 | 0 | 1.788 V | pass |
| ff/125 °C | 1.642 mA | 1.642 mA | 0 | 0 | 1.800 V | **fail** |
| ss/125 °C | 642.0 µA | 642.0 µA | 0 | 0 | 1.794 V | pass |
| fs/125 °C | 1.801 mA | 1.801 mA | 0 | 0 | 1.800 V | **fail** |

**The excursion reading is confirmed unchanged.** Worst excursion anywhere is
167.6 µA (pad N, fs/−40 °C) against the ±1 mA bound — the base record's
figures to their reported digits; pad P excurses exactly 0 at every corner,
again as before. The WELL-at-hold tracking figures match to the millivolt
(one last-digit shift: fs/125 °C 1.797 → 1.800 V), so the positive evidence
for DR-008 §1 stands.

**The graded absolute reading — one of the five fenced-off items — is
replaced.** The base run's 443.73 A static offset at 125 °C is gone; the five
125 °C corners now grade 520.4 µA–1.801 mA, so `sf` and `ss` **pass** where
they previously failed, and the ramp aggregate moves from 5 pass / 5 fail to
**7 pass / 3 fail**. The three remaining failures (`tt`/`ff`/`fs`, 1.12–1.80
mA) are the F2/F3 back-power against the ±1 mA bound, not a diode artifact.
Each −40 °C static is the base record's figure minus exactly 6.81 µA — the
per-pad share of F1's 13.62 µA pair term — an arithmetic confirmation of the
single-variable A/B. The base text's observation still holds qualitatively:
the ramp's static state remains the mildest condition in this bench, and
`sf` (1.22 µA), `ss` (2.02 µA) and `tt` (7.42 µA) come in under the ±20 µA
limit there while `ff` (30.29 µA) and `fs` (65.58 µA) do not.

### Verdicts

Rows **P4, P4a and P4b all still FAIL** at the re-run base commit, exactly as
the base record graded them at `d7da34a8`. No graded limit moved and no
`spec/` text changed. The only aggregate that improved is the ramp's graded
absolute (5 → 7 passing units), which is one of the five fenced-off readings
this re-run was filed to replace — it reflects the removal of F1's 443.73 A
static offset, not a relaxation. **Toolchain note:** the client moved
(`klt 0.9.2…` → `0.9.3…`) while the engine build
and model library stayed identical and the klayout module was `0.30.13`
across both runs (each record originally printed a different klayout
figure; corrected and annotated in the provenance blocks above — issue
#134); every topology-driven figure reproduced
the base record's printed digits, so there is no evidence the client change
moved any number on this deck — every figure that moved moves where the diode
sits, which the instance comparison above licenses attributing to `XD1`.

## Addendum 2026-11-20 — F3 isolation fix (issue #167, `DR-010` proposed)

**Simulated, not measured; graded against the PROPOSED rows.** Base commit
`e27999f` plus this change. Nothing in `spec/target-spec.md` or `DR-008` was
edited; the arrangement is in the new proposed record `DR-010`.

**What changed in the netlist.** The four P-side predriver output stages
(`XMP_3pma/3pmb/3pea/3peb`, `XMN_*`) now drive inner nodes `IN_3p*`; thick-oxide
transmission gates (`XMTP_*`/`XMTN_*`) connect those to `GPA`/`GPB`/`XPA`/`XPB`.
The `TG` PMOS wells float (`PWM`, `PWE`) through `XMWV_*`/`XMWP_*`
well-switches, and `XMGI_P_*`/`XMGI_N_*` set the PMOS gates. Schematic
`design/predriver/predriver.sch`, netlists regenerated with the pinned
`klt netlist` (0.8.0); item 1 analog re-attested as `r3` and item 10 as `r12` with klt 0.9.1, the version CI uses. The
bench changes: the P-side `ja_pre_*` and `tox_pre_*` measurements now read the
inner nodes (their thin-oxide drains), and `ja_tg_*`, `ja_tgn_*`, `pw_*_max`,
`in_pre_max` were added to Sweeps A/B for the new junctions. The graded limits
are unchanged.

| Field | Value |
|---|---|
| Design netlist sha256 | `1885eec576235f7be805b403ae0d6ff5b3bd8d0aa50ba89a4c579e122c601032` |
| Testbench `tb_unpowered.spice` sha256 | `5a5923efc11569de8a165c0f0ac6abfcad8f0987467ad9a03ab5322916862843` |
| Client | `klt 0.9.3.dev2575+g6bd18bbc8637`, klayout 0.30.12; runner `klt 0.9.0`, ngspice-47 |
| Jobs | `klt-sim-b083aea7542d` (A), `klt-sim-cf86067ad271` (B), `klt-sim-19369663a2ce` (ramp); batch, 10 units each |
| Results | `results/issue-167-f3/{summary,report}-*` |

### Verdicts

| Row | Before (addendum 2026-11-15, #125) | Now | Remaining |
|---|---|---|---|
| P4, Sweep A | fail, ~10 mA per pad at -40 C | pad current 0.1-41 uA over all 10 units; `fs`/125 C (41 uA) **fails**, the other nine are under 20 uA but **six are inconclusive** (nonconvergence) | the three converged 125 C units `tt`,`ff`,`ss` pass (2.3, 18.0, 0.12 uA) |
| P4, Sweep B | fail | **fail at all 10 units**, 100-288 uA per pad | F4, below |
| P4a pad-to-well | fail | still fails at the inconclusive `sf`/`ss` -40 C units (0.37-0.5 V); passes at the four converged 125 C units | threshold lag |
| P4a predriver junctions | fail (0.4-0.97 V) | 0.002-0.36 V; fails only at `sf`/-40 C (inconclusive) and `sf`/-40 C Sweep B | |
| P4b well tracking (`wt_*`) | fail | passes at every converged unit (<= 0.034 V at 125 C); fails at inconclusive `sf`/`ss` -40 C | |
| P4b gate-to-well (`gw_*`) | fail by 0.7-1.5 V | Sweep A: 0.06-0.55 V; fails at `tt`,`sf`,`ss` -40 C and `sf`/125 C (all inconclusive) and passes at `ff`,`fs`,`ss` 125 C | residual threshold deadband |
| P4b thin-oxide, Sweep A | fail 2.400 V | **fail 2.400 V, unchanged** (F5) | |
| P4b thin-oxide, Sweep B | pass | pass (1.6 V) | |
| P4b ramp | pass on excursion | **6 pass, 4 inconclusive** (nonconvergence at `tt`/125 C, `sf`, `ff`, `ss` -40 C); no excursion above 38 uA | |

### Findings after the change

- **F3 (resolved for the pad-current mechanism).** With the gates tracked, the
  top switch is off: the 7.5 mA Sweep A endpoint (`tt`/-40 C, local probe on this
  base) fell to 5.4e-7 A. F2 closed with it, as `DR-008` §4 predicted; no
  current-source well measure was needed. `fs`/125 C leaves 41 uA: **not
  traced** beyond the junction leakage scaling of the 125 C corner.
- **Gate-to-well deadband (new, traced).** Below a pad voltage of about 0.4-0.6 V
  the tracking PMOS (gate on VCCD = 0 V) has `V_sg` under its threshold, so the
  gate sits near 0 V while the well is a threshold above it. Widening
  `XMGTA`/`XMGTB` from 0.5 to 2 to 8 um at `tt`/-40 C moved the error 0.383 to
  0.406 to 0.392 V: width does not help. The pad current there is nA, so the
  switch is off in fact; the miss is against the 0.3 V criterion as written.
  Owed: a different tracking arrangement or a ruling on the criterion (not
  mine to make).
- **F4 (not subsumed after all).** Sweep B pad current is 100-288 uA at every
  unit, the common-mode sense resistors' pad-to-pad path (7.4 kohm at 0.7 V is
  94 uA) on top of residue. The earlier expectation that F3 subsumes it was wrong.
  Owed: a measure for the sense network in the unpowered state.
- **F5 (open).** Not addressed; see `DR-010` §6.
- **F7 (widened, open).** Sweep A nonconvergence ("Dynamic gmin stepping
  failed") now hits 6 of 10 units (`tt`,`sf`,`ss`,`ff`,`fs` at -40 C and `sf`/125
  C) against 3 before, and the ramp 4 of 10. The added floating nodes are a
  candidate cause but **not shown**; the cause is not identified. Whether this is
  a solver limitation (a `klayout-tools` issue) or a circuit one is undecided, so
  no tool issue is filed; owed is the bench-level investigation F7 already asked
  for. Pad currents at inconclusive units are not claimed above except as
  ranges.

### Powered-mode regression check

`sim/driver-dc` re-run, 75 conditions, batch: E1 60/75, E2 window 62/75, E2
regulation band 62/75, E3 75/75, E4 75/75, any-miss 24/75 — identical to the
current record (`sim/driver-dc/results/issue-167-regression/report.json.gz`).
`driver.spice` is unchanged and that bench does not include the predriver, so
this confirms the driver is untouched; it does **not** cover the predriver's
powered behaviour. The only powered check of the new transmission gate is a
single local transient (tt, 27 C, 120 fF per net): rise/fall of about 0.38 /
0.40 ns against 0.29 / 0.26 ns before, and a 1.79 V high. Not a corner grid; the
eye impact is not assessed.

### Layout and evidence not refreshed

`layout/` was not updated. The seven new device groups and two floating wells
are not in the layout, so items 2, 3, 4 and 11 analog evidence predates this
schematic change and must not be cited as covering it.


## Addendum 2026-11-21 — dynamic-gmin diagnosis across the unpowered bench (issue #176, item 4 of #174)

**Diagnosis only.** No design change, no bench change: `request-*.json` and
`tb_*.spice` are byte-identical to the 2026-11-20 addendum's pins
(`tb_unpowered` `5a5923ef…`, `tb_sweep_a` `f6c6e439…`, `tb_sweep_b`
`3dd141d7…`, `tb_ramp` `8f45d4ac…`; design `1885eec5…`), taken at base
`45ebd2d3` (PR #175's branch). `options.fail_on_diagnostic` still lists
`nonconvergence`; no electrical limit moved. New artifacts:
`results/issue-176/` (the batch re-run below) and `repro-gmin/` (minimal
reproducer decks + logs + README).

### Verdict in one paragraph

The `nonconvergence: "Warning: Dynamic gmin stepping failed"` diagnostic on
this bench is a **cold-start operating-point condition on nodes that have no
DC path in the unpowered state except zero-/reverse-biased junctions and
off-state channels**. The isolation change added four such nodes
(`PWM`, `PWE` and their gate ties `GIM`, `GIE` in `predriver`), which widened
the failing units from 3/30 to 12/30; the three Sweep A `-40 C` units that
already failed before isolation do so through the same mechanism on the
pre-existing floating driver wells (`WELL` in `drv_slice`) — F7's cause,
now identified. ngspice-47 never actually failed to solve: in every graded
unit a later rung of its homotopy ladder (true gmin stepping, source
stepping, or the pseudo-transient op) recovered, all sweep rows and all 96 /
96 / 22 measurements were produced, and `fail_on_diagnostic` grades them
`inconclusive` as configured. The fix direction is a DC path on the floating
wells, which is a design change owned by #167 — nothing was landed here.

### Reproduce (same model + request; one corner at a time, local)

| Run | Corner | Isolation `45ebd2d3` | Pre-isolation `e27999f` (= `de214b2` pins) |
|---|---|---|---|
| Sweep A failing | `tt`/-40 C | **inconclusive** (gmin) — reproduced | **inconclusive** (gmin) — reproduced |
| Sweep A failing | `sf`/125 C | **inconclusive** (gmin) — reproduced | converged (fail on limits) |
| Sweep A failing | `ff`/-40 C | **inconclusive** (gmin) — reproduced | converged |
| Sweep A control | `tt`/125 C | converged (fail on limits) | converged |
| Sweep B failing | `tt`/-40 C | **inconclusive** (gmin) — reproduced | converged |
| Sweep B control | `ff`/-40 C | converged | converged |
| Ramp failing | `tt`/125 C | **inconclusive** (gmin) — reproduced | converged |
| Ramp controls | `tt`/-40 C, `sf`/125 C | pass, pass | pass, pass |

Command form (throwaway single-corner request outside the repo, corners
restricted to one entry, everything else identical to the committed file):

```sh
PDK_ROOT=~/.ciel klt sim <one-corner-request.json> --backend local -o <outdir>
```

Every local unit matches its fleet baseline exactly, so the diagnosis below
was made against the same behavior the graded runs see.

### Provenance

| Field | Value |
|---|---|
| Repo base commit | `45ebd2d3db8579d3f9ca1d825d7224bc2f4891d7` (open PR #175 branch) |
| Client | `klt 0.9.3.dev2575+g6bd18bbc8637`; runner `klt 0.9.0` (compatibility `match`) |
| Engine | ngspice-47 both sides; runner banner creation date `2026-11-13 23:19:32 UTC` — the same build as every recorded run of this bench; `engine_build_comparison: match` |
| PDK | sky130A; runner stamp `open_pdks f6eeac7…`, sources-sha256 `4ca10280…`; client pinned `PDK_ROOT=~/.ciel` |
| Batch jobs (re-run) | `klt-sim-3314e0641ede` (A), `klt-sim-279c031eccc7` (B), `klt-sim-ef4cba0e0bd5` (ramp); 10 units each, spot `m7i.4xlarge` |
| Netlist closure | repo pins match the header table (per-report `environment.netlist_closure`) |
| Reproduce (grid) | `PDK_ROOT=~/.ciel klt sim --batch-set sim/unpowered-pad/request-sweep-a.json sim/unpowered-pad/request-sweep-b.json sim/unpowered-pad/request-ramp.json --wait-for-capacity 600 --capacity-retries 2 -o <outdir> --report-out <path>` — exit 4 on each request (aggregate `inconclusive`), envelope exit 4, as at baseline |

### What the diagnostic is, mechanically

Reading the raw engine log of a failing unit (kept in `repro-gmin/`):

```
Note: Starting dynamic gmin stepping
Warning: Dynamic gmin stepping failed
Note: Starting true gmin stepping
Note: True gmin stepping completed      <-- sweep B tt/-40C, ramp tt/125C stop here
Note: Starting source stepping          \
Warning: source stepping failed          |  sweep A cold starts fall this far
Note: Transient op started               |  and recover on the pseudo-transient op
Note: Transient op finished successfully /
```

Every failing unit's warning is emitted at a **cold start**: the first point
of the DC sweep (`VPSRC` = 0 V on A, 0.9 V on B) or `t = 0` of the ramp —
plus, on Sweep A only, a few mid-sweep points where the solver restarts the
operating point from scratch. ngspice's dynamic-gmin homotopy is the first
rung of its DC convergence ladder; the warning says that rung gave up, not
that the solve failed. `fail_on_diagnostic: ["nonconvergence"]` then grades
the unit `inconclusive` — correct evidence policy for a bench that must not
trust an operating point the first-line algorithm could not find.

**[Annotated 2026-11-30 (issue #201): "kept in `repro-gmin/`" was true of
the top rungs only. The three decks committed with this addendum are Sweep B
and their logs stop at `True gmin stepping completed`; the lower rungs quoted
here are Sweep A's, from a single-corner probe that was not committed. They
are now: `repro-gmin/deck-sweepa-tt-m40-full.cir` (Sweep A, `tt`/-40 C, the
96-`.meas` deck as `klt sim` generates it) and its `.log.txt` print the full
ladder four times — dynamic gmin failed, true gmin failed, source stepping
failed, transient op finished — the base row's four failures in the
shunt-probe table below, and its 96 measurements equal the `issue-176`
`tt`/-40 C unit's to the printed digits. One line the quote compresses out:
`Warning: True gmin stepping failed` sits between `Starting true gmin
stepping` and `Starting source stepping`. The quote is kept as written;
this annotation is the correction.]**

### The node cause (floating wells), tested not assumed

In the unpowered state (VCCD = VDDIO = 0 V), `PWM`/`PWE` connect to the
circuit only through the TG PMOS bulks and the well-switch devices
(`XMWV_*`, `XMWP_*`, `XMGI_P_*`, design lines 197–235): every path is an
off-state channel or a zero-/reverse-biased junction, so at a cold start the
nodes' only anchor is the solver's own gmin. Two observations tie the
diagnostic to exactly these nodes:

**Branch jumping.** With the wells printed through the sweep
(`repro-gmin/` form), adjacent points at `VPSRC` 0.30 → 0.31 V (tt/-40 C)
land on different DC solutions: `v(pwm)` 4.57e-2 → 2.27e-3 V,
`v(pwe)` 5.88e-2 → 1.34e-3 V, `v(gim)` 2.20e-2 → 4.47e-4 V — a 20x collapse
in one 10 mV step. The floating-well subcircuit has multiple DC solutions,
and that fold is what the homotopy ladder trips over.

**[Annotated 2026-11-30 (issue #201): these six figures came from an
uncommitted single-corner Sweep A probe — the `repro-gmin/` decks committed
with this addendum are Sweep B (`VPSRC` 0.9–1.6 V) and print no well node, so
nothing committed produced them. They are now reproduced by
`repro-gmin/deck-sweepa-tt-m40-pari.cir` and its `.log.txt`: Sweep A,
`tt`/-40 C, `.meas` set reduced to the single `par('…i(…)…')` line (the
committed minimal trigger), wells printed through the sweep. Its rows at
`VPSRC` 0.30 → 0.31 V read `v(pwm)` 4.575e-2 → 2.268e-3, `v(pwe)`
5.885e-2 → 1.344e-3, `v(gim)` 2.201e-2 → 4.473e-4 V — the figures above to
three digits. Where the fold lands depends on the deck form, not whether it
lands: with the full 96-`.meas` set
(`repro-gmin/deck-sweepa-tt-m40-full.cir`) the sweep is already on the other
solution from 0.07 V, its fold being at 0.06 → 0.07 V (`v(pwm)` 7.59e-3 →
3.84e-4), and by 0.31 V both decks sit on the same solution, within 0.05 %
on all three nodes. In the `pari` log the solver restarts the operating
point from scratch at 0.30 V (dynamic gmin failed, true gmin completed) and
the next point drops solution — a mid-sweep restart as described above,
caught in the act. The multiple-DC-solutions reading is unchanged. The
paragraph above is kept byte-stable; this annotation is the correction.]**

**Shunt probes** (diagnostic only; one probe per run label; inserted in a
throwaway design copy, never the bench):

| Probe (Sweep A `tt`/-40 C unless noted) | dynamic-gmin failures |
|---|---|
| base, full `.meas` set | 4 |
| `R PWM VSSIO 1e9` | 3 |
| `R PWE VSSIO 1e9` | 3 |
| `R PWM… + R PWE… 1e9` | 3 |
| `R GIM… + R GIE… 1e9` | 1 |
| all five (`PWM`,`PWE`,`GIM`,`GIE` + `drv_slice`'s `WELL`) @1e9 | 1 |
| the same five @1e12 | 5 (gmin-scale anchors do not hold) |
| `.options rshunt=1e12` (every node) | 1 |
| **`.options rshunt=1e9` (every node)** | **0** |
| Sweep B `tt`/-40 C with `PWM`+`PWE` @1e9 | **0** (was 1) |
| Ramp `tt`/125 C with `PWM`+`PWE` @1e9 | **0** (was 1) |

A 1 GOhm anchor on the two new floating wells removes the diagnostic
outright on Sweep B and the ramp; on Sweep A it reduces but does not remove
it, because Sweep A's cold start stresses the whole junction-only network
(including the four pre-existing `WELL` nodes and the pad-side inner nodes) —
only anchoring *every* node at 1e9 clears it. `.nodeset v(pwm)=0 …` did
**not** clear it (wrong-branch initial guess; the fold is still there).
Temperature confirms the anchor is junction leakage: on Sweep A `tt` the
diagnostic is present at every temperature from -40 C to +27 C and vanishes
at 125 C, where zero-bias junction conductance rises enough to hold the
nodes — the graded grid only samples -40/125 C, so this reads as a
"-40 C failure". Why `sf`/125 C fails on Sweep A while `tt`/125 C passes is
the same anchor-strength question at a weaker corner; not separately
derived here.

**Isolation changed convergence** — locally, on the same corners: Sweep A
went from 3 failing units (`tt`,`sf`,`ss`/-40 C) to 6 (+ `ff`,`fs`/-40 C, +
`sf`/125 C), Sweep B from 0 to 2, the ramp from 0 to 4. The pre-isolation
failures run through the same mechanism on the pre-existing floating wells;
the *new* failures are the new floating nodes. (Methodological note: the
pre-isolation A/B must use `e27999f`'s own `tb_unpowered.spice` and request
files. Running the isolation *request* against the pre-isolation *design*
aborts with `singular matrix: check node xtb.xpre.pwe` — the measurement
references a node that circuit does not have — which is a mismatch artifact,
not evidence.)

### The deck condition (what tips a marginal cold start)

The graded decks carry ~90 `.meas` lines each, among them
`.meas dc idiff_max MAX par('(i(vamp) - i(vamn)) / 2')`. On Sweep B `tt`/-40 C
this is measurable: with **no** `.meas` lines the cold start converges
directly; with the single `par('…i(…)…')` line above it falls to dynamic
gmin (recovered by true gmin). `par('v(PADP)')` and plain `v(PADP)`/`i(vamp)`
forms do **not** tip it. The three committed decks in `repro-gmin/`
(full / single-`par('i()')` / none) reproduce this triple exactly. The
measurement set is identical across corners, so this condition explains *how*
a marginal circuit manifests, not *which* corners fail — those are set by the
node anchors above. No claim is made about ngspice's internal reason for the
sensitivity; the observable is recorded because it is the difference between
the graded deck and a hand-rolled `.dc`/`.print` probe.

### Why no upstream tool issue

ngspice-47 behaved as designed throughout: the ladder recovered on every
unit, results are plausible and in family with converged neighbours, and the
warning is honest. `klt sim`'s parsing and `fail_on_diagnostic` grading are
likewise correct. The reproducer establishes a circuit condition, not a tool
limitation, so per the friction protocol no `2AMLogic/klayout-tools` issue is
filed for this.

### Before/after status — all 30 units (batch re-run, job ids above)

Aggregates identical to the `issue-167-f3` baseline: Sweep A `inconclusive`
(0 pass / 4 fail / 6 inconclusive), Sweep B `inconclusive` (0/8/2), ramp
`inconclusive` (6 pass / 0 fail / 4 inconclusive). Per-unit:

| Unit | Baseline `issue-167-f3` | This re-run `issue-176` |
|---|---|---|
| Sweep A `tt`,`sf`,`ff`,`ss`,`fs` / -40 C | inconclusive (gmin) | inconclusive (gmin) — unchanged |
| Sweep A `sf`/125 C | inconclusive (gmin) | inconclusive (gmin) — unchanged |
| Sweep A `tt`,`ff`,`ss`,`fs` / 125 C | fail (limits) | fail (limits) — unchanged |
| Sweep B `tt`,`sf` / -40 C | inconclusive (gmin) | inconclusive (gmin) — unchanged |
| Sweep B other 8 units | fail (limits) | fail (limits) — unchanged |
| Ramp `tt`/125 C, `sf`,`ff`,`ss`/-40 C | inconclusive (gmin) | inconclusive (gmin) — unchanged |
| Ramp `tt`,`fs`/-40 C, `sf`,`ff`,`fs`/125 C | pass | pass — unchanged |

**[Annotated 2026-11-30 (issue #201): the pass row above omits `ss`/125 C,
so the table accounts for 29 of the 30 units. That unit is `pass` in both
runs (`ss/novdd/125C` in `results/issue-167-f3/summary-ramp.json` and
`results/issue-176/summary-ramp.json`), so "unchanged" holds for it too and
the aggregate sentence above (6 pass / 0 fail / 4 inconclusive) was already
right. The ramp block complete:

| Unit | Baseline `issue-167-f3` | This re-run `issue-176` |
|---|---|---|
| Ramp `tt`/125 C, `sf`,`ff`,`ss`/-40 C | inconclusive (gmin) | inconclusive (gmin) — unchanged |
| Ramp `tt`,`fs`/-40 C, `sf`,`ff`,`ss`,`fs`/125 C | pass | pass — unchanged |

10 ramp units; the Sweep A and Sweep B rows above were complete. The rows
above are kept byte-stable; this annotation is the correction.]**

**All 12 gmin units remain unresolved**: nothing in this addendum changes
the graded bench, by design. The disposition — a DC path (bleeder or
otherwise) on `PWM`/`PWE`/`GIM`/`GIE` and/or the driver `WELL` nodes, or a
ruling that unpowered cold starts need not solve on the first rung — belongs
to #167 (design) with #174 (P4/P4a/P4b assessment) consuming this evidence.
Per the curated guidance, no bleeder was added and the fail-on-diagnostic
setting was not loosened to turn these units green.

## Addendum 2026-11-21 — P4b gate tracking and N-side stress (issue #178)

Items 2 and 3 of #174, on top of the #167 branch (`45ebd2d3`, PR #175 — not
merged at the time of this run; this addendum's circuit sits on
`f4aa96894ea`, two commits after `45ebd2d3`). Base-branch baseline: the
`issue-167-f3` addendum above.

### What changed in the netlist (relative to `45ebd2d3`)

1. **BOT network** (`XMBTA`/`XMBTB` pfet diodes L=8 W=0.5 pad→BOT,
   `XMBN1`/`XMBN2` nfet diode stack BOT→NBR→VSSIO): BOT is defined, not
   floating, riding 1.03–1.56 V over both sweeps and all corners.
2. **N-gate trackers** `XMGNA`/`XMGNB` (pfet_g5v0d10v5 W=2, gate VCCD,
   source BOT): GNA/GNB/XNA/XNB ride BOT to within millivolts at converged
   solutions, so the N-switch gate-referenced thin-oxide pairs
   (|gate−pad| ≈ 0.84–1.38 V) are inside the 1.98 V ceiling. Their bulk is
   WELL, not BOT: with bulk=BOT the powered state forward-biases the drain
   (VCCD-level) into the tail well and shifts V_OS by 10 mV (46/75 driver-dc
   units failed); the slice WELL is above both terminals in every state.
3. **P-side helpers** `XMGT2A`/`XMGT2B` (pfet W=4, gate VCCD, source pad) in
   parallel with the widened (`W=4`) well-referenced trackers
   `XMGTA`/`XMGTB`: the gate nets charge to the pad, cancelling the threshold
   deadband against the well pull-up `XMWPA` (both are gate-at-VCCD pass
   devices with matched thresholds).
4. **TOP definition** `XMQTA`/`XMQTB` (pfet diodes L=8 W=0.5, pad→TOP, bulk
   WELL): TOP was otherwise floating (0–0.6 V by leakage), which put
   |GPA−TOP| at 2.088 V (sf/125 °C) against the 1.98 V ceiling. With XMQT,
   worst |GPA−TOP| = 1.900 V (ss/125 °C), see limiting bias below. Diode —
   not gate-at-VCCD — on purpose: a pass device here would open a
   pad-to-pad channel through TOP in Sweep B, the mechanism #177 traces on
   the well pull-ups.
5. **Source-switch floating well XMPW** (`XMPWA`/`XMPVA`, the DR-008 §1
   well-switch pair): defining TOP forward-biased XMPS's p+ drain (TOP)
   against the grounded VDDIO well by up to 0.72 V — an ungraded P4a
   junction. XMPS's bulk now rides max(VDDIO, TOP): powered it rests at
   VDDIO exactly as before (driver-dc failset unchanged, below), unpowered
   it tracks TOP to ≤ 3 mV at converged solutions.
6. Predriver N-side output stages behind thick-oxide transmission gates in
   floating wells PWN/PWX, mirroring #167's P-side isolation (from the
   earlier commits of this branch).

Bench: `ja_*_mgna_d`/`mgnb_d` corrected to read the drain junction that
exists since the bulk moved to WELL (gate net vs WELL, not vs BOT);
`ja_*_mqt_d` (XMQT drain junctions) and `JAMPX_T/V/N` observers +
`ja_mpx_t/v/n` (XMPW-referenced junctions) added; `top_*_max/min` added;
per-unit timeout raised to 600 s (Sweep B tt/−40 °C errored on the 240 s
cap; it now completes as a gmin-inconclusive like its peers).

| Field | Value |
|---|---|
| Design netlist sha256 | `d131d45047b239d08f0af2b5dc000e42ca25039aa8cc52965d6c54aab76f4280` |
| Testbench `tb_unpowered.spice` sha256 | `77a0a0e727569ce05d6fcb3d6b7216e510380d6620897c7fcce70f4253a2f90d` |
| Requests sha256[:16] | sweep-a `7cace4b8053b8639`, sweep-b `76e7c43076843fc9`, ramp `29376173700c081a` |
| Client | `klt 0.9.3.dev2575+g6bd18bbc8637`, klayout 0.30.12; runner `klt-sim` fleet, ngspice-47 |
| Jobs | `klt-sim-c05c05a3e845` (A), `klt-sim-ad693c83a944` (B), `klt-sim-6fb375f7810e` (ramp); batch, 10 units each |
| Results | `results/issue-178/{request-sweep-a,request-sweep-b,request-ramp}` |

### Verdicts (10 units each, pass/fail/inconclusive)

| Row | Sweep A | Sweep B | Ramp | Notes |
|---|---|---|---|---|
| P4 pad current | 0/3/7 | 0/5/5 | — | converged misses: ff/125 °C 21.9 µA, fs/125 °C 44 µA (A, the 125 °C leakage recorded untraced since #167); all converged B units 149–301 µA (sense path + residue, #177) |
| P4a junctions | fail only at inconclusive −40 °C units | same | — | converged units pass everywhere incl. the new `ja_mpx_*`, `ja_*_mqt_d` |
| P4b well tracking `wt_*` | pass at converged; partials 0.30–0.37 at inconclusive −40 °C | pass at converged | — | |
| P4b gate-to-well `gw_*` | pass at converged (worst 0.174 graded, 0.24 local sf/125 °C); partials 0.31 at inconclusive −40 °C | pass at converged | — | the 0.38–0.41 V deadband of the issue is gone |
| P4b thin-oxide | `tox_nsub` 2.400 V fails **every** unit (structural, below); all other pairs ≤ 1.90 V at converged units | ≤ 1.90 V at converged | — | |
| P4b ramp | — | — | **7/0/3** | worst converged excursion 21.4 µA ≪ ±1 mA; fs/−40 °C now converges |

Inconclusive units (7 of 10 in A, 5 of 10 in B, 3 of 10 ramp; all −40 °C plus
sf/ss-125 °C in A) are the dynamic-gmin cold starts of #176/#182 — preserved
as diagnostics, not dropped. Their partial-sweep maxima (up to 0.65 V,
`ja_pre_gpa` ss/−40 °C Sweep B) do **not** reproduce at converged solutions
of the same biases: local converged probes of the same deck at ss/sf-−40 °C
give gate-to-well ≤ 0.17 V, `wt` ≤ 0.20 V, `ja_pre` ≤ 0.24 V, `ja_mpx_t`
≤ 0.11 V (worst main-slice spread at 1.6/0.9 V pads). Grading them waits on
#176.

### Limiting bias (worst converged terminal pairs, `diag-p4b-178.spice`)

- **Gate-to-well** (worst 0.169 V): ss/−40 °C, pads 0.50 V — GPA 0.2012 V,
  WELL 0.3700 V, TOP 0.3408 V, BOT 0.0389 V, GNA 0.1233 V; `XMGTA` branch
  current 1.8e-16 A, pad current 5.0e-12 A.
- **Thin-oxide** (worst 1.900 V, the GPA–TOP gate-source pair of `XMSPA`):
  ss/125 °C, pads 2.40 V — GPA 2.399998 V, WELL 2.399997 V, TOP 0.500254 V,
  BOT 1.419795 V, GNA 1.419786 V; `XMQTA` branch current 6.4e-7 A, pad
  current 2.4 µA. Margin to 1.98 V is 80 mV; the pair is bounded by the
  XMQT diode's sub-threshold sag, which grows at cold corners (TOP =
  pad − 1.7 V) where GPA also sags, keeping the difference ≤ 1.69 V.

### Remaining misses and dispositions

- **`tox_nsub_padp`/`tox_nsub_padn` = 2.400 V at every unit**: the pad-to-
  VSSIO magnitude over the thin-oxide N-switch (`XMSNA`/`XMSNB`) drain-bulk
  junction. No tracking arrangement changes it: the drain *is* the pad and
  the bulk *is* the substrate. DR-008's own bench comment classes the
  drain-bulk pairs as "reverse-biased junctions ... reported as the row P4a
  junction measurements" for the P-side; `ja_nsub_pad*` (the forward
  reading) passes at ≈ −2.4 V everywhere. Resolving the reading (junction
  vs oxide) or changing the N-switch flavour (`nfet_g5v0d10v5`, a powered-
  path change owned by #166/DR-002) needs an operator ruling; requested.
- **P4 pad current** misses above: #177 (sense path and residual) and the
  untraced 125 °C junction leakage recorded since #167.
- **−40 °C inconclusive units**: #176/#182.

Nothing here claims #174 items 1, 4, 5, 6, 7 (#177, #176, #179, #180).

### Powered-mode regression check

`sim/driver-dc` G75 (75 conditions, batch, `klt-sim-ae89befc54f3`): the
24 any-miss conditions are the identical set as the `issue-167-regression`
baseline (E1 60/75, E2 window 62/75, E3 75/75, E4 75/75) — the XMQT/XMPW
additions are powered-neutral (XMQT reverse-biased, XMPW resting at VDDIO),
as expected. Results: `sim/driver-dc/results/issue-178-regression/`. Layout
is untouched (#180); items 2/3/4/11 analog evidence predates this change
where it cites layout.

## Addendum 2026-11-25 — `XMPS`'s bulk actually wired to `XMPW` (PR #187 review; issue #178)

**Append-only.** The 2026-11-2x #178 addendum above stays as written. This
section corrects it: its item 5 ("XMPS's bulk now rides max(VDDIO, TOP)") and
its P4a verdict row did **not** describe the netlist it was measured on. In
that netlist `XMPS` was `d g s b = TOP PG VDDIO VDDIO` (`design/driver/driver.spice`,
`design/lvds_tx_analog.spice`); `XMPW` was generated by `XMPWA`/`XMPVA` and used
by nothing else. The schematic's `MPS` bulk pin (`design/driver/drv_slice.sch`,
label `l4`) still read `VDDIO`. Review of PR #187 found this.

### What was wrong in the earlier addendum

- **Item 5 was false for that netlist.** `XMPS`'s bulk stayed on `VDDIO`.
- **`ja_mpx_t/v/n` did not grade `XMPS`.** They read `TOP − XMPW` etc.; the
  pair forces `XMPW = max(VDDIO, TOP)`, so they were ~0 by construction
  whatever `XMPS` was doing. The junction that existed was `TOP − VDDIO`, and
  with `VDDIO` a 0 V source that is `top_main_max`: **0.50–0.73 V (A) and
  0.41–0.63 V (B) at every unit, forward-biased** — an ungraded P4a miss. The
  "converged units pass everywhere incl. the new `ja_mpx_*`" verdict is
  withdrawn for `XMPS`.
- "tracks TOP to ≤ 3 mV at converged solutions" did not hold even for the net
  it described (sweep A `ja_mpx_t` 11.0/11.4/11.7 mV at tt/ff/fs 125 °C).

### Change

`design/driver/drv_slice.sch`: `MPS` bulk label `VDDIO` → `XMPW` (`l4`).
`driver.spice` and `lvds_tx_analog.spice` regenerated with klt 0.9.1 (`klt
netlist --block --backend local`; no `netN` nets); both now read
`XMPS TOP PG VDDIO XMPW`. Bench and requests unchanged: with the bulk on
`XMPW`, `ja_mpx_t` (`TOP − XMPW`, max over the four slices) **is** the
`XMPS` drain-bulk junction and `ja_mpx_v` its source-bulk junction, so they now
grade what their names say. A separate `v(top) − v(VDDIO)` gate was *not*
added: after the fix that difference is no longer a junction (`XMPS`'s bulk is
`XMPW`, not `VDDIO`), and it is the quantity this change moves to a floating
well, so grading it against 0.3 V would grade a non-junction.

| Field | Value |
|---|---|
| Design netlist sha256 | `68c53c0f80b2a1b48eb59d6526e2b721953068c3be7e668068d61cc5ae292eee` |
| Testbench `tb_unpowered.spice` sha256 | `77a0a0e727569ce05d6fcb3d6b7216e510380d6620897c7fcce70f4253a2f90d` (unchanged) |
| Requests sha256[:16] | sweep-a `7cace4b8053b8639`, sweep-b `76e7c43076843fc9`, ramp `29376173700c081a` (unchanged) |
| Client | `klt 0.9.3.dev5517+g9fff520e45e2`; runner `klt-sim` fleet, ngspice-47 binary sha256 `e12148baf532d879…` (**differs** from the `39ca1adb…`/earlier builds recorded above; same creation date) |
| Jobs | `klt-sim-482f711d4cb1` (A), `klt-sim-a4ae57318486` (B), `klt-sim-3fb5d251e14d` (ramp); batch, 10 units each; fleet job state `failed` (graded `inconclusive`, the expected exit), reports complete |
| Results | `results/issue-187/` (gzipped reports + receipts) |

### Result

Verdict counts are unchanged: A 0 pass / 3 fail / 7 inconclusive, B 0/5/5,
ramp 7/0/3. The converged set is the tt/ff/fs 125 °C units in A and the five
125 °C units in B (the previous run's B fs/−40 °C no longer converges; ss/125 °C
now does).

Converged units, **`XMPS` drain-bulk (`ja_mpx_t`, limit 0.3 V)**:

| | tt/125 °C | ff/125 °C | fs/125 °C | sf/125 °C | ss/125 °C |
|---|---|---|---|---|---|
| Sweep A | 0.034 | 0.017 | 0.015 | – | – |
| Sweep B | 0.0001 | 0.0000 | 0.0000 | 0.0065 | 0.0016 |

Against 0.50–0.73 V (A) / 0.41–0.63 V (B) before: the junction is closed at
every converged unit. `ja_mpx_v`/`ja_mpx_n` are ≤ 0 everywhere. Every
graded P4a/P4b measurement at converged units passes except the
`tox_nsub_padp/padn` 2.400 V (A), which the #178 `junction-reading` ruling
(2026-11-23) takes out of P4b, and the P4 current rows below. Inconclusive
−40 °C and sf/ss-125 °C units (dynamic-gmin cold starts, #176/#182) remain
ungradeable; their partial maxima are diagnostics, not verdicts
(`ja_mpx_t` there reaches 0.25–0.39 V in A and sf/ss −40 °C B, at
non-converged solutions).

**P4 pad current moved, which supports the review's hypothesis** that the
forward-biased `XMPS` drain-bulk junction was a pad→`XMQTA`→TOP→VDDIO leakage
path. Sweep A converged units `ipadp_max`: ff/125 °C 21.9 → **15.7 µA (now
inside the 20 µA limit)**, fs/125 °C 44 → **31.1 µA (still a miss)**, tt/125 °C
3.7 µA. Sweep B converged units are still 166–286 µA (sense path + residue,
#177): a miss, unchanged in kind. The residual fs/125 °C Sweep A miss is
therefore not entirely this junction; its source is still untraced (#167).
Ramp: 7 pass / 3 inconclusive, as before; converged `ipadp_max` ≈ 11 µA.

Housekeeping: item 10 evidence revisions r18 (landed on `main` from another
PR) and r19/r20 (this branch, before the `main` merge) were numbered
independently. This branch's committed item 10 envelope is **r21**, attested
after merging `main`; r18-r20 and earlier stay in
`verification/signoff/evidence/` as history.

## Addendum 2026-11-26 — P4b grading and limiting bias on the wired circuit (#178, PR #187)

The operator assigned gate-referenced and drain–source pairs to P4b and
signed junction forward bias to P4a. Both DC requests now retain the four
`tox_*_db` and two `tox_nsub_pad*` magnitudes as diagnostics. The 1.98 V
gate/channel limits, 0.3 V signed junction limits and ±20 µA pad-current
limits still apply. [Operator ruling](https://github.com/2AMLogic/sky130-lvds-tx/issues/178#issuecomment-7110164522)

### Sweep evidence

The DUT is the netlist from `272f5ab`, reviewed at `9b498a5` (SHA-256
`68c53c0f80b2a1b48eb59d6526e2b721953068c3be7e668068d61cc5ae292eee`).
The sweep request SHA-256 prefixes are `e6234c825af45fc0` (A) and
`0e925608568e9d42` (B). The shared bench and ramp request retain their
November 25 hashes. The revised requests were run with klt 0.9.1,
ngspice 47 and sky130A open_pdks `f6eeac7dad085ffcc829ccfd721f7b4ce39edcf7`.
The local ngspice executable has the same SHA-256 as the November 25 fleet
binary (`e12148baf532d879…`). The reports hash the host's launcher script
(`ac0358a190b4e734…`). The batch provisioner was unavailable on this host.
The following commands reproduce the local runs from this directory.

```sh
for sweep in a b; do
  klt sim "request-sweep-$sweep.json" --backend local-parallel --max-workers 5 \
    --pdk-root "${PDK_ROOT:-$HOME/.ciel}" --report-out "report-sweep-$sweep.json.gz"
done
```

Each local corner verdict matches the result of applying the ruling to the
archived November 25 measurements. All ten units in each report retain their
readings and convergence diagnostics. [Sweep A report](results/issue-187-junction-reading/report-sweep-a.json.gz) · [Sweep B report](results/issue-187-junction-reading/report-sweep-b.json.gz)

| Sweep | Pass | Fail | Inconclusive |
|---|---|---|---|
| A, pads together | 2 (tt, ff at 125 °C) | 1 (fs at 125 °C) | 7 (all five at −40 °C, plus sf and ss at 125 °C) |
| B, differential | 0 | 5 (all five at 125 °C) | 5 (all five at −40 °C) |

All eight converged units meet P4a and P4b. Sweep A still measures
31.09 µA into each pad at fs/125 °C against the P4 limit of 20 µA. Sweep B
still exceeds ±20 µA on both pads at each converged unit (positive peaks
166.2–286.1 µA). The inconclusive units all reported nonconvergence. The
November 25 ramp report on this circuit remains the evidence for the ramp,
with 7 passes and 3 inconclusive units (tt, sf and ss at −40 °C).
[Ramp report](results/issue-187/report-ramp.json.gz)

### Limiting bias across the converged DC units

The largest gate-to-well error and the largest graded thin-oxide voltage
both occur in Sweep A at tt/125 °C on the main slice. The probe uses the
graded 0.01 V sweep step and saves device drain currents at each DC point.
The two pads are driven together. The A and B switches on the main slice
give equal maxima to report precision. Voltages below are in V.

| Main-slice pair | PADP = PADN | GPA | WELL | TOP | BOT | GNA | Pair magnitude | Tracking branch current | Pad current |
|---|---:|---:|---:|---:|---:|---:|---:|---|---:|
| XMSPA gate–well (GPA–WELL) | 0.22 | 0.037839 | 0.212062 | 0.219980 | 0.005546 | 0.000048 | 0.174223 | XMGTA 91.5 pA, XMGT2A 111.9 pA | 2.756 nA |
| XMSPA drain–source (PADP–TOP) | 2.40 | 2.399996 | 2.399996 | 0.751175 | 1.336929 | 1.336910 | 1.64883 | XMQTA 0.5332 µA | 3.722 µA |

At 2.40 V the gate–source pair GPA–TOP reaches 1.64882 V. The channel
pair is larger by about 4 µV, leaving 0.331 V to the 1.98 V limit.
The gate-to-well margin at 0.22 V is 0.126 V. The probe invocation uses
`PDK_ROOT` and sets `wnflag=1` before ngspice reads the models.
[Diagnostic deck](diag-p4b-178.spice)

For comparison with the November 21 entry, selecting the `ss` model
section at 125 °C with both pads at 2.40 V gives GPA 2.399998 V,
WELL 2.399997 V, TOP 0.723687 V, BOT 1.419795 V and GNA 1.419785 V.
GPA–TOP is 1.676311 V and XMQTA carries 0.4177 µA. The ss/125 °C
Sweep A grid unit emitted a nonconvergence diagnostic, so this point
provides a comparison with the old revision and is excluded from the
converged-unit maxima above.

## Addendum 2026-11-30 — `gt2_*` retired as a duplicate of `gw_*_a` (issue #204)

**Append-only; no run.** The `gt2_*` keys in `results/issue-178/` duplicate
`gw_*_a` and are retired: `gt2_main_a`/`gt2_e0_a`/`gt2_e1a_a`/`gt2_e1b_a` are
removed from both DC requests, and the committed results are left as they are.
The two sets were one measurement under two names: `par()` expressions
byte-identical, the same node pair (`gt2_*` read `XMGT2A`'s drain-to-bulk, `GPA`
and `WELL` — `XPA` and `WELL` on the emphasis slices — which are `XMSPA`'s gate and bulk, the nodes `gw_*_a` read), and all 40 (`gt2_*`, `gw_*_a`) pairs
per sweep bit-identical in every committed run — the #178 summaries and the
`issue-187/` and `issue-187-junction-reading/` reports. `XMGT2A`/`XMGT2B` are
`pfet_g5v0d10v5`, so P4b's thin-oxide gate does not reach them, and nothing
P4b grades moved: the `gw_*` cards, their 0.3 V limits and `spec_row` are
unchanged. Each request goes from 88 to 84 `par()` cards against ngspice's
99-per-file cap (headroom 11 → 15).

| Field | Value |
|---|---|
| Requests sha256[:16] | sweep-a `ebea37d81455f6bc`, sweep-b `ad84aea8a70477ed`, ramp `29376173700c081a` (unchanged) |
| Requests last run | sweep-a `e6234c825af45fc0`, sweep-b `0e925608568e9d42` — the current requests plus exactly these four cards; evidence `results/issue-187-junction-reading/` |
| Validation | `klt sim --dry-run` on both trimmed requests (klt 0.9.3.dev6168): `status: valid`, 10 units each, `warnings: []` |

The trimmed digests are re-bound by the next grid re-run, which the #202
netlist change requires; this change does not launch one of its own. Until
then the `gw_*_a` verdicts above carry unchanged.

## Addendum 2026-11-30 — six `drv_slice` diffusion annotations rescaled to their `W` (issue #202)

**Append-only.** Everything above stays as written. This section records the
re-run of the three graded grids on the netlist after issue #202's
correction. It changes no verdict, no limit and no `spec/` text.

### What changed in the netlist (relative to `1ca8d7e`)

`design/driver/drv_slice.sch`: six instances whose SPICE geometry
annotations had been left at an earlier width when #187 widened them. xschem
stores `ad`/`as`/`pd`/`ps`/`nrd`/`nrs` as instance literals, so they did not
follow `W`. They now carry the scaling every other `nf=1` device in the
driver and predriver netlists follows (`ad = as = 0.29·W`,
`pd = ps = 2·W + 0.58`, `nrd = nrs = 0.29/W`):

| Instance(s) | `W` | Was | Now |
|---|---|---|---|
| `MGTA`, `MGTB`, `MGT2A`, `MGT2B` | 4 | `ad=as=0.145 pd=ps=1.58 nrd=nrs=0.58` (the `W=0.5` set) or `0.58`/`4.58`/`0.145` (the `W=2` set) | `ad=as=1.16 pd=ps=8.58 nrd=nrs=0.0725` |
| `MGNA`, `MGNB` | 2 | `ad=as=0.145 pd=ps=1.58 nrd=nrs=0.58` (the `W=0.5` set) | `ad=as=0.58 pd=ps=4.58 nrd=nrs=0.145` |

No `W`, `L`, `nf`, `mult`, connectivity or model name moved. The annotation
sweep from the issue (every `nf=1` instance in `driver.spice`,
`lvds_tx_analog.spice` and `predriver.spice` against the formulas; relative
error > 1e-3 is a real mismatch, four-significant-figure rounding is not)
reports **12 real mismatches before, 0 after**; the 11 tolerated roundings
(`XMNS`, `XMN_3*`, `XMESD`) are the same before and after. `driver.spice`
and `lvds_tx_analog.spice` were regenerated with the pinned klt 0.9.1
(`klt netlist --block --backend local`, `PDK=sky130A`, no `netN` nets); the
other three netlists still `--check` `match`. Item 1 analog is re-attested
as `r6` and item 10 as `r23` (the CI workflow's `--check` target moved to
r6); the verdict of record was re-rendered with no verdict change.

### Provenance

| Field | Value |
|---|---|
| Repo base commit | `1ca8d7e` (merge of #187) plus the `drv_slice.sch` edit above; design sources bound by `verification/signoff/evidence/item-1-analog-design-sources-r6.json` |
| Design netlist sha256 | `4acd14d642313a0e54a986801f776abf8617e2f8f8707a85ede738d54aa60c4f` (`design/lvds_tx_analog.spice`; previous record `68c53c0f…`) |
| `design/driver/driver.spice` sha256 | `74661ac9a742a5d28620ee9c9f00796a91e5f7d34d88bbc3a6fd9a4620ce7ec2` |
| `design/driver/drv_slice.sch` sha256 | `c01ce0ee3389a835c2cb0e97e116a20d64a86d650881583c011c6da4b1f47243` |
| Testbench sha256s | unchanged: `tb_unpowered.spice` `77a0a0e7…`, `tb_sweep_a.spice` `f6c6e439…`, `tb_sweep_b.spice` `3dd141d7…`, `tb_ramp.spice` `8f45d4ac…` |
| Requests sha256[:16] | unchanged: sweep-a `e6234c825af45fc0`, sweep-b `0e925608568e9d42`, ramp `29376173700c081a` |
| PDK / models | sky130A open_pdks `f6eeac7dad085ffcc829ccfd721f7b4ce39edcf7`; `sky130.lib.spice` `17c208a6…e075f64`; 319 staged model inputs |
| Client | Sweep B submitted and collected by `klt 0.9.1` (the repo's attest pin); Sweep A and the ramp submitted and collected by `klt 0.9.3.dev6167+g368d3dedaf37` (the dispatch host's client). All three committed reports were collected by re-attaching to the finished jobs with the submitting client's own version, so each report's client fields name its submitter; the submission timestamps are in the per-request `batch-receipt.json`. See tool notes. |
| Engine | ngspice-47 on the batch fleet, `c7i.4xlarge` spot, binary sha256 `e12148baf532d879…` — the same build as the November 25 and November 26 runs; runner klt 0.9.0, `runner_compatibility: match` |
| Jobs | `klt-sim-b7aefbcbb16f` (Sweep A), `klt-sim-e648b74a6dc1` (Sweep B), `klt-sim-0a44e2cde446` (ramp); batch, 10 units each; fleet job state `failed` (the verdict exit code, not a crash); reports complete |
| Completeness | every unit returned a value for every declared measurement; `node_voltage_bounds` (±3.63 V) never tripped |
| Results | `results/issue-202/` — `report-{sweep-a,sweep-b,ramp}.json.gz` (collected by re-attach), per-request `batch-receipt.json`, `envelope-sweep-a-ramp.json.gz` (the resubmission's aggregate envelope; `status: error` only because both requests exited 4), `set-manifest.json` (Sweep A + ramp) and `set-manifest-initial.json` (the first submission) |

Each report's `environment.netlist_closure` binds the DUT to
`design/lvds_tx_analog.spice` `4acd14d6…`, the digest in the r6 envelope.

### Single-corner local probe (host rule; run before the grid)

Sweep A at `tt`/125 °C with `--backend local` (one corner; a throwaway
request outside the repo). The unit grades `pass` and reproduces the "all
six corrected" column of issue #202 to every printed digit:
`gw_main_a` 0.173662, `wt_main` 0.0121478, `tox_main_ox` 1.64882,
`tox_main_ds` 1.64883, `ja_mpx_t` 0.0343177, `ipadp_max` 3.72246 µA.

### Verdicts (10 units each; previous record → this run)

| Sweep | Pass | Fail | Inconclusive | Aggregate |
|---|---|---|---|---|
| A, pads together (November 26 → now) | 2 → **3** | 1 → 1 | 7 → **6** | `inconclusive` (unchanged) |
| B, differential (November 26 → now) | 0 → 0 | 5 → 5 | 5 → 5 | `fail` on every converged unit; report status `inconclusive` (unchanged) |
| ramp (November 25 → now) | 7 → **8** | 0 → 0 | 3 → **2** | `inconclusive` (unchanged) |

Per-corner status is identical at 28 of 30 units. The two that moved are
dynamic-gmin cold starts that **converged this time** (`ss`/125 °C in
Sweep A and `ss`/−40 °C in the ramp), both in the direction of convergence
and both passing every graded row; the record above already documents
these corners flipping between runs (#176, #182). All five −40 °C Sweep A
and Sweep B units and `sf`/125 °C in Sweep A still emit
`nonconvergence: "Warning: Dynamic gmin stepping failed"` and are graded
`inconclusive`; the ramp's `tt` and `sf` at −40 °C emit `singular_matrix`
(`xtb.xdrv.vcms`, `xtb.xdrv.xrs1.ra`) plus the gmin warning and are graded
`inconclusive`.

- **Row P4 — FAIL, unchanged.** Sweep A's only graded miss at a converged
  unit is still `fs`/125 °C: `ipadp_max` **31.09 µA** per pad against 20 µA
  (November 26: 31.09 µA). `ff`/125 °C is 15.66 µA (15.66) and `tt`/125 °C
  3.722 µA (3.722); the newly converged `ss`/125 °C reads 1.485 µA. Sweep
  B fails `ipadp_*` at all five converged units, positive peaks
  **166.21–286.10 µA** (November 26: 166.21–286.09 µA).
- **Rows P4a / P4b — pass at every converged unit, unchanged.** The
  eight previously converged DC units plus `ss`/125 °C Sweep A all pass
  every graded `ja_*`, `gw_*`, `wt_*` and `tox_*` row.
- **Ramp — passes on the excursion reading at every converged unit,
  unchanged.** Converged `ipadp_max` 0.004–20.9 µA; no graded fail.

### Converged-unit values, November 26 → this run (Sweep A)

| Measurement | `tt`/125 °C | `ff`/125 °C | `fs`/125 °C | Limit |
|---|---|---|---|---|
| `gw_main_a` | 0.174223 → **0.173662** | 0.130847 → 0.130589 | 0.0756813 → 0.0753834 | 0.3 V |
| `wt_main` | 0.0120437 → 0.0121478 | 0.0132882 → 0.0133324 | 0.00998734 → 0.0100559 | 0.3 V |
| `tox_main_ox` | 1.64882 → 1.64882 | 1.59111 → 1.59111 | 1.56225 → 1.56226 | 1.98 V |
| `tox_main_ds` | 1.64883 → 1.64883 | 1.59112 → 1.59112 | 1.55488 → 1.55488 | 1.98 V |
| `ja_mpx_t` | 0.0343176 → 0.0343177 | 0.0173345 → 0.0173345 | 0.0146307 → 0.0146307 | 0.3 V |
| `ipadp_max` | 3.72245 → 3.72246 µA | 15.6602 → 15.6602 µA | 31.0905 → 31.0905 µA | 20 µA |

The largest move is the one the issue predicted from the same corner:
−0.56 mV on `gw_main_a`, against a 126 mV margin. The quantities the DC
bench grades on the pad side (`ipadp_max`, `tox_*`, `ja_mpx_t`) are
unchanged to their printed digits, as expected — the annotations set
junction capacitance, which a DC operating point does not exercise. The
correction matters for the powered transient work, where the
`GPA`/`GPB`/`GNA`/`GNB` junction capacitance now enters at its true 2–8×
larger value.

### Tool notes

- **Fleet capacity.** The first `--batch-set` submission ran Sweep B, but
  Sweep A's and the ramp's jobs were never started (`job.json` without a
  `status.json`: "no instance has booted for it… its launch was probably
  refused", with the fleet at 0 free vCPUs), and the client was torn down
  during its `--capacity-retries` resubmission. `--attach` cannot recover a
  never-started job — it waits on a `status.json` that never appears — so
  Sweep A and the ramp were resubmitted unchanged (`--wait-for-capacity 600
  --capacity-retries 4`); both then ran in 136 s and 55 s. The never-started
  ids `klt-sim-5b6d4be25c72` and `klt-sim-7a85086d37a8` are recorded in
  `set-manifest-initial.json`; the fleet has no cancel
  (klayout-tools#4351, #8359), so if either ever boots it is an orphan
  with no collector.
- **`--attach` after `--batch-set` refuses the original request file.** The
  receipt a `--batch-set` writes records the sha256 of the *materialized*
  request, so `--attach` with the committed file fails the identity check
  ("not the request this job was submitted from… pass the original request
  file") whenever `-o` points at the set's output directory (observed with
  klt 0.9.1; upstream klayout-tools#7088). Pointing `-o`
  at an empty directory sidesteps the check; that is how all three
  committed reports were collected.
- **`batch_ngspice_init_unverified`.** The 0.9.3.dev client reports that the
  worker does not confirm `options.ngspice_init` (`set wnflag=1`) was
  applied; the 0.9.1 client does not perform the check. The setting is in
  force: with a wrong `wnflag` this deck aborts in BSIM parameter checking
  (finding F6), and every converged-unit value above reproduces the
  November 26 local run, which applied it, to its digits.
- **`engine_build_comparison`** on the 0.9.3.dev reports reads
  `status: match, digest: mismatch`: the dispatch host's client ngspice has
  the runner's version banner but not its binary digest. Only the runner
  binary simulated anything, and it is the `e12148ba…` build of the
  November records.
- Reproduce: `PDK_ROOT=~/.ciel PDK=sky130A klt sim --batch-set
  sim/unpowered-pad/request-sweep-a.json sim/unpowered-pad/request-sweep-b.json
  sim/unpowered-pad/request-ramp.json --wait-for-capacity 600 --capacity-retries 4
  -o <outdir> --report-out <path>`; exit 4 (`inconclusive`) is the expected
  envelope code.

## Addendum 2026-12-01 — correction: the November 30 addendum's item-10 envelope is `r24`, not `r23` (issue #215)

**Append-only.** Everything above stays as written, including the sentence
being corrected. This section changes no verdict, no measurement, no digest
and no `spec/` text; it re-points one stale prose pointer, so an auditor
following this record checks the envelope the tree actually binds.

### What is superseded

The November 30 addendum (issue #202), under "What changed in the netlist",
says "Item 1 analog is re-attested as `r6` and item 10 as `r23` (the CI
workflow's `--check` target moved to r6)". Two things in that sentence are
corrected here:

- **Item 10's envelope of record is `r24`, not `r23`.** The binding of record
  is `verification/signoff/evidence/item-10-repo-hygiene-r24.json`, named by
  both `manifests/sky130-lvds-tx.json` (`evidence["10"].file`) and the
  item-10 `--check` line of `.github/workflows/signoff.yml`, and it is what
  CI re-attests against. Re-derived at this addendum's base commit `462ee76`
  (merge of #213): `klt signoff --attest 10 --inventory
  verification/signoff/item-10-inventory.json --check
  verification/signoff/evidence/item-10-repo-hygiene-r24.json` reports
  `status: match`, `fresh_status: pass`. The same command against `r23`
  reports `status: drifted`, on `attestation.checks.0.content_hash` for
  `.github/workflows/signoff.yml` (committed `e84a9a48…`, fresh
  `1aac8a1b…`), so the `r23` pointer resolves to a file, but to a
  superseded envelope.
- **The parenthetical covered item 1 only.** "The CI workflow's `--check`
  target moved to r6" is true of item 1 analog and says nothing about item
  10; the item-10 `--check` target moved as well, from `r22` to `r24`.

### Why the pointer went stale

`r23` was the fresh item-10 envelope when the sentence was written
(`fb3d3ca`): the manifest already named it, while the workflow's `--check`
line still named `r22`. The item-10 inventory
(`verification/signoff/item-10-inventory.json`) covers
`.github/workflows/signoff.yml` itself, so each edit of that file invalidates
the envelope that names it, and it was edited twice more before #213 merged.
`26f7556` pointed the workflow's `--check` at `r23` to match the manifest,
which invalidated `r23`; `ce6116c` then re-attested item 10 as `r24` and
bound both the manifest and the workflow to it. The sentence was not re-read
after the second re-attestation.

### What this does not change

Item 1 analog is still `r6`
(`verification/signoff/evidence/item-1-analog-design-sources-r6.json`), as
the November 30 addendum says. The DUT closure, the verdicts and every digest
in that addendum were re-derived against the committed reports and are
unaffected: none of them names the item-10 envelope. No re-attestation and
no grid re-run was needed for this correction, because
`sim/unpowered-pad/RECORD.md` is in no signoff inventory (item 10 inventories
`README.md`, `LICENSE`, `spec/README.md`, `.github/workflows/signoff.yml` and
`verification/signoff/check-verdict-record.sh`), so this edit leaves the
`r24` envelope and the verdict of record fresh: `pnpm check:signoff` under
the pinned klt 0.9.1 reports "Committed signoff record is fresh."

## Addendum 2026-12-07 — the slice terminal-pair reductions shared as `.func` (issue #271)

**Append-only.** Everything above stays as written. This section records a
behaviour-preserving change to the shared bench core,
`sim/unpowered-pad/tb_unpowered.spice`, and the baseline-versus-candidate
grid comparison that adopted it. It changes no verdict, no limit, no
request and no `spec/` text.

### What changed in the bench (relative to `b94fc60`)

The four driver slices' twelve observer sources spelled out three
reductions four times each: the gate-referenced oxide pairs
(`TOX_<slice>_OX`, twelve pairs), the drain-source channel pairs
(`TOX_<slice>_DS`, four) and the bulk-referenced magnitudes used for
diagnostics (`TOX_<slice>_DB`, four). That was 80 `abs()` pair terms and
160 node references in nested `max()` expressions, and a change to which
terminal pairs a reduction covered meant four edits. Each reduction is now
one `.func` — `tox_ox`, `tox_ds`, `tox_db` — defined once under the
per-slice device list, with 20 `abs()` pair terms; each slice's B source
calls it with its own nets, the four switch gates first (GPA/GPB/GNA/GNB
on `xsl_main`, XPA/XPB/XNA/XNB on the three emphasis slices) and then the
slice's local TOP, BOT and WELL. The twelve observer nodes keep their
names, the three request files are byte-unchanged (each DC request still
carries all 12 slice cards: the eight `tox_<slice>_{ox,ds}` grades at
1.98 V under `spec_row` P4b and the four ungraded `tox_<slice>_db`
readings), and `tb_ramp.spice` includes the same core and grades its own
22 measurements.

**Form of the arguments (measured, ngspice-47).** The calls pass voltages,
`v(...)` at each call site, and the bodies use the bare parameter names.
The alternative — passing node names and writing `v(<parameter>)` in the
body — does not work in ngspice: `v(top)` in a `.func` body is bound to a
literal node named `top` instead of the substituted argument. On a
PDK-free probe deck that added stray `top`/`bot`/`well` nodes, left the
operating point singular, and, with the stray nodes anchored, read them
(a 1.8 V reduction came back 2.0 V). The deck's comment says so, so the
`v()` calls are not "simplified" into the bodies later.

### Provenance

| Field | Value |
|---|---|
| Repo base commit | `b94fc60` (merge of #263). Baseline: that tree unmodified, a `git archive` scratch copy. Candidate: that tree plus the `tb_unpowered.spice` edit above. Main then moved to `d3d15ff` (#267, #268) and was merged in before the PR; neither touches the bench, the requests or the DUT, whose digests below are unchanged |
| Design netlist sha256 | `4acd14d642313a0e54a986801f776abf8617e2f8f8707a85ede738d54aa60c4f` (`design/lvds_tx_analog.spice`; unchanged from the November 30 record) |
| `tb_unpowered.spice` sha256 | candidate `80edfed141424de8ce5dde1538191ccbffe599a8a432d407c22d5feb991d0974`; baseline `77a0a0e7…` (the previous record's). It is the only file of the include closure that differs |
| Other testbench sha256s | unchanged: `tb_sweep_a.spice` `f6c6e439…`, `tb_sweep_b.spice` `3dd141d7…`, `tb_ramp.spice` `8f45d4ac…` |
| Requests sha256[:16] | sweep-a `ebea37d81455f6bc`, sweep-b `ad84aea8a70477ed`, ramp `29376173700c081a` — the trimmed requests of the #204 addendum, run on the grid here for the first time (the November 30 run predated the trim) |
| PDK / models | sky130A open_pdks `f6eeac7dad085ffcc829ccfd721f7b4ce39edcf7`; `sky130.lib.spice` `17c208a6…e075f64`; 319 staged model inputs (`models_staged: true`) |
| Client | both sets submitted and collected by `klt 0.9.1` (PyPI, the repo's attest pin, run as `uvx --from "klayout-tools==0.9.1" klt …`; klayout module 0.30.14). See tool notes |
| Engine | ngspice-47 on the batch fleet, binary sha256 `39ca1adb826660324c3626f72bd946ec40704f0f3fc8e243c623f76e24b3eee2` on all six jobs — the same digest as this host's `~/.local/bin/ngspice`. The November 30 record's Sweep A and ramp ran `e12148ba…`, its Sweep B this `39ca1adb…`. Runner klt 0.9.0, `runner_compatibility: match`, `engine_build_comparison: match` |
| Jobs | candidate `klt-sim-23beffc9229e` (Sweep A, 145 s), `klt-sim-47a42a16de21` (Sweep B, 234 s), `klt-sim-fea52860a54a` (ramp, 37 s); baseline `klt-sim-0b383ffaae99` (145 s), `klt-sim-bb81c98ceba2` (231 s), `klt-sim-92f03ff42e75` (43 s). Two `--batch-set` invocations run concurrently, submitted 2026-12-07 06:14–06:24 UTC; batch, 10 units each; fleet job state `failed` (the verdict exit code, not a crash). The candidate jobs ran on `c7i.4xlarge`, the baseline's Sweep A and ramp on `m7i.4xlarge` and its Sweep B on `c7i.4xlarge` |
| Completeness | every unit of both sets returned a value for every declared measurement (3140 of 3140 per set); `node_voltage_bounds` (±3.63 V) never tripped |
| Results | `results/issue-271/` — candidate `report-{sweep-a,sweep-b,ramp}.json.gz`, per-request `batch-receipt.json`, `set-manifest.json` and `envelope.json.gz` (the aggregate envelope); `results/issue-271/baseline/` the same six files for the baseline |

### Local equivalence checks (host rule; run before the grid)

- **Expanded deck.** `listing e` on the Sweep A bench of each tree: the 12
  slice observers are the only top-level B sources whose expanded text
  differs, and they differ only by the parentheses ngspice puts around each
  substituted argument — with whitespace and parentheses dropped, all 12
  strings are identical to the baseline's, and the two decks reference the
  same set of `v()` node names.
- **Operating point.** `tb_sweep_a.spice` at `tt`/125 °C on this host's
  ngspice-47 (`39ca1adb…`): both decks expose the same 966 node and
  branch vectors in the same order — no stray nodes — and all 966 values
  are bit-identical.
- **Single-corner probe.** Sweep A at `fs`/125 °C with `--backend local`
  (klt 0.9.1; a throwaway request outside the repo): all 146 measurement
  names and statuses equal the November 30 unit; 90 of 146 values are
  bit-equal to it and the rest differ by at most 3.8e-10 V (on 3.6 µV
  junction readings) and 1.4e-14 A, which is the cross-build noise between
  this host and that unit's `e12148ba…` fleet binary. The 12 slice
  observers are bit-equal: `tox_main_ox` 1.56226, `tox_main_ds` 1.55488,
  `tox_e0_ox` 1.56573, `tox_e0_ds` 1.53772.

### Baseline versus candidate (the comparison that adopted the change)

Both sets re-read from the committed evidence (`results/issue-271/` and
its `baseline/`), engine binary equal on every pair:

| Request | Measurement names | Units | Unit verdicts | Diagnostic codes | Values |
|---|---|---|---|---|---|
| Sweep A | 146 = 146, same order | 10 | 10 of 10 identical | 10 of 10 identical | 1460 of 1460 bit-identical |
| Sweep B | 146 = 146, same order | 10 | 10 of 10 identical | 10 of 10 identical | 1460 of 1460 bit-identical |
| ramp | 22 = 22, same order | 10 | 10 of 10 identical | 10 of 10 identical | 220 of 220 bit-identical |

No measurement's own status differs (0 of 3140) and no grid rollup status
differs. "Within simulator precision" was not needed as a tolerance: on the
same fleet binary every value is bit-identical, including at the
inconclusive units, whose cold starts emitted the same
`nonconvergence` (and, on the ramp, `singular_matrix`) codes and returned
the same numbers on both sides. The comparison was made before the change
was adopted and subsumes the issue's own single-corner spot checks.

### Verdicts (10 units each; previous record → this run)

| Sweep | Pass | Fail | Inconclusive | Aggregate |
|---|---|---|---|---|
| A, pads together (November 30 → now) | 3 → **2** | 1 → 1 | 6 → **7** | `inconclusive` (unchanged) |
| B, differential (November 30 → now) | 0 → 0 | 5 → **4** | 5 → **6** | `fail` on every converged unit; report status `inconclusive` (unchanged) |
| ramp (November 30 → now) | 8 → 8 | 0 → 0 | 2 → 2 | `inconclusive` (unchanged) |

Per-corner status is identical at 28 of 30 units. The two that moved are
`ss`/125 °C in Sweep A (pass → inconclusive) and in Sweep B (fail →
inconclusive): dynamic-gmin cold starts that converged on November 30 and
did not this time, the corners the record already documents flipping
between runs (#176, #182, #202). The baseline moved identically, so the
drift is between runs, not between decks. All five −40 °C Sweep A and
Sweep B units and `sf`/125 °C in Sweep A still emit `nonconvergence:
"Warning: Dynamic gmin stepping failed"`; the ramp's `tt` and `sf` at
−40 °C emit `singular_matrix` plus the gmin warning.

- **Row P4 — FAIL, unchanged.** Sweep A's only graded miss at a converged
  unit is still `fs`/125 °C: `ipadp_max` **31.09 µA** per pad against
  20 µA (November 30: 31.09 µA). `ff`/125 °C is 15.66 µA (15.66) and
  `tt`/125 °C 3.722 µA (3.722). Sweep B fails `ipadp_*` at all four
  converged units, positive peaks **166.21–286.10 µA** (November 30: the
  same peaks over five converged units, read from `results/issue-202/`;
  that addendum prints the upper one as 286.09 µA, its report reads
  286.102 µA).
- **Rows P4a / P4b — pass at every converged unit, unchanged.** Every
  graded `ja_*`, `gw_*`, `wt_*` and `tox_*` row passes at the three
  converged Sweep A units and the four converged Sweep B units.
- **Ramp — passes on the graded reading at every converged unit,
  unchanged.** Converged `ipadp_max` 0.004–20.9 µA; no graded fail.

Converged-unit values, November 30 → this run (Sweep A), identical to
every printed digit:

| Measurement | `tt`/125 °C | `ff`/125 °C | `fs`/125 °C | Limit |
|---|---|---|---|---|
| `gw_main_a` | 0.173662 → **0.173662** | 0.130589 → 0.130589 | 0.0753834 → 0.0753834 | 0.3 V |
| `wt_main` | 0.0121478 → **0.0121478** | 0.0133324 → 0.0133323 | 0.0100559 → 0.0100559 | 0.3 V |
| `tox_main_ox` | 1.64882 → **1.64882** | 1.59111 → 1.59111 | 1.56226 → 1.56226 | 1.98 V |
| `tox_main_ds` | 1.64883 → **1.64883** | 1.59112 → 1.59112 | 1.55488 → 1.55488 | 1.98 V |
| `tox_main_db` | 1.64882 → **1.64882** | 1.59111 → 1.59111 | 1.56226 → 1.56226 | (reported) |
| `ja_mpx_t` | 0.0343177 → **0.0343177** | 0.0173345 → 0.0173345 | 0.0146307 → 0.0146307 | 0.3 V |
| `ipadp_max` | 3.72246 → **3.72246 µA** | 15.6602 → 15.6602 µA | 31.0905 → 31.0905 µA | 20 µA |

The one last-digit move is `wt_main` at `ff`/125 °C, −1e-7 V between the
`e12148ba…` and `39ca1adb…` engine builds; every quantity the slice
observers feed is unchanged.

### Tool notes

- **Client version.** The dispatch host's `klt` is 0.10.1.dev805; its dry
  run warns that the fleet runner's version cannot be read from the
  published image pointer, and `docs/environment.md` records that the
  fleet runner (klt 0.9.0) refuses 0.10.x clients
  (klayout-tools#4211, 2am#9238). Both sets were therefore submitted from
  `klt 0.9.1` through `uvx --from "klayout-tools==0.9.1"`, the host rule's
  throwaway environment; no host tool was changed. The 0.10.1 client's
  `--dry-run` had already validated all three requests (`status: valid`).
- **`--report-out` is ignored under `--batch-set` on klt 0.9.1.** Both
  invocations were given `--report-out` and wrote no file, without a
  diagnostic; `--format json` stdout carried the aggregate envelope, and
  that is the committed `envelope.json.gz`. Read from the 0.9.1 source:
  `_run_batch_set` never calls `_write_report_out`; 0.10.1's does and
  passes `aggregate_path`. Not re-verified live on 0.10.1.
- **Fleet capacity.** No `batch_no_capacity`; the first two members of
  each set waited about 6.5 min between `client_submitted_at` and
  `client_launched_at` on a fleet queue, then ran in 145–234 s.
- **Whole-job ceiling warning** on both DC sweeps (`batch job bound 6120s
  … exceeds the fleet's whole-job ceiling of 3600s`; `job_ceiling.check:
  warn`, `exceeds_ceiling: true`, `recommended_hosts: 2`; the ramp's bound
  is within the ceiling): pre-existing from PR #187's timeout raise and
  the conservative serial bound, as PR #207 noted; no job approached it.
- **The expanded deck is not byte-stable between invocations.** The PDK's
  `sky130_fd_pr__res_high_po_1p41` resistor (the driver's `XRS1`/`XRS2`)
  draws `AGAUSS(0,1.0,1)` when the deck is expanded, so its two
  behavioural sources print a different constant on every ngspice run; it
  is multiplied by `mc_mm_switch = 0` and moves nothing. Only a
  whole-listing text diff would notice it.
- The baseline set's `set-manifest.json` and `envelope.json.gz` record
  member directories under the scratch copy the baseline ran from, and its
  reports `netlist: {path: null, scope: "external"}`; the baseline was
  never in this repository. Its `batch-receipt.json` files carry no path.
- Reproduce either set: `PDK_ROOT=~/.ciel PDK=sky130A uvx --from
  "klayout-tools==0.9.1" klt sim --batch-set
  sim/unpowered-pad/request-sweep-a.json sim/unpowered-pad/request-sweep-b.json
  sim/unpowered-pad/request-ramp.json --wait-for-capacity 600
  --capacity-retries 4 -o <outdir> --format json > envelope.json`; exit 4
  (`inconclusive`) is the expected envelope code. Re-derive the comparison
  from the committed reports: for each request, read
  `report-<name>.json.gz` and `baseline/report-<name>.json.gz` and compare
  the `corners[].measurements[]` of matching `corner_id`s by name.

## Addendum 2026-12-07 — the shared TOP-to-WELL calculation tested on the grid and not adopted (issue #262)

**Append-only; no request changes.** Everything above stays as written. This
section records the grid comparison that the #262 operator ruling (`share`,
2026-12-06) asked for before the XMSP/XMQT `par()` pairs are shared, and its
result: the candidate is **not adopted**. Both DC requests stay as committed
at 84 `par()` cards (headroom 15 against the 99-per-file cap). It changes no
verdict, no measurement, no request and no `spec/` text.

### What was tested (relative to `dff3544`)

The candidate replaced, in each DC request, the four `ja_<slice>_msp_s`
`.meas` cards with `"expr": "vecmax(v(xtb.xdrv.xsl_<slice>.top) -
v(xtb.xdrv.xsl_<slice>.well))"` and the four `ja_<slice>_mqt_d` cards —
byte-identical `par()` expressions on the same nodes — with
`"expr": "ja_<slice>_msp_s"`, for `main`, `e0`, `e1a` and `e1b`. Names, units,
`spec_row` P4a and the 0.3 V limits were unchanged; 146 measurements, 84 → 76
`par()` cards. Sweep B was regenerated by `gen_sweep_b.py` and
`test_gen_sweep_b.py` passed. `klt sim --dry-run` reported `status: valid`,
10 units each, `warnings: []` on both the host's klt 0.10.1.dev863 and the
0.9.1 client that ran the grid. In the generated corner deck the change is
exactly this: eight file-scope `.meas` cards removed, eight `let`/`print`
pairs added to the `.control` block after the `dc` command, and nothing else.

The ruling adopts the candidate only if both full sweeps pass the comparison:
values within simulator tolerance, grades and convergence classes equal.

### Provenance

| Field | Value |
|---|---|
| Repo base commit | `dff3544` (merge of #273). Baseline: that tree unmodified, a `git archive` scratch copy. Candidate: that tree plus the two request edits above |
| Requests sha256[:16] | committed (baseline): sweep-a `ebea37d81455f6bc`, sweep-b `ad84aea8a70477ed`, unchanged; candidate (not committed): sweep-a `14e3ce7239204d40`, sweep-b `dae59a455037c9df`. The ramp is not run: it carries none of the eight measurements |
| Design netlist sha256 | `4acd14d642313a0e54a986801f776abf8617e2f8f8707a85ede738d54aa60c4f` (`design/lvds_tx_analog.spice`; unchanged) |
| Testbench sha256s | unchanged: `tb_unpowered.spice` `80edfed1…` (the #271 candidate), `tb_sweep_a.spice` `f6c6e439…`, `tb_sweep_b.spice` `3dd141d7…` |
| PDK / models | sky130A open_pdks `f6eeac7dad085ffcc829ccfd721f7b4ce39edcf7`; `sky130.lib.spice` `17c208a6…e075f64`; 319 staged model inputs (`models_staged: true`) |
| Client | both sets submitted and collected by `klt 0.9.1` (PyPI, the repo's attest pin, run as `uvx --from "klayout-tools==0.9.1" klt …`; klayout module 0.30.14). See tool notes |
| Engine | ngspice-47 on the batch fleet, binary sha256 `39ca1adb826660324c3626f72bd946ec40704f0f3fc8e243c623f76e24b3eee2` on all four jobs — the #271 digest, and this host's `~/.local/bin/ngspice`. Runner klt 0.9.0, `runner_compatibility: match` |
| Jobs | baseline `klt-sim-d94cbce60f51` (Sweep A, 156 s, `m7i.4xlarge`), `klt-sim-a2e11e2d3fb1` (Sweep B, 280 s, `c7i.4xlarge`); candidate `klt-sim-cfdbb556ba79` (Sweep A, 157 s, `m7i.4xlarge`), `klt-sim-9adaeb2ebf0e` (Sweep B, 187 s, `c7i.4xlarge`). Two `--batch-set` invocations run concurrently, submitted 2026-12-07 10:00:56 UTC, launched 10:06:24–26 UTC; batch, 10 units each; fleet job state `failed` (the verdict exit code, not a crash). Each sweep's two jobs ran on the same instance type |
| Completeness | every unit of both sets returned a value for every declared measurement (2920 of 2920 per set); `node_voltage_bounds` (±3.63 V) never tripped |
| Results | `results/issue-262/` — the baseline (the committed requests as run): `report-{sweep-a,sweep-b}.json.gz`, per-request `batch-receipt.json`, `set-manifest.json` and `envelope.json.gz`; `results/issue-262/candidate/` the same six files for the candidate |

**Determinism control.** The baseline reproduces the #271 record exactly:
all 1460 + 1460 values, every unit status and every diagnostic code equal
`results/issue-271/`'s. The engine is therefore deterministic per deck text
on this fleet, and every baseline-versus-candidate difference below is the
deck change's, not run-to-run drift or a host difference.

### Local probe (host rule; run before the grid)

Sweep A at `fs`/125 °C with `--backend local` (klt 0.9.1; a throwaway
request outside the repo), baseline and candidate on this host's
ngspice-47:

- The candidate grades `fail` as the committed request does, on the same
  `ipadp_max` 31.0905 µA; all 146 names and statuses are equal. 82 of 146
  values are bit-identical; the rest differ by at most 1e-7 V (`ja_ntg_e`,
  a 12.7 mV reading, in its sixth digit), 2.7e-10 V on the 3.6–4.9 µV
  `ja_*_mgt{a,b}_d` readings and 3.6e-14 A on the 1e-13 A `idiff_*`
  readings; 47 of the 58 differing untouched readings are below 1e-15 V,
  where the sign is noise.
- The eight shared quantities agree with the committed request to its six
  printed digits; the `print` form carries seven (`.meas` writes
  `1.37071e-02`, `print` writes `1.370708e-02`).
- A baseline re-run is bit-identical to the first run (146 of 146), and
  both local units are bit-identical to the fleet's (146 of 146 each): the
  host binary is the fleet's.
- **Deck control.** A third deck — the candidate's with the eight `.meas`
  cards restored ahead of `.control`, so both forms are evaluated — gives a
  third set of the same µV readings (`ja_main_mgta_d` 4.89994e-06 →
  4.89977e-06 → 4.89990e-06), while its `print` values equal the
  candidate's to every digit. The drift is deck-text noise in the solver,
  not a property of the shared expression.

### Baseline versus candidate (the comparison that did not adopt the change)

Both sets read from the committed evidence (`results/issue-262/` and its
`candidate/`), engine binary equal on every pair. A reading counts as
within tolerance when it is bit-identical, or within one unit of the sixth
significant digit (relative 1e-5), or within 1e-9 V / 1e-13 A — below
ngspice's own `vntol` 1e-6 V and `abstol` 1e-12 A.

| Request | Measurement names | Units | Unit verdicts | Diagnostic codes | Values |
|---|---|---|---|---|---|
| Sweep A | 146 = 146, same order | 10 | 10 of 10 identical | 10 of 10 identical | 575 of 1460 bit-identical; at the 3 units converged on both, every difference ≤ 1.8e-7 V; at the 7 inconclusive units, up to 24.9 mV apart (258 readings outside tolerance) |
| Sweep B | 146 = 146, same order | 10 | 9 of 10 — `ss`/125 °C `inconclusive` → `fail` | 9 of 10 | 947 of 1460 bit-identical; at the 4 units converged on both, every difference ≤ 8e-6 V; at the 5 inconclusive units, up to 0.987 V apart (411 readings outside tolerance) |

- **Converged units: equivalent for grading.** Sweep A `tt`/`ff`/`fs` at
  125 °C and Sweep B `tt`/`sf`/`ff`/`fs` at 125 °C keep their verdicts and
  no graded reading changes status. `ipadp_max` is bit-identical at all
  seven (3.72246, 15.6602, 31.0905 µA; 207.154, 166.214, 258.713,
  286.102 µA). The largest move among the shared quantities is 1.8e-7 V on
  `ja_e1a_msp_s` at `tt`/125 °C Sweep A (0.0160101 → 0.01600992) against a
  284 mV margin; in Sweep B all 32 shared readings at the four converged
  units are bit-identical. The other differences there are ≤ 8e-6 V on the
  `tox_*` and ≤ 8e-7 V on the `ja_ntg_*` readings — the last-digit noise
  the local probe showed.
- **Inconclusive units: not equivalent.** Every −40 °C unit, plus `sf` and
  `ss` at 125 °C in Sweep A, is `inconclusive` on both sides with the same
  `nonconvergence` code, but the two decks stop on different non-converged
  solutions: `gw_main_b` at `tt`/−40 °C Sweep A reads 0.189689 V against
  0.214564 V; `ja_main_mbta_d` at `fs`/−40 °C Sweep B reads 0.475105 V
  against −0.511974 V; `core_max` there reads 0.543788 V against
  5.8e-235 V. Seven graded readings cross the 0.3 V limit between the decks
  at these units: `ja_pre_xpa`/`xpb` fail → pass at `tt`/−40 °C Sweep A;
  `ja_pre_gpa` fail → pass and `ja_ntg_e` pass → fail at `sf`/−40 °C
  Sweep B; `ja_main_mgna_d`/`mgnb_d`/`mbta_d` fail → pass at `fs`/−40 °C
  Sweep B. The shared quantities themselves differ by up to 9.9 µV in Sweep
  A and 16.9 mV in Sweep B (`tt`/−40 °C: −0.654952 → −0.638054).
- **One convergence class changes.** Sweep B `ss`/125 °C: the committed
  request emits `nonconvergence: "Warning: Dynamic gmin stepping failed"`
  and grades `inconclusive` — here and in the #271 record, bit-identically —
  while the candidate converges with no diagnostic and grades `fail` on the
  pad-current row. 135 of 146 values are bit-identical across the two,
  `ipadp_max` 173.277 µA among them: the final operating point is the same
  and only the cold start's path differs. This is a corner the record
  already documents flipping between runs (#176, #182, #202, #271); here the
  baseline is reproducible, so the deck change is what moved it.

**Disposition: not adopted.** The ruling adopts the candidate only if
values agree within simulator tolerance and grades and convergence classes
match. They match at every unit that converged on both sides; they do not
at the twelve inconclusive units, and one unit's convergence class changes.
Within the candidate the sharing itself is exact — every `ja_*_mqt_d` is
bit-equal to its `ja_*_msp_s` at all ten units of both sweeps, as the two
`.meas` cards are in the committed requests — so the eight slots are not
recoverable by this form. A different form would need the same comparison.

### Verdicts (10 units each; previous record → this run)

The committed requests are unchanged and the baseline reproduces #271
bit-for-bit, so no cell moves:

| Sweep | Pass | Fail | Inconclusive | Aggregate |
|---|---|---|---|---|
| A, pads together (#271 → now) | 2 → 2 | 1 → 1 | 7 → 7 | `inconclusive` (unchanged) |
| B, differential (#271 → now) | 0 → 0 | 4 → 4 | 6 → 6 | `fail` on every converged unit; report status `inconclusive` (unchanged) |

Per-corner status is identical at all 20 units and all 2920 values are
bit-identical to the #271 addendum's; rows P4, P4a and P4b read exactly as
they do there.

### Tool notes

- **Client version.** As in #271: the host's klt 0.10.1.dev863 dry run
  warns that the runner's version cannot be read, and the fleet runner
  (0.9.0) refuses 0.10.x clients (klayout-tools#4211, 2am#9238, open), so
  both sets were submitted from `klt 0.9.1` through `uvx`; no host tool was
  changed. `--format json` stdout is the envelope.
- **Fleet capacity.** No `batch_no_capacity`; both sets waited about
  5.5 min between `client_submitted_at` and `client_launched_at`.
  `--wait-for-capacity 600 --capacity-retries 4` were given and not needed.
- **Whole-job ceiling warning** on both DC sweeps, pre-existing as #271
  noted; no job approached it.
- **`.meas` and `expr` print at different precision.** A `.meas` result has
  six significant digits, a control-mode `print` seven, so a `.meas` →
  `expr` replacement changes the printed digits even where the solution
  does not move. The margin arithmetic follows the printed value.
- **The deck's `.meas` cards move the DC sweep solution (measured,
  ngspice-47).** Three decks — committed, candidate, and the deck control
  above — give three sets of µV-level readings at one converged corner, each
  deterministic per deck text and reproduced bit-for-bit between this host
  and the fleet. #271's `.func` change, which touched no `.meas` card, had
  moved nothing (3140 of 3140). The mechanism is not identified here. The
  consequence for this bench is that a request's `.meas` cards are part of
  what its cold starts converge on: the inconclusive units' numbers, and the
  `ss`/125 °C Sweep B classification, are tied to the deck as committed.
- **Baseline report paths.** The baseline set's `set-manifest.json` and
  `envelope.json.gz` record member directories under the scratch copy it ran
  from, and its reports' `netlist.path` is a scratch-relative string
  (`scope: "repo"`); the include-closure digests in those reports are
  identical to the candidate's.
- Reproduce either set: `PDK_ROOT=~/.ciel PDK=sky130A uvx --from
  "klayout-tools==0.9.1" klt sim --batch-set
  sim/unpowered-pad/request-sweep-a.json sim/unpowered-pad/request-sweep-b.json
  --backend batch --wait-for-capacity 600 --capacity-retries 4 -o <outdir>
  --format json > envelope.json`; exit 4 (`inconclusive`) is the expected
  envelope code. Re-derive the comparison from the committed evidence: for
  each request, read `report-<name>.json.gz` and
  `candidate/report-<name>.json.gz` and compare the
  `corners[].measurements[]` of matching `corner_id`s by name.

## Addendum 2026-12-07 — every reachable junction probed per pair (issue #277, `DR-011`, `DR-012`)

**Append-only.** Everything above stays as written. This section records the
bench change that gives every pad-reachable junction a per-junction probe
(`DR-011`), the grid comparison that adopted it, the per-junction binding
corners, and the iso-current evidence for the 0.3 V limit (`DR-012`). It
changes no limit, no verdict at a unit converged on both decks and no
`spec/` row text; the ramp's request and deck are byte-unchanged.

### What changed in the bench (relative to `d6b3ee5`)

`derive_junctions.py` flattens the committed netlist and derives the
junctions a DC path from either pad can bias with every rail at 0 V: 118
node pairs (30 n+/p-substrate, 12 n-well/p-substrate, 76 p+/n-well) on 156
of the 267 devices, over 47 reachable nodes; 109 devices (the two `ddr_mux`
instances, the three `drv_sel` instances and the driver's bias network, the
predriver's pre-output chain) are unreachable. `DR-011` carries the list.

- `tb_p4a_junctions.spice` (new): 64 behavioural observers, one per pair
  that had no per-pair probe, included by `tb_sweep_a.spice` and
  `tb_sweep_b.spice` after `tb_unpowered.spice`. `tb_ramp.spice` does not
  include it (below). `tb_unpowered.spice` is byte-unchanged.
- Each DC request goes from 146 to 210 measurements: the 58 per-pair cards
  stay graded, 64 new cards are graded under P4a (122 in all), and the 11
  pooled cards (`ja_tg*`, `ja_ntg*`, `ja_mpx_*`) stay as ungraded
  diagnostics. The `par()` count stays at 84. Sweep B regenerated by
  `gen_sweep_b.py`.
- `tb_isocurrent.spice` and `request-isocurrent.json` (new, generated by
  `gen_isocurrent.py`): the forward I-V of each modelled junction geometry
  for `DR-012`.

### Provenance

| Field | Value |
|---|---|
| Repo base commit | `d6b3ee5` (merge of #265) plus this change. Baseline: that tree unmodified, a `git archive` scratch copy of `sim/unpowered-pad` and `design` |
| Design netlist sha256 | `4acd14d642313a0e54a986801f776abf8617e2f8f8707a85ede738d54aa60c4f` (`design/lvds_tx_analog.spice`; unchanged) |
| `tb_unpowered.spice` sha256 | `80edfed141424de8ce5dde1538191ccbffe599a8a432d407c22d5feb991d0974` (unchanged; the #271 candidate's) |
| `tb_p4a_junctions.spice` sha256 | `561d9953c63d712d…` (new) |
| Other testbench sha256s | `tb_sweep_a.spice` `6ad1794764fdf351…`, `tb_sweep_b.spice` `a618a6533e14d42d…` (one `.include` line each; were `f6c6e439…`, `3dd141d7…`); `tb_ramp.spice` `8f45d4ac…` (unchanged); `tb_isocurrent.spice` `f7fcccb48335aa6e…` |
| Requests sha256[:16] | sweep-a `79c6dde30275d88c`, sweep-b `5f4390e872f9d244`, ramp `29376173700c081a` (unchanged), isocurrent `3e8fce3e0fbc117a` |
| PDK / models | sky130A open_pdks `f6eeac7dad085ffcc829ccfd721f7b4ce39edcf7`; `sky130.lib.spice` `17c208a6…e075f64`; 319 staged model inputs (`models_staged: true`) |
| Client | `klt 0.10.1.dev984+gd37da784cce8` (the dispatch host's provisioned client; klayout module 0.30.14) submitted and collected every job. The fleet runner now runs klt 0.10.0 and refuses the 0.9.1 client the #271 and #262 runs used (`batch_runner_version_mismatch`, "the request was not run"): the inverse of those addenda's version problem. See tool notes |
| Engine | ngspice-47 on the batch fleet, binary sha256 `e12148baf532d879d2e2053cecc5b498680bd4156a0dc3f69ce4f83e741e1314` on all seven jobs — the November 25 and 30 builds' digest; #271 and #262 ran `39ca1adb…`. Today's baseline reproduces their reports bit-for-bit across the two builds (below) |
| Jobs | candidate `klt-sim-3f9150bdfffd` (Sweep A, 140 s), `klt-sim-c54a03cc5022` (Sweep B, 366 s), `klt-sim-89c9049a1669` (ramp, 45 s), `klt-sim-458302f91cd7` (iso-current, 32 s, state `done`); baseline `klt-sim-6bb7083849f1` (A, 185 s), `klt-sim-77e2fe0aa0cc` (B, 241 s), `klt-sim-c052491631ef` (ramp, 39 s). The candidate ran on `c7i.4xlarge`, the baseline on `m7i.4xlarge`; two `--batch-set` invocations at 17:43 and 18:01 UTC plus the iso-current as its own job at 18:07; fleet job state `failed` on the DC and ramp jobs (the verdict exit code, not a crash) |
| Completeness | every unit returned a value for every declared measurement (2100 + 2100 + 220 + 780 candidate, 3140 baseline); `node_voltage_bounds` (±3.63 V) never tripped |
| Results | `results/issue-277/` — candidate `report-{sweep-a,sweep-b,ramp,isocurrent}.json.gz`, per-request `batch-receipt.json`, `set-manifest.json`, `envelope.json.gz` (the A/B/ramp set; `status: error` only because its members exited 4), `p4a-binding.json` and `p4a-isocurrent.json` (rendered from the reports); `results/issue-277/baseline/` the baseline's reports, receipts, manifest and envelope |

### Local probe (host rule; run before the grid)

Sweep A and Sweep B at `fs`/125 °C with `--backend local` on the final deck
(klt 0.10.1.dev984, this host's ngspice-47 `39ca1adb…`): 210 of 210 readings
each, and **every reading bit-identical to the fleet's `fs`/125 °C unit** of
the same sweep (210 of 210 in both), the cross-build agreement #262 also
found. Both grade `fail` on the same pad current as before (A 31.09 µA, B
286.10 µA). The new probes read: A `ja_mpx_t_main` 0.0146307 V against
0.0119917 V on each emphasis slice, the NBR and isolation-well junctions at
1e-18 V; B `ja_tg_m` pooled 0.125845 V is `ja_tg_m_gpa` and `ja_tg_m_gpb`
(the outer gate nets) to every digit, the inner nodes at −1.25 V, NBR at
−0.263 V (main) and −0.301 V (emphasis).

### Determinism control

Today's baseline reproduces the committed record exactly: against
`results/issue-262/` (Sweep A, B) and `results/issue-271/` (ramp), 3140 of
3140 values bit-identical and 30 of 30 unit statuses equal, across the change
of engine build. Every baseline-versus-candidate difference below is
therefore the deck change's, not run-to-run drift. The 0.10.x runner reports
one diagnostic the 0.9.1 reports did not: `dc_homotopy_recovery`, on units
whose cold start did not converge on dynamic gmin and recovered on a later
rung — #176's mechanism, now surfaced by the tool — and `inconclusive` as a
code alongside `nonconvergence`. Neither changes a verdict: the units that
recovered grade as they did.

### Baseline versus candidate (the comparison that adopted the change)

| Request | Measurement names | Units | Diagnostic codes | Values |
|---|---|---|---|---|
| Sweep A | 146 → 210, the 146 first and in order | 9 of 10 — `ss`/125 °C `inconclusive` → `pass` | 9 of 10 | 540 of 1460 bit-identical; at the 3 units converged on both, 199 of 438 readings differ, all by ≤ 3e-7 V (the sixth digit) or at numerical zero (≤ 1e-25 A); no graded reading changes status |
| Sweep B | 146 → 210, the 146 first and in order | 9 of 10 — `tt`/125 °C `fail` → `inconclusive` (a dynamic-gmin cold start) | 8 of 10 | 911 of 1460 bit-identical; at the 3 units converged on both, 25 of 438 differ, by ≤ 1e-5 V; no graded reading changes status |
| ramp | 22 = 22 | 10 of 10 | 10 of 10 | **220 of 220 bit-identical** |
| isocurrent | 78 | 10 `pass` | — | new deck, no baseline |

The DC decks' text changed (64 observers, 64 `.meas` cards), and deck text
moves this bench's marginal cold starts (#262): one unit converged that did
not (`ss`/125 °C in A) and one stopped converging (`tt`/125 °C in B, the
corner the record already documents flipping, #176, #182, #202, #271). The
ramp's deck is byte-unchanged and so is its evidence.

### The first candidate, not adopted: observers in the shared core

The 64 observers were first placed in `tb_unpowered.spice`, which the ramp
also includes (`klt-sim-ad68d4b346c2` A, `klt-sim-48384cc5f9f4` B,
`klt-sim-9f0572cf4b4e` ramp). With no `.meas` card touched, the ramp moved
from 8 pass / 2 inconclusive to 6 / 4: `ss`/−40 °C and `fs`/−40 °C went
`pass` → `inconclusive`, and three 125 °C units gained
`dc_homotopy_recovery`. #262 showed `.meas` cards do this; behavioural
observers do too. The ramp grades no P4a probe, so degrading its convergence
for measurement plumbing was the wrong trade: the observers moved to
`tb_p4a_junctions.spice`, which only the DC benches include, and the
re-run above shows the ramp bit-identical to its baseline. That first set's
reports are not committed.

### Verdicts (10 units each; #262 and #271 → now)

| Sweep | Pass | Fail | Inconclusive | Aggregate |
|---|---|---|---|---|
| A, pads together | 2 → **3** | 1 → 1 | 7 → **6** | `inconclusive` (unchanged) |
| B, differential | 0 → 0 | 4 → **3** | 6 → **7** | `fail` on every converged unit; report status `inconclusive` (unchanged) |
| ramp (#271 → now) | 8 → 8 | 0 → 0 | 2 → 2 | `inconclusive`; bit-identical to #271 |
| isocurrent | — → 10 | 0 | 0 | `pass` |

- **Row P4 — FAIL, unchanged.** Sweep A's only graded miss at a converged
  unit is still `fs`/125 °C, `ipadp_max` **31.09 µA** per pad against
  20 µA; `ff`/125 °C 15.66 µA, `tt`/125 °C 3.722 µA, and the newly
  converged `ss`/125 °C 1.485 µA. Sweep B fails `ipad*` at its three
  converged units, **166.21 / 258.71 / 286.10 µA** (`sf`, `ff`, `fs` at
  125 °C) — the #271 digits.
- **Row P4a — pass at every converged unit, for all 122 graded probes**;
  `inconclusive` as an aggregate because no −40 °C unit converged.
- **Row P4b — pass at every converged unit, unchanged**: every graded
  `gw_*`, `wt_*` and `tox_*` card passes at the four A units and the three
  B units.
- **Open corners.** Sweep A: all five −40 °C units and `sf`/125 °C. Sweep
  B: all five −40 °C units, `tt`/125 °C and `ss`/125 °C. All emit
  `nonconvergence: "Warning: Dynamic gmin stepping failed"`; none is
  counted as passed.

### Per-junction binding corners

`p4a_binding_corners.py` reads the committed reports into
`results/issue-277/p4a-binding.json`: for every graded probe, the converged
unit with the largest forward bias (the binding corner), its value, and the
largest reading at an open unit, which is a diagnostic and not a verdict.
`test_p4a_evidence.py` holds both to the table at the end of this section.

- **Sweep A** (4 converged units): the binding corner is `ss`/125 °C for 41
  probes, `fs`/125 °C for 37, `tt`/125 °C for 23 and `ff`/125 °C for 21. The
  largest converged forward bias is **0.0557 V** (`ja_pre_xpa`/`xpb`, the
  emphasis predriver's inner p+ drain against VCCD, `ss`/125 °C), 19 % of
  the limit.
- **Sweep B** (3 converged units): `sf`/125 °C binds 66 probes and
  `fs`/125 °C 56. The largest is **0.2472 V** (`ja_main_mspa_d`/`mspb_d`,
  the pad-to-well lag, `fs`/125 °C), 82 % of the limit — the same junction
  and margin row P4b's `wt_*` measures.
- **By class** at converged units: p+/n-well 0.2472 V; n+/p-substrate
  ≤ 8e-18 V (A) and −1.6e-7 V (B); n-well/p-substrate ≤ 6.5e-18 V (A) and
  −3.4e-4 V (B). The last two classes are reverse-biased wherever the bench
  converged.
- **At open units** (diagnostics): up to 0.4246 V in A (`ja_pre_xpa`,
  `sf`/−40 °C) and 0.6423 V in B (`ja_mpx_t_e1a`/`e1b`, `sf`/−40 °C).
- **The un-pooling resolves what the pooled cards could not.** The 0.642 V
  `ja_mpx_t` reading at `sf`/−40 °C in Sweep B, which #234's text says the
  report "cannot identify which slice produced", is the emphasis slices'
  source-switch junction: `e1a`/`e1b` 0.6423 V, `e0` 0.6391 V, main
  0.2242 V. At every unit of both sweeps each pooled card equals the maximum
  of its per-pair probes to the printed precision (within 8e-5 V at
  inconclusive units, 1e-6 V where converged), and the four pairs read under
  two names (`ja_<slice>_msp_s`, `ja_<slice>_mqt_d`) are bit-identical at
  all 20 units, as #262 found.

### Iso-current evidence for the 0.3 V limit (`DR-012`)

`klt-sim-458302f91cd7`, 10 of 10 units converged, 78 readings each. At
125 °C each junction geometry is a single exponential with its model card's
ideality factor (1.077, 1.293, 1.363), so 0.3 V is 3.4e3 × I_S, 870 × I_S
and 610 × I_S respectively, not the 6.3e3 × I_S of unit ideality. At the
limit the current per diffusion runs from 104 pA to 2.19 µA over the five
process corners (maximum on the ESD clamp's drain at `fs`). Summing within
each process corner gives a maximum of 2.72 µA per pair (`VSSIO–PADx` at
`fs`, 2.70 µA at `tt`). The total over all 106 modelled pairs peaks at
11.82 µA at `ss`, 59 % of P4's 20 µA per-pad limit. On each individual diffusion's exponential 20 µA lies at
0.38–0.87 V and 1 µA at 0.27–0.73 V; on each node pair's (members summed)
20 µA lies at 0.375–0.866 V and 1 µA at 0.262–0.726 V. So 0.3 V is tighter
than a 20 µA limit for every modelled diffusion and pair. `DR-012` retains
the voltage screen. The 106 modelled pairs exclude other paths that
contribute to P4's measured pad-current failure above. At −40 °C every
geometry/corner has at least one reading within ten times ngspice's gmin floor
(gmin · V · `m`, 0.30 pA per unit of multiplicity `m` at 0.3 V; e.g. j2, `m` = 11,
reads 3.36 pA at `tt` against a 3.3 pA floor, 1.02 floors; the one reading well
above it is j3 at 0.35 V, 12.24 pA, about 35 floors, in all five corners), so
no fit is derived there and the readings are upper bounds. The 12 n-well/p-substrate junctions are outside the deck (no model
element, no well area in the netlist). Their voltage readings above cover
only the converged DUT corners.

### Tool notes

- **The fleet runner moved to klt 0.10.0 and refuses 0.9.1 clients.** The
  first submission, from `klt 0.9.1` through `uvx` as the #271 and #262
  addenda prescribe, came back `batch_runner_version_mismatch` on all seven
  jobs ("the fleet runner runs klt 0.10.0 but the submitting client is
  0.9.1 -- the request was not run"): baseline `klt-sim-7233c61bcc2c`,
  `klt-sim-8a0cc4e180ab`, `klt-sim-8a5098a5736f`; candidate
  `klt-sim-a0ccf8bf8a63`, `klt-sim-c712190edca8`, `klt-sim-f935b8ec9b3a`,
  `klt-sim-30a266ff80e4`. None ran. The dispatch host's provisioned client,
  0.10.1.dev984, dry-runs `published_runner: match` against the image (klt
  0.10.0, ngspice 47, open_pdks `f6eeac7…`) and is what ran everything
  recorded here. The reproduce line in those addenda needs that client now.
- **Behavioural observers move marginal cold starts.** #262 showed it for
  `.meas` cards; the first candidate (above) shows it for B-sources with the
  `.meas` set untouched. A bench whose cold starts are marginal should keep
  measurement plumbing out of decks that do not need it.
- **`dc_homotopy_recovery`** is a new diagnostic code from the 0.10.x runner
  on units whose cold start recovered on a later rung. It does not make a
  unit `inconclusive`; `fail_on_diagnostic: ["nonconvergence"]` still
  decides that. The 0.9.1 reports show only `nonconvergence`, so diagnostic
  sets differ between the committed records while verdicts do not.
- **A junction probe must hold the gate off relative to the device's
  physical source.** The first iso-current deck tied each gate to the driven
  drain. For a pfet that is the physical source, so the device sat at
  Vgs = 0 with Vds ≠ 0 and conducted at its subthreshold point: a reading
  that scaled with Vth (65 × across the process corners for the thin-oxide
  pfets at 125 °C) and overstated the junction 55 × at `ff`. The deck now
  holds the pfet gate at +0.9 V and the nfet gate at −0.9 V; no separate
  control circuit is committed, so this rests on the offsets. The
  first run, `klt-sim-efb0eb4f2e27`, is discarded and not committed.
- **ngspice's gmin floor is visible at −40 °C**: 0.30 pA per unit of
  `m` at 0.3 V (every geometry/corner has a reading within ten times it), so the numerical
  conductance is a substantial part of the MOSFET readings there: they are upper bounds and no fit is taken from them.
  `sim/pad-dc` saw the same floor.
- **`.meas … WHEN v(J)=x` works in klt's deck**; a `WHEN` target the sweep
  never reaches is graded `measurement` ("out of interval"), not left
  empty, which is right for a reading the record relies on.
- Reproduce: `PDK_ROOT=~/.ciel PDK=sky130A klt sim --batch-set
  sim/unpowered-pad/request-sweep-a.json sim/unpowered-pad/request-sweep-b.json
  sim/unpowered-pad/request-ramp.json --backend batch --wait-for-capacity 600
  --capacity-retries 4 -o <outdir> --format json > envelope.json`, then
  `klt sim sim/unpowered-pad/request-isocurrent.json --backend batch
  --wait-for-capacity 600 -o <outdir>`; exit 4 (`inconclusive`) and 0 are
  the expected codes. Re-derive everything above from
  `results/issue-277/`: `python3 sim/unpowered-pad/p4a_binding_corners.py
  --joined` and `python3 sim/unpowered-pad/p4a_isocurrent.py`.

### Per-junction binding corners (generated)

The output of `python3 sim/unpowered-pad/p4a_binding_corners.py --joined`
against the committed reports. "Open max" is the largest reading at an open
unit, a diagnostic and not a verdict. The four pairs read under two names
keep the `ja_<slice>_msp_s` row.

<!-- p4a_binding_corners.py:begin -->
**sweep-a**: report status `inconclusive`, 4 of 10 units converged (`tt`/125 °C, `ff`/125 °C, `ss`/125 °C, `fs`/125 °C); open `tt`/−40 °C, `sf`/−40 °C, `sf`/125 °C, `ff`/−40 °C, `ss`/−40 °C, `fs`/−40 °C; 0 valueless readings.

**sweep-b**: report status `inconclusive`, 3 of 10 units converged (`sf`/125 °C, `ff`/125 °C, `fs`/125 °C); open `tt`/−40 °C, `tt`/125 °C, `sf`/−40 °C, `ff`/−40 °C, `ss`/−40 °C, `ss`/125 °C, `fs`/−40 °C; 0 valueless readings.

| Probe | Class | A: binding corner | A: V | A: open max | B: binding corner | B: V | B: open max |
|---|---|---|---:|---:|---|---:|---:|
| `ja_main_mspa_d` | p+/n-well | `ss`/125 °C | 0.01418 | 0.322594 `sf`/−40 °C | `fs`/125 °C | 0.2472 | 0.226672 `tt`/125 °C |
| `ja_main_mspb_d` | p+/n-well | `ss`/125 °C | 0.01418 | 0.322594 `sf`/−40 °C | `fs`/125 °C | 0.2472 | 0.226672 `tt`/125 °C |
| `ja_main_msp_s` | p+/n-well | `ff`/125 °C | 0.0133 | 0.266916 `ss`/−40 °C | `fs`/125 °C | -0.528 | -0.498575 `fs`/−40 °C |
| `ja_main_mwv_s` | p+/n-well | `ff`/125 °C | 2.606e-18 | 1.48587e-15 `ss`/−40 °C | `sf`/125 °C | -1.25 | -1.24997 `sf`/−40 °C |
| `ja_main_mgta_d` | p+/n-well | `ss`/125 °C | 0.001387 | 0.237302 `sf`/−40 °C | `fs`/125 °C | 0.1256 | 0.116672 `tt`/125 °C |
| `ja_main_mgtb_d` | p+/n-well | `ss`/125 °C | 0.001387 | 0.237298 `sf`/−40 °C | `fs`/125 °C | 0.1256 | 0.116672 `tt`/125 °C |
| `ja_main_nwsub` | n-well/p-substrate | `ff`/125 °C | 2.606e-18 | 1.48587e-15 `ss`/−40 °C | `sf`/125 °C | -1.25 | -1.24997 `sf`/−40 °C |
| `ja_e0_mspa_d` | p+/n-well | `ss`/125 °C | 0.01651 | 0.365877 `ss`/−40 °C | `fs`/125 °C | 0.2471 | 0.22657 `tt`/125 °C |
| `ja_e0_mspb_d` | p+/n-well | `ss`/125 °C | 0.01651 | 0.365877 `ss`/−40 °C | `fs`/125 °C | 0.2471 | 0.22657 `tt`/125 °C |
| `ja_e0_msp_s` | p+/n-well | `tt`/125 °C | 0.01601 | 0.346175 `ss`/−40 °C | `fs`/125 °C | -0.53 | -0.508707 `fs`/−40 °C |
| `ja_e0_mwv_s` | p+/n-well | `fs`/125 °C | 3.789e-18 | 1.37695e-18 `sf`/125 °C | `sf`/125 °C | -1.25 | -1.24999 `ss`/−40 °C |
| `ja_e0_mgta_d` | p+/n-well | `ss`/125 °C | 2.21e-05 | 0.284958 `sf`/−40 °C | `fs`/125 °C | 0.1309 | 0.120959 `tt`/125 °C |
| `ja_e0_mgtb_d` | p+/n-well | `ss`/125 °C | 2.21e-05 | 0.284957 `sf`/−40 °C | `fs`/125 °C | 0.1309 | 0.120959 `tt`/125 °C |
| `ja_e0_nwsub` | n-well/p-substrate | `fs`/125 °C | 3.789e-18 | 1.37695e-18 `sf`/125 °C | `sf`/125 °C | -1.25 | -1.24999 `ss`/−40 °C |
| `ja_e1a_mspa_d` | p+/n-well | `ss`/125 °C | 0.01651 | 0.365877 `ss`/−40 °C | `fs`/125 °C | 0.2471 | 0.22657 `tt`/125 °C |
| `ja_e1a_mspb_d` | p+/n-well | `ss`/125 °C | 0.01651 | 0.365877 `ss`/−40 °C | `fs`/125 °C | 0.2471 | 0.22657 `tt`/125 °C |
| `ja_e1a_msp_s` | p+/n-well | `tt`/125 °C | 0.01601 | 0.346169 `ss`/−40 °C | `fs`/125 °C | -0.53 | -0.50758 `fs`/−40 °C |
| `ja_e1a_mwv_s` | p+/n-well | `fs`/125 °C | 1.342e-18 | 3.78671e-18 `sf`/125 °C | `sf`/125 °C | -1.25 | -1.24999 `ss`/−40 °C |
| `ja_e1a_mgta_d` | p+/n-well | `ss`/125 °C | 2.209e-05 | 0.284958 `sf`/−40 °C | `fs`/125 °C | 0.1309 | 0.120959 `tt`/125 °C |
| `ja_e1a_mgtb_d` | p+/n-well | `ss`/125 °C | 2.209e-05 | 0.284957 `sf`/−40 °C | `fs`/125 °C | 0.1309 | 0.120959 `tt`/125 °C |
| `ja_e1a_nwsub` | n-well/p-substrate | `fs`/125 °C | 1.342e-18 | 3.78671e-18 `sf`/125 °C | `sf`/125 °C | -1.25 | -1.24999 `ss`/−40 °C |
| `ja_e1b_mspa_d` | p+/n-well | `ss`/125 °C | 0.01651 | 0.365897 `ss`/−40 °C | `fs`/125 °C | 0.2471 | 0.22657 `tt`/125 °C |
| `ja_e1b_mspb_d` | p+/n-well | `ss`/125 °C | 0.01651 | 0.365897 `ss`/−40 °C | `fs`/125 °C | 0.2471 | 0.22657 `tt`/125 °C |
| `ja_e1b_msp_s` | p+/n-well | `tt`/125 °C | 0.01601 | 0.346225 `ss`/−40 °C | `fs`/125 °C | -0.53 | -0.50758 `fs`/−40 °C |
| `ja_e1b_mwv_s` | p+/n-well | `fs`/125 °C | 2.059e-18 | 3.5935e-19 `fs`/−40 °C | `sf`/125 °C | -1.25 | -1.24999 `ss`/−40 °C |
| `ja_e1b_mgta_d` | p+/n-well | `ss`/125 °C | 2.215e-05 | 0.284977 `sf`/−40 °C | `fs`/125 °C | 0.1309 | 0.120959 `tt`/125 °C |
| `ja_e1b_mgtb_d` | p+/n-well | `ss`/125 °C | 2.215e-05 | 0.284977 `sf`/−40 °C | `fs`/125 °C | 0.1309 | 0.120959 `tt`/125 °C |
| `ja_e1b_nwsub` | n-well/p-substrate | `fs`/125 °C | 2.059e-18 | 3.5935e-19 `fs`/−40 °C | `sf`/125 °C | -1.25 | -1.24999 `ss`/−40 °C |
| `ja_nsub_padp` | n+/p-substrate | `tt`/125 °C | 0 | 0 `tt`/−40 °C | `sf`/125 °C | -0.9 | -0.9 `tt`/−40 °C |
| `ja_nsub_padn` | n+/p-substrate | `tt`/125 °C | 0 | 0 `tt`/−40 °C | `sf`/125 °C | -0.9 | -0.9 `tt`/−40 °C |
| `ja_pre_gpa` | p+/n-well | `ss`/125 °C | 0.02182 | 0.398754 `sf`/−40 °C | `sf`/125 °C | 0.06326 | 0.312857 `sf`/−40 °C |
| `ja_pre_gpb` | p+/n-well | `ss`/125 °C | 0.02182 | 0.398754 `sf`/−40 °C | `sf`/125 °C | 0.06326 | 0.282333 `sf`/−40 °C |
| `ja_pre_gna` | p+/n-well | `ss`/125 °C | 0.01743 | 0.268614 `sf`/−40 °C | `sf`/125 °C | 0.03369 | 0.347515 `ss`/−40 °C |
| `ja_pre_gnb` | p+/n-well | `ss`/125 °C | 0.01743 | 0.268598 `sf`/−40 °C | `sf`/125 °C | 0.03369 | 0.336246 `ss`/−40 °C |
| `ja_pre_xpa` | p+/n-well | `ss`/125 °C | 0.05566 | 0.424584 `sf`/−40 °C | `sf`/125 °C | 0.1009 | 0.320534 `sf`/−40 °C |
| `ja_pre_xpb` | p+/n-well | `ss`/125 °C | 0.05566 | 0.424584 `sf`/−40 °C | `sf`/125 °C | 0.1009 | 0.320591 `sf`/−40 °C |
| `ja_pre_xna` | p+/n-well | `ss`/125 °C | 0.04799 | 0.29571 `sf`/−40 °C | `sf`/125 °C | 0.1509 | 0.37228 `ss`/−40 °C |
| `ja_pre_xnb` | p+/n-well | `ss`/125 °C | 0.04799 | 0.296097 `sf`/−40 °C | `sf`/125 °C | 0.1509 | 0.368662 `ss`/−40 °C |
| `ja_main_mgna_d` | p+/n-well | `ff`/125 °C | 4.014e-18 | 9.76483e-16 `ss`/−40 °C | `fs`/125 °C | -0.3681 | -0.511962 `fs`/−40 °C |
| `ja_main_mgnb_d` | p+/n-well | `ss`/125 °C | 2.213e-18 | 9.76483e-16 `ss`/−40 °C | `fs`/125 °C | -0.3681 | -0.511962 `fs`/−40 °C |
| `ja_main_mbta_d` | p+/n-well | `ss`/125 °C | 4.627e-19 | 4.08276e-18 `sf`/125 °C | `fs`/125 °C | -0.3681 | -0.345981 `ss`/−40 °C |
| `ja_main_mbn` | n+/p-substrate | `ff`/125 °C | 6.824e-18 | 1.63837e-14 `ss`/−40 °C | `sf`/125 °C | -0.3933 | -0.460394 `tt`/−40 °C |
| `ja_e0_mgna_d` | p+/n-well | `fs`/125 °C | 3.345e-18 | 2.1743e-19 `sf`/−40 °C | `fs`/125 °C | -0.3227 | -0.435747 `fs`/−40 °C |
| `ja_e0_mgnb_d` | p+/n-well | `fs`/125 °C | 3.59e-18 | 2.80643e-18 `sf`/125 °C | `fs`/125 °C | -0.3227 | -0.435747 `fs`/−40 °C |
| `ja_e0_mbta_d` | p+/n-well | `fs`/125 °C | 3.115e-18 | 5.31257e-18 `sf`/125 °C | `fs`/125 °C | -0.3227 | -0.435746 `fs`/−40 °C |
| `ja_e0_mbn` | n+/p-substrate | `ff`/125 °C | 4.041e-18 | 6.63646e-19 `sf`/−40 °C | `sf`/125 °C | -0.4162 | -0.342009 `sf`/−40 °C |
| `ja_e1a_mgna_d` | p+/n-well | `ff`/125 °C | 2.321e-18 | 2.56807e-18 `sf`/125 °C | `fs`/125 °C | -0.3227 | -0.435747 `fs`/−40 °C |
| `ja_e1a_mgnb_d` | p+/n-well | `ff`/125 °C | 2.111e-18 | 5.21619e-18 `sf`/125 °C | `fs`/125 °C | -0.3227 | -0.435747 `fs`/−40 °C |
| `ja_e1a_mbta_d` | p+/n-well | `ff`/125 °C | 5.051e-18 | 2.85186e-18 `sf`/125 °C | `fs`/125 °C | -0.3227 | -0.435746 `fs`/−40 °C |
| `ja_e1a_mbn` | n+/p-substrate | `tt`/125 °C | 1.249e-18 | 9.3485e-19 `sf`/125 °C | `sf`/125 °C | -0.4162 | -0.341975 `sf`/−40 °C |
| `ja_e1b_mgna_d` | p+/n-well | `tt`/125 °C | 3.15e-18 | 3.75247e-19 `fs`/−40 °C | `fs`/125 °C | -0.3227 | -0.435747 `fs`/−40 °C |
| `ja_e1b_mgnb_d` | p+/n-well | `fs`/125 °C | 1.859e-18 | 1.02503e-18 `sf`/125 °C | `fs`/125 °C | -0.3227 | -0.435747 `fs`/−40 °C |
| `ja_e1b_mbta_d` | p+/n-well | `fs`/125 °C | 1.946e-18 | 4.8188e-19 `sf`/−40 °C | `fs`/125 °C | -0.3227 | -0.435746 `fs`/−40 °C |
| `ja_e1b_mbn` | n+/p-substrate | `tt`/125 °C | 9.692e-19 | 3.12547e-18 `sf`/125 °C | `sf`/125 °C | -0.4162 | -0.341975 `sf`/−40 °C |
| `ja_mpx_t_main` | p+/n-well | `ss`/125 °C | 0.05451 | 0.35697 `sf`/−40 °C | `sf`/125 °C | 0.006516 | 0.224168 `sf`/−40 °C |
| `ja_mpx_v_main` | p+/n-well | `ff`/125 °C | 1.733e-18 | 5.93568e-16 `ss`/−40 °C | `sf`/125 °C | -0.4318 | -0.205276 `fs`/−40 °C |
| `ja_mpx_n_main` | n-well/p-substrate | `ff`/125 °C | 1.733e-18 | 5.93568e-16 `ss`/−40 °C | `sf`/125 °C | -0.4318 | -0.205276 `fs`/−40 °C |
| `ja_mpx_t_e0` | p+/n-well | `ss`/125 °C | 0.03117 | 0.394874 `sf`/−40 °C | `sf`/125 °C | 0.0002309 | 0.63908 `sf`/−40 °C |
| `ja_mpx_v_e0` | p+/n-well | `fs`/125 °C | 2.154e-18 | 3.74874e-18 `ff`/−40 °C | `sf`/125 °C | -0.5104 | 0.319584 `fs`/−40 °C |
| `ja_mpx_n_e0` | n-well/p-substrate | `fs`/125 °C | 2.154e-18 | 3.74874e-18 `ff`/−40 °C | `sf`/125 °C | -0.5104 | 0.319584 `fs`/−40 °C |
| `ja_mpx_t_e1a` | p+/n-well | `ss`/125 °C | 0.03117 | 0.394879 `sf`/−40 °C | `sf`/125 °C | 0.0002309 | 0.642288 `sf`/−40 °C |
| `ja_mpx_v_e1a` | p+/n-well | `tt`/125 °C | 2.161e-18 | 2.05556e-18 `ff`/−40 °C | `sf`/125 °C | -0.5104 | 0.36075 `fs`/−40 °C |
| `ja_mpx_n_e1a` | n-well/p-substrate | `tt`/125 °C | 2.161e-18 | 2.05556e-18 `ff`/−40 °C | `sf`/125 °C | -0.5104 | 0.36075 `fs`/−40 °C |
| `ja_mpx_t_e1b` | p+/n-well | `ss`/125 °C | 0.03117 | 0.394881 `sf`/−40 °C | `sf`/125 °C | 0.0002309 | 0.642288 `sf`/−40 °C |
| `ja_mpx_v_e1b` | p+/n-well | `tt`/125 °C | 1.615e-18 | 1.04921e-18 `ff`/−40 °C | `sf`/125 °C | -0.5104 | 0.36075 `fs`/−40 °C |
| `ja_mpx_n_e1b` | n-well/p-substrate | `tt`/125 °C | 1.615e-18 | 1.04921e-18 `ff`/−40 °C | `sf`/125 °C | -0.5104 | 0.36075 `fs`/−40 °C |
| `ja_main_nbr` | n+/p-substrate | `ff`/125 °C | 7.36e-18 | 8.87387e-16 `ss`/−40 °C | `sf`/125 °C | -0.1725 | -0.0308835 `fs`/−40 °C |
| `ja_e0_nbr` | n+/p-substrate | `fs`/125 °C | 1.444e-18 | 5.26973e-05 `fs`/−40 °C | `sf`/125 °C | -0.1827 | -0.0413153 `fs`/−40 °C |
| `ja_e1a_nbr` | n+/p-substrate | `tt`/125 °C | 1.133e-18 | 5.30364e-05 `fs`/−40 °C | `sf`/125 °C | -0.1827 | -0.0413382 `fs`/−40 °C |
| `ja_e1b_nbr` | n+/p-substrate | `tt`/125 °C | 3.445e-18 | 5.31176e-05 `fs`/−40 °C | `sf`/125 °C | -0.1827 | -0.0413381 `fs`/−40 °C |
| `ja_tg_m_gpa` | p+/n-well | `ss`/125 °C | 0.02527 | 0.382167 `sf`/−40 °C | `fs`/125 °C | 0.1258 | 0.116746 `tt`/125 °C |
| `ja_tgn_m_gpa` | n+/p-substrate | `ss`/125 °C | 3.382e-18 | 7.67867e-16 `ss`/−40 °C | `fs`/125 °C | -1.19 | -1.20115 `tt`/125 °C |
| `ja_tg_m_gpb` | p+/n-well | `ss`/125 °C | 0.02527 | 0.382162 `sf`/−40 °C | `fs`/125 °C | 0.1258 | 0.116746 `tt`/125 °C |
| `ja_tgn_m_gpb` | n+/p-substrate | `ss`/125 °C | 3.501e-18 | 7.67867e-16 `ss`/−40 °C | `fs`/125 °C | -1.19 | -1.20115 `tt`/125 °C |
| `ja_tg_m_pma` | p+/n-well | `ss`/125 °C | 2.973e-18 | 0.148425 `sf`/−40 °C | `sf`/125 °C | -1.191 | -0.93707 `sf`/−40 °C |
| `ja_tgn_m_pma` | n+/p-substrate | `fs`/125 °C | 3.731e-18 | 6.39564e-17 `ss`/−40 °C | `fs`/125 °C | -0.0001744 | 0.277253 `ss`/−40 °C |
| `ja_tg_m_pmb` | p+/n-well | `fs`/125 °C | 4.891e-18 | 0.148384 `sf`/−40 °C | `sf`/125 °C | -1.191 | -1.0465 `sf`/−40 °C |
| `ja_tgn_m_pmb` | n+/p-substrate | `ff`/125 °C | 1.435e-19 | 6.39564e-17 `ss`/−40 °C | `fs`/125 °C | -0.0001744 | 0.278119 `ss`/−40 °C |
| `ja_tg_e_xpa` | p+/n-well | `ss`/125 °C | 0.02425 | 0.360542 `ss`/−40 °C | `fs`/125 °C | 0.1314 | 0.121247 `tt`/125 °C |
| `ja_tgn_e_xpa` | n+/p-substrate | `fs`/125 °C | 7.607e-19 | 4.01096e-18 `sf`/125 °C | `fs`/125 °C | -1.183 | -1.19663 `tt`/125 °C |
| `ja_tg_e_xpb` | p+/n-well | `ss`/125 °C | 0.02425 | 0.360526 `ss`/−40 °C | `fs`/125 °C | 0.1314 | 0.121247 `tt`/125 °C |
| `ja_tgn_e_xpb` | n+/p-substrate | `fs`/125 °C | -1.206e-18 | 1.82331e-18 `sf`/125 °C | `fs`/125 °C | -1.183 | -1.19663 `tt`/125 °C |
| `ja_tg_e_pea` | p+/n-well | `tt`/125 °C | 2.687e-18 | 0.119981 `sf`/−40 °C | `sf`/125 °C | -1.155 | -1.05094 `ss`/−40 °C |
| `ja_tgn_e_pea` | n+/p-substrate | `fs`/125 °C | 4.178e-19 | 1.36111e-18 `fs`/−40 °C | `fs`/125 °C | -0.0005395 | 0.291249 `ss`/−40 °C |
| `ja_tg_e_peb` | p+/n-well | `fs`/125 °C | 2.203e-18 | 0.119992 `sf`/−40 °C | `sf`/125 °C | -1.155 | -1.05094 `ss`/−40 °C |
| `ja_tgn_e_peb` | n+/p-substrate | `tt`/125 °C | -1.354e-19 | 4.37178e-20 `sf`/−40 °C | `fs`/125 °C | -0.0005395 | 0.291251 `ss`/−40 °C |
| `ja_ntg_nm_gna` | p+/n-well | `ss`/125 °C | 0.02552 | 0.253724 `sf`/−40 °C | `sf`/125 °C | 0.02314 | 0.521521 `ss`/−40 °C |
| `ja_ntgn_nm_gna` | n+/p-substrate | `fs`/125 °C | 3.444e-18 | 5.09389e-16 `ss`/−40 °C | `sf`/125 °C | -0.0004333 | -0.0169704 `ss`/125 °C |
| `ja_ntg_nm_gnb` | p+/n-well | `ss`/125 °C | 0.02552 | 0.253724 `sf`/−40 °C | `sf`/125 °C | 0.02314 | 0.514604 `ss`/−40 °C |
| `ja_ntgn_nm_gnb` | n+/p-substrate | `ff`/125 °C | 2.799e-18 | 5.09389e-16 `ss`/−40 °C | `sf`/125 °C | -0.0004333 | 0.255389 `sf`/−40 °C |
| `ja_ntg_nm_nma` | p+/n-well | `ff`/125 °C | 3.239e-18 | 2.00629e-16 `ss`/−40 °C | `sf`/125 °C | -6.266e-05 | 0.427835 `ss`/−40 °C |
| `ja_ntgn_nm_nma` | n+/p-substrate | `fs`/125 °C | 8.273e-18 | 5.11228e-17 `ss`/−40 °C | `fs`/125 °C | -0.0002306 | 0.0194483 `sf`/−40 °C |
| `ja_ntg_nm_nmb` | p+/n-well | `fs`/125 °C | 7.549e-18 | 2.00629e-16 `ss`/−40 °C | `sf`/125 °C | -6.266e-05 | 0.389106 `ss`/−40 °C |
| `ja_ntgn_nm_nmb` | n+/p-substrate | `ff`/125 °C | 2.331e-18 | 5.11228e-17 `ss`/−40 °C | `fs`/125 °C | -0.0002306 | 0.0431189 `sf`/−40 °C |
| `ja_ntg_nx_xna` | p+/n-well | `ss`/125 °C | 0.02419 | 0.369842 `sf`/−40 °C | `sf`/125 °C | 0.0259 | 0.490254 `ss`/−40 °C |
| `ja_ntgn_nx_xna` | n+/p-substrate | `fs`/125 °C | 4.437e-19 | 1.21864e-18 `sf`/125 °C | `sf`/125 °C | -0.002566 | 0.0401795 `sf`/−40 °C |
| `ja_ntg_nx_xnb` | p+/n-well | `ss`/125 °C | 0.02419 | 0.369844 `sf`/−40 °C | `sf`/125 °C | 0.0259 | 0.484308 `ss`/−40 °C |
| `ja_ntgn_nx_xnb` | n+/p-substrate | `tt`/125 °C | 9.492e-19 | 3.16914e-19 `ff`/−40 °C | `sf`/125 °C | -0.002566 | 0.196259 `sf`/−40 °C |
| `ja_ntg_nx_nea` | p+/n-well | `ff`/125 °C | 3.166e-18 | 2.15998e-18 `sf`/125 °C | `sf`/125 °C | -0.0001592 | 0.483345 `ss`/−40 °C |
| `ja_ntgn_nx_nea` | n+/p-substrate | `fs`/125 °C | 5.477e-19 | 5.5612e-18 `ff`/−40 °C | `fs`/125 °C | -0.0007582 | 0.244117 `ff`/−40 °C |
| `ja_ntg_nx_neb` | p+/n-well | `fs`/125 °C | 2.037e-18 | 1.28836e-18 `fs`/−40 °C | `sf`/125 °C | -0.0001592 | 0.474695 `ss`/−40 °C |
| `ja_ntgn_nx_neb` | n+/p-substrate | `fs`/125 °C | 6.953e-19 | 3.84314e-18 `ff`/−40 °C | `fs`/125 °C | -0.0007582 | 0.244216 `ff`/−40 °C |
| `ja_pwm_vccd` | p+/n-well | `fs`/125 °C | 3.497e-18 | 3.76421e-16 `ss`/−40 °C | `sf`/125 °C | -1.25 | -1.24993 `sf`/−40 °C |
| `ja_gim_pwm` | p+/n-well | `ff`/125 °C | 4.526e-18 | 2.55964e-06 `sf`/−40 °C | `fs`/125 °C | -7.714e-07 | 0.000165285 `fs`/−40 °C |
| `ja_gim_nsub` | n+/p-substrate | `fs`/125 °C | 5.257e-18 | 1.88359e-16 `ss`/−40 °C | `sf`/125 °C | -1.25 | -1.24992 `sf`/−40 °C |
| `ja_pwm_nwsub` | n-well/p-substrate | `fs`/125 °C | 3.497e-18 | 3.76421e-16 `ss`/−40 °C | `sf`/125 °C | -1.25 | -1.24993 `sf`/−40 °C |
| `ja_pwe_vccd` | p+/n-well | `tt`/125 °C | 1.407e-18 | 2.57196e-19 `sf`/125 °C | `sf`/125 °C | -1.25 | -1.24999 `tt`/125 °C |
| `ja_gie_pwe` | p+/n-well | `tt`/125 °C | 3.163e-18 | 7.89839e-18 `sf`/125 °C | `fs`/125 °C | -7.715e-07 | 4.99617e-06 `sf`/−40 °C |
| `ja_gie_nsub` | n+/p-substrate | `fs`/125 °C | 5.689e-20 | 9.46198e-20 `fs`/−40 °C | `sf`/125 °C | -1.25 | -1.24998 `tt`/125 °C |
| `ja_pwe_nwsub` | n-well/p-substrate | `tt`/125 °C | 1.407e-18 | 2.57196e-19 `sf`/125 °C | `sf`/125 °C | -1.25 | -1.24999 `tt`/125 °C |
| `ja_pwn_vccd` | p+/n-well | `fs`/125 °C | 6.472e-18 | 2.51752e-16 `ss`/−40 °C | `sf`/125 °C | -0.0003379 | 0.0803201 `ss`/−40 °C |
| `ja_gin_pwn` | p+/n-well | `ff`/125 °C | 4.363e-18 | 1.25892e-16 `ss`/−40 °C | `fs`/125 °C | -1.164e-06 | -1.7805e-07 `fs`/−40 °C |
| `ja_gin_nsub` | n+/p-substrate | `fs`/125 °C | 3.036e-18 | 1.2586e-16 `ss`/−40 °C | `sf`/125 °C | -1.587e-07 | 0.10731 `ss`/−40 °C |
| `ja_pwn_nwsub` | n-well/p-substrate | `fs`/125 °C | 6.472e-18 | 2.51752e-16 `ss`/−40 °C | `sf`/125 °C | -0.0003379 | 0.0803201 `ss`/−40 °C |
| `ja_pwx_vccd` | p+/n-well | `fs`/125 °C | 2.733e-18 | 1.1999e-18 `ff`/−40 °C | `sf`/125 °C | -0.002181 | 0.111976 `ss`/−40 °C |
| `ja_gix_pwx` | p+/n-well | `ff`/125 °C | 2.252e-18 | 4.33446e-18 `sf`/125 °C | `fs`/125 °C | -1.078e-06 | 0.000824621 `tt`/−40 °C |
| `ja_gix_nsub` | n+/p-substrate | `fs`/125 °C | 3.08e-18 | 1.12118e-102 `ss`/−40 °C | `sf`/125 °C | -1.022e-06 | 0.19921 `ss`/−40 °C |
| `ja_pwx_nwsub` | n-well/p-substrate | `fs`/125 °C | 2.733e-18 | 1.1999e-18 `ff`/−40 °C | `sf`/125 °C | -0.002181 | 0.111976 `ss`/−40 °C |
<!-- p4a_binding_corners.py:end -->

### P4 pad current at the 2.40 V endpoint (issue #277 review)

At `fs`/125 °C with both supplies at 0 V and both pads driven to 2.40 V,
PADP and PADN each draw **31.0905 µA**. This equals each pad's maximum over
the 0–2.40 V common-mode sweep at this corner. The peak in the complementary
sweep is a separate measurement, 286.10 µA at `fs`/125 °C.
[Single-corner endpoint report](results/issue-277/report-sweep-a-fs-2v4.json.gz)

The local ngspice 47 run used the committed Sweep A request restricted to
`fs`/125 °C and the pinned sky130A models. It reproduced all 210 fleet
readings and statuses. Three diagnostic cards select the final sample
of the 10 mV grid and record its voltage and both pad currents.

```spice
.meas dc endpoint_v MIN v(psrc) FROM=2.395 TO=2.405
.meas dc ipadp_at_2v4 MAX i(vamp) FROM=2.395 TO=2.405
.meas dc ipadn_at_2v4 MAX i(vamn) FROM=2.395 TO=2.405
```

For comparison, TI specifies power-off output current at 2.4 V as ±1 µA
for the SN65LVDS31 and ±4 µA for the SN55LVDS31, each over its rated
temperature range. The DS90LV047A specifies ±20 µA at 0 or 3.6 V through
85 °C. Neither test covers the complementary-pad sweep at 125 °C. Row P4
continues to fail its own ±20 µA limit.
[TI SN65LVDS31 / SN55LVDS31](https://www.ti.com/lit/ds/symlink/sn65lvds31.pdf) ·
[TI DS90LV047A](https://www.ti.com/lit/ds/symlink/ds90lv047a.pdf)

## Addendum 2026-12-07 — row P4c: reverse standoff of the pad junctions, read per device (issue #278, `DR-013` proposed)

**Append-only; rows P4, P4a and P4b unchanged.** Everything above stays as
written. This section records a new bench and its first grid: one operating
point at the P4 stimulus's endpoint that reads each pad-facing junction's
current to the grounded substrate from the device's own simulator quantities.
It changes no verdict, limit or request of rows P4–P4b and no `spec/` row
text. Row P4c is **proposed without an operator ruling** (`DR-013`).

### Verdict in one paragraph

Row P4c **passes at 8 of the 10 units and fails at none**. Every graded
reading at the two remaining units is inside its limit; those units
(`sf`/125 °C and `ss`/125 °C) are `inconclusive` only because ngspice
printed *Dynamic gmin stepping failed* on its way to the operating point
and this bench's standing policy (`fail_on_diagnostic: nonconvergence`)
refuses to grade such a unit. The report status is therefore
`inconclusive`. The worst junction current is 664 pA (`XMESD`, `fs`/125 °C)
against the ±1 µA limit, 1506× below it. The per-device sum reproduces the
pad ammeter to within 0.75 pA at every unit, so the readings are an
attribution of the measured pad current rather than model-internal numbers.
The pad junctions to substrate carry between 0.004 % and 0.19 % of the pad
current; the rest is PMOS leakage, which row P4 grades.

### What the bench is (relative to `d6b3ee5`)

Four new files in `sim/unpowered-pad/`, and no change to any existing bench:

- `tb_standoff.spice` includes the shared core `tb_unpowered.spice`, so the
  DUT is the committed top level as netlisted, holds the three rails at 0 V
  and both pads of the pair at 2.4 V. That is the endpoint of row P4's
  Sweep A and the largest reverse bias a pad junction sees while unpowered;
  each of these junctions is reverse-biased by V_pad − V(VSSIO) alone, so
  Sweep B's differential pattern (0.9–1.6 V) cannot bias one further. One
  operating point, not a sweep.
- `request-standoff.json` is rendered by `gen_standoff.py` from one device
  table and is graded at row P4c. Twelve graded readings `ir_*` are the
  junction currents, positive when reverse, each bounded to ±1 µA both
  ways: the `XMSNA`/`XMSNB` drains in the four slices, `XMESD` and `XD1` on
  each pad. `−ibd` reads a MOSFET's drain junction and `−id` the diode.
  Two more graded readings, `ires_p`/`ires_n`, are the pad ammeter minus the
  sum of every device's pad-side terminal current, bounded to ±100 pA.
  Ungraded support readings give each device's whole pad current (`it_*`),
  the junctions' share of the pad current (`insub_*`), the PMOS share per
  slice side (`ipmos_*`) and the pad and gate voltages.
- `test_gen_standoff.py` expands `design/lvds_tx_analog.spice` independently
  of the generator and fails when the device table and the netlist disagree
  about which devices have a current-carrying terminal on a pad. The netlist
  has 62 pad attachments: the 52 in the table, 8 gate-only (`XMWVA`/`XMWVB`)
  and the 2 CM-sense resistors.

The row, its limit and the limit's basis are `DR-013`.

### Provenance

| Field | Value |
|---|---|
| Repo base commit | `d6b3ee5` (merge of #265). The requests of rows P4–P4b are unchanged |
| Request sha256[:16] | `09362f03b3f23063` (`request-standoff.json`, as rendered by `gen_standoff.py`) |
| Design netlist sha256 | `4acd14d642313a0e54a986801f776abf8617e2f8f8707a85ede738d54aa60c4f` (`design/lvds_tx_analog.spice`; unchanged) |
| Testbench sha256s | `tb_standoff.spice` `fbc959e3…d6cee74`; `tb_unpowered.spice` `80edfed1…91d0974` (the shared core, unchanged) |
| PDK / models | sky130A open_pdks `f6eeac7dad085ffcc829ccfd721f7b4ce39edcf7`; `sky130.lib.spice` `17c208a6…e075f64`; 319 staged model inputs (`models_staged: true`) |
| Client | `klt 0.10.0` (PyPI, run as `uvx --from "klayout-tools==0.10.0" klt …`, for the submit and the attach alike; klayout module 0.30.14). Not the repo's 0.9.1 attest pin: see tool notes |
| Engine | ngspice-47 on the batch fleet, binary sha256 `e12148baf532d879d2e2053cecc5b498680bd4156a0dc3f69ce4f83e741e1314`, banner build of 2026-11-13 23:19:32 UTC. Runner klt 0.10.0, `runner_compatibility: match` |
| Jobs | `klt-sim-e1ce88de50d5` (`c7i.4xlarge`, Spot, 36 s; launched 2026-12-07 23:11:38 UTC, terminal 23:12:50 UTC; fleet job state `failed`, the verdict's exit code 4, not a crash). 10 units, 480 of 480 declared values returned; `node_voltage_bounds` (±3.63 V) never tripped |
| Results | `results/issue-278/report-standoff.json.gz` and `request-standoff/batch-receipt.json` (the launch receipt, `state: null`) |
| Corner grid | `tt`/`sf`/`ff`/`ss`/`fs` × −40 / 125 °C, rails at 0 V, both pads at 2.4 V |

### Local probes (host rule; run before the grid)

Single decks and one single-corner `klt sim` on this host's ngspice-47
(`39ca1adb…`, the digest this record printed for the fleet until today):

- **Per-terminal currents.** Each device class on a standalone deck with a
  0 V ammeter in every lead. At 0.93 mA of channel current the drain ammeter
  minus `id − ibd` equals `isub` to all eight printed digits, the source
  ammeter equals `−id − ibs`, and the diode's cathode ammeter equals `−id`
  exactly. The PMOS forms (`id − ibd` with the pad at the drain, `id − ibs`
  with it at the source) match their ammeters to the printed digits with
  `isub` present at 1e-12 A. The unit-device readings these decks give are
  the grid's: `XMSNA` 2.257364e-11 A per unit at tt/125 °C is `ir_e0_a`
  there, and 11× it is `ir_main_a`.
- **Breakdown is not evaluated for the MOS junctions.** The bins the devices
  use are `nfet_01v8` `.71` (`XMSNA` geometry) and `esd_nfet_g5v0d10v5` `.2`
  (`XMESD` geometry). With `bvs`, then `bvd`, forced to 3 V on the live bin,
  the drain-junction current of a 0–8 V sweep is bit-identical to the
  model's at every point (tt, 125 °C, gate and source at 0 V). The diode
  does break down where its model says: 84 pA flat to 11 V, then 2.0 nA at
  12.0 V, 1.7 µA at 12.25 V and 0.99 mA at 12.5 V, against `bv = 12.636 V`.
- **The operating point on this host.** A single-corner scratch copy of the
  request (tt/125 °C, `--backend local`, klt 0.9.1) grades `pass` with all
  48 values; all 48 are bit-identical to the fleet's `tt`/125 °C unit.
- **The closure is for this operating point.** With one pad at 1.0 V the
  CM-sense path pad → `VCMS` → pad carries 1.896e-4 A and the gate-tracking
  and well-switch PMOS on the low pad run source-drain reversed, so the sum
  then misses the pad N ammeter by more than 0.8 mA. The bench therefore
  does not serve the differential pattern, and the resistors are not in the
  sum.

### Junction current per device

Reverse current of each pad-facing junction to the grounded substrate, pA,
positive when reverse-biased (`ir_*`). The two pads' readings are
bit-identical at every unit, so one row serves both. Units marked * are the
ones the bench grades `inconclusive`; their readings are inside the limit.

| Junction | tt/−40 | tt/125 | sf/−40 | sf/125 | ff/−40 | ff/125 | ss/−40 | ss/125 | fs/−40 | fs/125 | Worst | Limit |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| `XMSNA`/`XMSNB`, main slice (`m` = 11) | 26.4 | 248.3 | 26.4 | 238.7 * | 26.4 | 241.6 | 26.4 | 255 * | 26.4 | 257.9 | 257.9 at fs/125 | ±1e6 |
| `XMSNA`/`XMSNB`, `e0`, `e1a`, `e1b` (`m` = 1) | 2.4 | 22.57 | 2.4 | 21.7 * | 2.4 | 21.96 | 2.4 | 23.19 * | 2.4 | 23.45 | 23.45 at fs/125 | ±1e6 |
| `XMESD` (`m` = 4) | 9.6 | 663.4 | 9.6 | 662.7 * | 9.6 | 662.9 | 9.6 | 663.9 * | 9.6 | 664.1 | 664.1 at fs/125 | ±1e6 |
| `XD1` | 2.4 | 83.65 | 2.4 | 83.65 * | 2.4 | 83.65 | 2.4 | 83.65 * | 2.4 | 83.65 | 83.65 at tt/125 | ±1e6 |

- **Largest reading:** `XMESD`, 664.1 pA at `fs`/125 °C, 0.066 % of the
  limit. The widest switch (`XMSNA`/`XMSNB` of the main slice, 11 unit
  devices) reads 257.9 pA at its worst; one unit device of the `e` slices
  23.45 pA; the diode 83.65 pA at every 125 °C unit.
- **The −40 °C readings are the solver's floor, and upper bounds.** Every
  junction reads 2.4 pA per unit device there: 26.4 pA for the `m` = 11
  switch, 9.6 pA for the `m` = 4 clamp, 2.4 pA for the others. That is
  ngspice's default `gmin` of 1e-12 S across the junction times 2.4 V.
  Below it the solver cannot resolve a reverse current. The floor is more than
  five orders under the limit, so it neither hides nor manufactures a pass.
- **Whole pad current of the same devices (`it_*`).** `XMSNA`/`XMSNB` draw
  their junction current plus a channel current: within 7 pA at eight units,
  127 pA at `ff`/125 °C and 366 pA in the main slice at `sf`/125 °C.
  `XMESD`, its gate at VSSIO and its drain at 2.4 V, draws 1.02–2.41 nA at
  125 °C, of which its junction is 0.66 nA. All of it is inside row P4c's
  per-device bound.

### Pad-current decomposition (pad P; pad N is the same to 2e-7)

| Unit | Status | Pad current (µA) | Junctions to substrate (pA) | Their share | PMOS (µA) |
|---|---|---|---|---|---|
| tt/−40 | pass | 0.54309 | 45.6 | 0.0084 % | 0.54305 |
| tt/125 | pass | 3.7225 | 1829 | 0.0491 % | 3.7206 |
| sf/−40 | pass | 0.20854 | 45.61 | 0.0219 % | 0.20849 |
| sf/125 | inconclusive | 1.7609 | 3265 | 0.1854 % | 1.7576 |
| ff/−40 | pass | 1.0594 | 45.6 | 0.0043 % | 1.0594 |
| ff/125 | pass | 15.66 | 2539 | 0.0162 % | 15.658 |
| ss/−40 | pass | 0.25411 | 45.6 | 0.0179 % | 0.25406 |
| ss/125 | inconclusive | 1.4854 | 1525 | 0.1027 % | 1.4839 |
| fs/−40 | pass | 1.26 | 45.6 | 0.0036 % | 1.26 |
| fs/125 | pass | 31.091 | 1428 | 0.0046 % | 31.089 |

The twelve junctions row P4c binds carry `insub`: 45.6 pA at −40 °C (the
floor: 19 unit devices at 2.4 pA) and 1.43–3.27 nA at 125 °C. That is 0.004 %
to 0.19 % of a pad current that row P4 grades at 0.21–31.1 µA. The rest is
PMOS leakage, and the main slice is most of it (23.3 µA of 31.1 µA at
`fs`/125 °C). Row P4's misses were never the n+ junctions.

### Closure

| Unit | `ires_p` (pA) | `ires_n` (pA) | Larger, as a share of the pad current |
|---|---|---|---|
| tt/−40 | -0.208 | -0.255 | 4.7e-07 |
| tt/125 | -0.483 | -0.272 | 1.3e-07 |
| sf/−40 | -0.232 | -0.212 | 1.1e-06 |
| sf/125 * | -0.724 | -0.712 | 4.1e-07 |
| ff/−40 | -0.132 | -0.168 | 1.6e-07 |
| ff/125 | -0.661 | -0.706 | 4.5e-08 |
| ss/−40 | -0.292 | -0.349 | 1.4e-06 |
| ss/125 * | -0.588 | -0.580 | 4.0e-07 |
| fs/−40 | -0.492 | -0.586 | 4.6e-07 |
| fs/125 | -0.661 | -0.745 | 2.4e-08 |

The sum of the per-device pad currents reproduces each ammeter to within
0.745 pA (limit ±100 pA; 0.75 % of it) and to within 1.4e-6 of the pad
current. At the two `inconclusive` units the residual is the same size as
at the graded ones, 0.6–0.7 pA, which is evidence that their operating
points satisfy Kirchhoff's law as well as the graded units' do; it is not a
grade, and the units stay `inconclusive`.

### Cross-check: the operating point is the P4 sweep's endpoint

Sweep A's `ipadp_max` in the committed #262 baseline (`results/issue-262/`)
against this bench's `ipadp`, both in µA:

| Unit | Row P4c `ipadp` | Status | Sweep A `ipadp_max` | Status | Difference |
|---|---|---|---|---|---|
| tt/−40 | 0.54309 | pass | 1.0142 | inconclusive | -4.6e-01 |
| tt/125 | 3.7225 | pass | 3.7225 | pass | -8.1e-07 |
| sf/−40 | 0.20854 | pass | 0.20854 | inconclusive | -9.6e-07 |
| sf/125 | 1.7609 | inconclusive | 1.7609 | inconclusive | +2.3e-06 |
| ff/−40 | 1.0594 | pass | 1.0595 | inconclusive | -2.8e-06 |
| ff/125 | 15.66 | pass | 15.66 | pass | +1.3e-06 |
| ss/−40 | 0.25411 | pass | 0.44094 | inconclusive | -4.2e-01 |
| ss/125 | 1.4854 | inconclusive | 1.4854 | inconclusive | -2.7e-06 |
| fs/−40 | 1.26 | pass | 1.26 | inconclusive | +3.6e-05 |
| fs/125 | 31.091 | pass | 31.091 | fail | +1.3e-06 |

At eight units the operating point's pad current equals the sweep's
endpoint to within 3.6e-5, including both units this bench grades
`inconclusive` and the `fs`/125 °C unit where row P4 fails (31.09 µA). At
the other two, `tt`/−40 °C and `ss`/−40 °C, the sweep units are themselves
`inconclusive`, their sweep stops on a non-converged cold start (the #262
addendum above), and `ipadp_max` reads 1.9× and 1.7× this bench's value;
there the operating point closes to within 0.35 pA. The sweep and the
operating point are the same circuit at 2.4 V wherever the sweep converges.

### Verdicts

| Bench | Pass | Fail | Inconclusive | Aggregate |
|---|---|---|---|---|
| Row P4c, standoff operating point | 8 | 0 | 2 | `inconclusive` |

Graded readings, worst over the grid: `ir_esd_*` 6.64097e-10 A at `fs`/125 °C
(margin 9.993e-07 A); `ir_main_*` 2.579316e-10 A; `ires_n` −7.44707e-13 A
at `fs`/125 °C (margin 9.926e-11 A). No graded reading is outside its limit
at any unit.

### What this bench does not show

- **Margin to breakdown.** The simulator evaluates no reverse breakdown for
  the MOS junctions (local probes above), so the grid shows leakage at
  2.4 V, not how far 2.4 V is from breakdown. That margin rests on the
  breakdown voltages the PDK models state, with the qualifications
  `DR-013` records. Snapback of `XMESD` is not modelled at all.
- **Anything about the differential pattern**, and anything below the
  2.4 pA-per-device solver floor at −40 °C.
- **Post-layout.** The currents depend on the junction areas and perimeters
  as netlisted; no extracted netlist was run.

### Tool notes

- **The fleet runner now refuses the repo's attest pin.** The runner is klt
  0.10.0; a 0.9.1 client's job is refused before any unit runs
  (`klt-sim-6452c6f0981a`: 10 units `batch_job_failed`, job command exit 87,
  14 s, *the fleet runner runs klt 0.10.0 but the submitting client is
  0.9.1*). The #262 addendum recorded the mirror image the same morning, a
  0.9.0 runner refusing 0.10.x clients (klayout-tools#4211). This run used
  `klt 0.10.0` for the client, matching the runner; the 0.9.1 pin remains
  the right client for `klt signoff` and ran this host's local probe.
- **Fleet engine.** The runner image changed with it: the fleet's ngspice
  binary is now `e12148ba…`, not this host's `39ca1adb…`. The banners are
  identical and the two binaries agree to every printed digit on this deck
  at tt/125 °C (48 of 48 values).
- **`options.ngspice_init` is unverified by the runner** (warning
  `batch_ngspice_init_unverified`). No unit hit the wrong-bin abort of
  finding F6, and the fleet's values equal this host's, where `set
  wnflag=1` was in effect, so the flag was applied.
- **Submission.** A blocking run was cut by a tool time limit while the
  fleet refused its launch; its job `klt-sim-6ac4e9dcf0b0` was uploaded but
  never launched (no instance booted in 45 minutes) and ran nothing. The
  recorded job was then sent `--submit-only --wait-for-capacity 480` and
  collected with `--attach`, the flow that survives a short-lived client.
  Its launch succeeded at once; the recorded report has no
  `client_submitted_at`, and the receipt carries `launched_at`.
- **`dc_homotopy_recovery`** (informational) at eight units: dynamic gmin
  stepping at six, true gmin stepping after dynamic failed at the two
  `inconclusive` units. `tt`/−40 °C and `fs`/125 °C converged directly.
- Reproduce: `PDK_ROOT=~/.ciel PDK=sky130A uvx --from "klayout-tools==0.10.0"
  klt sim sim/unpowered-pad/request-standoff.json --backend batch
  --wait-for-capacity 600 -o <outdir> --format json > report.json`; exit 4
  (`inconclusive`) is the expected code while two units carry the
  `nonconvergence` diagnostic. Re-derive every table here from the committed
  report: read `corners[].measurements[]` by `corner_id` and `name`.

## Addendum 2026-11-21 — branch-current trace and 10× sense impedance (issue #177)

**Simulated, not measured; graded against the PROPOSED rows.** The runs below compare the #175
F3 baseline (`45ebd2d3`) with the sense-resistor change as simulated that day.
Its netlists, benches and requests are archived, at their repo-relative paths,
under `results/issue-177/inputs/`. Use those copies to reproduce the benches,
trace subcircuits and input hashes. (The branch was rebuilt as a single commit
before merge, so this record cites files rather than its intermediate commits.)
The merged design also includes the later #178 and #202 changes documented above.
The table values apply to the simulated revisions. Nothing
in `spec/` or any DR was edited; the sense-resistor length is a design-source
sizing the `design/README.md` left explicitly unsized ("the sense resistors …
are unsized"), so this addendum needs no decision record.

**What changed in the netlist.** Exactly two cards, `XRS1`/`XRS2`
(`res_high_po_1p41`, `VCMS`–`OUTP`/`OUTN`): `L=15` → `L=150`, i.e. each sense
resistor is nominally 3.71 kΩ → 34.76 kΩ from the zero-variation model
terms (`rbody = L × 230.05 Ω` plus one 254.77 Ω end term, before
voltage and temperature corrections). The pair goes from 7.41 kΩ to 69.52 kΩ. The joined-card diff of
`design/driver/driver.spice` and `design/lvds_tx_analog.spice` against `45ebd2d3`
is those two cards and nothing else (the raw textual diff is xschem
continuation-line reflow); netlists regenerated with the pinned
`klt netlist` (klayout-tools 0.8.0 via `uvx`, `--rcfile design/xschemrc
--block`), schematic edit in `design/driver/driver.sch` only.

### Instrumentation: ammetered copies of the committed subckts

ngspice device-current vectors (`@r.…[i]`, `@m.…[id]`) cannot be saved through
`klt sim` today — a netlist `.save` card is dropped under the generated
`.control`, `options.ngspice_init` is a `.spiceinit` and runs before deck load,
and a bench-authored `.control` save is clobbered by the runner's `save all`.
Filed as `2AMLogic/klayout-tools` **#7067**. The trace therefore uses
bench-side instrumentation instead: `trace_i.spice` re-declares `pad_cell`,
`drv_slice`, `driver` and `lvds_tx_analog` as `*_i` copies (committed netlists
`.include`d verbatim; each copy inserts 0 V ammeters in series with selected
branches and changes nothing else), `tb_unpowered_i.spice` is `tb_unpowered.spice`
with the DUT swapped for `lvds_tx_analog_i`, and `tb_trace_{a,b}.spice` are the
sweep benches including that file. Ammeter sign: positive = current out of the
pad-side node into the branch. A 0 V source is a short at DC, so per-pad KCL is
`i(vamp) = Σ i(vbr_*)`; it closes to ≤ 0.4 nA at every traced point.

**One lesson worth recording.** Ammeters that split *rail* nets (slice `VCCD`
ports, driver `VCCD`/`VDDIO` ports) changed ngspice's gmin-stepping path on
this multistable circuit: the fs/125 °C Sweep B solve landed on a different,
symmetric ±163 µA solution instead of the committed bench's +288/−125 µA. With
pad-branch ammeters only (no rail-node renames), the instrumented bench
reproduces the committed bench's max/min to every reported digit. The trace
files keep the pad-branch set only, and the header of `trace_i.spice` documents
why. Rail attribution comes from the committed top-level rail ammeters.

### Provenance

| Field | Value |
|---|---|
| Repo base commit | `45ebd2d3db8579d3f9ca1d825d7224bc2f4891d7` (pre-change) / `45ebd2d3` + this change |
| PDK | sky130A, pinned install (`~/.ciel`), model library sha256 `17c208a6…5f64` (unchanged from every prior addendum) |
| Design netlist sha256 | pre `1885eec5…26032` (= the #175 pin) / post `cfd5ce9c6d876273…` |
| Testbench sha256s | `tb_unpowered.spice` `5a5923ef…` (unchanged, #175 pin); trace: `tb_unpowered_i` `ac799d8d…`, `trace_i` pre `f6e62673…` / post `eea236fc…`, `tb_trace_a` `054dde1e…`, `tb_trace_b` `bd8fdeb2…` |
| Client / engine | klt 0.9.3.dev2575; ngspice-47 on the batch fleet (same engine build family as every prior addendum) |
| Jobs (batch) | pre-change trace: `klt-sim-0752ccf66942` (A), `klt-sim-51845e2489dc` (B); re-runs: `klt-sim-e8ceb178f9c5` (Sweep A), `klt-sim-232404813da0` (Sweep B), `klt-sim-74322253f5db` (trace A), `klt-sim-ca5045ebdbdd` (trace B) |
| Jobs (powered) | `klt-sim-8a92b777cd0e` (`sim/driver-dc`, 75 G75 conditions) |
| Artifacts | `results/issue-177/{sweep-a,sweep-b,trace-a,trace-b}/` (post-change) and `results/issue-177/trace/request-trace-{a,b}/` (pre-change trace); each directory carries `summary-*.json`, `report-*.json.gz` and the batch receipt with the job identity. The #175 baseline `results/issue-167-f3/` is untouched |

### A/B anchors — instrumented trace benches vs the committed benches

Anchors compared per corner: max/min of each pad current over the identical
sweep, plus `vcms`. At every **converged** corner and every anchor above the
1 nA numerical floor, the trace bench reproduces the committed bench to the
committed run's printed digits, before the change (vs `issue-167-f3`) and
after (vs `issue-177/sweep-*`). Differences appear only at inconclusive
(gmin-failed) corners and at pA-scale numerical zeros, where neither run's
solve is trusted — the same rule the base record uses to exclude values.

- before sweep A: 12 trusted anchors compared, mismatches: 0
- before sweep B: 40 trusted anchors compared, mismatches: 0
- after sweep A: 12 trusted anchors compared, mismatches: 0
- after sweep B: 40 trusted anchors compared, mismatches: 0

### The trace, before the change — three mechanisms, one dead end

Branch currents at the traced points, out-of-pad positive; KCL closes at each
(`Σ i(vbr_*) = i(vamp)` to ≤ 0.4 nA).

**Sweep B, fs/125 °C, historical interior samples (1.595 V and 0.905 V):**

| branch (per pad P) | @1.595 V | @0.905 V |
|---|---|---|
| `i(vamp)` (into pad) | +281.44 µA | −123.24 µA |
| XRS1 (sense, pad→VCMS) | +87.99 µA | −87.99 µA |
| XMSPA drains (4 slices) | +158.03 µA | +0.001 µA |
| XMWPA sources (4 slices) | +35.38 µA | −35.38 µA |
| pad-cell XD1 / XMESD | +0.0001 / +0.001 µA | ≈ 0 |
| rail returns | VDDIO +158.01, VSSIO 0.003, VCCD 0.18 µA | (pair totals, symmetric) |

**Sweep A, fs/125 °C, 2.395 V, per pad** (the 2.400 V peak is 40.93 µA).
`i(vamp)` is +40.5988 µA. XMSPA contributes +40.59336 µA per pad
(31.8972 µA from the main slice plus three emphasis slices at 2.89872 µA
each). The other readings are XMWPA
+0.002 µA, XRS 0.000 µA (both pads equal, no divider drop), XD1 +0.0001 µA,
XMESD +0.001 µA. Rail return: VDDIO +81.19 µA = both pads' XMSPA currents
exactly. **Attribution: 100 % of the hot residual is the XMSPA/XMSPB
pad-facing switch stack conducting to VDDIO** (pad → XMSPA channel/junction →
TOP → XMPS → VDDIO), corner- and temperature-scaled (fs 40.93, ff 18.03,
tt 2.29, ss 0.12, sf 0.20 µA). Ruled out, by measured branch current at the
same point: the sense network (0.000 µA — no common-mode drop in Sweep A), the
pad-cell ESD diode and XMESD (≤ 1 nA), the well-switch sources XMWPA/XMWPB
(≤ 2 nA), XMSNA/XMSNB (0.000 µA), the predriver and muxes (not pad-connected).

**Sweep B, ff/−40 °C (frozen leakage), @1.595 V:** `i(vamp)` +129.22 µA =
XRS1 +95.60 + XMWPA stack +33.49 (4 × 8.37) + XMSPA +0.13 + ESD ≈ 0. At
−40 °C the miss is **two pad-to-pad paths only**: the sense divider (95.60 µA
through 7.22 kΩ effective) and the well-switch pair XMWPA/XMWPB, whose gates
sit on VCCD = 0 V while their sources sit on the pads (VSG ≈ 1.25 V > |Vth|:
the DR-008 §1 well-tracking clamp is *on* unpowered and conducts pad → WELL →
pad, 8.4 µA per slice at −40 °C, 8.8 µA at 125 °C).

**Sense-network contribution (measured, not estimated):** 95.60 µA at ff/−40 °C
and 87.99 µA at fs/125 °C per pad at the sampled 0.690 V differential — the
issue's ~95 µA arithmetic confirmed at −40 °C and measured 8 % lower at 125 °C
(poly TC1 +514 ppm/°C raises R, and the divider's Thevenin offset shifts VCMS
a few mV off 1.25 V). Residual after the sense term: the XMWPA stack (every
corner) plus the hot-corner XMSPA→VDDIO path (125 °C units only, up to
158 µA at fs/125 °C, asymmetric: it appears at the high pad only).

### The change, and why the series switch lost

**Higher-impedance sense (taken):** one parameter per resistor, no new devices
to leak, no new floating nodes for F7 to feed on, and the powered CM loop's DC
regulation is provably insensitive to it (driver-dc below). The sense path's
unpowered contribution drops 9.4×: measured 87.99 → 9.35 µA at fs/125 °C and
95.60 → 10.22 µA at ff/−40 °C.

- *Series switch that opens when VCCD is low (rejected):* no gate drive exists
  in the unpowered state — a VCCD-referenced pfet gate is *on* exactly when it
  must be off (VSG = V_pad), a pad-referenced gate is never on when powered,
  and an nfet gate on VCCD leaves only ≈ 0.6 V of overdrive at VCMS ≈ 1.2 V,
  under a thick-oxide threshold. Building the DR-010 floating-well gate
  machinery into the sense path to solve this would add ~10 devices whose own
  125 °C leakage lands in the very path being protected, for a 9 µA residual
  benefit the impedance change achieves for free.

### Historical re-run verdicts on the 2026-11-21 inputs

Per-pad P4 verdicts computed as |i_pad| ≤ 20 µA on all four extrema; the
"baseline" column quotes the #175 worst |i_pad| and that run's *aggregate*
corner status (P4a/P4b rows included). The extrema come from the production
sweeps. The historical trace sampled inside the endpoints. The Σ branches /
PADP column compares the sum of the branch currents with the pad ammeter
at that same trace sample, both in µA.

#### Sweep B — 0 pass, 8 fail, 2 inconclusive (baseline: 0 pass, 8 fail, 2 inconclusive)

The proposed P4 limit is |i_pad| ≤ 20 µA per pad. The branch and rail
readings are at PADP = 1.595 V, PADN = 0.905 V, with current into a branch
positive (µA). At −40 °C the current is pad-to-pad (it returns through the partner pad's
ammeter), which is why the dominant-rail column reads ~0 there.

| Unit | P4 verdict | worst \|i_pad\| | baseline | limiting pad | XRS / XMSPA / XMWPA / ESD (µA) | Σ branches / PADP at sample (µA) | dominant rail at sample |
|---|---|---|---|---|---|---|---|
| `tt/-40C` | INC | 32.16 µA | 118.78 (inconclusive) | P@1.6 V | 10.22 / 0.00 / 21.44 / 0.0000 | 31.6635 / 31.6634 | VDDIO (0.00 µA) |
| `tt/125C` | FAIL | 59.43 µA | 139.21 (fail) | P@1.6 V | 9.35 / 24.77 / 23.83 / 0.0014 | 57.9443 / 57.9443 | VDDIO (24.74 µA) |
| `sf/-40C` | INC | 20.90 µA | 107.52 (inconclusive) | P@1.6 V | 10.22 / 0.00 / 10.32 / 0.0000 | 20.5411 / 20.5410 | VSSIO (0.00 µA) |
| `sf/125C` | FAIL | 25.06 µA | 104.83 (fail) | P@1.6 V | 9.35 / 1.10 / 14.21 / 0.0022 | 24.6565 / 24.6565 | VDDIO (1.08 µA) |
| `ff/-40C` | FAIL | 44.47 µA | 131.09 (fail) | P@1.6 V | 10.22 / 0.12 / 33.49 / 0.0000 | 43.8298 / 43.8297 | VDDIO (0.12 µA) |
| `ff/125C` | FAIL | 145.22 µA | 225.00 (fail) | P@1.6 V | 9.35 / 98.58 / 33.37 / 0.0018 | 141.3001 / 141.3000 | VDDIO (98.55 µA) |
| `ss/-40C` | FAIL | 22.84 µA | 109.46 (fail) | P@1.6 V | 10.22 / 0.00 / 12.24 / 0.0000 | 22.4604 / 22.4604 | VSSIO (0.00 µA) |
| `ss/125C` | FAIL | 29.00 µA | 108.78 (fail) | P@1.6 V | 9.35 / 3.52 / 15.61 / 0.0011 | 28.4815 / 28.4814 | VDDIO (3.51 µA) |
| `fs/-40C` | FAIL | 48.42 µA | 135.04 (fail) | P@1.6 V | 10.22 / 0.45 / 37.06 / 0.0000 | 47.7307 / 47.7306 | VDDIO (0.45 µA) |
| `fs/125C` | FAIL | 208.16 µA | 287.94 (fail) | P@1.6 V | 9.35 / 158.03 / 35.41 / 0.0010 | 202.7961 / 202.7960 | VDDIO (158.01 µA) |

Every unit improves (worst 287.94 → 208.16 µA; −40 °C units 107–135 → 21–48
µA; the change removes exactly the measured sense term, e.g. tt/125 °C
139.21 − 88.0 + 9.4 ≈ 60.6 vs measured 59.43), and **the row still fails at
every graded unit**: the sense network is no longer a dominant term, and the
remaining miss is owned by the two mechanisms below.

#### Sweep A — 3 pass, 1 fail, 6 inconclusive (baseline: identical; the change does not move Sweep A)

| Unit | P4 verdict | worst \|i_pad\| | baseline (µA and whole-unit verdict) | per pad at 2.395 V: XRS / XMSPA / XMWPA / ESD (µA) | Σ branches / PADP at sample (µA) | dominant rail at sample |
|---|---|---|---|---|---|---|
| `tt/-40C` | INC (val ≤ 20) | 0.59 µA | 0.54 (inconclusive) | 0.000 / 0.00 / 0.000 / 0.0000 | 0.0003 / 0.0003 | VDDIO (0.00 µA) |
| `tt/125C` | PASS | 2.29 µA | 2.29 (fail) | 0.000 / 2.27 / 0.003 / 0.0015 | 2.2755 / 2.2755 | VDDIO (4.54 µA) |
| `sf/-40C` | INC (val ≤ 20) | 0.03 µA | 0.14 (inconclusive) | 0.000 / 0.00 / 0.000 / 0.0000 | 0.0001 / 0.0001 | VDDIO (0.00 µA) |
| `sf/125C` | INC (val ≤ 20) | 0.20 µA | 0.20 (inconclusive) | 0.000 / 0.01 / 0.006 / 0.0025 | 0.0215 / 0.0215 | VDDIO (0.02 µA) |
| `ff/-40C` | INC (val ≤ 20) | 0.09 µA | 0.12 (inconclusive) | 0.000 / 0.02 / 0.000 / 0.0000 | 0.0208 / 0.0208 | VDDIO (0.04 µA) |
| `ff/125C` | PASS | 18.03 µA | 18.03 (fail) | 0.000 / 17.88 / 0.007 / 0.0021 | 17.8879 / 17.8878 | VDDIO (35.75 µA) |
| `ss/-40C` | INC (val ≤ 20) | 0.31 µA | 0.35 (inconclusive) | 0.000 / 0.00 / 0.000 / 0.0000 | 0.0002 / 0.0002 | VDDIO (0.00 µA) |
| `ss/125C` | PASS | 0.12 µA | 0.12 (fail) | 0.000 / 0.12 / 0.001 / 0.0012 | 0.1206 / 0.1206 | VDDIO (0.24 µA) |
| `fs/-40C` | INC (val ≤ 20) | 0.10 µA | 0.10 (inconclusive) | 0.000 / 0.10 / 0.000 / 0.0000 | 0.0990 / 0.0990 | VDDIO (0.20 µA) |
| `fs/125C` | FAIL | 40.93 µA | 40.93 (fail) | 0.000 / 40.59 / 0.004 / 0.0011 | 40.5988 / 40.5988 | VDDIO (81.19 µA) |

(The ten units are tt/sf/ff/ss/fs × −40/125 °C; `INC (val ≤ 20)` marks the
F7 gmin-inconclusive corners whose pad currents — excluded from trusted
ranges, as ever — are in family and below the limit. Per-pad values are
≤ 20 µA at every converged unit except fs/125 °C.) As the pre-change trace predicted — Sweep A's pads sit at the same
potential, so the sense divider carries no current — the numbers reproduce the
baseline to the reported digits. The hot-corner miss is the XMSPA stack (see
below), not the sense network, and is out of this change's reach.

### Explicitly unresolved after this change (not claimed fixed)

- **The hot-corner XMSPA/XMSPB stack (Sweep A fs/125 °C 40.93 µA; Sweep B
  125 °C up to 158 µA into the high pad).** Mechanism per the trace: pad →
  XMSPA → TOP → XMPS → VDDIO, temperature- and corner-scaled like a
  subthreshold path through the DR-008 gate-tracking arrangement's residual
  conduction. This is #174 item 2 territory (gate-tracking deadband and P4b
  residuals) → **#178**.
- **The XMWPA/XMWPB well-switch pad-to-pad path** (8.4–8.9 µA per slice, four
  slices, every corner including −40 °C). Unpowered conduction is the DR-008
  §1 well clamp doing its job with VCCD = 0 V; removing it means re-working the
  ratified tracking arrangement, which this issue does not touch → **#178**
  (with the deadband), flagged for the DR-008 owner.
- **F7 nonconvergence, unchanged** (`tt`, `sf` at −40 °C in both sweeps here;
  the same F7 pattern as #175) → **#176**. The two inconclusive Sweep B units'
  values are in family with their converged neighbours (32.16 and 20.90 µA,
  inside the converged −40 °C range 21–48 µA) but stay excluded and graded
  inconclusive. The 20.90 µA result uses the nominal resistor corner.
  Resistor process variation was not swept at this near-limit point. The pre-change trace additionally showed a *fourth* corner
  (`ss/-40C` Sweep B) gmin-failing where the committed bench converged —
  node-splitting sensitivity, consistent with F7's floating-node cause and
  worth #176's attention.
- **Powered timing/eye** (#179) and **layout** (#180): not re-run, not
  refreshed. In the pinned `res_typical__cap_typical.spice`, the area and
  sidewall coefficients are 0.106 fF/µm² and 0.0583 fF/µm. The
  `res_high_po_1p41` model divides both contributions equally between its
  terminals. Increasing length by 135 µm at 1.41 µm width adds
  (135 × 1.41 × 0.106 + 2 × 135 × 0.0583) / 2 ≈ **18.0 fF directly at
  each pad**. The other half is at VCMS. P1 still needs extracted pad
  capacitance including the routed resistors.

### Powered-mode regression: `sim/driver-dc`, 75 G75 conditions, batch

Same 24 conditions miss as the pre-change record (`results/issue-167-regression/`),
**identical miss set** — no new misses, no misses fixed at corner level.
E1 measurement-level misses improve slightly (30 → 28: two V_OD readings cross
their limit, consistent with the 10× weaker divider loading the pads'
differential less); E2 stays 52 measurement-misses over the same 7 conditions.
V_OS moves ≤ 1.22 mV anywhere on the grid (worst `v_os_0` at
fs/1.62 V/2.97 V/27 °C: 1.96726 → 1.96604 V), V_OD ≤ 4.52 mV. **The limiting
condition is unchanged: `fs`/VCCD 1.62 V/VDDIO 3.63 V/125 °C, `v_os_1`
2.5928 V** (was 2.5929 V) against the 1.375 V window top — the #166 V_OS
sizing miss, untouched by this change, as expected: a DC common-mode loop's
regulation does not depend on the sense divider's impedance, only the pads'
loading and the loop gain do, and both move it by ≤ 1.2 mV here.

The powered DC sweep does not exercise common-mode settling or loop stability
with the longer sense resistors. Those require a dynamic bench.

**Coordination with #166** (open, driver V_OD/V_OS sizing): **this change lands
first** — #166 was unclaimed when this addendum was written. The powered
V_OS/V_OD numbers above are therefore the post-#177 baseline that #166 must
re-run against after its own sizing change, per its own acceptance criteria.

### Ramp — not re-run, and why

The ramp deck's graded condition (pads held at 1.25 V while the rails ramp)
has zero sense-divider current by symmetry — the pre-change trace shows XRS
carrying 0.000 µA at equal pads — so the change cannot move the ramp's static
or excursion readings through the sense path. The resistor model's substrate
tie is capacitors only (`res_high_po_1p41`: `c1`/`c2` to node `b`; no DC
element), so no rail path changed either. The AC test plan's condition ("if
the change touches the rail path") is not met.

## Addendum 2026-12-07 — #177 on the merged schematic

These DC runs use the schematic exports committed with this change, including the
`L=150` sense resistors, the pad-connected XMQTA/XMQTB pair and the XMPS
bulk connection to XMPW. The top-level export hashes to
`57d2db973e4f67b9ff6a7c9fda1764e604d7ec6ac2db3bcbad02fd9829cdb0ff`.
The powered G75 bench includes the standalone driver, which hashes to
`3adb16c4c04b6bef80de236ced8c4cafa47c7c5a41aa0892614c6e21673b96aa`.
The November 21 addendum above records the earlier #175 comparison.

### Measurement and reproduction

`generate_trace.py` builds the trace circuit from the same top-level export
and copies the observers from the production bench. Each pad-facing device
terminal has a series 0 V source. Shorting those sources recovers all 50
instance cards and the pin order of all four copied subcircuits. The two
pad-cell ammeters cover XD1 and XMESD. The driver ammeters cover XRS1/XRS2
and each pad terminal of XMSP, XMSN, XMWV, XMWP, XMBT, XMGT2 and XMQT in
the main slice and three emphasis slices.

Sweep A has a 10 mV step. Sweep B has a 5 mV step. Each endpoint measurement
takes `MAX` over a ±2 mV window containing exactly one grid sample. This
reads the last solved point even where ngspice's interpolating `FIND AT`
reports the endpoint is outside its interval. Positive pad current flows
from the external drive into the pad. Positive branch current flows from
the pad into the device. The rail currents are totals for the pair.

The batch provisioner was unavailable. The local runs used klt
`0.9.2.dev111+g978f7464fae1`, ngspice 47 (executable SHA-256
`e12148baf532d879d2e2053cecc5b498680bd4156a0dc3f69ce4f83e741e1314`)
and sky130A open_pdks `f6eeac7dad085ffcc829ccfd721f7b4ce39edcf7`.
The model library SHA-256 is
`17c208a699228f5acb87bf59c09c22a4c4d3937b6766b4957737d34e8e075f64`.
The host's temporary filesystem was full, so anonymous scratch files for
ngspice were allocated on the workspace disk. Each compressed report
retains its netlist include hashes, grading, diagnostics and engine
provenance. The local launcher pathname was removed for publication.

| Request | SHA-256 |
|---|---|
| `sim/unpowered-pad/request-sweep-a.json` | `ebea37d81455f6bc96d3138f784a8ba9d69631b03d33fdb31e342801e4a8b6cc` |
| `sim/unpowered-pad/request-sweep-b.json` | `ad84aea8a70477ed070fcdbbf8ed0cc0f6babf41ff8e0b240200a28e9e6123b3` |
| `sim/unpowered-pad/request-trace-a.json` | `e09af137d259a76c86f1a6a43689b13d0636fc6733acda509ba98f392fc0a347` |
| `sim/unpowered-pad/request-trace-b.json` | `bcd137318f46577446616e33403a071449e2ed8878e6dcabeddb6b22e02b3592` |
| `sim/driver-dc/request.json` | `ae71cd45e25dc1a2f961b14dd62f2d0d737012e7707a2b377e67057bccbbfed3` |

To reproduce the grids, use the batch fleet from the checkout root with
`PDK_ROOT` set to the pinned installation. Allow 1200 s per Sweep B
corner as described below. Preserve each job receipt with its report.

```sh
python3 sim/unpowered-pad/generate_trace.py --check
for kind in sweep trace; do
  klt sim "sim/unpowered-pad/request-$kind-a.json" --backend batch \
    --wait-for-capacity 600 -o "batch-$kind-a" --report-out "report-$kind-a.json.gz"
  klt sim "sim/unpowered-pad/request-$kind-b.json" --backend batch \
    --timeout-s 1200 --wait-for-capacity 600 -o "batch-$kind-b" --report-out "report-$kind-b.json.gz"
done
klt sim sim/driver-dc/request.json --backend batch --wait-for-capacity 600 \
  -o batch-g75 --report-out report-g75.json.gz
```

The five December reports used `local-parallel` during the outage.
The seven November batch receipts identify the earlier circuits.
The final production Sweep A and B fleet receipts required by #177 are
outstanding. The December 7 submission of both requests stopped before
job creation because the submit profile was unavailable.
[Fleet access tracking](https://github.com/2AMLogic/2am/issues/9353).

### Endpoint current balance on the merged circuit

At the hot limiting corner (`fs`, 125 °C) the production bench measures
31.0905 µA into each pad in Sweep A at 2.400 V. In Sweep B the high pad
draws 206.324 µA and the low pad sources 166.319 µA. Both sweeps exceed the
proposed ±20 µA P4 limit. The trace identifies XMGT2A/B as the largest
differential pad-current path. The sense network contributes 9.484 µA at
this corner. With both pads at 2.400 V its current falls below 1 pA, while
XMSPA/B accounts for 28.630 µA per pad and XMQTA/B for 2.361 µA per pad.

All entries below are signed µA. Each branch column sums the four slices.
“Other” includes XMSN, XMWV, XMBT, XD1 and XMESD. The sum uses the unrounded
values for all branches, including XRS. The pad column is the independent
trace pad ammeter at the same point.

| PADP / PADN (V) | Pad | XRS | XMSP | XMWP | XMGT2 | XMQT | Other | Sum | Pad ammeter |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 2.400 / 2.400 | P | 0.000 | 28.630 | 0.001 | 0.003 | 2.361 | 0.096 | 31.0905 | 31.0905 |
| 2.400 / 2.400 | N | 0.000 | 28.630 | 0.001 | 0.003 | 2.361 | 0.096 | 31.0905 | 31.0905 |
| 0.900 / 1.600 | P | −9.484 | 0.008 | −37.650 | −119.195 | 0.000 | 0.001 | −166.319 | −166.319 |
| 0.900 / 1.600 | N | 9.484 | 39.619 | 33.580 | 123.502 | 0.127 | 0.013 | 206.324 | 206.324 |
| 1.600 / 0.900 | P | 9.484 | 39.619 | 33.580 | 123.502 | 0.127 | 0.013 | 206.324 | 206.324 |
| 1.600 / 0.900 | N | −9.484 | 0.008 | −37.650 | −119.195 | 0.000 | 0.001 | −166.319 | −166.319 |

VDDIO receives 61.983 µA in Sweep A and 39.736 µA at either Sweep B
endpoint. The negative low-pad current in Sweep B shows how much of the
high-pad current returns through the partner. Each linked CSV gives the
same-point sum, pad reading, signed residual, individual device groups
and all three rail currents for each corner. Its status columns are the
production and trace reports' whole-unit grades. In particular, a trace
pass means the diagnostic request completed cleanly. P4 is graded on the
production request. [Sweep A endpoints](results/issue-177-final/endpoints-a.csv)
and [Sweep B endpoints](results/issue-177-final/endpoints-b.csv).

### Production P4 grades across the two sweeps

Each grade uses all four pad-current extrema in the production report and a
±20 µA limit. INC denotes a reported convergence diagnostic. The values on
those rows are retained for comparison and excluded from the trusted range.
The #175 columns apply the same P4-only grading rule to its archived data.
Each final entry gives the grade, peak magnitude in µA and pad with that
peak. P/N denotes a tie at the reported precision.

| Process / °C | #175 A grade / peak | Merged A grade / peak / pad | #175 B grade / peak | Merged B grade / peak / pad |
|---|---|---|---|---|
| tt / -40 | INC / 0.537 | INC / 1.104 / P/N | INC / 118.780 | INC / 101.545 / P/N |
| tt / 125 | PASS / 2.292 | PASS / 3.722 / P/N | FAIL / 139.208 | FAIL / 127.375 / P/N |
| sf / -40 | INC / 0.141 | INC / 0.747 / P/N | INC / 107.521 | INC / 61.588 / N |
| sf / 125 | INC / 0.202 | INC / 1.761 / P/N | FAIL / 104.835 | FAIL / 86.436 / P/N |
| ff / -40 | INC / 0.125 | INC / 1.059 / P/N | FAIL / 131.091 | INC / 142.218 / P/N |
| ff / 125 | PASS / 18.030 | PASS / 15.660 / P/N | FAIL / 224.997 | FAIL / 178.934 / P/N |
| ss / -40 | INC / 0.355 | INC / 1.172 / P/N | FAIL / 109.460 | INC / 69.508 / P |
| ss / 125 | PASS / 0.122 | PASS / 1.485 / P/N | FAIL / 108.781 | FAIL / 93.498 / P/N |
| fs / -40 | INC / 0.103 | INC / 1.260 / P/N | FAIL / 135.041 | INC / 156.352 / P/N |
| fs / 125 | FAIL / 40.927 | FAIL / 31.091 / P/N | FAIL / 287.939 | FAIL / 206.324 / P/N |

Sweep A has **3 pass, 1 fail, 6 inconclusive**. Sweep B has **0 pass, 5 fail,
5 inconclusive**. All five hot Sweep B corners fail on both pads. The cold
`tt` and `sf` production solves remain inconclusive, as do the other three
cold Sweep B solves on this circuit. The P4 grade comes from the driving
bench even when the instrumented solve converges differently.
[Production Sweep A](results/issue-177-final/report-sweep-a.json.gz) and
[production Sweep B](results/issue-177-final/report-sweep-b.json.gz).

Comparing each pad's minimum and maximum independently, the largest
difference between production and trace was 0.10 nA over the seven corners
where both solves converged (three in A, four in B). At `ss/125 °C` the
extrema agreed within 1 nA in both sweeps, but the trace emitted a
nonconvergence diagnostic. Where either solve was inconclusive, the
difference reached 0.585 µA in A and 0.711 µA in B. Those branch readings
carry the solve status in the CSV. The maximum absolute branch-sum residual
was below 0.021 nA for all 20 pad readings in A and below 0.472 nA for
all 40 readings in B. [Trace A](results/issue-177-final/report-trace-a.json.gz)
and [trace B](results/issue-177-final/report-trace-b.json.gz).

The first B runs reached their wall-clock limits at `sf/−40 °C` (production,
600 s) and `ss/−40 °C` (trace, 360 s). Repeating the grids with a 1200 s
allowance produced all ten sets of readings in each. Both recovered units
retained convergence diagnostics. All measurements in the other nine units
of each grid reproduced exactly. The gmin-dependent solutions remain open
under #176. The per-device P4a/P4b work is recorded under #178.

To regenerate the endpoint CSVs and check KCL and the jointly converged
pad-current extrema against a 1 nA tolerance, run from the checkout root:

```sh
dir=sim/unpowered-pad/results/issue-177-final
for s in a b; do
  python3 sim/unpowered-pad/summarize_endpoints.py "$s" \
    "$dir/report-sweep-$s.json.gz" "$dir/report-trace-$s.json.gz" | \
    diff "$dir/endpoints-$s.csv" -
done
```

### Powered common-mode regression at G75

The production driver passed 51 of 75 static operating points. The same 24
conditions missed a limit on the #175 baseline and on the historical #177
run. All 75 produced measurements. Ten passing conditions emitted a dynamic
gmin warning under the existing powered request's grading rules.

| DC quantity | Merged driver result |
|---|---|
| Nominal `tt`, 1.80 V / 3.30 V, 27 °C, both data states | V_OS = 1.253748 V, V_OD = 354.1443 mV |
| V_OS range at −40 °C | 1.247141–1.773940 V |
| V_OS range at 125 °C | 1.248912–2.482044 V |
| V_OD range across G75 | 118.5850–373.1116 mV |

The largest V_OS is **2.482044 V** at `fs`, VCCD = 1.62 V, VDDIO = 3.63 V,
125 °C, in both data states. It exceeds the 1.375 V upper limit. At the
same corner #175 measured 2.592883 V and the historical #177 run measured
2.592751 V. For the closer comparison with the floating-well driver before
increasing the sense resistance, #193 measured 2.482242 V. Across all
75 points and both states the maximum changes relative to #193 are 1.134 mV
in V_OS and 4.525 mV in V_OD. The nominal DC feedback point remains inside
the 1.175–1.325 V regulation band. The corner misses remain with #166,
which follows #177. Common-mode settling and the powered eye still require
dynamic evidence. [Merged G75 report](../driver-dc/results/issue-177-final/report.json.gz)
and [pre-resize floating-well G75 report](../driver-dc/results/issue-193-regression/report.json).

## Addendum 2026-12-07 — exact endpoint branch currents on the #175 baseline

Both single-corner traces use the #175 circuit at `45ebd2d3` with XRS1
and XRS2 at L=15. All four netlist hashes in each local report match the
corresponding November pre-change batch trace, including the instrumented
copy (`f6e62673…`) and exported DUT (`1885eec5…`). The two reports contain
every slice ammeter and the three rail currents.
[Sweep A](results/issue-177-baseline-endpoints/report-trace-a.json.gz) and
[Sweep B](results/issue-177-baseline-endpoints/report-trace-b.json.gz).

At `fs`, 125 °C and zero rails, the table gives signed µA into each
branch, summed over four slices for each MOS group. The pad column is the
independent source ammeter. The last column is pad minus the sum in nA,
computed before rounding the table entries.

| PADP / PADN (V) | Pad | XRS | XMSP | XMSN | XMWP | XD1 | XMESD | Branch sum | Pad ammeter | Residual (nA) |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 2.400 / 2.400 | P | 0.0000 | 40.92171 | 0.00043 | 0.00391 | 0.00008 | 0.00102 | 40.927146 | 40.9272 | +0.0542 |
| 2.400 / 2.400 | N | 0.0000 | 40.92171 | 0.00043 | 0.00391 | 0.00008 | 0.00102 | 40.927146 | 40.9272 | +0.0542 |
| 0.900 / 1.600 | P | −89.2623 | 0.00122 | 0.00035 | −35.74362 | 0.00008 | 0.00091 | −125.003354 | −125.003 | +0.3538 |
| 0.900 / 1.600 | N | 89.2623 | 162.76400 | 0.00038 | 35.91125 | 0.00008 | 0.00096 | 287.938976 | 287.939 | +0.0237 |
| 1.600 / 0.900 | P | 89.2627 | 162.76400 | 0.00038 | 35.91125 | 0.00008 | 0.00096 | 287.939376 | 287.939 | −0.3763 |
| 1.600 / 0.900 | N | −89.2627 | 0.00122 | 0.00035 | −35.74362 | 0.00008 | 0.00091 | −125.003754 | −125.004 | −0.2462 |

The XMSPA/B path accounts for 40.92171 µA of the 40.9272 µA common-mode
load per pad. VDDIO receives 81.8453 µA from the pair. Under differential
drive the sense divider carries 89.2623–89.2627 µA and VDDIO receives
162.739 µA at either polarity. Both trace runs completed without a
convergence diagnostic. Each pad's minimum and maximum agree with the
archived #175 production sweep to within 1 pA. The November sense readings
of 87.99 µA at `fs`/125 °C and 95.60 µA at `ff`/−40 °C were taken at
1.595/0.905 V (0.690 V differential).

### Reproducing the two single-corner probes

From the checkout root, prepare a scratch tree. Use the #175 export and
restore L=15 on just the two metered sense cards in the historical trace.
Keep the original sweep direction and step. For the endpoint branch
measurements, a ±2 mV window contains exactly one solved grid point.
The other measurements retain their original sampling locations.

```sh
stage=$(mktemp -d)
bench=sim/unpowered-pad
inputs=$bench/results/issue-177/inputs/$bench
git init -q "$stage"
mkdir -p "$stage/design" "$stage/$bench"
git show 45ebd2d3:design/lvds_tx_analog.spice > "$stage/design/lvds_tx_analog.spice"
for file in tb_unpowered_i.spice tb_trace_a.spice tb_trace_b.spice; do
  cp "$inputs/$file" "$stage/$bench/$file"
done
sed '/^XRS[12] /s/L=150 /L=15 /' "$inputs/trace_i.spice" > "$stage/$bench/trace_i.spice"
for s in a b; do
  jq '
    .corners = {process:["fs"], temperature_c:[125]} |
    (.measurements[] | select(.name | test("_(hi|lo)$")).spice) |=
      (sub(" find "; " MAX ") | sub(" at=2.395$"; " FROM=2.398 TO=2.402")
       | sub(" at=0.905$"; " FROM=0.898 TO=0.902") | sub(" at=1.595$"; " FROM=1.598 TO=1.602"))
  ' "$inputs/request-trace-$s.json" > "$stage/$bench/request-trace-$s.json"
  (cd "$stage" && klt sim "$bench/request-trace-$s.json" --backend local --report-out "report-trace-$s.json.gz")
done
```

The runs used the same klt revision, ngspice 47 executable and pinned
sky130A model library as the December final-circuit runs. On the capture
host ngspice's anonymous scratch files used the workspace disk. The
published reports omit the local executable pathname.

## Addendum (#177): analog signoff items that predate the L=150 µm sense resistors

`XRS1`/`XRS2` are L=150 µm in `design/driver/driver.spice`. The committed
`layout/sky130_lvds_tx_driver_pad.gds` was generated before that change and
draws them at L=15 µm. No layout was regenerated here.

- Item 4 (analog) is `unmet`: `item-4-lvs-analog-r7-scale-expanded.json`
  compares resistor length and reports `mismatch` (layout 15, netlist 150 on
  both resistors). Without `compare_parameters` the same files report `match`,
  because `klt lvs` compares only `R` on resistors and the converted reference
  carries no `R`.
- Items 2, 3 and 11 (analog) are cited as predating this change, not as fresh.
- `verification/signoff/check-driver-pad-gds.sh` was not completed on this
  revision. Whether a 150 µm resistor, folded or not, fits the 75 × 200 µm P3
  pad slot has not been checked.
- The layout refresh is #185.

## Addendum 2026-12-24 — the P4 residual on the merged circuit: two floors, one candidate at the hot corners, nothing adopted (issue #174)

**Simulated, not measured; graded against the PROPOSED rows (DR-008, DR-010).**
No netlist change is adopted. The circuit is `main` at `a9c6ac0`; `design/` is
unchanged since `b8f92b5`, and the exports hash as the December 7 addendum
records them (top level `57d2db97…`, driver `3adb16c4…`). PR #186 had not
landed. One arrangement tried below (V9) meets ±20 µA with every P4a and P4b
row passing at the hot corners probed, but only as single-corner probes: it
has no deck grade, it turns a unit that converges and passes today
inconclusive, and it lengthens the pad switch, whose powered cost no bench
here measures. So the second acceptance criterion of #174 applies in this
form: the results and the candidate are recorded here, and a ruling is
requested (#325) on whether to adopt it. Nothing in `spec/` or any DR was
edited, and no limit was changed.

### Verdict in one paragraph

Row P4 still fails on the merged circuit, and the trace now says why. **Sweep
A** (pads together) misses only at `fs`/125 °C, 31.0905 µA per pad. Of that,
28.630 µA is the sub-threshold channel current of the pad-facing thin-oxide
switches `XMSPA`/`XMSPB` with their gates already at their own pads,
discharging into `TOP`, which `XMPS` holds near 0.85 V. No pad-to-pad path is
involved, so no change to the tracking network moves it; only the switch's
channel length does (L = 0.3 µm gives 3.19 µA). **Sweep B** (differential)
misses at every unit because the DR-008 tracking devices that tie nodes
together (`XMWPA`/`XMWPB`, `XMGTA`/`XMGTB`, `XMGT2A`/`XMGT2B`, and the
predriver's `XMWP_PWM_*`/`XMWP_PWE_*`) all have their gates on `VCCD`, so at
`VCCD = 0 V` each one is on and the two pads, the two switch
gates and the shared wells form one resistive mesh. P4b's two 0.3 V windows
(well within 0.3 V of the higher pad, gate within 0.3 V of its well) then
force the lower pad's switch gate at least 0.1 V above its pad at the 0.7 V
differential pattern, and the gate tie `XMGT2` turns that into a pad-to-pad
current. Weakening the tracking devices one group at a time brings Sweep B
to 129.0 µA with P4a and P4b intact, or 21.9 µA with the P4b gate-to-well
reading at 0.424 V. Weakening the well clamps and the gate-to-pad ties
together and lengthening the pad switch (V9) is the first arrangement that
meets ±20 µA with every P4a and
P4b row passing: 14.07 / −12.28 µA in Sweep B and 3.19 µA per pad in Sweep A
at `fs`/125 °C, and 13.42 / −12.17 µA at `ff`/125 °C in Sweep B. It is a
single-corner probe, not a deck grade, and it costs convergence: with it the
`ss`/125 °C Sweep A unit, which converges and passes today, is inconclusive.

### Provenance

| Field | Value |
|---|---|
| Repo base commit | `a9c6ac0` (`main`); `design/` unchanged since `b8f92b5` |
| PDK | sky130A, pinned install (`~/.ciel`), open_pdks `f6eeac7dad085ffcc829ccfd721f7b4ce39edcf7`; model library SHA-256 `17c208a699228f5acb87bf59c09c22a4c4d3937b6766b4957737d34e8e075f64` |
| Design netlist SHA-256 | top-level export `57d2db973e4f67b9ff6a7c9fda1764e604d7ec6ac2db3bcbad02fd9829cdb0ff`; standalone driver `3adb16c4c04b6bef80de236ced8c4cafa47c7c5a41aa0892614c6e21673b96aa` |
| Request SHA-256 | `request-sweep-a.json` `ebea37d8…a8b6cc`, `request-sweep-b.json` `ad84aea8…123`, `request-ramp.json` `29376173700c081a8f76854f443e1254e6835c41ec97464403a96a1cae5c3e13`, `sim/driver-dc/request.json` `ae71cd45…bfed3` (the first two and the last are the December 7 values) |
| Client / engine | klt `0.10.11.dev996+gb83f9a0a2bd5` for the fleet jobs and the base to V6 probes; klt `0.10.11.dev1058+g3d01e30f3077` for the V7 to V9 probes, a second pass the same day. All probes ran `--backend local` on ngspice 47 (binary SHA-256 `39ca1adb826660324c3626f72bd946ec40704f0f3fc8e243c623f76e24b3eee2`); the fleet jobs ran ngspice 47 build `b53a1e335ff21d2f…` |
| Probes | `results/issue-174/probes/`: one request, node map, report and patch per variant, `summary.csv`, and `extra-corners-v9.json` for the V9 runs away from `fs`/125 °C |
| Jobs (batch) | see "Fleet receipts" below |

### The shared-node topology, measured at `fs`/125 °C

The probes are the production sweep requests (every P4, P4a and P4b
measurement and limit kept) with the corners reduced to `fs`/125 °C and one
extra `pv_*` measurement per listed node (the maximum over a ±2 mV window at
each listed sweep point; the map from `pv_<tag>_<index>` to node is the
request's `.nodes.json`). Voltages in V, main slice unless named.

| Node | Sweep A, pad at 2.400 | Sweep B, PADP / PADN = 1.600 / 0.900 |
|---|---:|---:|
| `GPA` / `GPB` (switch gates, main slice) | 2.4000 / 2.4000 | 1.4784 (high side) / 1.2008 (low side) |
| `XPA` / `XPB` (switch gates, three emphasis slices) | 2.4000 / 2.4000 | 1.4838 / 1.1924 |
| `PWM` / `PWE` (predriver floating wells) | 2.3999 / 2.3999 | 1.3526 / 1.3523 |
| `WELL` (slice well) | 2.4000 | 1.3529 |
| `TOP` (pad-switch source, `XMPW`) | 0.8451 (emphasis slices 0.8623) | 0.8133 |
| `BOT` = `GNA` = `GNB` (N-side gates) | 1.5623 | 0.9848 |
| `PGM` / `NGM` (main switch and tail gates) | 0.0000 at all six probed points | 0.0000 |

In Sweep A the gates sit at the pad and the well at the pad: there is no
differential drive, and 28.63 µA of the 31.09 µA pad current is what the OFF
switches conduct at `V_sg = 0` with their other terminals 1.55 V lower. In
Sweep B every shared node lands between the two pads: the predriver wells at
1.353 V, the slice well at 1.353 V, the high-side gate 0.12 V under its pad
and the low-side gate 0.30 V over its pad.

The branch currents at the same two points are the December 7 endpoint table
(same circuit, same requests): per pad in Sweep A `XMSP` 28.630, `XMQT`
2.361, `XMGT2` 0.003, `XMWP` 0.001, other 0.096 µA; in Sweep B the high pad
`XMGT2` 123.502, `XMSP` 39.619, `XMWP` 33.580, `XRS` 9.484 µA and the low pad
`XMGT2` −119.195, `XMWP` −37.650, `XRS` −9.484 µA. Read together, the two
tables place the Sweep B `XMGT2` current here: pad → `XMGT2` → switch gate →
the predriver's on well clamps (`XMWP_PWM_*`, `XMWP_PWE_*`) and the slice's
on gate-to-well ties (`XMGTA`/`XMGTB`) → the other switch gate → `XMGT2` →
partner pad. No ammeter sits on the gate-net terminals of those predriver and
tie devices, so the split between the two routes is inferred from the V2 and
V3 results below, not metered. The `XMWP` pair is the pad → `WELL` → pad path
the November 21 addendum named.

### What was tried — single-corner probes on the production bench

Each variant is a hand edit of `design/lvds_tx_analog.spice`, saved as a patch
against the committed export. All are `fs`/125 °C, the worst hot corner of
both decks, except the four V9 rows marked otherwise. Currents in µA; Sweep B
gives the high pad's maximum and the low pad's minimum. "P4a/P4b" lists every
graded row that failed other than the four pad currents.

| Variant | Change | Sweep A, per pad | Sweep B, high / low pad | P4a / P4b |
|---|---|---:|---:|---|
| base | none (`main`) | 31.0905 | 206.324 / −166.319 | pass |
| V2 | six well clamps `XMWPA`/`XMWPB` (slice) and `XMWP_PWM_GPA`/`XMWP_PWM_GPB`/`XMWP_PWE_XPA`/`XMWP_PWE_XPB` (predriver) L 0.5 → 8 µm | not run (no pad-to-pad current to remove) | 164.718 / −127.966 | pass |
| V3 | V2 + the two gate-to-well ties `XMGTA`/`XMGTB` L 0.5 → 8 µm | 31.0918 | 36.288 / −20.446 | **fail**: `gw_*` 0.4236 V (limit 0.3), all four slices, both gates |
| V4 | pad switches `XMSPA`/`XMSPB` L 0.15 → 0.3 µm | **3.1884 (pass)** | not run | pass |
| V5 | V3 + V4 | (as V4) | 21.898 / −20.784 | **fail**: `gw_*` 0.4236 V |
| V6 | V2 + V4 | (as V4) | 129.034 / −127.976 | pass |
| V7 | the two gate-to-pad ties `XMGT2A`/`XMGT2B` L 0.5 → 8 µm, W 4 → 0.5 µm | not run | 165.886 / −46.686 | pass |
| V8 | V7 + V2 | not run | 107.838 / −12.282 | pass |
| V9 | V8 + V4 | **3.1887 (pass)** | **14.073 / −12.282 (pass)** | pass |
| V9, `ff`/125 °C | same circuit | not run | **13.419 / −12.173 (pass)** | pass |
| V9, `ss`/125 °C | same circuit | 1.433, **inconclusive** (base: converged, 1.485, pass) | not run | no row over limit (untrusted) |
| V9, `sf`/125 °C | same circuit | 1.758, inconclusive (base: inconclusive) | not run | untrusted `gw_main_*` 0.327 V |
| V9, `ss`/−40 °C | same circuit | not run | not solved within 900 s (base: inconclusive) | — |

What each one shows:

- **V2.** Weakening the clamps that tie the wells to the pads and gate nets
  removes 41.6 µA of the 206.3 µA and moves neither the slice well (1.358 V,
  was 1.353 V) nor the low-side gate (1.192 V, was 1.201 V) by more than
  10 mV. The remaining current does not need those
  clamps: with the gate-to-well ties still strong, the pad → `XMGT2` → gate →
  tie → `WELL` → tie → other gate → `XMGT2` → pad route still closes.
- **V3.** Weakening the gate-to-well ties too cuts the differential current
  to 36.3 µA, and breaks P4b exactly as the criterion predicts: the
  low-side gate now stays 0.05 V above its own pad (0.9508 V) while the well
  stays 0.23 V under the high pad (1.3744 V), so the gate-to-well reading is
  0.4236 V. The well-to-pad reading (0.2256 V) still passes. This is the
  P4-versus-P4b conflict stated as a measurement.
- **V4.** Doubling the pad switch's channel length cuts the Sweep A pad
  current 9.8× (31.0905 → 3.1884 µA; `TOP` falls to 0.619 V) and leaves every
  P4a and P4b row passing (`tox_main_ox` rises to 1.7807 V against 1.98 V
  because `TOP` is lower). That is what identifies the Sweep A residual as
  channel current rather than junction current: a junction term would follow
  area, not channel length. The branch split inside V4 was not traced.
- **V5, V6.** The two levers are independent and add. V6 (Sweep B 129.0 µA,
  Sweep A inherited from V4) is the best arrangement that weakens only the
  well clamps: the V2 clamps move Sweep A by 0.001 µA (V3 against base). V5
  is the lowest Sweep B current of the first six (21.9 µA) and still misses
  both the limit and P4b. None of V2 to V6 was run at a second corner.
- **V7.** Weakening the gate tie `XMGT2` itself, the 123.5 µA branch, with
  the gate-to-well ties left strong: both gates go and sit on the well
  (1.338 and 1.335 V against a well at 1.336 V, `gw` 0.0019 V) and the
  pad-to-pad current through the ties falls to 46.7 µA at the low pad. But the
  high-side gate now sits 0.262 V under its pad, and the high-side switch
  conducts: `TOP` rises to 0.910 V and VDDIO receives 118.99 µA, where the
  base circuit sends it 39.7 µA. P4a and P4b pass, so this is a P4 miss with
  the current re-routed, not removed.
- **V8.** Adding V2's weak clamps (V7 + V2): the pad-to-pad current through
  the well and the gates is down to 2.8 µA beyond the sense divider's 9.48 µA
  (low pad −12.28 µA), but 95.27 µA still leaves through the switch into
  VDDIO (high pad 107.8 µA).
- **V9.** Adding V4's channel length (V8 + V4) is what closes it at
  `fs`/125 °C: Sweep B 14.07 / −12.28 µA and Sweep A 3.19 µA per pad, every
  row passing and no convergence diagnostic (`wt_main` 0.238 V, `gw_main`
  0.0018 V, `tox_main_ox` 0.982 V, `ja_tg_m` 0.002 V in `summary.csv`). The
  split is not metered in the probe deck; read against V7 and V8 it is 9.48 µA
  through the sense divider, about 2.8 µA through the weakened well and gate
  paths, and 1.51 µA into VDDIO, the high-side switch's residue. Sweep A is
  V4's to 0.001 µA. Its `wt_main` and `gw_main` read 0.086 V and 0.130 V over
  the whole sweep against 0.010 V and 0.075 V in the base, so the weaker
  clamps and ties cost tracking margin somewhere below 1.0 V of pad (at the
  probed 1.0, 1.5 and 2.4 V points the gates sit within 1 mV of the pad).
- **V9 away from `fs`/125 °C** (one corner per run, the same recipe):
  Sweep B at `ff`/125 °C passes at 13.42 / −12.17 µA. Sweep A at `ss`/125 °C
  reports "Dynamic gmin stepping failed" and is graded inconclusive, where
  the base unit converges and passes; at `sf`/125 °C it is inconclusive as in
  the base, with an untrusted `gw` of 0.327 V. Sweep B at `ss`/−40 °C did not
  finish in the request's 900 s and has no values (the base unit is
  inconclusive there). So the candidate's cold and `ss`/`sf` behaviour is
  not graded, and its weaker DC paths go against the cold-start
  convergence #176 traced.

### Why the floors are where they are

**Sweep A: the switch's own off current.** With the gate tied to the pad the
switch sits at `V_sg = 0`, and a 0.15 µm thin-oxide device 201.6 µm wide
(3.6 µm × 4 fingers per slice, times 14: the main slice at ×11 plus three
emphasis slices) conducts 28.63 µA at `fs`/125 °C into a `TOP` held low.
Nothing in the tracking network can make `V_sg` negative unpowered: no
potential above the pad exists to drive the gate with, and the well cannot
sit above the pad. At −40 °C the same deck peaks at 0.75–1.26 µA per pad
(those units are inconclusive, so the values are untrusted), which is why
only the 125 °C units miss and why the miss is not a topology defect.
`XMQT` adds 2.361 µA at 2.4 V. The floor for the present switch is therefore
about 31 µA at the hot `fs` corner, whatever is done around it.

**Sweep B: a shared well puts each switch gate between two masters.** At
PADP / PADN = 0.9 / 1.6 V, `wt` requires `WELL ≥ 1.3 V` and `gw` requires
each switch gate ≥ `WELL` − 0.3 V, so the low-side gate must sit at least
0.1 V above its own pad. Its only path to that pad is the gate tie `XMGT2`,
and the tie carries (its gate-to-pad voltage ÷ its resistance). V2 measures
that resistance at this bias: the low-side gate sits 0.292 V above its pad
while 127.97 µA leaves it, 2.3 kΩ for the four slices in parallel. In the
other direction the high-side gate needs to be at its pad, because the
high-side switch conducts into `TOP` and so into VDDIO as soon as its gate
sits under its pad: 39.6 µA at 0.122 V under (base), 118.99 µA at 0.262 V
under (V7), 95.27 µA at 0.237 V under (V8). The base circuit splits the
difference (high-side gate 0.122 V under its pad and 0.126 V over its well)
and pays in both directions; the measured floor is about 43 µA at the
pattern's ends with `XMGT2` at its present size, before the well clamp's own
pad → `WELL` → pad term (33.6 µA in the base circuit) and the sense
divider's 9.5 µA. This floor is resistive, so unlike the Sweep A floor it
does not freeze away: the cold Sweep B units read 61–156 µA in the fleet run
below. Letting the gate nets off the well instead (V3, V5) breaks P4b, with
`gw` at 0.4236 V.

**The sense divider** is a third, independent pad-to-pad term (9.484 µA at
0.7 V and `fs`/125 °C, 10.367 µA at `fs`/−40 °C in the fleet trace) that none
of the variants touch.

### The candidate that meets the limit at the hot corners, and what it costs

V9 is the first arrangement in this record inside ±20 µA on both pads with
P4a and P4b passing at every probed hot point that converged (`fs`/125 °C in
both sweeps, `ff`/125 °C in Sweep B). It keeps the DR-008 shared
well and its topology: no device is added or removed. Ten devices change
size: the six well clamps and the two gate ties go from L = 0.5 to 8 µm, the
gate ties also from W = 4 to 0.5 µm, and the pad switches from L = 0.15 to
0.3 µm. Nothing is adopted here, for four reasons, each a measurement or a
missing one:

- **Not a deck grade.** V9 exists at five single corners: `fs`/125 °C (both
  sweeps), `ff`/125 °C, `ss`/125 °C, `sf`/125 °C and `ss`/−40 °C. The ten-unit
  Sweep A and Sweep B decks and the ramp have not been run on it, so the
  criterion "every unit that converges is within ±20 µA" is not tested. They
  were submitted to the fleet and not admitted (next section).
- **It costs a converged unit.** With V9 the `ss`/125 °C Sweep A unit reports
  "Dynamic gmin stepping failed", where the base unit converges and passes,
  and the `ss`/−40 °C Sweep B unit did not finish in 900 s. Lengthening the
  tracking devices removes DC paths from the gate and well nodes, the kind of
  change #176 found behind the cold-start nonconvergence; whether this
  125 °C unit fails for the same reason was not investigated. Adoption
  would trade pad current for graded coverage unless convergence is
  recovered too.
- **Thinner tracking margin.** In Sweep A at `fs`/125 °C V9's `wt_main` is
  0.086 V (base 0.010 V) and `gw_main` 0.130 V (base 0.075 V) against the
  0.3 V limit; at `sf`/125 °C the untrusted `gw` reads 0.327 V.
- **An unmeasured powered cost.** Doubling `XMSPA`/`XMSPB`'s channel length
  doubles their on-resistance in the 1 Gb/s path. The powered G75 grid and
  the transient benches (#166, #168) have not been run on V9; no bench here
  measures what it costs.

Adopting it would also carry the netlist chain PR #186 carries for its own
resize: `drv_slice.sch` and `predriver.sch`, the `klt netlist` exports, the
trace decks, the LVS scale-expanded reference, the manifest and signoff
evidence, then the fleet decks, the G75 grid and the powered transient
benches, and the layout refresh of #185. PR #186 edits the same devices, so
the two must be based on one revision. A route that leaves the pad switch
alone would have to stop sharing one well between the two pads, which the
P4b well-tracking row does not read for (it names one well within 0.3 V of
the higher pad); nothing of that kind is probed here.

These four reasons are the question put to the operator in #325.

### The candidate's decks on the fleet: submitted, not admitted

With the V9 patch applied to both exports in the working tree, uncommitted
(top level `8833e5fb…`, the hash of the V9 probes; standalone driver
`12be69a9…`, from [the same six `drv_slice` changes](results/issue-174/probes/variant-v9-driver-export.patch)),
the production Sweep A, Sweep B and ramp requests and the G75 request were
submitted to the batch fleet on 2026-12-24, 08:51 to 09:48 UTC, each with
`--wait-for-capacity 600`. The fleet was at its vCPU ceiling throughout
("N vCPU in flight … exceeds BATCH_MAX_VCPU=224").

| Deck | Submission | Outcome |
|---|---|---|
| Sweep B (10 units), `--timeout-s 1200` | `klt-sim-ccc6caa5cc12` | `batch_no_capacity` at every attempt across the full 600 s wait; client exit 1 after 10.5 min |
| Sweep A, ramp and G75 (75 conditions) as one `--batch-set`, `--capacity-retries 3` | twelve shard jobs, ids in [set-manifest.json](results/issue-174/candidate-v9/set/set-manifest.json) | each shard "accepted but did not launch within 600s (still pending)" on all four attempts; client exit 4 after 46 min |

No unit ran, so V9 still has no deck grade. The thirteen job records were
cancelled with `klt sim --cancel` so they do not take fleet capacity later.
No deck was run locally. The exports were restored to the committed hashes
afterwards (`57d2db97…`, `3adb16c4…`).

### Reproducing the probes

From the checkout root with `PDK_ROOT` set to the pinned installation. Each
request's netlist path is relative to the request file. Apply a patch, run,
restore:

```sh
git apply sim/unpowered-pad/results/issue-174/probes/variant-v6.patch
klt sim sim/unpowered-pad/results/issue-174/probes/request-probe-b-v6.json \
  --backend local --report-out /tmp/report.json.gz
git checkout design/lvds_tx_analog.spice
```

`request-probe-a-base.json` and `request-probe-b-base.json` need no patch and
reproduce the December 7 endpoint pad currents to the printed digit (31.0905,
206.324 and −166.319 µA). The sixteen probe reports are local runs; their
`environment.ngspice_binary` (a host pathname) is blanked before publication,
as on December 7, and the engine is identified by
`environment.engine_build.binary_sha256` instead. The variant exports hash (first 16 hex) `cb3c4f67dd277d92` (V2),
`06de06f36381730a` (V3), `585a6e8be00c2d64` (V4), `d692a2f422ad51ea` (V5),
`7108e36bf2886f81` (V6), `c5864143c1afc9df` (V7), `bf090b7a7e744471` (V8) and
`8833e5fba1cb76aa` (V9), the `dut_sha256_16` column of `summary.csv`.

The four V9 runs away from `fs`/125 °C use the same two requests with only
the `corners` object replaced, one corner per request. Their requests are
not committed as separate files;
[extra-corners-v9.json](results/issue-174/probes/extra-corners-v9.json) gives
each corner, the SHA-256 of the request as serialised for the run, and the
report name. To repeat one: copy the base request the manifest names for that
deck, set `"corners"` to that process and temperature, then run the three
lines above with the V9 patch and that request.

The reports carry the same two closure hashes as the `fs`/125 °C probes
(`tb_unpowered.spice` `80edfed1…`, the variant export per `dut_sha256_16`).

### Fleet receipts for the final circuit

The final circuit is the unchanged merged driver, so these runs are also the
production receipts #177 owed. Each ran from the checkout root with `PDK_ROOT`
set to the pinned installation, `--backend batch --wait-for-capacity 600`
(Sweep B and trace B with `--timeout-s 1200`), as the December 7 recipe
writes them. A receipt's `state` reads `failed` whenever the runner exits
non-zero for a report with failing or inconclusive units; `unit_count` and
the report show that every unit completed.

The fleet sat at its vCPU ceiling through most of this pass. Each refused
launch reported `batch_no_capacity` ("32–48 vCPU already running + up to
288 vCPU in flight … exceeds BATCH_MAX_VCPU=224"). A refused job was
resubmitted under the same flags; no deck was run locally.

| Deck | Job that ran | Capacity wait / run | Refused submissions (each a full 600 s wait) | Report and receipt |
|---|---|---|---|---|
| Sweep B (10 units) | `klt-sim-dd19a6ece3c3` | 334 s / 273 s | `klt-sim-91056c96b98b` | [report](results/issue-174/report-sweep-b.json.gz), [receipt](results/issue-174/batch-sweep-b/batch-receipt.json) |
| Trace B (10 units) | `klt-sim-d2263b82d807` | 155 s / 236 s | `klt-sim-de0a97d22fe8` | [report](results/issue-174/report-trace-b.json.gz), [receipt](results/issue-174/batch-trace-b/batch-receipt.json) |
| Ramp (10 units) | `klt-sim-65c23bc3bf62` | 402 s / 48 s | `klt-sim-5b39a7c9c7d5`, `klt-sim-c3b406ca6d05` | [report](results/issue-174/report-ramp.json.gz), [receipt](results/issue-174/batch-ramp/batch-receipt.json) |
| G75 (75 conditions) | `klt-sim-3421020fe25f` | 165 s / 145 s | none | [report](../driver-dc/results/issue-174/report.json.gz), [receipt](../driver-dc/results/issue-174/batch-g75/batch-receipt.json) |
| Sweep A (10 units) | `klt-sim-cc33ced2a3c8` | 72 s / 169 s | `klt-sim-baffc6d8e464`, `klt-sim-0a813a8f1f6f`, `klt-sim-7844327f12bb` | [report](results/issue-174/report-sweep-a.json.gz), [receipt](results/issue-174/batch-sweep-a/batch-receipt.json) |
| Trace A (10 units) | not run in this pass | — | `klt-sim-a4505fcf1079`, `klt-sim-020e29d731b3`, `klt-sim-d9b664542a71`, `klt-sim-2f3e8f4b3c53` | none; see below |

Every report's netlist closure carries the committed hashes
(`tb_unpowered.spice` `80edfed1…`, `design/lvds_tx_analog.spice` `57d2db97…`).

#### Sweep B — 0 pass, 5 fail, 5 inconclusive (December 7: identical)

Each entry is the P4 grade from the four pad-current extrema, the peak |i_pad|
in µA and the pad carrying it. P/N is a tie at the reported precision. INC is
a reported convergence diagnostic; those values are kept for comparison and
excluded from the trusted range.

| Process / °C | Grade | Peak \|i_pad\| (µA) | Pad | High pad max / low pad min (µA) | Rows failing besides the four pad currents |
|---|---|---:|---|---:|---|
| tt / −40 | INC | 101.545 | P/N | 101.545 / −101.545 | none (unconverged) |
| tt / 125 | FAIL | 127.375 | P/N | 127.375 / −123.107 | none |
| sf / −40 | INC | 61.588 | N | 61.582 / −61.467 | `ja_pre_gpa`, `ja_pre_xpa`, `ja_pre_xpb`, `ja_mpx_t` (unconverged) |
| sf / 125 | FAIL | 86.436 | P/N | 86.436 / −86.175 | none |
| ff / −40 | INC | 142.218 | P/N | 142.218 / −142.206 | none (unconverged) |
| ff / 125 | FAIL | 178.934 | P/N | 178.934 / −157.199 | none |
| ss / −40 | INC | 69.508 | P | 69.508 / −69.508 | `ja_mpx_t`, `ja_ntg_e` (unconverged) |
| ss / 125 | FAIL | 93.498 | P/N | 93.498 / −93.011 | none |
| fs / −40 | INC | 156.352 | P/N | 156.352 / −156.307 | `ja_mpx_t`, `ja_mpx_v`, `ja_mpx_n` (unconverged) |
| fs / 125 | FAIL | 206.324 | P/N | 206.324 / −166.319 | none |

All five converged units fail P4 on both pads and pass every P4a and P4b row.
The extrema equal the December 7 report's to the printed digit.

#### Branch currents at the endpoints (trace B, fleet)

`summarize_endpoints.py` on the two fleet reports gives
[endpoints-b.csv](results/issue-174/endpoints-b.csv): 40 pad readings, each
the sum of the pad's branch ammeters beside the independent pad ammeter at
the same point. The largest pad-minus-sum residual is 0.471 nA (`fs`/−40 °C).
At `fs`/125 °C the rows reproduce the December 7 endpoint table: high pad
`XMGT2` 123.502, `XMSP` 39.619, `XMWP` 33.580, `XRS` 9.484, `XMQT` 0.127 µA,
206.324 µA in all; low pad −119.195, 0.008, −37.650, −9.484 µA, −166.319 µA
in all; VDDIO receives 39.736 µA. At `fs`/−40 °C, where the production solve
is inconclusive but the trace solve converged, the proportions are the same:
high pad `XMGT2` 113.262, `XMWP` 32.680, `XRS` 10.367, `XMSP` 0.043 µA,
156.352 µA in all, and VDDIO receives 0.044 µA. The differential current is
the same mesh at both temperatures; only the `XMSP` term freezes away. At
`tt`/125 °C the high pad reads `XMGT2` 91.476, `XMWP` 22.175, `XRS` 9.484,
`XMSP` 4.105 µA, 127.375 µA in all.

#### Sweep A — 3 pass, 1 fail, 6 inconclusive (December 7: identical)

Same grading as the Sweep B table.

| Process / °C | Grade | Peak \|i_pad\| (µA) | Pad | Rows failing besides the pad currents |
|---|---|---:|---|---|
| tt / −40 | INC | 1.104 | P/N | `ja_pre_xpa`, `ja_pre_xpb`, `ja_mpx_t` (unconverged) |
| tt / 125 | PASS | 3.722 | P/N | none |
| sf / −40 | INC | 0.747 | P/N | 32 `ja_*` rows, all four slices (unconverged) |
| sf / 125 | INC | 1.761 | P/N | none (unconverged) |
| ff / −40 | INC | 1.059 | P/N | none (unconverged) |
| ff / 125 | PASS | 15.660 | P/N | none |
| ss / −40 | INC | 1.172 | P/N | 26 `ja_*` rows (unconverged) |
| ss / 125 | PASS | 1.485 | P/N | none |
| fs / −40 | INC | 1.260 | P/N | none (unconverged) |
| fs / 125 | FAIL | 31.091 | P/N | none |

The one miss is `fs`/125 °C. All four converged units pass every P4a and
P4b row; the pad-current maxima equal the December 7 report's to the printed
digit. The trace deck for this sweep was refused four times for capacity and
did not run here, so the Sweep A endpoint branch currents remain the
December 7 [endpoints-a.csv](results/issue-177-final/endpoints-a.csv): same
circuit, same request, and a pad current this run reproduces exactly.

#### Ramp — 8 pass, 0 fail, 2 inconclusive

The ramp's graded quantity is the ±1 mA pad-current excursion. Peak |i_pad|
in µA over the four extrema, from [report-ramp.json.gz](results/issue-174/report-ramp.json.gz):
`ff` 0.544 / 21.875, `fs` 0.007 / 7.160, `sf` 0.387 (INC) / 13.630, `ss`
0.004 / 5.304, `tt` 0.918 (INC) / 11.477 at −40 / 125 °C. This is the first
ramp on the merged circuit with the L = 150 µm sense resistors. Against the
last committed ramp evidence (`results/issue-271/report-ramp.json.gz`, also a
batch run, but on an earlier export, `4acd14d6…`) the grades are the same ten;
the 125 °C extrema differ by at most 0.38 µA (`sf`/125 °C: 13.177 →
13.554 µA) and the −40 °C extrema by at most 0.08 µA (`tt`/−40 °C: 0.838 →
0.918 µA). Every extremum is at least 45× inside the ±1 mA limit.

### Inconclusive units and their dispositions

`fail_on_diagnostic: nonconvergence` stays. An inconclusive unit is not
counted as a pass, here or in any deck grade above. "Untrusted" means the
unit's values are retained for comparison only.

| Deck | Unit | Diagnostic | Disposition |
|---|---|---|---|
| Sweep B | `tt`/−40 °C | `nonconvergence` (dynamic gmin stepping failed) | Still ungraded. Both decks inconclusive. Untrusted P4 peak 101.545 µA. |
| Sweep B | `sf`/−40 °C | `nonconvergence` | Still ungraded. Both decks inconclusive. Untrusted P4 peak 61.588 µA; the unit's `ja_pre_*` and `ja_mpx_t` rows also read over limit and are ungraded with it. |
| Sweep B | `ff`/−40 °C | `nonconvergence` (production) | Still ungraded in production. The trace deck converged at this unit and reads the same pad extrema (142.218 µA), so a converged solve exists and misses P4; the production grade is not changed by that. |
| Sweep B | `ss`/−40 °C | `nonconvergence` | Still ungraded. Both decks inconclusive. Untrusted P4 peak 69.508 µA. |
| Sweep B | `fs`/−40 °C | `nonconvergence` (production) | Still ungraded in production. The trace deck converged and reads the same pad extrema (156.352 µA); see above. |
| Ramp | `tt`/−40 °C | `nonconvergence`, `singular_matrix` | Still ungraded. Untrusted peak 0.918 µA against the ±1 mA excursion limit; not counted as a pass. |
| Ramp | `sf`/−40 °C | `nonconvergence`, `singular_matrix` | Still ungraded. Untrusted peak 0.387 µA; not counted as a pass. |
| Sweep A | `tt`/−40 °C | `nonconvergence` | Still ungraded. Untrusted P4 peak 1.104 µA; `ja_pre_xpa`, `ja_pre_xpb`, `ja_mpx_t` read over limit and are ungraded with it. |
| Sweep A | `sf`/−40 °C | `nonconvergence` | Still ungraded. Untrusted P4 peak 0.747 µA; 32 `ja_*` rows read over limit and are ungraded with it. |
| Sweep A | `sf`/125 °C | `nonconvergence` | Still ungraded, and the only 125 °C unit that does not converge in any deck. Untrusted P4 peak 1.761 µA; no other row over limit. |
| Sweep A | `ff`/−40 °C | `nonconvergence` | Still ungraded. Untrusted P4 peak 1.059 µA; no other row over limit. |
| Sweep A | `ss`/−40 °C | `nonconvergence` | Still ungraded. Untrusted P4 peak 1.172 µA; 26 `ja_*` rows read over limit and are ungraded with it. |
| Sweep A | `fs`/−40 °C | `nonconvergence` | Still ungraded. Untrusted P4 peak 1.260 µA; no other row over limit. |

What was ruled out, and what was not. For the P4 question these units are
not hiding a pass: the differential current is a resistive mesh current, so
it does not depend on the solve's temperature path, and where the trace deck
did converge (`ff`, `fs` at −40 °C) the miss is 7–8×. For the convergence
itself nothing was closed here: #176's cause (cold starts on nodes with no
unpowered DC path) stands. Of the variants, only V9 was run at −40 °C
(`ss`, Sweep B): it did not solve within 900 s. Weakening the well clamps,
the gate ties and the gate-to-well ties (V2, V3, V7) removes DC paths from
exactly such nodes, and V9, which weakens the first two and lengthens the
switch, turns the converged `ss`/125 °C Sweep A unit inconclusive;
lengthening the pad switches (V4) touches no floating node and is the only
lever here that does not go against this diagnostic.

### Powered common-mode regression at G75

The powered driver is unchanged, and the fleet run reproduces the pre-change
report exactly: 51 of 75 conditions pass, the same 24 miss, and V_OS and V_OD
move 0 mV. The numbers are in the `sim/driver-dc` record,
["G75 on the fleet for the unchanged driver"](../driver-dc/RECORD.md).

### What this does not close

- **Row P4.** Not met on the committed circuit, by 1.55× in Sweep A and
  10.3× in Sweep B at the hot `fs` corner, and at every converged Sweep B
  unit. The limit was not edited. The ruling #174's second acceptance
  criterion asks for is requested as a ranked operator decision in #325,
  whose question is now whether to adopt and deck-grade the V9 candidate, to
  direct a redesign that leaves the pad switch alone, or to re-rule the
  limit.
- **A deck grade for any variant.** V2–V8 exist at `fs`/125 °C only and V9
  at five single corners. Before V9 or any other variant is adopted it needs
  the two ten-unit sweeps and the ramp on the fleet, the powered G75 grid and
  the powered transient benches (#166, #168): doubling the pad switch's
  channel length doubles its on-resistance, and no bench here measures what
  that costs. V9 also has to recover the `ss`/125 °C Sweep A unit it makes
  inconclusive.
- **Layout and analog signoff.** Untouched, because no netlist changed. The
  #185 and L=150 µm sense-resistor caveats in the addendum above still stand.
- **The cold-start nonconvergence** (#176), unchanged: five Sweep B units and
  two ramp units here.
- **Fleet capacity.** The three production decks and the G75 grid each
  needed one to four submissions before the fleet admitted them; the job
  that ran is the one named above, and every refused submission waited its
  full 600 s. The Sweep A trace deck was refused four times and did not run.
  The V9 candidate decks were refused or left pending in the same way (see
  above) and have no fleet results. No deck was run on this host.

## Addendum 2026-12-24 — the V9 candidate deck-graded on the fleet: P4 met at every converged unit, four converged units and two G75 conditions lost, not adopted (issue #325)

**Simulated, not measured; graded against the PROPOSED rows (DR-008, DR-010).
Append-only.** This is the deck grade #325's route asked for: the V9 sizes as
a candidate, graded on the production decks at one base revision. **No netlist
change is adopted and `design/` on `main` is unchanged.** The candidate brings
row P4 inside ±20 µA at every unit that converges, and fails three of the
issue's acceptance criteria: the Sweep A `ss`/125 °C unit, which converges and
passes on the base, is inconclusive; three more units that converge on the
base do not on the candidate; and two powered G75 conditions that pass on the
base miss E1 on the candidate. Four more decks (the standoff and three
transient legs) were not admitted by the fleet. The route was auto-selected under `--yolo`
(confidence 73 %), not an operator ruling. Nothing in `spec/` or any decision
record was edited, and no limit, criterion or `fail_on_diagnostic` setting was
changed. All three unpowered decks below ran with `fail_on_diagnostic:
nonconvergence` as committed.

### Verdict in one paragraph

On the fleet decks the V9 candidate meets the pad-current limit wherever it
converges, and pays for it in convergence and in the powered driver. **Sweep
A**: 3 pass, 0 fail, 7 inconclusive (base 3 / 1 / 6); the `fs`/125 °C miss
falls from 31.0905 µA to 3.189 µA and `ff`/125 °C from 15.660 to 3.583 µA, but
`ss`/125 °C, which converges and passes on the base at 1.485 µA, is
`inconclusive` ("Dynamic gmin stepping failed", untrusted 1.433 µA). **Sweep
B**: 5 pass, 0 fail, 5 inconclusive (base 0 / 5 / 5); the four hot units that
fail on the base pass at 11.995 / −11.592, 11.160 / −10.940, 13.418 / −12.173
and 14.073 / −12.282 µA, `fs`/−40 °C converges and passes where the base is
inconclusive, and `ss`/125 °C, which converges and fails on the base, is
`inconclusive`. Every P4a and P4b row passes on every converged unit of both
decks. **Ramp**: 7 pass, 0 fail, 3 inconclusive (base 8 / 0 / 2); the largest
excursion is 43.855 µA at `ff`/125 °C against ±1 mA, and the `ss`/−40 °C and
`fs`/−40 °C units that pass on the base are `inconclusive`. **Powered G75**
(`sim/driver-dc`): 53 of 75 conditions pass every row (base 51), and two
conditions that pass on the base miss E1, by 1.8 and 3.0 mV. **Powered
transient** (`sim/driver-tran`): the base 1 Gb/s G75 leg is on the fleet; the
candidate legs and the 400 Mb/s base leg were not admitted, so that
comparison is not graded, and a paired single-condition probe at nominal
gives the cost as numbers (eye height −39.7 mV at 1 Gb/s and −34.4 mV at
400 Mb/s, no row changed). **Row P4c** was not re-read: its deck was not
admitted. So the candidate meets the pad-current limit and is not adopted. A
single-corner probe names the `ss`/125 °C loss and a way back that is a bench
change rather than a limit change (below); the powered cost is in the two
powered records.

### Provenance

| Field | Value |
|---|---|
| Repo base commit | `d714b3c274b666823a26be6b2cdc5147af4f09e9` (`main`, the merge of #329), posted on #325 and #186 before the netlist edit; #186 was open and unmerged throughout |
| Candidate | the V9 sizes as ten instance edits: `drv_slice.sch` `MSPA`/`MSPB` L = 0.3 µm, `MWPA`/`MWPB` L = 8 µm, `MGT2A`/`MGT2B` L = 8 µm W = 0.5 µm; `predriver.sch` `MWP_PWM_GPA`/`MWP_PWM_GPB`/`MWP_PWE_XPA`/`MWP_PWE_XPB` L = 8 µm. `MGT2A/B` carry the #202 `W = 0.5` annotations (`ad=as=0.145 pd=ps=1.58 nrd=nrs=0.58`), not the probed patch's `W = 4` set, so the graded netlist is not the one the December 24 probes ran. Exports regenerated with `klt netlist --block --backend local` at the repo pins (`predriver.spice` klt 0.8.0, `driver.spice` and `lvds_tx_analog.spice` klt 0.9.1). The whole change is [candidate.patch](results/issue-325/candidate.patch), which reproduces these hashes from the base tree and reverses cleanly |
| Design netlist SHA-256 | candidate: top-level export `14cd1e4cc8ace27eb82d8184706f1f96e8242e5e2d60cbb6a11b964ecfb3a7ce`, standalone driver `fa2255fba8d8d9281bf065c487e78e03e5ebb9b74ad9ecc01d6076461a75a432`, predriver `84869073b6a8d0d12872c2629b98f99df0f086c38a3839be504e243751780c96`. Base (`main`): `57d2db97…`, `3adb16c4…` |
| Request SHA-256 | the production requests, unedited: `request-sweep-a.json` `ebea37d81455f6bc96d3138f784a8ba9d69631b03d33fdb31e342801e4a8b6cc`, `request-sweep-b.json` `ad84aea8a70477ed070fcdbbf8ed0cc0f6babf41ff8e0b240200a28e9e6123b3`, `request-ramp.json` `29376173700c081a8f76854f443e1254e6835c41ec97464403a96a1cae5c3e13`, `request-standoff.json` `09362f03b3f230639353830515e249ae82ba1ef24decb7e786644cdbc80ceaef` |
| Testbench SHA-256s | unchanged: `tb_unpowered.spice` `80edfed1…`, `tb_sweep_a.spice` `f6c6e439…`, `tb_sweep_b.spice` `3dd141d7…`, `tb_ramp.spice` `8f45d4ac…`, `tb_standoff.spice` `fbc959e3…` |
| PDK / models | sky130A, open_pdks `f6eeac7dad085ffcc829ccfd721f7b4ce39edcf7`; model library SHA-256 `17c208a699228f5acb87bf59c09c22a4c4d3937b6766b4957737d34e8e075f64`; model inputs staged with every job (`options.stage_model_inputs`) |
| Client / engine | klt `0.10.11.dev1159+gdfacaa51dee3` (every fleet job and every probe), runner klt `0.10.0` (`runner_compatibility: match`); ngspice 47 on the fleet (binary SHA-256 `b53a1e335ff21d2f…`) and on the dispatch host for the probes (`39ca1adb8266…`) |
| Base legs | the December 24 fleet runs above (`results/issue-174/`), same base revision, same requests, same bench: `design/` is unchanged between them |
| Results | `results/issue-325/`: one report and one receipt per deck that ran, the submission ledger of every deck, `candidate.patch`, and `probes/` |
| Jobs (batch) | see "Fleet receipts" below |
| Grading tool | [summarize_p4.py](summarize_p4.py) reads each unit's P4 grade from its four pad-current extrema and joins base and candidate per unit; it reproduces the December 24 tables to the printed digit (`python3 -m unittest discover -s sim/unpowered-pad`) |

Every candidate report's netlist closure carries the committed testbench and
the candidate export `14cd1e4c…`; the base reports carry `57d2db97…`.

#### Sweep A — candidate: 3 pass, 0 fail, 7 inconclusive (base: 3 pass, 1 fail, 6 inconclusive)

Both pads swept together 0–2.4 V. "Base" and "Candidate" are each unit's
klt grade over every P4, P4a and P4b row; the peak is the largest |i_pad| of
the four extrema in µA. INC is a reported convergence diagnostic; an INC
row's values are kept for comparison and are not a pass.

| Process / °C | Base | Base peak (µA) | Candidate | Candidate peak (µA) | Pad | Candidate high pad max / low pad min (µA) | Candidate rows failing besides the four pad currents |
|---|---|---:|---|---:|---|---:|---|
| tt / −40 | INC | 1.104 | INC | 0.807 | P/N | 0.807 / −0.670 | 23 rows: 19 `ja_*`, 4 `wt_*` (unconverged) |
| tt / 125 | PASS | 3.722 | PASS | 2.275 | P/N | 2.275 / 0.000 | none |
| sf / −40 | INC | 0.747 | INC | 1.626 | P/N | 1.626 / −0.409 | 23 rows: 19 `ja_*`, 4 `wt_*` (unconverged) |
| sf / 125 | INC | 1.761 | INC | 1.758 | P/N | 1.758 / 0.000 | `gw_main_a`, `gw_main_b` (unconverged; 0.3278 V) |
| ff / −40 | INC | 1.059 | INC | 1.054 | P/N | 1.054 / −0.683 | 17 rows: 14 `ja_*`, 3 `wt_*` (unconverged) |
| ff / 125 | PASS | 15.660 | PASS | 3.583 | P/N | 3.583 / −0.000 | none |
| ss / −40 | INC | 1.172 | INC | 1.292 | P/N | 1.292 / −0.920 | 22 rows: 18 `ja_*`, 4 `wt_*` (unconverged) |
| ss / 125 | PASS | 1.485 | **INC** | 1.433 | P/N | 1.433 / −0.000 | none (unconverged) |
| fs / −40 | INC | 1.260 | INC | 1.228 | P/N | 1.228 / −1.144 | 17 rows: 14 `ja_*`, 3 `wt_*` (unconverged) |
| fs / 125 | FAIL | 31.091 | **PASS** | 3.189 | P/N | 3.189 / 0.000 | none |

The one miss on the base is gone: the pad switch's own hot off-current falls
9.8× with its channel length doubled, as the V4 and V9 probes said. No
candidate unit fails. The cost is the `ss`/125 °C unit, the only unit that
changes from a base pass: it reports "Dynamic gmin stepping failed" and is
recovered by true gmin stepping, which `fail_on_diagnostic` grades
inconclusive. On the three converged units the well-tracking reading
`wt_main` is 0.104, 0.167 and 0.086 V (base 0.012, 0.013, 0.010 V) and the
gate-to-well reading `gw_main` 0.217, 0.176 and 0.130 V (base 0.174, 0.131,
0.075 V), all inside the 0.3 V limit.

#### Sweep B — candidate: 5 pass, 0 fail, 5 inconclusive (base: 0 pass, 5 fail, 5 inconclusive)

The differential partner pattern. The high pad's maximum and the low pad's
minimum are the two differential currents.

| Process / °C | Base | Base peak (µA) | Candidate | Candidate peak (µA) | Pad | Candidate high pad max / low pad min (µA) | Candidate rows failing besides the four pad currents |
|---|---|---:|---|---:|---|---:|---|
| tt / −40 | INC | 101.545 | INC | 70.641 | N | 65.686 / −12.245 | 9 rows: `gw_main_*`, `wt_*`, 6 `ja_*` (unconverged) |
| tt / 125 | FAIL | 127.375 | **PASS** | 11.995 | P/N | 11.995 / −11.592 | none |
| sf / −40 | INC | 61.588 | INC | 19.594 | N | 14.450 / −11.621 | 11 rows: `gw_main_*`, `wt_*`, 8 `ja_*` (unconverged) |
| sf / 125 | FAIL | 86.436 | **PASS** | 11.160 | P/N | 11.160 / −10.940 | none |
| ff / −40 | INC | 142.218 | INC | 12.973 | P/N | 12.973 / −12.970 | none (unconverged) |
| ff / 125 | FAIL | 178.934 | **PASS** | 13.418 | P/N | 13.418 / −12.173 | none |
| ss / −40 | INC | 69.508 | INC | 13.307 | P | 13.307 / −13.059 | `ja_ntg_e`, `ja_ntg_m`, `ja_pre_xna`, `ja_pre_xnb` (unconverged) |
| ss / 125 | FAIL | 93.498 | **INC** | 11.217 | P/N | 11.217 / −11.047 | none (unconverged) |
| fs / −40 | INC | 156.352 | **PASS** | 13.192 | P/N | 13.192 / −13.187 | none |
| fs / 125 | FAIL | 206.324 | **PASS** | 14.073 | P/N | 14.073 / −12.282 | none |

Every unit that fails on the base and converges on the candidate passes, and
so does `fs`/−40 °C, which is inconclusive on the base; the candidate's
converged readings are 11.2 to 14.1 µA on the high pad and −10.9 to −13.2 µA
on the low pad. The `fs`/125 °C values equal the V9 probe's to the printed
digit (14.073 / −12.282 µA), so the #202 annotations on `MGT2A/B` do not move
the reading there. `ss`/125 °C is the one unit the candidate loses: it
converges on the base (93.498 / −93.011 µA, a P4 miss with every P4a and P4b
row passing) and is inconclusive on the candidate. On the five converged
units the gate-to-well reading `gw_main` is 0.0014 to 0.0018 V (base 0.133 to
0.152 V): with the weaker gate tie `XMGT2` each switch gate sits on the well
instead of between the well and its pad, which is what removes the pad-to-pad
current. The well-tracking reading `wt_main` is 0.160 to 0.238 V (base 0.202
to 0.247 V) and the worst oxide reading, `tox_main_ox` at `sf`/125 °C, is
1.5265 V against 1.98 V.

#### Ramp — candidate: 7 pass, 0 fail, 3 inconclusive (base: 8 pass, 0 fail, 2 inconclusive)

The graded quantity is the ±1 mA pad-current excursion over the 2.4 ms supply
ramp.

| Process / °C | Base | Base peak (µA) | Candidate | Candidate peak (µA) | Pad | Candidate high pad max / low pad min (µA) | Candidate rows failing besides the four pad currents |
|---|---|---:|---|---:|---|---:|---|
| tt / −40 | INC | 0.918 | **PASS** | 0.008 | P | 0.008 / −0.000 | none |
| tt / 125 | PASS | 11.477 | PASS | 11.955 | N | 11.955 / 0.002 | none |
| sf / −40 | INC | 0.387 | INC | 0.498 | N | 0.020 / −0.498 | none (unconverged) |
| sf / 125 | PASS | 13.630 | PASS | 3.385 | N | 3.353 / 0.023 | none |
| ff / −40 | PASS | 0.544 | PASS | 0.067 | N | 0.067 / −0.004 | none |
| ff / 125 | PASS | 21.875 | PASS | 43.855 | N | 43.854 / 0.029 | none |
| ss / −40 | PASS | 0.004 | **INC** | 0.004 | P | 0.004 / −0.000 | none (unconverged) |
| ss / 125 | PASS | 5.304 | PASS | 2.467 | N | 2.422 / 0.004 | none |
| fs / −40 | PASS | 0.007 | **INC** | 0.005 | P | 0.005 / −0.000 | none (unconverged) |
| fs / 125 | PASS | 7.160 | PASS | 3.870 | N | 3.870 / −0.000 | none |

No converged unit is within a factor of 20 of ±1 mA: the largest excursion is
43.855 µA at `ff`/125 °C, double the base's 21.875 µA there. The ramp gains
`tt`/−40 °C and loses the `ss`/−40 °C and `fs`/−40 °C units, both of which
pass on the base; all three are microampere-level cold-start solves.

### Units that converge on the base and not on the candidate

`fail_on_diagnostic: nonconvergence` stays. Each of these is named for the
issue's third criterion and none is counted as a pass.

| Deck | Unit | Base | Candidate | Candidate diagnostic | Untrusted candidate reading |
|---|---|---|---|---|---:|
| Sweep A | `ss`/125 °C | converged, pass, 1.485 µA | inconclusive | `nonconvergence`: dynamic gmin stepping failed; recovered via true gmin stepping | 1.433 µA per pad |
| Sweep B | `ss`/125 °C | converged, P4 fail at 93.498 / −93.011 µA | inconclusive | `nonconvergence`: dynamic gmin stepping failed; recovered via true gmin stepping | 11.217 / −11.047 µA |
| Ramp | `ss`/−40 °C | converged, pass, 0.004 µA | inconclusive | `nonconvergence`: dynamic gmin stepping failed; recovered via true gmin stepping | 0.004 µA |
| Ramp | `fs`/−40 °C | converged, pass, 0.007 µA | inconclusive | `nonconvergence`: dynamic gmin stepping failed; recovered via true gmin stepping | 0.005 µA |

The other eleven inconclusive candidate units are inconclusive on the base
too: Sweep A `tt`/−40, `sf`/−40, `sf`/125, `ff`/−40, `ss`/−40 and `fs`/−40 °C;
Sweep B `tt`/−40, `sf`/−40, `ff`/−40 and `ss`/−40 °C; ramp `sf`/−40 °C
(`nonconvergence` and `singular_matrix`, as on the base). Their untrusted P4
readings are in the three tables. On the cold Sweep B units the candidate's
untrusted pad currents (12.97 to 70.64 µA) are lower than the base's (61.59
to 142.22 µA), which is what a resistive mesh current does when its ties are
weakened; it is not a grade.

Units that converge on the candidate and not on the base: Sweep B `fs`/−40 °C
(pass, 13.192 / −13.187 µA) and ramp `tt`/−40 °C (pass, 0.008 µA).

### The `ss`/125 °C loss, and what recovers it

Local single-corner probes on the production Sweep A request at `ss`/125 °C,
one unit each, `--backend local` ([probes/](results/issue-325/probes/), with
the requests and `probes.json`). They are probes, not deck grades, and they
change no request that a deck ran.

| Circuit | `options.ngspice_options` | Unit | Pad current (µA) | Diagnostic |
|---|---|---|---:|---|
| candidate | none (the deck's) | inconclusive | 1.4332 | dynamic gmin stepping failed |
| candidate | `gminsteps: 100` | inconclusive | 1.4338 | gmin stepping failed, recovered by source stepping |
| candidate | `gminsteps: 100`, `srcsteps: 100` | inconclusive | 1.4332 | gmin stepping failed |
| candidate | `itl1: 400` | **pass** | 1.4332 | none: the direct solve converges |
| base | none (the deck's, fleet) | pass | 1.485 | none |
| base | `itl1: 400` | pass | 1.4854 | none |
| base | `itl1: 400`, `sf`/125 °C | inconclusive | 1.7609 | dynamic gmin stepping failed |
| candidate | `itl1: 400`, `sf`/125 °C | inconclusive | 1.7580 | dynamic gmin stepping failed |

With ngspice's DC iteration limit raised from its default 100 to 400 the
candidate's `ss`/125 °C unit converges directly, with no stepping and no
diagnostic, at the same 1.4332 µA the untrusted reading gives; more gmin or
source steps do not help. So this unit's loss is not a floating node with no
DC path (#176's cold-start mechanism): the Newton solve at one sweep point
runs out of iterations, and the homotopy that follows is what the bench
refuses to trust. The same setting leaves the base's converged `ss`/125 °C
reading at 1.485 µA and does not recover `sf`/125 °C on either circuit, and on
the base's `tt`/−40 °C unit it did not finish inside the deck's 600 s. It is
therefore a candidate bench change, to be made on its own with both circuits
re-graded, not part of this grade; it is recorded here because the route
needs "a way back for the convergence it costs" and this is one.

Two more probes read the adopted-form netlist in Sweep B at hot corners the
deck then confirmed: `fs`/125 °C 14.0728 / −12.2816 µA and `sf`/125 °C
11.1596 / −10.9399 µA, both passing every row.

### Row P4c (standoff): not re-read

`request-standoff.json` was submitted seven times and refused at every launch
(30 refusals, all `batch_no_capacity`); the fleet did not admit it, and a
single-corner probe does not substitute for the deck. Row P4c therefore stands
as last read, on the base circuit (the addendum of 2026-12-07: 8 of 10 units
passing, none failing). The candidate changes the geometry of one pad-facing
junction the row reads, `XMGT2A/B` at their sources (diffusion area 1.16 →
0.145 µm² each), and leaves every other pad-facing junction's area and
perimeter as they are; whether that moves the row is what the deck would have
read.

### Fleet receipts

Every deck was submitted from the checkout root with `PDK_ROOT` at the pinned
install, `--backend batch --wait-for-capacity 600`, as the December 24 recipe
writes them. A refused launch (`batch_no_capacity`, shared vCPU budget) was
resubmitted under the same flags with a fresh 600 s budget; no deck was run
locally. The fleet held six launch reservations from more than 31 hours
earlier, 192 of its 224 vCPU, when the pass began, and thirteen holding
416 vCPU with no instance running when it was stopped, so it admitted five of
the nine decks: 120 launches were refused over 33 submissions. The 28 job
records that were never launched were cancelled afterwards. Every submission,
with its job id and refusal count, is in
[fleet-submissions.json](results/issue-325/fleet-submissions.json).

| Deck | Job that ran | Refused submissions before it | Capacity wait / run | Report and receipt |
|---|---|---|---|---|
| Sweep A (10 units) | `klt-sim-37d2227c39d2` | `klt-sim-d16b99d5acae` (its whole 600 s), then 3 refusals | 185 s / 159 s | [report](results/issue-325/report-sweep-a.json.gz), [receipt](results/issue-325/batch-sweep-a/batch-receipt.json) |
| Sweep B (10 units) | `klt-sim-8b5eaa5a85ef` | three earlier submissions, refused | 19 s / 340 s | [report](results/issue-325/report-sweep-b.json.gz), [receipt](results/issue-325/batch-sweep-b/batch-receipt.json) |
| Ramp (10 units) | `klt-sim-547fd2993d24` | `klt-sim-c3a355effc06` (its whole 600 s), then 3 refusals | 335 s / 83 s | [report](results/issue-325/report-ramp.json.gz), [receipt](results/issue-325/batch-ramp/batch-receipt.json) |
| Standoff (10 units) | not admitted | seven submissions, 30 refusals | — | none |
| G75 (75 conditions), candidate | `klt-sim-c4cf0af6e736` | `klt-sim-c4f0002e9f58` (its whole 600 s), then 5 refusals | 404 s / 149 s | [report](../driver-dc/results/issue-325/report.json.gz), [receipt](../driver-dc/results/issue-325/batch-g75/batch-receipt.json) |
| Transient base, 1 Gb/s (75 conditions) | `klt-sim-26ef5c79bd38` | 1 refusal, in the same attempt | 26 s / 595 s | [report](../driver-tran/results/r4-v9/base-1g/report-1g.json.gz), [receipt](../driver-tran/results/r4-v9/base-1g/batch-receipt.json) |
| Transient candidate, 1 Gb/s; base and candidate, 400 Mb/s | not admitted | 5, 5 and 5 submissions; 19, 13 and 20 refusals | — | none |

A receipt's `state` reads `failed` whenever the runner exits non-zero for a
report with failing or inconclusive units; `unit_count` and the report show
that every unit completed.

### What this does not close

- **Row P4.** Still not met on the committed circuit, which is unchanged. The
  candidate meets ±20 µA on both pads at all eight units of the two sweeps
  that converge on it, and fails three acceptance criteria of #325: the
  Sweep A `ss`/125 °C unit (criterion 3), the named Sweep B `ss`/125 °C and
  ramp `ss`/−40 °C and `fs`/−40 °C units (criterion 3), and the two powered G75
  conditions (criterion 5). The limit was not edited.
- **The G75 transient comparison and row P4c.** Not graded on the candidate:
  the fleet did not admit those four decks. The transient base leg at 1 Gb/s
  and a paired nominal probe are what `sim/driver-tran/RECORD.md` carries.
- **A decision on the way forward.** The evidence now says the limit is
  reachable at every hot corner without touching the pad switch's topology
  and at a measured powered cost, and that three things stand between the
  candidate and adoption: a DC iteration limit in the bench, two `sf`/125 °C
  E1 margins of 1.8 and 3.0 mV, and a transient cost stated so far at one
  condition. Each is a new decision or a new bench change; none is made here.
- **The cold-start nonconvergence** (#176), unchanged: eleven units here are
  inconclusive on both circuits.
- **Layout and analog signoff.** Untouched, because no netlist changed.
- **Fleet capacity.** The stale reservations above refused or delayed every
  deck in this pass; they are reported as harness friction.

## Addendum 2026-12-25 — Unpowered pad checks after integrating the #166 resize

The resized circuit is PR #186 at `61263892a34f3e8daa113cfcb9e69b6debae0247`,
including `main` at `dee16ac2baab2706e0323702d42aa832292df514`. The V9 column
adds the ten #325 device edits to scratch copies of that circuit's SPICE
exports using [v9-spice.patch](results/issue-166-merged/v9-spice.patch). The
operating circuit on the PR uses the #166 resize.

### P4 pad-current sweeps

P4 grades the absolute current on each pad against 20 µA. A timeout or
nonconvergence leaves the unit ungraded. The peaks in the table use only
units with a graded result.

| Circuit | Deck | Pass | Fail | Inconclusive | Timed out | Peak magnitude (µA) | Report |
|---|---|---:|---:|---:|---:|---:|---|
| #166 resize | Sweep A | 4 | 1 | 4 | 1 | 39.514 | [report](results/issue-166-merged/resized-sweep-a.json.gz) |
| #166 resize | Sweep B | 0 | 5 | 2 | 3 | 215.873 | [report](results/issue-166-merged/resized-sweep-b.json.gz) |
| #166 resize + V9 | Sweep A, 125 °C | 4 | 0 | 1 | 0 | 4.224 | [report](results/issue-166-merged/resized-v9-sweep-a-125c.json.gz) |
| #166 resize + V9 | Sweep B | 3 | 0 | 4 | 3 | 14.398 | [report](results/issue-166-merged/resized-v9-sweep-b.json.gz) |

The V9 Sweep A table uses the 125 °C probe results. The cold points for those V9 sweeps have no grade in this record.

At `fs` / 125 °C, V9 reduced the Sweep A maximum from 39.514 to
3.857 µA and the Sweep B maximum from 215.873 to 14.398 µA. The resize still
misses P4. See the [powered G75 comparison](../driver-dc/RECORD.md#addendum-2026-12-25--g75-rerun-on-the-merged-166-driver)
for the separate cold-corner failures and the run provenance.

### P4c standoff

Both pads were forced to 2.4 V with both supplies off at each of the ten
process/temperature conditions in `request-standoff.json`. Each passing
condition meets the ±1 µA limit for all twelve junctions and the two
±100 pA current-balance checks in that request.

| Circuit | Pass | Fail | Inconclusive | Largest graded junction current | Report |
|---|---:|---:|---|---:|---|
| `main` | 9 | 0 | 1 (`fs` / 125 °C) | 0.664 nA | [main](results/issue-166-merged/main-standoff.json.gz) |
| #166 resize | 8 | 0 | 2 (`tt` / −40 °C, `sf` / 125 °C) | 0.664 nA | [resized](results/issue-166-merged/resized-standoff.json.gz) |
| #166 resize + V9 | 7 | 0 | 3 (`ff` / 125 °C, `ss` / −40 °C, `fs` / −40 °C) | 0.664 nA | [resized + V9](results/issue-166-merged/resized-v9-standoff.json.gz) |

All inconclusive standoff units reported nonconvergence. At `fs` / 125 °C
the whole-pad current falls from 39.514 µA per pad on the resized circuit to
3.857 µA with V9. The main-slice P-side PMOS terminals account for
29.529 µA of the resized pad current and 1.133 µA with V9. The standoff
request records those pad currents as observers and grades the individual
junction currents. Sweep A and Sweep B carry the whole-pad grades for P4.

## Addendum 2026-12-29 — netlist provenance and grading scope of the #277 runs (issue #277, PR #279 review)

This corrects how the 2026-12-07 #277 addendum reads today. No simulation was
run for it and no reading changes.

- **Netlist.** That addendum's grid and iso-current runs used
  `design/lvds_tx_analog.spice` `4acd14d6…`. Its "unchanged" is relative to
  the November 30 record, not to the committed export, which is now
  `43c5adcf…`. The netlist the runs used is kept at
  `results/issue-277/lvds_tx_analog.spice`, and the iso-current deck and its
  analysis are rendered from that copy. The committed export derives the same
  118 node pairs. The #277 grid and iso-current bench have not been re-run on
  it, so their voltages and currents do not describe the resized devices.
- **Binding corners.** `p4a-binding.json` and the table above give the binding
  corner over the converged 125 °C units only. No binding corner exists over
  the full grid, and no P4a corner verdict.
- **Grading scope.** The runs graded all 122 cards under P4a. The current
  requests grade the 92 cards of the p+/n-well and n-well/p-substrate classes.
  The 30 n+/p-substrate cards are ungraded diagnostics until #234 amends the
  row. The requests as run are in `results/issue-277/request-sweep-{a,b}.json`.
- **P4.** P4 still fails: 31.09 µA (Sweep A) and 286.10 µA (Sweep B) on
  `4acd14d6…` against 20 µA. Later figures on later netlists are in
  `DR-012` §3; none is recorded here for `43c5adcf…`.

## Addendum 2026-12-29 — junction branch currents and archived probe identities (#277)

The iso-current table of December 7 used terminal currents. On the same
`4acd14d6…` geometries, the corrected deck reads the BSIM4 drain/body diode
current for each MOS and the series ammeter for the pad diode. All ten
process/temperature units converged with 90 readings each, including four
independent terminal meters on j14. The run used local ngspice 47
(binary SHA-256 `ac0358a190b4…`), klt 0.10.0 and sky130A
open_pdks `f6eeac7d…`. The batch client lacked the AWS CLI.
[Run report](results/issue-277/report-isocurrent-junction.json.gz)

At `fs`, 125 °C and 0.30 V, j14 draws 4.40019 nA through the drain.
The well receives 4.05623 nA, the source receives 0.343957 nA and the
gate reads zero. The intrinsic diode reads 4.05623 nA. The fitted
ideality over 0.25–0.30 V moves from 1.34502 (drain) to 1.35931 (diode).
Across all 130 hot fits, the largest split between the adjacent voltage
intervals is 0.002626 and the largest deviation from a model card is
0.003993, both at j21, `tt`. At −40 °C the gmin floor still precludes a fit.
[Corrected fits and pair sums](results/issue-277/p4a-isocurrent-junction.json)

At 125 °C and 0.30 V the largest modelled pair draws 2.717632 µA at `fs`.
The maximum sum over the 106 modelled pairs is 11.820281 µA at `ss`.
DR-012 scopes those figures to the archived geometries. The five-corner
junction-current bound for the resized `43c5adcf…` export is open.
[DR-012](../../spec/decision-records/DR-012-p4a-forward-limit-isocurrent-bound.md)

To repeat the corrected grid with the pinned PDK and tools, run from the
repository root with `PDK_ROOT` set to the installation containing `sky130A`.

```sh
python3 sim/unpowered-pad/gen_isocurrent.py
klt sim sim/unpowered-pad/request-isocurrent.json --backend local --report-out report-isocurrent-junction.json.gz
python3 sim/unpowered-pad/p4a_isocurrent.py
```

The last command renders the committed corrected report. For the December 7
terminal-current measurement, the as-run deck and request are beside its
report in `results/issue-277/`. The corresponding renderer is
`python3 sim/unpowered-pad/p4a_isocurrent.py --terminal`.

The binding-corner replay now reads both observer includes, the XTB pin
connections, the DUT export and the graded requests from the December 7
archive. It checks the three circuit input hashes against each sweep's
report before resolving the probes. The replay gives 0.0545148 V for
`ja_mpx_t_main` in Sweep A, from `xtb.xdrv.xsl_main.top` to
`xtb.xdrv.xsl_main.xmpw` (p+/n-well), including after a rename in the
live bench. [Binding corners](results/issue-277/p4a-binding.json)

### Clarification of the iso-current quantities (2026-12-29)

The iso-current figures recorded above as "per diffusion" or for an
"individual diffusion" are **per schematic device terminal, including
multiplicity**: the total of all `m` parallel copies, not one unit diffusion.
In particular the 2.19 µA ESD clamp drain is four copies and the 1.26 µA main
pull-down drain is eleven. No reading or node-pair sum changes, and no
per-unit-device limit is proposed.
