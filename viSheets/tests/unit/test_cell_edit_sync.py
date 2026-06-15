# -*- coding: utf-8 -*-
"""Unit tests: edit sync must not move grid or commit early."""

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


def _bad_dispatch(*args, **kwargs):
    cmd = args[2] if len(args) > 2 else ""
    if cmd in (".uno:GoLeft", ".uno:GoRight", ".uno:AcceptFormula"):
        raise AssertionError("must not dispatch %s during live edit" % cmd)
    return True


class EditSyncGuardTests(unittest.TestCase):
    def setUp(self):
        self.state = modes.ModeState()
        self.state.mode = modes.MODE_CELL_COMMAND
        self.state.edit_text = "hello"
        self.state.edit_cursor = 5
        self.ctx = mock.Mock()
        self.controller = mock.Mock()
        self.document = mock.Mock()

    @mock.patch("vi_cell_edit.u.dispatch", side_effect=_bad_dispatch)
    @mock.patch("vi_cell_edit.u.dispatch_enter_string", return_value=True)
    @mock.patch("vi_cell_edit._prepare_live_edit")
    @mock.patch("vi_cell_edit._ensure_edit_selection")
    def test_cell_command_h_sync_safe(self, _sel, _prepare, _enter, _dispatch):
        edit.handle_cell_command(
            self.ctx, self.controller, self.document, self.state, "h", 0, 0)
        self.assertEqual(self.state.edit_cursor, 4)

    @mock.patch("vi_cell_edit.u.dispatch", side_effect=_bad_dispatch)
    @mock.patch("vi_cell_edit.u.dispatch_enter_string", return_value=True)
    @mock.patch("vi_cell_edit._prepare_live_edit")
    @mock.patch("vi_cell_edit._ensure_edit_selection")
    def test_cell_command_f_ignored(self, _sel, _prepare, enter_string, _dispatch):
        edit.handle_cell_command(
            self.ctx, self.controller, self.document, self.state, "f", 0, 0)
        self.assertEqual(self.state.edit_text, "hello")
        enter_string.assert_not_called()


    @mock.patch("vi_cell_edit.u.dispatch")
    def test_prepare_live_edit_always_set_input_mode(self, dispatch):
        state = modes.ModeState()
        state.formula_ui_active = True
        ctx = mock.Mock()
        controller = mock.Mock()
        edit._prepare_live_edit(ctx, controller, state)
        calls = [c[0][2] for c in dispatch.call_args_list]
        self.assertIn(".uno:SetInputMode", calls)
        self.assertIn(".uno:FocusInputLine", calls)
        self.assertNotIn(".uno:InputLineVisible", calls)

    @mock.patch("vi_cell_edit._sync_edit")
    def test_enter_cell_command_from_insert_skips_sync(self, sync):
        state = modes.ModeState()
        state.mode = modes.MODE_INSERT
        state.edit_text = "hi"
        state.edit_cursor = 2
        state.edit_addr = mock.Mock()
        edit.enter_cell_command(
            mock.Mock(), mock.Mock(), mock.Mock(), state, from_insert=True)
        sync.assert_not_called()
        self.assertEqual(state.mode, modes.MODE_CELL_COMMAND)

    @mock.patch("vi_cell_edit._selection_drifted", return_value=False)
    @mock.patch("vi_cell_edit._sync_edit")
    def test_insert_accepts_space_key_code(self, sync, _drift):
        state = modes.ModeState()
        state.mode = modes.MODE_INSERT
        state.edit_text = "hi"
        state.edit_cursor = 2
        addr = mock.Mock()
        addr.Sheet = 0
        addr.Column = 0
        addr.Row = 0
        state.edit_addr = addr
        controller = mock.Mock()
        controller.getSelection.return_value = addr
        edit.handle_insert(
            mock.Mock(), controller, mock.Mock(), state, " ", u.KEY_SPACE, 0)
        self.assertEqual(state.edit_text, "hi ")
        self.assertEqual(state.edit_cursor, 3)

    def test_stale_insert_abandoned_when_selection_moves(self):
        state = modes.ModeState()
        state.mode = modes.MODE_INSERT
        state.edit_text = "hi"
        state.edit_addr = mock.Mock()
        state.edit_addr.Sheet = 0
        state.edit_addr.Column = 0
        state.edit_addr.Row = 0
        controller = mock.Mock()
        moved = mock.Mock()
        moved.Sheet = 0
        moved.Column = 0
        moved.Row = 1
        controller.getSelection.return_value = moved
        handled = edit.handle_insert(
            mock.Mock(), controller, mock.Mock(), state, "x", ord("x"), 0)
        self.assertFalse(handled)
        self.assertEqual(state.mode, modes.MODE_COMMAND)
        self.assertIsNone(state.edit_addr)


if __name__ == "__main__":
    unittest.main()
