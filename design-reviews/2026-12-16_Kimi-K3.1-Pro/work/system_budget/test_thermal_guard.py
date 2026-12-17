#!/usr/bin/env python3
"""Focused tests for sim/thermal.py finite/bounds guards (no design writes)."""
import os
import subprocess
import sys
import unittest
from unittest import mock

import numpy as np

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "project"))
sys.path.insert(0, os.path.join(ROOT, "sim"))
import thermal as th


class ThermalGuardTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.real_power, _, _ = th.dissipation()
        cls.real_parts = th.board_parts(os.path.join(os.path.dirname(__file__), "board_f66d640.kicad_pcb"))

    def setUp(self):
        self.old_w, self.old_cell = th.W, th.CELL
        th.W = 168.0
        th.CELL = 68.5  # two by one cells: fast guard tests, not a physical result

    def tearDown(self):
        th.W, th.CELL = self.old_w, self.old_cell

    @staticmethod
    def valid_source():
        return {"X": 1.0}, {"X": (0.0, 1.0, 0.0, 1.0, 0)}

    def test_missing_heat_source_is_an_error(self):
        with self.assertRaisesRegex(ValueError, "no placed pads"):
            th.solve({"MISSING": 1.0}, {}, 0, 25)

    def test_outside_heat_source_is_an_error(self):
        with self.assertRaisesRegex(ValueError, "outside"):
            th.solve({"X": 1.0}, {"X": (167.0, 168.1, 0.0, 1.0, 0)}, 0, 25)

    def test_nonfinite_power_is_an_error(self):
        P, parts = self.valid_source()
        P["X"] = np.nan
        with self.assertRaisesRegex(ValueError, "non-finite power"):
            th.solve(P, parts, 0, 25)

    def test_nonfinite_solution_is_an_error(self):
        P, parts = self.valid_source()
        with mock.patch.object(th.spla, "spsolve", return_value=np.full(2, np.nan)):
            with self.assertRaisesRegex(FloatingPointError, "non-finite board temperature"):
                th.solve(P, parts, 0, 25)

    def test_nonfinite_junction_is_an_error(self):
        P, parts = self.valid_source()
        with mock.patch.object(th, "dissipation", return_value=(P, 12.0, mock.Mock(parts={}))), \
                mock.patch.object(th, "board_parts", return_value=parts), \
                mock.patch.object(th, "solve", return_value=(np.array([[30.0]]), (10.0, 10.0))), \
                mock.patch.object(th, "junctions", return_value=[("X", "test", 1.0, 0, np.nan, np.nan, 125, None)]), \
                mock.patch.object(th.sys, "argv", ["thermal.py"]):
            with self.assertRaisesRegex(FloatingPointError, "non-finite result for X"):
                th.main()

    def test_outside_case_exits_nonzero(self):
        code = ("import thermal as th; th.W=168.0; th.CELL=68.5; "
                "th.solve({'X': 1.0}, {'X': (167.0, 168.1, 0.0, 1.0, 0)}, 0, 25)")
        run = subprocess.run([sys.executable, "-c", code], cwd=os.path.join(ROOT, "sim"),
                             capture_output=True, text=True)
        self.assertNotEqual(run.returncode, 0)
        self.assertIn("outside", run.stderr)

    def test_former_120mm_board_case_is_rejected(self):
        th.W = 120.0
        with self.assertRaisesRegex(ValueError, "outside"):
            th.solve(self.real_power, self.real_parts, 0, 25)


if __name__ == "__main__":
    unittest.main(verbosity=2)
