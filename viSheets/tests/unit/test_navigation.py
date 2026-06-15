# -*- coding: utf-8 -*-
"""Unit tests for count-prefixed navigation."""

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
import vi_navigation as nav


class NavCountTests(unittest.TestCase):
    @mock.patch("vi_navigation.move")
    def test_motion_consumes_repeat_count(self, move):
        state = modes.ModeState()
        state.repeat_count = 3
        ctx = mock.Mock()
        controller = mock.Mock()
        ok = nav.handle_motion(ctx, controller, state, "j", 521, visual=False)
        self.assertTrue(ok)
        move.assert_called_once_with(ctx, controller, ".uno:GoDown", 3)
        self.assertIsNone(state.repeat_count)


if __name__ == "__main__":
    unittest.main()
