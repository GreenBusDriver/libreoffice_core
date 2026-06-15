# -*- coding: utf-8 -*-
"""Unit tests for GUI-style UNO key normalization (no LibreOffice)."""

import os
import sys
import types
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

if "uno" not in sys.modules:
    _uno = types.ModuleType("uno")

    def _create_uno_struct(name):
        return mock.Mock()

    _uno.createUnoStruct = _create_uno_struct
    sys.modules["uno"] = _uno

import vi_uno as u


class LetterKeyCodeTests(unittest.TestCase):
    def test_j_is_521(self):
        self.assertEqual(u.letter_key_code("j"), 521)
        self.assertEqual(u.letter_key_code("J"), 521)

    def test_a_is_512(self):
        self.assertEqual(u.letter_key_code("a"), 512)


class LetterFromKeyCodeTests(unittest.TestCase):
    def test_awt_j(self):
        self.assertEqual(u.letter_from_key_code(521), "j")

    def test_ascii_fallback(self):
        self.assertEqual(u.letter_from_key_code(106), "j")

    def test_awt_num3(self):
        self.assertEqual(u.digit_from_key_code(259), "3")


class EventKeyTests(unittest.TestCase):
    def test_gui_style_j(self):
        class E(object):
            KeyCode = 521
            KeyChar = ""
            Modifiers = 0

        ch, code, mod = u.event_key(E())
        self.assertEqual(ch, "j")
        self.assertEqual(code, 521)
        self.assertEqual(mod, 0)

    def test_ascii_style_j(self):
        class E(object):
            KeyCode = 106
            KeyChar = "j"
            Modifiers = 0

        ch, code, mod = u.event_key(E())
        self.assertEqual(ch, "j")
        self.assertEqual(code, 106)


    def test_awt_space(self):
        self.assertEqual(u.char_from_key_code(1284), " ")
        self.assertEqual(u.letter_from_key_code(1284), " ")

    def test_awt_equal(self):
        self.assertEqual(u.char_from_key_code(u.KEY_EQUAL), "=")
        self.assertEqual(u.typing_char("", u.KEY_EQUAL), "=")

    def test_gui_style_equal(self):
        class E(object):
            KeyCode = u.KEY_EQUAL
            KeyChar = ""
            Modifiers = 0

        ch, code, mod = u.event_key(E())
        self.assertEqual(ch, "=")
        self.assertEqual(code, u.KEY_EQUAL)

    def test_gui_style_space(self):
        class E(object):
            KeyCode = 1284
            KeyChar = ""
            Modifiers = 0

        ch, code, mod = u.event_key(E())
        self.assertEqual(ch, " ")
        self.assertEqual(code, 1284)


    def test_gui_style_num3(self):
        class E(object):
            KeyCode = 259
            KeyChar = ""
            Modifiers = 0

        ch, code, mod = u.event_key(E())
        self.assertEqual(ch, "3")
        self.assertEqual(code, 259)


class FormulaEditTextTests(unittest.TestCase):
    def test_adds_leading_equals(self):
        self.assertEqual(u.formula_edit_text("SUM(A1)"), "=SUM(A1)")

    def test_keeps_single_equals(self):
        self.assertEqual(u.formula_edit_text("=SUM(A1)"), "=SUM(A1)")

    def test_no_double_equals(self):
        self.assertEqual(u.formula_edit_text("==SUM(A1)"), "=SUM(A1)")


if __name__ == "__main__":
    unittest.main()
