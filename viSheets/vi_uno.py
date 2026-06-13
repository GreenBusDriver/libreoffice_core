# -*- coding: utf-8 -*-
"""UNO helpers for Calc dispatch and selection."""

from __future__ import print_function

import uno

import vi_log as log

CALC_DOC = "com.sun.star.sheet.SpreadsheetDocument"
SHEET_CELL = "com.sun.star.table.Cell"

KEY_RETURN = 1280
KEY_ESCAPE = 1281
KEY_F2 = 1282
KEY_BACKSPACE = 1283
KEY_DELETE = 1284
KEY_TAB = 1285

MOD_SHIFT = 1
MOD_CTRL = 2
MOD_ALT = 4


def uno_prop(name, value):
    from com.sun.star.beans import PropertyValue
    return PropertyValue(name, 0, value, 0)


def dispatch_props(extra=()):
    props = [uno_prop("SynchronMode", True)]
    props.extend(extra)
    return tuple(props)


def parse_uno_url(ctx, command):
    url = uno.createUnoStruct("com.sun.star.util.URL")
    url.Complete = command
    if ctx is None:
        return url
    try:
        smgr = ctx.ServiceManager
        transformer = smgr.createInstanceWithContext(
            "com.sun.star.util.URLTransformer", ctx)
        ok, parsed = transformer.parseStrict(url)
        if ok:
            return parsed
    except Exception:
        pass
    return url


def dispatch(ctx, controller, command, properties=()):
    if controller is None:
        return False
    props = dispatch_props(properties)
    url = parse_uno_url(ctx, command)
    dispatch_obj = None
    try:
        if hasattr(controller, "queryDispatch"):
            dispatch_obj = controller.queryDispatch(url, "_self", 0)
    except Exception:
        pass
    if dispatch_obj is None:
        try:
            frame = controller.getFrame()
            if frame is not None:
                dispatch_obj = frame.queryDispatch(url, "_self", 0)
        except Exception:
            pass
    if dispatch_obj is not None:
        try:
            dispatch_obj.dispatch(url, props)
            log.debug("uno", "dispatched %s" % command)
            return True
        except Exception:
            log.exception("uno", "dispatch %s failed" % command)
            return False
    if ctx is not None:
        try:
            smgr = ctx.ServiceManager
            helper = smgr.createInstanceWithContext(
                "com.sun.star.frame.DispatchHelper", ctx)
            helper.executeDispatch(controller, command, "_self", 0, props)
            log.debug("uno", "dispatched %s via helper" % command)
            return True
        except Exception:
            log.exception("uno", "DispatchHelper failed for %s" % command)
    return False


def dispatch_enter_string(ctx, controller, text, commit=True):
    args = [uno_prop("StringName", text)]
    if not commit:
        args.append(uno_prop("DontCommit", True))
    return dispatch(ctx, controller, ".uno:EnterString", tuple(args))


def dispatch_accept(ctx, controller):
    return dispatch(ctx, controller, ".uno:AcceptFormula")


def copy_addr(addr):
    if addr is None:
        return None
    a = uno.createUnoStruct("com.sun.star.table.CellAddress")
    a.Sheet = addr.Sheet
    a.Column = addr.Column
    a.Row = addr.Row
    return a


def col_to_a1(col):
    n = int(col) + 1
    letters = ""
    while n > 0:
        n, rem = divmod(n - 1, 26)
        letters = chr(65 + rem) + letters
    return letters


def format_addr(addr):
    if addr is None:
        return "none"
    return "%s%d" % (col_to_a1(addr.Column), int(addr.Row) + 1)


def cell_address(selection):
    if selection is None:
        return None
    try:
        if selection.supportsService(SHEET_CELL):
            return selection.getCellAddress()
        if selection.supportsService("com.sun.star.sheet.SheetCellRange"):
            r = selection.getRangeAddress()
            addr = uno.createUnoStruct("com.sun.star.table.CellAddress")
            addr.Sheet = r.Sheet
            addr.Column = r.StartColumn
            addr.Row = r.StartRow
            return addr
    except Exception:
        log.exception("uno", "cell_address failed")
    return None


def range_address(selection):
    if selection is None:
        return None
    try:
        if selection.supportsService("com.sun.star.sheet.SheetCellRange"):
            return selection.getRangeAddress()
        if selection.supportsService(SHEET_CELL):
            addr = selection.getCellAddress()
            r = uno.createUnoStruct("com.sun.star.table.CellRangeAddress")
            r.Sheet = addr.Sheet
            r.StartColumn = r.EndColumn = addr.Column
            r.StartRow = r.EndRow = addr.Row
            return r
    except Exception:
        log.exception("uno", "range_address failed")
    return None


def select_cell(controller, document, addr):
    if controller is None or document is None or addr is None:
        return
    try:
        sheet = document.Sheets.getByIndex(addr.Sheet)
        cell = sheet.getCellByPosition(addr.Column, addr.Row)
        controller.select(cell)
    except Exception:
        try:
            sheet = document.Sheets.getByIndex(addr.Sheet)
            rng = sheet.getCellRangeByPosition(
                addr.Column, addr.Row, addr.Column, addr.Row)
            controller.select(rng)
        except Exception:
            log.exception("uno", "select_cell failed")


def select_row_range(controller, document, addr, row_count=1):
    if controller is None or document is None or addr is None:
        return
    try:
        sheet = document.Sheets.getByIndex(addr.Sheet)
        end_row = int(addr.Row) + int(row_count) - 1
        last_col = sheet.getColumns().getCount() - 1
        if last_col < 0:
            last_col = 1023
        rng = sheet.getCellRangeByPosition(
            0, addr.Row, last_col, end_row)
        controller.select(rng)
    except Exception:
        log.exception("uno", "select_row_range failed")


def select_col_range(controller, document, addr, col_count=1):
    if controller is None or document is None or addr is None:
        return
    try:
        sheet = document.Sheets.getByIndex(addr.Sheet)
        end_col = int(addr.Column) + int(col_count) - 1
        last_row = sheet.getRows().getCount() - 1
        if last_row < 0:
            last_row = 1048575
        rng = sheet.getCellRangeByPosition(
            int(addr.Column), 0, end_col, last_row)
        controller.select(rng)
    except Exception:
        log.exception("uno", "select_col_range failed")


def cell_text(document, addr):
    if document is None or addr is None:
        return ""
    try:
        sheet = document.Sheets.getByIndex(addr.Sheet)
        cell = sheet.getCellByPosition(addr.Column, addr.Row)
        text = cell.getString() or ""
        formula = cell.getFormula() or ""
        if formula and formula != text:
            return "=" + formula
        return text
    except Exception:
        return ""


def key_code(event):
    kc = event.KeyCode
    if isinstance(kc, int):
        return kc
    for attr in ("real", "value"):
        val = getattr(kc, attr, None)
        if val is not None:
            try:
                return int(val)
            except (TypeError, ValueError):
                pass
    try:
        return int(kc)
    except (TypeError, ValueError):
        return -1


def key_char(event):
    ch = event.KeyChar
    if isinstance(ch, str):
        if len(ch) == 1:
            return ch
        if not ch:
            return ""
    if isinstance(ch, bytes) and ch:
        return chr(ch[0])
    try:
        code = int(ch)
        if code == 0:
            return ""
        return chr(code)
    except (TypeError, ValueError):
        return ""


def letter_from_key_code(code):
    """Map com.sun.star.awt.Key letter codes and ASCII to a lowercase char."""
    try:
        code = int(code)
    except (TypeError, ValueError):
        return ""
    if 512 <= code <= 537:
        return chr(ord("A") + (code - 512)).lower()
    if 32 <= code <= 126:
        return chr(code).lower()
    return ""


def letter_key_code(ch):
    """Map a letter to com.sun.star.awt.Key (A=512 … Z=537), like Calc GUI events."""
    if not ch or len(ch) != 1:
        return 0
    upper = ch.upper()
    if "A" <= upper <= "Z":
        return 512 + (ord(upper) - ord("A"))
    return ord(ch)


def gui_key_event(ch="", code=0, mod=0):
    """Build a KeyEvent matching what ScGridWindow delivers (KeyCode set, KeyChar often empty)."""
    if not code and ch and len(ch) == 1:
        code = letter_key_code(ch)
    ev = uno.createUnoStruct("com.sun.star.awt.KeyEvent")
    ev.KeyCode = int(code)
    ev.KeyChar = "" if ch is None else str(ch)
    ev.Modifiers = int(mod)
    return ev


def event_key(event):
    code = key_code(event)
    ch = key_char(event)
    if not ch:
        ch = letter_from_key_code(code)
    return ch, code, modifiers(event)


def modifiers(event):
    try:
        return int(event.Modifiers)
    except (TypeError, ValueError):
        return 0


def is_return(code):
    return code in (KEY_RETURN, 13)


def is_escape(code):
    return code in (KEY_ESCAPE, 27)


def is_shift(mod):
    return bool(mod & MOD_SHIFT)


def is_ctrl(mod):
    return bool(mod & MOD_CTRL)


def is_alt(mod):
    return bool(mod & MOD_ALT)


def latin_lower(ch):
    if not ch:
        return ""
    return ch.lower() if len(ch) == 1 else ch


def apply_calc_settings(ctx):
    try:
        smgr = ctx.ServiceManager
        provider = smgr.createInstanceWithContext(
            "com.sun.star.configuration.ConfigurationProvider", ctx)
        prop = uno.createUnoStruct("com.sun.star.beans.PropertyValue")
        prop.Name = "nodepath"
        prop.Value = "/org.openoffice.Office.Calc/Input"
        access = provider.createInstanceWithArguments(
            "com.sun.star.configuration.ConfigurationUpdateAccess", (prop,))
        access.setPropertyValue("SwitchToEditMode", False)
        access.setPropertyValue("ShowReference", True)
        access.commitChanges()
        log.info("config", "Calc Input: SwitchToEditMode=false ShowReference=true")
        return True
    except Exception:
        log.exception("config", "apply_calc_settings failed")
        return False


def likesheets_installed(ctx):
    try:
        smgr = ctx.ServiceManager
        mgr = smgr.createInstanceWithContext(
            "com.sun.star.deployment.ExtensionManager", ctx)
        pkg = mgr.getDeployedExtension("user", "org.likesheets.extension")
        return pkg is not None
    except Exception:
        return False
