# -*- coding: utf-8 -*-
#
# LikeSheets UNO component — single pythonloader module.
#
# pythonloader exec's this file at extension install (writeRegistryInfo) before
# the full com.sun.star package exists. Only unohelper + XJob may be imported
# at module load time. All other com.sun.star imports run in _init_runtime()
# from LikeSheetsJob.execute() (same module dict as pythonloader).
#

from __future__ import print_function

import os
import sys
import threading
import time
import traceback
from datetime import datetime

import uno
import unohelper

from com.sun.star.task import XJob

# --- logging ---

_LOG_LEVEL_ERROR = 40
_LOG_LEVEL_WARN = 30
_LOG_LEVEL_INFO = 20
_LOG_LEVEL_DEBUG = 10
_LOG_LEVEL_TRACE = 5

_LOG_LEVEL_NAMES = {
    "error": _LOG_LEVEL_ERROR,
    "warn": _LOG_LEVEL_WARN,
    "warning": _LOG_LEVEL_WARN,
    "info": _LOG_LEVEL_INFO,
    "debug": _LOG_LEVEL_DEBUG,
    "trace": _LOG_LEVEL_TRACE,
}

_LOG_PREFIX = "LikeSheets"
_log_threshold = _LOG_LEVEL_INFO
_log_file = None
_log_file_path = None
_log_session_start = None
_log_initialized = False

# Formula editor when the active cell scrolls off-screen:
#   inputbar (default) — focus Calc's built-in formula input line
#   floater          — floating UnoControlDialog (legacy; placement still imperfect)
FORMULA_UI_INPUTBAR = "inputbar"
FORMULA_UI_FLOATER = "floater"
_formula_ui_mode_value = None


def _parse_formula_ui_mode():
    """Floating panel is opt-in only; everything else uses the formula input bar."""
    raw = os.environ.get("LIKESHEETS_FORMULA_UI", "").strip().lower()
    if raw == "floater":
        return FORMULA_UI_FLOATER
    return FORMULA_UI_INPUTBAR


def _reset_formula_ui_mode():
    global _formula_ui_mode_value
    _formula_ui_mode_value = _parse_formula_ui_mode()


def _formula_ui_mode():
    global _formula_ui_mode_value
    if _formula_ui_mode_value is None:
        _reset_formula_ui_mode()
    return _formula_ui_mode_value


def _hide_all_floater_panels():
    for panel in list(_doc_controllers.values()):
        try:
            if not panel._retired:
                panel._hide_panel()
                panel._input_bar_focused = False
        except Exception:
            pass


def _use_formula_input_bar():
    return _formula_ui_mode() == FORMULA_UI_INPUTBAR


def _log_parse_level():
    raw = os.environ.get("LIKESHEETS_LOG", "info").strip().lower()
    return _LOG_LEVEL_NAMES.get(raw, _LOG_LEVEL_INFO)


def _log_default_path():
    home = os.environ.get("HOME", "")
    if not home:
        return None
    for sub in (
        ".config/libreoffice/4/user/likesheets.log",
        ".config/libreoffice/24/user/likesheets.log",
        ".var/app/org.libreoffice.LibreOffice/config/libreoffice/4/user/likesheets.log",
    ):
        path = os.path.join(home, sub)
        parent = os.path.dirname(path)
        if os.path.isdir(parent):
            return path
    return os.path.join(home, ".config/libreoffice/4/user/likesheets.log")


def _log_level_name(level):
    for name, val in _LOG_LEVEL_NAMES.items():
        if val == level and name not in ("warning",):
            return name
    return str(level)


def _log_write_stderr(level, tag, msg):
    line = "[%s] %s: %s" % (_log_level_name(level), tag, msg)
    try:
        print("%s: %s" % (_LOG_PREFIX, line), file=sys.stderr, flush=True)
    except Exception:
        pass


def _log_emit(level, tag, msg):
    if level < _log_threshold:
        return
    ts = datetime.now().strftime("%H:%M:%S.") + "%03d" % (int(time.time() * 1000) % 1000)
    line = "%s [%s] %s: %s" % (ts, _log_level_name(level), tag, msg)
    if level >= _LOG_LEVEL_INFO or _log_threshold <= _LOG_LEVEL_DEBUG:
        _log_write_stderr(level, tag, msg)
    if _log_file is not None:
        try:
            _log_file.write(line + "\n")
            _log_file.flush()
        except Exception:
            pass


class _LogStateTracker(object):
    def __init__(self, tag, initial=""):
        self.tag = tag
        self._state = initial

    def set(self, new_state, detail=""):
        if new_state == self._state:
            return
        old = self._state or "(none)"
        self._state = new_state
        msg = "%s -> %s" % (old, new_state)
        if detail:
            msg += " (%s)" % detail
        _log_emit(_LOG_LEVEL_DEBUG, self.tag, msg)


class log(object):
    StateTracker = _LogStateTracker

    @staticmethod
    def init(ctx=None):
        global _log_threshold, _log_file, _log_file_path, _log_session_start, _log_initialized
        if _log_initialized:
            return
        _log_initialized = True
        _log_threshold = _log_parse_level()
        _log_session_start = datetime.now().isoformat(timespec="seconds")
        _log_file_path = os.environ.get("LIKESHEETS_LOG_FILE", "").strip()
        if not _log_file_path and _log_threshold <= _LOG_LEVEL_DEBUG:
            _log_file_path = _log_default_path() or ""
        if _log_file_path:
            try:
                parent = os.path.dirname(_log_file_path)
                if parent:
                    os.makedirs(parent, exist_ok=True)
                with open(_log_file_path, "a", encoding="utf-8") as fh:
                    fh.write(
                        "\n--- LikeSheets session %s level=%s ---\n"
                        % (_log_session_start, os.environ.get("LIKESHEETS_LOG", "info"))
                    )
                _log_file = open(_log_file_path, "a", encoding="utf-8")
            except Exception as exc:
                _log_write_stderr(_LOG_LEVEL_WARN, "log.init",
                                  "cannot open log file %r: %s" % (_log_file_path, exc))
                _log_file = None
        log.info("log.init", "logging enabled threshold=%s file=%s"
                 % (_log_level_name(_log_threshold), _log_file_path or "(stderr only)"))

    @staticmethod
    def error(tag, msg):
        _log_emit(_LOG_LEVEL_ERROR, tag, msg)

    @staticmethod
    def warn(tag, msg):
        _log_emit(_LOG_LEVEL_WARN, tag, msg)

    @staticmethod
    def info(tag, msg):
        _log_emit(_LOG_LEVEL_INFO, tag, msg)

    @staticmethod
    def debug(tag, msg):
        _log_emit(_LOG_LEVEL_DEBUG, tag, msg)

    @staticmethod
    def trace(tag, msg):
        _log_emit(_LOG_LEVEL_TRACE, tag, msg)

    @staticmethod
    def exception(tag, msg, exc=None):
        if exc is None:
            exc = sys.exc_info()[1]
        tb = traceback.format_exc()
        if not tb or tb.strip() == "NoneType: None":
            detail = repr(exc)
        else:
            detail = "%s\n%s" % (exc, tb.rstrip())
        log.error(tag, "%s — %s" % (msg, detail))


_runtime_ready = False


class _FrameActionValues(object):
    """com.sun.star.frame.FrameAction ordinals (IDL order).

    pyuno resolves interface imports via getClass() but often cannot import the
    enum type itself (ImportError on ``from com.sun.star.frame import FrameAction``).
    """

    COMPONENT_ATTACHED = 0
    COMPONENT_DETACHING = 1
    COMPONENT_REATTACHED = 2
    FRAME_ACTIVATED = 3
    FRAME_DEACTIVATING = 4
    CONTEXT_CHANGED = 5
    FRAME_UI_ACTIVATED = 6
    FRAME_UI_DEACTIVATING = 7


_FRAME_ACTION_BY_NAME = {
    "COMPONENT_ATTACHED": 0,
    "COMPONENT_DETACHING": 1,
    "COMPONENT_REATTACHED": 2,
    "FRAME_ACTIVATED": 3,
    "FRAME_DEACTIVATING": 4,
    "CONTEXT_CHANGED": 5,
    "FRAME_UI_ACTIVATED": 6,
    "FRAME_UI_DEACTIVATING": 7,
}


def _frame_action_ord(action):
    """Normalize FrameAction (int or pyuno Enum) to IDL ordinal 0–7."""
    if action is None:
        return -1
    if isinstance(action, int):
        return action
    try:
        return int(action)
    except (TypeError, ValueError):
        pass
    value = getattr(action, "value", None)
    if value is not None:
        try:
            return int(value)
        except (TypeError, ValueError):
            pass
    name = getattr(action, "name", None)
    if name is not None:
        return _FRAME_ACTION_BY_NAME.get(str(name), -1)
    return _FRAME_ACTION_BY_NAME.get(str(action), -1)


def _enum_vcl_windows(root, seen=None):
    """Depth-first over XVclContainer child windows (includes Calc grid)."""
    if root is None:
        return
    if seen is None:
        seen = set()
    stack = [root]
    while stack:
        win = stack.pop()
        key = id(win)
        if key in seen:
            continue
        seen.add(key)
        yield win
        try:
            children = win.getWindows()
            for i in range(len(children)):
                stack.append(children[i])
        except Exception:
            pass


# Calc grid sizing defaults.
_FLOATER_MIN_WIDTH = 72
_FLOATER_HEIGHT_FACTOR = 1.8
_FLOATER_MIN_HEIGHT_PX = 14
_COL_AUTO = -1
_DEFAULT_CELL_BG = 0xFFFFFF
_DEFAULT_CELL_FG = 0x000000
_DEFAULT_FONT_PT = 10.0
_ROW_HEADER_PX_100 = 37
_COL_HEADER_PX_100 = 20
_KEY_RETURN = 1280
_KEY_ESCAPE = 1281
_KEY_F2 = 1282
_VIEWPORT_WATCH_SEC = 0.2
# Consecutive off-screen paints before steering to the formula bar (avoids one-frame flicker).
_INPUT_BAR_OFF_SCREEN_FOCUS_STREAK = 2


def _hundredth_mm_to_px(hmm):
    """Table column/row sizes use 1/100 mm."""
    if hmm is None or hmm <= 0:
        return 0
    return max(1, int(hmm * 96 / 2540))


def _px_to_hundredth_mm(px):
    """Dialog control models use 1/100 mm (NOT pixels)."""
    return max(1, int(round(px * 2540 / 96)))


def _offset_in_parent_chain(win, ancestor):
    """Pixel offset from *ancestor*'s origin to *win*'s origin (sum of getPosSize)."""
    if win is None or ancestor is None or win is ancestor:
        return 0, 0
    x = y = 0
    cur = win
    while cur is not None and cur is not ancestor:
        try:
            ps = cur.getPosSize()
            x += ps.X
            y += ps.Y
        except Exception:
            break
        try:
            cur = cur.getParent()
        except Exception:
            break
    return x, y


def _window_screen_pos(win, rel_x=0, rel_y=0):
    """Map window-relative pixels to screen pixels."""
    if win is None:
        return int(rel_x), int(rel_y)
    try:
        pt = win.convertPointToScreen(int(rel_x), int(rel_y))
        return int(pt.X), int(pt.Y)
    except Exception:
        log.trace("panel", "convertPointToScreen failed")
    ox, oy = 0, 0
    cur = win
    while cur is not None:
        try:
            ps = cur.getPosSize()
            ox += ps.X
            oy += ps.Y
        except Exception:
            break
        try:
            cur = cur.getParent()
        except Exception:
            break
    return ox + int(rel_x), oy + int(rel_y)


def _window_offset_in_ancestor(win, ancestor):
    """Offset of *win*'s origin relative to *ancestor*'s origin (pixels)."""
    if win is None or ancestor is None:
        return 0, 0
    if win is ancestor:
        return 0, 0
    wx, wy = _window_screen_pos(win, 0, 0)
    ax, ay = _window_screen_pos(ancestor, 0, 0)
    return wx - ax, wy - ay


def _view_zoom_scale(controller):
    try:
        return max(0.25, int(controller.getPropertyValue("ZoomValue")) / 100.0)
    except Exception:
        return 1.0


def _grid_header_inset_px(controller):
    """Row/column header chrome inside the Calc grid view (scaled by zoom)."""
    scale = _view_zoom_scale(controller)
    return (
        int(round(_ROW_HEADER_PX_100 * scale)),
        int(round(_COL_HEADER_PX_100 * scale)),
    )


def _cell_origin_in_grid_px(sheet, vis, addr, hdr_x, hdr_y, grid_w, grid_h, cw, row_h):
    """Top-left of *addr* within the grid view window (past row/col headers)."""
    vis_col_w = _sum_col_widths_px(sheet, vis.StartColumn, vis.EndColumn + 1)
    vis_row_h = _sum_row_heights_px(sheet, vis.StartRow, vis.EndRow + 1)
    if addr.Column < vis.StartColumn:
        cell_x = hdr_x
    elif addr.Column > vis.EndColumn:
        cell_x = hdr_x + max(0, vis_col_w - cw)
    else:
        cell_x = hdr_x + _sum_col_widths_px(sheet, vis.StartColumn, addr.Column)
    if addr.Row < vis.StartRow:
        cell_y = hdr_y
    elif addr.Row > vis.EndRow:
        cell_y = hdr_y + max(0, vis_row_h - row_h)
    else:
        cell_y = hdr_y + _sum_row_heights_px(sheet, vis.StartRow, addr.Row)
    max_x = max(0, grid_w - cw)
    max_y = max(0, grid_h - row_h)
    cell_x = max(0, min(cell_x, max_x))
    cell_y = max(0, min(cell_y, max_y))
    return cell_x, cell_y


def _col_width_px(sheet, col):
    try:
        return _hundredth_mm_to_px(sheet.getColumns().getByIndex(col).Width) or 80
    except Exception:
        return 80


def _row_height_px(sheet, row):
    try:
        hmm = sheet.getRows().getByIndex(row).Height
        px = _hundredth_mm_to_px(hmm)
        if px > 0:
            return px
    except Exception:
        pass
    return max(_FLOATER_MIN_HEIGHT_PX, int(round(_DEFAULT_FONT_PT * 96.0 / 72.0 * 1.2)) + 2)


def _lo_color_int(value):
    if value is None:
        return None
    try:
        v = int(value)
    except (TypeError, ValueError):
        return None
    if v < 0:
        return None
    return v & 0xFFFFFF


def _cell_font_height_pt(cell):
    try:
        h = float(cell.CharHeight)
        if h > 0:
            return h
    except Exception:
        pass
    return _DEFAULT_FONT_PT


def _cell_font_name(cell):
    try:
        name = cell.CharFontName
        if name:
            return str(name)
    except Exception:
        pass
    return "Liberation Sans"


def _resolve_cell_back_color(cell, sheet, addr):
    try:
        c = _lo_color_int(cell.CellBackColor)
        if c is not None:
            return c
    except Exception:
        pass
    for idx, getter in ((addr.Row, sheet.getRows), (addr.Column, sheet.getColumns)):
        try:
            line = getter().getByIndex(idx)
            c = _lo_color_int(getattr(line, "CellBackColor", None))
            if c is not None:
                return c
        except Exception:
            pass
    return _DEFAULT_CELL_BG


def _resolve_cell_text_color(cell, sheet, addr):
    try:
        c = _lo_color_int(cell.CharColor)
        if c is not None:
            return c
    except Exception:
        pass
    return _DEFAULT_CELL_FG


def _floater_height_px(cell, sheet=None, row=None):
    font_px = _cell_font_height_pt(cell) * 96.0 / 72.0
    height = int(round(font_px * _FLOATER_HEIGHT_FACTOR)) + 2
    if sheet is not None and row is not None:
        row_h = _row_height_px(sheet, row)
        height = max(height, int(round(row_h * 0.92)))
    return max(_FLOATER_MIN_HEIGHT_PX, height)


def _cell_floater_style(cell, sheet, addr):
    return {
        "bg": _resolve_cell_back_color(cell, sheet, addr),
        "fg": _resolve_cell_text_color(cell, sheet, addr),
        "font_height": _cell_font_height_pt(cell),
        "font_name": _cell_font_name(cell),
        "height_px": _floater_height_px(cell),
    }


def _sum_col_widths_px(sheet, col_start, col_end):
    total = 0
    for col in range(col_start, col_end):
        total += _col_width_px(sheet, col)
    return total


def _sum_row_heights_px(sheet, row_start, row_end):
    total = 0
    for row in range(row_start, row_end):
        total += _row_height_px(sheet, row)
    return total


def _addr_tuple(addr):
    if addr is None:
        return None
    return (addr.Sheet, addr.Column, addr.Row)


def _addr_same(a, b):
    return _addr_tuple(a) == _addr_tuple(b)


def _find_calc_grid_window(comp):
    """Grid pane under the frame: largest child, preferring lowest on screen."""
    if comp is None:
        return None
    comp_sy = _window_screen_pos(comp, 0, 0)[1]
    best = None
    best_key = (-1, -1)
    for win in _enum_vcl_windows(comp):
        if win is comp:
            continue
        try:
            ps = win.getPosSize()
            area = ps.Width * ps.Height
            if area < 10000:
                continue
            sy = _window_screen_pos(win, 0, 0)[1]
            key = (area, sy - comp_sy)
            if key > best_key:
                best_key = key
                best = win
        except Exception:
            pass
    if best is not None:
        return best
    return _find_largest_vcl_window(comp)


def _find_largest_vcl_window(root):
    """Best-effort Calc grid view window (largest descendant of component window)."""
    if root is None:
        return None
    best = root
    best_area = 0
    try:
        ps = root.getPosSize()
        best_area = ps.Width * ps.Height
    except Exception:
        pass
    for win in _enum_vcl_windows(root):
        try:
            ps = win.getPosSize()
            area = ps.Width * ps.Height
            if area > best_area:
                best_area = area
                best = win
        except Exception:
            pass
    return best


def _panel_anchor_rect(ctrl, doc, addr):
    """Position/size for floater over *addr*, relative to the Calc component window.

    Screen conversion (convertPointToScreen) is unreliable on some platforms
    (returns ~0,45 for the grid). We parent the dialog to the component window
    and place it with setPosSize in **parent-relative pixels**:
      component_origin + grid_offset_in_component + cell_in_grid
    """
    vis = ctrl.getVisibleRange()
    frame = ctrl.getFrame() if ctrl is not None else None
    comp = frame.getComponentWindow() if frame is not None else None
    if comp is None:
        return 80, 80, 200, max(_FLOATER_MIN_HEIGHT_PX, 16), None

    grid_win = _find_calc_grid_window(comp) or comp
    ps = grid_win.getPosSize()
    grid_w = max(_FLOATER_MIN_WIDTH, ps.Width)
    grid_h = max(_FLOATER_MIN_HEIGHT_PX, ps.Height)
    sheet = doc.Sheets.getByIndex(addr.Sheet)
    cell = sheet.getCellByPosition(addr.Column, addr.Row)
    cw = _col_width_px(sheet, addr.Column)
    row_h = _row_height_px(sheet, addr.Row)
    ph = _floater_height_px(cell, sheet, addr.Row)
    hdr_x, hdr_y = _grid_header_inset_px(ctrl)
    cell_x, cell_y = _cell_origin_in_grid_px(
        sheet, vis, addr, hdr_x, hdr_y, grid_w, grid_h, cw, row_h)
    cell_y += max(0, (row_h - ph) // 2)
    grid_ox, grid_oy = _offset_in_parent_chain(grid_win, comp)
    rel_x = grid_ox + cell_x
    rel_y = grid_oy + cell_y
    w = min(max(cw, _FLOATER_MIN_WIDTH), grid_w)
    log.info("panel",
             "anchor %s vis=%s comp_rel=(%d,%d) grid_in_comp=(%d,%d) "
             "cell_in_grid=(%d,%d) size_px=%dx%d hdr=(%d,%d)"
             % (_format_addr(addr), _format_vis(vis), rel_x, rel_y,
                grid_ox, grid_oy, cell_x, cell_y, w, ph, hdr_x, hdr_y))
    return int(rel_x), int(rel_y), int(w), int(ph), comp


def _edit_caret_to_end(edit):
    """Place the text caret at the end of the floater edit line."""
    if edit is None:
        return
    try:
        text = edit.getText()
        n = len(text)
        sel = uno.createUnoStruct("com.sun.star.awt.Selection")
        sel.Min = n
        sel.Max = n
        edit.setSelection(sel)
    except Exception:
        log.trace("panel", "caret-to-end failed")


def _pos_size_flags():
    try:
        from com.sun.star.awt.PosSize import POS, SIZE
        return int(POS) | int(SIZE)
    except Exception:
        return 3


def _apply_window_pos_size(win, x, y, w, h):
    if win is None:
        return False
    flags = _pos_size_flags()
    try:
        win.setPosSize(int(x), int(y), int(w), int(h), flags)
        return True
    except Exception:
        log.trace("panel", "setPosSize failed on %r" % win)
    return False


def _place_floater_dialog(dialog, edit_control, x, y, w, h):
    """Position/size in parent-relative pixels after createPeer."""
    if dialog is None:
        return
    flags = _pos_size_flags()
    hmm_w = _px_to_hundredth_mm(w)
    hmm_h = _px_to_hundredth_mm(h)
    try:
        model = dialog.getModel()
        model.PositionX = 0
        model.PositionY = 0
        model.Width = hmm_w
        model.Height = hmm_h
    except Exception:
        pass
    for win in (dialog.getPeer(), dialog):
        if _apply_window_pos_size(win, x, y, w, h):
            break
    if edit_control is not None:
        try:
            ep = edit_control.getPeer()
            _apply_window_pos_size(ep, 0, 0, w, h)
        except Exception:
            log.trace("panel", "edit peer setPosSize failed")


def _key_code_from_event(event):
    """Normalize KeyEvent.KeyCode (int or pyuno enum with .real)."""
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
        pass
    return -1


def _is_return_key(code):
    return code in (_KEY_RETURN, 13)


def _is_escape_key(code):
    return code in (_KEY_ESCAPE, 27)


def _is_edit_start_key(code):
    """Keys that begin or continue an in-cell edit session."""
    return _is_return_key(code) or code in (_KEY_F2, 113)  # Return, F2


def _uno_prop(name, value):
    """PropertyValue tuple form pyuno accepts for Sfx TransformParameters."""
    from com.sun.star.beans import PropertyValue
    return PropertyValue(name, 0, value, 0)


def _dispatch_props(extra=()):
    """Dispatch arguments plus synchronous execution on the Calc main thread."""
    props = [_uno_prop("SynchronMode", True)]
    props.extend(extra)
    return tuple(props)


def _parse_uno_url(ctx, command):
    """Parse a .uno: URL the way Sfx dispatch expects (parseStrict)."""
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
        log.trace("panel", "URL parseStrict failed for %s" % command)
    return url


def _dispatch_uno_command(ctx, controller, command, properties=()):
    """Run a Calc .uno command on the view controller (not the desktop floater frame)."""
    if controller is None:
        return False
    props = _dispatch_props(properties)
    url = _parse_uno_url(ctx, command)
    dispatch = None

    try:
        if hasattr(controller, "queryDispatch"):
            dispatch = controller.queryDispatch(url, "_self", 0)
    except Exception:
        log.trace("panel", "controller queryDispatch failed for %s" % command)

    if dispatch is None:
        try:
            frame = controller.getFrame()
            if frame is not None:
                dispatch = frame.queryDispatch(url, "_self", 0)
        except Exception:
            log.trace("panel", "frame queryDispatch failed for %s" % command)

    if dispatch is not None:
        try:
            dispatch.dispatch(url, props)
            log.debug("panel", "dispatched %s" % command)
            return True
        except Exception:
            log.exception("panel", "dispatch %s failed" % command)
            return False

    if ctx is not None:
        try:
            smgr = ctx.ServiceManager
            helper = smgr.createInstanceWithContext(
                "com.sun.star.frame.DispatchHelper", ctx)
            helper.executeDispatch(controller, command, "_self", 0, props)
            log.debug("panel", "dispatched %s via DispatchHelper" % command)
            return True
        except Exception:
            log.exception("panel", "DispatchHelper failed for %s" % command)

    log.warn("panel", "dispatch unavailable for %s" % command)
    return False


def _dispatch_enter_string(ctx, controller, text, commit=True):
    """Commit in-cell edit like Calc Enter (value + move down + leave edit mode)."""
    args = [_uno_prop("StringName", text)]
    if not commit:
        args.append(_uno_prop("DontCommit", True))
    return _dispatch_uno_command(ctx, controller, ".uno:EnterString", tuple(args))


def _copy_addr(addr):
    if addr is None:
        return None
    a = uno.createUnoStruct("com.sun.star.table.CellAddress")
    a.Sheet = addr.Sheet
    a.Column = addr.Column
    a.Row = addr.Row
    return a


def _col_to_a1(col):
    n = int(col) + 1
    letters = ""
    while n > 0:
        n, rem = divmod(n - 1, 26)
        letters = chr(65 + rem) + letters
    return letters


def _format_cell_ref(document, addr, edit_addr):
    ref = "%s%d" % (_col_to_a1(addr.Column), int(addr.Row) + 1)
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


def _formula_expects_reference(text):
    """True when the user is mid-formula and likely picking a cell (e.g. after '+')."""
    if not text or not text.startswith("="):
        return False
    stripped = text.rstrip()
    if not stripped:
        return False
    return stripped[-1] in "+-*/(,"


def _cell_is_formula(cell):
    if cell is None:
        return False
    try:
        from com.sun.star.table.CellContentType import FORMULA
        return int(cell.getType()) == int(FORMULA)
    except Exception:
        try:
            return bool(cell.getFormula())
        except Exception:
            return False


def _formulas_match(cell, text):
    if cell is None:
        return True
    if not _cell_is_formula(cell):
        return False
    want = _normalize_formula_text(text)
    try:
        formula = cell.getFormula()
        if formula:
            got = _normalize_formula_text(formula)
            if got == want:
                return True
        actual = _normalize_formula_text(_cell_display_text(cell))
        if actual == want:
            return True
    except Exception:
        pass
    return False


def _invalidate_calc_view(controller):
    if controller is None:
        return
    try:
        frame = controller.getFrame()
        if frame is None:
            return
        for win in (frame.getComponentWindow(), frame.getContainerWindow()):
            if win is not None and hasattr(win, "invalidate"):
                win.invalidate(0)
    except Exception:
        log.trace("panel", "invalidate calc view failed")


def _sync_input_and_accept(ctx, controller, text):
    """Align the Calc input handler with *text*, then commit like the formula bar."""
    if _dispatch_enter_string(ctx, controller, text, commit=False):
        return _dispatch_uno_command(ctx, controller, ".uno:AcceptFormula")
    return False


def _select_cell(controller, document, addr):
    """Ensure the Calc view cursor is on the cell being edited in the floater."""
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
            log.exception("panel", "select active cell failed for %s"
                          % _format_addr(addr))


def _detach_calc_from_edit(ctx, controller):
    """Leave Calc in-cell edit mode without writing the floater text to the cell."""
    if controller is None:
        return
    _dispatch_uno_command(ctx, controller, ".uno:Cancel")


def _uno_formula_body(text):
    """Formula string for XSpreadsheetCell.setFormula (no leading '=')."""
    t = (text or "").strip()
    if t.startswith("="):
        return t[1:]
    return t


def _normalize_formula_text(text):
    """Ensure in-cell / floater formulas use a leading '='."""
    if not text:
        return text
    t = text.strip()
    if not t:
        return t
    if t.startswith("="):
        return t
    return "=" + t


def _focus_formula_input_line(ctx, controller, document, addr):
    """Move the active in-cell edit to Calc's formula input bar (do not Cancel — that ends the edit)."""
    if controller is None or addr is None:
        return False
    try:
        cur = _cell_address(controller.getSelection())
    except Exception:
        cur = None
    if not _addr_same(cur, addr):
        _select_cell(controller, document, addr)
    if _dispatch_uno_command(ctx, controller, ".uno:FocusInputLine"):
        log.info("panel", "focused formula input bar for %s" % _format_addr(addr))
        return True
    log.warn("panel", "FocusInputLine failed for %s" % _format_addr(addr))
    return False


def _select_cell_below(controller, document, addr):
    """Move the cursor one row down (Calc Enter) without entering edit mode."""
    if controller is None or document is None or addr is None:
        return
    below = _copy_addr(addr)
    below.Row += 1
    _select_cell(controller, document, below)


def _leave_cell_after_commit(ctx, controller, document, addr):
    """Leave edit mode; keep selection on the committed cell (no blue edit chrome)."""
    _detach_calc_from_edit(ctx, controller)
    if addr is not None:
        _select_cell(controller, document, addr)
        _detach_calc_from_edit(ctx, controller)
    _invalidate_calc_view(controller)


def _finalize_after_commit(ctx, controller, document, addr, text):
    """Clear in-cell edit chrome so the grid shows the committed value."""
    _leave_cell_after_commit(ctx, controller, document, addr)


def _commit_formula_to_calc(ctx, controller, document, addr, text):
    """Push floater text into the active cell and leave edit mode."""
    if controller is None or addr is None or document is None:
        return False
    text = _normalize_formula_text(text)
    body = _uno_formula_body(text)
    _select_cell(controller, document, addr)
    cell = None
    try:
        cell = document.Sheets.getByIndex(addr.Sheet).getCellByPosition(
            addr.Column, addr.Row)
    except Exception:
        pass
    if cell is None:
        log.warn("panel", "could not resolve cell for %s" % _format_addr(addr))
        return False

    _detach_calc_from_edit(ctx, controller)
    if _dispatch_enter_string(ctx, controller, text, commit=True):
        try:
            document.calculateAll()
        except Exception:
            pass
        _leave_cell_after_commit(ctx, controller, document, addr)
        if _formulas_match(cell, text):
            log.info("panel", "committed %r to %s via EnterString"
                     % (text[:80], _format_addr(addr)))
            return True
        log.warn("panel", "EnterString dispatched but cell is not a formula for %r"
                 % text[:80])

    try:
        cell.setFormula(body)
        try:
            document.calculateAll()
        except Exception:
            pass
        _leave_cell_after_commit(ctx, controller, document, addr)
        if _formulas_match(cell, text):
            log.info("panel", "committed %r to %s via setFormula"
                     % (text[:80], _format_addr(addr)))
            return True
    except Exception:
        log.exception("panel", "setFormula failed for %s" % _format_addr(addr))

    log.warn("panel", "could not commit %r to %s"
             % (text[:80], _format_addr(addr)))
    return False


def _focus_calc_view(controller):
    """Return keyboard focus to the Calc grid after the desktop floater closes."""
    if controller is None:
        return
    try:
        frame = controller.getFrame()
        if frame is None:
            return
        for win in (frame.getComponentWindow(), frame.getContainerWindow()):
            if win is not None and hasattr(win, "setFocus"):
                win.setFocus()
                return
    except Exception:
        log.trace("panel", "focus Calc view failed")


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


def _query_uno_string_state(ctx, controller, command):
    """One-shot GetState query (e.g. .uno:Formula for the active edit line)."""
    if controller is None or ctx is None:
        return None
    try:
        from com.sun.star.frame import XStatusListener
    except Exception:
        return None

    class _OnceStatusListener(unohelper.Base, XStatusListener):
        def __init__(self):
            self.text = None

        def statusChanged(self, event):
            self.text = _extract_status_string(getattr(event, "State", None))

        def disposing(self, event):
            pass

    url = _parse_uno_url(ctx, command)
    try:
        if not hasattr(controller, "queryDispatch"):
            return None
        dispatch = controller.queryDispatch(url, "_self", 0)
        if dispatch is None:
            return None
        listener = _OnceStatusListener()
        dispatch.addStatusListener(listener, url)
        dispatch.removeStatusListener(listener, url)
        return listener.text
    except Exception:
        log.trace("panel", "status query failed for %s" % command)
        return None


def _init_runtime():
    """Import com.sun.star and define listener classes (pythonloader component module only)."""
    global _runtime_ready
    global FrameAction, XFrame, XController, XFrameActionListener
    global XTextListener, XWindowListener, XPaintListener
    global XViewPane, XModifyListener, XSelectionChangeListener
    global _FRAME_ACTION_NAMES
    global _TextListener, _EditKeyListener, _FloaterKeyHandler, _PaintListener
    global _SelectionListener, _ModifyListener, FormulaPanelController
    global _CalcFrameListener, _DocumentEventListener, _ViewScrollHandler
    global _AdjustListener
    if _runtime_ready:
        return

    from com.sun.star.awt import XTextListener, XWindowListener, XPaintListener
    from com.sun.star.awt import XKeyHandler, XKeyListener, XMouseClickHandler
    from com.sun.star.awt import XAdjustmentListener
    from com.sun.star.frame import XController, XFrame, XFrameActionListener
    FrameAction = _FrameActionValues
    from com.sun.star.sheet import XViewPane
    from com.sun.star.util import XModifyListener
    from com.sun.star.view import XSelectionChangeListener
    from com.sun.star.document import XEventListener

    _FRAME_ACTION_NAMES = {
        FrameAction.COMPONENT_ATTACHED: "COMPONENT_ATTACHED",
        FrameAction.COMPONENT_DETACHING: "COMPONENT_DETACHING",
        FrameAction.COMPONENT_REATTACHED: "COMPONENT_REATTACHED",
        FrameAction.FRAME_ACTIVATED: "FRAME_ACTIVATED",
        FrameAction.FRAME_DEACTIVATING: "FRAME_DEACTIVATING",
        FrameAction.CONTEXT_CHANGED: "CONTEXT_CHANGED",
        FrameAction.FRAME_UI_ACTIVATED: "FRAME_UI_ACTIVATED",
        FrameAction.FRAME_UI_DEACTIVATING: "FRAME_UI_DEACTIVATING",
    }
    globals()["_FRAME_ACTION_NAMES"] = _FRAME_ACTION_NAMES

    class FormulaPanelController(object):
        """Per Calc document: off-screen formula editing (input bar or floater)."""

        def __init__(self, ctx, controller, minimal=False):
            self.ctx = ctx
            self.controller = controller
            self.document = controller.getModel()
            self.active_addr = None
            self.panel_text = ""
            self.dialog = None
            self.edit_control = None
            self._text_listener = None
            self._edit_key_listener = None
            self._floater_key_handler = None
            self._syncing = False
            self._floater_visible = False
            self._user_dismissed = False
            self._cell_edit_active = False
            self._committing = False
            self._selection_listener = None
            self._modify_listener = None
            self._paint_listener = None
            self._paint_windows = []
            self._adjust_listener = None
            self._adjust_windows = []
            self._input_handler = None
            self._viewport_watch_gen = 0
            self._viewport_watch_timer = None
            self._last_visible_key = None
            self._visibility_log = ""
            self._panel_state = log.StateTracker("panel", "hidden")
            self._paint_busy = False
            self._retired = False
            self._floater_user_editing = False
            self._edit_addr = None
            self._last_ref_pick_addr = None
            self._ref_pick_armed = False
            self._edit_cell_snapshot = None
            self._raise_gen = 0
            self._input_bar_focused = False
            self._off_screen_streak = 0
            self._enter_cleanup_gen = 0
            self._minimal = minimal
            if not minimal:
                self._attach()
            else:
                log.debug("panel", "minimal shell (listeners deferred)")

        def _attach(self):
            log.debug("panel", "attaching listeners")
            self._selection_listener = _SelectionListener(self)
            self.controller.addSelectionChangeListener(self._selection_listener)
            self._complete_attach()

        def _switch_controller(self, new_controller):
            """Point panel at the active view (one panel per document)."""
            if new_controller is None or new_controller == self.controller:
                return
            log.info("panel", "switching to active Calc view")
            self._hide_panel()
            self._remove_listeners()
            self.controller = new_controller
            self.active_addr = None
            self.panel_text = ""
            self._last_visible_key = None
            self._attach()

        def _complete_attach(self):
            """Attach all listeners (never call from inside bootstrap selection)."""
            if self._retired or self.controller is None:
                return
            if self._minimal:
                self._minimal = False
            if self._selection_listener is None:
                self._selection_listener = _SelectionListener(self)
                self.controller.addSelectionChangeListener(
                    self._selection_listener)
            if self._modify_listener is not None:
                return
            log.debug("panel", "completing modify and paint listeners")
            try:
                self._modify_listener = _ModifyListener(self)
                self.document.addModifyListener(self._modify_listener)
            except Exception:
                log.warn("panel", "document ModifyListener not available")
                self._modify_listener = None
            self._hook_paint_listener()
            self._hook_scroll_listeners()
            self._hook_input_handler()
            self._refresh_view()

        def _edit_target_addr(self):
            return self._edit_addr if self._edit_addr is not None else self.active_addr

        def _floater_text(self):
            if self.edit_control is not None:
                try:
                    return self.edit_control.getText()
                except Exception:
                    pass
            return self.panel_text

        def _ref_pick_mode(self):
            return self._floater_is_open() and _formula_expects_reference(self._floater_text())

        def _snapshot_edit_cell(self):
            """Remember the committed cell formula while the floater owns the edit."""
            addr = self._edit_addr
            if addr is None:
                self._edit_cell_snapshot = None
                return
            try:
                cell = self._cell(addr)
                if cell is None:
                    self._edit_cell_snapshot = None
                    return
                formula = cell.getFormula()
                if formula:
                    self._edit_cell_snapshot = _normalize_formula_text(formula)
                else:
                    self._edit_cell_snapshot = cell.getString() or None
            except Exception:
                log.exception("panel", "snapshot edit cell failed")
                self._edit_cell_snapshot = None

        def _restore_edit_cell_snapshot(self):
            """Calc may write plain text into the anchor cell on ref-pick clicks."""
            if not self._floater_is_open() or self._edit_addr is None:
                return
            snap = self._edit_cell_snapshot
            if not snap:
                return
            try:
                cell = self._cell(self._edit_addr)
                if cell is None:
                    return
                body = _uno_formula_body(snap)
                if cell.getFormula() == body and _cell_is_formula(cell):
                    return
                cell.setFormula(body)
                if not _cell_is_formula(cell):
                    log.warn("panel", "restore left %s as plain text after setFormula"
                             % _format_addr(self._edit_addr))
                    return
                log.debug("panel", "restored %s to committed formula %r"
                          % (_format_addr(self._edit_addr), snap[:40]))
                _invalidate_calc_view(self._effective_controller())
            except Exception:
                log.exception("panel", "restore edit cell snapshot failed")

        def _raise_floater(self):
            dlg = self.dialog
            edit = self.edit_control
            if dlg is None:
                return
            try:
                dlg.toFront()
            except Exception:
                log.trace("panel", "dialog.toFront failed")
            if edit is not None:
                try:
                    edit.setFocus()
                except Exception:
                    log.trace("panel", "edit setFocus failed")

        def _schedule_raise_floater(self):
            gen = self._raise_gen + 1
            self._raise_gen = gen

            def _tick():
                if self._raise_gen != gen or not self._floater_is_open():
                    return
                self._raise_floater()

            timer = threading.Timer(0.05, _tick)
            timer.daemon = True
            timer.start()

        def _try_formula_reference_pick(self, picked_addr):
            """Append a clicked cell reference while editing a formula in the floater."""
            edit = self._edit_target_addr()
            if edit is None or picked_addr is None or _addr_same(edit, picked_addr):
                return False
            if _addr_same(picked_addr, self._last_ref_pick_addr):
                return True
            text = _normalize_formula_text(self._floater_text())
            if not _formula_expects_reference(text):
                log.debug("panel", "ref pick skipped — formula %r does not expect reference"
                          % text[:80])
                return False
            ref = _format_cell_ref(self.document, picked_addr, edit)
            new_text = text + ref
            self.panel_text = new_text
            self._floater_user_editing = True
            self._last_ref_pick_addr = _copy_addr(picked_addr)
            if self.edit_control is not None:
                try:
                    self._syncing = True
                    self.edit_control.setText(new_text)
                    self._syncing = False
                    self.edit_control.setFocus()
                    _edit_caret_to_end(self.edit_control)
                except Exception:
                    self._syncing = False
            log.info("panel", "appended %s to formula (now %r)" % (ref, new_text[:80]))
            self._restore_edit_cell_snapshot()
            self._schedule_raise_floater()
            return True

        def _uses_input_bar(self):
            return _use_formula_input_bar()

        def _focus_input_bar_for_offscreen(self, controller=None):
            if self._input_bar_focused:
                return
            ctrl = controller or self._effective_controller()
            target = self._edit_target_addr() or self.active_addr
            if ctrl is None or target is None:
                return
            self._hide_panel()
            self._edit_addr = _copy_addr(target)
            if _focus_formula_input_line(self.ctx, ctrl, self.document, target):
                self._input_bar_focused = True
                self._panel_state.set("inputbar", _format_addr(target))

        def _clear_input_bar_steering(self, controller=None, *, restore_grid=False, end_edit=False):
            """Stop steering to the formula bar without disturbing an in-progress edit."""
            if not self._input_bar_focused:
                return
            self._input_bar_focused = False
            self._off_screen_streak = 0
            ctrl = controller or self._effective_controller()
            if end_edit:
                _detach_calc_from_edit(self.ctx, ctrl)
            if restore_grid:
                _focus_calc_view(ctrl)
            self._panel_state.set("hidden", "formula bar steering ended")

        def _finish_input_bar_edit(self):
            """After Enter in the formula bar, let Calc commit then drop steering flags."""
            self._enter_cleanup_gen += 1
            gen = self._enter_cleanup_gen

            def _later():
                if gen != self._enter_cleanup_gen or self._retired:
                    return
                self._clear_input_bar_steering(end_edit=False)
                self._cell_edit_active = False
                self._edit_addr = None

            threading.Timer(0.12, _later).start()

        def _release_input_bar_focus(self, controller=None, *, restore_grid=False, end_edit=True):
            if not self._input_bar_focused:
                return
            self._enter_cleanup_gen += 1
            self._clear_input_bar_steering(
                controller, restore_grid=restore_grid, end_edit=end_edit)

        def _floater_is_open(self):
            return self._floater_visible and self.dialog is not None

        def _remove_listeners(self):
            if self._selection_listener is not None and self.controller is not None:
                try:
                    self.controller.removeSelectionChangeListener(
                        self._selection_listener)
                except Exception:
                    log.exception("panel", "remove selection listener failed")
            self._selection_listener = None
            if self._modify_listener is not None and self.document is not None:
                try:
                    self.document.removeModifyListener(self._modify_listener)
                except Exception:
                    log.exception("panel", "remove modify listener failed")
            self._modify_listener = None
            if self._paint_listener is not None:
                for win in self._paint_windows:
                    try:
                        win.removePaintListener(self._paint_listener)
                    except Exception:
                        log.exception("panel", "remove paint listener failed")
            self._paint_listener = None
            self._paint_windows = []
            if self._adjust_listener is not None:
                for win in self._adjust_windows:
                    try:
                        win.removeAdjustmentListener(self._adjust_listener)
                    except Exception:
                        log.exception("panel", "remove adjustment listener failed")
            self._adjust_listener = None
            self._adjust_windows = []
            self._stop_viewport_watch()
            self._remove_input_handler()
            self._hide_panel()

        def retire(self):
            """Stop using this panel without removing listeners (safe in UNO callbacks)."""
            self._retired = True
            self._stop_viewport_watch()
            self._hide_panel()
            self.controller = None
            self.document = None

        def dispose(self):
            log.info("panel", "disposing controller")
            self._hide_panel()
            self._remove_listeners()
            self.controller = None
            self.document = None

        def _visible_range_key(self):
            pane = _view_pane(self._effective_controller())
            vis = pane.getVisibleRange()
            return (vis.Sheet, vis.StartColumn, vis.EndColumn, vis.StartRow, vis.EndRow)

        def _hook_paint_listener(self):
            """Scroll does not emit frame CONTEXT_CHANGED; paint on grid + chrome."""
            ctrl = self._effective_controller()
            if ctrl is None:
                return
            frame = ctrl.getFrame()
            if frame is None:
                log.warn("panel", "no frame for paint listener")
                return
            windows = []
            seen_win = set()
            for root in (frame.getComponentWindow(), frame.getContainerWindow()):
                for win in _enum_vcl_windows(root, seen_win):
                    windows.append(win)
            if not windows:
                log.warn("panel", "no view window for paint listener")
                return
            try:
                self._last_visible_key = self._visible_range_key()
            except Exception:
                self._last_visible_key = None
            self._paint_listener = _PaintListener(self)
            self._paint_windows = windows
            for win in windows:
                try:
                    win.addPaintListener(self._paint_listener)
                except Exception:
                    log.exception("panel", "addPaintListener failed")
            log.info("panel", "paint listener on %d vcl window(s)" % len(windows))

        def _hook_scroll_listeners(self):
            """Scrollbar drags do not reach the Calc controller — hook VCL scroll bars."""
            ctrl = self._effective_controller()
            if ctrl is None:
                return
            frame = ctrl.getFrame()
            if frame is None:
                return
            if self._adjust_listener is None:
                self._adjust_listener = _AdjustListener(self)
            hooked = []
            hooked_ids = {id(w) for w in self._adjust_windows}
            seen_win = set()
            for root in (frame.getComponentWindow(), frame.getContainerWindow()):
                for win in _enum_vcl_windows(root, seen_win):
                    if id(win) in hooked_ids:
                        continue
                    try:
                        win.addAdjustmentListener(self._adjust_listener)
                        hooked.append(win)
                    except Exception:
                        pass
            if hooked:
                self._adjust_windows.extend(hooked)
                log.info("panel", "scroll adjustment listener on %d vcl window(s)"
                         % len(hooked))

        def _stop_viewport_watch(self):
            self._viewport_watch_gen += 1
            self._viewport_watch_timer = None

        def _sync_viewport_watch(self):
            """While editing a formula cell, nudge repaints so scroll is noticed."""
            want = (
                not self._retired
                and self._cell_edit_active
                and self._should_track_cell()
                and not self._user_dismissed
            )
            if not want:
                self._stop_viewport_watch()
                return
            if self._viewport_watch_timer is not None:
                return
            gen = self._viewport_watch_gen
            self._schedule_viewport_watch(gen)

        def _schedule_viewport_watch(self, gen):
            def _tick():
                if gen != self._viewport_watch_gen or self._retired:
                    return
                self._viewport_watch_timer = None
                try:
                    ctrl = self._effective_controller()
                    if ctrl is not None:
                        frame = ctrl.getFrame()
                        if frame is not None:
                            for root in (
                                frame.getComponentWindow(),
                                frame.getContainerWindow(),
                            ):
                                if root is not None and hasattr(root, "invalidate"):
                                    root.invalidate(0)
                                    break
                except Exception:
                    log.trace("panel", "viewport watch invalidate failed")
                if (
                    gen == self._viewport_watch_gen
                    and not self._retired
                    and self._cell_edit_active
                    and self._should_track_cell()
                    and not self._user_dismissed
                ):
                    self._schedule_viewport_watch(gen)

            timer = threading.Timer(_VIEWPORT_WATCH_SEC, _tick)
            timer.daemon = True
            self._viewport_watch_timer = timer
            timer.start()

        def _hook_input_handler(self):
            """Wheel/scrollbar/keyboard scroll bypass frame paint — hook controller input."""
            ctrl = self._effective_controller()
            if ctrl is None:
                return
            try:
                self._input_handler = _ViewScrollHandler(self)
                if hasattr(ctrl, "addKeyHandler"):
                    ctrl.addKeyHandler(self._input_handler)
                if hasattr(ctrl, "addMouseClickHandler"):
                    ctrl.addMouseClickHandler(self._input_handler)
                log.debug("panel", "view input handlers on controller")
            except Exception:
                log.exception("panel", "input handler attach failed")
                self._input_handler = None

        def _remove_input_handler(self):
            ctrl = self.controller
            handler = self._input_handler
            if ctrl is None or handler is None:
                self._input_handler = None
                return
            try:
                if hasattr(ctrl, "removeKeyHandler"):
                    ctrl.removeKeyHandler(handler)
            except Exception:
                log.exception("panel", "remove key handler failed")
            try:
                if hasattr(ctrl, "removeMouseClickHandler"):
                    ctrl.removeMouseClickHandler(handler)
            except Exception:
                log.exception("panel", "remove mouse handler failed")
            self._input_handler = None

        def _on_view_input(self, reason):
            if self._retired:
                return
            log.trace("panel", "view input (%s)" % reason)
            self._refresh_view()

        def _on_view_paint(self):
            if self._retired or self._effective_controller() is None or self._paint_busy:
                return
            self._paint_busy = True
            try:
                try:
                    key = self._visible_range_key()
                except Exception:
                    return
                changed = key != self._last_visible_key
                self._last_visible_key = key
                if changed:
                    log.debug("panel", "visible range changed (paint)")
                if self._floater_is_open():
                    self._update_panel_visibility()
                elif self._input_bar_focused and self._uses_input_bar():
                    self._update_panel_visibility()
                else:
                    self._update_active_cell()
                    self._update_panel_visibility()
            finally:
                self._paint_busy = False

        def _effective_controller(self):
            """Active Calc view for reads (getCurrentController may differ from attach-time)."""
            if self.document is not None:
                try:
                    cur = self.document.getCurrentController()
                    if cur is not None and hasattr(cur, "getVisibleRange"):
                        return cur
                except Exception:
                    pass
            return self.controller

        def on_selection_changed(self):
            if self._retired:
                return
            log.debug("panel", "selection changed")
            if getattr(self, "_minimal", False):
                self._complete_attach()
            doc = self.document
            if doc is None:
                return
            try:
                key = _document_key(doc)
                if self is not _doc_controllers.get(key):
                    return
                if self._floater_is_open() and not self._uses_input_bar():
                    ctrl = self._effective_controller()
                    picked = None
                    if ctrl is not None:
                        try:
                            picked = _cell_address(ctrl.getSelection())
                        except Exception:
                            pass
                    if self._try_formula_reference_pick(picked):
                        return
                    return
                if self._input_bar_focused and self._uses_input_bar():
                    ctrl = self._effective_controller()
                    picked = None
                    target = self._edit_target_addr()
                    if ctrl is not None:
                        try:
                            picked = _cell_address(ctrl.getSelection())
                        except Exception:
                            pass
                    if (picked is not None and target is not None
                            and not _addr_same(picked, target)):
                        self._release_input_bar_focus(
                            ctrl, restore_grid=False, end_edit=False)
                self._refresh_view()
            except Exception:
                log.exception("panel", "selection failed")

        def on_document_modified(self):
            if self._retired:
                return
            log.trace("panel", "document modified")
            if self._floater_is_open():
                self._restore_edit_cell_snapshot()
                return
            if self._should_track_cell() and not self._user_dismissed:
                self._cell_edit_active = True
            if not self._floater_user_editing:
                self._sync_panel_text_from_edit()
            self._refresh_view()

        def on_view_changed(self):
            """Called on frame CONTEXT_CHANGED (scroll / view updates)."""
            if self._retired:
                return
            log.trace("panel", "view changed")
            self._refresh_view()

        def _refresh_view(self):
            if self._retired or self.document is None:
                return
            ctrl = self._effective_controller()
            if ctrl is None:
                return
            try:
                key = self._visible_range_key()
                if key != self._last_visible_key:
                    log.debug("panel", "visible range changed (refresh)")
                self._last_visible_key = key
            except Exception:
                pass
            if self._floater_is_open():
                self._update_panel_visibility(ctrl)
                return
            if self._input_bar_focused and self._uses_input_bar():
                self._update_panel_visibility(ctrl)
                return
            self._update_active_cell(ctrl)
            self._update_panel_visibility(ctrl)

        def _update_active_cell(self, controller=None):
            ctrl = controller or self._effective_controller()
            if self.document is None or ctrl is None:
                return
            try:
                addr = _cell_address(ctrl.getSelection())
            except Exception:
                log.exception("panel", "getSelection failed")
                addr = None
            if addr is None:
                self.active_addr = None
                self.panel_text = ""
                self._hide_panel()
                self._panel_state.set("hidden", "no selection")
                return
            if not _addr_same(self.active_addr, addr):
                self._user_dismissed = False
                self._cell_edit_active = False
                if self._floater_is_open():
                    self._hide_panel()
            self.active_addr = addr
            if not self._floater_is_open() and not self._floater_user_editing:
                try:
                    cell = self._cell(addr)
                    if cell is None:
                        self.panel_text = ""
                    else:
                        self.panel_text = _cell_display_text(cell)
                except Exception:
                    log.exception("panel", "read cell text failed for %s" % _format_addr(addr))
                    self.panel_text = ""
            log.trace("panel", "active %s text=%r" % (_format_addr(addr), self.panel_text[:80]))
            if (
                _config_applied
                and self._should_track_cell()
                and not self._user_dismissed
            ):
                self._cell_edit_active = True

        def _should_track_cell(self):
            addr = self._edit_target_addr()
            if addr is None:
                return False
            text = self._floater_text() if self._floater_is_open() else self.panel_text
            text = _normalize_formula_text(text)
            if text and text.startswith("="):
                return True
            return self._cell_has_content(addr)

        def _update_panel_visibility(self, controller=None):
            ctrl = controller or self._effective_controller()
            try:
                if self._floater_is_open() and not self._uses_input_bar():
                    return
                if not self._should_track_cell():
                    self._hide_panel()
                    self._release_input_bar_focus(ctrl)
                    self._panel_state.set("hidden", "not a formula cell")
                    log.debug("panel", "hidden: no formula/content at %s"
                              % _format_addr(self.active_addr))
                    return
                if self._user_dismissed:
                    return
                if not self._cell_edit_active:
                    self._hide_panel()
                    self._release_input_bar_focus(ctrl)
                    self._panel_state.set("hidden", "not editing — press Enter or double-click cell")
                    return
                target = self._edit_target_addr()
                in_view = _cell_in_visible_range(ctrl, target)
                vis = ctrl.getVisibleRange()
                if in_view:
                    if not (self._uses_input_bar() and self._input_bar_focused):
                        self._off_screen_streak = 0
                    self._hide_panel()
                    if self._uses_input_bar() and self._input_bar_focused:
                        pass
                    elif self._input_bar_focused:
                        self._release_input_bar_focus(
                            ctrl, restore_grid=True, end_edit=True)
                    self._panel_state.set(
                        "hidden",
                        "cell still visible — scroll formula cell off-screen for formula editor")
                    msg = "in-view|%s|%s" % (_format_addr(target), _format_vis(vis))
                    if msg != self._visibility_log:
                        self._visibility_log = msg
                        log.info("panel", "%s still in viewport %s"
                                 % (_format_addr(target), _format_vis(vis)))
                        log.info("panel",
                                 "Calc keeps the active cell visible when you scroll with "
                                 "the wheel — drag the scrollbar, or put the formula in a "
                                 "distant row (e.g. A1000) then scroll with the scrollbar")
                else:
                    self._off_screen_streak += 1
                    msg = "off-screen|%s|%s" % (_format_addr(target), _format_vis(vis))
                    if msg != self._visibility_log:
                        self._visibility_log = msg
                        if self._uses_input_bar():
                            log.info("panel", "%s off-screen (viewport %s) — focusing formula input bar"
                                     % (_format_addr(target), _format_vis(vis)))
                        else:
                            log.info("panel", "%s off-screen (viewport %s) — showing formula floater"
                                     % (_format_addr(target), _format_vis(vis)))
                    if self._uses_input_bar():
                        if (self._off_screen_streak >= _INPUT_BAR_OFF_SCREEN_FOCUS_STREAK
                                and not self._input_bar_focused):
                            self._focus_input_bar_for_offscreen(ctrl)
                    elif not self._floater_is_open():
                        self._show_panel(ctrl)
            finally:
                self._sync_viewport_watch()

        def _sync_panel_text_from_edit(self):
            """Keep panel_text fresh from the in-cell / formula-bar edit while floater is closed."""
            if self.active_addr is None:
                return
            ctrl = self._effective_controller()
            live = _query_uno_string_state(self.ctx, ctrl, ".uno:Formula")
            if live is not None:
                self.panel_text = _normalize_formula_text(live)
                return
            try:
                self.panel_text = _cell_display_text(self._cell(self.active_addr))
            except Exception:
                log.trace("panel", "sync panel text from cell failed")

        def _seed_floater_text(self, controller):
            """Load floater text once when it opens (cell + live edit line)."""
            self._floater_user_editing = False
            self._sync_panel_text_from_edit()
            self.panel_text = _normalize_formula_text(self.panel_text)
            log.debug("panel", "floater seeded with %r" % self.panel_text[:80])

        def _cell_has_content(self, addr):
            if self.document is None:
                return False
            try:
                cell = self._cell(addr)
                if cell is None:
                    return False
                return bool(cell.getString()) or bool(cell.getFormula())
            except Exception:
                log.exception("panel", "cell_has_content failed")
                return False

        def _sheet(self, addr):
            if self.document is None:
                return None
            return self.document.Sheets.getByIndex(addr.Sheet)

        def _cell(self, addr):
            sheet = self._sheet(addr)
            if sheet is None:
                return None
            return sheet.getCellByPosition(addr.Column, addr.Row)

        def _refresh_panel_text(self):
            if self.active_addr is None or self._floater_user_editing:
                return
            try:
                text = _cell_display_text(self._cell(self.active_addr))
                self.panel_text = text
                if self.edit_control is not None and not self._syncing:
                    self._syncing = True
                    self.edit_control.setText(text)
                    self._syncing = False
            except Exception:
                log.exception("panel", "refresh panel text failed")

        def _commit_to_cell(self, text):
            if self.active_addr is None:
                return
            try:
                cell = self._cell(self.active_addr)
                if text.startswith("="):
                    cell.setFormula(text)
                else:
                    cell.setString(text)
                self.panel_text = text
                log.debug("panel", "committed to %s" % _format_addr(self.active_addr))
            except Exception:
                log.exception("panel", "commit to cell failed")

        def _commit_panel_and_close(self):
            if not self._floater_is_open() or self._committing:
                return
            text = _normalize_formula_text(self._floater_text())
            if _formula_expects_reference(text):
                log.info("panel", "commit deferred — pick a cell or finish the formula")
                return
            self._committing = True
            self._floater_visible = False
            try:
                addr = self._edit_target_addr()
                ctrl = self._effective_controller()
                self._hide_panel()
                _commit_formula_to_calc(self.ctx, ctrl, self.document, addr, text)
                self._cell_edit_active = False
                log.info("panel", "formula floater committed and closed")
            finally:
                self._committing = False

        def _hook_floater_key_handler(self):
            ctrl = self._effective_controller()
            if ctrl is None or not hasattr(ctrl, "addKeyHandler"):
                return
            try:
                self._floater_key_handler = _FloaterKeyHandler(self)
                ctrl.addKeyHandler(self._floater_key_handler)
            except Exception:
                log.exception("panel", "floater key handler attach failed")
                self._floater_key_handler = None

        def _remove_floater_key_handler(self):
            ctrl = self.controller
            handler = self._floater_key_handler
            if ctrl is None or handler is None:
                self._floater_key_handler = None
                return
            try:
                if hasattr(ctrl, "removeKeyHandler"):
                    ctrl.removeKeyHandler(handler)
            except Exception:
                log.exception("panel", "floater key handler remove failed")
            self._floater_key_handler = None

        def _show_panel(self, controller=None):
            if _use_formula_input_bar():
                log.debug("panel", "floating panel disabled (formula input bar mode)")
                self._focus_input_bar_for_offscreen(controller)
                return
            if self._floater_is_open():
                return
            ctrl = controller or self._effective_controller()
            if ctrl is None or self.active_addr is None or self.document is None:
                return
            self._seed_floater_text(ctrl)
            self._edit_addr = _copy_addr(self.active_addr)
            self._last_ref_pick_addr = None
            self._snapshot_edit_cell()
            _select_cell(ctrl, self.document, self._edit_addr)
            _detach_calc_from_edit(self.ctx, ctrl)
            px, py, pw, ph, parent_win = _panel_anchor_rect(
                ctrl, self.document, self._edit_addr)
            sheet = self.document.Sheets.getByIndex(self._edit_addr.Sheet)
            cell = sheet.getCellByPosition(
                self._edit_addr.Column, self._edit_addr.Row)
            floater_style = _cell_floater_style(cell, sheet, self._edit_addr)
            log.info("panel", "creating formula floater for %s at %d,%d %dx%d"
                     % (_format_addr(self._edit_addr), px, py, pw, ph))
            try:
                smgr = self.ctx.ServiceManager
                dlg_model = smgr.createInstanceWithContext(
                    "com.sun.star.awt.UnoControlDialogModel", self.ctx)
                dlg_model.PositionX = 0
                dlg_model.PositionY = 0
                dlg_model.Width = _px_to_hundredth_mm(pw)
                dlg_model.Height = _px_to_hundredth_mm(ph)
                dlg_model.Title = ""
                dlg_model.Closeable = False
                dlg_model.Moveable = False
                dlg_model.Sizeable = False
                dlg_model.DesktopAsParent = False
                try:
                    dlg_model.DefaultButton = 0
                    dlg_model.BackgroundColor = floater_style["bg"]
                except Exception:
                    pass

                pad = 0
                edit_model = dlg_model.createInstance(
                    "com.sun.star.awt.UnoControlEditModel")
                edit_model.PositionX = pad
                edit_model.PositionY = pad
                edit_model.Width = max(8, _px_to_hundredth_mm(pw - 2 * pad))
                edit_model.Height = max(8, _px_to_hundredth_mm(ph - 2 * pad))
                edit_model.MultiLine = False
                edit_model.Border = 0
                edit_model.Text = self.panel_text
                edit_model.BackgroundColor = floater_style["bg"]
                edit_model.TextColor = floater_style["fg"]
                edit_model.FontHeight = floater_style["font_height"]
                edit_model.FontName = floater_style["font_name"]
                try:
                    from com.sun.star.awt.VerticalAlign import MIDDLE
                    edit_model.VerticalAlign = MIDDLE
                except Exception:
                    pass
                dlg_model.insertByName("FormulaEdit", edit_model)

                dialog = smgr.createInstanceWithContext(
                    "com.sun.star.awt.UnoControlDialog", self.ctx)
                dialog.setModel(dlg_model)

                toolkit = smgr.createInstanceWithContext(
                    "com.sun.star.awt.Toolkit", self.ctx)
                dialog.setVisible(False)
                parent_peer = None
                if parent_win is not None:
                    try:
                        parent_peer = parent_win.getPeer()
                    except Exception:
                        log.trace("panel", "component getPeer failed")
                dialog.createPeer(toolkit, parent_peer)

                self.edit_control = dialog.getControl("FormulaEdit")
                _place_floater_dialog(dialog, self.edit_control, px, py, pw, ph)
                self._text_listener = _TextListener(self)
                self._edit_key_listener = _EditKeyListener(self)
                self.edit_control.addTextListener(self._text_listener)
                self.edit_control.addKeyListener(self._edit_key_listener)
                self._hook_floater_key_handler()
                dialog.setVisible(True)
                _place_floater_dialog(dialog, self.edit_control, px, py, pw, ph)
                try:
                    self.edit_control.setFocus()
                except Exception:
                    pass
                _edit_caret_to_end(self.edit_control)
                try:
                    dialog.toFront()
                except Exception:
                    log.exception("panel", "dialog.toFront failed")
                self.dialog = dialog
                self._floater_visible = True
                self._panel_state.set("shown", _format_addr(self._edit_addr))
                log.info("panel", "formula floater visible")
            except Exception:
                log.exception("panel", "show panel failed")
                self._floater_visible = False
                self.dialog = None
                self.edit_control = None
                self._text_listener = None
                self._edit_key_listener = None
                self._remove_floater_key_handler()
                self._panel_state.set("hidden", "show failed")

        def _hide_panel(self):
            if not self._floater_visible and self.dialog is None:
                return
            log.debug("panel", "hiding formula floater")
            dlg = self.dialog
            edit = self.edit_control
            self._floater_visible = False
            self.dialog = None
            self.edit_control = None
            self._floater_user_editing = False
            self._edit_addr = None
            self._last_ref_pick_addr = None
            self._ref_pick_armed = False
            self._edit_cell_snapshot = None
            text_l = self._text_listener
            key_l = self._edit_key_listener
            self._text_listener = None
            self._edit_key_listener = None
            self._remove_floater_key_handler()
            if edit is not None:
                try:
                    if text_l is not None:
                        edit.removeTextListener(text_l)
                except Exception:
                    pass
                try:
                    if key_l is not None:
                        edit.removeKeyListener(key_l)
                except Exception:
                    pass
            if dlg is not None:
                try:
                    dlg.setVisible(False)
                    dlg.dispose()
                except Exception:
                    log.exception("panel", "hide panel failed")


    class _TextListener(unohelper.Base, XTextListener):
        def __init__(self, panel):
            self.panel = panel

        def textChanged(self, event):
            if self.panel._syncing:
                return
            self.panel._floater_user_editing = True
            self.panel._last_ref_pick_addr = None
            self.panel.panel_text = _normalize_formula_text(event.Source.getText())

        def disposing(self, event):
            pass


    class _EditKeyListener(unohelper.Base, XKeyListener):
        def __init__(self, panel):
            self.panel = panel

        def keyPressed(self, event):
            if not self.panel._floater_is_open() or self.panel._committing:
                return
            code = _key_code_from_event(event)
            if _is_return_key(code):
                self.panel._commit_panel_and_close()
            elif _is_escape_key(code):
                self.panel._user_dismissed = True
                self.panel._cell_edit_active = False
                self.panel._hide_panel()

        def keyReleased(self, event):
            pass

        def disposing(self, event):
            pass


    class _FloaterKeyHandler(unohelper.Base, XKeyHandler):
        """Catch Return/Esc on the Calc controller while the floater is open."""

        def __init__(self, panel):
            self.panel = panel

        def keyPressed(self, event):
            if not self.panel._floater_is_open() or self.panel._committing:
                return False
            code = _key_code_from_event(event)
            if _is_return_key(code):
                self.panel._commit_panel_and_close()
                return True
            if _is_escape_key(code):
                self.panel._user_dismissed = True
                self.panel._cell_edit_active = False
                self.panel._hide_panel()
                return True
            return False

        def keyReleased(self, event):
            return False

        def disposing(self, event):
            pass


    class _ViewScrollHandler(unohelper.Base, XKeyHandler, XMouseClickHandler):
        """Refresh panel after scroll keys, wheel, or scrollbar interaction."""

        def __init__(self, panel):
            self.panel = panel

        def keyPressed(self, event):
            return False

        def keyReleased(self, event):
            if self.panel._floater_is_open() or self.panel._committing:
                return False
            code = _key_code_from_event(event)
            if self.panel._input_bar_focused and self.panel._uses_input_bar():
                if _is_escape_key(code):
                    self.panel._user_dismissed = True
                    self.panel._cell_edit_active = False
                    self.panel._release_input_bar_focus(
                        restore_grid=True, end_edit=True)
                    self.panel._hide_panel()
                elif _is_return_key(code):
                    self.panel._finish_input_bar_edit()
                self.panel._on_view_input("key")
                return False
            if _is_edit_start_key(code):
                self.panel._user_dismissed = False
                if self.panel._should_track_cell():
                    self.panel._cell_edit_active = True
                    log.debug("panel", "edit session started (key %d)" % code)
            elif _is_escape_key(code):
                self.panel._user_dismissed = True
                self.panel._cell_edit_active = False
                if self.panel._input_bar_focused:
                    self.panel._release_input_bar_focus(
                        restore_grid=True, end_edit=True)
                self.panel._hide_panel()
            self.panel._on_view_input("key")
            return False

        def mousePressed(self, event):
            if self.panel._floater_is_open() and not self.panel._uses_input_bar():
                if self.panel._ref_pick_mode():
                    self.panel._ref_pick_armed = True
                return False
            self.panel._on_view_input("mouse")
            return False

        def mouseReleased(self, event):
            if self.panel._floater_is_open() and not self.panel._uses_input_bar():
                if self.panel._ref_pick_armed:
                    self.panel._ref_pick_armed = False
                ctrl = self.panel._effective_controller()
                picked = None
                if ctrl is not None:
                    try:
                        picked = _cell_address(ctrl.getSelection())
                    except Exception:
                        pass
                self.panel._try_formula_reference_pick(picked)
                self.panel._restore_edit_cell_snapshot()
                self.panel._schedule_raise_floater()
                return False
            self.panel._on_view_input("mouse")
            try:
                if (int(event.ClickCount) >= 2 and not self.panel._user_dismissed
                        and self.panel._should_track_cell()):
                    self.panel._user_dismissed = False
                    self.panel._cell_edit_active = True
                    log.debug("panel", "edit session started (double-click)")
            except Exception:
                pass
            return False

        def disposing(self, event):
            pass


    class _AdjustListener(unohelper.Base, XAdjustmentListener):
        """Scrollbar thumb drag — Calc controller mouse handlers never see this."""

        def __init__(self, panel):
            self.panel = panel

        def adjustmentValueChanged(self, event):
            self.panel._on_view_input("scroll")

        def disposing(self, event):
            pass


    class _PaintListener(unohelper.Base, XPaintListener):
        def __init__(self, panel):
            self.panel = panel
            self._paint_count = 0

        def windowPaint(self, event):
            self._paint_count += 1
            if self._paint_count == 1:
                log.debug("panel", "first windowPaint on controller=%#x"
                         % (id(self.panel.controller) if self.panel.controller else 0))
            self.panel._on_view_paint()

        def disposing(self, event):
            pass


    class _SelectionListener(unohelper.Base, XSelectionChangeListener):
        def __init__(self, panel):
            self.panel = panel

        def selectionChanged(self, event):
            self.panel.on_selection_changed()

        def disposing(self, event):
            log.trace("panel", "selection listener disposing")


    class _ModifyListener(unohelper.Base, XModifyListener):
        def __init__(self, panel):
            self.panel = panel

        def modified(self, event):
            self.panel.on_document_modified()

        def disposing(self, event):
            pass


    class _DocumentEventListener(unohelper.Base, XEventListener):
        """Attach to Calc views when the document creates a view or selection moves."""

        def __init__(self, ctx):
            self.ctx = ctx

        def notifyEvent(self, event):
            name = getattr(event, "EventName", "")
            source = getattr(event, "Source", None)
            if name in ("OnViewCreated", "OnLoad", "OnSelect", "OnCreate"):
                log.info("doc", "notifyEvent %s" % name)
            else:
                log.trace("doc", "notifyEvent %s" % name)
            try:
                if source is None or not source.supportsService(CALC_DOC):
                    return
                if name in ("OnViewCreated", "OnLoad", "OnSelect", "OnCreate"):
                    try:
                        cur = source.getCurrentController()
                    except Exception:
                        cur = None
                    panel = _ensure_panel_synced(self.ctx, cur, "doc:%s" % name)
                    if panel is not None:
                        panel._refresh_view()
            except Exception:
                log.exception("doc", "notifyEvent %s failed" % name)

        def disposing(self, event):
            pass


    class _CalcFrameListener(unohelper.Base, XFrameActionListener):
        def __init__(self, ctx):
            self.ctx = ctx

        def frameAction(self, event):
            action_ord = _frame_action_ord(event.Action)
            action_name = _FRAME_ACTION_NAMES.get(
                action_ord, str(event.Action))
            frame = event.Frame
            log.debug("frame", "frameAction %s frame=%s"
                      % (action_name, _frame_name(frame) if frame else "?"))
            try:
                if frame is None:
                    log.warn("frame", "frameAction %s with no frame" % action_name)
                    return
                _register_frame_listener(frame, self)
                if action_ord == FrameAction.COMPONENT_ATTACHED:
                    controller = _frame_controller(frame)
                    if controller is not None:
                        model = controller.getModel()
                        if model is not None and model.supportsService(CALC_DOC):
                            _panel_for_controller(
                                self.ctx, controller, action_name)
                elif action_ord == FrameAction.COMPONENT_DETACHING:
                    _detach_frame(frame)
                    _frames_with_listener.discard(id(frame))
                elif action_ord in (
                    FrameAction.FRAME_UI_ACTIVATED,
                    FrameAction.FRAME_ACTIVATED,
                    FrameAction.CONTEXT_CHANGED,
                ):
                    controller = _frame_controller(frame)
                    if controller is not None:
                        model = controller.getModel()
                        if model is not None and model.supportsService(CALC_DOC):
                            panel = _ensure_panel_synced(
                                self.ctx, controller, action_name)
                            _complete_panels_for_controller(controller)
                            if panel is not None:
                                panel._refresh_view()
            except Exception:
                log.exception("frame", "frameAction %s failed" % action_name)

        def disposing(self, event):
            log.debug("frame", "frame listener disposing")


    g = globals()
    g["_TextListener"] = _TextListener
    g["_EditKeyListener"] = _EditKeyListener
    g["_FloaterKeyHandler"] = _FloaterKeyHandler
    g["_PaintListener"] = _PaintListener
    g["_SelectionListener"] = _SelectionListener
    g["_ModifyListener"] = _ModifyListener
    g["_ViewScrollHandler"] = _ViewScrollHandler
    g["_AdjustListener"] = _AdjustListener
    g["FormulaPanelController"] = FormulaPanelController
    g["_CalcFrameListener"] = _CalcFrameListener
    g["_DocumentEventListener"] = _DocumentEventListener
    g["FrameAction"] = FrameAction
    g["XFrame"] = XFrame
    g["XController"] = XController
    g["XFrameActionListener"] = XFrameActionListener
    g["XTextListener"] = XTextListener
    g["XWindowListener"] = XWindowListener
    g["XViewPane"] = XViewPane
    g["XModifyListener"] = XModifyListener
    g["XSelectionChangeListener"] = XSelectionChangeListener
    _runtime_ready = True


# --- runtime ---

CALC_DOC = "com.sun.star.sheet.SpreadsheetDocument"
SHEET_CELL = "com.sun.star.sheet.SheetCell"

_desktop_hooked = False
_config_applied = False
_doc_controllers = {}
_frame_listener = None
_document_listeners = {}
_frames_with_listener = set()

_FRAME_ACTION_NAMES = None  # set in _init_runtime()


def _parse_job_environment(args):
    """Extract Environment NamedValues from com.sun.star.task.Job execute() args."""
    env = {}
    if args is None:
        return env
    try:
        for outer in args:
            if getattr(outer, "Name", None) != "Environment":
                continue
            inner = outer.Value
            if inner is None:
                continue
            for nv in inner:
                env[getattr(nv, "Name", "")] = getattr(nv, "Value", None)
    except Exception:
        log.exception("job", "parsing job Environment failed")
    return env


def _apply_calc_input_defaults(ctx):
    global _config_applied
    if _config_applied:
        log.trace("config", "Calc Input defaults already applied")
        return
    log.debug("config", "applying Calc Input defaults")
    try:
        smgr = ctx.ServiceManager
        provider = smgr.createInstanceWithContext(
            "com.sun.star.configuration.ConfigurationProvider", ctx)
        prop = uno.createUnoStruct("com.sun.star.beans.PropertyValue")
        prop.Name = "nodepath"
        prop.Value = "/org.openoffice.Office.Calc/Input"
        access = provider.createInstanceWithArguments(
            "com.sun.star.configuration.ConfigurationUpdateAccess", (prop,))
        access.setPropertyValue("SwitchToEditMode", True)
        access.setPropertyValue("ShowReference", True)
        access.commitChanges()
        _config_applied = True
        _reset_formula_ui_mode()
        mode = _formula_ui_mode()
        log.info("config", "Calc Input defaults applied (SwitchToEditMode, ShowReference)")
        if mode == FORMULA_UI_FLOATER:
            log.info("config", "off-screen formula editor: floating panel (LIKESHEETS_FORMULA_UI=floater)")
        else:
            log.info("config", "off-screen formula editor: formula input bar (default; unset LIKESHEETS_FORMULA_UI)")
    except Exception:
        log.exception("config", "Calc Input defaults failed")


def _format_addr(addr):
    if addr is None:
        return "none"
    return "sheet=%d col=%d row=%d" % (addr.Sheet, addr.Column, addr.Row)


def _format_vis(vis):
    return "sheet=%d cols=%d-%d rows=%d-%d" % (
        vis.Sheet, vis.StartColumn, vis.EndColumn, vis.StartRow, vis.EndRow)


def _cell_address(selection):
    if selection is None:
        log.trace("selection", "getSelection returned None")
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
        log.debug("selection", "unsupported selection type: %s"
                  % selection.getImplementationName())
    except Exception:
        log.exception("selection", "reading selection failed")
    return None


def _view_pane(controller):
    # Calc view controllers expose getVisibleRange directly; do not use
    # queryInterface(InterfaceClass) — that is Java-style and fails in pyuno.
    if hasattr(controller, "getVisibleRange"):
        return controller
    log.debug("view", "controller has no getVisibleRange, using as-is")
    return controller


def _cell_in_visible_range(controller, addr):
    try:
        pane = _view_pane(controller)
        vis = pane.getVisibleRange()
        if vis.Sheet != addr.Sheet:
            log.trace("visibility", "cell %s not on visible sheet %d"
                      % (_format_addr(addr), vis.Sheet))
            return False
        visible = (
            vis.StartColumn <= addr.Column <= vis.EndColumn
            and vis.StartRow <= addr.Row <= vis.EndRow
        )
        log.trace("visibility", "cell %s visible_range %s => %s"
                  % (_format_addr(addr), _format_vis(vis), visible))
        return visible
    except Exception:
        log.exception("visibility", "getVisibleRange failed for %s"
                      % _format_addr(addr))
        return False


def _cell_display_text(cell):
    formula = cell.getFormula()
    if formula:
        return _normalize_formula_text(formula)
    return cell.getString()


def _walk_frames(frames_container, seen=None):
    """Depth-first over XFrames (getCount/getByIndex). Skips cycles via *seen*."""
    if frames_container is None:
        return
    if seen is None:
        seen = set()
    try:
        n = int(frames_container.getCount())
    except Exception:
        log.exception("frames", "getCount failed")
        return
    for i in range(n):
        try:
            frame = frames_container.getByIndex(i)
        except Exception:
            log.exception("frames", "getByIndex(%d) failed" % i)
            continue
        key = id(frame)
        if key in seen:
            continue
        seen.add(key)
        yield frame
        try:
            yield from _walk_frames(frame.getFrames(), seen)
        except Exception:
            log.exception("frames", "enumerating child frames failed")


def _frame_name(frame):
    try:
        return frame.getName()
    except Exception:
        return repr(frame)


def _frame_controller(frame):
    try:
        return frame.getController()
    except Exception:
        log.debug("frame", "no controller on frame %s" % _frame_name(frame))
        return None


def _document_key(model):
    """One panel per spreadsheet document (id(frame) is not stable in pyuno)."""
    return id(model) if model is not None else None


def _model_has_live_panel(model):
    if model is None:
        return False
    for panel in _doc_controllers.values():
        try:
            if not panel._retired and panel.document == model:
                return True
        except Exception:
            pass
    return False


def _ensure_panel_synced(ctx, controller, reason=""):
    """Ensure the document panel exists and tracks *controller* (not in selection callbacks)."""
    panel = _panel_for_controller(ctx, controller, reason)
    if panel is not None and panel.controller is not controller:
        panel._switch_controller(controller)
    return panel


def _complete_panels_for_controller(controller):
    """Run deferred _complete_attach for minimal panels on this view."""
    if controller is None:
        return
    model = controller.getModel()
    panel = _doc_controllers.get(_document_key(model))
    if panel is not None and getattr(panel, "_minimal", False):
        panel._complete_attach()


def _panel_for_controller(ctx, controller, reason="", minimal=False):
    """Return or create the one panel for this spreadsheet document."""
    if controller is None:
        log.debug("attach", "skip: no controller (%s)" % reason)
        return None
    try:
        if not hasattr(controller, "getVisibleRange"):
            log.trace("attach", "skip: not a Calc view controller (%s)" % reason)
            return None
        model = controller.getModel()
        if model is None:
            log.debug("attach", "skip: controller has no model (%s)" % reason)
            return None
        if not model.supportsService(CALC_DOC):
            log.trace("attach", "skip: not Calc (%s)" % reason)
            return None
        key = _document_key(model)
        if key in _doc_controllers:
            return _doc_controllers[key]
        panel = FormulaPanelController(ctx, controller, minimal=minimal)
        _doc_controllers[key] = panel
        frame = controller.getFrame()
        log.info("attach", "FormulaPanelController frame=%s (%s)"
                 % (_frame_name(frame) if frame else "?", reason))
        return panel
    except Exception:
        log.exception("attach", "panel_for_controller failed (%s)" % reason)
        return None


def _attach_calc_controller(ctx, controller, reason=""):
    _panel_for_controller(ctx, controller, reason)


def _detach_frame(frame):
    controller = _frame_controller(frame)
    if controller is None:
        log.trace("detach", "no controller on frame=%s" % _frame_name(frame))
        return
    model = controller.getModel()
    key = _document_key(model)
    panel = _doc_controllers.pop(key, None)
    if panel is not None:
        log.info("detach", "disposing panel for frame=%s" % _frame_name(frame))
        panel.dispose()
    else:
        log.trace("detach", "no panel for frame=%s" % _frame_name(frame))


def _refresh_panel_for_frame(frame):
    if frame is None:
        return
    controller = _frame_controller(frame)
    if controller is None:
        return
    model = controller.getModel()
    panel = _doc_controllers.get(_document_key(model))
    if panel is not None:
        panel.on_view_changed()



def _register_frame_listener(frame, listener):
    name = _frame_name(frame)
    key = id(frame)
    if key in _frames_with_listener:
        return
    try:
        frame.addFrameActionListener(listener)
        _frames_with_listener.add(key)
        log.trace("frame", "registered frame listener on %s" % name)
    except Exception:
        log.exception("frame", "addFrameActionListener failed on %s" % name)


def _hook_desktop(ctx):
    global _desktop_hooked, _frame_listener
    if _desktop_hooked:
        log.debug("hook", "desktop already hooked")
        return

    smgr = ctx.ServiceManager
    desktop = smgr.createInstanceWithContext("com.sun.star.frame.Desktop", ctx)
    log.info("hook", "registering frame tree listeners")

    _frame_listener = _CalcFrameListener(ctx)
    seen = set()
    frame_count = 0
    for frame in _walk_frames(desktop.getFrames(), seen):
        frame_count += 1
        _register_frame_listener(frame, _frame_listener)
    log.info("hook", "initial frame scan: %d frames" % frame_count)

    # No global XTopWindowListener — opening Extension Manager / other modal
    # dialogs used to scan all frames here and could crash Calc.

    _desktop_hooked = True
    log.info("hook", "desktop hooks complete")
    _bootstrap_open_calc_panels(ctx, desktop)


def _bootstrap_open_calc_panels(ctx, desktop):
    """Attach panels for Calc frames that existed before the job registered listeners."""
    count = 0
    for frame in _walk_frames(desktop.getFrames()):
        controller = _frame_controller(frame)
        if controller is None:
            continue
        model = controller.getModel()
        if model is None or not model.supportsService(CALC_DOC):
            continue
        if _panel_for_controller(ctx, controller, "bootstrap") is not None:
            count += 1
    log.info("hook", "bootstrap Calc panels: %d" % count)


def _hook_document_events(ctx, model):
    if model is None or not model.supportsService(CALC_DOC):
        return
    key = id(model)
    if key in _document_listeners:
        return
    try:
        listener = _DocumentEventListener(ctx)
        model.addEventListener(listener)
        _document_listeners[key] = listener
        log.info("hook", "document event listener registered")
    except Exception:
        log.exception("hook", "document event listener failed")


def _attach_from_job_environment(ctx, env):
    """Register document hooks; panel attaches on first selection (view is ready then)."""
    frame = env.get("Frame")
    model = env.get("Model")
    if model is not None and model.supportsService(CALC_DOC):
        _hook_document_events(ctx, model)
    elif frame is not None:
        controller = _frame_controller(frame)
        if controller is not None:
            model = controller.getModel()
            if model is not None and model.supportsService(CALC_DOC):
                _hook_document_events(ctx, model)


def _run_job(ctx, args):
    _init_runtime()
    log.init(ctx)
    _reset_formula_ui_mode()
    env = _parse_job_environment(args)
    log.info("job", "LikeSheetsJob.execute() event=%r" % (env.get("EventName"),))
    try:
        _apply_calc_input_defaults(ctx)
        if not _desktop_hooked:
            _hook_desktop(ctx)
        _attach_from_job_environment(ctx, env)
        if _use_formula_input_bar():
            _hide_all_floater_panels()
        log.info("job", "done attached_views=%d formula_ui=%s"
                 % (len(_doc_controllers), _formula_ui_mode()))
        log.info("job", "LikeSheetsJob.execute() finished ok")
    except Exception:
        log.exception("job", "LikeSheetsJob.execute() failed")
        raise
    return None

class LikeSheetsJob(unohelper.Base, XJob):
    def __init__(self, ctx):
        self.ctx = ctx

    def execute(self, args):
        try:
            return _run_job(self.ctx, args)
        except Exception:
            try:
                print("LikeSheets: [error] job: execute failed\n%s"
                      % traceback.format_exc(), file=sys.stderr, flush=True)
            except Exception:
                pass
            raise


g_ImplementationHelper = unohelper.ImplementationHelper()
g_ImplementationHelper.addImplementation(
    LikeSheetsJob,
    "org.likesheets.LikeSheetsJob",
    ("com.sun.star.task.Job",),
)
