"""Stale SDF-annotated evidence must fail check-sdf-reports.py."""

import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CHECK = ROOT / "verification/signoff/check-sdf-reports.py"
BENCH = "verification/serializer"
FAST_LEGS = ("gate-ff_n40C_1v95", "gate-negative-control-ff_n40C_1v95")


def replace_report_and_pin(path, report):
    pins = path.with_name("gate-reports.sha256")
    before = hashlib.sha256(path.read_bytes()).hexdigest()
    path.write_text(json.dumps(report, indent=2) + "\n")
    after = hashlib.sha256(path.read_bytes()).hexdigest()
    pins.write_text(pins.read_text().replace(before, after))


def regenerate_fast_corner(scratch, edit):
    """Apply `edit` to both fast-corner reports and repin them."""
    for stem in FAST_LEGS:
        path = scratch / BENCH / f"{stem}.report.json"
        report = json.loads(path.read_text())
        edit(report)
        replace_report_and_pin(path, report)


class StaleEvidence(unittest.TestCase):
    def run_check(self, edited=None, mutate=None):
        with tempfile.TemporaryDirectory() as scratch:
            for name in ("manifests", "flow/serializer", "verification/serializer"):
                shutil.copytree(ROOT / name, Path(scratch) / name,
                                ignore=shutil.ignore_patterns(".klt", "__pycache__"))
            if edited:
                target = Path(scratch) / edited
                text = target.read_text()
                # A change that survives JSON re-serialisation, for requests.
                changed = text.replace('"random_seed": 21', '"random_seed": 22')
                target.write_text(changed if changed != text else text + "\n")
            if mutate:
                mutate(Path(scratch))
            return subprocess.run([sys.executable, "-I", str(CHECK)], cwd=scratch,
                                  capture_output=True, text=True)

    def test_committed_evidence_passes(self):
        result = self.run_check()
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_each_edited_file_fails(self):
        for edited in (
            "verification/serializer/gate-ss_n40C_1v76.report.json",
            "verification/serializer/gate-ff_n40C_1v95.request.json",
            "flow/serializer/serializer_routed.v",
            "flow/serializer/serializer_routed.def",
            "verification/serializer/test_serializer.py",
            "verification/serializer/sdf_serializer_bench.py",
            "flow/serializer/serializer_routed.ss_n40C_1v76.sdf",
            "verification/serializer/negative_control/serializer_routed_broken.v",
        ):
            with self.subTest(edited=edited):
                self.assertEqual(self.run_check(edited).returncode, 1)

    def test_only_refreshing_fast_corner_leaves_slow_suite_digests_stale(self):
        def refresh_fast(scratch):
            bench = scratch / BENCH
            suite = bench / "test_serializer.py"
            suite.write_text(suite.read_text().replace('clk, 2, unit=', 'clk, 1, unit='))
            digest = hashlib.sha256(suite.read_bytes()).hexdigest()
            for stem in FAST_LEGS:
                request_path = bench / f"{stem}.request.json"
                request = json.loads(request_path.read_text())
                request["env"]["SERIALIZER_SUITE_SHA256"] = digest
                request_path.write_text(json.dumps(request, indent=2) + "\n")

                report_path = bench / f"{stem}.report.json"
                report = json.loads(report_path.read_text())
                report["environment"]["env"]["SERIALIZER_SUITE_SHA256"] = digest
                canonical = json.dumps(request, sort_keys=True, separators=(",", ":"))
                report["provenance"]["request_sha256"] = hashlib.sha256(
                    canonical.encode()).hexdigest()
                replace_report_and_pin(report_path, report)

        result = self.run_check(mutate=refresh_fast)
        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        for stem in ("gate-ss_n40C_1v76", "gate-negative-control-ss_n40C_1v76"):
            self.assertIn(f"{stem}.report.json: the recorded digest for test_serializer.py",
                          result.stdout)
        for stem in FAST_LEGS:
            self.assertNotIn(f"{stem}.report.json:", result.stdout)
        self.assertNotIn("bytes differ", result.stdout)

    def test_re_pinned_report_without_suite_digest_fails(self):
        def remove_suite_digest(report):
            del report["environment"]["env"]["SERIALIZER_SUITE_SHA256"]

        self.assert_fast_reports_rejected(
            remove_suite_digest, "the recorded digest for test_serializer.py")

    def test_loader_refuses_changed_suite_before_executing_it(self):
        with tempfile.TemporaryDirectory() as scratch:
            loader = Path(scratch) / "sdf_serializer_bench.py"
            shutil.copyfile(ROOT / BENCH / loader.name, loader)
            suite = loader.with_name("test_serializer.py")
            source = b'print("executed suite")\n'
            suite.write_bytes(source)
            env = os.environ | {
                "SERIALIZER_LOADER_SHA256": hashlib.sha256(loader.read_bytes()).hexdigest(),
                "SERIALIZER_SUITE_SHA256": hashlib.sha256(source).hexdigest(),
            }
            command = [sys.executable, "-I", str(loader)]
            result = subprocess.run(command, env=env, capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn("executed suite", result.stdout)

            suite.write_bytes(source + b"\n")
            result = subprocess.run(command, env=env, capture_output=True, text=True)
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("test_serializer.py does not match", result.stderr)
            self.assertNotIn("executed suite", result.stdout)

    def test_filtered_suite_fails_after_repinning(self):
        def reset_only(report):
            for test in report["tests"]:
                if test["name"] != "test_reset_clears_outputs_and_restarts_count":
                    test.update(status="skipped", sim_time_ns=0, real_time_s=0)
                    test.pop("error_type", None)
                    test.pop("error_message", None)
            report.update(status="pass", passed_count=1, failed_count=0, skipped_count=3)

        result = self.run_check(mutate=lambda scratch: regenerate_fast_corner(scratch, reset_only))
        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        for stem in FAST_LEGS:
            self.assertIn(f"{stem}.report.json: unexpected test outcomes", result.stdout)
        self.assertNotIn("bytes differ", result.stdout)

    def test_duplicate_test_with_passing_counts_fails(self):
        def duplicate(report):
            report["tests"][0]["name"] = report["tests"][-1]["name"]

        result = self.run_check(mutate=lambda scratch: regenerate_fast_corner(scratch, duplicate))
        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        self.assertIn("gate-ff_n40C_1v95.report.json: unexpected test outcomes", result.stdout)

    def test_control_simulator_error_is_not_fault_detection(self):
        def simulator_error(report):
            for test in report["tests"]:
                if test["status"] == "failed":
                    test["error_type"] = "RuntimeError"

        result = self.run_check(mutate=lambda scratch: regenerate_fast_corner(scratch, simulator_error))
        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        self.assertIn("gate-negative-control-ff_n40C_1v95.report.json: unexpected test outcomes",
                      result.stdout)
        self.assertNotIn("bytes differ", result.stdout)

    def test_updated_extraction_with_fresh_pnr_digest_fails(self):
        def update_extraction(scratch):
            flow = scratch / "flow/serializer"
            spef = flow / "serializer_routed.spef"
            before = hashlib.sha256(spef.read_bytes()).hexdigest()
            # Update both the word_clk net total and its lumped capacitance.
            spef.write_text(spef.read_text().replace("word_clk 3.693852", "word_clk 7.387704"))
            after = hashlib.sha256(spef.read_bytes()).hexdigest()
            self.assertNotEqual(before, after)
            pnr = flow / "PNR.md"
            self.assertIn(before, pnr.read_text())
            pnr.write_text(pnr.read_text().replace(before, after))

        result = self.run_check(mutate=update_extraction)
        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        self.assertIn("serializer_routed.spef changed since SDF generation", result.stdout)

    def test_slow_sdf_at_fast_corner_fails_after_regeneration(self):
        def swap(scratch):
            flow = scratch / "flow/serializer"
            fast = flow / "serializer_routed.ff_n40C_1v95.sdf"
            shutil.copyfile(flow / "serializer_routed.ss_n40C_1v76.sdf", fast)
            digest = "sha256:" + hashlib.sha256(fast.read_bytes()).hexdigest()
            regenerate_fast_corner(
                scratch, lambda report: report["environment"]["sdf"]["file"].update(sha256=digest))

        result = self.run_check(mutate=swap)
        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        self.assertIn("SDF is not the ff_n40C_1v95 file", result.stdout)
        self.assertNotIn("bytes differ", result.stdout)

    def assert_fast_reports_rejected(self, edit, message):
        result = self.run_check(mutate=lambda scratch: regenerate_fast_corner(scratch, edit))
        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        for stem in FAST_LEGS:
            self.assertIn(f"{stem}.report.json: {message}", result.stdout)
        self.assertNotIn("bytes differ", result.stdout)

    def test_external_dut_fails_after_repinning(self):
        def external_dut(report):
            dut = report["environment"]["sources"][-1]
            self.assertEqual(dut.pop("scope"), "repo")
            dut.pop("path")
            dut.update(scope="external", sha256="sha256:" + "0" * 64)

        self.assert_fast_reports_rejected(external_dut, "sources are not")

    def test_wrong_repo_netlist_fails_after_repinning(self):
        def synth_netlist(report):
            path = "flow/serializer/serializer_synth.v"
            digest = hashlib.sha256((ROOT / path).read_bytes()).hexdigest()
            report["environment"]["sources"][-1].update(path=path, sha256="sha256:" + digest)

        self.assert_fast_reports_rejected(synth_netlist, "sources are not")

    def test_interconnect_only_fails_after_repinning(self):
        def interconnect_only(report):
            sdf = report["environment"]["sdf"]
            sdf["entries"] = "interconnect"
            sdf["dropped"]["iopath_interconnect_only"] = {"count": 148}

        self.assert_fast_reports_rejected(interconnect_only, "SDF annotation mode")

    def test_extra_dropped_delays_fail_after_repinning(self):
        def drop_more(report):
            report["environment"]["sdf"]["dropped"]["iopath_empty_delay"] = {"count": 1}

        self.assert_fast_reports_rejected(drop_more, "SDF annotation mode")

    def test_wrong_triplet_fails_after_regeneration(self):
        result = self.run_check(mutate=lambda scratch: regenerate_fast_corner(
            scratch, lambda report: report["environment"]["sdf"].update(corner="max")))
        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        self.assertIn("SDF triplet is not `min`", result.stdout)
        self.assertNotIn("bytes differ", result.stdout)


if __name__ == "__main__":
    unittest.main()
