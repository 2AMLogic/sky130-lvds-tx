#!/usr/bin/env python3
"""Generate the E1/E2/D2 driver characterization coverage table from committed records."""

from __future__ import annotations

import argparse
import gzip
import hashlib
import json
import math
import re
import sys
from collections import Counter
from pathlib import Path
from typing import Any

NOMINAL_PROCESS = "tt"
NOMINAL_TEMP_C = 27
NOMINAL_VCCD = 1.8
NOMINAL_VDDIO = 3.3

# Historical run identities from the committed DC and transient netlist closures.
DRIVER_116 = "5f008c909faf1fe3d3cc5dd43a9146fa5db9a7cf605634fbf37f912075959137"
DRIVER_178 = "7f862a88ce159af2734c4f84dc31b68aaebac15733d59eddae5a0376027f35f3"
DRIVER_193 = "a8972a3e2c18c48919db8b1ac439aff795b9e2cf088dc8d81de34613b90bddb5"
PAD_CELL = "11be4ca2e27e2f1fa4968792dd61a3af6a8bad9f7f755e344a306ff54f18e116"
ANALOG_R2 = "b90b61fd221bb1d46e3a4aad0b670331218d43be473d03a08ab84e86af19d28f"
ANALOG_R3 = "1885eec576235f7be805b403ae0d6ff5b3bd8d0aa50ba89a4c579e122c601032"
STIM_1G_360 = "4e54adaf44c03a1499162a0cc24a9807aaaeb9a1afe9898b4482367de9fca6ba"
STIM_1G_409 = "89d878fd16c416156b63bcdd59f18e1bb08d7972de6e2549d1fc3341000c78d0"
STIM_400M = "16742e61db270ff2d29befadb5ace58f624200ce8a39a70a841ad9b3797963e2"
# The merged #166 resize (PR #186), the DUT of the E6/E7 benches (issue #335).
DRIVER_335 = "4bb17385ec8a546aa02d367459fc769c8ea9763e74864322e862bb2eb149261a"  # re-run on the final #339 netlist
# The same netlist with comments, blank lines, case and layout removed: the
# E6/E7 groups count as current under a comment-only edit to the design
# netlist, as `klt sim --check` grades it (cosmetic, measurements intact).
DRIVER_335_NORMALIZED = "12d0811c707f1fefffae3971b64e62fc73ed0705dd69a8ce24150f871d1fa7fd"
ZOUT_DIR = "sim/driver-zout-short"
# The G75 fleet report of each bench, then the single-condition local probe
# that stands in until the fleet run is committed (first existing path wins).
ZOUT_REPORTS = (f"{ZOUT_DIR}/results/report.json.gz",)
SHORT_REPORTS = (f"{ZOUT_DIR}/results/report-short.json.gz",)

# sim/driver-dc/RECORD.md at 1d18d15, before the pad-loaded addenda.
# Hash the G75 Markdown table from its header through row 75, excluding the final LF.
CORE_DC_TABLE_SHA256 = (
    "41e5c110c5b33116de3860a63694438cbad68639ca599fa053b9c3ebcc1ce52f"
)
CORE_DC_DECK_SHA256 = "4e747a4881b55aa6c36433519f7e14a43312caa3a76ac4e5f24d41d4d428b6d1"
CORE_DC_JOB = "klt-sim-b415b94ced6d"

# Top-level identities from those same reports. These decks fix every pad
# connection, including the zero-volt ammeters on both DC output pairs.
HISTORICAL_DECK_SHA256 = {
    "driver_dc.spice": "c522327d7f0994e51bb0774f95911b54a669639ac9633743d99f476860e06ed8",
    "driver_tran_1g.spice": "b258e87d9e6e64baa14357019f7348f73a30057303741d689ae889e37a68e692",
    "driver_tran_400m.spice": "9717577e518de492dfa825ecd9f36add1fab6394f2439983d86b4a97936aa361",
    "pad_shunt.spice": "ce27b60c0905e18fd337fa55aab6868946ca3a2cef8abedbc982712fe5399bb4",
    "driver_zout.spice": "d87b3f06b68c754bc406b6083e991dba5b30eaa56f9e30f7536d834c51195939",
    "driver_short.spice": "f0e1421e0b591ddb74f246ed0d68b8429239c6cfb53552b24faa3c8b37c4f09b",
}

# spec/target-spec.md at 594f898. Hash the complete table cells joined by
# "|" without column padding. Report grades were recorded against these rows.
REVIEWED_SPEC_ROWS = {
    "E1": "d2da64325a2173e3db214ceed722289c94f50acbdb3aab9048be6585eb63aa89",
    "E2": "74294708560299c6b515ccb0159e1e6d5de7d93d36ac25d583d8e6861ab8613d",
    "D2": "190452b2e765466d57b2e34686d7452359b74401268a44a87dc2c4dd2782e397",
    "E6": "b7426463c6d2b9bbbbb388a850de3498382f6f95efe20340d97bd5a18256ec40",
    "E7": "70d269f26bba6028e4c949390a8060faaecf7ed8c11b742e842ec4a9f183d567",
}

SPICE_SUFFIXES = {
    "f": 1e-15,
    "p": 1e-12,
    "n": 1e-9,
    "u": 1e-6,
    "m": 1e-3,
    "k": 1e3,
    "meg": 1e6,
    "g": 1e9,
    "t": 1e12,
}

VALUE_RE = re.compile(
    r"^([+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?)(meg|[fpnumkgt])?(?:ohm|Ω)?$",
    re.IGNORECASE,
)


class IncompatibleLoadError(ValueError):
    """Raised when a deck, request alter, or report does not match the expected load group."""


class SpecBaselineError(ValueError):
    """The cited specification differs from the baseline for the recorded grades."""


def normalized_netlist_sha256(text: str) -> str:
    lines: list[str] = []
    for raw in text.splitlines():
        stripped = raw.split("$", 1)[0].split(";", 1)[0].strip()
        if not stripped or stripped.startswith("*"):
            continue
        if stripped.startswith("+") and lines:
            lines[-1] += " " + stripped[1:].strip()
        else:
            lines.append(stripped)
    joined = "\n".join(re.sub(r"\s+", " ", line) for line in lines).lower()
    return hashlib.sha256(joined.encode()).hexdigest()


def sha256_file(path: Path) -> str:
    if not path.is_file():
        raise FileNotFoundError(f"Required file not found: {path}")
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load_json(path: Path) -> dict[str, Any]:
    if not path.is_file():
        raise FileNotFoundError(f"Required JSON file not found: {path}")
    if path.suffix == ".gz":
        with gzip.open(path, "rt", encoding="utf-8") as handle:
            return json.load(handle)
    return json.loads(path.read_text(encoding="utf-8"))


def parse_spice_value(token: str) -> float:
    match = VALUE_RE.fullmatch(token.strip())
    if not match:
        raise IncompatibleLoadError(f"Unparseable SPICE numeric value: {token!r}")
    mantissa = float(match.group(1))
    suffix = match.group(2)
    scale = SPICE_SUFFIXES[suffix.lower()] if suffix else 1.0
    return mantissa * scale


def parse_spice_deck(deck_path: Path) -> dict[str, Any]:
    if not deck_path.is_file():
        raise FileNotFoundError(f"Required SPICE deck not found: {deck_path}")
    logical_lines: list[str] = []
    for raw in deck_path.read_text(encoding="utf-8").splitlines():
        stripped = re.split(r"\s+(?:[$;]|//)", raw, maxsplit=1)[0].strip()
        if not stripped or stripped.startswith("*"):
            continue
        if stripped.startswith("+") and logical_lines:
            logical_lines[-1] = logical_lines[-1] + " " + stripped[1:].strip()
        else:
            logical_lines.append(stripped)

    resistors: dict[str, tuple[str, str, float]] = {}
    capacitors: dict[str, tuple[str, str, float]] = {}
    includes: list[str] = []
    ac_values: dict[str, float] = {}
    instances: list[tuple[str, str]] = []

    for line in logical_lines:
        parts = line.split()
        head = parts[0]
        lower = head.lower()
        if lower == ".include" and len(parts) >= 2:
            includes.append(parts[1].strip("\"'"))
        elif lower.startswith(("r", "c")):
            devices = resistors if lower.startswith("r") else capacitors
            if lower.startswith("r") and len(parts) == 5 and parts[4].lower().startswith("ac="):
                ac_values[head.upper()] = parse_spice_value(parts.pop()[3:])
            if len(parts) != 4 or head.upper() in devices:
                raise IncompatibleLoadError(
                    f"Unsupported or duplicate load in {deck_path.name}: {line}"
                )
            devices[head.upper()] = (
                parts[1].lower(),
                parts[2].lower(),
                parse_spice_value(parts[3]),
            )
        elif lower.startswith("x") and len(parts) >= 3:
            instances.append((head.upper(), parts[-1].lower()))

    return {
        "resistors": resistors,
        "capacitors": capacitors,
        "ac_values": ac_values,
        "includes": includes,
        "instances": instances,
    }


def is_close(
    actual: float, expected: float, rel_tol: float = 1e-6, abs_tol: float = 1e-18
) -> bool:
    return math.isclose(actual, expected, rel_tol=rel_tol, abs_tol=abs_tol)


def validate_deck_load(
    deck_path: Path,
    *,
    expected_resistors: dict[str, tuple[str, str, float]],
    expected_capacitors: dict[str, tuple[str, str, float]],
    alters: dict[str, Any] | None = None,
    require_pad_cell: bool | None = None,
    require_driver: bool | None = None,
    expected_ac_values: dict[str, float] | None = None,
    group_label: str,
) -> None:
    parsed = parse_spice_deck(deck_path)
    alter_upper = {k.upper(): float(v) for k, v in (alters or {}).items()}

    for kind, expected in (
        ("resistors", expected_resistors),
        ("capacitors", expected_capacitors),
    ):
        devices = parsed[kind]
        if set(devices) != set(expected):
            raise IncompatibleLoadError(
                f"{group_label}: expected {kind} {sorted(expected)} in {deck_path.name}, found {sorted(devices)}"
            )
        for name, (node_a, node_b, value) in expected.items():
            a, b, nominal = devices[name]
            actual = alter_upper.pop(name, nominal)
            if {a, b} != {node_a, node_b} or not is_close(actual, value):
                raise IncompatibleLoadError(
                    f"{group_label}: {name} connects {a} to {b} at {actual:g}, "
                    f"expected {node_a} to {node_b} at {value:g} in {deck_path.name}"
                )
    if alter_upper:
        raise IncompatibleLoadError(
            f"{group_label}: unexpected load alterations {sorted(alter_upper)}"
        )

    if parsed["ac_values"] != (expected_ac_values or {}):
        raise IncompatibleLoadError(
            f"{group_label}: AC-only resistances {parsed['ac_values']} in {deck_path.name}, "
            f"expected {expected_ac_values or {}}"
        )

    subckts = {subckt for _, subckt in parsed["instances"]}
    has_pad_cell = ("pad_cell" in subckts) or ("lvds_tx_analog" in subckts)
    has_driver = ("driver" in subckts) or ("lvds_tx_analog" in subckts)

    if require_pad_cell is not None and has_pad_cell != require_pad_cell:
        raise IncompatibleLoadError(
            f"{group_label}: pad attachment mismatch in {deck_path.name} "
            f"(has_pad_cell={has_pad_cell}, expected={require_pad_cell})"
        )
    if require_driver is not None and has_driver != require_driver:
        raise IncompatibleLoadError(
            f"{group_label}: driver presence mismatch in {deck_path.name} "
            f"(has_driver={has_driver}, expected={require_driver})"
        )


def validate_report_binding(
    report: dict[str, Any],
    deck_path: Path,
    *,
    included_digests: dict[str, str],
    deck_rel: str,
    group_label: str,
    external_paths: bool = False,
) -> None:
    env = report.get("environment", {})
    deck_sha = sha256_file(deck_path)
    if deck_sha != HISTORICAL_DECK_SHA256.get(deck_path.name):
        raise IncompatibleLoadError(
            f"{group_label}: {deck_path.name} differs from the historical deck for this run"
        )
    if env.get("netlist_sha256") != deck_sha:
        raise IncompatibleLoadError(
            f"{group_label}: report netlist_sha256 differs from {deck_path.name}"
        )
    expected = {deck_rel: deck_sha, **included_digests}
    # Runs staged outside the repo suppress every path. Match their full set of digests.
    identities = sorted(
        ("" if external_paths else path, sha) for path, sha in expected.items()
    )
    actual = sorted(
        (e.get("path") or "", e.get("sha256") or "")
        for e in env.get("netlist_closure", [])
    )
    if actual != identities:
        raise IncompatibleLoadError(
            f"{group_label}: report netlist closure differs from the expected deck, DUT or stimulus"
        )
    if not report.get("corners"):
        raise IncompatibleLoadError(f"{group_label}: report contains no corners")


def check_receipt(report: dict, receipt_path: Path, request: dict | None = None) -> str:
    receipt = load_json(receipt_path)
    job = report.get("environment", {}).get("remote", {}).get("job_id")
    if not job or job != receipt.get("job_id"):
        raise IncompatibleLoadError(f"Report job differs from {receipt_path}")
    if request is not None:
        # These klt receipts hash canonical JSON without batch submission settings.
        payload = {k: v for k, v in request.items() if k != "batch"}
        canonical = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode()
        if hashlib.sha256(canonical).hexdigest() != receipt.get("request_sha256"):
            raise IncompatibleLoadError(f"Request digest differs from {receipt_path}")
    return job


def validate_corner_grid(report: dict, request: dict, group_label: str) -> None:
    grid = request["corners"]
    supplies = grid.get("supply_v", {})
    rails = list(
        zip(supplies.get("VVCCD", [None]), supplies.get("VVDDIO", [None]), strict=True)
    )
    expected = {
        (p, t, vccd, vddio)
        for p in grid["process"]
        for t in grid["temperature_c"]
        for vccd, vddio in rails
    }
    actual = {
        (
            c["process"],
            c["temperature_c"],
            c["supply_v"].get("VVCCD"),
            c["supply_v"].get("VVDDIO"),
        )
        for c in report["corners"]
    }
    if actual != expected or len(actual) != len(report["corners"]):
        raise IncompatibleLoadError(
            f"{group_label}: report corner grid differs from request"
        )


def requested_cards(request: dict, step_name: str | None = None) -> set[str]:
    names = (
        {m["name"] for m in request.get("measurements", [])}
        if step_name is None
        else set()
    )
    for step in request.get("analysis_steps", []):
        if step_name is None or step["name"] == step_name:
            names.update(
                f"{step['name']}.{m['name']}"
                for m in step["measurements"]
                if not m.get("intermediate")
            )
    return names


def measured_value(card: dict) -> float | None:
    value = card.get("value")
    if (
        card.get("status") in ("pass", "fail")
        and type(value) in (int, float)
        and math.isfinite(value)
    ):
        return value
    return None


def format_num(value: float | None, precision: int = 7) -> str:
    if value is None:
        return "missing"
    if value == 0.0:
        return "0"
    return f"{value:.{precision}g}"


def summarize_scalar_metric(
    corners: list[dict[str, Any]],
    measurement_name: str,
    *,
    spec_row: str,
    definition: str,
    state_label: str,
    provisional_limit: str,
    default_unit: str,
) -> dict[str, Any]:
    values: list[tuple[float, str, str]] = []
    pass_count = 0
    fail_count = 0
    missing_count = 0
    inconclusive_count = 0
    unit = default_unit

    for corner in corners:
        cid = corner["corner_id"]
        c_status = corner.get("status")
        if c_status == "inconclusive":
            inconclusive_count += 1
        found = next(
            (
                m
                for m in corner.get("measurements", [])
                if m.get("name") == measurement_name
            ),
            None,
        )
        if found is None:
            missing_count += 1
            continue
        if found.get("unit"):
            unit = found["unit"]
        val = measured_value(found)
        status = found.get("status")
        if val is None:
            missing_count += 1
            continue
        values.append((float(val), cid, state_label))
        if status == "pass":
            pass_count += 1
        elif status == "fail":
            fail_count += 1

    mn = min(values, key=lambda x: x[0]) if values else None
    mx = max(values, key=lambda x: x[0]) if values else None
    return {
        "name": measurement_name,
        "spec_row": spec_row,
        "definition": definition,
        "provisional_limit": provisional_limit,
        "unit": unit,
        "min_value": mn[0] if mn else None,
        "min_corner": mn[1] if mn else None,
        "min_state_or_sample": mn[2] if mn else None,
        "max_value": mx[0] if mx else None,
        "max_corner": mx[1] if mx else None,
        "max_state_or_sample": mx[2] if mx else None,
        "pass": pass_count,
        "fail": fail_count,
        "missing": missing_count,
        "inconclusive": inconclusive_count,
        "total": len(corners),
        "status": "missing" if not values else ("fail" if fail_count else "pass"),
    }


def summarize_bit_observers(
    corners: list[dict[str, Any]],
    step_prefix: str,
    bit_names: list[str],
) -> dict[str, Any]:
    samples: list[tuple[float, float, str, str]] = []
    missing_count = 0
    total_count = len(corners) * len(bit_names)
    unit = "V"

    for corner in corners:
        cid = corner["corner_id"]
        by_name = {m["name"]: m for m in corner.get("measurements", [])}
        for name in bit_names:
            m = by_name.get(name, {})
            if m.get("unit"):
                unit = m["unit"]
            val = measured_value(m)
            if val is None:
                missing_count += 1
            else:
                samples.append((abs(float(val)), float(val), cid, name))

    mn = min(samples, key=lambda x: x[0]) if samples else None
    mx = max(samples, key=lambda x: x[0]) if samples else None
    return {
        "name": f"abs({step_prefix}.m_bit*)",
        "spec_row": "E1 (proxy, limited time)",
        "definition": "magnitude of 9 signed differential PRBS-7 bit samples per corner at fixed strobe phase (ungraded observer; not DC V_OD)",
        "provisional_limit": "ungraded (E1 DC window 0.247-0.454 V provisional)",
        "unit": unit,
        "min_value": mn[0] if mn else None,
        "min_signed_value": mn[1] if mn else None,
        "min_corner": mn[2] if mn else None,
        "min_state_or_sample": f"{mn[3]} (signed {format_num(mn[1])} V)"
        if mn
        else None,
        "max_value": mx[0] if mx else None,
        "max_signed_value": mx[1] if mx else None,
        "max_corner": mx[2] if mx else None,
        "max_state_or_sample": f"{mx[3]} (signed {format_num(mx[1])} V)"
        if mx
        else None,
        "pass": 0,
        "fail": 0,
        "missing": missing_count,
        "inconclusive": 0,
        "total": total_count,
        "observed": len(samples),
        "status": "observer",
    }


def missing_card_counts(report: dict, expected: set[str]) -> Counter[str]:
    missing: Counter[str] = Counter()
    for corner in report["corners"]:
        observed = {
            m["name"]
            for m in corner.get("measurements", [])
            if measured_value(m) is not None
        }
        missing.update(expected - observed)
    return missing


def corner_grades(corners: list[dict], expected: set[str]) -> dict[str, int]:
    counts = dict.fromkeys(("pass", "fail", "missing"), 0)
    for corner in corners:
        cards = {
            m["name"]: m
            for m in corner.get("measurements", [])
            if m["name"] in expected and measured_value(m) is not None
        }
        if any(m["status"] == "fail" for m in cards.values()):
            counts["fail"] += 1
        elif cards.keys() == expected:
            counts["pass"] += 1
        else:
            counts["missing"] += 1
    return {**counts, "total": len(corners)}


def parse_core_only_dc_from_record(repo_root: Path) -> dict[str, Any]:
    record_path = repo_root / "sim/driver-dc/RECORD.md"
    if not record_path.is_file():
        raise FileNotFoundError(
            f"Required core-only DC record not found: {record_path}"
        )
    text = record_path.read_text(encoding="utf-8").partition("\n## Addendum")[0]

    if "| Load | 100 Ω differential" not in text:
        raise IncompatibleLoadError(
            "dc_core_only_100ohm_5f008c90: sim/driver-dc/RECORD.md does not declare a 100 Ω differential load"
        )

    dut_match = re.search(r"\| DUT netlist sha256 \| `([0-9a-f]{64})`", text)
    deck_match = re.search(r"\| Testbench sha256 \| `([0-9a-f]{64})`", text)
    job_match = re.search(
        r"^\| Backend \| `batch`, job `(klt-sim-[0-9a-f]+)`", text, re.MULTILINE
    )
    if not (dut_match and deck_match and job_match):
        raise IncompatibleLoadError(
            "dc_core_only_100ohm_5f008c90: missing provenance digests in sim/driver-dc/RECORD.md"
        )

    dut_sha = dut_match.group(1)
    deck_sha = deck_match.group(1)
    job_id = job_match.group(1)
    if (dut_sha, deck_sha, job_id) != (DRIVER_116, CORE_DC_DECK_SHA256, CORE_DC_JOB):
        raise IncompatibleLoadError(
            "Core-only DUT, deck or job in sim/driver-dc/RECORD.md differs from the archived run"
        )

    table = re.search(r"^\| # \| Process \|.*(?:\n\|.*)*", text, re.MULTILINE)
    if (
        not table
        or hashlib.sha256(table[0].encode()).hexdigest() != CORE_DC_TABLE_SHA256
    ):
        raise IncompatibleLoadError(
            "Core-only G75 table in sim/driver-dc/RECORD.md differs from the archived run"
        )
    rows = [
        [cell.strip() for cell in line.split("|")[1:-1]]
        for line in table[0].splitlines()[2:]
    ]

    def make_cid(row: list[str]) -> str:
        proc = row[1]
        temp = row[2]
        vccd, vddio = [float(x.strip()) for x in row[3].split("/")]
        return f"{proc}/VVCCD={vccd:.3f}_VVDDIO={vddio:.3f}V/{temp}C"

    def extract_col(
        col_idx: int,
        verdict_idx: int,
        *,
        name: str,
        spec_row: str,
        definition: str,
        state_label: str,
        provisional_limit: str,
    ) -> dict[str, Any]:
        vals: list[tuple[float, str]] = []
        passes = 0
        fails = 0
        for row in rows:
            val_v = round(float(row[col_idx]) / 1000.0, 7)
            cid = make_cid(row)
            vals.append((val_v, cid))
            if "FAIL" in row[verdict_idx].upper():
                fails += 1
            else:
                passes += 1
        mn = min(vals, key=lambda x: x[0])
        mx = max(vals, key=lambda x: x[0])
        return {
            "name": name,
            "spec_row": spec_row,
            "definition": definition,
            "provisional_limit": provisional_limit,
            "unit": "V",
            "min_value": mn[0],
            "min_corner": mn[1],
            "min_state_or_sample": state_label,
            "max_value": mx[0],
            "max_corner": mx[1],
            "max_state_or_sample": state_label,
            "pass": passes,
            "fail": fails,
            "missing": 0,
            "inconclusive": 0,
            "total": len(rows),
            "status": "fail" if fails else "pass",
        }

    metrics = [
        extract_col(
            4,
            10,
            name="v_od_1",
            spec_row="E1",
            definition="static differential voltage v(outp1)-v(outn1), state 1 (0.1 mV table precision in RECORD.md)",
            state_label="state 1",
            provisional_limit="0.247-0.454 V (provisional)",
        ),
        extract_col(
            5,
            10,
            name="v_od_0",
            spec_row="E1",
            definition="static differential voltage v(outn0)-v(outp0), state 0 (0.1 mV table precision in RECORD.md)",
            state_label="state 0",
            provisional_limit="0.247-0.454 V (provisional)",
        ),
        extract_col(
            6,
            11,
            name="v_os_1",
            spec_row="E2",
            definition="static output common mode (v(outp1)+v(outn1))/2, state 1 (0.1 mV table precision in RECORD.md)",
            state_label="state 1",
            provisional_limit="1.125-1.375 V (provisional)",
        ),
        extract_col(
            7,
            11,
            name="v_os_0",
            spec_row="E2",
            definition="static output common mode (v(outp0)+v(outn0))/2, state 0 (0.1 mV table precision in RECORD.md)",
            state_label="state 0",
            provisional_limit="1.125-1.375 V (provisional)",
        ),
        extract_col(
            6,
            12,
            name="v_os_reg_1",
            spec_row="D2 (DC band)",
            definition="static common mode state 1 graded against 1.25 V +/- 75 mV regulation band",
            state_label="state 1",
            provisional_limit="1.175-1.325 V (provisional)",
        ),
        extract_col(
            7,
            12,
            name="v_os_reg_0",
            spec_row="D2 (DC band)",
            definition="static common mode state 0 graded against 1.25 V +/- 75 mV regulation band",
            state_label="state 0",
            provisional_limit="1.175-1.325 V (provisional)",
        ),
        {
            "name": "D2 AC loop gain & phase margin",
            "spec_row": "D2 (AC stability)",
            "definition": "CMFB open-loop AC gain and phase margin across G75",
            "provisional_limit": ">= 45 deg (provisional)",
            "unit": "deg",
            "min_value": None,
            "min_corner": None,
            "min_state_or_sample": None,
            "max_value": None,
            "max_corner": None,
            "max_state_or_sample": None,
            "pass": 0,
            "fail": 0,
            "missing": 75,
            "inconclusive": 0,
            "total": 75,
            "status": "missing",
        },
    ]

    any_miss = sum(
        1
        for row in rows
        if (
            "FAIL" in row[10].upper()
            or "FAIL" in row[11].upper()
            or "FAIL" in row[12].upper()
        )
    )

    return {
        "id": "dc_core_only_100ohm_5f008c90",
        "title": "Core-only DC (100 Ω diff, pre-#116 baseline)",
        "domain": "DC (op)",
        "attachment": "core-only",
        "load": "100 Ω differential (core driver outputs, no pad_cell)",
        "rate_or_mode": "static DC (state 1 & state 0, EM0=EM1=0)",
        "design_revision": f"design/driver/driver.spice `{dut_sha[:12]}` (deck `{deck_sha[:12]}`, job `{job_id}`)",
        "dut_path": "design/driver/driver.spice",
        "dut_sha256": dut_sha,
        "source_path": "sim/driver-dc/RECORD.md",
        "source_note": (
            "Original core-only G75 table (lines 381-457, 0.1 mV printed precision). "
            "`sim/driver-dc/results/report.json.gz` was overwritten in #116 (`811507e`) "
            "by the pad-loaded run (`klt-sim-0dc289f63be9`), so no core-only raw JSON "
            "report remains in the working tree."
        ),
        "corners_total": 75,
        "passed_corners": 75 - any_miss,
        "failed_corners": any_miss,
        "errored_corners": 0,
        "inconclusive_corners": 0,
        "report_status": "fail",
        "report_missing_measurements": 0,
        "e1_e2_d2_applicability": "Applicable (DC deterministic half only; core-only without pad_cell; no MC, no D2 AC)",
        "metrics": metrics,
    }


def parse_pad_loaded_dc_report(
    repo_root: Path,
    *,
    group_id: str,
    title: str,
    report_rel: str,
    revision_note: str,
    dut_sha: str,
) -> dict[str, Any]:
    deck_path = repo_root / "sim/driver-dc/driver_dc.spice"
    report_path = repo_root / report_rel
    report = load_json(report_path)

    validate_deck_load(
        deck_path,
        expected_resistors={
            "RL1": ("outp1", "outn1", 100.0),
            "RL0": ("outp0", "outn0", 100.0),
        },
        expected_capacitors={},
        require_pad_cell=True,
        require_driver=True,
        group_label=group_id,
    )
    validate_report_binding(
        report,
        deck_path,
        deck_rel="sim/driver-dc/driver_dc.spice",
        included_digests={
            "design/driver/driver.spice": dut_sha,
            "design/pad_cell/pad_cell.spice": PAD_CELL,
        },
        group_label=group_id,
    )
    if dut_sha == DRIVER_116:
        job_id = report["environment"]["remote"]["job_id"]
        if job_id != "klt-sim-0dc289f63be9":
            raise IncompatibleLoadError(
                f"{group_id}: job differs from the #116 DC record"
            )
    else:
        job_id = check_receipt(report, report_path.with_name("batch-receipt.json"))
    request = load_json(repo_root / "sim/driver-dc/request.json")
    validate_corner_grid(report, request, group_id)
    expected = requested_cards(request)
    if expected != {m["name"] for m in report["measurements"]}:
        raise IncompatibleLoadError(
            f"{group_id}: DC request differs from the recorded measurement inventory"
        )
    corners = report["corners"]

    metrics = [
        summarize_scalar_metric(
            corners,
            "v_od_1",
            spec_row="E1",
            definition="static differential voltage v(outp1)-v(outn1) at pad node, state 1",
            state_label="state 1",
            provisional_limit="0.247-0.454 V (provisional)",
            default_unit="V",
        ),
        summarize_scalar_metric(
            corners,
            "v_od_0",
            spec_row="E1",
            definition="static differential voltage v(outn0)-v(outp0) at pad node, state 0",
            state_label="state 0",
            provisional_limit="0.247-0.454 V (provisional)",
            default_unit="V",
        ),
        summarize_scalar_metric(
            corners,
            "v_os_1",
            spec_row="E2",
            definition="static output common mode (v(outp1)+v(outn1))/2 at pad node, state 1",
            state_label="state 1",
            provisional_limit="1.125-1.375 V (provisional)",
            default_unit="V",
        ),
        summarize_scalar_metric(
            corners,
            "v_os_0",
            spec_row="E2",
            definition="static output common mode (v(outp0)+v(outn0))/2 at pad node, state 0",
            state_label="state 0",
            provisional_limit="1.125-1.375 V (provisional)",
            default_unit="V",
        ),
        summarize_scalar_metric(
            corners,
            "v_os_reg_1",
            spec_row="D2 (DC band)",
            definition="static common mode state 1 graded against 1.25 V +/- 75 mV regulation band",
            state_label="state 1",
            provisional_limit="1.175-1.325 V (provisional)",
            default_unit="V",
        ),
        summarize_scalar_metric(
            corners,
            "v_os_reg_0",
            spec_row="D2 (DC band)",
            definition="static common mode state 0 graded against 1.25 V +/- 75 mV regulation band",
            state_label="state 0",
            provisional_limit="1.175-1.325 V (provisional)",
            default_unit="V",
        ),
        {
            "name": "D2 AC loop gain & phase margin",
            "spec_row": "D2 (AC stability)",
            "definition": "CMFB open-loop AC gain and phase margin across G75",
            "provisional_limit": ">= 45 deg (provisional)",
            "unit": "deg",
            "min_value": None,
            "min_corner": None,
            "min_state_or_sample": None,
            "max_value": None,
            "max_corner": None,
            "max_state_or_sample": None,
            "pass": 0,
            "fail": 0,
            "missing": len(corners),
            "inconclusive": 0,
            "total": len(corners),
            "status": "missing",
        },
    ]

    diag_counts = report.get("diagnostic_counts", {})
    nonconv = diag_counts.get("by_code", {}).get("nonconvergence", 0)
    note = revision_note
    if nonconv:
        note = f"{revision_note} Report also records {nonconv} `nonconvergence` warnings on passing corners (homotopy recovery; all 75 corners complete)."

    return {
        "id": group_id,
        "title": title,
        "domain": "DC (op)",
        "attachment": "pad-loaded",
        "load": "100 Ω differential + 4× pad_cell (shunt-only)",
        "rate_or_mode": "static DC (state 1 & state 0, EM0=EM1=0)",
        "design_revision": f"design/driver/driver.spice `{dut_sha[:12]}`, pad_cell `{PAD_CELL[:12]}` (job `{job_id}`)",
        "dut_path": "design/driver/driver.spice",
        "dut_sha256": dut_sha,
        "source_path": report_rel,
        "source_note": note,
        "corners_total": report["corner_count"],
        "passed_corners": report["passed"],
        "failed_corners": report["failed"],
        "errored_corners": report["errored"],
        "inconclusive_corners": report["inconclusive"],
        "report_status": report["status"],
        "report_missing_measurements": missing_card_counts(report, expected).total(),
        "e1_e2_d2_applicability": "Applicable (DC deterministic half at pad node; no MC, no D2 AC)",
        "metrics": metrics,
        "dc_grades": {
            row: corner_grades(corners, {f"{name}_1", f"{name}_0"})
            for row, name in (("E1", "v_od"), ("E2", "v_os"), ("D2", "v_os_reg"))
        },
        "_raw_corners": corners,
    }


def parse_transient_group(
    repo_root: Path,
    *,
    group_id: str,
    title: str,
    deck_rel: str,
    request_rel: str,
    report_rel: str,
    step_name: str,
    expected_cap_pf: float,
    rate_label: str,
    revision_label: str,
    dut_sha: str,
    stimulus_sha: str,
    external_paths: bool = False,
) -> dict[str, Any]:
    deck_path = repo_root / deck_rel
    request_path = repo_root / request_rel
    report_path = repo_root / report_rel
    request = load_json(request_path)
    report = load_json(report_path)

    step = next((s for s in request["analysis_steps"] if s["name"] == step_name), None)
    if step is None:
        raise IncompatibleLoadError(f"{group_id}: request missing step {step_name}")
    validate_deck_load(
        deck_path,
        expected_resistors={"RL": ("padp", "padn", 100.0)},
        expected_capacitors={
            "CLP": ("padp", "0", expected_cap_pf * 1e-12),
            "CLN": ("padn", "0", expected_cap_pf * 1e-12),
        },
        alters=step.get("alter"),
        require_pad_cell=True,
        require_driver=True,
        group_label=group_id,
    )

    stimulus_name = deck_path.name.replace("driver_tran_", "prbs7_stim_")
    validate_report_binding(
        report,
        deck_path,
        deck_rel=deck_rel,
        included_digests={
            "design/lvds_tx_analog.spice": dut_sha,
            f"sim/driver-tran/{stimulus_name}": stimulus_sha,
        },
        group_label=group_id,
        external_paths=external_paths,
    )
    receipt_name = request_path.name.replace("request-", "batch-receipt-")
    job_id = check_receipt(report, report_path.with_name(receipt_name), request)
    corners = report["corners"]
    expected = requested_cards(request, step_name)
    validate_corner_grid(report, request, group_id)
    missing = missing_card_counts(report, expected)
    step_missing = missing.total()
    missing_edges = sum(
        n for name, n in missing.items() if name.startswith(f"{step_name}.m_e5_")
    )
    bit_names = sorted(n for n in expected if n.startswith(f"{step_name}.m_bit"))

    # E9 and D2 use the spec column for the rate of the verified bench.
    eye_limit_v, d2_band = {
        "driver_tran_1g.spice": (0.150, "1.175-1.325 V"),
        "driver_tran_400m.spice": (0.120, "1.125-1.375 V"),
    }[deck_path.name]

    metrics = [
        {
            "name": "E1 static V_OD",
            "spec_row": "E1",
            "definition": "steady-state differential output voltage V_OD (not directly measured by transient PRBS-7 deck)",
            "provisional_limit": "0.247-0.454 V (provisional)",
            "unit": "V",
            "min_value": None,
            "min_corner": None,
            "min_state_or_sample": None,
            "max_value": None,
            "max_corner": None,
            "max_state_or_sample": None,
            "pass": 0,
            "fail": 0,
            "missing": len(corners),
            "inconclusive": 0,
            "total": len(corners),
            "status": "missing",
        },
        summarize_scalar_metric(
            corners,
            f"{step_name}.m_eye_h_v",
            spec_row="E9 (distinct from E1)",
            definition="differential eye height m_eh - m_el across 127 strobes at fixed sampling phase (peak-to-peak opening, not single-polarity V_OD)",
            state_label=f"step {step_name}, 127-bit eye",
            provisional_limit=f">= {eye_limit_v:.3f} V (provisional)",
            default_unit="V",
        ),
        summarize_bit_observers(corners, step_name, bit_names),
        {
            "name": "E2/D2 static V_OS",
            "spec_row": "E2 / D2",
            "definition": "static/mean output common mode V_OS (not recorded in transient report; only peak-to-peak m_vos_pp is saved)",
            "provisional_limit": (
                "E2 window 1.125-1.375 V (regulation target 1.175-1.325 V), "
                f"D2 {d2_band} (provisional)"
            ),
            "unit": "V",
            "min_value": None,
            "min_corner": None,
            "min_state_or_sample": None,
            "max_value": None,
            "max_corner": None,
            "max_state_or_sample": None,
            "pass": 0,
            "fail": 0,
            "missing": len(corners),
            "inconclusive": 0,
            "total": len(corners),
            "status": "missing",
        },
        summarize_scalar_metric(
            corners,
            f"{step_name}.m_vos_pp",
            spec_row="E4 dynamic (distinct from E2/D2)",
            definition="peak-to-peak (v(padp)+v(padn))/2 over settled PRBS-7 window (dynamic ripple, not static V_OS level)",
            state_label=f"step {step_name}, settled PRBS-7",
            provisional_limit="<= 0.150 V (provisional)",
            default_unit="V",
        ),
    ]

    load_desc = f"100 Ω differential + {expected_cap_pf:g} pF/pad (pad-loaded via lvds_tx_analog)"
    if not is_close(expected_cap_pf, 1.0):
        load_desc += " [NON-DESIGN CONTROL LOAD]"

    return {
        "id": group_id,
        "title": title,
        "domain": "Transient (PRBS-7)",
        "attachment": "pad-loaded",
        "load": load_desc,
        "rate_or_mode": rate_label,
        "design_revision": f"design/lvds_tx_analog.spice `{dut_sha[:12]}` ({revision_label}, job `{job_id}`)",
        "dut_path": "design/lvds_tx_analog.spice",
        "dut_sha256": dut_sha,
        "source_path": report_rel,
        "source_step": step_name,
        "source_note": (
            f"Report status `{report['status']}` ({report['passed']} pass, {report['failed']} fail, "
            f"{report['errored']} errored corners). Step `{step_name}` has {step_missing} missing measurements, "
            f"including {missing_edges} E5 edge cards. Request: `{request_rel}`."
        ),
        "corners_total": len(corners),
        "passed_corners": report["passed"],
        "failed_corners": report["failed"],
        "errored_corners": report["errored"],
        "inconclusive_corners": report["inconclusive"],
        "report_status": report["status"],
        "report_missing_measurements": step_missing,
        "e1_e2_d2_applicability": (
            "Partial/indirect: E1 static V_OD and E2/D2 static V_OS are missing; "
            "eye height (E9), 9-bit signed samples, and V_OS(PP) (E4 dynamic) have distinct definitions."
        ),
        "metrics": metrics,
    }


def parse_pad_only_probe(repo_root: Path) -> dict[str, Any]:
    deck_path = repo_root / "sim/pad-dc/pad_shunt.spice"
    report_path = repo_root / "sim/pad-dc/results/report.json.gz"
    report = load_json(report_path)

    validate_deck_load(
        deck_path,
        expected_resistors={},
        expected_capacitors={},
        require_pad_cell=True,
        require_driver=False,
        group_label="pad_only_dc_ac_11be4ca2",
    )
    validate_report_binding(
        report,
        deck_path,
        deck_rel="sim/pad-dc/pad_shunt.spice",
        included_digests={"design/pad_cell/pad_cell.spice": PAD_CELL},
        group_label="pad_only_dc_ac_11be4ca2",
    )
    request = load_json(repo_root / "sim/pad-dc/request.json")
    job_id = check_receipt(report, report_path.with_name("batch-receipt.json"), request)
    expected = requested_cards(request)
    validate_corner_grid(report, request, "pad_only_dc_ac_11be4ca2")
    pad_sha = PAD_CELL
    corners = report["corners"]

    metrics = [
        {
            "name": "E1 / E2 / D2",
            "spec_row": "E1, E2, D2",
            "definition": "inapplicable to pad-only probe (no driver and no 100 Ω differential termination)",
            "provisional_limit": "inapplicable",
            "unit": "n/a",
            "min_value": None,
            "min_corner": None,
            "min_state_or_sample": None,
            "max_value": None,
            "max_corner": None,
            "max_state_or_sample": None,
            "pass": 0,
            "fail": 0,
            "missing": 0,
            "inconclusive": 0,
            "total": len(corners),
            "status": "inapplicable",
        },
        summarize_scalar_metric(
            corners,
            "shunt_1v25",
            spec_row="P4 / DC shunt context",
            definition="pad_cell reverse shunt current at VPAD = 1.25 V (gmin=1e-15)",
            state_label="op_1v25 (1.25 V)",
            provisional_limit="<= 1e-6 A bench check (P4 <= 20e-6 A)",
            default_unit="A",
        ),
        summarize_scalar_metric(
            corners,
            "shunt_2v40",
            spec_row="P4 (pad half)",
            definition="pad_cell reverse shunt current at VPAD = 2.40 V (gmin=1e-15)",
            state_label="op_2v40 (2.40 V)",
            provisional_limit="<= 20e-6 A (provisional P4)",
            default_unit="A",
        ),
        summarize_scalar_metric(
            corners,
            "cpad_1v00",
            spec_row="P1 (pad+ESD context)",
            definition="pad_cell small-signal capacitance at 1 MHz, VPAD = 1.00 V (pre-layout schematic)",
            state_label="ac_1v00 (1.00 V)",
            provisional_limit="<= 1.39e-13 F ESD allocation (provisional P1)",
            default_unit="F",
        ),
        summarize_scalar_metric(
            corners,
            "cpad_1v25",
            spec_row="P1 (pad+ESD context)",
            definition="pad_cell small-signal capacitance at 1 MHz, VPAD = 1.25 V (pre-layout schematic)",
            state_label="ac_1v25 (1.25 V)",
            provisional_limit="<= 1.39e-13 F ESD allocation (provisional P1)",
            default_unit="F",
        ),
        summarize_scalar_metric(
            corners,
            "cpad_1v60",
            spec_row="P1 (pad+ESD context)",
            definition="pad_cell small-signal capacitance at 1 MHz, VPAD = 1.60 V (pre-layout schematic)",
            state_label="ac_1v60 (1.60 V)",
            provisional_limit="<= 1.39e-13 F ESD allocation (provisional P1)",
            default_unit="F",
        ),
        summarize_scalar_metric(
            corners,
            "fwd_clamp_1v0",
            spec_row="P2 / orientation check",
            definition="pad_cell forward clamp current at VPAD = -1.0 V",
            state_label="op_fwd (-1.0 V)",
            provisional_limit=">= 1e-3 A bench check",
            default_unit="A",
        ),
    ]

    return {
        "id": "pad_only_dc_ac_11be4ca2",
        "title": "Pad-only DC/AC shunt & capacitance probe (no 100 Ω load, no driver)",
        "domain": "DC (op) + AC (1 MHz)",
        "attachment": "pad-only",
        "load": "no 100 Ω termination (VPAD directly drives single pad_cell to VSSIO, gmin=1e-15)",
        "rate_or_mode": "15 corners (5 process × 3 temp, novdd)",
        "design_revision": f"design/pad_cell/pad_cell.spice `{pad_sha[:12]}` (job `{job_id}`)",
        "dut_path": "design/pad_cell/pad_cell.spice",
        "dut_sha256": pad_sha,
        "source_path": "sim/pad-dc/results/report.json.gz",
        "source_note": "Provides P1/P4 pad shunt and schematic junction-capacitance context only; E1, E2 and D2 are inapplicable.",
        "corners_total": report["corner_count"],
        "passed_corners": report["passed"],
        "failed_corners": report["failed"],
        "errored_corners": report["errored"],
        "inconclusive_corners": report["inconclusive"],
        "report_status": report["status"],
        "report_missing_measurements": missing_card_counts(report, expected).total(),
        "pad_grades": corner_grades(corners, expected),
        "e1_e2_d2_applicability": "Inapplicable (pad-only cell without driver or 100 Ω differential termination)",
        "metrics": metrics,
    }


def extract_nominal_cross_checks(
    latest_dc_group: dict[str, Any],
) -> list[dict[str, Any]]:
    corners = latest_dc_group["_raw_corners"]
    nominal = next(
        (
            c
            for c in corners
            if c.get("process") == NOMINAL_PROCESS
            and c.get("temperature_c") == NOMINAL_TEMP_C
            and c.get("supply_v") == {"VVCCD": NOMINAL_VCCD, "VVDDIO": NOMINAL_VDDIO}
        ),
        None,
    )
    if nominal is None:
        raise IncompatibleLoadError(
            "Nominal corner tt/27C/1.80V/3.30V missing from issue-193-regression report"
        )
    by_name = {m["name"]: m for m in nominal.get("measurements", [])}
    metrics = {m["name"]: m for m in latest_dc_group["metrics"]}
    checks = []
    for name in ("v_od_1", "v_os_1", "v_os_reg_1"):
        entry = by_name.get(name, {})
        value = measured_value(entry)
        checks.append(
            {
                "spec_row": metrics[name]["spec_row"],
                "measurement": name,
                "state": "state 1",
                "corner": nominal["corner_id"],
                "value": value,
                "unit": entry.get("unit", "V"),
                "status": entry["status"] if value is not None else "missing",
                "provisional_limit": metrics[name]["provisional_limit"],
                "source_path": latest_dc_group["source_path"],
                "dut_sha256": latest_dc_group["dut_sha256"],
            }
        )
    return checks


def summarize_names(
    corners: list[dict[str, Any]],
    names: list[str],
    *,
    spec_row: str,
    definition: str,
    provisional_limit: str,
    default_unit: str,
) -> dict[str, Any]:
    """One metric over several named readings per corner (every reading counts)."""
    values: list[tuple[float, str, str]] = []
    pass_count = fail_count = missing_count = 0
    inconclusive = 0
    unit = default_unit
    for corner in corners:
        if corner.get("status") == "inconclusive":
            inconclusive += 1
        by_name = {m["name"]: m for m in corner.get("measurements", [])}
        for name in names:
            card = by_name.get(name)
            if card is None:
                missing_count += 1
                continue
            if card.get("unit"):
                unit = card["unit"]
            val = measured_value(card)
            if val is None:
                missing_count += 1
                continue
            values.append((float(val), corner["corner_id"], name))
            if card.get("status") == "pass":
                pass_count += 1
            elif card.get("status") == "fail":
                fail_count += 1
    mn = min(values, key=lambda x: x[0]) if values else None
    mx = max(values, key=lambda x: x[0]) if values else None
    return {
        "name": ", ".join(names),
        "spec_row": spec_row,
        "definition": definition,
        "provisional_limit": provisional_limit,
        "unit": unit,
        "min_value": mn[0] if mn else None,
        "min_corner": mn[1] if mn else None,
        "min_state_or_sample": mn[2] if mn else None,
        "max_value": mx[0] if mx else None,
        "max_corner": mx[1] if mx else None,
        "max_state_or_sample": mx[2] if mx else None,
        "pass": pass_count,
        "fail": fail_count,
        "missing": missing_count,
        "inconclusive": inconclusive,
        "total": len(corners) * len(names),
        "status": "missing" if not values else ("fail" if fail_count else "pass"),
    }


def g75_conditions() -> set[tuple[str, int, float, float]]:
    grid = json.loads(json.dumps(G75_GRID))
    rails = list(zip(grid["supply_v"]["VVCCD"], grid["supply_v"]["VVDDIO"], strict=True))
    return {(p, t, vccd, vddio) for p in grid["process"] for t in grid["temperature_c"] for vccd, vddio in rails}


G75_GRID = {
    "process": ["tt", "ff", "ss", "sf", "fs"],
    "temperature_c": [-40, 27, 125],
    "supply_v": {"VVCCD": [1.62, 1.8, 1.98, 1.62, 1.98], "VVDDIO": [2.97, 3.3, 3.63, 3.63, 2.97]},
}


def first_existing(repo_root: Path, rels: tuple[str, ...]) -> str:
    for rel in rels:
        if (repo_root / rel).is_file():
            return rel
    raise FileNotFoundError(f"none of the E6/E7 reports exist: {', '.join(rels)}")


def load_bench_report(
    repo_root: Path,
    *,
    report_rels: tuple[str, ...],
    deck_rel: str,
    request_rel: str,
    deck_checks: list[tuple[dict[str, Any], dict[str, tuple[str, str, float]], dict[str, tuple[str, str, float]]]],
    group_label: str,
    expected_ac_values: dict[str, float] | None = None,
) -> tuple[dict[str, Any], str, dict[str, Any], int]:
    """Validate one E6/E7 report against its deck, request and DUT; return it with its G75 coverage.

    ``deck_checks`` holds one (alter map, resistors, capacitors) triple per
    analysis step shape: the resistors are what the deck must read under that
    step's alters.
    """
    report_rel = first_existing(repo_root, report_rels)
    report = load_json(repo_root / report_rel)
    deck_path = repo_root / deck_rel
    for alters, resistors, capacitors in deck_checks:
        validate_deck_load(
            deck_path,
            expected_resistors=resistors,
            expected_capacitors=capacitors,
            alters=alters,
            require_pad_cell=True,
            require_driver=True,
            expected_ac_values=expected_ac_values,
            group_label=group_label,
        )
    validate_report_binding(
        report,
        deck_path,
        included_digests={"design/driver/driver.spice": DRIVER_335, "design/pad_cell/pad_cell.spice": PAD_CELL},
        deck_rel=deck_rel,
        group_label=group_label,
    )
    if not report.get("corners"):
        raise IncompatibleLoadError(f"{group_label}: report contains no corners")
    covered = {
        (
            c["process"],
            c["temperature_c"],
            c["supply_v"].get("VVCCD"),
            c["supply_v"].get("VVDDIO"),
        )
        for c in report["corners"]
    }
    expected = g75_conditions()
    if not covered <= expected or len(covered) != len(report["corners"]):
        raise IncompatibleLoadError(f"{group_label}: report corners are not distinct G75 conditions")
    request = load_json(repo_root / request_rel)
    declared = requested_cards(request)
    for step in request.get("analysis_steps", []):
        declared.update(f"{step['name']}.{m['name']}" for m in step["measurements"] if not m.get("intermediate"))
    if declared != {m["name"] for m in report["measurements"]}:
        raise IncompatibleLoadError(f"{group_label}: request differs from the recorded measurement inventory")
    job_id = report["environment"].get("remote", {}).get("job_id")
    if job_id:
        # A fleet run is bound to its submit receipt, as the other groups are.
        receipt = Path(report_rel).with_name(
            "batch-receipt-short.json" if "report-short" in report_rel else "batch-receipt.json"
        )
        # The E7 run was submitted with a `--timeout-s` override, which klt
        # folds into the staged request, so the receipt's request digest is not
        # comparable with the committed file; the job and the deck are.
        submit = load_json(repo_root / receipt)
        if submit.get("job_id") != job_id or submit.get("netlist_sha256") != report["environment"]["netlist_sha256"]:
            raise IncompatibleLoadError(f"{group_label}: receipt job or deck differs from the report")
    return report, report_rel, request, len(covered)


def qualify_e6(corners: list[dict[str, Any]], figure: str) -> dict[str, Any]:
    """Count readings with a gradable solve, a numeric figure and four passing controls."""
    qualified = below_target = below_fallback = 0
    unqualified: list[str] = []
    points = ("lo", "mid", "hi")
    states = (1, 0)
    for corner in corners:
        # klt retains numeric cards when a solve-level diagnostic vetoes the
        # corner. An ordinary spec miss is still a gradable solve.
        if corner.get("status") not in ("pass", "fail"):
            unqualified.append(corner["corner_id"])
            continue
        complete = True
        cards = {m["name"]: m for m in corner.get("measurements", [])}
        for point in points:
            for state in states:
                controls = [f"{stem}_{point}_{state}" for stem in ("gctl", "dctl", "settle")]
                controls.append(f"ref_{point}")
                card = cards.get(f"{figure}_{point}_{state}")
                value = measured_value(card) if card else None
                if value is None or any(cards.get(n, {}).get("status") != "pass" for n in controls):
                    complete = False
                    continue
                qualified += 1
                below_target += value < 2000.0
                below_fallback += value < 1000.0
        if not complete:
            unqualified.append(corner["corner_id"])
    return {
        "total": len(corners) * len(points) * len(states),
        "qualified": qualified,
        "below_target": below_target,
        "below_fallback": below_fallback,
        "unqualified_corners": unqualified,
    }


def parse_zout_group(repo_root: Path) -> dict[str, Any]:
    report, report_rel, _, coverage = load_bench_report(
        repo_root,
        report_rels=ZOUT_REPORTS,
        deck_rel=f"{ZOUT_DIR}/driver_zout.spice",
        request_rel=f"{ZOUT_DIR}/request.json",
        deck_checks=[
            (
                {},
                {
                    **{
                        f"RL{st.upper()}": (f"outp{st}", f"outn{st}", 100.0)
                        for st in ("1", "0", "1c", "0c")
                    },
                    "RCTL1C": ("outp1c", "outn1c", 1e12),
                    "RCTL0C": ("outp0c", "outn0c", 1e12),
                    "RLREF": ("outpref", "outnref", 100.0),
                    "RREF": ("outpref", "outnref", 2000.0),
                },
                {},
            ),
        ],
        expected_ac_values={"RCTL1C": 2000.0, "RCTL0C": 2000.0},
        group_label="zout_335",
    )
    corners = report["corners"]
    points = ("lo", "mid", "hi")
    states = (1, 0)
    names = lambda stem: [f"{stem}_{pt}_{st}" for pt in points for st in states]  # noqa: E731
    fallback = [
        v
        for c in corners
        for m in c.get("measurements", [])
        if m["name"].startswith(("zout_", "rout_")) and (v := measured_value(m)) is not None
    ]
    metrics = [
        summarize_names(
            corners, names("rout"), spec_row="E6 (resistive part)", default_unit="ohm",
            definition="1/real(Y_drv): the resistive part of the driver's own differential output impedance, 100 Ω load removed on an admittance basis, at VCMREF 1.125/1.25/1.375 V (lo/mid/hi) in both states",
            provisional_limit=">= 2000 ohm target, >= 1000 ohm fallback (provisional)",
        ),
        summarize_names(
            corners, names("zout"), spec_row="E6 (magnitude at 1 MHz)", default_unit="ohm",
            definition="1/abs(Y_drv): magnitude of the driver's own differential output impedance at 1 MHz, same points and states; carries the output capacitance as well as the resistance",
            provisional_limit=">= 2000 ohm target, >= 1000 ohm fallback (provisional)",
        ),
        summarize_names(
            corners, names("gctl"), spec_row="E6 control (added admittance)", default_unit="1",
            definition="admittance the control instance (2 kΩ across its outputs, AC analysis only) has over the reading instance, times 2 kΩ",
            provisional_limit="1 +/- 0.01 (bench control)",
        ),
        summarize_names(
            corners, names("dctl"), spec_row="E6 control (recovered impedance)", default_unit="1",
            definition="driver impedance recovered with the 2 kΩ control in place over the E6 reading, minus 1",
            provisional_limit="0 +/- 0.05 (bench control)",
        ),
        summarize_names(
            corners, [f"ref_{pt}" for pt in points], spec_row="E6 control (reduction reference)", default_unit="1",
            definition="the reduction applied to a known 2 kΩ behind the 100 Ω load, over 2 kΩ, minus 1",
            provisional_limit="0 +/- 0.001 (bench control)",
        ),
        summarize_names(
            corners, names("settle"), spec_row="E6 control (operating point settled)", default_unit="V",
            definition="maximum of abs(ΔV_OD) + abs(ΔV_OS) from the saved AC operating point over the 20 µs transient",
            provisional_limit="<= 5 mV (bench control)",
        ),
        summarize_names(
            corners, names("vos"), spec_row="E6 (V_OS reached)", default_unit="V",
            definition="DIAGNOSTIC OBSERVER: V_OS at the AC operating point for each VCMREF point (1.125/1.25/1.375 V asked)",
            provisional_limit="ungraded observer (E2 window 1.125-1.375 V provisional)",
        ),
    ]
    return {
        "id": "zout_335",
        "title": "Output impedance, E6 (100 Ω diff + 4× pad_cell, 1 µA differential AC at 1 MHz, V_OS swept by VCMREF)",
        "domain": "AC (1 MHz) + 20 µs transient",
        "attachment": "pad-loaded",
        "load": "100 Ω differential + 4× pad_cell (shunt-only)",
        "rate_or_mode": f"static, 1 µA differential AC at 1 MHz, VCMREF 1.125/1.25/1.375 V; {coverage} of 75 G75 conditions",
        "design_revision": f"design/driver/driver.spice `{DRIVER_335[:12]}`, pad_cell `{PAD_CELL[:12]}` ({report['environment'].get('backend', {}).get('resolved', 'batch')} backend)",
        "dut_path": "design/driver/driver.spice",
        "dut_sha256": DRIVER_335,
        "source_path": report_rel,
        "source_note": f"Coverage: {coverage} of 75 G75 conditions in this report"
        + (
            "; the fleet G75 run was refused for capacity (`batch_no_capacity`, shared vCPU budget) on 2026-12-26, so this is the local nominal-condition probe."
            if coverage < 75
            else f"; fleet job `{report['environment']['remote']['job_id']}`."
        ),
        "corners_total": report["corner_count"],
        "passed_corners": report["passed"],
        "failed_corners": report["failed"],
        "errored_corners": report["errored"],
        "inconclusive_corners": report["inconclusive"],
        "report_status": report["status"],
        "report_missing_measurements": missing_card_counts(report, requested_cards(load_json(repo_root / (ZOUT_DIR + '/request.json')))).total(),
        "e1_e2_d2_applicability": "Not applicable (E6 bench: differential small-signal impedance; E1/E2/D2 are graded by sim/driver-dc)",
        "metrics": metrics,
        "coverage": coverage,
        "fallback_fail": sum(1 for v in fallback if v < 1000.0),
        "readings": len(fallback),
        "qualification": {figure: qualify_e6(corners, figure) for figure in ("rout", "zout")},
    }


E7_SHORTS_LOADED = ("pg", "ng", "pn")
E7_SHORTS_OPEN = ("po", "no")
E7_CLASSES = (("n18", "nfet_01v8"), ("p18", "pfet_01v8"), ("nhv", "nfet_g5v0d10v5"), ("phv", "pfet_g5v0d10v5"))


def parse_short_group(repo_root: Path) -> dict[str, Any]:
    report, report_rel, _, coverage = load_bench_report(
        repo_root,
        report_rels=SHORT_REPORTS,
        deck_rel=f"{ZOUT_DIR}/driver_short.spice",
        request_rel=f"{ZOUT_DIR}/request-short.json",
        deck_checks=[
            (
                {},
                {f"RL_{s}{st}".upper(): (f"outp_{s}{st}", f"outn_{s}{st}", 100.0) for s in E7_SHORTS_LOADED for st in (1, 0)},
                {},
            )
        ],
        group_label="short_335",
    )
    corners = report["corners"]
    tags = lambda shorts: [f"{s}{st}" for s in shorts for st in (1, 0)]  # noqa: E731
    limit_text = {
        "n18": "<= 1.98 V (DR-002 item 2, row E8; provisional)",
        "p18": "<= 1.98 V (DR-002 item 2, row E8; provisional)",
        "nhv": "abs(V_GS),abs(V_GD) <= 5.5 V, abs(V_DS) <= 11.0 V (PDK documentation model-validity ranges)",
        "phv": "abs(V_GS),abs(V_GD) <= 5.5 V, abs(V_DS) <= 11.0 V (PDK documentation model-validity ranges)",
        "esd": "abs(V_GS),abs(V_GD) <= 5.0 V, abs(V_DS) <= 11.0 V (PDK documentation model-validity ranges)",
    }
    metrics = [
        summarize_names(
            corners, [f"i_{t}" for t in tags(E7_SHORTS_LOADED[:2])], spec_row="E7 (current, load kept)", default_unit="A",
            definition="current through a ground short on OUTP or OUTN with the 100 Ω load kept across the pair, both data states",
            provisional_limit="<= 24 mA (provisional)",
        ),
        summarize_names(
            corners, [f"i_{t}" for t in tags(E7_SHORTS_OPEN)], spec_row="E7 (current, partner open)", default_unit="A",
            definition="current through a ground short on OUTP or OUTN with the other output open, both data states (harsher reading of 'either output shorted to ground')",
            provisional_limit="<= 24 mA (provisional)",
        ),
        summarize_names(
            corners, [f"i_{t}" for t in tags(("pn",))], spec_row="E7 (current, outputs together)", default_unit="A",
            definition="current through the short between OUTP and OUTN (V_OD = 0), 100 Ω load kept, both data states",
            provisional_limit="<= 12 mA (provisional)",
        ),
    ]
    for where, shorts in (("load kept", E7_SHORTS_LOADED), ("partner open", E7_SHORTS_OPEN)):
        for key, _ in E7_CLASSES:
            metrics.append(
                summarize_names(
                    corners,
                    [f"m_{t}_{key}_{pair}" for t in tags(shorts) for pair in ("gs", "gd", "ds")],
                    spec_row=f"E7 (stress {key}, {where})",
                    default_unit="V",
                    definition=f"largest abs(V_GS), abs(V_GD), abs(V_DS) over the {key} devices of each instance, shorts with {where}",
                    provisional_limit=limit_text[key],
                )
            )
        metrics.append(
            summarize_names(
                corners,
                [f"m_{p}_{t}_esd_{pair}" for t in tags(shorts) for p in ("p", "n") for pair in ("gs", "gd", "ds")],
                spec_row=f"E7 (stress esd_nfet_g5v0d10v5, {where})",
                default_unit="V",
                definition=f"largest abs(V_GS), abs(V_GD), abs(V_DS) over each pad cell's esd_nfet_g5v0d10v5, shorts with {where}",
                provisional_limit=limit_text["esd"],
            )
        )
    return {
        "id": "short_335",
        "title": "Short-circuit current and device stress, E7 (five shorts × two states, pad cells attached)",
        "domain": "DC (op)",
        "attachment": "pad-loaded",
        "load": "100 Ω differential + 4× pad_cell per loaded instance; none for the partner-open instances",
        "rate_or_mode": f"static op, 10 instances: OUTP/OUTN to ground with load kept, outputs together, OUTP/OUTN to ground with partner open; {coverage} of 75 G75 conditions",
        "design_revision": f"design/driver/driver.spice `{DRIVER_335[:12]}`, pad_cell `{PAD_CELL[:12]}` ({report['environment'].get('backend', {}).get('resolved', 'batch')} backend)",
        "dut_path": "design/driver/driver.spice",
        "dut_sha256": DRIVER_335,
        "source_path": report_rel,
        "source_note": f"Coverage: {coverage} of 75 G75 conditions in this report"
        + (
            "; the fleet G75 run was refused for capacity (`batch_no_capacity`, shared vCPU budget) on 2026-12-26, so this is the local nominal-condition probe."
            if coverage < 75
            else f"; fleet job `{report['environment']['remote']['job_id']}`."
        )
        + f" {len(report['corners']) and sum(1 for c in report['corners'] if any(d['code'] == 'dc_homotopy_recovery' for d in c.get('diagnostics', [])))} of {coverage} corners recovered their operating point through dynamic gmin stepping (`dc_homotopy_recovery`); every card produced a value.",
        "corners_total": report["corner_count"],
        "passed_corners": report["passed"],
        "failed_corners": report["failed"],
        "errored_corners": report["errored"],
        "inconclusive_corners": report["inconclusive"],
        "report_status": report["status"],
        "report_missing_measurements": missing_card_counts(report, requested_cards(load_json(repo_root / (ZOUT_DIR + '/request-short.json')))).total(),
        "e1_e2_d2_applicability": "Not applicable (E7 bench: short-circuit operating points; E1/E2/D2 are graded by sim/driver-dc)",
        "metrics": metrics,
        "coverage": coverage,
    }


def collect_coverage(repo_root: Path) -> dict[str, Any]:
    spec_path = repo_root / "spec/target-spec.md"
    if not spec_path.is_file():
        raise FileNotFoundError(f"Required spec file not found: {spec_path}")
    spec_text = spec_path.read_text(encoding="utf-8")
    rows = [
        [cell.strip() for cell in line.strip().strip("|").split("|")]
        for line in spec_text.splitlines()
        if line.lstrip().startswith("|")
    ]
    for row_id, expected_sha in REVIEWED_SPEC_ROWS.items():
        matches = ["|".join(cells) for cells in rows if cells[0] == row_id]
        if (
            len(matches) != 1
            or hashlib.sha256(matches[0].encode()).hexdigest() != expected_sha
        ):
            raise SpecBaselineError(
                f"spec/target-spec.md row {row_id} differs from the reviewed baseline at 594f898; "
                "reconcile the historical grades before regenerating coverage"
            )
    spec_status = (
        "PROPOSED — not ratified"
        if "PROPOSED — not ratified" in spec_text
        else "unknown"
    )

    head_digests = {
        "design/driver/driver.spice": sha256_file(
            repo_root / "design/driver/driver.spice"
        ),
        "design/lvds_tx_analog.spice": sha256_file(
            repo_root / "design/lvds_tx_analog.spice"
        ),
        "design/pad_cell/pad_cell.spice": sha256_file(
            repo_root / "design/pad_cell/pad_cell.spice"
        ),
    }

    dc_core = parse_core_only_dc_from_record(repo_root)
    dc_pad_116 = parse_pad_loaded_dc_report(
        repo_root,
        group_id="dc_pad_loaded_100ohm_5f008c90",
        dut_sha=DRIVER_116,
        title="Pad-loaded DC (100 Ω diff, #116 pre-XMQT/XMPW baseline)",
        report_rel="sim/driver-dc/results/report.json.gz",
        revision_note=(
            "Overwrote the original core-only `report.json.gz` in #116 (`811507e`). "
            "`sim/driver-dc/results/issue-167-regression/report.json.gz` (`klt-sim-9907ae717d56`) "
            "covers the same netlist closure (`5f008c909faf` + `11be4ca2e27e`) with matching extrema."
        ),
    )
    dc_pad_178 = parse_pad_loaded_dc_report(
        repo_root,
        group_id="dc_pad_loaded_100ohm_7f862a88",
        dut_sha=DRIVER_178,
        title="Pad-loaded DC (100 Ω diff, #178 XMQT/XMPW pre-rewiring)",
        report_rel="sim/driver-dc/results/issue-178-regression/report.json",
        revision_note="PR #187 intermediate netlist (`XMQT`/`XMPW` added, `XMPS` bulk still tied to `VDDIO`).",
    )
    dc_pad_193 = parse_pad_loaded_dc_report(
        repo_root,
        group_id="dc_pad_loaded_100ohm_a8972a3e",
        dut_sha=DRIVER_193,
        title="Pad-loaded DC (100 Ω diff, #193 latest committed DC run)",
        report_rel="sim/driver-dc/results/issue-193-regression/report.json",
        revision_note="Latest committed DC G75 run (`XMPS` bulk wired to floating well `XMPW`, PR #187); still predates #202 diffusion annotation scaling (`74661ac9a742`).",
    )

    tran_1g_r2 = parse_transient_group(
        repo_root,
        group_id="tran_1g_100ohm_1pf_b90b61fd",
        dut_sha=ANALOG_R2,
        stimulus_sha=STIM_1G_360,
        title="Pad-loaded Transient 1 Gb/s (100 Ω diff + 1.0 pF/pad, r2 pre-isolation)",
        deck_rel="sim/driver-tran/driver_tran_1g.spice",
        request_rel="sim/driver-tran/results/r2/fleet-attempt/request-1g.json",
        report_rel="sim/driver-tran/results/r2/fleet-attempt/report-1g.json.gz",
        step_name="seq",
        expected_cap_pf=1.0,
        rate_label="1 Gb/s PRBS-7, UI=1.0 ns, 360 ps phase, G75",
        revision_label="commit `e27999f`, pre-isolation, pre-#166",
    )
    tran_400m_r2 = parse_transient_group(
        repo_root,
        group_id="tran_400m_100ohm_1pf_b90b61fd",
        dut_sha=ANALOG_R2,
        stimulus_sha=STIM_400M,
        title="Pad-loaded Transient 400 Mb/s (100 Ω diff + 1.0 pF/pad, r2 pre-isolation)",
        deck_rel="sim/driver-tran/driver_tran_400m.spice",
        request_rel="sim/driver-tran/results/r2/fleet-attempt/request-400m.json",
        report_rel="sim/driver-tran/results/r2/fleet-attempt/report-400m.json.gz",
        step_name="seq",
        expected_cap_pf=1.0,
        rate_label="400 Mb/s PRBS-7, UI=2.5 ns, 360 ps phase, G75",
        revision_label="commit `e27999f`, pre-isolation, pre-#166",
    )
    tran_ctrl_ref = parse_transient_group(
        repo_root,
        group_id="tran_400m_control_ref_100ohm_2pf_b90b61fd",
        dut_sha=ANALOG_R2,
        stimulus_sha=STIM_400M,
        title="Pad-loaded Transient 400 Mb/s Control Reference (100 Ω diff + 2.0 pF/pad)",
        deck_rel="sim/driver-tran/driver_tran_400m.spice",
        request_rel="sim/driver-tran/results/r2/fleet-attempt/request-control.json",
        report_rel="sim/driver-tran/results/r2/fleet-attempt/report-control.json.gz",
        step_name="ref",
        expected_cap_pf=2.0,
        rate_label="400 Mb/s PRBS-7, nominal TT/27C/1.80V/3.30V only (control reference)",
        revision_label="commit `e27999f`, pre-isolation, pre-#166",
    )
    tran_ctrl_ctl = parse_transient_group(
        repo_root,
        group_id="tran_400m_control_ctl_100ohm_22pf_b90b61fd",
        dut_sha=ANALOG_R2,
        stimulus_sha=STIM_400M,
        title="Pad-loaded Transient 400 Mb/s Negative Control (100 Ω diff + 22.0 pF/pad)",
        deck_rel="sim/driver-tran/driver_tran_400m.spice",
        request_rel="sim/driver-tran/results/r2/fleet-attempt/request-control.json",
        report_rel="sim/driver-tran/results/r2/fleet-attempt/report-control.json.gz",
        step_name="ctl",
        expected_cap_pf=22.0,
        rate_label="400 Mb/s PRBS-7, nominal TT/27C/1.80V/3.30V only (22 pF slow-edge control)",
        revision_label="commit `e27999f`, pre-isolation, pre-#166",
    )
    tran_1g_r3_360 = parse_transient_group(
        repo_root,
        group_id="tran_1g_100ohm_1pf_1885eec5_360ps",
        dut_sha=ANALOG_R3,
        stimulus_sha=STIM_1G_360,
        title="Pad-loaded Transient 1 Gb/s (100 Ω diff + 1.0 pF/pad, r3 isolation 360 ps)",
        deck_rel="sim/driver-tran/driver_tran_1g.spice",
        request_rel="sim/driver-tran/results/r2/fleet-attempt/request-1g.json",
        report_rel="sim/driver-tran/results/r3-isolation/report-1g.json.gz",
        step_name="seq",
        expected_cap_pf=1.0,
        rate_label="1 Gb/s PRBS-7, UI=1.0 ns, fixed 360 ps phase, G75",
        revision_label="commit `45ebd2d`, DR-010 isolation gates, pre-#166",
        external_paths=True,
    )
    tran_1g_r3_409 = parse_transient_group(
        repo_root,
        group_id="tran_1g_100ohm_1pf_1885eec5_409ps",
        dut_sha=ANALOG_R3,
        stimulus_sha=STIM_1G_409,
        title="Pad-loaded Transient 1 Gb/s (100 Ω diff + 1.0 pF/pad, r3 isolation 409 ps)",
        deck_rel="sim/driver-tran/results/r3-isolation/rephase-409ps/driver_tran_1g.spice",
        request_rel="sim/driver-tran/results/r3-isolation/rephase-409ps/request-1g.json",
        report_rel="sim/driver-tran/results/r3-isolation/rephase-409ps/report-1g.json.gz",
        step_name="seq",
        expected_cap_pf=1.0,
        rate_label="1 Gb/s PRBS-7, UI=1.0 ns, re-centred 409 ps phase, G75",
        revision_label="commit `45ebd2d`, DR-010 isolation gates, pre-#166",
        external_paths=True,
    )
    pad_only = parse_pad_only_probe(repo_root)
    zout = parse_zout_group(repo_root)
    short = parse_short_group(repo_root)

    cross_checks = extract_nominal_cross_checks(dc_pad_193)

    groups = [
        dc_core,
        dc_pad_116,
        dc_pad_178,
        dc_pad_193,
        tran_1g_r2,
        tran_400m_r2,
        tran_ctrl_ref,
        tran_ctrl_ctl,
        tran_1g_r3_360,
        tran_1g_r3_409,
        pad_only,
        zout,
        short,
    ]
    for g in groups:
        g.pop("_raw_corners", None)
        head_sha = head_digests[g["dut_path"]]
        g["matches_working_tree_head"] = g["dut_sha256"] == head_sha
        if g["id"] in ("zout_335", "short_335") and not g["matches_working_tree_head"]:
            g["matches_working_tree_head"] = (
                normalized_netlist_sha256((repo_root / g["dut_path"]).read_text(encoding="utf-8"))
                == DRIVER_335_NORMALIZED
            )
        g["working_tree_head_sha256"] = head_sha

    return {
        "spec_status": spec_status,
        "head_digests": head_digests,
        "cross_checks": cross_checks,
        "groups": groups,
    }


def format_source_md(group: dict[str, Any]) -> str:
    base = f"`{group['source_path']}`"
    step = group.get("source_step")
    if step:
        return f"{base} (step `{step}`)"
    return base


def format_extremum(
    val: float | None,
    unit: str,
    corner: str | None,
    state_or_sample: str | None,
    status: str = "",
) -> str:
    if status == "inapplicable":
        return "inapplicable"
    if val is None or corner is None:
        return "missing"
    if state_or_sample:
        return f"{format_num(val)} {unit} @ `{corner}` ({state_or_sample})"
    return f"{format_num(val)} {unit} @ `{corner}`"


def format_counts(metric: dict[str, Any]) -> str:
    status = metric["status"]
    if status == "inapplicable":
        return "inapplicable"
    if status == "missing":
        return f"0 pass / 0 fail / {metric['missing']} missing"
    if status == "observer":
        return f"ungraded ({metric['observed']}/{metric['total']} observed, {metric['missing']} missing)"
    base = (
        f"{metric['pass']} pass / {metric['fail']} fail / {metric['missing']} missing"
    )
    if metric.get("inconclusive"):
        base += f" / {metric['inconclusive']} inconclusive"
    return base


def render_markdown(data: dict[str, Any]) -> str:
    groups = data["groups"]
    groups_by_id = {g["id"]: g for g in groups}

    latest_dc = groups_by_id["dc_pad_loaded_100ohm_a8972a3e"]
    dc_m = {m["name"]: m for m in latest_dc["metrics"]}
    g_t1g_r2 = groups_by_id["tran_1g_100ohm_1pf_b90b61fd"]
    g_t400_r2 = groups_by_id["tran_400m_100ohm_1pf_b90b61fd"]
    g_t1g_r3_360 = groups_by_id["tran_1g_100ohm_1pf_1885eec5_360ps"]
    g_t1g_r3_409 = groups_by_id["tran_1g_100ohm_1pf_1885eec5_409ps"]
    t1g_r2 = {m["name"]: m for m in g_t1g_r2["metrics"]}
    t400_r2 = {m["name"]: m for m in g_t400_r2["metrics"]}
    t1g_r3_360 = {m["name"]: m for m in g_t1g_r3_360["metrics"]}
    t1g_r3_409 = {m["name"]: m for m in g_t1g_r3_409["metrics"]}

    zout = groups_by_id["zout_335"]
    short = groups_by_id["short_335"]
    zm = {m["spec_row"]: m for m in zout["metrics"]}
    sm = {m["spec_row"]: m for m in short["metrics"]}
    driver_groups = [g for g in groups if g["attachment"] != "pad-only"]
    matching_drivers = sum(g["matches_working_tree_head"] for g in driver_groups)
    dc_grades = latest_dc["dc_grades"]
    pad = groups_by_id["pad_only_dc_ac_11be4ca2"]

    def tally(counts: dict, verdict: str = "fail") -> str:
        return f"{counts[verdict]} / {counts['total']}"

    def revision_row(group: dict, run: str) -> str:
        current = (
            "**Yes**" if group["matches_working_tree_head"] else "**No (historical)**"
        )
        return (
            f"| `{group['dut_path']}` | `{group['dut_sha256'][:12]}` ({run}) | "
            f"{current} |"
        )

    def qualified_text(figure: str) -> str:
        q = zout["qualification"][figure]
        text = (
            f"`{figure}` `{q['qualified']} / {q['total']}` readings qualified, of which "
            f"`{q['below_target']}` below 2 kΩ and `{q['below_fallback']}` below 1 kΩ"
        )
        if q["unqualified_corners"]:
            text += "; unqualified at " + ", ".join(f"`{c}`" for c in q["unqualified_corners"])
        return text

    e6_qualified = f"{qualified_text('rout')}; {qualified_text('zout')}"
    e6_closure = (
        "E6 is not closed: unqualified readings remain."
        if any(q["unqualified_corners"] for q in zout["qualification"].values())
        else "Every reading is qualified."
    )
    cov6 = f"{zout['coverage']} of 75 conditions, `{zout['source_path']}`"
    e6_status = (
        f"resistive part `1/Re(Y)` passes `{tally(zm['E6 (resistive part)'], 'pass')}` readings and the 1 MHz magnitude `{tally(zm['E6 (magnitude at 1 MHz)'], 'pass')}` "
        f"against 2 kΩ ({zout['readings']} readings, {zout['fallback_fail']} below the 1 kΩ fallback); {e6_qualified}. {e6_closure} {cov6}"
    )
    cov7 = f"{short['coverage']} of 75 conditions, `{short['source_path']}`"
    e7_status = (
        f"load kept: ground-short current `{tally(sm['E7 (current, load kept)'], 'pass')}` pass, together `{tally(sm['E7 (current, outputs together)'], 'pass')}`; "
        f"partner open: ground-short current `{tally(sm['E7 (current, partner open)'], 'pass')}` pass. "
        f"Stress, load kept: thin-oxide `{tally(sm['E7 (stress n18, load kept)'], 'pass')}` / `{tally(sm['E7 (stress p18, load kept)'], 'pass')}` pass; "
        f"partner open: thin-oxide `{tally(sm['E7 (stress n18, partner open)'], 'pass')}` / `{tally(sm['E7 (stress p18, partner open)'], 'pass')}` pass; {cov7}"
    )

    lines: list[str] = [
        "# Driver differential swing (E1) and common-mode (E2, D2) coverage by load",
        "",
        "> **Generated file — do not edit by hand.** Regenerate from a clean checkout with:",
        "> ```bash",
        "> python3 sim/driver-characterization/summarize_coverage.py",
        "> ```",
        "> Verify byte-identical reproducibility and load-validation regressions with:",
        "> ```bash",
        "> python3 sim/driver-characterization/summarize_coverage.py --check",
        "> python3 -m unittest discover -s sim/driver-characterization",
        "> ```",
        "",
        "**Simulated, not measured.** Every figure below is extracted mechanically from committed ngspice reports, SPICE decks, requests, and records in this repository. All threshold comparisons are **provisional** against `spec/target-spec.md`, whose status is **`"
        + data["spec_status"]
        + "`**. This table establishes a reproducible baseline across loads and revisions for T1 item 8 planning and #166 driver sizing; it closes no spec row and makes no T1 item 8 signoff or manifest citation claim.",
        "",
        "## Provisional target-spec rows joined here",
        "",
        "| Spec row | Parameter | Provisional target (`spec/target-spec.md`) | Verification & grid | Status in this baseline |",
        "|---|---|---|---|---|",
        f"| **E1** | Differential output voltage `V_OD` (into 100 Ω diff) | `0.247–0.454 V` (nominal `0.350 V`, follows TIA/EIA-644; **provisional**) | Simulated DC/transient at the pad, G75 + local-mismatch MC (statistical) | DC fails `{tally(dc_grades['E1'])}` corners (latest pad-loaded DC, {dc_grades['E1']['missing']} missing); transient static `V_OD` missing; MC missing |",
        f"| **E2** | Output common mode `V_OS` (into 100 Ω diff) | `1.125–1.375 V` window; `1.175–1.325 V` regulation target (follows TIA/EIA-644; **provisional**) | Simulated DC/transient at the pad, G75 + local-mismatch MC (statistical) | DC fails `{tally(dc_grades['E2'])}` corners ({dc_grades['E2']['missing']} missing); transient static `V_OS` missing; MC missing |",
        f"| **D2** | Common-mode feedback (CMFB) | `V_OS` within `1.175–1.325 V` at 1 Gb/s or `1.125–1.375 V` at 400 Mb/s, with loop phase margin `≥ 45°` at both rates (**provisional**) | Simulated AC loop gain + transient + offset under G75 + MC (statistical) | DC regulation band fails `{tally(dc_grades['D2'])}` corners ({dc_grades['D2']['missing']} missing). AC loop gain & phase margin missing. MC missing |",
        f"| **E6** | Small-signal differential output impedance, at the V_OS window | `≥ 2 kΩ` (load error ≤ 5 %); fallback `≥ 1 kΩ` (**provisional**) | Simulated AC, G75 (deterministic) | {e6_status} |",
        f"| **E7** | Output short-circuit current, no device over its rating | either output to ground `abs(I) ≤ 24 mA`; outputs together `abs(I) ≤ 12 mA`; thin-oxide terminal pairs `≤ 1.98 V`, `*_g5v0d10v5` within the PDK documentation's ranges (**provisional**) | Simulated DC, both shorts, G75 (deterministic) | {e7_status} |",
        f"| *Context: E4 dynamic / E9 / P1 / P4* | Dynamic `V_OS(PP)`, PRBS-7 eye height `m_eye_h_v`, pad shunt/capacitance | `V_OS(PP) ≤ 0.150 V`; `E9 ≥ 0.150 V` (1 Gb/s) / `0.120 V` (400 Mb/s); `P1 ≤ 2.0 pF`; `P4 ≤ ±20 µA` (**provisional**) | Distinct measurement definitions from static E1/E2; kept separate below | `V_OS(PP)` fails `{tally(t1g_r2['seq.m_vos_pp'])}` (r2, 1 Gb/s); `E9` height fails `{tally(t1g_r2['seq.m_eye_h_v'])}` (r2, 1 Gb/s) / `{tally(t1g_r3_360['seq.m_eye_h_v'])}` (r3, 1 Gb/s at 360 ps); `pad-dc` passes `{tally(pad['pad_grades'], 'pass')}` (E1/E2/D2 inapplicable) |",
        "",
        "DC grades span both data states. A corner fails if either state fails and passes only when both pass.",
        "",
        "## Working-tree design revisions vs recorded artifacts",
        "",
        "| Design netlist | Recorded DUT SHA-256 prefix | Current? |",
        "|---|---|---|",
        revision_row(latest_dc, "#193 DC"),
        revision_row(g_t1g_r3_409, "r3 transient"),
        revision_row(g_t1g_r2, "r2 transient"),
        revision_row(pad, "pad-only"),
        "",
        "## Nominal pad-loaded DC cross-check (`tt`, 27 °C, VCCD 1.80 V, VDDIO 3.30 V)",
        "",
        "Cross-checked directly against the raw pad-loaded DC report `sim/driver-dc/results/issue-193-regression/report.json` (`driver.spice` `a8972a3e2c18`, `pad_cell.spice` `11be4ca2e27e`, 100 Ω differential):",
        "",
        "| Spec row | Measurement | State | Corner | Raw report value | Provisional limit | Graded status | Source report path |",
        "|---|---|---|---|---|---|---|---|",
    ]

    for chk in data["cross_checks"]:
        reading = (
            "missing"
            if chk["value"] is None
            else f"{format_num(chk['value'])} {chk['unit']}"
        )
        lines.append(
            f"| {chk['spec_row']} | `{chk['measurement']}` | {chk['state']} | `{chk['corner']}` | "
            f"**{reading}** | {chk['provisional_limit']} | `{chk['status']}` | `{chk['source_path']}` |"
        )

    lines.extend(
        [
            "",
            "## Comparable-group overview (separated by attachment, termination, rate, phase, and revision)",
            "",
            "| Group | Domain | Attachment | Load | Rate / mode | Design revision | Report status & missing count | Source path |",
            "|---|---|---|---|---|---|---|---|",
        ]
    )

    for g in groups:
        status_str = (
            f"`{g['report_status']}` ({g['passed_corners']}P / {g['failed_corners']}F / "
            f"{g['errored_corners']}E / {g['inconclusive_corners']}I; "
            f"{g['report_missing_measurements']} missing meas)"
        )
        lines.append(
            f"| {g['title']} | {g['domain']} | {g['attachment']} | {g['load']} | "
            f"{g['rate_or_mode']} | {g['design_revision']} | {status_str} | {format_source_md(g)} |"
        )

    lines.extend(
        [
            "",
            "## Extrema and pass/fail/missing breakdown by comparable group",
            "",
        ]
    )

    for g in groups:
        rev_flag = "matches HEAD" if g["matches_working_tree_head"] else "historical"
        lines.extend(
            [
                f"### {g['title']}",
                "",
                f"- **Attachment / Load**: `{g['attachment']}` — {g['load']}",
                f"- **Rate / Mode**: {g['rate_or_mode']}",
                f"- **Design revision**: {g['design_revision']} ({rev_flag})",
                f"- **Source**: {format_source_md(g)}",
                f"- **E1/E2/D2 applicability**: {g['e1_e2_d2_applicability']}",
                f"- **Record note**: {g['source_note']}",
                "",
                "| Spec row | Quantity | Definition | Provisional limit | Minimum (value, unit, corner, state/sample) | Maximum (value, unit, corner, state/sample) | Pass / Fail / Missing |",
                "|---|---|---|---|---|---|---|",
            ]
        )
        for m in g["metrics"]:
            lines.append(
                f"| {m['spec_row']} | `{m['name']}` | {m['definition']} | {m['provisional_limit']} | "
                f"{format_extremum(m['min_value'], m['unit'], m['min_corner'], m['min_state_or_sample'], m['status'])} | "
                f"{format_extremum(m['max_value'], m['unit'], m['max_corner'], m['max_state_or_sample'], m['status'])} | "
                f"{format_counts(m)} |"
            )
        lines.append("")

    lines.extend(
        [
            "## Conditions controlling swing and common-mode extrema",
            "",
            "The [DC bench record](../driver-dc/RECORD.md) attributes low swing at low VDDIO to tail-current headroom. It traces the high common mode at low VCCD and high temperature to limited NMOS sink gate drive.",
            "",
        ]
    )
    for quantity, metric in (
        ("DC differential swing (E1)", "v_od"),
        ("DC common mode (E2)", "v_os"),
        ("DC common mode (D2 regulation check)", "v_os_reg"),
    ):
        for bound, label in (("min", "Minimum"), ("max", "Maximum")):
            states = []
            for state in (1, 0):
                m = dc_m[f"{metric}_{state}"]
                states.append(
                    format_extremum(
                        m[f"{bound}_value"],
                        m["unit"],
                        m[f"{bound}_corner"],
                        f"state {state}",
                    )
                )
            lines.append(f"- **{label} {quantity}, #193** — " + ", ".join(states) + ".")
    for label, metrics in (
        ("r2 1 Gb/s", t1g_r2),
        ("r2 400 Mb/s", t400_r2),
        ("r3 1 Gb/s at 360 ps", t1g_r3_360),
        ("r3 1 Gb/s at 409 ps", t1g_r3_409),
    ):
        eye, ripple = metrics["seq.m_eye_h_v"], metrics["seq.m_vos_pp"]
        lines.append(
            f"- **{label}** — minimum E9 eye height {format_extremum(eye['min_value'], eye['unit'], eye['min_corner'], None)}. "
            f"Maximum E4 common-mode excursion {format_extremum(ripple['max_value'], ripple['unit'], ripple['max_corner'], None)}."
        )

    lines.extend(
        [
            "",
            "## Remaining gaps before supporting T1 item 8",
            "",
            (
                f"1. **Historical design-revision coverage** — Of the {len(driver_groups)} driver groups, {matching_drivers} match their working-tree DUT. "
                "See the revision comparison and per-group digests above. The original core-only run survives in the printed DC record."
            ),
            "2. **Missing pad-level and steady-state measurements**:",
            f"   - Transient reports (`sim/driver-tran/`) do not measure static/mean `V_OS` (E2/D2) or direct steady-state `V_OD` (E1); they report eye height (`m_eye_h_v`), 9-bit fixed-phase signed differential samples (`m_bit*`), and peak-to-peak `V_OS(PP)` (`m_vos_pp`), plus {g_t1g_r2['report_missing_measurements']:,} (1 Gb/s r2), {g_t400_r2['report_missing_measurements']:,} (400 Mb/s r2), and {g_t1g_r3_360['report_missing_measurements']:,} (1 Gb/s r3) missing requested measurement cards across the corresponding grids.",
            "   - Pre-emphasis settings (D3: 0–2 dB, ≥ 4 settings) are unexercised (`EM0 = EM1 = 0 V` in all committed runs); `spec/target-spec.md` requires E1 and E2 to hold across every D3 setting.",
            "   - All driver and pad results are pre-layout schematic simulations; post-layout extracted pad-level characterization (P1 extracted capacitance and post-layout E1/E2/E5/E9) and full-lane W1 power with serializer activity are missing.",
            "   - Poly sense resistors (`XRS1`/`XRS2`) remain at typical corner across G75 because all five `sky130.lib.spice` process sections include `res_typical__cap_typical.spice`.",
            "3. **Missing applicable Monte Carlo coverage**: `spec/target-spec.md` marks E1, E2, E3, E4, D2, and D3 as *statistical* rows requiring local-mismatch Monte Carlo (`N ≥ 200` proposed) at `tt`/27 °C/1.80 V/3.30 V, `ss`/125 °C/1.62 V/2.97 V, and `ff`/−40 °C/1.98 V/3.63 V. Zero local-mismatch Monte Carlo runs are committed.",
            f"4. **Missing D2 CMFB loop-gain and phase-margin evidence**: Row D2 requires simulated AC open-loop gain and phase margin `≥ 45°` across G75 + MC in addition to transient settling and offset. Only the DC regulation-band check (`v_os_reg_0/1` within `1.175–1.325 V`, {tally(dc_grades['D2'], 'pass')} pass, {tally(dc_grades['D2'])} fail, {dc_grades['D2']['missing']} missing) is committed; no AC loop-stability simulation exists.",
            f"5. **Unresolved misses and unratified provisional specification**: Even deterministically at schematic level, E1 misses `{tally(dc_grades['E1'])}`, E2 misses `{tally(dc_grades['E2'])}`, D2 misses `{tally(dc_grades['D2'])}`, E4 dynamic `V_OS(PP)` misses `{tally(t1g_r2['seq.m_vos_pp'])}` (r2, 1 Gb/s), and E9 eye height misses `{tally(t1g_r2['seq.m_eye_h_v'])}` (r2, 1 Gb/s) or `{tally(t1g_r3_360['seq.m_eye_h_v'])}` (r3, 1 Gb/s at 360 ps). Meanwhile `spec/target-spec.md` remains **`{data['spec_status']}`**, so every comparison above is provisional and cannot earn T1 item 8 signoff or a manifest citation.",
            f"6. **E6 and E7 coverage** (`sim/driver-zout-short/`, issues #335 and #372): both rows are graded from `{zout['source_path']}` and `{short['source_path']}`, which cover {zout['coverage']} and {short['coverage']} of the 75 G75 conditions respectively. "
            + (
                "The E6 fleet run was refused for capacity (`batch_no_capacity`, shared vCPU budget) when this record was generated, so E6 is graded at the committed condition only and the remaining conditions are missing evidence, not passes. "
                if zout["coverage"] < 75 else ""
            )
            + (
                "The E7 fleet run was refused for capacity when this record was generated, so E7 is graded at the committed condition only. "
                if short["coverage"] < 75 else ""
            )
            + (
                f"E7 misses with the 100 Ω load kept: ground-short current `{tally(sm['E7 (current, load kept)'])}`, together `{tally(sm['E7 (current, outputs together)'])}`, thin-oxide stress n18 `{tally(sm['E7 (stress n18, load kept)'])}` / p18 `{tally(sm['E7 (stress p18, load kept)'])}`; with the partner output open: current `{tally(sm['E7 (current, partner open)'])}`, thin-oxide stress n18 `{tally(sm['E7 (stress n18, partner open)'])}` / p18 `{tally(sm['E7 (stress p18, partner open)'])}` (the unloaded pad rises to the current source's rail, the row E8 limitation reached by another route). "
            )
            + f"E6 resistive-part misses `{tally(zm['E6 (resistive part)'])}`, 1 MHz magnitude misses `{tally(zm['E6 (magnitude at 1 MHz)'])}` against the 2 kΩ target. A numeric reading is qualified when the corner solve is gradable and its `gctl`, `dctl`, `ref` and `settle` controls all pass (issue #372): {e6_qualified}. {e6_closure} Both benches are pre-layout schematic simulations.",
            "",
        ]
    )
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--repo-root",
        type=Path,
        default=Path(__file__).resolve().parents[2],
        help="Repository root directory (default: inferred from script path).",
    )
    parser.add_argument(
        "--out",
        type=Path,
        default=None,
        help="Output Markdown path (default: <repo-root>/sim/driver-characterization/RECORD.md).",
    )
    parser.add_argument(
        "--check",
        action="store_true",
        help="Exit non-zero if the committed RECORD.md differs from regenerated output.",
    )
    args = parser.parse_args(argv)
    repo_root = args.repo_root.resolve()
    out_path = (
        args.out.resolve()
        if args.out
        else (repo_root / "sim/driver-characterization/RECORD.md")
    )

    try:
        data = collect_coverage(repo_root)
    except (FileNotFoundError, IncompatibleLoadError, SpecBaselineError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1

    rendered = render_markdown(data)
    if args.check:
        if not out_path.is_file():
            print(
                f"error: {out_path} does not exist; regenerate with summarize_coverage.py",
                file=sys.stderr,
            )
            return 1
        current = out_path.read_text(encoding="utf-8")
        if current != rendered:
            print(
                f"error: {out_path} is out of date; regenerate with: "
                f"python3 sim/driver-characterization/summarize_coverage.py",
                file=sys.stderr,
            )
            return 1
        return 0

    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(rendered, encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
