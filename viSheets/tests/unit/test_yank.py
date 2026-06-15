# -*- coding: utf-8 -*-
"""Unit tests for yank buffer paste (no LibreOffice)."""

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

import vi_yank as yank


class YankPasteTests(unittest.TestCase):
    @mock.patch("vi_yank.u.sheet_used_end_row", return_value=2)
    @mock.patch("vi_yank.u.cell_text", return_value="x")
    @mock.patch("vi_yank.u.copy_addr", side_effect=lambda a: mock.Mock(
        Sheet=getattr(a, "Sheet", 0),
        Column=getattr(a, "Column", 0),
        Row=getattr(a, "Row", 0)))
    def test_col_capture_uses_used_rows(self, _copy, _text, _end_row):
        doc = mock.Mock()
        doc.Sheets.getByIndex.return_value = mock.Mock()
        addr = mock.Mock(Sheet=0, Column=1, Row=4)
        cols = yank._col_strings(doc, addr, 1)
        self.assertEqual(len(cols), 1)
        self.assertEqual(len(cols[0]), 3)
        self.assertEqual(_text.call_count, 3)

    def test_paste_cell(self):
        sheet = mock.Mock()
        cell = mock.Mock()
        sheet.getCellByPosition.return_value = cell
        doc = mock.Mock()
        doc.Sheets.getByIndex.return_value = sheet
        addr = mock.Mock(Sheet=0, Column=1, Row=2)
        buf = yank.YankBuffer(yank.YANK_CELL, 0, "hello")
        with mock.patch("vi_yank.u.undo_context") as undo_ctx:
            undo_ctx.return_value.__enter__ = mock.Mock(return_value=undo_ctx)
            undo_ctx.return_value.__exit__ = mock.Mock(return_value=False)
            self.assertTrue(yank.paste(doc, addr, buf))
        cell.setString.assert_called_once_with("hello")

    def test_paste_row(self):
        sheet = mock.Mock()
        rows = mock.Mock()
        cols = mock.Mock()
        sheet.Rows = rows
        sheet.Columns = cols
        doc = mock.Mock()
        doc.Sheets.getByIndex.return_value = sheet
        addr = mock.Mock(Sheet=0, Column=0, Row=1)
        buf = yank.YankBuffer(yank.YANK_ROW, 0, [["a", "b"], ["c", "d"]])
        with mock.patch("vi_yank.u.undo_context") as undo_ctx:
            undo_ctx.return_value.__enter__ = mock.Mock(return_value=undo_ctx)
            undo_ctx.return_value.__exit__ = mock.Mock(return_value=False)
            self.assertTrue(yank.paste(doc, addr, buf))
        rows.insertByIndex.assert_called_once_with(1, 2)
        self.assertEqual(sheet.getCellByPosition.call_count, 4)

    def test_paste_col(self):
        sheet = mock.Mock()
        rows = mock.Mock()
        cols = mock.Mock()
        sheet.Rows = rows
        sheet.Columns = cols
        doc = mock.Mock()
        doc.Sheets.getByIndex.return_value = sheet
        addr = mock.Mock(Sheet=0, Column=2, Row=0)
        buf = yank.YankBuffer(yank.YANK_COL, 0, [["a", "b"], ["c", "d"]])
        with mock.patch("vi_yank.u.undo_context") as undo_ctx:
            undo_ctx.return_value.__enter__ = mock.Mock(return_value=undo_ctx)
            undo_ctx.return_value.__exit__ = mock.Mock(return_value=False)
            self.assertTrue(yank.paste(doc, addr, buf))
        cols.insertByIndex.assert_called_once_with(2, 2)
        self.assertEqual(sheet.getCellByPosition.call_count, 4)

    @mock.patch("vi_yank.u.undo_context")
    def test_paste_block(self, undo_ctx):
        undo_ctx.return_value.__enter__ = mock.Mock(return_value=undo_ctx)
        undo_ctx.return_value.__exit__ = mock.Mock(return_value=False)
        sheet = mock.Mock()
        doc = mock.Mock()
        doc.Sheets.getByIndex.return_value = sheet
        addr = mock.Mock(Sheet=0, Column=1, Row=2)
        buf = yank.YankBuffer(
            yank.YANK_BLOCK, 0, [["a", "b"], ["c", "d"]])
        self.assertTrue(yank.paste(doc, addr, buf))
        self.assertEqual(sheet.getCellByPosition.call_count, 4)
        undo_ctx.assert_called_once_with(doc, "viSheets paste")


if __name__ == "__main__":
    unittest.main()
