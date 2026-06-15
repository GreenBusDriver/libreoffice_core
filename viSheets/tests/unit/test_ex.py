# -*- coding: utf-8 -*-
"""Unit tests for ex command line (no LibreOffice)."""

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
import vi_ex as ex


class ExModeTests(unittest.TestCase):
    def setUp(self):
        self.state = modes.ModeState()
        self.ctx = mock.Mock()
        self.controller = mock.Mock()
        self.document = mock.Mock()
        self.desktop = mock.Mock()

    def test_enter_sets_ex_mode(self):
        ex.enter(self.state)
        self.assertEqual(self.state.mode, modes.MODE_VIM_COMMAND)
        self.assertEqual(self.state.command_buffer, ":")

    @mock.patch("vi_ex.u.is_escape", return_value=True)
    def test_escape_returns_to_command(self, _esc):
        ex.enter(self.state)
        self.assertTrue(
            ex.handle_key(
                self.ctx, self.controller, self.document, self.desktop,
                self.state, "", 1281, 0))
        self.assertEqual(self.state.mode, modes.MODE_COMMAND)
        self.assertEqual(self.state.command_buffer, "")

    @mock.patch("vi_ex.execute")
    @mock.patch("vi_ex.u.is_return", return_value=True)
    def test_return_executes_and_leaves_ex(self, _ret, execute):
        ex.enter(self.state)
        self.state.command_buffer = ":w"
        self.assertTrue(
            ex.handle_key(
                self.ctx, self.controller, self.document, self.desktop,
                self.state, "", 1280, 0))
        execute.assert_called_once_with(
            self.ctx, self.controller, self.document, self.desktop,
            self.state, ":w")
        self.assertEqual(self.state.mode, modes.MODE_COMMAND)

    @mock.patch("vi_ex.u.dispatch", return_value=True)
    def test_execute_save(self, dispatch):
        ex.execute(self.ctx, self.controller, self.document, self.desktop,
                   self.state, ":w")
        dispatch.assert_called_once_with(
            self.ctx, self.controller, ".uno:Save")

    @mock.patch("vi_ex.u.dispatch", return_value=True)
    def test_execute_save_as_with_path(self, dispatch):
        ex.execute(self.ctx, self.controller, self.document, self.desktop,
                   self.state, ":w /tmp/out.ods")
        dispatch.assert_called_once_with(
            self.ctx, self.controller, ".uno:SaveAs")

    @mock.patch("vi_ex.u.dispatch", return_value=True)
    def test_execute_quit(self, dispatch):
        ex.execute(self.ctx, self.controller, self.document, self.desktop,
                   self.state, ":q")
        dispatch.assert_called_once_with(
            self.ctx, self.controller, ".uno:CloseDoc")

    @mock.patch("vi_ex.u.dispatch", return_value=True)
    def test_execute_quit_bang(self, dispatch):
        ex.execute(self.ctx, self.controller, self.document, self.desktop,
                   self.state, ":q!")
        dispatch.assert_called_once_with(
            self.ctx, self.controller, ".uno:CloseDoc")

    @mock.patch("vi_ex.u.dispatch", return_value=True)
    def test_execute_wq(self, dispatch):
        ex.execute(self.ctx, self.controller, self.document, self.desktop,
                   self.state, ":wq")
        self.assertEqual(dispatch.call_count, 2)
        dispatch.assert_any_call(self.ctx, self.controller, ".uno:Save")
        dispatch.assert_any_call(self.ctx, self.controller, ".uno:CloseDoc")

    @mock.patch("vi_ex.u.dispatch", return_value=True)
    def test_execute_edit(self, dispatch):
        ex.execute(self.ctx, self.controller, self.document, self.desktop,
                   self.state, ":e")
        dispatch.assert_called_once_with(
            self.ctx, self.controller, ".uno:Open")


class UndoCommandTests(unittest.TestCase):
    @mock.patch("vi_commands.u.dispatch", return_value=True)
    @mock.patch("vi_commands.nav.handle_motion", return_value=False)
    def test_u_dispatches_undo(self, _nav, dispatch):
        import vi_commands as commands
        state = modes.ModeState()
        ctx = controller = document = desktop = mock.Mock()
        self.assertTrue(
            commands.handle_command(
                ctx, controller, document, desktop, state, "u", 0, 0))
        dispatch.assert_called_once_with(ctx, controller, ".uno:Undo")


if __name__ == "__main__":
    unittest.main()
