import gzip
import hashlib
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

HERE = Path(__file__).resolve().parent
REPO_ROOT = HERE.parents[1]
SCRIPT = HERE / "summarize_coverage.py"
RECORD = HERE / "RECORD.md"

if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import summarize_coverage as sc


def copy_inputs(dst_root: Path) -> None:
    rel_paths = [
        "design/driver/driver.spice",
        "design/lvds_tx_analog.spice",
        "design/pad_cell/pad_cell.spice",
        "spec/target-spec.md",
        "sim/driver-dc/RECORD.md",
        "sim/driver-dc/driver_dc.spice",
        "sim/driver-dc/request.json",
        "sim/driver-dc/request-op.json",
        "sim/driver-dc/results/issue-375/local-g75.json.gz",
        "sim/driver-dc/results/report.json.gz",
        "sim/driver-dc/results/issue-178-regression/report.json",
        "sim/driver-dc/results/issue-193-regression/report.json",
        "sim/driver-tran/RECORD.md",
        "sim/driver-tran/driver_tran_1g.spice",
        "sim/driver-tran/driver_tran_400m.spice",
        "sim/driver-tran/results/r2/fleet-attempt/request-1g.json",
        "sim/driver-tran/results/r2/fleet-attempt/request-400m.json",
        "sim/driver-tran/results/r2/fleet-attempt/request-control.json",
        "sim/driver-tran/results/r2/fleet-attempt/report-1g.json.gz",
        "sim/driver-tran/results/r2/fleet-attempt/report-400m.json.gz",
        "sim/driver-tran/results/r2/fleet-attempt/report-control.json.gz",
        "sim/driver-tran/results/r3-isolation/report-1g.json.gz",
        "sim/driver-tran/results/r3-isolation/rephase-409ps/driver_tran_1g.spice",
        "sim/driver-tran/results/r3-isolation/rephase-409ps/request-1g.json",
        "sim/driver-tran/results/r3-isolation/rephase-409ps/report-1g.json.gz",
        "sim/pad-dc/RECORD.md",
        "sim/pad-dc/pad_shunt.spice",
        "sim/pad-dc/request.json",
        "sim/pad-dc/results/report.json.gz",
        "sim/driver-dc/results/issue-178-regression/batch-receipt.json",
        "sim/driver-dc/results/issue-193-regression/batch-receipt.json",
        "sim/pad-dc/results/batch-receipt.json",
        "sim/driver-tran/results/r2/fleet-attempt/batch-receipt-1g.json",
        "sim/driver-tran/results/r2/fleet-attempt/batch-receipt-400m.json",
        "sim/driver-tran/results/r2/fleet-attempt/batch-receipt-control.json",
        "sim/driver-tran/results/r3-isolation/batch-receipt-1g.json",
        "sim/driver-tran/results/r3-isolation/rephase-409ps/batch-receipt-1g.json",
        "sim/driver-zout-short/driver_zout.spice",
        "sim/driver-zout-short/request.json",
        "sim/driver-zout-short/results/report.json.gz",
        "sim/driver-zout-short/results/batch-receipt.json",
        "sim/driver-zout-short/driver_short.spice",
        "sim/driver-zout-short/request-short.json",
        "sim/driver-zout-short/results/issue-375/local-g75.json.gz",
        "sim/driver-zout-short/results/issue-339-final/request-short.json.gz",
        "sim/driver-zout-short/results/report-short.json.gz",
        "sim/driver-zout-short/results/batch-receipt-short.json",
    ]
    for rel in rel_paths:
        src = REPO_ROOT / rel
        dst = dst_root / rel
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, dst)


def write_report(path: Path, report: dict) -> None:
    if path.suffix == ".gz":
        with gzip.open(path, "wt", encoding="utf-8", compresslevel=1) as fh:
            json.dump(report, fh)
    else:
        path.write_text(json.dumps(report), encoding="utf-8")


def rebind_report_to_edited_deck(path: Path, deck: Path) -> None:
    report = sc.load_json(path)
    env = report["environment"]
    entry = next(
        e for e in env["netlist_closure"] if e["sha256"] == env["netlist_sha256"]
    )
    deck_sha = hashlib.sha256(deck.read_bytes()).hexdigest()
    env["netlist_sha256"] = entry["sha256"] = deck_sha
    write_report(path, report)


class DriverCharacterizationCoverageTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = sc.collect_coverage(REPO_ROOT)
        cls.rendered = sc.render_markdown(cls.data)

    def test_committed_record_matches_clean_checkout_regeneration(self):
        self.assertTrue(RECORD.exists(), f"{RECORD} does not exist")
        self.assertEqual(
            RECORD.read_text(encoding="utf-8"),
            self.rendered,
            "RECORD.md is stale; regenerate with: python3 sim/driver-characterization/summarize_coverage.py",
        )
        proc = subprocess.run(
            [sys.executable, str(SCRIPT), "--check"],
            cwd=REPO_ROOT,
            check=False,
            capture_output=True,
            text=True,
        )
        self.assertEqual(proc.returncode, 0, proc.stderr + proc.stdout)

    def test_markdown_tables_have_consistent_columns_and_balanced_backticks(self):
        lines = self.rendered.splitlines()
        idx = 0
        while idx < len(lines):
            if lines[idx].startswith("|"):
                header_cols = len(lines[idx].split("|")) - 2
                j = idx
                while j < len(lines) and lines[j].startswith("|"):
                    cells = lines[j].split("|")[1:-1]
                    self.assertEqual(
                        len(cells), header_cols, f"line {j + 1}: {lines[j]}"
                    )
                    for cell in cells:
                        self.assertEqual(
                            cell.count("`") % 2,
                            0,
                            f"line {j + 1}: unbalanced backticks in {cell!r}",
                        )
                    j += 1
                idx = j
            else:
                idx += 1

    def test_cross_check_nominal_pad_loaded_dc_against_raw_report(self):
        raw_path = REPO_ROOT / "sim/driver-dc/results/issue-193-regression/report.json"
        raw = json.loads(raw_path.read_text(encoding="utf-8"))
        nominal = next(
            c
            for c in raw["corners"]
            if c["process"] == "tt"
            and c["temperature_c"] == 27
            and c["supply_v"] == {"VVCCD": 1.8, "VVDDIO": 3.3}
        )
        by_name = {m["name"]: m for m in nominal["measurements"]}
        self.assertEqual(by_name["v_od_1"]["value"], 0.3499787)
        self.assertEqual(by_name["v_os_1"]["value"], 1.253748)

        checks = {entry["measurement"]: entry for entry in self.data["cross_checks"]}
        self.assertEqual(checks["v_od_1"]["value"], 0.3499787)
        self.assertEqual(checks["v_od_1"]["unit"], "V")
        self.assertEqual(checks["v_od_1"]["corner"], "tt/VVCCD=1.800_VVDDIO=3.300V/27C")
        self.assertEqual(checks["v_os_1"]["value"], 1.253748)
        self.assertEqual(checks["v_os_1"]["unit"], "V")
        self.assertEqual(checks["v_os_1"]["corner"], "tt/VVCCD=1.800_VVDDIO=3.300V/27C")
        self.assertEqual(checks["v_os_reg_1"]["value"], by_name["v_os_reg_1"]["value"])
        self.assertEqual(checks["v_os_reg_1"]["status"], "pass")

        self.assertIn("0.3499787 V", self.rendered)
        self.assertIn("1.253748 V", self.rendered)

    def test_rejects_changes_to_the_archived_core_only_run(self):
        rel = Path("sim/driver-dc/RECORD.md")
        original = (REPO_ROOT / rel).read_text()
        lines = original.splitlines()
        first = next(line for line in lines if line.startswith("| 1 | tt |"))
        second = next(line for line in lines if line.startswith("| 2 | tt |"))
        deck = next(line for line in lines if line.startswith("| Testbench sha256 |"))
        for case, old, new in (
            ("missing grade", first, first.replace("**FAIL**", "missing")),
            ("duplicate corner", first, second.replace("| 2 |", "| 1 |", 1)),
            ("missing original deck", deck, ""),
            ("substituted deck", deck, deck.replace("4e747a48", "c522327d")),
            ("substituted job", "klt-sim-b415b94ced6d", "klt-sim-0dc289f63be9"),
        ):
            with self.subTest(case=case), tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp)
                (root / rel).parent.mkdir(parents=True)
                (root / rel).write_text(original.replace(old, new, 1))
                with self.assertRaises(sc.IncompatibleLoadError):
                    sc.parse_core_only_dc_from_record(root)

    def test_static_common_mode_limits_by_transient_rate(self):
        for group in self.data["groups"]:
            if group["domain"] != "Transient (PRBS-7)":
                continue
            with self.subTest(group=group["id"]):
                metric = next(m for m in group["metrics"] if m["spec_row"] == "E2 / D2")
                limits = metric["provisional_limit"]
                self.assertIn("E2 window 1.125-1.375 V", limits)
                self.assertIn("regulation target 1.175-1.325 V", limits)
                if group["rate_or_mode"].startswith("400 Mb/s"):
                    self.assertIn("D2 1.125-1.375 V", limits)
                else:
                    self.assertIn("D2 1.175-1.325 V", limits)
                self.assertEqual(metric["status"], "missing")
                self.assertEqual(metric["missing"], group["corners_total"])

    def test_nominal_d2_uses_its_own_regulation_card(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            copy_inputs(root)
            path = root / "sim/driver-dc/results/issue-193-regression/report.json"
            report = sc.load_json(path)
            nominal = next(
                c
                for c in report["corners"]
                if c["corner_id"] == "tt/VVCCD=1.800_VVDDIO=3.300V/27C"
            )
            cards = nominal["measurements"]
            cards.remove(next(m for m in cards if m["name"] == "v_os_reg_1"))
            write_report(path, report)
            output = sc.render_markdown(sc.collect_coverage(root))
            self.assertRegex(
                output, r"(?m)^\| E2 \| `v_os_1` .*1\.253748 V.*\| `pass` \|"
            )
            self.assertRegex(
                output,
                r"(?m)^\| D2 \(DC band\) \| `v_os_reg_1` .*\*\*missing\*\*.*\| `missing` \|",
            )
            self.assertIn(
                "DC regulation band fails `13 / 75` corners (1 missing)", output
            )

    def test_groups_separate_core_only_pad_loaded_rates_and_loads(self):
        groups = {g["id"]: g for g in self.data["groups"]}
        expected_ids = {
            "dc_core_only_100ohm_5f008c90",
            "dc_pad_loaded_100ohm_5f008c90",
            "dc_pad_loaded_100ohm_7f862a88",
            "dc_pad_loaded_100ohm_a8972a3e",
            "tran_1g_100ohm_1pf_b90b61fd",
            "tran_400m_100ohm_1pf_b90b61fd",
            "tran_400m_control_ref_100ohm_2pf_b90b61fd",
            "tran_400m_control_ctl_100ohm_22pf_b90b61fd",
            "tran_1g_100ohm_1pf_1885eec5_360ps",
            "tran_1g_100ohm_1pf_1885eec5_409ps",
            "pad_only_dc_ac_11be4ca2",
            "zout_335",
            "short_335",
        }
        self.assertEqual(set(groups.keys()), expected_ids)
        self.assertEqual(
            groups["dc_core_only_100ohm_5f008c90"]["attachment"], "core-only"
        )
        self.assertEqual(
            groups["dc_pad_loaded_100ohm_a8972a3e"]["attachment"], "pad-loaded"
        )
        self.assertEqual(groups["pad_only_dc_ac_11be4ca2"]["attachment"], "pad-only")
        self.assertIn(
            "inapplicable",
            groups["pad_only_dc_ac_11be4ca2"]["e1_e2_d2_applicability"].lower(),
        )

        latest_dc = groups["dc_pad_loaded_100ohm_a8972a3e"]
        metrics = {m["name"]: m for m in latest_dc["metrics"]}
        self.assertEqual(metrics["v_od_1"]["fail"], 15)
        self.assertEqual(metrics["v_os_1"]["fail"], 13)
        self.assertEqual(metrics["v_os_reg_1"]["fail"], 13)
        self.assertEqual(metrics["v_od_1"]["missing"], 0)

        tran_1g = groups["tran_1g_100ohm_1pf_b90b61fd"]
        self.assertEqual(tran_1g["report_missing_measurements"], 621)
        self.assertEqual(tran_1g["errored_corners"], 34)
        tran_metrics = {m["name"]: m for m in tran_1g["metrics"]}
        self.assertEqual(tran_metrics["seq.m_vos_pp"]["fail"], 75)
        self.assertEqual(tran_metrics["seq.m_eye_h_v"]["fail"], 2)
        self.assertEqual(tran_metrics["E1 static V_OD"]["status"], "missing")
        self.assertEqual(tran_metrics["E2/D2 static V_OS"]["status"], "missing")

    def test_item_8_gaps_and_provisional_status_documented(self):
        for required_phrase in (
            "PROPOSED",
            "provisional",
            "a8972a3e",
            "Monte Carlo",
            "phase margin",
            "loop gain",
            "inapplicable",
            "python3 sim/driver-characterization/summarize_coverage.py",
        ):
            self.assertIn(required_phrase, self.rendered)

    def test_rejects_incompatible_dc_load_even_when_report_matches_deck(self):
        termination = "RL1 outp1 outn1 100"
        for original, replacement, error in (
            (termination, "RL1 outp1 outn1 50", "RL1"),
            (termination, "RL1 outp1 0 100", "RL1"),
            (termination, "RL1 outp1 outn1 100m", "RL1"),
            (termination, termination + "\nRparallel outn1 outp1 100", "RL1"),
            (
                "XPADP1 pcp1 0 pad_cell\nVPCN1 outn1 pcn1 DC 0\nXPADN1 pcn1 0 pad_cell",
                "VPCN1 outn1 pcn1 DC 0",
                "historical deck",
            ),
        ):
            with (
                self.subTest(replacement=replacement),
                tempfile.TemporaryDirectory() as tmp,
            ):
                root = Path(tmp)
                copy_inputs(root)
                deck = root / "sim/driver-dc/driver_dc.spice"
                deck.write_text(deck.read_text().replace(original, replacement))
                for rel in (
                    "report.json.gz",
                    "issue-178-regression/report.json",
                    "issue-193-regression/report.json",
                ):
                    rebind_report_to_edited_deck(
                        root / "sim/driver-dc/results" / rel, deck
                    )

                with self.assertRaisesRegex(sc.IncompatibleLoadError, error):
                    sc.collect_coverage(root)

    def test_rejects_disconnected_pad_in_transient_and_pad_only_probes(self):
        rephase = "driver-tran/results/r3-isolation/rephase-409ps"
        for deck_rel, report_rel, original, replacement in (
            (
                f"{rephase}/driver_tran_1g.spice",
                f"{rephase}/report-1g.json.gz",
                "vcmref padp padn vccd",
                "vcmref 0 padn vccd",
            ),
            (
                "pad-dc/pad_shunt.spice",
                "pad-dc/results/report.json.gz",
                "XPAD PAD 0 pad_cell",
                "XPAD 0 0 pad_cell",
            ),
        ):
            with self.subTest(deck=deck_rel), tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp)
                copy_inputs(root)
                deck = root / "sim" / deck_rel
                deck.write_text(deck.read_text().replace(original, replacement))
                rebind_report_to_edited_deck(root / "sim" / report_rel, deck)
                with self.assertRaisesRegex(
                    sc.IncompatibleLoadError, "historical deck"
                ):
                    sc.collect_coverage(root)

    def test_check_rejects_drift_in_each_reviewed_spec_row(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            copy_inputs(root)
            spec = root / "spec/target-spec.md"
            baseline = spec.read_text()
            for row, old, new in (
                ("E1", "247–454 mV", "300–454 mV"),
                ("E2", "1.125–1.375 V", "1.100–1.375 V"),
                ("D2", "loop phase margin ≥ 45°", "loop phase margin ≥ 60°"),
            ):
                with self.subTest(row=row):
                    line = next(
                        line
                        for line in baseline.splitlines()
                        if line.startswith(f"| {row} |")
                    )
                    self.assertIn(old, line)
                    spec.write_text(baseline.replace(line, line.replace(old, new, 1)))
                    proc = subprocess.run(
                        [
                            sys.executable,
                            str(SCRIPT),
                            "--repo-root",
                            str(root),
                            "--check",
                            "--out",
                            str(RECORD),
                        ],
                        check=False,
                        capture_output=True,
                        text=True,
                    )
                    self.assertNotEqual(proc.returncode, 0)
                    self.assertIn(f"spec/target-spec.md row {row}", proc.stderr)

    def test_checks_shunt_capacitor_connections_after_request_alter(self):
        with tempfile.TemporaryDirectory() as tmp:
            deck = Path(tmp) / "bench.spice"
            deck.write_text("CLP padp padn 1p\n")
            with self.assertRaisesRegex(sc.IncompatibleLoadError, "expected padp to 0"):
                sc.validate_deck_load(
                    deck,
                    expected_resistors={},
                    expected_capacitors={"CLP": ("padp", "0", 2e-12)},
                    alters={"CLP": 2e-12},
                    group_label="control",
                )

    def test_spice_milli_and_ohm_units(self):
        for value in ("100m", "100M", "100mOhm", "100mΩ"):
            with self.subTest(value=value):
                self.assertEqual(sc.parse_spice_value(value), 0.1)
        self.assertEqual(sc.parse_spice_value("1MegOhm"), 1e6)

    def test_rejects_substituted_sampling_phase_and_dc_revision(self):
        for src, dst in (
            (
                "driver-tran/results/r3-isolation/rephase-409ps/report-1g.json.gz",
                "driver-tran/results/r3-isolation/report-1g.json.gz",
            ),
            (
                "driver-dc/results/issue-178-regression/report.json",
                "driver-dc/results/issue-193-regression/report.json",
            ),
        ):
            with self.subTest(src=src), tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp)
                copy_inputs(root)
                shutil.copyfile(root / "sim" / src, root / "sim" / dst)
                with self.assertRaisesRegex(
                    sc.IncompatibleLoadError, "netlist closure"
                ):
                    sc.collect_coverage(root)

    def test_rejects_wrong_request_or_job_for_same_transient_deck(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            copy_inputs(root)
            r3 = root / "sim/driver-tran/results/r3-isolation"
            rephase = r3 / "rephase-409ps"
            shutil.copyfile(
                r3 / "batch-receipt-1g.json", rephase / "batch-receipt-1g.json"
            )
            with self.assertRaisesRegex(sc.IncompatibleLoadError, "job"):
                sc.collect_coverage(root)
            shutil.copyfile(
                REPO_ROOT / rephase.relative_to(root) / "batch-receipt-1g.json",
                rephase / "batch-receipt-1g.json",
            )
            shutil.copyfile(
                root / "sim/driver-tran/results/r2/fleet-attempt/request-1g.json",
                rephase / "request-1g.json",
            )
            with self.assertRaisesRegex(sc.IncompatibleLoadError, "Request digest"):
                sc.collect_coverage(root)

    def test_rejects_control_capacitance_substituted_into_1pf_design_group(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            copy_inputs(root)
            req_path = (
                root / "sim/driver-tran/results/r2/fleet-attempt/request-400m.json"
            )
            req = json.loads(req_path.read_text(encoding="utf-8"))
            req["analysis_steps"][0]["alter"] = {"CLP": 2.2e-11, "CLN": 2.2e-11}
            req_path.write_text(json.dumps(req), encoding="utf-8")

            with self.assertRaises(sc.IncompatibleLoadError):
                sc.collect_coverage(root)

    def test_rejects_pad_only_report_substituted_into_100ohm_dc_group(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            copy_inputs(root)
            pad_rpt = root / "sim/pad-dc/results/report.json.gz"
            with gzip.open(pad_rpt, "rt", encoding="utf-8") as fh:
                pad_data = json.load(fh)
            dc_rpt = root / "sim/driver-dc/results/issue-193-regression/report.json"
            dc_rpt.write_text(json.dumps(pad_data), encoding="utf-8")

            with self.assertRaises(sc.IncompatibleLoadError):
                sc.collect_coverage(root)

    def test_fails_when_required_input_is_removed(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            copy_inputs(root)
            (root / "sim/driver-dc/results/issue-193-regression/report.json").unlink()

            with self.assertRaises(FileNotFoundError):
                sc.collect_coverage(root)

            proc = subprocess.run(
                [
                    sys.executable,
                    str(SCRIPT),
                    "--repo-root",
                    str(root),
                    "--out",
                    str(root / "out.md"),
                ],
                check=False,
                capture_output=True,
                text=True,
            )
            self.assertNotEqual(proc.returncode, 0)

    def test_rendered_dc_summary_tracks_missing_results_in_both_states(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            copy_inputs(root)
            path = root / "sim/driver-dc/results/issue-193-regression/report.json"
            rpt = sc.load_json(path)
            corner = next(
                c
                for c in rpt["corners"]
                if any(
                    m["name"] == "v_od_1" and m["status"] == "fail"
                    for m in c["measurements"]
                )
            )
            cards = {m["name"]: m for m in corner["measurements"]}
            for name in ("v_od_1", "v_od_0"):
                self.assertEqual(cards[name]["status"], "fail")
            cards["v_od_1"]["value"] = None
            corner["measurements"].remove(cards["v_od_0"])
            # Two failing states count as one failed corner. One remaining fail still counts.
            cm = next(
                c
                for c in rpt["corners"]
                if any(
                    m["name"] == "v_os_1" and m["status"] == "fail"
                    for m in c["measurements"]
                )
            )
            cm["measurements"] = [
                m
                for m in cm["measurements"]
                if m["name"] not in ("v_os_1", "v_os_reg_1", "v_os_reg_0")
            ]
            write_report(path, rpt)
            rendered = sc.render_markdown(sc.collect_coverage(root))
            self.assertIn(
                "DC fails `14 / 75` corners (latest pad-loaded DC, 1 missing)", rendered
            )
            self.assertIn("DC fails `13 / 75` corners (0 missing)", rendered)
            self.assertIn(
                "DC regulation band fails `12 / 75` corners (1 missing)", rendered
            )
            self.assertIn(
                "E1 misses `14 / 75`, E2 misses `13 / 75`, D2 misses `12 / 75`",
                rendered,
            )
            self.assertIn("60 pass / 14 fail / 1 missing", rendered)

    def test_counts_omitted_and_null_request_cards_and_updates_context(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            copy_inputs(root)
            path = root / "sim/driver-tran/results/r2/fleet-attempt/report-1g.json.gz"
            rpt = sc.load_json(path)
            cards = rpt["corners"][1]["measurements"]
            cards.remove(next(m for m in cards if m["name"] == "seq.m_bit128"))
            write_report(path, rpt)
            rendered = sc.render_markdown(sc.collect_coverage(root))
            self.assertIn("674/675 observed, 1 missing", rendered)
            self.assertIn(
                "622 missing measurements, including 621 E5 edge cards", rendered
            )

            cards = rpt["corners"][0]["measurements"]
            next(m for m in cards if m["name"] == "seq.m_bit127")["value"] = None
            ripple = next(
                m
                for m in rpt["corners"][0]["measurements"]
                if m["name"] == "seq.m_vos_pp"
            )
            ripple["status"] = "error"  # A stale numeric value carries no grade.
            write_report(path, rpt)
            rendered = sc.render_markdown(sc.collect_coverage(root))
            self.assertIn("673/675 observed, 2 missing", rendered)
            self.assertIn("624 missing meas", rendered)
            self.assertIn("`V_OS(PP)` fails `74 / 75`", rendered)
            self.assertIn("`V_OS(PP)` misses `74 / 75`", rendered)

    def test_rejects_truncated_corner_grid(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            copy_inputs(root)
            path = root / "sim/driver-dc/results/issue-193-regression/report.json"
            rpt = sc.load_json(path)
            rpt["corners"].pop()
            write_report(path, rpt)
            with self.assertRaisesRegex(sc.IncompatibleLoadError, "corner grid"):
                sc.collect_coverage(root)

    def test_revision_table_and_pad_context_follow_inputs(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            copy_inputs(root)
            with (root / "design/pad_cell/pad_cell.spice").open("a") as pad:
                pad.write("* new working-tree revision\n")
            path = root / "sim/pad-dc/results/report.json.gz"
            rpt = sc.load_json(path)
            rpt["corners"][0]["measurements"].pop()
            write_report(path, rpt)
            rendered = sc.render_markdown(sc.collect_coverage(root))
            self.assertIn("(pad-only) | **No (historical)**", rendered)
            self.assertIn("`pad-dc` passes `14 / 15`", rendered)

    def test_check_passes_for_comment_only_edits_to_design_netlists(self):
        for netlist in ("driver/driver.spice", "lvds_tx_analog.spice"):
            with self.subTest(netlist=netlist), tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp)
                copy_inputs(root)
                with (root / "design" / netlist).open("a") as spice:
                    spice.write("* comment-only working-tree edit\n")
                proc = subprocess.run(
                    [
                        sys.executable,
                        str(SCRIPT),
                        "--repo-root",
                        str(root),
                        "--check",
                        "--out",
                        str(RECORD),
                    ],
                    check=False,
                    capture_output=True,
                    text=True,
                )
                self.assertEqual(proc.returncode, 0, proc.stderr + proc.stdout)

    def test_revision_flag_reads_yes_only_for_a_matching_netlist(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            copy_inputs(root)
            pad = root / "design/pad_cell/pad_cell.spice"
            with pad.open("a") as spice:
                spice.write("* edited working-tree revision\n")
            rendered = sc.render_markdown(sc.collect_coverage(root))
            self.assertIn(
                "| `design/pad_cell/pad_cell.spice` | `11be4ca2e27e` (pad-only) "
                "| **No (historical)** |",
                rendered,
            )
            self.assertIn("(historical)", rendered)
            self.assertNotIn("historical (HEAD", rendered)

            real_sha256_file = sc.sha256_file

            def recorded_pad_digest(path: Path) -> str:
                if Path(path).resolve() == pad.resolve():
                    return sc.PAD_CELL
                return real_sha256_file(path)

            with mock.patch.object(sc, "sha256_file", recorded_pad_digest):
                rendered = sc.render_markdown(sc.collect_coverage(root))
            self.assertIn(
                "| `design/pad_cell/pad_cell.spice` | `11be4ca2e27e` (pad-only) "
                "| **Yes** |",
                rendered,
            )
            self.assertIn("(matches HEAD)", rendered)

    def test_e6_and_e7_are_graded_from_the_committed_bench_reports(self):
        groups = {g["id"]: g for g in self.data["groups"]}
        zout, short = groups["zout_335"], groups["short_335"]
        for group in (zout, short):
            self.assertEqual(group["dut_sha256"], sc.DRIVER_335)
            self.assertTrue(group["matches_working_tree_head"])
            self.assertEqual(group["coverage"], group["corners_total"])
            self.assertLessEqual(group["coverage"], 75)
            for metric in group["metrics"]:
                self.assertEqual(
                    metric["pass"] + metric["fail"] + metric["missing"] + metric.get("unqualified", 0),
                    metric["total"],
                )
        zm = {m["spec_row"]: m for m in zout["metrics"]}
        sm = {m["spec_row"]: m for m in short["metrics"]}
        # Six E6 readings per condition: three VCMREF points x two data states;
        # four, four and two short currents per E7 condition.
        self.assertEqual(zm["E6 (resistive part)"]["total"], 6 * zout["coverage"])
        self.assertEqual(zm["E6 (magnitude at 1 MHz)"]["total"], 6 * zout["coverage"])
        self.assertEqual(zm["E6 control (added admittance)"]["total"], 6 * zout["coverage"])
        self.assertEqual(sm["E7 (current, load kept)"]["total"], 4 * short["coverage"])
        self.assertEqual(sm["E7 (current, partner open)"]["total"], 4 * short["coverage"])
        self.assertEqual(sm["E7 (current, outputs together)"]["total"], 2 * short["coverage"])
        for key in ("n18", "p18", "nhv", "phv"):
            self.assertEqual(sm[f"E7 (stress {key}, load kept)"]["total"], 18 * short["coverage"])
            self.assertEqual(sm[f"E7 (stress {key}, partner open)"]["total"], 12 * short["coverage"])
        self.assertEqual(sm["E7 (stress esd_nfet_g5v0d10v5, load kept)"]["total"], 36 * short["coverage"])

        # The nominal condition is in every committed report; its findings are
        # pinned however many other conditions the report carries.
        def nominal(group):
            report = sc.load_json(REPO_ROOT / group["source_path"])
            return next(
                c
                for c in report["corners"]
                if c["process"] == "tt"
                and c["temperature_c"] == 27
                and c["supply_v"] == {"VVCCD": 1.8, "VVDDIO": 3.3}
            )

        zc = {m["name"]: m for m in nominal(zout)["measurements"]}
        for name, card in zc.items():
            if name.startswith(("rout_", "zout_")):
                self.assertEqual(card["status"], "pass", name)
                self.assertGreater(card["value"], 2000.0, name)
            if name.startswith("gctl_"):
                self.assertTrue(0.99 <= card["value"] <= 1.01, name)
            if name.startswith("dctl_"):
                self.assertTrue(-0.05 <= card["value"] <= 0.05, name)
        self.assertEqual(short["coverage"], 75)
        self.assertEqual(zout["coverage"], 75)
        self.assertEqual(short["errored_corners"], 0)
        # The E6 grid is complete: every condition has every requested reading.
        self.assertEqual(zout["errored_corners"], 0)
        self.assertEqual(zout["inconclusive_corners"], 0)
        self.assertEqual(zout["report_missing_measurements"], 0)
        for metric in zout["metrics"]:
            self.assertEqual(metric["missing"], 0, metric["spec_row"])
        # Fleet job klt-sim-51de1af27e0d: six readings per figure fail the
        # settle control, so two conditions stay unqualified (issue #372).
        for row, passed, failed, minimum in (
            ("E6 (resistive part)", 424, 20, 1126.025),
            ("E6 (magnitude at 1 MHz)", 414, 30, 1121.031),
        ):
            metric = zm[row]
            self.assertEqual(
                (metric["pass"], metric["fail"], metric["unqualified"], metric["below_fallback"]),
                (passed, failed, 6, 0),
                row,
            )
            self.assertEqual(metric["min_value"], minimum, row)
            self.assertEqual(
                metric["incomplete_corners"],
                ["ss/VVCCD=1.980_VVDDIO=2.970V/-40C", "sf/VVCCD=1.620_VVDDIO=2.970V/-40C"],
                row,
            )
        self.assertEqual(sm["E7 (current, load kept)"]["fail"], 0)
        self.assertEqual(sm["E7 (current, partner open)"]["fail"], 0)
        self.assertEqual(sm["E7 (current, outputs together)"]["fail"], 0)
        self.assertLess(sm["E7 (current, outputs together)"]["max_value"], 12e-3)
        self.assertEqual(sm["E7 (stress n18, load kept)"]["fail"], 0)
        self.assertEqual(sm["E7 (stress p18, load kept)"]["fail"], 0)
        self.assertEqual(sm["E7 (stress n18, partner open)"]["fail"], 300)
        self.assertEqual(sm["E7 (stress p18, partner open)"]["fail"], 450)
        self.assertEqual(sm["E7 (stress nhv, load kept)"]["fail"], 0)
        self.assertEqual(sm["E7 (stress phv, partner open)"]["fail"], 0)
        self.assertEqual(zc["rout_hi_1"]["value"], 5362.533)
        self.assertEqual(zc["zout_hi_1"]["value"], 3407.466)
        self.assertEqual(zc["vos_lo_1"]["value"], 1.119232)
        self.assertEqual(zc["vos_hi_1"]["value"], 1.368899)

        cards = {m["name"]: m for m in nominal(short)["measurements"]}
        for tag in ("pg1", "ng1", "pn1", "po1", "no1", "pg0", "ng0", "pn0", "po0", "no0"):
            self.assertEqual(cards[f"i_{tag}"]["status"], "pass", tag)
            self.assertLess(cards[f"i_{tag}"]["value"], 4e-3, tag)
            for key in ("n18", "p18", "nhv", "phv"):
                if tag[2:] in ("1", "0") and tag[:2] in ("pg", "ng", "pn"):
                    for pair in ("gs", "gd", "ds"):
                        self.assertEqual(cards[f"m_{tag}_{key}_{pair}"]["status"], "pass", (tag, key, pair))
        # The partner-open shorts that short the sinking output put the
        # floating pad over the thin-oxide rating; the sourcing ones do not.
        for tag, n18_fails, p18_fails in (("no1", 2, 3), ("po0", 2, 3), ("po1", 0, 0), ("no0", 0, 0)):
            for key, fails in (("n18", n18_fails), ("p18", p18_fails)):
                statuses = [cards[f"m_{tag}_{key}_{pair}"]["status"] for pair in ("gs", "gd", "ds")]
                self.assertEqual(statuses.count("fail"), fails, (tag, key))
        self.assertEqual(cards["i_pg1"]["value"], 0.00357328)
        self.assertEqual(cards["i_no1"]["value"], 0.003049017)
        self.assertGreater(cards["m_no1_p18_gs"]["value"], 2.7)
        self.assertEqual(cards["vp_no1"]["value"], 2.735161)
        self.assertIn("**E6**", self.rendered)
        self.assertIn("**E7**", self.rendered)
        self.assertIn("E6 and E7 coverage", self.rendered)

    def test_e6_fleet_receipt_binds_measurement_expressions(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            copy_inputs(root)
            request_path = root / sc.ZOUT_DIR / "request.json"
            request = sc.load_json(request_path)
            for card in request["measurements"]:
                if card["name"].startswith("settle_"):
                    card["expr"] = "0"
            write_report(request_path, request)
            with self.assertRaisesRegex(sc.IncompatibleLoadError, "Request digest"):
                sc.parse_zout_group(root)

    def test_bench_requests_match_their_netlists(self):
        # The per-device stress cards are derived from design/driver/driver.spice
        # and the pad cell; a regenerated request must equal the committed one.
        bench = REPO_ROOT / "sim/driver-zout-short"
        for script in ("gen_short_bench.py", "gen_zout_request.py", "negctl/gen_negctl.py"):
            proc = subprocess.run(
                [sys.executable, str(bench / script), "--check"],
                capture_output=True,
                text=True,
                cwd=bench,
            )
            self.assertEqual(proc.returncode, 0, f"{script}: {proc.stderr}{proc.stdout}")

    def test_qualified_grades_in_the_recorded_local_g75_runs(self):
        grids = self.data["hold_grids"]
        for label, expected in (("Driver DC", 150), ("E7 shorts", 750)):
            grid = grids[f"{label} (local-parallel)"]
            self.assertEqual((grid["conditions"], grid["qualified"], grid["total"]), (75, expected, expected))
            self.assertEqual(grid["flagged"], {})
            for metric in grid["metrics"]:
                self.assertEqual(metric["pass"] + metric["fail"], metric["total"], metric["spec_row"])
        short_failures = {m["spec_row"]: m["fail"] for m in grids["E7 shorts (local-parallel)"]["metrics"] if m["fail"]}
        self.assertEqual(short_failures, {"E7 (stress n18, partner open)": 300, "E7 (stress p18, partner open)": 450})
        self.assertTrue(all(m["fail"] == 0 for m in grids["Driver DC (local-parallel)"]["metrics"]))

    def test_e6_request_gives_differential_v_od_its_own_plausible_range(self):
        # V_OD is negative in data state 0, so the node-voltage floor must not
        # apply to it; the node-voltage cards keep the run-wide bound.
        request = json.loads((REPO_ROOT / "sim/driver-zout-short/request.json").read_text(encoding="utf-8"))
        bounds = request["options"]["node_voltage_bounds"]
        span = bounds["max"] - bounds["min"]
        for card in request["measurements"]:
            if card["name"].startswith("vod_"):
                self.assertEqual(card["plausible_range"], {"min": -span, "max": span}, card["name"])
            else:
                self.assertNotIn("plausible_range", card, card["name"])

    def test_e7_request_grades_every_device_class_at_its_rating(self):
        sys.path.insert(0, str(REPO_ROOT / "sim/driver-zout-short"))
        try:
            import gen_short_bench as bench
        finally:
            sys.path.pop(0)
        library = bench.load_library()
        counts = bench.device_counts(library)
        self.assertEqual(counts, {"n18": 11, "p18": 11, "nhv": 30, "phv": 83})
        self.assertEqual(bench.RATINGS_V["n18"][1], {"gs": 1.98, "gd": 1.98, "ds": 1.98})
        self.assertEqual(bench.RATINGS_V["phv"][1], {"gs": 5.5, "gd": 5.5, "ds": 11.0})
        self.assertEqual(bench.RATINGS_V["esd"][1], {"gs": 5.0, "gd": 5.0, "ds": 11.0})
        request = json.loads((REPO_ROOT / "sim/driver-zout-short/request-short.json").read_text(encoding="utf-8"))
        graded = [m for m in request["measurements"] if m.get("spec_row") == "E7"]
        self.assertTrue(all(m.get("limits") for m in graded))
        self.assertEqual(len(graded), 10 + 10 * 4 * 3 + 20 * 3)
        for card in graded:
            self.assertNotIn("max(max(", card["expr"])
        step_refs = {f"{step['name']}.{m['name']}" for step in request["analysis_steps"] for m in step["measurements"]}
        for card in request["measurements"]:
            self.assertIn(card["expr"], step_refs)
        controls = {m["name"]: m["limits"] for m in request["measurements"] if "limits" in m and m not in graded}
        limits = {"hold_complete": {"min": 0.060}}
        for short in bench.SHORTS:
            for state in bench.STATES:
                limits[f"settle_{short}{state}"] = {"min": 0, "max": 0.005}
                limits[f"settle_i_{short}{state}"] = {"min": 0, "max": 50e-6}
        self.assertEqual(controls, limits)
        hold = request["analysis_steps"][1]
        node_drift = [m["expr"] for m in hold["measurements"] if m["name"].startswith("drift_")]
        self.assertEqual(len(node_drift), 10 * 43)
        for tag in ("pg1", "pn0", "no1"):
            for node in (f"outn_{tag}", f"xdrv_{tag}.vcmfb", f"xdrv_{tag}.xsl_e1b.xmpw"):
                self.assertTrue(any(f"v({node}) - v(op1.{node})" in expr for expr in node_drift), node)
        # The hierarchy resolver maps a subcircuit port to its instance node
        # and keeps internal nodes under the instance.
        ports = library["driver"]["ports"]
        nodes = [f"n{i}" for i in range(len(ports))]
        devices = bench.expand(library, "xdrv_t", "driver", dict(zip(ports, nodes, strict=True)), "t")
        switches = {d["path"].rsplit(".", 1)[1]: d["nodes"] for d in devices if d["path"].startswith("xdrv_t.xsl_main.") and d["class"] == "n18"}
        self.assertEqual(switches["xmsna"][0], nodes[ports.index("outp")])
        self.assertEqual(switches["xmsna"][2], "xdrv_t.xsl_main.bot")

    def test_e7_negative_control_fails_the_short_circuit_grade(self):
        negctl = REPO_ROOT / "sim/driver-zout-short/negctl"
        report = sc.load_json(negctl / "report.json.gz")
        self.assertEqual(report["status"], "fail")
        closure = {e["path"]: e["sha256"] for e in report["environment"]["netlist_closure"]}
        scratch = negctl / "driver_xmps8.spice"
        self.assertEqual(
            closure["sim/driver-zout-short/negctl/driver_xmps8.spice"],
            sc.sha256_file(scratch),
        )
        design = (REPO_ROOT / "design/driver/driver.spice").read_text(encoding="utf-8").splitlines()
        scaled = scratch.read_text(encoding="utf-8").splitlines()
        changed = [(a, b) for a, b in zip(design, scaled, strict=True) if a != b]
        self.assertEqual(len(changed), 1)
        self.assertIn("mult={SCALE} m={SCALE}", changed[0][0])
        self.assertIn("mult={8*SCALE} m={8*SCALE}", changed[0][1])
        cards = {m["name"]: m for m in report["corners"][0]["measurements"]}
        self.assertGreater(cards["i_pg1"]["value"], 24e-3)
        self.assertEqual(cards["i_pg1"]["status"], "fail")
        self.assertGreater(cards["i_pn1"]["value"], 12e-3)
        self.assertEqual(cards["i_pn1"]["status"], "fail")


class OperatingPointHoldTests(unittest.TestCase):
    probes = REPO_ROOT / "sim/driver-zout-short/results/issue-375"

    def test_first_two_e7_probes_reproduce_every_recorded_op_card(self):
        old = sc.load_json(self.probes.parent / "report-short.json.gz")
        by_corner = {c["corner_id"]: c for c in old["corners"]}
        for process in ("sf", "ss"):
            report = sc.load_json(self.probes / f"{process}.json.gz")
            corner, = report["corners"]
            recorded = by_corner[corner["corner_id"]]
            replay = {m["name"]: m["value"] for m in corner["measurements"]}
            for m in recorded["measurements"]:
                self.assertEqual(replay[m["name"]], m["value"], (process, m["name"]))
            self.assertEqual(sc.summarize_hold(report, short=True)["qualified"], 10)

    def test_missing_short_current_control_excludes_only_its_instance(self):
        report = sc.load_json(self.probes / "ss.json.gz")
        corner, = report["corners"]
        corner["measurements"] = [m for m in corner["measurements"] if m["name"] != "settle_i_no1"]
        result = sc.summarize_hold(report, short=True)
        self.assertEqual(result["flagged"], {corner["corner_id"]: ["no1"]})
        rows = {m["spec_row"]: m for m in result["metrics"]}
        for row, count in (("current", 1), ("stress n18", 3), ("stress esd_nfet_g5v0d10v5", 6)):
            metric = rows[f"E7 ({row}, partner open)"]
            self.assertEqual(metric["unqualified"], count)
            self.assertEqual(metric["pass"] + metric["fail"], metric["total"] - count)
            for bound in ("min", "max"):
                self.assertNotIn("no1", metric[f"{bound}_state_or_sample"])

    def test_equilibrated_overcurrent_remains_a_qualified_failure(self):
        report = sc.load_json(self.probes / "negctl-xmps.json.gz")
        result = sc.summarize_hold(report, short=True)
        self.assertEqual(result["qualified"], 10)
        rows = {m["spec_row"]: m for m in result["metrics"]}
        for row in ("E7 (current, load kept)", "E7 (current, outputs together)"):
            self.assertGreater(rows[row]["fail"], 0, row)
            self.assertEqual(rows[row]["unqualified"], 0, row)

    def test_clamp_release_rejects_the_forced_op_and_both_state_differences(self):
        report = sc.load_json(REPO_ROOT / "sim/driver-dc/results/issue-375/negctl-clamp.json.gz")
        corner, = report["corners"]
        values = {m["name"]: m["value"] for m in corner["measurements"]}
        self.assertEqual(values["dc.vcmfb"], values["hold.start_vcmfb"])
        self.assertGreater(values["hold.end_vcmfb"] - values["dc.vcmfb"], 0.7)
        result = sc.summarize_hold(report, short=False)
        self.assertEqual(result["flagged"], {corner["corner_id"]: ["1"]})
        for m in result["metrics"]:
            self.assertEqual(m["unqualified"], 1)
            self.assertEqual(m["fail"], 0)
            self.assertEqual(m["pass"], 0 if m["spec_row"] in ("E3", "E4 (DC)") else 1)

    def test_local_run_cannot_satisfy_the_fleet_record(self):
        with self.assertRaisesRegex(sc.IncompatibleLoadError, "expected batch backend"):
            sc.read_hold_grid(REPO_ROOT, short=False, backend="batch",
                              report_rel="sim/driver-dc/results/issue-375/local-g75.json.gz")

    def test_local_grid_is_bound_to_its_producing_request_and_report(self):
        grids = (
            (False, "sim/driver-dc", "request.json"),
            (True, "sim/driver-zout-short", "request-short.json"),
        )
        for short, directory, request_name in grids:
            with self.subTest(directory), tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp)
                copy_inputs(root)
                report_rel = f"{directory}/results/issue-375/local-g75.json.gz"

                def grade():
                    return sc.read_hold_grid(root, short=short, backend="local-parallel", report_rel=report_rel)

                grade()
                # A different hold can report the same public cards and limits
                # while observing less, so its drift readings come out smaller.
                report = sc.load_json(root / report_rel)
                for corner in report["corners"]:
                    for card in corner["measurements"]:
                        if card["name"].startswith("settle_"):
                            card["value"] /= 1000
                write_report(root / report_rel, report)
                with self.assertRaisesRegex(sc.IncompatibleLoadError, "report differs from the local hold run"):
                    grade()

                shutil.copy2(REPO_ROOT / report_rel, root / report_rel)
                request_path = root / directory / request_name
                request = sc.load_json(request_path)
                request["analysis_steps"][1]["analysis"] = {"kind": "tran", "args": "1m 60m"}
                request_path.write_text(json.dumps(request), encoding="utf-8")
                with self.assertRaisesRegex(sc.IncompatibleLoadError, "request differs from the local hold run"):
                    grade()

    def test_pre_hold_fleet_report_cannot_qualify_the_new_grid(self):
        with self.assertRaisesRegex(sc.IncompatibleLoadError, "held measurement inventory"):
            sc.read_hold_grid(REPO_ROOT, short=True, backend="batch",
                              report_rel="sim/driver-zout-short/results/report-short.json.gz")

    def test_early_end_or_ungradable_solve_excludes_every_instance(self):
        for reason in ("hold_complete", "step", "inconclusive", "error"):
            report = sc.load_json(self.probes / "ss.json.gz")
            corner, = report["corners"]
            if reason == "hold_complete":
                next(m for m in corner["measurements"] if m["name"] == reason)["status"] = "fail"
            elif reason == "step":
                corner["steps"][1]["status"] = "not_reached"
            else:
                corner["status"] = reason
            result = sc.summarize_hold(report, short=True)
            self.assertEqual(result["qualified"], 0, reason)
            for m in result["metrics"]:
                self.assertEqual(m["unqualified"], m["total"])
                self.assertIsNone(m["max_value"])


class E6QualificationTests(unittest.TestCase):
    probes = REPO_ROOT / "sim/driver-zout-short/results/issue-372/ac-bias"

    def summarize(self, corners, figure):
        return sc.summarize_e6(corners, figure, spec_row="E6", definition="")

    def test_e6_reading_is_qualified_only_when_all_four_controls_pass(self):
        def corner(corner_id, failing=None):
            cards = []
            for pt in ("lo", "mid", "hi"):
                cards.append({"name": f"ref_{pt}", "status": "pass", "value": 0.0})
                for st in (1, 0):
                    cards.append({"name": f"rout_{pt}_{st}", "status": "fail", "value": 1500.0})
                    for stem in ("gctl", "dctl", "settle"):
                        cards.append({"name": f"{stem}_{pt}_{st}", "status": "pass", "value": 0.0})
            for card in cards:
                if card["name"] == failing:
                    card["status"] = "fail"
            return {"corner_id": corner_id, "status": "fail", "measurements": cards}

        clean = self.summarize([corner("a")], "rout")
        self.assertEqual((clean["pass"], clean["fail"], clean["below_fallback"]), (0, 6, 0))
        self.assertEqual(clean["incomplete_corners"], [])
        for failing, lost in (("gctl_lo_1", 1), ("dctl_mid_0", 1), ("settle_hi_1", 1), ("ref_lo", 2)):
            metric = self.summarize([corner("a"), corner("b", failing)], "rout")
            self.assertEqual(metric["fail"], 12 - lost, failing)
            self.assertEqual(metric["unqualified"], lost, failing)
            self.assertEqual(metric["incomplete_corners"], ["b"], failing)

    def test_e6_negative_controls_are_each_rejected_by_their_control(self):
        def failing_stems(name):
            report = sc.load_json(self.probes / f"negctl-{name}.json.gz")
            return {
                m["name"].split("_")[0]
                for m in report["corners"][0]["measurements"]
                if m["status"] != "pass" and m["name"].startswith(("gctl_", "dctl_", "ref_", "settle_"))
            }

        self.assertEqual(failing_stems("wrong-rctl"), {"gctl", "dctl"})
        self.assertEqual(failing_stems("load-kept"), {"ref"})
        self.assertEqual(failing_stems("no-nodeset"), {"settle"})

    def test_recorded_nominal_probe_matches_the_deck_and_qualifies_both_figures(self):
        report = (self.probes / "nominal.json.gz").relative_to(REPO_ROOT).as_posix()
        with mock.patch.object(sc, "ZOUT_REPORT", report):
            group = sc.parse_zout_group(REPO_ROOT)
        self.assertEqual(group["source_path"], report)
        self.assertEqual(group["coverage"], 1)
        self.assertEqual(group["report_missing_measurements"], 0)
        metrics = {metric["spec_row"]: metric for metric in group["metrics"]}
        for row in ("E6 (resistive part)", "E6 (magnitude at 1 MHz)"):
            metric = metrics[row]
            self.assertEqual((metric["total"], metric["pass"], metric["unqualified"]), (6, 6, 0))
            self.assertEqual(metric["below_fallback"], 0)
            self.assertEqual(metric["incomplete_corners"], [])

    def test_settle_uses_the_ac_bias_when_the_standalone_op_disagrees(self):
        report = sc.load_json(self.probes / "negctl-no-nodeset.json.gz")
        cards = {m["name"]: m for m in report["corners"][0]["measurements"]}
        self.assertAlmostEqual(cards["standalone.vod1"]["value"], 1.054208, places=5)
        self.assertAlmostEqual(cards["vod_lo_1"]["value"], 0.3318493, places=5)
        self.assertAlmostEqual(cards["settle_lo_1"]["value"], 0.724384, places=5)
        self.assertEqual(cards["settle_lo_1"]["status"], "fail")

    def test_diagnostic_veto_excludes_even_numeric_cards_with_passing_controls(self):
        ordinary = sc.load_json(self.probes / "sf.json.gz")["corners"][0]
        strict = sc.load_json(self.probes / "sf-strict.json.gz")["corners"][0]
        self.assertEqual(ordinary["corner_id"], strict["corner_id"])
        self.assertEqual(ordinary["status"], "fail")
        self.assertEqual(strict["status"], "inconclusive")
        # The veto applies to the solve. All impedance readings and all four
        # controls retain their numeric values and individual grades.
        self.assertEqual(ordinary["measurements"], strict["measurements"])
        for figure in ("rout", "zout"):
            good = self.summarize([ordinary], figure)
            self.assertEqual((good["pass"], good["fail"], good["unqualified"]), (2, 4, 0))
            self.assertEqual(good["below_fallback"], 0)
            vetoed = self.summarize([strict], figure)
            self.assertEqual((vetoed["pass"], vetoed["fail"], vetoed["unqualified"]), (0, 0, 6))
            self.assertEqual(vetoed["below_fallback"], 0)
            self.assertEqual(vetoed["incomplete_corners"], [strict["corner_id"]])

    def test_record_excludes_all_impedance_readings_from_the_strict_probe(self):
        report = (self.probes / "sf-strict.json.gz").relative_to(REPO_ROOT).as_posix()
        with mock.patch.object(sc, "ZOUT_REPORT", report):
            rendered = sc.render_markdown(sc.collect_coverage(REPO_ROOT))
        for row in ("E6 (resistive part)", "E6 (magnitude at 1 MHz)"):
            line = next(line for line in rendered.splitlines() if line.startswith(f"| {row} |"))
            self.assertTrue(
                line.endswith("| no qualified reading | no qualified reading | 0 pass / 0 fail / 0 missing / 6 unqualified |"),
                line,
            )
        spec_row = next(line for line in rendered.splitlines() if line.startswith("| **E6** |"))
        for figure in ("rout", "zout"):
            self.assertIn(
                f"`{figure}` 0/6 qualified, 0 pass at 2 kΩ, 0 below 2 kΩ, 0 below 1 kΩ, 6 unqualified",
                spec_row,
            )
        self.assertIn("E6 remains open.", spec_row)


if __name__ == "__main__":
    unittest.main()
