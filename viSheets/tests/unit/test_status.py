# -*- coding: utf-8 -*-
"""Unit tests for status line formatting."""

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
import vi_status as status


class StatusTextTests(unittest.TestCase):
    def test_command_mode(self):
        state = modes.ModeState()
        self.assertEqual(status.status_text(state), "CMD")

    def test_cell_mode_shows_cursor(self):
        state = modes.ModeState()
        state.mode = modes.MODE_CELL_COMMAND
        state.edit_text = "hello"
        state.edit_cursor = 2
        line = status.status_text(state)
        self.assertIn("cur 2/5", line)
        self.assertIn("he|llo", line)

    def test_insert_mode_shows_cell_and_cursor(self):
        state = modes.ModeState()
        state.mode = modes.MODE_INSERT
        state.edit_text = "abc"
        state.edit_cursor = 1
        import uno
        addr = uno.createUnoStruct("com.sun.star.table.CellAddress")
        addr.Sheet = 0
        addr.Column = 1
        addr.Row = 1
        state.edit_addr = addr
        line = status.status_text(state)
        self.assertIn("INS", line)
        self.assertIn("@B2", line)
        self.assertIn("cur 1/3", line)
        self.assertIn("a|bc", line)

    def test_cursor_preview(self):
        self.assertEqual(status._cursor_preview("abc", 1), "a|bc")


class SyncEditTests(unittest.TestCase):
    @mock.patch("vi_cell_edit.u.dispatch")
    @mock.patch("vi_cell_edit.u.dispatch_enter_string")
    @mock.patch("vi_cell_edit._prepare_live_edit")
    @mock.patch("vi_cell_edit._ensure_edit_selection")
    def test_live_sync_does_not_accept_or_go_left(
            self, _sel, _begin, enter_string, dispatch):
        import vi_cell_edit as edit
        state = modes.ModeState()
        state.edit_text = "hi"
        enter_string.return_value = True
        edit._sync_edit(mock.Mock(), mock.Mock(), mock.Mock(), state, commit=False)
        enter_string.assert_called_once()
        self.assertFalse(enter_string.call_args[1].get("commit", True))
        dispatch.assert_not_called()


if __name__ == "__main__":
    unittest.main()
