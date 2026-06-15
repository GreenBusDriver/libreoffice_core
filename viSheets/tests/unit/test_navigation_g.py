# -*- coding: utf-8 -*-
"""Unit tests for g/G navigation."""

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
import vi_commands as commands
import vi_uno as u


class GNavigationTests(unittest.TestCase):
    @mock.patch("vi_commands.nav.go_a1")
    @mock.patch("vi_commands.nav.go_bottom")
    @mock.patch("vi_commands.nav.go_top")
    @mock.patch("vi_commands.process_pending")
    def test_one_g_jumps_a1(self, _pending, go_top, go_bottom, go_a1):
        state = modes.ModeState()
        state.repeat_count = 1
        ctx = mock.Mock()
        controller = mock.Mock()
        document = mock.Mock()
        commands.handle_command(
            ctx, controller, document, mock.Mock(), state,
            "g", 518, u.MOD_SHIFT)
        go_a1.assert_called_once()
        go_bottom.assert_not_called()
        go_top.assert_not_called()

    @mock.patch("vi_commands.nav.go_a1")
    @mock.patch("vi_commands.nav.go_bottom")
    @mock.patch("vi_commands.nav.go_top")
    @mock.patch("vi_commands.process_pending")
    def test_g_without_shift_goes_top(self, _pending, go_top, go_bottom, go_a1):
        state = modes.ModeState()
        ctx = mock.Mock()
        controller = mock.Mock()
        document = mock.Mock()
        commands.handle_command(
            ctx, controller, document, mock.Mock(), state, "g", 518, 0)
        go_top.assert_called_once()
        go_bottom.assert_not_called()
        go_a1.assert_not_called()

    @mock.patch("vi_commands.nav.go_a1")
    @mock.patch("vi_commands.nav.go_bottom")
    @mock.patch("vi_commands.nav.go_top")
    @mock.patch("vi_commands.process_pending")
    def test_G_without_count_goes_bottom(self, _pending, go_top, go_bottom, go_a1):
        state = modes.ModeState()
        ctx = mock.Mock()
        controller = mock.Mock()
        document = mock.Mock()
        commands.handle_command(
            ctx, controller, document, mock.Mock(), state,
            "g", 518, u.MOD_SHIFT)
        go_bottom.assert_called_once()
        go_a1.assert_not_called()
        go_top.assert_not_called()


if __name__ == "__main__":
    unittest.main()
