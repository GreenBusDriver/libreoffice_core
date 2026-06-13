# -*- coding: utf-8 -*-
"""Unit tests for viSheets mode state (no LibreOffice)."""

import sys
import os
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import vi_modes as modes


class ModeStateTests(unittest.TestCase):
    def test_default_mode(self):
        s = modes.ModeState()
        self.assertEqual(s.mode, modes.MODE_COMMAND)

    def test_count_default(self):
        s = modes.ModeState()
        self.assertEqual(s.count(), 1)
        s.repeat_count = 3
        self.assertEqual(s.consume_count(), 3)
        self.assertIsNone(s.repeat_count)

    def test_clear_pending(self):
        s = modes.ModeState()
        s.pending_command = "d"
        s.clear_pending()
        self.assertIsNone(s.pending_command)


class ModeLabelTests(unittest.TestCase):
    def test_labels(self):
        self.assertEqual(modes.mode_label(modes.MODE_VISUAL), "VISUAL")


if __name__ == "__main__":
    unittest.main()
