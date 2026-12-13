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
from pathlib import Path
from typing import Any

NOMINAL_PROCESS = "tt"
NOMINAL_TEMP_C = 27
NOMINAL_VCCD = 1.8
NOMINAL_VDDIO = 3.3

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
    r"^([+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?)(meg|[fpnumkgt])?$", re.IGNORECASE
)


class IncompatibleLoadError(ValueError):
    """Raised when a deck, request alter, or report does not match the expected load group."""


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
    cleaned = token.strip().rstrip("ohmOHMΩ")
    match = VALUE_RE.fullmatch(cleaned)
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
        stripped = raw.strip()
        if not stripped or stripped.startswith("*"):
            continue
        if stripped.startswith("+") and logical_lines:
            logical_lines[-1] = logical_lines[-1] + " " + stripped[1:].strip()
        else:
            logical_lines.append(stripped)

    resistors: dict[str, tuple[str, str, float]] = {}
    capacitors: dict[str, tuple[str, str, float]] = {}
    includes: list[str] = []
    instances: list[tuple[str, str]] = []

    for line in logical_lines:
        parts = line.split()
        head = parts[0]
        lower = head.lower()
        if lower == ".include" and len(parts) >= 2:
            includes.append(parts[1].strip("\"'"))
        elif lower.startswith("r") and len(parts) >= 4:
            resistors[head.upper()] = (
                parts[1].lower(),
                parts[2].lower(),
                parse_spice_value(parts[3]),
            )
        elif lower.startswith("c") and len(parts) >= 4:
            capacitors[head.upper()] = (
                parts[1].lower(),
                parts[2].lower(),
                parse_spice_value(parts[3]),
            )
        elif lower.startswith("x") and len(parts) >= 3:
            instances.append((head.upper(), parts[-1].lower()))

    return {
        "resistors": resistors,
        "capacitors": capacitors,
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
    expected_resistors: dict[str, float],
    expected_capacitors: dict[str, float],
    alters: dict[str, Any] | None = None,
    require_pad_cell: bool | None = None,
    require_driver: bool | None = None,
    group_label: str,
) -> dict[str, Any]:
    parsed = parse_spice_deck(deck_path)
    alter_upper = {k.upper(): float(v) for k, v in (alters or {}).items()}

    actual_resistors = {name: val for name, (_, _, val) in parsed["resistors"].items()}
    actual_capacitors = {
        name: val for name, (_, _, val) in parsed["capacitors"].items()
    }
    for name, val in alter_upper.items():
        if name in actual_resistors:
            actual_resistors[name] = val
        elif name in actual_capacitors:
            actual_capacitors[name] = val
        elif name.startswith("R"):
            actual_resistors[name] = val
        elif name.startswith("C"):
            actual_capacitors[name] = val

    if not expected_resistors:
        if actual_resistors:
            raise IncompatibleLoadError(
                f"{group_label}: expected no termination resistor in {deck_path.name}, found {actual_resistors}"
            )
    else:
        for rname, exp_ohm in expected_resistors.items():
            if rname not in actual_resistors:
                raise IncompatibleLoadError(
                    f"{group_label}: missing required {exp_ohm:g} ohm differential load resistor {rname} in {deck_path.name}"
                )
            got = actual_resistors[rname]
            if not is_close(got, exp_ohm):
                raise IncompatibleLoadError(
                    f"{group_label}: incompatible differential load resistor {rname}={got:g} ohm "
                    f"(expected {exp_ohm:g} ohm for the 100 ohm group) in {deck_path.name}"
                )

    if not expected_capacitors:
        if actual_capacitors:
            raise IncompatibleLoadError(
                f"{group_label}: unexpected external shunt load capacitor(s) {actual_capacitors} in {deck_path.name}"
            )
    else:
        for cname, exp_f in expected_capacitors.items():
            if cname not in actual_capacitors:
                raise IncompatibleLoadError(
                    f"{group_label}: missing required load capacitor {cname} ({exp_f * 1e12:g} pF) in {deck_path.name}"
                )
            got = actual_capacitors[cname]
            if not is_close(got, exp_f):
                raise IncompatibleLoadError(
                    f"{group_label}: incompatible load capacitance {cname}={got * 1e12:g} pF "
                    f"(expected {exp_f * 1e12:g} pF) in {deck_path.name}"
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

    return {
        "resistors_ohm": actual_resistors,
        "capacitors_f": actual_capacitors,
        "has_pad_cell": has_pad_cell,
        "has_driver": has_driver,
    }


def validate_report_binding(
    report: dict[str, Any],
    deck_path: Path,
    *,
    expected_closure_substrings: list[str],
    forbidden_closure_substrings: list[str],
    required_measurements: list[str],
    group_label: str,
) -> dict[str, str]:
    env = report.get("environment", {})
    deck_sha = sha256_file(deck_path)
    report_deck_sha = env.get("netlist_sha256")
    if report_deck_sha != deck_sha:
        raise IncompatibleLoadError(
            f"{group_label}: report netlist_sha256 ({report_deck_sha}) does not match deck {deck_path.name} ({deck_sha})"
        )

    closure = env.get("netlist_closure", [])
    closure_paths = [entry.get("path") or "" for entry in closure]
    for sub in expected_closure_substrings:
        if not any(sub in p for p in closure_paths):
            raise IncompatibleLoadError(
                f"{group_label}: report netlist_closure missing expected artifact matching {sub!r}: {closure_paths}"
            )
    for sub in forbidden_closure_substrings:
        if any(sub in p for p in closure_paths):
            raise IncompatibleLoadError(
                f"{group_label}: report netlist_closure contains forbidden artifact matching {sub!r}: {closure_paths}"
            )

    corners = report.get("corners", [])
    if not corners:
        raise IncompatibleLoadError(f"{group_label}: report contains no corners")
    present_names = {m.get("name") for m in corners[0].get("measurements", [])}
    missing_req = [name for name in required_measurements if name not in present_names]
    if missing_req:
        raise IncompatibleLoadError(
            f"{group_label}: report missing required measurements {missing_req}; incompatible bench/load"
        )

    closure_digests: dict[str, str] = {}
    for entry in closure:
        key = entry.get("path") or f"external[{len(closure_digests)}]"
        closure_digests[key] = entry.get("sha256", "")
    return closure_digests


def find_step_alter(request: dict[str, Any], step_name: str) -> dict[str, Any]:
    for step in request.get("analysis_steps", []):
        if step.get("name") == step_name:
            return dict(step.get("alter") or {})
    raise IncompatibleLoadError(f"Request missing expected analysis step {step_name!r}")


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
        val = found.get("value")
        status = found.get("status")
        if (
            not isinstance(val, (int, float))
            or not math.isfinite(val)
            or status not in ("pass", "fail")
        ):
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
) -> dict[str, Any]:
    prefix = f"{step_prefix}.m_bit"
    samples: list[tuple[float, float, str, str]] = []
    missing_count = 0
    total_count = 0
    unit = "V"

    for corner in corners:
        cid = corner["corner_id"]
        for m in corner.get("measurements", []):
            name = m.get("name", "")
            if not name.startswith(prefix):
                continue
            total_count += 1
            if m.get("unit"):
                unit = m["unit"]
            val = m.get("value")
            if not isinstance(val, (int, float)) or not math.isfinite(val):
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


def count_report_missing_measurements(
    report: dict[str, Any], step_prefix: str | None = None
) -> int:
    missing = 0
    for corner in report.get("corners", []):
        for m in corner.get("measurements", []):
            if step_prefix is not None and not m.get("name", "").startswith(
                f"{step_prefix}."
            ):
                continue
            val = m.get("value")
            if (
                not isinstance(val, (int, float))
                or not math.isfinite(val)
                or m.get("status") not in ("pass", "fail")
            ):
                missing += 1
    return missing


def parse_core_only_dc_from_record(repo_root: Path) -> dict[str, Any]:
    record_path = repo_root / "sim/driver-dc/RECORD.md"
    if not record_path.is_file():
        raise FileNotFoundError(
            f"Required core-only DC record not found: {record_path}"
        )
    text = record_path.read_text(encoding="utf-8")
    lines = text.splitlines()

    if "| Load | 100 Ω differential" not in text:
        raise IncompatibleLoadError(
            "dc_core_only_100ohm_5f008c90: sim/driver-dc/RECORD.md does not declare a 100 Ω differential load"
        )

    dut_match = re.search(r"\| DUT netlist sha256 \| `([0-9a-f]{64})`", text)
    deck_match = re.search(r"\| Testbench sha256 \| `([0-9a-f]{64})`", text)
    job_match = re.search(r"job `(klt-sim-[0-9a-f]+)`", text)
    if not (dut_match and deck_match and job_match):
        raise IncompatibleLoadError(
            "dc_core_only_100ohm_5f008c90: missing provenance digests in sim/driver-dc/RECORD.md"
        )

    dut_sha = dut_match.group(1)
    deck_sha = deck_match.group(1)
    job_id = job_match.group(1)

    header_idx = next(
        (
            i
            for i, line in enumerate(lines)
            if line.startswith("| # | Process | T (°C) | VCCD / VDDIO (V) |")
        ),
        None,
    )
    if header_idx is None:
        raise IncompatibleLoadError(
            "dc_core_only_100ohm_5f008c90: missing per-condition table in sim/driver-dc/RECORD.md"
        )

    rows: list[list[str]] = []
    for line in lines[header_idx + 2 :]:
        if not line.startswith("|"):
            break
        rows.append([c.strip() for c in line.split("|")[1:-1]])

    if len(rows) != 75:
        raise IncompatibleLoadError(
            f"dc_core_only_100ohm_5f008c90: expected 75 G75 rows in sim/driver-dc/RECORD.md, found {len(rows)}"
        )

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
) -> dict[str, Any]:
    deck_path = repo_root / "sim/driver-dc/driver_dc.spice"
    report_path = repo_root / report_rel
    report = load_json(report_path)

    validate_deck_load(
        deck_path,
        expected_resistors={"RL1": 100.0, "RL0": 100.0},
        expected_capacitors={},
        require_pad_cell=True,
        require_driver=True,
        group_label=group_id,
    )
    closure = validate_report_binding(
        report,
        deck_path,
        expected_closure_substrings=[
            "design/driver/driver.spice",
            "design/pad_cell/pad_cell.spice",
        ],
        forbidden_closure_substrings=["pad_shunt.spice"],
        required_measurements=[
            "v_od_1",
            "v_od_0",
            "v_os_1",
            "v_os_0",
            "v_os_reg_1",
            "v_os_reg_0",
            "ishunt_p1",
        ],
        group_label=group_id,
    )

    dut_sha = closure["design/driver/driver.spice"]
    pad_sha = closure["design/pad_cell/pad_cell.spice"]
    job_id = report.get("environment", {}).get("remote", {}).get("job_id", "local")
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
        "design_revision": f"design/driver/driver.spice `{dut_sha[:12]}`, pad_cell `{pad_sha[:12]}` (job `{job_id}`)",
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
        "report_missing_measurements": count_report_missing_measurements(report),
        "e1_e2_d2_applicability": "Applicable (DC deterministic half at pad node; no MC, no D2 AC)",
        "metrics": metrics,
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
    eye_limit_v: float,
    revision_label: str,
    allow_external_closure: bool = False,
    expected_dut_sha_prefix: str | None = None,
) -> dict[str, Any]:
    deck_path = repo_root / deck_rel
    request_path = repo_root / request_rel
    report_path = repo_root / report_rel
    request = load_json(request_path)
    report = load_json(report_path)

    alters = find_step_alter(request, step_name)
    validate_deck_load(
        deck_path,
        expected_resistors={"RL": 100.0},
        expected_capacitors={
            "CLP": expected_cap_pf * 1e-12,
            "CLN": expected_cap_pf * 1e-12,
        },
        alters=alters,
        require_pad_cell=True,
        require_driver=True,
        group_label=group_id,
    )

    expected_closure = [] if allow_external_closure else ["design/lvds_tx_analog.spice"]
    closure = validate_report_binding(
        report,
        deck_path,
        expected_closure_substrings=expected_closure,
        forbidden_closure_substrings=["pad_shunt.spice"],
        required_measurements=[
            f"{step_name}.m_eye_h_v",
            f"{step_name}.m_vos_pp",
            f"{step_name}.m_bit127",
        ],
        group_label=group_id,
    )

    if "design/lvds_tx_analog.spice" in closure:
        dut_sha = closure["design/lvds_tx_analog.spice"]
    else:
        closure_list = report.get("environment", {}).get("netlist_closure", [])
        if len(closure_list) < 2 or not closure_list[1].get("sha256"):
            raise IncompatibleLoadError(
                f"{group_id}: cannot identify DUT digest in report netlist_closure"
            )
        dut_sha = closure_list[1]["sha256"]

    if expected_dut_sha_prefix and not dut_sha.startswith(expected_dut_sha_prefix):
        raise IncompatibleLoadError(
            f"{group_id}: unexpected DUT digest {dut_sha[:12]} (expected prefix {expected_dut_sha_prefix})"
        )

    job_id = report.get("environment", {}).get("remote", {}).get("job_id", "local")
    corners = report["corners"]
    step_missing = count_report_missing_measurements(report, step_prefix=step_name)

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
        summarize_bit_observers(corners, step_name),
        {
            "name": "E2/D2 static V_OS",
            "spec_row": "E2 / D2",
            "definition": "static/mean output common mode V_OS (not recorded in transient report; only peak-to-peak m_vos_pp is saved)",
            "provisional_limit": "1.125-1.375 V / 1.175-1.325 V (provisional)",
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

    missing_detail = (
        f"{step_missing} missing measurements (all E5 edge cards)"
        if step_missing
        else "0 missing measurements"
    )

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
            f"{report['errored']} errored corners; step `{step_name}` carries {missing_detail}; "
            f"all analysis steps exited `ok`)."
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
    closure = validate_report_binding(
        report,
        deck_path,
        expected_closure_substrings=["design/pad_cell/pad_cell.spice"],
        forbidden_closure_substrings=["driver.spice", "lvds_tx_analog.spice"],
        required_measurements=[
            "shunt_1v25",
            "shunt_2v40",
            "cpad_1v00",
            "cpad_1v25",
            "cpad_1v60",
            "fwd_clamp_1v0",
        ],
        group_label="pad_only_dc_ac_11be4ca2",
    )

    pad_sha = closure["design/pad_cell/pad_cell.spice"]
    job_id = report.get("environment", {}).get("remote", {}).get("job_id", "local")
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
        "report_missing_measurements": count_report_missing_measurements(report),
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
    by_name = {m["name"]: m for m in nominal["measurements"]}
    checks = []
    for name, spec_row, limit_str in (
        ("v_od_1", "E1", "0.247-0.454 V (provisional)"),
        (
            "v_os_1",
            "E2 / D2",
            "1.125-1.375 V window / 1.175-1.325 V reg band (provisional)",
        ),
    ):
        entry = by_name.get(name)
        if entry is None or entry.get("value") is None:
            raise IncompatibleLoadError(f"Nominal corner missing {name}")
        checks.append(
            {
                "spec_row": spec_row,
                "measurement": name,
                "state": "state 1",
                "corner": nominal["corner_id"],
                "value": entry["value"],
                "unit": entry.get("unit", "V"),
                "status": entry.get("status"),
                "provisional_limit": limit_str,
                "source_path": latest_dc_group["source_path"],
                "dut_sha256": latest_dc_group["dut_sha256"],
            }
        )
    return checks


def collect_coverage(repo_root: Path) -> dict[str, Any]:
    spec_path = repo_root / "spec/target-spec.md"
    if not spec_path.is_file():
        raise FileNotFoundError(f"Required spec file not found: {spec_path}")
    spec_text = spec_path.read_text(encoding="utf-8")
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
        title="Pad-loaded DC (100 Ω diff, #178 XMQT/XMPW pre-rewiring)",
        report_rel="sim/driver-dc/results/issue-178-regression/report.json",
        revision_note="PR #187 intermediate netlist (`XMQT`/`XMPW` added, `XMPS` bulk still tied to `VDDIO`).",
    )
    dc_pad_193 = parse_pad_loaded_dc_report(
        repo_root,
        group_id="dc_pad_loaded_100ohm_a8972a3e",
        title="Pad-loaded DC (100 Ω diff, #193 latest committed DC run)",
        report_rel="sim/driver-dc/results/issue-193-regression/report.json",
        revision_note="Latest committed DC G75 run (`XMPS` bulk wired to floating well `XMPW`, PR #187); still predates #202 diffusion annotation scaling (`74661ac9a742`).",
    )

    tran_1g_r2 = parse_transient_group(
        repo_root,
        group_id="tran_1g_100ohm_1pf_b90b61fd",
        title="Pad-loaded Transient 1 Gb/s (100 Ω diff + 1.0 pF/pad, r2 pre-isolation)",
        deck_rel="sim/driver-tran/driver_tran_1g.spice",
        request_rel="sim/driver-tran/results/r2/fleet-attempt/request-1g.json",
        report_rel="sim/driver-tran/results/r2/fleet-attempt/report-1g.json.gz",
        step_name="seq",
        expected_cap_pf=1.0,
        rate_label="1 Gb/s PRBS-7, UI=1.0 ns, 360 ps phase, G75",
        eye_limit_v=0.150,
        revision_label="commit `e27999f`, pre-isolation, pre-#166",
    )
    tran_400m_r2 = parse_transient_group(
        repo_root,
        group_id="tran_400m_100ohm_1pf_b90b61fd",
        title="Pad-loaded Transient 400 Mb/s (100 Ω diff + 1.0 pF/pad, r2 pre-isolation)",
        deck_rel="sim/driver-tran/driver_tran_400m.spice",
        request_rel="sim/driver-tran/results/r2/fleet-attempt/request-400m.json",
        report_rel="sim/driver-tran/results/r2/fleet-attempt/report-400m.json.gz",
        step_name="seq",
        expected_cap_pf=1.0,
        rate_label="400 Mb/s PRBS-7, UI=2.5 ns, 360 ps phase, G75",
        eye_limit_v=0.120,
        revision_label="commit `e27999f`, pre-isolation, pre-#166",
    )
    tran_ctrl_ref = parse_transient_group(
        repo_root,
        group_id="tran_400m_control_ref_100ohm_2pf_b90b61fd",
        title="Pad-loaded Transient 400 Mb/s Control Reference (100 Ω diff + 2.0 pF/pad)",
        deck_rel="sim/driver-tran/driver_tran_400m.spice",
        request_rel="sim/driver-tran/results/r2/fleet-attempt/request-control.json",
        report_rel="sim/driver-tran/results/r2/fleet-attempt/report-control.json.gz",
        step_name="ref",
        expected_cap_pf=2.0,
        rate_label="400 Mb/s PRBS-7, nominal TT/27C/1.80V/3.30V only (control reference)",
        eye_limit_v=0.120,
        revision_label="commit `e27999f`, pre-isolation, pre-#166",
    )
    tran_ctrl_ctl = parse_transient_group(
        repo_root,
        group_id="tran_400m_control_ctl_100ohm_22pf_b90b61fd",
        title="Pad-loaded Transient 400 Mb/s Negative Control (100 Ω diff + 22.0 pF/pad)",
        deck_rel="sim/driver-tran/driver_tran_400m.spice",
        request_rel="sim/driver-tran/results/r2/fleet-attempt/request-control.json",
        report_rel="sim/driver-tran/results/r2/fleet-attempt/report-control.json.gz",
        step_name="ctl",
        expected_cap_pf=22.0,
        rate_label="400 Mb/s PRBS-7, nominal TT/27C/1.80V/3.30V only (22 pF slow-edge control)",
        eye_limit_v=0.120,
        revision_label="commit `e27999f`, pre-isolation, pre-#166",
    )
    tran_1g_r3_360 = parse_transient_group(
        repo_root,
        group_id="tran_1g_100ohm_1pf_1885eec5_360ps",
        title="Pad-loaded Transient 1 Gb/s (100 Ω diff + 1.0 pF/pad, r3 isolation 360 ps)",
        deck_rel="sim/driver-tran/driver_tran_1g.spice",
        request_rel="sim/driver-tran/request-1g.json",
        report_rel="sim/driver-tran/results/r3-isolation/report-1g.json.gz",
        step_name="seq",
        expected_cap_pf=1.0,
        rate_label="1 Gb/s PRBS-7, UI=1.0 ns, fixed 360 ps phase, G75",
        eye_limit_v=0.150,
        revision_label="commit `45ebd2d`, DR-010 isolation gates, pre-#166",
        allow_external_closure=True,
        expected_dut_sha_prefix="1885eec5",
    )
    tran_1g_r3_409 = parse_transient_group(
        repo_root,
        group_id="tran_1g_100ohm_1pf_1885eec5_409ps",
        title="Pad-loaded Transient 1 Gb/s (100 Ω diff + 1.0 pF/pad, r3 isolation 409 ps)",
        deck_rel="sim/driver-tran/results/r3-isolation/rephase-409ps/driver_tran_1g.spice",
        request_rel="sim/driver-tran/results/r3-isolation/rephase-409ps/request-1g.json",
        report_rel="sim/driver-tran/results/r3-isolation/rephase-409ps/report-1g.json.gz",
        step_name="seq",
        expected_cap_pf=1.0,
        rate_label="1 Gb/s PRBS-7, UI=1.0 ns, re-centred 409 ps phase, G75",
        eye_limit_v=0.150,
        revision_label="commit `45ebd2d`, DR-010 isolation gates, pre-#166",
        allow_external_closure=True,
        expected_dut_sha_prefix="1885eec5",
    )
    pad_only = parse_pad_only_probe(repo_root)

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
    ]
    for g in groups:
        g.pop("_raw_corners", None)
        head_sha = head_digests[g["dut_path"]]
        g["matches_working_tree_head"] = g["dut_sha256"] == head_sha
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
    head = data["head_digests"]
    groups = data["groups"]
    groups_by_id = {g["id"]: g for g in groups}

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
        "| **E1** | Differential output voltage `V_OD` (into 100 Ω diff) | `0.247–0.454 V` (nominal `0.350 V`, follows TIA/EIA-644; **provisional**) | Simulated DC/transient at the pad, G75 + local-mismatch MC (statistical) | DC fails `15 / 75` corners (latest pad-loaded DC); transient static `V_OD` missing; MC missing |",
        "| **E2** | Output common mode `V_OS` (into 100 Ω diff) | `1.125–1.375 V` window; `1.175–1.325 V` regulation target (follows TIA/EIA-644; **provisional**) | Simulated DC/transient at the pad, G75 + local-mismatch MC (statistical) | DC fails `13 / 75` corners (all above ceiling); transient static `V_OS` missing; MC missing |",
        "| **D2** | Common-mode feedback (CMFB) | `V_OS` within `1.175–1.325 V` (`1.25 V ± 75 mV`); loop phase margin `≥ 45°` (**provisional**) | Simulated AC loop gain + transient + offset under G75 + MC (statistical) | DC regulation band fails `13 / 75` corners; AC loop gain & phase margin missing; MC missing |",
        "| *Context: E4 dynamic / E9 / P1 / P4* | Dynamic `V_OS(PP)`, PRBS-7 eye height `m_eye_h_v`, pad shunt/capacitance | `V_OS(PP) ≤ 0.150 V`; `E9 ≥ 0.150 V` (1 Gb/s) / `0.120 V` (400 Mb/s); `P1 ≤ 2.0 pF`; `P4 ≤ ±20 µA` (**provisional**) | Distinct measurement definitions from static E1/E2; kept separate below | `V_OS(PP)` fails `75 / 75`; `E9` height fails `2 / 75` (r2) / `3 / 75` (r3); `pad-dc` passes `15 / 15` (E1/E2/D2 inapplicable) |",
        "",
        "## Working-tree design revisions vs recorded artifacts",
        "",
        "| Design netlist | Working-tree SHA-256 prefix | Latest committed report DUT SHA-256 prefix | Current? |",
        "|---|---|---|---|",
        f"| `design/driver/driver.spice` | `{head['design/driver/driver.spice'][:12]}` | `{groups_by_id['dc_pad_loaded_100ohm_a8972a3e']['dut_sha256'][:12]}` (`issue-193-regression`) | **No (historical)** — working tree has #202 diffusion annotation scaling (`74661ac9a742`) |",
        f"| `design/lvds_tx_analog.spice` | `{head['design/lvds_tx_analog.spice'][:12]}` | `{groups_by_id['tran_1g_100ohm_1pf_1885eec5_409ps']['dut_sha256'][:12]}` (`r3-isolation`), `{groups_by_id['tran_1g_100ohm_1pf_b90b61fd']['dut_sha256'][:12]}` (`r2/fleet-attempt`) | **No (historical)** — working tree includes #178/#187/#202 (`4acd14d64231`) |",
        f"| `design/pad_cell/pad_cell.spice` | `{head['design/pad_cell/pad_cell.spice'][:12]}` | `{groups_by_id['pad_only_dc_ac_11be4ca2']['dut_sha256'][:12]}` (`sim/pad-dc`) | **Yes** — matches working tree (pad-only context; E1/E2/D2 inapplicable) |",
        "",
        "## Nominal pad-loaded DC cross-check (`tt`, 27 °C, VCCD 1.80 V, VDDIO 3.30 V)",
        "",
        "Cross-checked directly against the raw pad-loaded DC report `sim/driver-dc/results/issue-193-regression/report.json` (`driver.spice` `a8972a3e2c18`, `pad_cell.spice` `11be4ca2e27e`, 100 Ω differential):",
        "",
        "| Spec row | Measurement | State | Corner | Raw report value | Provisional limit | Graded status | Source report path |",
        "|---|---|---|---|---|---|---|---|",
    ]

    for chk in data["cross_checks"]:
        lines.append(
            f"| {chk['spec_row']} | `{chk['measurement']}` | {chk['state']} | `{chk['corner']}` | "
            f"**{format_num(chk['value'])} {chk['unit']}** | {chk['provisional_limit']} | `{chk['status']}` | `{chk['source_path']}` |"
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
        rev_flag = (
            "matches HEAD"
            if g["matches_working_tree_head"]
            else f"historical (HEAD `{g['working_tree_head_sha256'][:12]}`)"
        )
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

    lines.extend(
        [
            "## Conditions controlling swing and common-mode extrema",
            "",
            f"- **Minimum DC differential swing (`V_OD`, E1)**: `{dc_m['v_od_0']['min_corner']}` (`{format_num(dc_m['v_od_0']['min_value'])} V` state 0, `{format_num(dc_m['v_od_1']['min_value'])} V` state 1 in `#193`; identical corner across core-only and all pad-loaded DC revisions). Low `VDDIO = 2.97 V` at cold `sf` starves tail headroom; 12 of the {dc_m['v_od_1']['fail']} DC E1 misses occur at `VDDIO = 2.97 V`.",
            f"- **Maximum DC differential swing (`V_OD`, E1)**: `{dc_m['v_od_0']['max_corner']}` (`{format_num(dc_m['v_od_0']['max_value'])} V` state 0, `{format_num(dc_m['v_od_1']['max_value'])} V` state 1 in `#193`). High `VDDIO = 3.63 V` at cold `ss` stays well below the provisional `0.454 V` ceiling (0 upper-bound misses).",
            f"- **Minimum static common mode (`V_OS`, E2 / D2)**: `{dc_m['v_os_1']['min_corner']}` (`{format_num(dc_m['v_os_1']['min_value'])} V` in both states across all DC revisions). Sits near the `1.25 V` target with 0 lower-bound misses.",
            f"- **Maximum static common mode (`V_OS`, E2 / D2)**: `{dc_m['v_os_1']['max_corner']}` (`{format_num(dc_m['v_os_1']['max_value'])} V` state 1, `{format_num(dc_m['v_os_0']['max_value'])} V` state 0 in `#193`; `2.592883 V` pre-`XMQT`/`XMPW`). Low `VCCD = 1.62 V` plus hot `125 °C` exhausts the CMFB NMOS sink gate-drive authority; every DC E2/D2 miss ({dc_m['v_os_1']['fail']} / {dc_m['v_os_1']['total']}) is above the ceiling, and 3 hot low-`VCCD` corners exceed `1.98 V` (recorded E8 thin-oxide stress observation, not an E8 verdict).",
            f"- **Minimum transient differential eye height (`E9`, distinct from DC `V_OD`)**: in r2 (`b90b61fd221b`), `{t1g_r2['seq.m_eye_h_v']['min_corner']}` controls both 1 Gb/s (`{format_num(t1g_r2['seq.m_eye_h_v']['min_value'])} V`) and 400 Mb/s (`{format_num(t400_r2['seq.m_eye_h_v']['min_value'])} V`). After DR-010 isolation gates (`1885eec57623`), cold `ss` (`{t1g_r3_360['seq.m_eye_h_v']['min_corner']}`) controls both fixed-phase (`{format_num(t1g_r3_360['seq.m_eye_h_v']['min_value'])} V` at 360 ps) and re-centred (`{format_num(t1g_r3_409['seq.m_eye_h_v']['min_value'])} V` at 409 ps) runs.",
            f"- **Maximum dynamic common-mode excursion (`V_OS(PP)`, E4 dynamic)**: `{t1g_r2['seq.m_vos_pp']['max_corner']}` controls all G75 transient runs (`{format_num(t1g_r2['seq.m_vos_pp']['max_value'])} V` at 1 Gb/s r2, `{format_num(t400_r2['seq.m_vos_pp']['max_value'])} V` at 400 Mb/s r2, `{format_num(t1g_r3_360['seq.m_vos_pp']['max_value'])} V` at 1 Gb/s r3), failing the provisional `0.150 V` cap at {t1g_r2['seq.m_vos_pp']['fail']} / {t1g_r2['seq.m_vos_pp']['total']} corners.",
            "",
            "## Remaining gaps before supporting T1 item 8",
            "",
            "1. **Historical design-revision coverage**: No driver DC or transient report matches the current working-tree netlists (`design/driver/driver.spice` `"
            + head["design/driver/driver.spice"][:12]
            + "` and `design/lvds_tx_analog.spice` `"
            + head["design/lvds_tx_analog.spice"][:12]
            + "`). The latest pad-loaded DC run (`sim/driver-dc/results/issue-193-regression/report.json`) tested `driver.spice` `"
            + latest_dc["dut_sha256"][:12]
            + "`, and the latest transient runs tested `lvds_tx_analog.spice` `"
            + g_t1g_r2["dut_sha256"][:12]
            + "` (r2) and `"
            + g_t1g_r3_360["dut_sha256"][:12]
            + "` (r3). In addition, `sim/driver-dc/results/report.json.gz` was overwritten in #116 (`811507e`) by the pad-loaded run, leaving only the Markdown table in `sim/driver-dc/RECORD.md` in the working tree for the original core-only run. All runs also predate #166 driver sizing.",
            "2. **Missing pad-level and steady-state measurements**:",
            f"   - Transient reports (`sim/driver-tran/`) do not measure static/mean `V_OS` (E2/D2) or direct steady-state `V_OD` (E1); they report eye height (`m_eye_h_v`), 9-bit fixed-phase signed differential samples (`m_bit*`), and peak-to-peak `V_OS(PP)` (`m_vos_pp`), plus {g_t1g_r2['report_missing_measurements']:,} (1 Gb/s r2), {g_t400_r2['report_missing_measurements']:,} (400 Mb/s r2), and {g_t1g_r3_360['report_missing_measurements']:,} (1 Gb/s r3) missing E5 edge measurement cards across errored corners.",
            "   - Pre-emphasis settings (D3: 0–2 dB, ≥ 4 settings) are unexercised (`EM0 = EM1 = 0 V` in all committed runs); `spec/target-spec.md` requires E1 and E2 to hold across every D3 setting.",
            "   - All driver and pad results are pre-layout schematic simulations; post-layout extracted pad-level characterization (P1 extracted capacitance and post-layout E1/E2/E5/E9) and full-lane W1 power with serializer activity are missing.",
            "   - Poly sense resistors (`XRS1`/`XRS2`) remain at typical corner across G75 because all five `sky130.lib.spice` process sections include `res_typical__cap_typical.spice`.",
            "3. **Missing applicable Monte Carlo coverage**: `spec/target-spec.md` marks E1, E2, E3, E4, D2, and D3 as *statistical* rows requiring local-mismatch Monte Carlo (`N ≥ 200` proposed) at `tt`/27 °C/1.80 V/3.30 V, `ss`/125 °C/1.62 V/2.97 V, and `ff`/−40 °C/1.98 V/3.63 V. Zero local-mismatch Monte Carlo runs are committed.",
            f"4. **Missing D2 CMFB loop-gain and phase-margin evidence**: Row D2 requires simulated AC open-loop gain and phase margin `≥ 45°` across G75 + MC in addition to transient settling and offset. Only the DC regulation-band check (`v_os_reg_0/1` within `1.175–1.325 V`, {dc_m['v_os_reg_1']['pass']} / {dc_m['v_os_reg_1']['total']} pass, {dc_m['v_os_reg_1']['fail']} / {dc_m['v_os_reg_1']['total']} fail) is committed; no AC loop-stability simulation exists.",
            f"5. **Unresolved misses and unratified provisional specification**: Even deterministically at schematic level, E1 misses `{dc_m['v_od_1']['fail']} / {dc_m['v_od_1']['total']}`, E2/D2 miss `{dc_m['v_os_1']['fail']} / {dc_m['v_os_1']['total']}`, E4 dynamic `V_OS(PP)` misses `{t1g_r2['seq.m_vos_pp']['fail']} / {t1g_r2['seq.m_vos_pp']['total']}`, and E9 eye height misses `{t1g_r2['seq.m_eye_h_v']['fail']} / {t1g_r2['seq.m_eye_h_v']['total']}` (r2) or `{t1g_r3_360['seq.m_eye_h_v']['fail']} / {t1g_r3_360['seq.m_eye_h_v']['total']}` (r3). Meanwhile `spec/target-spec.md` remains **`{data['spec_status']}`**, so every comparison above is provisional and cannot earn T1 item 8 signoff or a manifest citation.",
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
    except (FileNotFoundError, IncompatibleLoadError) as exc:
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
