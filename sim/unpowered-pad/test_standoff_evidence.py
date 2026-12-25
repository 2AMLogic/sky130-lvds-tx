"""The committed row-P4c evidence and what the record says of it (issue #278).

results/issue-278/report-standoff.json.gz is the grid the addendum of
2026-12-07 in RECORD.md describes. These tests state the properties the record
argues from, and read the record's junction table and verdict row back against
the report, so the two cannot drift apart. The report is tied to the bench by
the files it ran, not by their hashes in the working tree: a record describes
its own base commit, as every other record here does.
"""

import gzip
import json
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPORT = HERE / "results" / "issue-278" / "report-standoff.json.gz"
RECORD = HERE / "RECORD.md"
ADDENDUM = "## Addendum 2026-12-07 — row P4c"
JUNCTION_TABLE = "| Junction | tt/−40 |"
BENCH_FILES = {
    "sim/unpowered-pad/tb_standoff.spice",
    "sim/unpowered-pad/tb_unpowered.spice",
    "design/lvds_tx_analog.spice",
}
GRADED = {"ir_": 12, "ires_": 2}
LIMITS = {"ir_": 1e-6, "ires_": 1e-10}
#: The junction readings of pad P, by the device class they read.
PAD_P = ("ir_main_a", "ir_e0_a", "ir_e1a_a", "ir_e1b_a", "ir_esd_p", "ir_d1_p")
#: Rows of the record's junction table and the pad-P reading each carries.
TABLE_ROWS = ("ir_main_a", "ir_e0_a", "ir_esd_p", "ir_d1_p")
#: Unit devices behind each table row, and ngspice's default gmin across a
#: junction times the 2.4 V on it, the floor the record describes.
UNIT_DEVICES = {"ir_main_a": 11, "ir_e0_a": 1, "ir_esd_p": 4, "ir_d1_p": 1}
FLOOR_A = 2.4e-12


def load():
    with gzip.open(REPORT, "rt", encoding="utf-8") as handle:
        return json.load(handle)


def label(corner_id):
    process, _, temperature = corner_id.split("/")
    return f"{process}/{'−40' if temperature == '-40C' else '125'}"


def mirror(name):
    if name in ("ir_esd_p", "ir_d1_p"):
        return name[:-1] + "n"
    return name[:-1] + "b"


def addendum_text():
    text = RECORD.read_text(encoding="utf-8")
    if text.count(ADDENDUM) != 1:
        raise AssertionError(
            f"{RECORD.name} carries the row-P4c addendum {text.count(ADDENDUM)} times"
        )
    return text[text.index(ADDENDUM) :]


def junction_cells(text):
    """{pad-P reading: {unit label: printed cell}} of the record's junction table."""
    lines = text[text.index(JUNCTION_TABLE) :].split("\n\n")[0].splitlines()
    header = [cell.strip() for cell in lines[0].split("|")[1:-1]]
    table = {}
    for name, line in zip(TABLE_ROWS, lines[2:], strict=True):
        cells = [cell.strip() for cell in line.split("|")[1:-1]]
        table[name] = dict(zip(header[1:-2], cells[1:-2], strict=True))
    return table


class StandoffEvidenceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.report = load()
        cls.corners = {corner["corner_id"]: corner for corner in cls.report["corners"]}
        cls.units = {
            corner_id: {
                m["name"]: (m["value"], m["status"]) for m in corner["measurements"]
            }
            for corner_id, corner in cls.corners.items()
        }

    def graded(self, prefix):
        return [
            name for name in next(iter(self.units.values())) if name.startswith(prefix)
        ]

    def test_report_is_a_grid_of_the_bench_with_every_value_present(self):
        closure = {
            entry["path"] for entry in self.report["environment"]["netlist_closure"]
        }
        self.assertEqual(closure, BENCH_FILES)
        self.assertEqual(
            sorted((c["process"], c["temperature_c"]) for c in self.corners.values()),
            sorted((p, t) for p in ("tt", "sf", "ff", "ss", "fs") for t in (-40, 125)),
        )
        for prefix, count in GRADED.items():
            self.assertEqual(len(self.graded(prefix)), count, prefix)
        for corner_id, unit in self.units.items():
            self.assertEqual(len(unit), 48, corner_id)
            self.assertTrue(
                all(value is not None for value, _ in unit.values()), corner_id
            )

    def test_eight_units_pass_two_are_inconclusive_and_none_fail(self):
        inconclusive = {
            c
            for c, corner in self.corners.items()
            if corner["status"] == "inconclusive"
        }
        self.assertEqual(inconclusive, {"sf/novdd/125C", "ss/novdd/125C"})
        self.assertEqual(
            sum(corner["status"] == "pass" for corner in self.corners.values()), 8
        )
        self.assertEqual(self.report["status"], "inconclusive")
        for corner_id, corner in self.corners.items():
            codes = [d["code"] for d in corner["diagnostics"]]
            self.assertEqual(
                "nonconvergence" in codes, corner_id in inconclusive, corner_id
            )

    def test_every_graded_reading_is_inside_its_limit_at_every_unit(self):
        for corner_id, unit in self.units.items():
            for prefix, limit in LIMITS.items():
                for name in self.graded(prefix):
                    value, status = unit[name]
                    self.assertLessEqual(abs(value), limit, f"{corner_id} {name}")
                    self.assertEqual(status, "pass", f"{corner_id} {name}")

    def test_both_pads_junctions_read_identically(self):
        for unit in self.units.values():
            for name in PAD_P:
                self.assertEqual(unit[name][0], unit[mirror(name)][0], name)

    def test_the_cold_readings_sit_on_the_solver_floor_and_the_hot_ones_are_above_it(
        self,
    ):
        for corner_id, unit in self.units.items():
            for name, devices in UNIT_DEVICES.items():
                floor = devices * FLOOR_A
                value = unit[name][0]
                if corner_id.endswith("-40C"):
                    self.assertAlmostEqual(
                        value, floor, delta=1e-17, msg=f"{corner_id} {name}"
                    )
                else:
                    self.assertGreater(value, floor, f"{corner_id} {name}")

    def test_worst_readings_are_what_the_record_quotes(self):
        readings = [
            (unit[name][0], name, corner_id)
            for corner_id, unit in self.units.items()
            for name in self.graded("ir_")
        ]
        worst = max(readings)
        self.assertEqual(worst, (6.64097e-10, "ir_esd_p", "fs/novdd/125C"))
        closure = max(
            (abs(unit[name][0]), name, corner_id)
            for corner_id, unit in self.units.items()
            for name in self.graded("ires_")
        )
        self.assertEqual(closure, (7.44707e-13, "ires_n", "fs/novdd/125C"))
        text = addendum_text()
        for figure in ("6.64097e-10", "7.44707e-13", "664.1 pA", "1506×"):
            self.assertIn(figure, text)

    def test_record_junction_table_is_the_report(self):
        table = junction_cells(addendum_text())
        self.assertEqual(list(table), list(TABLE_ROWS))
        by_label = {label(corner_id): corner_id for corner_id in self.corners}
        for name, cells in table.items():
            self.assertEqual(list(cells), [label(c) for c in self.corners])
            for unit_label, cell in cells.items():
                corner_id = by_label[unit_label]
                value = self.units[corner_id][name][0]
                self.assertEqual(
                    cell.rstrip(" *"), f"{value * 1e12:.4g}", f"{name} {corner_id}"
                )
                inconclusive = self.corners[corner_id]["status"] == "inconclusive"
                self.assertEqual(
                    cell.endswith(" *"), inconclusive, f"{name} {corner_id}"
                )

    def test_record_verdict_row_is_the_report(self):
        row = (
            f"| Row P4c, standoff operating point | {self.report['passed']} | "
            f"{self.report['failed']} | {self.report['inconclusive']} | `{self.report['status']}` |"
        )
        self.assertIn(row, addendum_text())


if __name__ == "__main__":
    unittest.main()
