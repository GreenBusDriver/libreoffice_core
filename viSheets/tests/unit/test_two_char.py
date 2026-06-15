# -*- coding: utf-8 -*-
"""Unit tests for two-char command routing (no LibreOffice)."""

import os
import sys
import types
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

# Stub pyuno for imports that chain through vi_uno.
if "uno" not in sys.modules:
    _uno = types.ModuleType("uno")
    _uno.createUnoStruct = lambda name: mock.Mock()
    sys.modules["uno"] = _uno

import vi_modes as modes
import vi_commands as commands


class TwoCharRoutingTests(unittest.TestCase):
    def _state(self):
        s = modes.ModeState()
        s.pending_command = "d"
        s.repeat_count = 1
        return s

    @mock.patch("vi_commands.cut_rows")
    def test_dr_cuts_row(self, cut_rows):
        state = self._state()
        ctx = controller = document = mock.Mock()
        controller.getSelection.return_value = mock.Mock()
        with mock.patch("vi_commands.u.cell_address") as ca:
            ca.return_value = mock.Mock(Sheet=0, Column=0, Row=2)
            self.assertTrue(
                commands.handle_two_char(ctx, controller, document, state, "r", 0))
        cut_rows.assert_called_once()
        self.assertIsNone(state.pending_command)

    @mock.patch("vi_commands.cut_cell")
    def test_dd_cuts_cell(self, cut_cell):
        state = self._state()
        ctx = controller = document = mock.Mock()
        with mock.patch("vi_commands.u.cell_address") as ca:
            ca.return_value = mock.Mock(Sheet=0, Column=0, Row=2)
            self.assertTrue(
                commands.handle_two_char(ctx, controller, document, state, "d", 0))
        cut_cell.assert_called_once()
        self.assertEqual(state.mode, modes.MODE_COMMAND)

    @mock.patch("vi_commands.copy_cell")
    def test_yy_copies_cell(self, copy_cell):
        state = modes.ModeState()
        state.pending_command = "y"
        ctx = controller = document = mock.Mock()
        with mock.patch("vi_commands.u.cell_address") as ca:
            ca.return_value = mock.Mock(Sheet=0, Column=0, Row=2)
            self.assertTrue(
                commands.handle_two_char(ctx, controller, document, state, "y", 0))
        copy_cell.assert_called_once()

    @mock.patch("vi_commands.copy_rows")
    def test_yr_yanks_row(self, copy_rows):
        state = modes.ModeState()
        state.pending_command = "y"
        ctx = controller = document = mock.Mock()
        with mock.patch("vi_commands.u.cell_address") as ca:
            ca.return_value = mock.Mock(Sheet=0, Column=0, Row=2)
            self.assertTrue(
                commands.handle_two_char(ctx, controller, document, state, "r", 0))
        copy_rows.assert_called_once()

    @mock.patch("vi_commands.copy_cols")
    def test_yc_yanks_col(self, copy_cols):
        state = modes.ModeState()
        state.pending_command = "y"
        ctx = controller = document = mock.Mock()
        with mock.patch("vi_commands.u.cell_address") as ca:
            ca.return_value = mock.Mock(Sheet=0, Column=1, Row=2)
            self.assertTrue(
                commands.handle_two_char(ctx, controller, document, state, "c", 0))
        copy_cols.assert_called_once()

    def test_d_other_noop(self):
        state = self._state()
        ctx = controller = document = mock.Mock()
        with mock.patch("vi_commands.u.cell_address") as ca:
            ca.return_value = mock.Mock(Sheet=0, Column=0, Row=0)
            self.assertTrue(
                commands.handle_two_char(ctx, controller, document, state, "x", 0))
        self.assertIsNone(state.pending_command)


if __name__ == "__main__":
    unittest.main()
