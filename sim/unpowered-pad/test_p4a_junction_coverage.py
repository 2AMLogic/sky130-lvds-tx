"""Row P4a probe coverage, checked against the derived reachable-junction list.

DR-011 binds row P4a to the junctions a DC path from either pad can bias with
every rail at 0 V, and requires each to carry a signed forward-bias probe in
both unpowered-pad DC requests. derive_junctions.py derives that list from the
committed netlist; these tests fail when the two disagree, so a netlist change
that adds or moves a reachable junction, or a request edit that pools, drops or
re-grades a probe, cannot land silently (issue #277).
"""

import hashlib
import json
import re
import tempfile
import unittest
from pathlib import Path

import derive_junctions as dj

HERE = Path(__file__).resolve().parent
REQUESTS = [HERE / "request-sweep-a.json", HERE / "request-sweep-b.json"]
SHARED_CORE = "tb_unpowered.spice"
OBSERVER_FILE = "tb_p4a_junctions.spice"
DC_BENCHES = ["tb_sweep_a.spice", "tb_sweep_b.spice"]
RAMP_BENCH = "tb_ramp.spice"
POOLED_DIAGNOSTICS = (
    "ja_tg_m",
    "ja_tgn_m",
    "ja_tg_e",
    "ja_tgn_e",
    "ja_mpx_t",
    "ja_mpx_v",
    "ja_mpx_n",
    "ja_ntg_m",
    "ja_ntgn_m",
    "ja_ntg_e",
    "ja_ntgn_e",
)
LIMIT = 0.3
DIFFERENCE = re.compile(r"^v\((\S+)\)-v\((\S+)\)$")
OBSERVER = re.compile(r"^(B\S+)\s+(\S+)\s+0\s+V\s*=\s*(.+)$")


def observers():
    """{node: expression} for every behavioural voltage source the DC benches see."""
    found = {}
    for name in (SHARED_CORE, OBSERVER_FILE):
        for line in dj.logical_lines((HERE / name).read_text(encoding="utf-8")):
            match = OBSERVER.match(line)
            if match:
                found[match.group(2).lower()] = match.group(3).lower().replace(" ", "")
    return found


def graded_pairs(request):
    """[(name, anode, cathode)] for every graded P4a card in a request."""
    nodes = observers()
    pairs = []
    for measurement in json.loads(request.read_text(encoding="utf-8"))["measurements"]:
        if measurement.get("spec_row") != "P4a":
            continue
        if (
            measurement.get("limits") != {"max": LIMIT}
            or measurement.get("unit") != "V"
        ):
            raise AssertionError(
                f"{measurement['name']}: P4a cards grade a signed voltage at {LIMIT} V"
            )
        expression = (
            re.search(r"\bMAX\s+(.*)$", measurement["spice"]).group(1).strip().lower()
        )
        expression = expression.replace(" ", "")
        if expression.startswith("par('"):
            expression = expression[5:-2]
        elif expression.startswith("v("):
            expression = nodes[expression[2:-1]]
        match = DIFFERENCE.match(expression)
        if not match:
            raise AssertionError(
                f"{measurement['name']}: {expression!r} is not one anode minus one cathode"
            )
        pairs.append((measurement["name"], match.group(1), match.group(2)))
    return pairs


def derived_pairs(graded=True):
    """Pairs of the classes row P4a names (graded), or of the class it does not."""
    return {
        (j["anode"], j["cathode"])
        for j in dj.derive()["junctions"]
        if (j["class"] != dj.CLASS_NSUB) == graded
    }


def diagnostic_pairs(request):
    """{name: (anode, cathode)} for the ungraded n+/p-substrate probes."""
    nodes = observers()
    cards = {
        m["name"]: m
        for m in json.loads(request.read_text(encoding="utf-8"))["measurements"]
    }
    found = {}
    for anode, cathode in derived_pairs(graded=False):
        name = dj.probe_name(anode, cathode)
        card = cards[name]
        if "spec_row" in card or "limits" in card:
            raise AssertionError(f"{name}: row P4a does not name this class")
        expression = re.search(r"\bMAX\s+(.*)$", card["spice"]).group(1)
        expression = expression.strip().lower().replace(" ", "")
        if expression.startswith("par('"):
            expression = expression[5:-2]
        else:
            expression = nodes[expression[2:-1]]
        found[name] = DIFFERENCE.match(expression).groups()
    return found


class EvidenceNetlistTests(unittest.TestCase):
    def test_the_evidence_netlist_is_the_one_the_grid_ran_and_has_the_same_pairs(self):
        snapshot = HERE / "results" / "issue-277" / "lvds_tx_analog.spice"
        self.assertEqual(
            hashlib.sha256(snapshot.read_bytes()).hexdigest()[:8], "4acd14d6"
        )
        self.assertEqual(
            {(j["anode"], j["cathode"]) for j in dj.derive(snapshot)["junctions"]},
            {(j["anode"], j["cathode"]) for j in dj.derive()["junctions"]},
        )


class DerivationModelTests(unittest.TestCase):
    """The DC-path and junction model, on a netlist small enough to check by hand."""

    NETLIST = """** title comment
.subckt top PADP VCCD VSSIO
XMSNA PADP GNA BOT VSSIO sky130_fd_pr__nfet_01v8 L=0.15 W=2.7 nf=3
+ ad=0.522 as=0.522 pd=4.76 ps=4.76
XMSPA PADP GPA TOP WELL sky130_fd_pr__pfet_01v8 L=0.15 W=3.6
XD1 VSSIO PADP sky130_fd_pr__diode_pw2nd_11v0 area=64 perim=32
XRS1 PADP VCMS VSSIO sky130_fd_pr__res_high_po_1p41 L=15
XMPU DEEPA DEEPB VCCD VCCD sky130_fd_pr__pfet_01v8 L=0.15 W=1
XMN0 VSSIO VSSIO VSSIO VSSIO sky130_fd_pr__nfet_01v8 L=0.15 W=0.5
XCORE DEEP CLK VSSIO VSSIO sky130_fd_pr__nfet_01v8 L=0.15 W=0.5
XWELLTOP WELL WELL VCCD WELL sky130_fd_pr__pfet_g5v0d10v5 L=0.5 W=0.5
.ends
"""

    def setUp(self):
        self.result = dj.derive(
            self.write(self.NETLIST), top="top", dut="u", seeds=("padp",), bench=None
        )

    @staticmethod
    def write(text):
        with tempfile.NamedTemporaryFile("w", suffix=".spice", delete=False) as handle:
            handle.write(text)
        return handle.name

    def test_statements_the_derivation_cannot_classify_are_refused(self):
        # A native element is a DC path too; skipping it would hide nodes.
        for statement in (
            "Rlink padp q 1k",
            "D1 padp q dmodel",
            ".include other.spice",
        ):
            with self.subTest(statement=statement):
                netlist = self.NETLIST.replace(".ends", statement + "\n.ends")
                with self.assertRaisesRegex(dj.UnknownDevice, "unclassified"):
                    dj.parse_netlist(netlist)
        with self.assertRaisesRegex(dj.UnknownDevice, "unclassified"):
            dj.parse_netlist(self.NETLIST + "Rlink padp q 1k\n")

    def test_continuations_and_comments_are_joined_and_dropped(self):
        subckts = dj.parse_netlist(self.NETLIST)
        self.assertEqual(sorted(subckts), ["top"])
        self.assertEqual(len(subckts["top"].instances), 8)
        self.assertEqual(subckts["top"].instances[0].params["as"], "0.522")

    def test_flatten_names_nodes_as_the_bench_does(self):
        devices = {
            d.path: d
            for d in dj.flatten(
                dj.parse_netlist(self.NETLIST), top="top", dut="u", bench=None
            )
        }
        self.assertEqual(
            devices["u.xmsna"].pins,
            {"d": "padp", "g": "u.gna", "s": "u.bot", "b": "vssio"},
        )
        self.assertEqual(devices["u.xd1"].pins, {"a": "vssio", "c": "padp"})
        self.assertEqual(devices["u.xwelltop"].flavour, "pfet")

    def test_anchors_are_reached_but_never_crossed(self):
        # PADP -> XMSNA channel -> BOT; PADP -> XMSPA channel -> TOP; PADP -> XRS1 -> VCMS;
        # WELL -> XWELLTOP channel -> VCCD. VCCD and VSSIO are reached but not crossed, so
        # DEEPA/DEEPB/DEEP and everything behind them stay unreachable.
        self.assertEqual(
            self.result["reachable_nodes"],
            ["padp", "u.bot", "u.top", "u.vcms", "u.well"],
        )
        self.assertEqual(self.result["reached_anchors"], ["vccd", "vssio"])

    def test_junction_classes_and_the_zero_by_construction_kinds(self):
        pairs = {
            (j["anode"], j["cathode"]): j["class"] for j in self.result["junctions"]
        }
        self.assertEqual(
            pairs,
            {
                ("vssio", "padp"): dj.CLASS_NSUB,
                ("vssio", "u.bot"): dj.CLASS_NSUB,
                ("padp", "u.well"): dj.CLASS_PNW,
                ("u.top", "u.well"): dj.CLASS_PNW,
                ("vccd", "u.well"): dj.CLASS_PNW,
                ("vssio", "u.well"): dj.CLASS_NWSUB,
            },
        )
        # XWELLTOP has its drain on its own well: reachable, zero by construction, no probe.
        self.assertEqual(
            self.result["degenerate_junctions"], [("u.xwelltop", "d", "u.well")]
        )
        # XMPU's source, XMPU's well, XMN0 and XCORE's source sit between two anchors.
        self.assertEqual(
            sorted(self.result["anchored_junctions"]),
            sorted(
                [
                    ("u.xcore", "s", "vssio", "vssio"),
                    ("u.xmpu", "b", "vssio", "vccd"),
                    ("u.xmpu", "s", "vccd", "vccd"),
                    ("u.xmn0", "d", "vssio", "vssio"),
                    ("u.xmn0", "s", "vssio", "vssio"),
                ]
            ),
        )
        self.assertEqual(
            self.result["unreachable_device_list"], ["u.xcore", "u.xmn0", "u.xmpu"]
        )

    def test_pad_diode_is_one_junction_whatever_its_anode_net(self):
        # diode_pw2nd_11v0 is n+ in p-well (sky130A.tech): the junction is anode to
        # cathode and nothing else, even when the anode is not the substrate.
        for anode in ("vssio", "u.bot"):
            device = dj.Device(
                "u.xd1",
                "sky130_fd_pr__diode_pw2nd_11v0",
                {"a": anode, "c": "padp"},
                {},
            )
            self.assertEqual(
                [(a, c) for _, a, c, _ in dj.junctions_of(device)], [(anode, "padp")]
            )

    def test_an_nfet_bulk_off_the_substrate_is_refused(self):
        netlist = self.NETLIST.replace(
            "XCORE DEEP CLK VSSIO VSSIO", "XCORE VSSIO CLK DEEP U.BOT"
        )
        with self.assertRaisesRegex(ValueError, "not the substrate"):
            dj.derive(
                self.write(netlist), top="top", dut="u", seeds=("padp",), bench=None
            )

    def test_an_unknown_device_model_is_refused(self):
        with self.assertRaises(dj.UnknownDevice):
            dj.flavour_of("sky130_fd_pr__cap_mim_m3_1")

    def test_a_pdk_variant_with_other_junctions_is_refused(self):
        # Same family and pins as a modelled device, different junctions:
        # res_generic_nd has body diodes, diode_pd2nw_11v0 is p+/n-well.
        for modelled, variant in (
            ("res_high_po_1p41", "res_generic_nd"),
            ("diode_pw2nd_11v0", "diode_pd2nw_11v0"),
        ):
            with self.subTest(variant=variant):
                netlist = self.NETLIST.replace(modelled, variant)
                self.assertNotEqual(netlist, self.NETLIST)
                with self.assertRaisesRegex(dj.UnknownDevice, variant):
                    dj.derive(
                        self.write(netlist),
                        top="top",
                        dut="u",
                        seeds=("padp",),
                        bench=None,
                    )


class BenchWiringTests(unittest.TestCase):
    def test_the_dut_ports_are_bound_from_the_bench_instance(self):
        # Swapping two ports in the declaration alone rewires the DUT in the
        # bench, which connects by position: PADN's net becomes the supply.
        text = dj.NETLIST.read_text(encoding="utf-8")
        declared = next(
            line for line in text.splitlines() if line.startswith(f".subckt {dj.TOP} ")
        )
        self.assertIn(" PADN VCCD ", declared)
        swapped = text.replace(declared, declared.replace(" PADN VCCD ", " VCCD PADN "))
        pairs = {
            (j["anode"], j["cathode"])
            for j in dj.derive(DerivationModelTests.write(swapped))["junctions"]
        }
        self.assertEqual(len(pairs), 182)
        self.assertIn(("vssio", "xtb.xmux.clkb"), pairs)

    def test_a_bench_instance_that_does_not_match_the_ports_is_refused(self):
        bench = DerivationModelTests.write("xtb PADP VCCD top\n")
        with self.assertRaisesRegex(ValueError, "2 nodes for the 3 ports"):
            dj.derive(
                DerivationModelTests.write(DerivationModelTests.NETLIST),
                top="top",
                seeds=("padp",),
                bench=bench,
            )


class ReachableJunctionListTests(unittest.TestCase):
    def test_the_committed_list_is_the_one_dr011_records(self):
        result = dj.derive()
        classes = {}
        for junction in result["junctions"]:
            classes[junction["class"]] = classes.get(junction["class"], 0) + 1
        self.assertEqual(result["device_count"], 267)
        self.assertEqual(result["reachable_devices"], 156)
        self.assertEqual(result["unreachable_devices"], 109)
        self.assertEqual(len(result["reachable_nodes"]), 47)
        self.assertEqual(
            classes,
            {dj.CLASS_NSUB: 30, dj.CLASS_NWSUB: 12, dj.CLASS_PNW: 76},
        )
        self.assertEqual(len(result["degenerate_junctions"]), 52)
        self.assertEqual(len(result["anchored_junctions"]), 174)

    def test_every_junction_has_a_unique_probe_name(self):
        names = [
            dj.probe_name(j["anode"], j["cathode"]) for j in dj.derive()["junctions"]
        ]
        self.assertEqual(len(names), len(set(names)))

    def test_probe_names_follow_one_scheme(self):
        self.assertEqual(
            dj.probe_name("xtb.xpre.in_3pma", "xtb.xpre.pwm"), "ja_tg_m_pma"
        )
        self.assertEqual(dj.probe_name("vssio", "xtb.xpre.in_3nma"), "ja_ntgn_nm_nma")
        self.assertEqual(
            dj.probe_name("xtb.xdrv.xsl_e1b.top", "xtb.xdrv.xsl_e1b.xmpw"),
            "ja_mpx_t_e1b",
        )
        self.assertEqual(dj.probe_name("vssio", "xtb.xdrv.xsl_main.nbr"), "ja_main_nbr")
        self.assertEqual(dj.probe_name("vccd", "xtb.xpre.pwx"), "ja_pwx_vccd")
        self.assertEqual(dj.probe_name("xtb.xpre.gie", "xtb.xpre.pwe"), "ja_gie_pwe")
        self.assertEqual(dj.probe_name("vssio", "xtb.xpre.gin"), "ja_gin_nsub")
        self.assertEqual(dj.probe_name("vssio", "xtb.xpre.pwn"), "ja_pwn_nwsub")


class DecisionRecordTests(unittest.TestCase):
    DR011 = (
        HERE.parent.parent
        / "spec"
        / "decision-records"
        / "DR-011-p4a-enumerated-junctions.md"
    )

    def test_dr011_appendix_is_the_derivation(self):
        text = self.DR011.read_text(encoding="utf-8")
        begin, end = (
            "<!-- derive_junctions.py:begin -->\n",
            "<!-- derive_junctions.py:end -->",
        )
        self.assertEqual(text.count(begin), 1)
        self.assertEqual(text.count(end), 1)
        self.assertEqual(
            text.split(begin)[1].split(end)[0], dj.render_markdown(dj.derive()) + "\n"
        )


class ProbeCoverageTests(unittest.TestCase):
    def test_both_dc_requests_probe_every_reachable_junction_per_pair(self):
        derived = derived_pairs()
        for request in REQUESTS:
            with self.subTest(request=request.name):
                pairs = graded_pairs(request)
                probed = {(anode, cathode) for _, anode, cathode in pairs}
                self.assertEqual(
                    probed - derived,
                    set(),
                    "graded P4a cards on junctions that are not reachable",
                )
                self.assertEqual(
                    derived - probed,
                    set(),
                    "reachable junctions without a per-pair graded probe",
                )
                extra = diagnostic_pairs(request)
                self.assertEqual(len(extra), 30)
                self.assertEqual(set(extra.values()), derived_pairs(graded=False))

    def test_the_scheme_name_of_every_junction_is_its_graded_card(self):
        for request in REQUESTS:
            cards = {
                name: (anode, cathode) for name, anode, cathode in graded_pairs(request)
            }
            cards.update(diagnostic_pairs(request))
            for junction in dj.derive()["junctions"]:
                pair = (junction["anode"], junction["cathode"])
                self.assertEqual(
                    cards.get(dj.probe_name(*pair)), pair, f"{request.name}: {pair}"
                )

    def test_both_requests_grade_the_same_p4a_set(self):
        sets = []
        for request in REQUESTS:
            sets.append(
                {
                    (name, anode, cathode)
                    for name, anode, cathode in graded_pairs(request)
                }
            )
        self.assertEqual(sets[0], sets[1])

    def test_pooled_probes_are_ungraded_diagnostics_not_grades(self):
        for request in REQUESTS:
            measurements = {
                m["name"]: m
                for m in json.loads(request.read_text(encoding="utf-8"))["measurements"]
            }
            for name in POOLED_DIAGNOSTICS:
                self.assertIn(
                    name,
                    measurements,
                    f"{request.name}: {name} should stay as a diagnostic",
                )
                self.assertNotIn("limits", measurements[name])
                self.assertNotIn("spec_row", measurements[name])

    def test_par_cards_stay_under_ngspice_s_per_file_cap(self):
        for request in REQUESTS:
            cards = sum(
                1
                for m in json.loads(request.read_text(encoding="utf-8"))["measurements"]
                if "par(" in m["spice"]
            )
            self.assertLessEqual(cards, 99)

    def test_only_the_dc_benches_include_the_junction_observers(self):
        for name in DC_BENCHES:
            text = (HERE / name).read_text(encoding="utf-8")
            self.assertIn(
                f".include {SHARED_CORE}\n.include {OBSERVER_FILE}\n", text, name
            )
        ramp = (HERE / RAMP_BENCH).read_text(encoding="utf-8")
        self.assertIn(f".include {SHARED_CORE}\n", ramp)
        self.assertNotIn(OBSERVER_FILE, ramp)
        core = (HERE / SHARED_CORE).read_text(encoding="utf-8")
        self.assertNotIn("BJA_", core)
        per_junction = [
            line
            for line in dj.logical_lines(
                (HERE / OBSERVER_FILE).read_text(encoding="utf-8")
            )
            if line.startswith("BJA_")
        ]
        self.assertEqual(len(per_junction), 64)


if __name__ == "__main__":
    unittest.main()
