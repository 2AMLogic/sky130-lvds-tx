"""Check the cited physical-verification reports against klt's installed sky130 deck."""

import json
import subprocess
import sys
from pathlib import Path


def read_json(path):
    return json.loads(Path(path).read_text())


def cited_reports(evidence):
    for row, entries in evidence.items():
        item = row.split(".")[0]
        if item not in {"3", "4", "11"}:
            continue
        if not isinstance(entries, list):
            entries = [entries]
        for entry in entries:
            path = entry["file"]
            report = read_json(path)
            # Item 11's P&R response records the Liberty corner as its deck.
            # Its ERC and LVS reports both use the sky130 layout deck.
            if item == "11" and "stage_reached" in report and "power" in report:
                continue
            yield path, report
            for exception in entry.get("foundry_cell_exceptions", []):
                bare = exception["bare_cell_report"]
                yield bare, read_json(bare)


if __name__ == "__main__":
    manifest = read_json(sys.argv[1])
    installed = json.loads(subprocess.check_output(
        ["klt", "deck", "hash", "--deck", "sky130", "--format", "json"]
    ))["content_hash"]
    stale = []
    for path, report in dict(cited_reports(manifest["evidence"])).items():
        deck = report["provenance"].get("deck") or {}
        recorded = deck.get("content_hash")
        if recorded != installed:
            stale.append(f"{path}: recorded {recorded}, installed {installed}")
    if stale:
        sys.exit("\n".join(stale))
    print(f"Cited DRC, LVS and ERC reports match the installed sky130 deck {installed}")
