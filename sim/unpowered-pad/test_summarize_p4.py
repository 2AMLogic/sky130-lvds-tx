"""`summarize_p4.py`: what a unit's P4 grade is read from, and how it is told apart.

A synthetic report stands in for a fleet deck, so the tests state the grading
rules without a report of their own: the P4 grade follows the four pad
currents only, an inconclusive unit is never a pass, a tie reads P/N, and the
two-report join is by `corner_id`.
"""

import importlib.util
import json
import os
import subprocess
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
SCRIPT = HERE / "summarize_p4.py"
SPEC = importlib.util.spec_from_file_location("summarize_p4", SCRIPT)
summarize_p4 = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(summarize_p4)

LIMIT = 2e-5


def measurement(name, value, status):
    return {"name": name, "value": value, "unit": "A", "status": status}


def corner(process, temperature, status, ipadp_max, ipadn_min, **extra):
    pads = [
        measurement("ipadp_max", ipadp_max, "pass" if abs(ipadp_max) <= LIMIT else "fail"),
        measurement("ipadp_min", 0.0, "pass"),
        measurement("ipadn_max", 0.0, "pass"),
        measurement("ipadn_min", ipadn_min, "pass" if abs(ipadn_min) <= LIMIT else "fail"),
    ]
    others = [
        measurement("gw_main_a", extra.get("gw", 0.01), "pass" if extra.get("gw", 0.01) <= 0.3 else "fail"),
    ]
    diagnostics = [{"severity": "warning", "code": "nonconvergence", "message": "Warning: Dynamic gmin stepping failed"}]
    if status != "inconclusive":
        diagnostics = [{"severity": "info", "code": "dc_homotopy_recovery", "message": "recovered"}]
    return {
        "corner_id": f"{process}/novdd/{temperature}C",
        "process": process,
        "temperature_c": temperature,
        "status": status,
        "runtime_s": 15.0,
        "measurements": pads + others,
        "diagnostics": diagnostics,
    }


def corner_list(*corners):
    return list(corners)


def report(*corners):
    return {"corners": list(corners)}


class Grade(unittest.TestCase):
    def test_pass_fail_and_inconclusive_are_counted_separately(self):
        rows = summarize_p4.grade(
            corner_list(
                corner("tt", 125, "pass", 3e-6, -1e-6),
                corner("fs", 125, "fail", 31e-6, -1e-6),
                corner("tt", -40, "inconclusive", 1e-6, -1e-6),
            )
        )
        self.assertEqual([r["status"] for r in rows], ["inconclusive", "pass", "fail"])
        self.assertEqual([r["p4"] for r in rows], ["pass", "pass", "fail"])
        self.assertEqual(summarize_p4.tally(rows), "1 pass, 1 fail, 1 inconclusive")
        self.assertEqual(summarize_p4.tally(rows, p4=True), "1 pass, 1 fail, 1 inconclusive")

    def test_p4_grade_reads_the_four_pad_currents_only(self):
        row = summarize_p4.grade(corner_list(corner("tt", 125, "fail", 3e-6, -1e-6, gw=0.42)))[0]
        self.assertEqual((row["status"], row["p4"]), ("fail", "pass"))
        self.assertEqual(row["other_rows_failing"], ["gw_main_a"])
        self.assertEqual(row["pad_rows_failing"], [])

    def test_peak_and_tie(self):
        tied = summarize_p4.grade(corner_list(corner("tt", 125, "fail", 206.324e-6, -206.324e-6)))[0]
        self.assertEqual((tied["pad"], round(tied["peak_ua"], 3)), ("P/N", 206.324))
        one = summarize_p4.grade(corner_list(corner("tt", 125, "fail", 206.324e-6, -166.319e-6)))[0]
        self.assertEqual((one["pad"], round(one["peak_ua"], 3)), ("P", 206.324))
        self.assertEqual((round(one["high_pad_max_ua"], 3), round(one["low_pad_min_ua"], 3)), (206.324, -166.319))

    def test_untrusted_values_carry_the_forcing_diagnostic(self):
        row = summarize_p4.grade(corner_list(corner("tt", -40, "inconclusive", 1.26e-6, -1e-6)))[0]
        self.assertEqual(row["diagnostics"], ["nonconvergence"])
        self.assertIn("untrusted: pass", summarize_p4.markdown([row], []))

    def test_rows_follow_the_deck_order_then_cold_before_hot(self):
        rows = summarize_p4.grade(
            corner_list(corner("fs", 125, "pass", 1e-6, 0.0), corner("tt", 125, "pass", 1e-6, 0.0), corner("tt", -40, "pass", 1e-6, 0.0))
        )
        self.assertEqual([r["corner_id"] for r in rows], ["tt/novdd/-40C", "tt/novdd/125C", "fs/novdd/125C"])


class Join(unittest.TestCase):
    def test_candidate_is_joined_by_corner_id_and_a_missing_unit_says_so(self):
        base = summarize_p4.grade(corner_list(corner("fs", 125, "fail", 31.0905e-6, 0.0), corner("ss", 125, "pass", 1.485e-6, 0.0)))
        cand = summarize_p4.grade(corner_list(corner("fs", 125, "pass", 3.1887e-6, 0.0)))
        text = summarize_p4.markdown(base, cand)
        self.assertIn("| fs / 125 | FAIL | 31.091 | PASS | 3.189 | P | 3.189 / 0.000 | none |", text)
        self.assertIn("| ss / 125 | PASS | 1.485 | not run | | | | |", text)
        self.assertIn("Base: 1 pass, 1 fail, 0 inconclusive. Candidate: 1 pass, 0 fail, 0 inconclusive.", text)


class Cli(unittest.TestCase):
    def test_reads_plain_and_gzipped_reports(self):
        with tempfile.TemporaryDirectory() as tmp:
            plain = os.path.join(tmp, "a.json")
            packed = os.path.join(tmp, "b.json.gz")
            with open(plain, "w", encoding="utf-8") as handle:
                json.dump(report(corner("tt", 125, "pass", 3e-6, 0.0)), handle)
            subprocess.run(["gzip", "-kf", plain], check=True)
            os.replace(os.path.join(tmp, "a.json.gz"), packed)
            for path in (plain, packed):
                out = subprocess.run(["python3", str(SCRIPT), path], check=True, capture_output=True, text=True).stdout
                self.assertIn("| tt / 125 | PASS | pass | 3.000 |", out)
                self.assertIn("Base: 1 pass, 0 fail, 0 inconclusive.", out)


if __name__ == "__main__":
    unittest.main()
