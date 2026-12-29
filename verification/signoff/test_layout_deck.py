"""Item 11's ERC deck is required for both partitions."""

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


class LayoutDeckTest(unittest.TestCase):
    def test_rejects_missing_or_stale_erc_deck(self):
        checker = Path(__file__).with_name("check-layout-deck.py")
        manifest_path = Path("manifests/sky130-lvds-tx.json")
        for partition in ("analog", "digital"):
            manifest = json.loads(manifest_path.read_text())
            entries = manifest["evidence"][f"11.{partition}"]
            erc = next(
                entry for entry in entries
                if "erc_status" in json.loads(Path(entry["file"]).read_text())
            )
            report = json.loads(Path(erc["file"]).read_text())
            with tempfile.TemporaryDirectory() as tmp:
                report_path = Path(tmp) / "erc.json"
                erc["file"] = str(report_path)
                scratch_manifest = Path(tmp) / "manifest.json"
                scratch_manifest.write_text(json.dumps(manifest))
                stale_deck = {"name": "sky130", "content_hash": "sha256:" + "0" * 64}
                for deck in (None, stale_deck):
                    report["provenance"]["deck"] = deck
                    report_path.write_text(json.dumps(report))
                    with self.subTest(partition=partition, deck=deck):
                        check = subprocess.run(
                            [sys.executable, "-I", checker, scratch_manifest],
                            capture_output=True, text=True,
                        )
                        self.assertEqual(check.returncode, 1, check)
                        self.assertIn(str(report_path), check.stderr)
