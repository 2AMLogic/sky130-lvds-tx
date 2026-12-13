import gzip
import hashlib
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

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
        "sim/driver-dc/results/report.json.gz",
        "sim/driver-dc/results/issue-178-regression/report.json",
        "sim/driver-dc/results/issue-193-regression/report.json",
        "sim/driver-tran/RECORD.md",
        "sim/driver-tran/driver_tran_1g.spice",
        "sim/driver-tran/driver_tran_400m.spice",
        "sim/driver-tran/request-1g.json",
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
    ]
    for rel in rel_paths:
        src = REPO_ROOT / rel
        dst = dst_root / rel
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, dst)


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

        self.assertIn("0.3499787 V", self.rendered)
        self.assertIn("1.253748 V", self.rendered)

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
            "74661ac9",
            "4acd14d6",
            "Monte Carlo",
            "phase margin",
            "loop gain",
            "inapplicable",
            "python3 sim/driver-characterization/summarize_coverage.py",
        ):
            self.assertIn(required_phrase, self.rendered)

    def test_rejects_incompatible_50ohm_load_fixture_in_100ohm_group(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            copy_inputs(root)
            deck = root / "sim/driver-dc/driver_dc.spice"
            modified_deck = (
                deck.read_text(encoding="utf-8")
                .replace("RL1 outp1 outn1 100", "RL1 outp1 outn1 50")
                .replace("RL0 outp0 outn0 100", "RL0 outp0 outn0 50")
            )
            deck.write_text(modified_deck, encoding="utf-8")
            new_sha = hashlib.sha256(deck.read_bytes()).hexdigest()

            for rel in (
                "sim/driver-dc/results/report.json.gz",
                "sim/driver-dc/results/issue-178-regression/report.json",
                "sim/driver-dc/results/issue-193-regression/report.json",
            ):
                p = root / rel
                if p.suffix == ".gz":
                    with gzip.open(p, "rt", encoding="utf-8") as fh:
                        rpt = json.load(fh)
                else:
                    rpt = json.loads(p.read_text(encoding="utf-8"))
                rpt["environment"]["netlist_sha256"] = new_sha
                for entry in rpt["environment"].get("netlist_closure", []):
                    if entry.get("path") == "sim/driver-dc/driver_dc.spice":
                        entry["sha256"] = new_sha
                if p.suffix == ".gz":
                    with gzip.open(p, "wt", encoding="utf-8") as fh:
                        json.dump(rpt, fh)
                else:
                    p.write_text(json.dumps(rpt), encoding="utf-8")

            with self.assertRaises(sc.IncompatibleLoadError):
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
            self.assertIn("100", proc.stderr)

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

    def test_preserves_injected_missing_measurement_in_substituted_report(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            copy_inputs(root)
            dc_rpt = root / "sim/driver-dc/results/issue-193-regression/report.json"
            rpt = json.loads(dc_rpt.read_text(encoding="utf-8"))
            for m in rpt["corners"][0]["measurements"]:
                if m["name"] == "v_od_1":
                    m["value"] = None
                    m["status"] = "error"
            dc_rpt.write_text(json.dumps(rpt), encoding="utf-8")

            data = sc.collect_coverage(root)
            groups = {g["id"]: g for g in data["groups"]}
            metrics = {
                m["name"]: m for m in groups["dc_pad_loaded_100ohm_a8972a3e"]["metrics"]
            }
            self.assertEqual(metrics["v_od_1"]["missing"], 1)
            self.assertEqual(metrics["v_od_1"]["pass"] + metrics["v_od_1"]["fail"], 74)


if __name__ == "__main__":
    unittest.main()
