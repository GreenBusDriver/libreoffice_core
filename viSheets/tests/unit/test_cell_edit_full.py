# -*- coding: utf-8 -*-
"""Full unit coverage for Insert and CellCommand editing."""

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


class CellCommandBase(unittest.TestCase):
    def setUp(self):
        self.state = modes.ModeState()
        self.state.mode = modes.MODE_CELL_COMMAND
        self.state.edit_text = "hello world"
        self.state.edit_cursor = 5
        self.ctx = mock.Mock()
        self.controller = mock.Mock()
        self.document = mock.Mock()

    @mock.patch("vi_cell_edit._sync_edit")
    def test_h_moves_left(self, sync):
        edit.handle_cell_command(
            self.ctx, self.controller, self.document, self.state, "h", 0, 0)
        self.assertEqual(self.state.edit_cursor, 4)
        sync.assert_called_once()

    @mock.patch("vi_cell_edit._sync_edit")
    def test_l_moves_right(self, sync):
        edit.handle_cell_command(
            self.ctx, self.controller, self.document, self.state, "l", 0, 0)
        self.assertEqual(self.state.edit_cursor, 6)
        sync.assert_called_once()

    @mock.patch("vi_cell_edit._sync_edit")
    def test_jk_noop(self, sync):
        edit.handle_cell_command(
            self.ctx, self.controller, self.document, self.state, "j", 0, 0)
        edit.handle_cell_command(
            self.ctx, self.controller, self.document, self.state, "k", 0, 0)
        self.assertEqual(self.state.edit_cursor, 5)
        sync.assert_not_called()

    @mock.patch("vi_cell_edit._sync_edit")
    def test_zero_moves_to_start(self, sync):
        edit.handle_cell_command(
            self.ctx, self.controller, self.document, self.state, "0", 0, 0)
        self.assertEqual(self.state.edit_cursor, 0)

    @mock.patch("vi_cell_edit._sync_edit")
    def test_dollar_moves_to_end(self, sync):
        edit.handle_cell_command(
            self.ctx, self.controller, self.document, self.state, "$", 0, 0)
        self.assertEqual(self.state.edit_cursor, 11)

    @mock.patch("vi_cell_edit._sync_edit")
    def test_b_moves_to_word_start(self, sync):
        edit.handle_cell_command(
            self.ctx, self.controller, self.document, self.state, "b", 0, 0)
        self.assertEqual(self.state.edit_cursor, 0)

    @mock.patch("vi_cell_edit._sync_edit")
    def test_w_moves_to_next_word(self, sync):
        self.state.edit_cursor = 0
        edit.handle_cell_command(
            self.ctx, self.controller, self.document, self.state, "w", 0, 0)
        self.assertEqual(self.state.edit_cursor, 6)

    @mock.patch("vi_cell_edit._sync_edit")
    def test_x_deletes_under(self, sync):
        self.state.edit_cursor = 4
        edit.handle_cell_command(
            self.ctx, self.controller, self.document, self.state, "x", 0, 0)
        self.assertEqual(self.state.edit_text, "hell world")
        self.assertEqual(self.state.edit_cursor, 4)

    @mock.patch("vi_cell_edit._sync_edit")
    def test_X_deletes_before(self, sync):
        self.state.edit_cursor = 5
        edit.handle_cell_command(
            self.ctx, self.controller, self.document, self.state,
            "x", 0, u.MOD_SHIFT)
        self.assertEqual(self.state.edit_text, "hell world")
        self.assertEqual(self.state.edit_cursor, 4)

    @mock.patch("vi_cell_edit._sync_edit")
    def test_i_keeps_cursor(self, sync):
        edit.handle_cell_command(
            self.ctx, self.controller, self.document, self.state, "i", 0, 0)
        self.assertEqual(self.state.mode, modes.MODE_INSERT)
        self.assertEqual(self.state.edit_cursor, 5)
        self.state.mode = modes.MODE_CELL_COMMAND
        edit.handle_cell_command(
            self.ctx, self.controller, self.document, self.state,
            "x", 0, u.MOD_SHIFT)
        self.assertEqual(self.state.edit_text, "hell world")
        self.assertEqual(self.state.edit_cursor, 4)

    @mock.patch("vi_cell_edit._sync_edit")
    def test_i_enters_insert_at_start(self, sync):
        self.state.edit_cursor = 5
        edit.handle_cell_command(
            self.ctx, self.controller, self.document, self.state, "i", 0, 0)
        self.assertEqual(self.state.mode, modes.MODE_INSERT)
        self.assertEqual(self.state.edit_cursor, 5)

    @mock.patch("vi_cell_edit._sync_edit")
    def test_cell_command_printable_inserts(self, sync):
        self.state.edit_text = "hello"
        self.state.edit_cursor = 2
        edit.handle_cell_command(
            self.ctx, self.controller, self.document, self.state, "z", 0, 0)
        self.assertEqual(self.state.edit_text, "hezllo")
        self.assertEqual(self.state.edit_cursor, 3)
        self.assertEqual(self.state.mode, modes.MODE_INSERT)
        sync.assert_called_once()

    @mock.patch("vi_cell_edit._sync_edit")
    def test_cell_command_h_still_moves(self, sync):
        self.state.edit_cursor = 2
        edit.handle_cell_command(
            self.ctx, self.controller, self.document, self.state, "h", 0, 0)
        self.assertEqual(self.state.edit_cursor, 1)
        self.assertEqual(self.state.mode, modes.MODE_CELL_COMMAND)

    @mock.patch("vi_cell_edit._sync_edit")
    def test_a_enters_insert_after_cursor(self, sync):
        edit.handle_cell_command(
            self.ctx, self.controller, self.document, self.state, "a", 0, 0)
        self.assertEqual(self.state.mode, modes.MODE_INSERT)
        self.assertEqual(self.state.edit_cursor, 6)

    @mock.patch("vi_cell_edit._sync_edit")
    def test_I_moves_to_start_then_insert(self, sync):
        edit.handle_cell_command(
            self.ctx, self.controller, self.document, self.state,
            "i", 0, u.MOD_SHIFT)
        self.assertEqual(self.state.mode, modes.MODE_INSERT)
        self.assertEqual(self.state.edit_cursor, 0)

    @mock.patch("vi_cell_edit._sync_edit")
    def test_A_moves_to_end_then_insert(self, sync):
        edit.handle_cell_command(
            self.ctx, self.controller, self.document, self.state,
            "a", 0, u.MOD_SHIFT)
        self.assertEqual(self.state.mode, modes.MODE_INSERT)
        self.assertEqual(self.state.edit_cursor, 11)

    @mock.patch("vi_cell_edit._sync_edit")
    def test_cell_command_equal_from_awt_key(self, sync):
        self.state.edit_text = ""
        self.state.edit_cursor = 0
        edit.handle_cell_command(
            self.ctx, self.controller, self.document, self.state, "", u.KEY_EQUAL, 0)
        self.assertEqual(self.state.edit_text, "=")
        self.assertEqual(self.state.mode, modes.MODE_INSERT)
        sync.assert_called_once()

    @mock.patch("vi_cell_edit.commit_cell")
    def test_escape_commits(self, commit):
        edit.handle_cell_command(
            self.ctx, self.controller, self.document, self.state, "", 1281, 0)
        commit.assert_called_once_with(
            self.ctx, self.controller, self.document, self.state, move_down=False)


class InsertModeTests(unittest.TestCase):
    @mock.patch("vi_cell_edit._sync_edit")
    @mock.patch("vi_cell_edit._insert_char")
    def test_printable_inserts(self, insert_char, sync):
        state = modes.ModeState()
        state.mode = modes.MODE_INSERT
        edit.handle_insert(
            mock.Mock(), mock.Mock(), mock.Mock(), state, "z", ord("z"), 0)
        insert_char.assert_called_once_with(state, "z")
        sync.assert_called_once()

    @mock.patch("vi_cell_edit._sync_edit")
    def test_insert_backspace(self, sync):
        state = modes.ModeState()
        state.mode = modes.MODE_INSERT
        state.edit_text = "abc"
        state.edit_cursor = 3
        edit.handle_insert(
            mock.Mock(), mock.Mock(), mock.Mock(), state, "", u.KEY_BACKSPACE, 0)
        self.assertEqual(state.edit_text, "ab")
        self.assertEqual(state.edit_cursor, 2)
        sync.assert_called_once()

    @mock.patch("vi_cell_edit._sync_edit")
    def test_insert_equal_awt_key(self, sync):
        state = modes.ModeState()
        state.mode = modes.MODE_INSERT
        state.edit_text = ""
        state.edit_cursor = 0
        edit.handle_insert(
            mock.Mock(), mock.Mock(), mock.Mock(), state, "", u.KEY_EQUAL, 0)
        self.assertEqual(state.edit_text, "=")
        sync.assert_called_once()

    @mock.patch("vi_cell_edit.enter_cell_command")
    def test_escape_with_text_goes_cell_command(self, enter_cell):
        state = modes.ModeState()
        state.mode = modes.MODE_INSERT
        state.edit_text = "hi"
        edit.handle_insert(
            mock.Mock(), mock.Mock(), mock.Mock(), state, "", 1281, 0)
        enter_cell.assert_called_once()

    @mock.patch("vi_cell_edit.commit_cell")
    def test_enter_commits_and_moves_down(self, commit):
        state = modes.ModeState()
        state.mode = modes.MODE_INSERT
        edit.handle_insert(
            mock.Mock(), mock.Mock(), mock.Mock(), state, "", 1280, 0)
        commit.assert_called_once_with(
            mock.ANY, mock.ANY, mock.ANY, state, move_down=True)


if __name__ == "__main__":
    unittest.main()
