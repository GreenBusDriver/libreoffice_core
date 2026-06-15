# -*- coding: utf-8 -*-
"""Unit tests: formula reference pick and live formula sync."""

import os
import sys
import types
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

if "uno" not in sys.modules:
    _uno = types.ModuleType("uno")
    _uno.createUnoStruct = lambda name: mock.Mock()
    sys.modules["uno"] = _uno

import vi_modes as modes
import vi_cell_edit as edit
import vi_uno as u


class FormulaRefTests(unittest.TestCase):
    def test_formula_expects_reference(self):
        self.assertTrue(u.formula_expects_reference("=A1+"))
        self.assertTrue(u.formula_expects_reference("=SUM(A1,"))
        self.assertFalse(u.formula_expects_reference("=A1+B1"))
        self.assertFalse(u.formula_expects_reference("hello"))

    @mock.patch("vi_cell_edit._sync_edit")
    @mock.patch("vi_cell_edit._pull_live_formula", return_value=True)
    @mock.patch("vi_cell_edit.u.select_cell")
    def test_selection_pick_pulls_live_formula(self, _sel, _pull, sync):
        state = modes.ModeState()
        state.mode = modes.MODE_INSERT
        state.edit_text = "=A3+C4+"
        state.edit_cursor = len(state.edit_text)
        edit_addr = mock.Mock(Sheet=0, Column=0, Row=2)
        picked = mock.Mock(Sheet=0, Column=3, Row=5)
        state.edit_addr = edit_addr
        controller = mock.Mock()
        controller.getSelection.return_value = picked
        self.assertTrue(edit.on_selection_changed(
            mock.Mock(), controller, mock.Mock(), state))
        sync.assert_called_once()

    @mock.patch("vi_cell_edit._sync_edit")
    @mock.patch("vi_cell_edit._pull_live_formula", return_value=False)
    @mock.patch("vi_cell_edit.u.format_cell_ref", return_value="D6")
    @mock.patch("vi_cell_edit.u.select_cell")
    def test_selection_pick_appends_ref(self, _sel, _fmt, _pull, sync):
        state = modes.ModeState()
        state.mode = modes.MODE_CELL_COMMAND
        state.edit_text = "=A3+C4+"
        state.edit_cursor = len(state.edit_text)
        edit_addr = mock.Mock(Sheet=0, Column=0, Row=2)
        picked = mock.Mock(Sheet=0, Column=3, Row=5)
        state.edit_addr = edit_addr
        controller = mock.Mock()
        controller.getSelection.return_value = picked
        edit.on_selection_changed(
            mock.Mock(), controller, mock.Mock(), state)
        self.assertEqual(state.edit_text, "=A3+C4+D6")
        sync.assert_called_once()

    @mock.patch("vi_cell_edit._sync_edit", return_value=True)
    def test_formula_edit_not_stale_on_selection_move(self, sync):
        state = modes.ModeState()
        state.mode = modes.MODE_INSERT
        state.edit_text = "=A3+"
        state.edit_addr = mock.Mock(Sheet=0, Column=0, Row=2)
        controller = mock.Mock()
        moved = mock.Mock(Sheet=0, Column=3, Row=5)
        controller.getSelection.return_value = moved
        handled = edit.handle_insert(
            mock.Mock(), controller, mock.Mock(), state, "+", u.KEY_ADD, 0)
        self.assertTrue(handled)
        self.assertEqual(state.mode, modes.MODE_INSERT)
        sync.assert_called_once()


if __name__ == "__main__":
    unittest.main()
