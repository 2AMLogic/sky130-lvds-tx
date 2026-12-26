import unittest

from layout_delay import fit, interp, liberty_corner, sdf_delay, tables

LIB = """
    cell ("sky130_fd_sc_hd__dfxtp_1") {
        pin ("CLK") {
            timing () {
                related_pin : "Q";
                timing_type : min_pulse_width;
            }
        }
        pin ("Q") {
            timing () {
                related_pin : "CLK";
                timing_type : rising_edge;
                cell_rise (delay_template) {
                    index_1("0.01, 0.1");
                    index_2("0.001, 0.01");
                    values("0.1, 0.2", \\
                        "0.3, 0.5");
                }
                cell_fall (delay_template) {
                    index_1("0.01, 0.1");
                    index_2("0.001, 0.01");
                    values("0.05, 0.15", \\
                        "0.25, 0.6");
                }
            }
        }
    }
    cell ("sky130_fd_sc_hd__inv_1") {
        pin ("A") {
            timing () {
                related_pin : "Y";
            }
        }
    }
"""
SDF = """(DELAYFILE
  (CELL (CELLTYPE "sky130_fd_sc_hd__dfxtp_1") (INSTANCE _116_)
    (DELAY (ABSOLUTE (IOPATH CLK Q (0.463:0.463:0.463) (0.419:0.419:0.419)))))
  (CELL (CELLTYPE "sky130_fd_sc_hd__dfxtp_1") (INSTANCE _117_)
    (DELAY (ABSOLUTE (IOPATH CLK Q (0.453:0.453:0.453) (0.413:0.413:0.413)))))
)
"""


class LayoutDelay(unittest.TestCase):
    def test_bilinear_interpolation_of_the_nldm_tables(self):
        corner = liberty_corner(LIB)
        self.assertEqual(interp(corner["cell_rise"], 0.01, 0.001), 0.1)
        self.assertEqual(interp(corner["cell_rise"], 0.1, 0.01), 0.5)
        self.assertAlmostEqual(interp(corner["cell_rise"], 0.055, 0.0055), 0.275)
        self.assertEqual(interp(corner["cell_fall"], 0.01, 0.01), 0.15)
        self.assertEqual(interp(corner["cell_rise"], 5.0, 5.0), 0.5)

    def test_constraint_tables_are_not_delay_tables(self):
        self.assertEqual(liberty_corner(LIB, cell="sky130_fd_sc_hd__inv_1"), {})

    def test_sdf_clock_to_q_is_read_per_flop(self):
        self.assertEqual(sdf_delay(SDF, "_116_"), (0.463, 0.419))
        self.assertEqual(sdf_delay(SDF, "_117_"), (0.453, 0.413))

    def test_fit_recovers_the_slew_and_load_of_a_table_point(self):
        slew, cap = fit(liberty_corner(LIB), 0.3, 0.25)
        self.assertEqual((slew, interp(liberty_corner(LIB)["cell_fall"], slew, cap)), (0.1, 0.25))
        self.assertEqual(tables('timing () { related_pin : "CLK"; }'), {})


if __name__ == "__main__":
    unittest.main()
