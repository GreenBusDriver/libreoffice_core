# -*- coding: utf-8 -*-
"""Internal yank buffer and programmatic paste (avoids LO row-insert paste errors)."""

from __future__ import print_function

import vi_log as log
import vi_uno as u

YANK_CELL = "cell"
YANK_ROW = "row"
YANK_COL = "col"
YANK_BLOCK = "block"


class YankBuffer(object):
    def __init__(self, kind, sheet, data):
        self.kind = kind
        self.sheet = int(sheet)
        self.data = data


def _set_cell_text(sheet, col, row, text):
    cell = sheet.getCellByPosition(int(col), int(row))
    if text and str(text).startswith("="):
        cell.setFormula(str(text)[1:])
    else:
        cell.setString("" if text is None else str(text))


def _trim_trailing_empty(cells):
    while cells and cells[-1] == "":
        cells.pop()
    return cells


def _row_strings(document, addr, count):
    sheet = document.Sheets.getByIndex(int(addr.Sheet))
    last_col = u.sheet_used_end_col(sheet)
    rows = []
    for r in range(int(addr.Row), int(addr.Row) + int(count)):
        cells = []
        for c in range(last_col + 1):
            a = u.copy_addr(addr)
            a.Column = c
            a.Row = r
            cells.append(u.cell_text(document, a))
        rows.append(_trim_trailing_empty(cells))
    return rows


def _col_strings(document, addr, count):
    sheet = document.Sheets.getByIndex(int(addr.Sheet))
    last_row = u.sheet_used_end_row(sheet)
    cols = []
    for c in range(int(addr.Column), int(addr.Column) + int(count)):
        cells = []
        for r in range(last_row + 1):
            a = u.copy_addr(addr)
            a.Column = c
            a.Row = r
            cells.append(u.cell_text(document, a))
        cols.append(_trim_trailing_empty(cells))
    return cols


def capture_cell(document, addr):
    return YankBuffer(YANK_CELL, addr.Sheet, u.cell_text(document, addr))


def capture_row(document, addr, count=1):
    return YankBuffer(YANK_ROW, addr.Sheet, _row_strings(document, addr, count))


def capture_col(document, addr, count=1):
    return YankBuffer(YANK_COL, addr.Sheet, _col_strings(document, addr, count))


def _block_strings(document, rng):
    rows = []
    sheet = document.Sheets.getByIndex(int(rng.Sheet))
    for r in range(int(rng.StartRow), int(rng.EndRow) + 1):
        cells = []
        for c in range(int(rng.StartColumn), int(rng.EndColumn) + 1):
            addr = u.cell_address(sheet.getCellByPosition(c, r))
            cells.append(u.cell_text(document, addr))
        rows.append(cells)
    return rows


def capture_block(document, rng):
    return YankBuffer(YANK_BLOCK, rng.Sheet, _block_strings(document, rng))


def _paste_rows(sheet, addr, rows):
    n = len(rows)
    if n <= 0:
        return
    sheet.Rows.insertByIndex(int(addr.Row), n)
    for ri, row in enumerate(rows):
        for ci, text in enumerate(row):
            _set_cell_text(sheet, ci, int(addr.Row) + ri, text)


def _paste_cols(sheet, addr, cols):
    n = len(cols)
    if n <= 0:
        return
    sheet.Columns.insertByIndex(int(addr.Column), n)
    for ci, col in enumerate(cols):
        for ri, text in enumerate(col):
            _set_cell_text(sheet, int(addr.Column) + ci, ri, text)


def _paste_block(sheet, addr, block):
    for ri, row in enumerate(block):
        for ci, text in enumerate(row):
            _set_cell_text(
                sheet, int(addr.Column) + ci, int(addr.Row) + ri, text)


def paste(document, addr, yank):
    if yank is None or addr is None:
        return False
    sheet = document.Sheets.getByIndex(int(addr.Sheet))
    with u.undo_context(document, "viSheets paste"):
        if yank.kind == YANK_CELL:
            _set_cell_text(sheet, addr.Column, addr.Row, yank.data)
            log.info("yank", "paste cell -> %s" % u.format_addr(addr))
            return True
        if yank.kind == YANK_BLOCK:
            _paste_block(sheet, addr, yank.data)
            log.info(
                "yank",
                "paste block %dx%d -> %s"
                % (
                    len(yank.data[0]) if yank.data else 0,
                    len(yank.data),
                    u.format_addr(addr),
                ))
            return True
        if yank.kind == YANK_ROW:
            _paste_rows(sheet, addr, yank.data)
            log.info("yank", "paste row x%d -> %s (inserted)" % (
                len(yank.data), u.format_addr(addr)))
            return True
        if yank.kind == YANK_COL:
            _paste_cols(sheet, addr, yank.data)
            log.info("yank", "paste col x%d -> %s (inserted)" % (
                len(yank.data), u.format_addr(addr)))
            return True
    return False
