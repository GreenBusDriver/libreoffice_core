# -*- coding: utf-8 -*-
"""Unit tests for CellCommand editing helpers."""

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


class WordMotionTests(unittest.TestCase):
    def test_word_end(self):
        self.assertEqual(edit._word_end("hello world", 0), 6)
        self.assertEqual(edit._word_end("hello world", 6), 11)

    def test_word_start(self):
        self.assertEqual(edit._word_start("hello world", 11), 6)
        self.assertEqual(edit._word_start("hello world", 0), 0)


class CellCommandKeyTests(unittest.TestCase):
    def setUp(self):
        self.state = modes.ModeState()
        self.state.mode = modes.MODE_CELL_COMMAND
        self.state.edit_text = "hello world"
        self.state.edit_cursor = 0
        self.ctx = mock.Mock()
        self.controller = mock.Mock()

    @mock.patch("vi_cell_edit._sync_edit")
    def test_w_moves_to_next_word(self, sync):
        edit.handle_cell_command(
            self.ctx, self.controller, mock.Mock(), self.state, "w", 0, 0)
        self.assertEqual(self.state.edit_cursor, 6)
        sync.assert_called_once()

    @mock.patch("vi_cell_edit._sync_edit")
    def test_dd_clears_content(self, sync):
        self.state.pending_command = "d"
        edit.handle_cell_command(
            self.ctx, self.controller, mock.Mock(), self.state, "d", 0, 0)
        self.assertEqual(self.state.edit_text, "")
        self.assertEqual(self.state.edit_cursor, 0)

    @mock.patch("vi_cell_edit._sync_edit")
    def test_dw_deletes_word(self, sync):
        self.state.pending_command = "d"
        edit.handle_cell_command(
            self.ctx, self.controller, mock.Mock(), self.state, "w", 0, 0)
        self.assertEqual(self.state.edit_text, "world")
        self.assertEqual(self.state.edit_cursor, 0)

    @mock.patch("vi_cell_edit._sync_edit")
    def test_r_replaces_char(self, sync):
        self.state.pending_command = "r"
        edit.handle_cell_command(
            self.ctx, self.controller, mock.Mock(), self.state,
            "x", 0, u.MOD_SHIFT)
        self.assertEqual(self.state.edit_text, "Xello world")

    @mock.patch("vi_cell_edit._sync_edit")
    def test_unknown_char_ignored(self, sync):
        edit.handle_cell_command(
            self.ctx, self.controller, mock.Mock(), self.state, "f", 0, 0)
        self.assertEqual(self.state.edit_text, "hello world")
        sync.assert_not_called()


if __name__ == "__main__":
    unittest.main()
