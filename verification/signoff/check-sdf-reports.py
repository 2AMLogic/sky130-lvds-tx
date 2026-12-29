"""Check the SDF-annotated serializer reports against their committed inputs.

`klt signoff` at the pinned release compares only a report's recorded input
hash with the manifest pin: it re-hashes neither the report nor the files the
report was produced from. This check does both, without the PDK. The two
standard-cell model files are outside the repository and are not re-hashed
here; `klt functional-verification --check` covers them locally
(manifests/README.md).

The reports name the cocotb suite only by module, so its digest is pinned
beside theirs; update it only when the reports are regenerated. Each report's
SDF must also be the one generated for its corner, read at that corner's
triplet.

Run from the repository root.
"""

import hashlib
import json
import sys
from pathlib import Path

BENCH = Path("verification/serializer")
# Each corner and the SDF triplet it is simulated with (flow/serializer/SDF.md).
CORNERS = {"ss_n40C_1v76": "max", "ff_n40C_1v95": "min"}
SUITE = BENCH / "test_serializer.py"
FLOW = Path("flow/serializer")
SDF_RECORD = FLOW / "sdf.response.json"
DEF = FLOW / "serializer_routed.def"
SPEF = FLOW / "serializer_routed.spef"
TESTS = {
    "test_word_clock_is_div4_50pct",
    "test_bit_order_walking_ones",
    "test_no_dropped_or_repeated_bit_back_to_back",
    "test_reset_clears_outputs_and_restarts_count",
}
CONTROL_FAILURES = {
    "test_bit_order_walking_ones",
    "test_no_dropped_or_repeated_bit_back_to_back",
}
NETLIST = Path("flow/serializer/serializer_routed.v")
CONTROL_NETLIST = BENCH / "negative_control/serializer_routed_broken.v"


def sha256(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def request_sha256(path):
    """The digest klt records as `provenance.request_sha256`."""
    doc = json.loads(Path(path).read_text())
    canonical = json.dumps(doc, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(canonical.encode()).hexdigest()


def injected_fault(netlist):
    """The annotated negative control: the two `dout` bits exchanged."""
    for bit, other in ((0, 1), (1, 0)):
        line = f"assign dout[{bit}] = sr[{bit}];"
        if netlist.count(line) != 1:
            return None
        netlist = netlist.replace(line, f"assign dout[{bit}] = sr[{other}];")
    return netlist


def read_pins(path):
    pins = {}
    for line in path.read_text().splitlines():
        digest, name = line.split()
        pins[name] = digest
    return pins


def expected_outcomes(report, control):
    failures = CONTROL_FAILURES if control else set()
    tests = report["tests"]
    if len(tests) != len(TESTS) or {test["name"] for test in tests} != TESTS:
        return False
    for test in tests:
        if test["name"] in failures:
            if test["status"] != "failed" or test.get("error_type") != "AssertionError":
                return False
        elif test["status"] != "passed":
            return False
    return (
        report["testbench"] == SUITE.stem
        and report["status"] == ("fail" if control else "pass")
        and report["test_count"] == len(TESTS)
        and report["passed_count"] == len(TESTS) - len(failures)
        and report["failed_count"] == len(failures)
        and report["skipped_count"] == 0
    )


def problems():
    pins = read_pins(BENCH / "gate-reports.sha256")
    if pins.get(SUITE.name) != sha256(SUITE):
        yield f"{SUITE}: bytes differ from gate-reports.sha256"
    record = json.loads(SDF_RECORD.read_text())
    # klt 0.9.1 hashes the DEF only. Pin the SPEF with this response,
    # independently of the artifact list refreshed on every P&R run.
    generation = read_pins(FLOW / "sdf.sha256")
    if generation.get(SDF_RECORD.name) != sha256(SDF_RECORD):
        yield f"{SDF_RECORD}: bytes differ from sdf.sha256"
    def_digest = record["provenance"]["input"]["content_hash"]
    if record["def_path"]["path"] != str(DEF) or def_digest != "sha256:" + sha256(DEF):
        yield f"{DEF} changed since SDF generation"
    if record["spef_path"]["path"] != str(SPEF) or generation.get(SPEF.name) != sha256(SPEF):
        yield f"{SPEF} changed since SDF generation"
    generated = {c["corner"]: c["sdf"]["content_hash"] for c in record["corners"]}

    manifest = json.loads(Path("manifests/sky130-lvds-tx.json").read_text())
    cited = {e["file"]: e["content_hash"] for e in manifest["evidence"]["7.digital"]}
    expected = {str(BENCH / f"gate-{c}.report.json") for c in CORNERS}
    if set(cited) != expected:
        yield f"7.digital must cite exactly {sorted(expected)}"

    if injected_fault(NETLIST.read_text()) != CONTROL_NETLIST.read_text():
        yield f"{CONTROL_NETLIST} is not {NETLIST} with only the dout bits swapped"

    for corner, triplet in CORNERS.items():
        for control in (False, True):
            stem = f"gate-negative-control-{corner}" if control else f"gate-{corner}"
            path = BENCH / f"{stem}.report.json"
            if pins.get(path.name) != sha256(path):
                yield f"{path}: bytes differ from gate-reports.sha256"
                continue
            report = json.loads(path.read_text())
            if not expected_outcomes(report, control):
                yield f"{path}: unexpected test outcomes for {SUITE.stem}"
            provenance = report["provenance"]
            if str(path) in cited and cited[str(path)] != provenance["input"]["content_hash"]:
                yield f"{path}: manifest pin differs from the report's input hash"
            if provenance["request_sha256"] != request_sha256(BENCH / f"{stem}.request.json"):
                yield f"{path}: request changed since the run"
            environment = report["environment"]
            sdf = environment["sdf"]
            if sdf["file"]["sha256"] != generated[corner]:
                yield f"{path}: SDF is not the {corner} file in {SDF_RECORD}"
            if sdf["corner"] != triplet:
                yield f"{path}: SDF triplet is not `{triplet}`"
            inputs = [s for s in environment["sources"] if s["scope"] == "repo"]
            inputs.append(sdf["file"])
            for entry in inputs:
                if entry["sha256"].removeprefix("sha256:") != sha256(entry["path"]):
                    yield f"{path}: {entry['path']} changed since the run"


if __name__ == "__main__":
    found = list(problems())
    for problem in found:
        print(f"::error::{problem}")
    if found:
        sys.exit(1)
    print("SDF-annotated serializer reports match their committed inputs and expected test outcomes.")
