"""Check the SDF-annotated serializer reports against their committed inputs.

`klt signoff` at the pinned release compares only a report's recorded input
hash with the manifest pin: it re-hashes neither the report nor the files the
report was produced from. This check does both, without the PDK. The two
standard-cell model files are outside the repository: each report's recorded
digests for them are compared with the pinned values, but the installed files
are not re-hashed here; `klt functional-verification --check` covers that
locally (manifests/README.md).

Each report must name the routed netlist (or, for a control, its faulted copy)
as its one repository source, and must have annotated cell and interconnect
delays with only the documented classes dropped.

The cocotb loader checks its own digest and the suite's before executing the
suite. klt echoes the request's digest variables in each raw report, so the
report can be checked against both the request and the current Python files.
Each report's SDF must be the one generated for its corner, read at that
corner's triplet.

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
LOADER = BENCH / "sdf_serializer_bench.py"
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


# sky130_fd_sc_hd `primitives.v` and `sky130_fd_sc_hd.v` (flow/serializer/SDF.md).
CELL_MODELS = [
    "7d4b1441d06b0f2b9662befa675a0484d77149e04eb42a5f1fa2d4cfded7b2ce",
    "4a183a476baef9abb68d82808d24d8f2907ed7b6cdebff8d03002f45b12e7833",
]
# Classes the runs drop, with their counts. `timingcheck` is counted from the
# simulator log, where one warning can be split by interleaving (19, not 20).
DROPPED = {
    "timingcheck": {19, 20},
    "zero_delay_alias_port_interconnect": {2},
    "zero_delay_bus_port_source_interconnect": {8},
    "zero_delay_internal_bus_net_interconnect": {24},
}


def sha256(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def request_sha256(request):
    """The digest klt records as `provenance.request_sha256`."""
    canonical = json.dumps(request, sort_keys=True, separators=(",", ":"))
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
        report["testbench"] == LOADER.stem
        and report["status"] == ("fail" if control else "pass")
        and report["test_count"] == len(TESTS)
        and report["passed_count"] == len(TESTS) - len(failures)
        and report["failed_count"] == len(failures)
        and report["skipped_count"] == 0
    )


def expected_sources(sources, netlist):
    """The two cell models, plus `netlist` as the one repository source."""
    repo = [s["path"] for s in sources if s["scope"] == "repo"]
    models = [s["sha256"].removeprefix("sha256:")
              for s in sources if s["scope"] != "repo"]
    return repo == [str(netlist)] and sorted(models) == sorted(CELL_MODELS)


def full_annotation(sdf):
    dropped = {name: entry["count"] for name, entry in sdf["dropped"].items()}
    return (
        sdf["annotated"] is True
        and sdf["entries"] == "all"
        and set(dropped) == set(DROPPED)
        and all(count in DROPPED[name] for name, count in dropped.items())
    )


def problems():
    pins = read_pins(BENCH / "gate-reports.sha256")
    testbench_digests = {
        "SERIALIZER_LOADER_SHA256": (LOADER, sha256(LOADER)),
        "SERIALIZER_SUITE_SHA256": (SUITE, sha256(SUITE)),
    }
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
            request = json.loads((BENCH / f"{stem}.request.json").read_text())
            if provenance["request_sha256"] != request_sha256(request):
                yield f"{path}: request changed since the run"
            environment = report["environment"]
            if request["testbench"] != {"module": LOADER.stem, "search_path": "."}:
                yield f"{path}: request must use {LOADER} beside the request"
            for name, (source, digest) in testbench_digests.items():
                if environment.get("env", {}).get(name) != digest:
                    yield f"{path}: the recorded digest for {source.name} is missing or stale"
                elif request.get("env", {}).get(name) != digest:
                    yield f"{path}: the request's digest for {source.name} differs from the report"
            sdf = environment["sdf"]
            if sdf["file"]["sha256"] != generated[corner]:
                yield f"{path}: SDF is not the {corner} file in {SDF_RECORD}"
            if sdf["corner"] != triplet:
                yield f"{path}: SDF triplet is not `{triplet}`"
            if not full_annotation(sdf):
                yield f"{path}: SDF annotation mode or dropped classes differ"
            netlist = CONTROL_NETLIST if control else NETLIST
            if not expected_sources(environment["sources"], netlist):
                yield f"{path}: sources are not the cell models and {netlist}"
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
