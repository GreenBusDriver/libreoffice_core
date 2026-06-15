# -*- coding: utf-8 -*-
"""UNO helpers for Calc dispatch and selection."""

from __future__ import print_function

import uno

import vi_log as log

CALC_DOC = "com.sun.star.sheet.SpreadsheetDocument"
SHEET_CELL = "com.sun.star.table.Cell"

KEY_RETURN = 1280
KEY_ESCAPE = 1281
KEY_TAB = 1282
KEY_BACKSPACE = 1283
KEY_SPACE = 1284
KEY_INSERT = 1285
KEY_DELETE = 1286
KEY_ADD = 1287
KEY_SUBTRACT = 1288
KEY_MULTIPLY = 1289
KEY_DIVIDE = 1290
KEY_POINT = 1291
KEY_COMMA = 1292
KEY_LESS = 1293
KEY_GREATER = 1294
KEY_EQUAL = 1295
KEY_SEMICOLON = 1317
KEY_QUOTERIGHT = 1318
KEY_BRACKETLEFT = 1315
KEY_BRACKETRIGHT = 1316
KEY_COLON = 1320
KEY_NUMBERSIGN = 191

# com.sun.star.awt.Key punctuation (Calc GUI KeyEvents often omit KeyChar)
_AWT_CHAR_KEYS = {
    KEY_SPACE: " ",
    KEY_ADD: "+",
    KEY_SUBTRACT: "-",
    KEY_MULTIPLY: "*",
    KEY_DIVIDE: "/",
    KEY_POINT: ".",
    KEY_COMMA: ",",
    KEY_LESS: "<",
    KEY_GREATER: ">",
    KEY_EQUAL: "=",
    KEY_SEMICOLON: ";",
    KEY_QUOTERIGHT: "'",
    KEY_BRACKETLEFT: "[",
    KEY_BRACKETRIGHT: "]",
    KEY_COLON: ":",
    KEY_NUMBERSIGN: "#",
}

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
        last_col = sheet_used_end_col(sheet)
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
        last_row = sheet_used_end_row(sheet)
        rng = sheet.getCellRangeByPosition(
            int(addr.Column), 0, end_col, last_row)
        controller.select(rng)
    except Exception:
        log.exception("uno", "select_col_range failed")


def sheet_used_bounds(sheet):
    """Return (start_col, start_row, end_col, end_row) for sheet data."""
    try:
        from com.sun.star.sheet import XUsedAreaCursor
        cursor = sheet.createCursor()
        used = cursor.queryInterface(XUsedAreaCursor)
        if used is None:
            raise RuntimeError("no XUsedAreaCursor")
        used.gotoStartOfUsedArea(False)
        start = cursor.getRangeAddress()
        used.gotoEndOfUsedArea(True)
        end = cursor.getRangeAddress()
        return (
            int(start.StartColumn), int(start.StartRow),
            int(end.EndColumn), int(end.EndRow),
        )
    except Exception:
        log.exception("uno", "sheet_used_bounds failed")
        return 0, 0, 1023, 1023


def sheet_used_end_col(sheet):
    return sheet_used_bounds(sheet)[2]


def sheet_used_end_row(sheet):
    return sheet_used_bounds(sheet)[3]


def formula_edit_text(raw):
    """Edit-buffer text for a formula cell (exactly one leading '=')."""
    t = (raw or "").strip()
    if not t:
        return ""
    while t.startswith("="):
        t = t[1:]
    return "=" + t


def formula_expects_reference(text):
    """True when the user is mid-formula and likely picking a cell (e.g. after '+')."""
    if not text or not text.startswith("="):
        return False
    stripped = text.rstrip()
    if not stripped:
        return False
    return stripped[-1] in "+-*/(,"


def format_cell_ref(document, addr, edit_addr):
    ref = "%s%d" % (col_to_a1(addr.Column), int(addr.Row) + 1)
    if (
        document is not None
        and edit_addr is not None
        and addr.Sheet != edit_addr.Sheet
    ):
        try:
            name = document.Sheets.getByIndex(addr.Sheet).Name
            if " " in name or "." in name:
                ref = "'%s'.%s" % (name.replace("'", "''"), ref)
            else:
                ref = "%s.%s" % (name, ref)
        except Exception:
            pass
    return ref


def _extract_status_string(state):
    if state is None:
        return None
    if isinstance(state, str):
        return state
    try:
        if hasattr(state, "getString"):
            text = state.getString()
            if text:
                return text
    except Exception:
        pass
    try:
        value = getattr(state, "Value", None)
        if isinstance(value, str):
            return value
    except Exception:
        pass
    return None


def query_formula_state(ctx, controller):
    """Read the live formula input line via .uno:Formula GetState."""
    if controller is None or ctx is None:
        return None
    try:
        from com.sun.star.frame import XStatusListener
    except Exception:
        return None

    import unohelper

    class _OnceStatusListener(unohelper.Base, XStatusListener):
        def __init__(self):
            self.text = None

        def statusChanged(self, event):
            self.text = _extract_status_string(getattr(event, "State", None))

        def disposing(self, event):
            pass

    url = parse_uno_url(ctx, ".uno:Formula")
    try:
        if not hasattr(controller, "queryDispatch"):
            return None
        dispatch_obj = controller.queryDispatch(url, "_self", 0)
        if dispatch_obj is None:
            return None
        listener = _OnceStatusListener()
        dispatch_obj.addStatusListener(listener, url)
        dispatch_obj.removeStatusListener(listener, url)
        text = listener.text
        if text is None:
            return None
        return formula_edit_text(text)
    except Exception:
        log.debug("uno", "query_formula_state failed")
        return None


class undo_context(object):
    """Batch UNO mutations into a single undo step on the document."""

    def __init__(self, document, label="viSheets"):
        self._document = document
        self._label = label
        self._undo = None

    def __enter__(self):
        doc = self._document
        if doc is None:
            return self
        try:
            from com.sun.star.document import XUndoManagerSupplier
            supplier = doc.queryInterface(XUndoManagerSupplier)
            if supplier is not None:
                self._undo = supplier.getUndoManager()
                if self._undo is not None:
                    self._undo.enterUndoContext(self._label)
        except Exception:
            log.debug("uno", "enterUndoContext failed")
            self._undo = None
        return self

    def __exit__(self, exc_type, exc, tb):
        if self._undo is None:
            return False
        try:
            self._undo.leaveUndoContext()
        except Exception:
            log.debug("uno", "leaveUndoContext failed")
        return False


def cell_text(document, addr):
    if document is None or addr is None:
        return ""
    try:
        sheet = document.Sheets.getByIndex(addr.Sheet)
        cell = sheet.getCellByPosition(addr.Column, addr.Row)
        formula = cell.getFormula() or ""
        if formula:
            return formula_edit_text(formula)
        return cell.getString() or ""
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
        if len(ch) == 1 and ch != "\0":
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
    if code == KEY_SPACE:
        return " "
    if 512 <= code <= 537:
        return chr(ord("A") + (code - 512)).lower()
    if 32 <= code <= 126:
        return chr(code).lower()
    return ""


def char_from_key_code(code):
    """Map AWT key codes to a typed character (letters, digits, punctuation)."""
    try:
        code = int(code)
    except (TypeError, ValueError):
        return ""
    mapped = _AWT_CHAR_KEYS.get(code)
    if mapped is not None:
        return mapped
    ch = digit_from_key_code(code)
    if ch:
        return ch
    if 512 <= code <= 537:
        return chr(ord("A") + (code - 512)).lower()
    if 32 <= code <= 126:
        return chr(code)
    return ""


def typing_char(ch, code):
    """Character for edit input: prefer KeyChar, else AWT/ASCII mapping."""
    if ch and len(ch) == 1 and ch != "\0":
        return ch
    return char_from_key_code(code)


def punct_key_code(ch):
    """Map a single punctuation char to com.sun.star.awt.Key if known."""
    if not ch or len(ch) != 1:
        return 0
    for code, mapped in _AWT_CHAR_KEYS.items():
        if mapped == ch:
            return code
    o = ord(ch)
    if 32 <= o <= 126:
        return o
    return 0


def digit_from_key_code(code):
    """Map com.sun.star.awt.Key NUM0..NUM9 (256..265) to '0'..'9'."""
    try:
        code = int(code)
    except (TypeError, ValueError):
        return ""
    if 256 <= code <= 265:
        return chr(ord("0") + (code - 256))
    return ""


def digit_key_code(ch):
    """Map '0'..'9' to com.sun.star.awt.Key NUM0..NUM9 (256..265)."""
    if not ch or len(ch) != 1 or not ch.isdigit():
        return 0
    return 256 + int(ch)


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
    # Calc often leaves KeyChar empty; pyuno rejects "" — use NUL like an unset char.
    ev.KeyChar = ch if ch else "\0"
    ev.Modifiers = int(mod)
    return ev


def event_key(event):
    code = key_code(event)
    ch = key_char(event)
    if not ch:
        ch = char_from_key_code(code)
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
