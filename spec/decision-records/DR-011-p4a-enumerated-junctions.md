# DR-011: Proposed pad-reachable junction list for row P4a

- **Status**: proposed. Agents do not ratify; row P4a's text, its 0.3 V limit, `DR-008` and every recorded verdict are **unchanged**.
- **Date**: 2026-12-07
- **Author**: builder agent (issue #277)
- **Basis**: The 2026-12-01 operator ruling on #211 calls for adding n+/p-substrate to P4a in both the target spec and DR-008. PR #234 carries those amendments. Adoption of the three-class list depends on that amendment landing and this record being ratified.
- **Supersedes**: none
- **Number**: `main` ends at `DR-010`; PR #79 proposes `DR-009`. `DR-012` (the 0.3 V limit at 125 °C) lands with this record.

## Context

Row P4a asks that every junction of the pad-facing devices be reverse-biased
or at most 0.3 V forward, reported per device. Until now "the pad-facing
devices" was an illustrative list, and the unpowered-pad bench probed it with
gaps PR #234 named: the `XMBN1` source and `XMBN2` drain (NBR), the
substrate-to-well junctions of the four isolation wells, and the
isolation-gate-driver drains had no probe, and three probe families pooled
four nodes each (`ja_tg*`, `ja_ntg*` over the transmission-gate groups,
`ja_mpx_*` over the four slices). With a list that is "illustrative, not
exhaustive" no finite report can close the row, and a pooled reading cannot
say which device produced it.

The list has to come from the netlist rather than from reading it, because
it is large and it moves: the committed `design/lvds_tx_analog.spice`
(`43c5adcf…`, 267 PDK devices once flattened) carries **118** distinct
pad-reachable junctions on **156** devices.

**Two netlists.** The grid and iso-current runs behind this record and
`DR-012` used the earlier export `4acd14d6…`, kept at
`sim/unpowered-pad/results/issue-277/lvds_tx_analog.spice`. The design was
resized afterwards. Both exports derive the same 118 node pairs, which
`test_p4a_junction_coverage.py` checks. Every voltage and current quoted from
the #277 runs belongs to `4acd14d6…`; the grid has not been re-run on
`43c5adcf…`.

## Decision

### 1. What "reachable from the pads" means

A junction is reachable when the potential of at least one of its terminals
can be moved by either pad with every rail at 0 V. Whether it can is a
property of the netlist's topology, not of any operating point, so the
rule is stated over elements regardless of how they are biased:

- **Connections.** A MOSFET's drain-source channel (an off channel is an
  operating-point outcome, not a topology property); a MOSFET's
  drain-bulk and source-bulk junctions; a diode's junction; a pfet's
  n-well to p-substrate junction; a resistor's two terminals.
- **Not connections.** Gates (oxide) and capacitors.
- **Models.** These rules are applied only to the exact PDK models the
  netlist uses, listed in `derive_junctions.py`. Any other model, including
  a variant of the same family, is refused until it has its own rule.
- **Wiring.** The DUT's ports take the nodes the bench's `xtb` instance
  connects to them, by position.
- **Anchors.** The rails (VCCD, VDDIO, VSSIO) and the bench's 0 V inputs
  are reached but never crossed: an ideal 0 V source cannot carry the pad
  potential onward, so nothing on the far side of a rail is reachable
  through it.
- **Forward bias** is V(anode) − V(cathode): p+ drain or source to n-well
  for a pfet; p-substrate to n+ drain or source for an nfet; p-substrate
  to n-well for a pfet's well; p-anode to n-cathode for the pad diode,
  which the proposed list groups with the n+/p-substrate pairs.

Two kinds are reachable and still cannot be forward-biased, by
construction rather than by measurement, and carry no probe: a diffusion
whose anode and cathode are the same net (52 in the committed netlist,
for example `XMWVA`'s drain and well, both `WELL`), and a junction whose
two terminals are both anchors (174, for example `XMESD`'s source and
bulk, both VSSIO).

### 2. Proposed junction list

`sim/unpowered-pad/derive_junctions.py` applies that rule to the committed
netlist and prints the list; the appendix below is its output, and
`test_p4a_junction_coverage.py` fails when the two disagree. As of
`43c5adcf…` the list contains **118 junctions** on 47 reachable nodes.
The ratified row names two classes, accounting for 12 n-well/p-substrate
and 76 p+/n-well pairs. The bench also probes 30 n+/p-substrate pairs,
the class that #234 proposes to add. DR-008's 2026-11-23 amendment
explicitly leaves that widening open.

The reachability argument, in the order the pads meet it:

1. **At each pad**: the pad diode's cathode, the ESD NMOS's drain, and in
   each of the four `drv_slice` instances the bottom switch's drain
   (n+/p-substrate, all on the one node pair `VSSIO–PADx`); the top
   switch's drain, the `XMQT` pull-up's source, the `XMBT` diode's source,
   the `XMWP` well-switch's source and the `XMGT2` helper's source
   (p+/n-well, all on `PADx–WELL`).
2. **Through the top switch and the `XMQT` channel to `TOP`**: the source
   switch's drain against its floating well `XMPW`, and the `XMPW`
   well-switch's source, on `TOP–XMPW`; the top switch's source, the
   `XMQT` drain and the `XMPW` well-switch on `TOP–WELL`; and through the
   source switch's channel to VDDIO, `VDDIO–XMPW`.
3. **Through the bottom switch and the `XMBT` channel to `BOT`**: the
   bottom switches' sources, the pull-down `XMNS`'s drain and `XMBN1`'s
   drain on `VSSIO–BOT`; the `XMBT` drains and the N-gate trackers' sources
   on `BOT–WELL`; and through `XMBN1`'s channel to `NBR`, `VSSIO–NBR`.
4. **Through the well-switches' channels to `WELL`**: every pfet bulk in
   the slice against `PADx`, `TOP`, `BOT`, the four gate nets and VCCD,
   and the well against the substrate.
5. **Through the gate trackers' channels to the eight switch-gate nets**
   (`GPA`…`XNB`): each against its slice well (three slices share `XPA`),
   and, in the predriver, the isolation transmission gate's PMOS drain
   against its floating well and its NMOS drain against the substrate.
6. **Through the transmission gates' channels to the eight inner nodes**:
   the thin-oxide output pair's drains against VCCD and the substrate, and
   the transmission gate's sources against the isolation well.
7. **Through the isolation wells**: the `XMWV`/`XMWP` sources against
   VCCD, the gate drivers' drains against the isolation well and the
   substrate, and each isolation well against the substrate.
8. **Through the sense resistors to `VCMS`**: a DC path between the pads
   that carries no junction.

Of the 267 devices, 156 contribute junctions, two are the reachable sense
resistors, and 109 are unreachable: the two `ddr_mux` instances
(36), the three `drv_sel` instances and the driver's bias and current
source (39), and the predriver's pre-output chain (34). Every path from
them to a reachable node passes through a gate or a rail, so row P4a owes
them nothing; their terminal voltages are row P4b's (`core_max`).

### 3. What "reported per device" means for a shared pair

A junction is identified by its anode and cathode nets. Every device
diffusion on the same pair has the same forward bias by construction, so
**one signed probe serves each of them and the derivation lists the
members**. The 118 pairs carry 332 member terminals; the pad's own
`VSSIO–PADP` pair alone carries six (the diode, the ESD clamp's drain and
the four slices' bottom-switch drains). A card per terminal would add 214
probes that read, bit for bit, what another card already reads, which is
the duplication #204 retired when it dropped `gt2_*` as byte-identical to
`gw_*_a`.

### 4. The probes

Both DC requests carry one signed forward-bias probe per pair: 122 cards for
the 118 pairs (four pairs are read twice, by `ja_<slice>_msp_s` and
`ja_<slice>_mqt_d`, a duplication that predates this record and was examined,
not removed, by #262). The 92 cards on the 88 pairs of the two ratified
classes are graded at ≤ 0.3 V under `spec_row` P4a. The 30 n+/p-substrate
cards are **ungraded diagnostics** until the amendment in #234 lands, because
ratified row P4a does not name that class. The #277 runs predate this split
and graded all 122 cards; their requests are kept beside the reports
(`results/issue-277/request-sweep-{a,b}.json`).

- 54 pairs already had a per-pair card and keep it.
- 64 pairs had none and gain a behavioural observer in
  `tb_p4a_junctions.spice`, which the two DC benches include after the
  shared core, and a card in each request: the `XMPW`-referenced junctions
  of each slice (`ja_mpx_{t,v,n}_<slice>`), the NBR stack
  (`ja_<slice>_nbr`), the four diffusions of each transmission-gate group
  (`ja_{tg,ntg}_{m,e,nm,nx}_*` and their `n`-side twins), and the
  isolation wells' junctions to VCCD (`ja_p*_vccd`), to the gate-driver
  drains (`ja_gi*_pw*`, `ja_gi*_nsub`) and to the substrate
  (`ja_p*_nwsub`). The ramp bench does not include that file: it grades no
  P4a probe, and deck text moves this bench's marginal cold starts (the
  #262 tool note), so its deck and its recorded evidence stay as they are.
- The 11 pooled cards (`ja_tg*`, `ja_ntg*`, `ja_mpx_*`) stay in the
  requests as **ungraded diagnostics**: a pooled maximum is the maximum of
  its per-pair probes, so grading it again grades nothing new, and keeping
  it lets the record's earlier readings be compared like for like.

### 5. Corners

The grid evidence for this list is the addendum of 2026-12-07 in
`sim/unpowered-pad/RECORD.md`, with its committed reports
`results/issue-277/report-sweep-{a,b}.json.gz`. Only 125 °C units converged
(4/10 in Sweep A, 3/10 in Sweep B), so **no P4a corner verdict exists and no
binding corner exists over the full grid**. What follows, and the per-probe
"binding corner" in `p4a-binding.json` and the `RECORD.md` table, cover the
converged 125 °C units only, on netlist `4acd14d6…`. All 122 probes read
within 0.3 V at the converged units. The largest converged forward bias
is 0.0557 V (`ja_pre_xpa`, `ss`/125 °C, Sweep A) and 0.2472 V
(`ja_main_mspa_d`, `fs`/125 °C, Sweep B) against the 0.3 V limit, and the
n+/p-substrate and n-well/p-substrate classes read zero to numerical noise at
every converged unit. The open corners are all five −40 °C units of both
sweeps, `sf`/125 °C in Sweep A and `tt`/125 °C and `ss`/125 °C in Sweep B.

**Cold is the adverse direction for this screen, and −40 °C is the expected
binding corner.** I_S falls by several decades from 125 °C to −40 °C, so a
floating node held by a balance of leakage currents has to forward-bias
further to carry the same current. The reports are consistent with this: at
every process corner a large share of the probes reads higher at −40 °C than at
125 °C (41–46 of 122 in Sweep A, 59–76 in Sweep B),
and 3 of the 5 open cold units of each sweep carry over-limit readings (A:
`tt` 4, `sf` 22, `ss` 24 probes, largest 0.4246 V; B: `sf` 6, `ss` 12, `fs` 9,
largest 0.6423 V). The 3 open 125 °C units carry none, so the elevation tracks
temperature and is not explained by non-convergence alone. These readings are
from unconverged solutions: they establish neither a binding corner nor a
verdict, and they do mean that P4a's remaining risk is at −40 °C.

## Alternatives considered

- **A hand-written list in this record.** Rejected: 118 pairs over 332
  terminals is past what a reader checks, and the record already shows hand
  lists drifting (#178's item 5, corrected by #187). The list is the
  script's output and the test holds the two together.
- **A probe per device terminal.** Rejected: 214 of 332 would repeat
  another probe's number bit for bit (section 3).
- **Rails as conduits.** Rejected: through VSSIO every nfet bulk in the
  core would be "reachable" and the list would be the whole design; an
  ideal 0 V source cannot carry the pad potential.
- **Counting only the junctions that turn out forward-biased.** Rejected:
  that is the measurement, not the scope. Fixing the scope after seeing the
  answer is how the illustrative list came to miss NBR.
- **Gates as connections.** Not considered further: a gate is an oxide.

## Consequences

- Row P4a's scope is finite and checkable: `python3 -m unittest discover -s
  sim/unpowered-pad` fails if a netlist change adds, moves or removes a
  reachable junction without a probe, if a request pools or drops one, or if
  it grades a class row P4a does not name.
- Closure of P4a still requires converged evidence at −40 °C and at the
  missing hot process corners. That gap includes the 12 n-well/p-substrate
  pairs, whose forward bias the DUT bench probes but whose current the
  iso-current deck cannot model (DR-012 §4).
- The limit, 0.3 V, is examined separately in `DR-012`; nothing here moves
  it.
- The pad-facing `VSSIO–PADx` pairs pass by construction under the P4
  stimulus (V_pad ≥ 0 with VSSIO = 0), as #234 notes; their per-device
  reverse standoff is #278's and is not touched here.
- Each DC request grows from 146 to 210 measurements. The `par()` count
  stays at 84 because the new probes are observers, against ngspice's
  99-per-file cap.

## Status notes

Proposed. The bench already grades the list, append-only: every probe is
new or un-pooled, and no limit or earlier verdict moved. Applying the full
list to P4a requires both the #234 amendment and ratification of this record.

## Appendix: the enumerated list

The output of `python3 sim/unpowered-pad/derive_junctions.py` against the
committed netlist, regenerated by the test. Members are `device diffusion`:
`d` drain, `s` source, `a` the diode's anode junction, `b` a pfet's
well-to-substrate junction.

<!-- derive_junctions.py:begin -->
Netlist `lvds_tx_analog.spice`, instantiated as `xtb`. Devices in the flattened DUT: 267; with at least one reachable junction: 156; with none: 109 (`xdrv` 39, `xmux` 18, `xmuxp` 18, `xpre` 34).

Reachable non-anchor nodes (47): `padn`, `padp`, `xtb.gna`, `xtb.gnb`, `xtb.gpa`, `xtb.gpb`, `xtb.xdrv.vcms`, `xtb.xdrv.xsl_e0.bot`, `xtb.xdrv.xsl_e0.nbr`, `xtb.xdrv.xsl_e0.top`, `xtb.xdrv.xsl_e0.well`, `xtb.xdrv.xsl_e0.xmpw`, `xtb.xdrv.xsl_e1a.bot`, `xtb.xdrv.xsl_e1a.nbr`, `xtb.xdrv.xsl_e1a.top`, `xtb.xdrv.xsl_e1a.well`, `xtb.xdrv.xsl_e1a.xmpw`, `xtb.xdrv.xsl_e1b.bot`, `xtb.xdrv.xsl_e1b.nbr`, `xtb.xdrv.xsl_e1b.top`, `xtb.xdrv.xsl_e1b.well`, `xtb.xdrv.xsl_e1b.xmpw`, `xtb.xdrv.xsl_main.bot`, `xtb.xdrv.xsl_main.nbr`, `xtb.xdrv.xsl_main.top`, `xtb.xdrv.xsl_main.well`, `xtb.xdrv.xsl_main.xmpw`, `xtb.xna`, `xtb.xnb`, `xtb.xpa`, `xtb.xpb`, `xtb.xpre.gie`, `xtb.xpre.gim`, `xtb.xpre.gin`, `xtb.xpre.gix`, `xtb.xpre.in_3nea`, `xtb.xpre.in_3neb`, `xtb.xpre.in_3nma`, `xtb.xpre.in_3nmb`, `xtb.xpre.in_3pea`, `xtb.xpre.in_3peb`, `xtb.xpre.in_3pma`, `xtb.xpre.in_3pmb`, `xtb.xpre.pwe`, `xtb.xpre.pwm`, `xtb.xpre.pwn`, `xtb.xpre.pwx`

Anchors reached: `vccd`, `vddio`, `vssio`.

| # | Class | Anode | Cathode | Probe | Members (device, diffusion) |
|---|---|---|---|---|---|
| 1 | n+/p-substrate | `vssio` | `padn` | `ja_nsub_padn` | `xtb.xdrv.xsl_e0.xmsnb` d; `xtb.xdrv.xsl_e1a.xmsnb` d; `xtb.xdrv.xsl_e1b.xmsnb` d; `xtb.xdrv.xsl_main.xmsnb` d; `xtb.xpadn.xd1` a; `xtb.xpadn.xmesd` d |
| 2 | n+/p-substrate | `vssio` | `padp` | `ja_nsub_padp` | `xtb.xdrv.xsl_e0.xmsna` d; `xtb.xdrv.xsl_e1a.xmsna` d; `xtb.xdrv.xsl_e1b.xmsna` d; `xtb.xdrv.xsl_main.xmsna` d; `xtb.xpadp.xd1` a; `xtb.xpadp.xmesd` d |
| 3 | n+/p-substrate | `vssio` | `xtb.gna` | `ja_ntgn_nm_gna` | `xtb.xpre.xmtn_3nma` d |
| 4 | n+/p-substrate | `vssio` | `xtb.gnb` | `ja_ntgn_nm_gnb` | `xtb.xpre.xmtn_3nmb` d |
| 5 | n+/p-substrate | `vssio` | `xtb.gpa` | `ja_tgn_m_gpa` | `xtb.xpre.xmtn_3pma` d |
| 6 | n+/p-substrate | `vssio` | `xtb.gpb` | `ja_tgn_m_gpb` | `xtb.xpre.xmtn_3pmb` d |
| 7 | n+/p-substrate | `vssio` | `xtb.xdrv.xsl_e0.bot` | `ja_e0_mbn` | `xtb.xdrv.xsl_e0.xmbn1` d; `xtb.xdrv.xsl_e0.xmns` d; `xtb.xdrv.xsl_e0.xmsna` s; `xtb.xdrv.xsl_e0.xmsnb` s |
| 8 | n+/p-substrate | `vssio` | `xtb.xdrv.xsl_e0.nbr` | `ja_e0_nbr` | `xtb.xdrv.xsl_e0.xmbn1` s; `xtb.xdrv.xsl_e0.xmbn2` d |
| 9 | n+/p-substrate | `vssio` | `xtb.xdrv.xsl_e1a.bot` | `ja_e1a_mbn` | `xtb.xdrv.xsl_e1a.xmbn1` d; `xtb.xdrv.xsl_e1a.xmns` d; `xtb.xdrv.xsl_e1a.xmsna` s; `xtb.xdrv.xsl_e1a.xmsnb` s |
| 10 | n+/p-substrate | `vssio` | `xtb.xdrv.xsl_e1a.nbr` | `ja_e1a_nbr` | `xtb.xdrv.xsl_e1a.xmbn1` s; `xtb.xdrv.xsl_e1a.xmbn2` d |
| 11 | n+/p-substrate | `vssio` | `xtb.xdrv.xsl_e1b.bot` | `ja_e1b_mbn` | `xtb.xdrv.xsl_e1b.xmbn1` d; `xtb.xdrv.xsl_e1b.xmns` d; `xtb.xdrv.xsl_e1b.xmsna` s; `xtb.xdrv.xsl_e1b.xmsnb` s |
| 12 | n+/p-substrate | `vssio` | `xtb.xdrv.xsl_e1b.nbr` | `ja_e1b_nbr` | `xtb.xdrv.xsl_e1b.xmbn1` s; `xtb.xdrv.xsl_e1b.xmbn2` d |
| 13 | n+/p-substrate | `vssio` | `xtb.xdrv.xsl_main.bot` | `ja_main_mbn` | `xtb.xdrv.xsl_main.xmbn1` d; `xtb.xdrv.xsl_main.xmns` d; `xtb.xdrv.xsl_main.xmsna` s; `xtb.xdrv.xsl_main.xmsnb` s |
| 14 | n+/p-substrate | `vssio` | `xtb.xdrv.xsl_main.nbr` | `ja_main_nbr` | `xtb.xdrv.xsl_main.xmbn1` s; `xtb.xdrv.xsl_main.xmbn2` d |
| 15 | n+/p-substrate | `vssio` | `xtb.xna` | `ja_ntgn_nx_xna` | `xtb.xpre.xmtn_3nea` d |
| 16 | n+/p-substrate | `vssio` | `xtb.xnb` | `ja_ntgn_nx_xnb` | `xtb.xpre.xmtn_3neb` d |
| 17 | n+/p-substrate | `vssio` | `xtb.xpa` | `ja_tgn_e_xpa` | `xtb.xpre.xmtn_3pea` d |
| 18 | n+/p-substrate | `vssio` | `xtb.xpb` | `ja_tgn_e_xpb` | `xtb.xpre.xmtn_3peb` d |
| 19 | n+/p-substrate | `vssio` | `xtb.xpre.gie` | `ja_gie_nsub` | `xtb.xpre.xmgi_n_gie` d |
| 20 | n+/p-substrate | `vssio` | `xtb.xpre.gim` | `ja_gim_nsub` | `xtb.xpre.xmgi_n_gim` d |
| 21 | n+/p-substrate | `vssio` | `xtb.xpre.gin` | `ja_gin_nsub` | `xtb.xpre.xmgi_n_gin` d |
| 22 | n+/p-substrate | `vssio` | `xtb.xpre.gix` | `ja_gix_nsub` | `xtb.xpre.xmgi_n_gix` d |
| 23 | n+/p-substrate | `vssio` | `xtb.xpre.in_3nea` | `ja_ntgn_nx_nea` | `xtb.xpre.xmn_3nea` d; `xtb.xpre.xmtn_3nea` s |
| 24 | n+/p-substrate | `vssio` | `xtb.xpre.in_3neb` | `ja_ntgn_nx_neb` | `xtb.xpre.xmn_3neb` d; `xtb.xpre.xmtn_3neb` s |
| 25 | n+/p-substrate | `vssio` | `xtb.xpre.in_3nma` | `ja_ntgn_nm_nma` | `xtb.xpre.xmn_3nma` d; `xtb.xpre.xmtn_3nma` s |
| 26 | n+/p-substrate | `vssio` | `xtb.xpre.in_3nmb` | `ja_ntgn_nm_nmb` | `xtb.xpre.xmn_3nmb` d; `xtb.xpre.xmtn_3nmb` s |
| 27 | n+/p-substrate | `vssio` | `xtb.xpre.in_3pea` | `ja_tgn_e_pea` | `xtb.xpre.xmn_3pea` d; `xtb.xpre.xmtn_3pea` s |
| 28 | n+/p-substrate | `vssio` | `xtb.xpre.in_3peb` | `ja_tgn_e_peb` | `xtb.xpre.xmn_3peb` d; `xtb.xpre.xmtn_3peb` s |
| 29 | n+/p-substrate | `vssio` | `xtb.xpre.in_3pma` | `ja_tgn_m_pma` | `xtb.xpre.xmn_3pma` d; `xtb.xpre.xmtn_3pma` s |
| 30 | n+/p-substrate | `vssio` | `xtb.xpre.in_3pmb` | `ja_tgn_m_pmb` | `xtb.xpre.xmn_3pmb` d; `xtb.xpre.xmtn_3pmb` s |
| 31 | n-well/p-substrate | `vssio` | `xtb.xdrv.xsl_e0.well` | `ja_e0_nwsub` | `xtb.xdrv.xsl_e0.xmbta` b; `xtb.xdrv.xsl_e0.xmbtb` b; `xtb.xdrv.xsl_e0.xmgna` b; `xtb.xdrv.xsl_e0.xmgnb` b; `xtb.xdrv.xsl_e0.xmgt2a` b; `xtb.xdrv.xsl_e0.xmgt2b` b; `xtb.xdrv.xsl_e0.xmgta` b; `xtb.xdrv.xsl_e0.xmgtb` b; `xtb.xdrv.xsl_e0.xmqta` b; `xtb.xdrv.xsl_e0.xmqtb` b; `xtb.xdrv.xsl_e0.xmspa` b; `xtb.xdrv.xsl_e0.xmspb` b; `xtb.xdrv.xsl_e0.xmwpa` b; `xtb.xdrv.xsl_e0.xmwpb` b; `xtb.xdrv.xsl_e0.xmwva` b; `xtb.xdrv.xsl_e0.xmwvb` b |
| 32 | n-well/p-substrate | `vssio` | `xtb.xdrv.xsl_e0.xmpw` | `ja_mpx_n_e0` | `xtb.xdrv.xsl_e0.xmps` b; `xtb.xdrv.xsl_e0.xmpva` b; `xtb.xdrv.xsl_e0.xmpwa` b |
| 33 | n-well/p-substrate | `vssio` | `xtb.xdrv.xsl_e1a.well` | `ja_e1a_nwsub` | `xtb.xdrv.xsl_e1a.xmbta` b; `xtb.xdrv.xsl_e1a.xmbtb` b; `xtb.xdrv.xsl_e1a.xmgna` b; `xtb.xdrv.xsl_e1a.xmgnb` b; `xtb.xdrv.xsl_e1a.xmgt2a` b; `xtb.xdrv.xsl_e1a.xmgt2b` b; `xtb.xdrv.xsl_e1a.xmgta` b; `xtb.xdrv.xsl_e1a.xmgtb` b; `xtb.xdrv.xsl_e1a.xmqta` b; `xtb.xdrv.xsl_e1a.xmqtb` b; `xtb.xdrv.xsl_e1a.xmspa` b; `xtb.xdrv.xsl_e1a.xmspb` b; `xtb.xdrv.xsl_e1a.xmwpa` b; `xtb.xdrv.xsl_e1a.xmwpb` b; `xtb.xdrv.xsl_e1a.xmwva` b; `xtb.xdrv.xsl_e1a.xmwvb` b |
| 34 | n-well/p-substrate | `vssio` | `xtb.xdrv.xsl_e1a.xmpw` | `ja_mpx_n_e1a` | `xtb.xdrv.xsl_e1a.xmps` b; `xtb.xdrv.xsl_e1a.xmpva` b; `xtb.xdrv.xsl_e1a.xmpwa` b |
| 35 | n-well/p-substrate | `vssio` | `xtb.xdrv.xsl_e1b.well` | `ja_e1b_nwsub` | `xtb.xdrv.xsl_e1b.xmbta` b; `xtb.xdrv.xsl_e1b.xmbtb` b; `xtb.xdrv.xsl_e1b.xmgna` b; `xtb.xdrv.xsl_e1b.xmgnb` b; `xtb.xdrv.xsl_e1b.xmgt2a` b; `xtb.xdrv.xsl_e1b.xmgt2b` b; `xtb.xdrv.xsl_e1b.xmgta` b; `xtb.xdrv.xsl_e1b.xmgtb` b; `xtb.xdrv.xsl_e1b.xmqta` b; `xtb.xdrv.xsl_e1b.xmqtb` b; `xtb.xdrv.xsl_e1b.xmspa` b; `xtb.xdrv.xsl_e1b.xmspb` b; `xtb.xdrv.xsl_e1b.xmwpa` b; `xtb.xdrv.xsl_e1b.xmwpb` b; `xtb.xdrv.xsl_e1b.xmwva` b; `xtb.xdrv.xsl_e1b.xmwvb` b |
| 36 | n-well/p-substrate | `vssio` | `xtb.xdrv.xsl_e1b.xmpw` | `ja_mpx_n_e1b` | `xtb.xdrv.xsl_e1b.xmps` b; `xtb.xdrv.xsl_e1b.xmpva` b; `xtb.xdrv.xsl_e1b.xmpwa` b |
| 37 | n-well/p-substrate | `vssio` | `xtb.xdrv.xsl_main.well` | `ja_main_nwsub` | `xtb.xdrv.xsl_main.xmbta` b; `xtb.xdrv.xsl_main.xmbtb` b; `xtb.xdrv.xsl_main.xmgna` b; `xtb.xdrv.xsl_main.xmgnb` b; `xtb.xdrv.xsl_main.xmgt2a` b; `xtb.xdrv.xsl_main.xmgt2b` b; `xtb.xdrv.xsl_main.xmgta` b; `xtb.xdrv.xsl_main.xmgtb` b; `xtb.xdrv.xsl_main.xmqta` b; `xtb.xdrv.xsl_main.xmqtb` b; `xtb.xdrv.xsl_main.xmspa` b; `xtb.xdrv.xsl_main.xmspb` b; `xtb.xdrv.xsl_main.xmwpa` b; `xtb.xdrv.xsl_main.xmwpb` b; `xtb.xdrv.xsl_main.xmwva` b; `xtb.xdrv.xsl_main.xmwvb` b |
| 38 | n-well/p-substrate | `vssio` | `xtb.xdrv.xsl_main.xmpw` | `ja_mpx_n_main` | `xtb.xdrv.xsl_main.xmps` b; `xtb.xdrv.xsl_main.xmpva` b; `xtb.xdrv.xsl_main.xmpwa` b |
| 39 | n-well/p-substrate | `vssio` | `xtb.xpre.pwe` | `ja_pwe_nwsub` | `xtb.xpre.xmgi_p_gie` b; `xtb.xpre.xmtp_3pea` b; `xtb.xpre.xmtp_3peb` b; `xtb.xpre.xmwp_pwe_xpa` b; `xtb.xpre.xmwp_pwe_xpb` b; `xtb.xpre.xmwv_pwe_xpa` b; `xtb.xpre.xmwv_pwe_xpb` b |
| 40 | n-well/p-substrate | `vssio` | `xtb.xpre.pwm` | `ja_pwm_nwsub` | `xtb.xpre.xmgi_p_gim` b; `xtb.xpre.xmtp_3pma` b; `xtb.xpre.xmtp_3pmb` b; `xtb.xpre.xmwp_pwm_gpa` b; `xtb.xpre.xmwp_pwm_gpb` b; `xtb.xpre.xmwv_pwm_gpa` b; `xtb.xpre.xmwv_pwm_gpb` b |
| 41 | n-well/p-substrate | `vssio` | `xtb.xpre.pwn` | `ja_pwn_nwsub` | `xtb.xpre.xmgi_p_gin` b; `xtb.xpre.xmtp_3nma` b; `xtb.xpre.xmtp_3nmb` b; `xtb.xpre.xmwp_pwn_gna` b; `xtb.xpre.xmwp_pwn_gnb` b; `xtb.xpre.xmwv_pwn_gna` b; `xtb.xpre.xmwv_pwn_gnb` b |
| 42 | n-well/p-substrate | `vssio` | `xtb.xpre.pwx` | `ja_pwx_nwsub` | `xtb.xpre.xmgi_p_gix` b; `xtb.xpre.xmtp_3nea` b; `xtb.xpre.xmtp_3neb` b; `xtb.xpre.xmwp_pwx_xna` b; `xtb.xpre.xmwp_pwx_xnb` b; `xtb.xpre.xmwv_pwx_xna` b; `xtb.xpre.xmwv_pwx_xnb` b |
| 43 | p+/n-well | `padn` | `xtb.xdrv.xsl_e0.well` | `ja_e0_mspb_d` | `xtb.xdrv.xsl_e0.xmbtb` s; `xtb.xdrv.xsl_e0.xmgt2b` s; `xtb.xdrv.xsl_e0.xmqtb` s; `xtb.xdrv.xsl_e0.xmspb` d; `xtb.xdrv.xsl_e0.xmwpb` s |
| 44 | p+/n-well | `padn` | `xtb.xdrv.xsl_e1a.well` | `ja_e1a_mspb_d` | `xtb.xdrv.xsl_e1a.xmbtb` s; `xtb.xdrv.xsl_e1a.xmgt2b` s; `xtb.xdrv.xsl_e1a.xmqtb` s; `xtb.xdrv.xsl_e1a.xmspb` d; `xtb.xdrv.xsl_e1a.xmwpb` s |
| 45 | p+/n-well | `padn` | `xtb.xdrv.xsl_e1b.well` | `ja_e1b_mspb_d` | `xtb.xdrv.xsl_e1b.xmbtb` s; `xtb.xdrv.xsl_e1b.xmgt2b` s; `xtb.xdrv.xsl_e1b.xmqtb` s; `xtb.xdrv.xsl_e1b.xmspb` d; `xtb.xdrv.xsl_e1b.xmwpb` s |
| 46 | p+/n-well | `padn` | `xtb.xdrv.xsl_main.well` | `ja_main_mspb_d` | `xtb.xdrv.xsl_main.xmbtb` s; `xtb.xdrv.xsl_main.xmgt2b` s; `xtb.xdrv.xsl_main.xmqtb` s; `xtb.xdrv.xsl_main.xmspb` d; `xtb.xdrv.xsl_main.xmwpb` s |
| 47 | p+/n-well | `padp` | `xtb.xdrv.xsl_e0.well` | `ja_e0_mspa_d` | `xtb.xdrv.xsl_e0.xmbta` s; `xtb.xdrv.xsl_e0.xmgt2a` s; `xtb.xdrv.xsl_e0.xmqta` s; `xtb.xdrv.xsl_e0.xmspa` d; `xtb.xdrv.xsl_e0.xmwpa` s |
| 48 | p+/n-well | `padp` | `xtb.xdrv.xsl_e1a.well` | `ja_e1a_mspa_d` | `xtb.xdrv.xsl_e1a.xmbta` s; `xtb.xdrv.xsl_e1a.xmgt2a` s; `xtb.xdrv.xsl_e1a.xmqta` s; `xtb.xdrv.xsl_e1a.xmspa` d; `xtb.xdrv.xsl_e1a.xmwpa` s |
| 49 | p+/n-well | `padp` | `xtb.xdrv.xsl_e1b.well` | `ja_e1b_mspa_d` | `xtb.xdrv.xsl_e1b.xmbta` s; `xtb.xdrv.xsl_e1b.xmgt2a` s; `xtb.xdrv.xsl_e1b.xmqta` s; `xtb.xdrv.xsl_e1b.xmspa` d; `xtb.xdrv.xsl_e1b.xmwpa` s |
| 50 | p+/n-well | `padp` | `xtb.xdrv.xsl_main.well` | `ja_main_mspa_d` | `xtb.xdrv.xsl_main.xmbta` s; `xtb.xdrv.xsl_main.xmgt2a` s; `xtb.xdrv.xsl_main.xmqta` s; `xtb.xdrv.xsl_main.xmspa` d; `xtb.xdrv.xsl_main.xmwpa` s |
| 51 | p+/n-well | `vccd` | `xtb.xdrv.xsl_e0.well` | `ja_e0_mwv_s` | `xtb.xdrv.xsl_e0.xmwva` s; `xtb.xdrv.xsl_e0.xmwvb` s |
| 52 | p+/n-well | `vccd` | `xtb.xdrv.xsl_e1a.well` | `ja_e1a_mwv_s` | `xtb.xdrv.xsl_e1a.xmwva` s; `xtb.xdrv.xsl_e1a.xmwvb` s |
| 53 | p+/n-well | `vccd` | `xtb.xdrv.xsl_e1b.well` | `ja_e1b_mwv_s` | `xtb.xdrv.xsl_e1b.xmwva` s; `xtb.xdrv.xsl_e1b.xmwvb` s |
| 54 | p+/n-well | `vccd` | `xtb.xdrv.xsl_main.well` | `ja_main_mwv_s` | `xtb.xdrv.xsl_main.xmwva` s; `xtb.xdrv.xsl_main.xmwvb` s |
| 55 | p+/n-well | `vccd` | `xtb.xpre.pwe` | `ja_pwe_vccd` | `xtb.xpre.xmwv_pwe_xpa` s; `xtb.xpre.xmwv_pwe_xpb` s |
| 56 | p+/n-well | `vccd` | `xtb.xpre.pwm` | `ja_pwm_vccd` | `xtb.xpre.xmwv_pwm_gpa` s; `xtb.xpre.xmwv_pwm_gpb` s |
| 57 | p+/n-well | `vccd` | `xtb.xpre.pwn` | `ja_pwn_vccd` | `xtb.xpre.xmwv_pwn_gna` s; `xtb.xpre.xmwv_pwn_gnb` s |
| 58 | p+/n-well | `vccd` | `xtb.xpre.pwx` | `ja_pwx_vccd` | `xtb.xpre.xmwv_pwx_xna` s; `xtb.xpre.xmwv_pwx_xnb` s |
| 59 | p+/n-well | `vddio` | `xtb.xdrv.xsl_e0.xmpw` | `ja_mpx_v_e0` | `xtb.xdrv.xsl_e0.xmps` s; `xtb.xdrv.xsl_e0.xmpva` s |
| 60 | p+/n-well | `vddio` | `xtb.xdrv.xsl_e1a.xmpw` | `ja_mpx_v_e1a` | `xtb.xdrv.xsl_e1a.xmps` s; `xtb.xdrv.xsl_e1a.xmpva` s |
| 61 | p+/n-well | `vddio` | `xtb.xdrv.xsl_e1b.xmpw` | `ja_mpx_v_e1b` | `xtb.xdrv.xsl_e1b.xmps` s; `xtb.xdrv.xsl_e1b.xmpva` s |
| 62 | p+/n-well | `vddio` | `xtb.xdrv.xsl_main.xmpw` | `ja_mpx_v_main` | `xtb.xdrv.xsl_main.xmps` s; `xtb.xdrv.xsl_main.xmpva` s |
| 63 | p+/n-well | `xtb.gna` | `xtb.xdrv.xsl_main.well` | `ja_main_mgna_d` | `xtb.xdrv.xsl_main.xmgna` d |
| 64 | p+/n-well | `xtb.gna` | `xtb.xpre.pwn` | `ja_ntg_nm_gna` | `xtb.xpre.xmtp_3nma` d; `xtb.xpre.xmwp_pwn_gna` s |
| 65 | p+/n-well | `xtb.gnb` | `xtb.xdrv.xsl_main.well` | `ja_main_mgnb_d` | `xtb.xdrv.xsl_main.xmgnb` d |
| 66 | p+/n-well | `xtb.gnb` | `xtb.xpre.pwn` | `ja_ntg_nm_gnb` | `xtb.xpre.xmtp_3nmb` d; `xtb.xpre.xmwp_pwn_gnb` s |
| 67 | p+/n-well | `xtb.gpa` | `xtb.xdrv.xsl_main.well` | `ja_main_mgta_d` | `xtb.xdrv.xsl_main.xmgt2a` d; `xtb.xdrv.xsl_main.xmgta` d |
| 68 | p+/n-well | `xtb.gpa` | `xtb.xpre.pwm` | `ja_tg_m_gpa` | `xtb.xpre.xmtp_3pma` d; `xtb.xpre.xmwp_pwm_gpa` s |
| 69 | p+/n-well | `xtb.gpb` | `xtb.xdrv.xsl_main.well` | `ja_main_mgtb_d` | `xtb.xdrv.xsl_main.xmgt2b` d; `xtb.xdrv.xsl_main.xmgtb` d |
| 70 | p+/n-well | `xtb.gpb` | `xtb.xpre.pwm` | `ja_tg_m_gpb` | `xtb.xpre.xmtp_3pmb` d; `xtb.xpre.xmwp_pwm_gpb` s |
| 71 | p+/n-well | `xtb.xdrv.xsl_e0.bot` | `xtb.xdrv.xsl_e0.well` | `ja_e0_mbta_d` | `xtb.xdrv.xsl_e0.xmbta` d; `xtb.xdrv.xsl_e0.xmbtb` d; `xtb.xdrv.xsl_e0.xmgna` s; `xtb.xdrv.xsl_e0.xmgnb` s |
| 72 | p+/n-well | `xtb.xdrv.xsl_e0.top` | `xtb.xdrv.xsl_e0.well` | `ja_e0_msp_s` | `xtb.xdrv.xsl_e0.xmqta` d; `xtb.xdrv.xsl_e0.xmqtb` d; `xtb.xdrv.xsl_e0.xmspa` s; `xtb.xdrv.xsl_e0.xmspb` s |
| 73 | p+/n-well | `xtb.xdrv.xsl_e0.top` | `xtb.xdrv.xsl_e0.xmpw` | `ja_mpx_t_e0` | `xtb.xdrv.xsl_e0.xmps` d; `xtb.xdrv.xsl_e0.xmpwa` s |
| 74 | p+/n-well | `xtb.xdrv.xsl_e1a.bot` | `xtb.xdrv.xsl_e1a.well` | `ja_e1a_mbta_d` | `xtb.xdrv.xsl_e1a.xmbta` d; `xtb.xdrv.xsl_e1a.xmbtb` d; `xtb.xdrv.xsl_e1a.xmgna` s; `xtb.xdrv.xsl_e1a.xmgnb` s |
| 75 | p+/n-well | `xtb.xdrv.xsl_e1a.top` | `xtb.xdrv.xsl_e1a.well` | `ja_e1a_msp_s` | `xtb.xdrv.xsl_e1a.xmqta` d; `xtb.xdrv.xsl_e1a.xmqtb` d; `xtb.xdrv.xsl_e1a.xmspa` s; `xtb.xdrv.xsl_e1a.xmspb` s |
| 76 | p+/n-well | `xtb.xdrv.xsl_e1a.top` | `xtb.xdrv.xsl_e1a.xmpw` | `ja_mpx_t_e1a` | `xtb.xdrv.xsl_e1a.xmps` d; `xtb.xdrv.xsl_e1a.xmpwa` s |
| 77 | p+/n-well | `xtb.xdrv.xsl_e1b.bot` | `xtb.xdrv.xsl_e1b.well` | `ja_e1b_mbta_d` | `xtb.xdrv.xsl_e1b.xmbta` d; `xtb.xdrv.xsl_e1b.xmbtb` d; `xtb.xdrv.xsl_e1b.xmgna` s; `xtb.xdrv.xsl_e1b.xmgnb` s |
| 78 | p+/n-well | `xtb.xdrv.xsl_e1b.top` | `xtb.xdrv.xsl_e1b.well` | `ja_e1b_msp_s` | `xtb.xdrv.xsl_e1b.xmqta` d; `xtb.xdrv.xsl_e1b.xmqtb` d; `xtb.xdrv.xsl_e1b.xmspa` s; `xtb.xdrv.xsl_e1b.xmspb` s |
| 79 | p+/n-well | `xtb.xdrv.xsl_e1b.top` | `xtb.xdrv.xsl_e1b.xmpw` | `ja_mpx_t_e1b` | `xtb.xdrv.xsl_e1b.xmps` d; `xtb.xdrv.xsl_e1b.xmpwa` s |
| 80 | p+/n-well | `xtb.xdrv.xsl_main.bot` | `xtb.xdrv.xsl_main.well` | `ja_main_mbta_d` | `xtb.xdrv.xsl_main.xmbta` d; `xtb.xdrv.xsl_main.xmbtb` d; `xtb.xdrv.xsl_main.xmgna` s; `xtb.xdrv.xsl_main.xmgnb` s |
| 81 | p+/n-well | `xtb.xdrv.xsl_main.top` | `xtb.xdrv.xsl_main.well` | `ja_main_msp_s` | `xtb.xdrv.xsl_main.xmqta` d; `xtb.xdrv.xsl_main.xmqtb` d; `xtb.xdrv.xsl_main.xmspa` s; `xtb.xdrv.xsl_main.xmspb` s |
| 82 | p+/n-well | `xtb.xdrv.xsl_main.top` | `xtb.xdrv.xsl_main.xmpw` | `ja_mpx_t_main` | `xtb.xdrv.xsl_main.xmps` d; `xtb.xdrv.xsl_main.xmpwa` s |
| 83 | p+/n-well | `xtb.xna` | `xtb.xdrv.xsl_e0.well` | `ja_e0_mgna_d` | `xtb.xdrv.xsl_e0.xmgna` d |
| 84 | p+/n-well | `xtb.xna` | `xtb.xdrv.xsl_e1a.well` | `ja_e1a_mgna_d` | `xtb.xdrv.xsl_e1a.xmgna` d |
| 85 | p+/n-well | `xtb.xna` | `xtb.xdrv.xsl_e1b.well` | `ja_e1b_mgna_d` | `xtb.xdrv.xsl_e1b.xmgna` d |
| 86 | p+/n-well | `xtb.xna` | `xtb.xpre.pwx` | `ja_ntg_nx_xna` | `xtb.xpre.xmtp_3nea` d; `xtb.xpre.xmwp_pwx_xna` s |
| 87 | p+/n-well | `xtb.xnb` | `xtb.xdrv.xsl_e0.well` | `ja_e0_mgnb_d` | `xtb.xdrv.xsl_e0.xmgnb` d |
| 88 | p+/n-well | `xtb.xnb` | `xtb.xdrv.xsl_e1a.well` | `ja_e1a_mgnb_d` | `xtb.xdrv.xsl_e1a.xmgnb` d |
| 89 | p+/n-well | `xtb.xnb` | `xtb.xdrv.xsl_e1b.well` | `ja_e1b_mgnb_d` | `xtb.xdrv.xsl_e1b.xmgnb` d |
| 90 | p+/n-well | `xtb.xnb` | `xtb.xpre.pwx` | `ja_ntg_nx_xnb` | `xtb.xpre.xmtp_3neb` d; `xtb.xpre.xmwp_pwx_xnb` s |
| 91 | p+/n-well | `xtb.xpa` | `xtb.xdrv.xsl_e0.well` | `ja_e0_mgta_d` | `xtb.xdrv.xsl_e0.xmgt2a` d; `xtb.xdrv.xsl_e0.xmgta` d |
| 92 | p+/n-well | `xtb.xpa` | `xtb.xdrv.xsl_e1a.well` | `ja_e1a_mgta_d` | `xtb.xdrv.xsl_e1a.xmgt2a` d; `xtb.xdrv.xsl_e1a.xmgta` d |
| 93 | p+/n-well | `xtb.xpa` | `xtb.xdrv.xsl_e1b.well` | `ja_e1b_mgta_d` | `xtb.xdrv.xsl_e1b.xmgt2a` d; `xtb.xdrv.xsl_e1b.xmgta` d |
| 94 | p+/n-well | `xtb.xpa` | `xtb.xpre.pwe` | `ja_tg_e_xpa` | `xtb.xpre.xmtp_3pea` d; `xtb.xpre.xmwp_pwe_xpa` s |
| 95 | p+/n-well | `xtb.xpb` | `xtb.xdrv.xsl_e0.well` | `ja_e0_mgtb_d` | `xtb.xdrv.xsl_e0.xmgt2b` d; `xtb.xdrv.xsl_e0.xmgtb` d |
| 96 | p+/n-well | `xtb.xpb` | `xtb.xdrv.xsl_e1a.well` | `ja_e1a_mgtb_d` | `xtb.xdrv.xsl_e1a.xmgt2b` d; `xtb.xdrv.xsl_e1a.xmgtb` d |
| 97 | p+/n-well | `xtb.xpb` | `xtb.xdrv.xsl_e1b.well` | `ja_e1b_mgtb_d` | `xtb.xdrv.xsl_e1b.xmgt2b` d; `xtb.xdrv.xsl_e1b.xmgtb` d |
| 98 | p+/n-well | `xtb.xpb` | `xtb.xpre.pwe` | `ja_tg_e_xpb` | `xtb.xpre.xmtp_3peb` d; `xtb.xpre.xmwp_pwe_xpb` s |
| 99 | p+/n-well | `xtb.xpre.gie` | `xtb.xpre.pwe` | `ja_gie_pwe` | `xtb.xpre.xmgi_p_gie` d |
| 100 | p+/n-well | `xtb.xpre.gim` | `xtb.xpre.pwm` | `ja_gim_pwm` | `xtb.xpre.xmgi_p_gim` d |
| 101 | p+/n-well | `xtb.xpre.gin` | `xtb.xpre.pwn` | `ja_gin_pwn` | `xtb.xpre.xmgi_p_gin` d |
| 102 | p+/n-well | `xtb.xpre.gix` | `xtb.xpre.pwx` | `ja_gix_pwx` | `xtb.xpre.xmgi_p_gix` d |
| 103 | p+/n-well | `xtb.xpre.in_3nea` | `vccd` | `ja_pre_xna` | `xtb.xpre.xmp_3nea` d |
| 104 | p+/n-well | `xtb.xpre.in_3nea` | `xtb.xpre.pwx` | `ja_ntg_nx_nea` | `xtb.xpre.xmtp_3nea` s |
| 105 | p+/n-well | `xtb.xpre.in_3neb` | `vccd` | `ja_pre_xnb` | `xtb.xpre.xmp_3neb` d |
| 106 | p+/n-well | `xtb.xpre.in_3neb` | `xtb.xpre.pwx` | `ja_ntg_nx_neb` | `xtb.xpre.xmtp_3neb` s |
| 107 | p+/n-well | `xtb.xpre.in_3nma` | `vccd` | `ja_pre_gna` | `xtb.xpre.xmp_3nma` d |
| 108 | p+/n-well | `xtb.xpre.in_3nma` | `xtb.xpre.pwn` | `ja_ntg_nm_nma` | `xtb.xpre.xmtp_3nma` s |
| 109 | p+/n-well | `xtb.xpre.in_3nmb` | `vccd` | `ja_pre_gnb` | `xtb.xpre.xmp_3nmb` d |
| 110 | p+/n-well | `xtb.xpre.in_3nmb` | `xtb.xpre.pwn` | `ja_ntg_nm_nmb` | `xtb.xpre.xmtp_3nmb` s |
| 111 | p+/n-well | `xtb.xpre.in_3pea` | `vccd` | `ja_pre_xpa` | `xtb.xpre.xmp_3pea` d |
| 112 | p+/n-well | `xtb.xpre.in_3pea` | `xtb.xpre.pwe` | `ja_tg_e_pea` | `xtb.xpre.xmtp_3pea` s |
| 113 | p+/n-well | `xtb.xpre.in_3peb` | `vccd` | `ja_pre_xpb` | `xtb.xpre.xmp_3peb` d |
| 114 | p+/n-well | `xtb.xpre.in_3peb` | `xtb.xpre.pwe` | `ja_tg_e_peb` | `xtb.xpre.xmtp_3peb` s |
| 115 | p+/n-well | `xtb.xpre.in_3pma` | `vccd` | `ja_pre_gpa` | `xtb.xpre.xmp_3pma` d |
| 116 | p+/n-well | `xtb.xpre.in_3pma` | `xtb.xpre.pwm` | `ja_tg_m_pma` | `xtb.xpre.xmtp_3pma` s |
| 117 | p+/n-well | `xtb.xpre.in_3pmb` | `vccd` | `ja_pre_gpb` | `xtb.xpre.xmp_3pmb` d |
| 118 | p+/n-well | `xtb.xpre.in_3pmb` | `xtb.xpre.pwm` | `ja_tg_m_pmb` | `xtb.xpre.xmtp_3pmb` s |

Reachable but zero by construction: 52 diffusions with anode = cathode; 174 with both terminals anchors.
<!-- derive_junctions.py:end -->
