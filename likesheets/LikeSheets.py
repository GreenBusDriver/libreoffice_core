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
_FLOATER_HEIGHT_PX = 24
_KEY_RETURN = 1280
_KEY_ESCAPE = 1281


def _hundredth_mm_to_px(hmm):
    """Table column/row sizes use 1/100 mm."""
    if hmm is None or hmm <= 0:
        return 0
    return max(1, int(hmm * 96 / 2540))


def _window_screen_origin(win):
    """Sum parent offsets to approximate screen position."""
    x = y = 0
    while win is not None:
        try:
            ps = win.getPosSize()
            x += ps.X
            y += ps.Y
        except Exception:
            break
        try:
            win = win.getParent()
        except Exception:
            break
    return x, y


def _col_width_px(sheet, col):
    try:
        return _hundredth_mm_to_px(sheet.getColumns().getByIndex(col).Width) or 80
    except Exception:
        return 80


def _row_height_px(sheet, row):
    try:
        return _hundredth_mm_to_px(sheet.getRows().getByIndex(row).Height) or _FLOATER_HEIGHT_PX
    except Exception:
        return _FLOATER_HEIGHT_PX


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
    """Screen position/size for floater at the cell (clamped to viewport edge if off-screen)."""
    vis = ctrl.getVisibleRange()
    frame = ctrl.getFrame() if ctrl is not None else None
    comp = frame.getComponentWindow() if frame is not None else None
    grid_win = _find_largest_vcl_window(comp) if comp is not None else None
    if grid_win is None:
        return 80, 80, 200, _FLOATER_HEIGHT_PX
    sx, sy = _window_screen_origin(grid_win)
    ps = grid_win.getPosSize()
    gw = max(_FLOATER_MIN_WIDTH, ps.Width)
    gh = max(_FLOATER_HEIGHT_PX, ps.Height)
    sheet = doc.Sheets.getByIndex(addr.Sheet)
    cw = _col_width_px(sheet, addr.Column)
    ch = max(_row_height_px(sheet, addr.Row), _FLOATER_HEIGHT_PX)
    if vis.StartColumn <= addr.Column <= vis.EndColumn:
        x = sx + _sum_col_widths_px(sheet, vis.StartColumn, addr.Column)
    elif addr.Column < vis.StartColumn:
        x = sx
    else:
        x = sx + gw - cw
    if vis.StartRow <= addr.Row <= vis.EndRow:
        y = sy + _sum_row_heights_px(sheet, vis.StartRow, addr.Row)
    elif addr.Row < vis.StartRow:
        y = sy
    else:
        y = sy + gh - ch
    x = max(sx, min(x, sx + max(gw - cw, 0)))
    y = max(sy, min(y, sy + max(gh - ch, 0)))
    w = min(max(cw, _FLOATER_MIN_WIDTH), gw)
    return int(x), int(y), int(w), int(ch)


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
    if _runtime_ready:
        return

    from com.sun.star.awt import XTextListener, XWindowListener, XPaintListener
    from com.sun.star.awt import XKeyHandler, XKeyListener, XMouseClickHandler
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
        """Per Calc view: floating formula editor when the active cell leaves the viewport."""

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
            self._input_handler = None
            self._last_visible_key = None
            self._visibility_log = ""
            self._panel_state = log.StateTracker("panel", "hidden")
            self._paint_busy = False
            self._retired = False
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
            self._hook_input_handler()
            self._refresh_view()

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
            self._remove_input_handler()
            self._hide_panel()

        def retire(self):
            """Stop using this panel without removing listeners (safe in UNO callbacks)."""
            self._retired = True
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
                # Re-read selection on every paint (scroll may not fire selection events).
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
                self._refresh_view()
            except Exception:
                log.exception("panel", "selection failed")

        def on_document_modified(self):
            if self._retired:
                return
            log.trace("panel", "document modified")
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

        def _should_track_cell(self):
            if self.active_addr is None:
                return False
            text = self.panel_text
            if text and text.startswith("="):
                return True
            return self._cell_has_content(self.active_addr)

        def _update_panel_visibility(self, controller=None):
            ctrl = controller or self._effective_controller()
            if not self._should_track_cell():
                self._hide_panel()
                self._panel_state.set("hidden", "not a formula cell")
                log.debug("panel", "hidden: no formula/content at %s"
                          % _format_addr(self.active_addr))
                return
            if self._user_dismissed:
                return
            if not self._cell_edit_active:
                self._hide_panel()
                self._panel_state.set("hidden", "not editing — press Enter or double-click cell")
                return
            if _panel_skip_offscreen():
                if not self._floater_is_open():
                    log.info("panel", "debug: showing floater while editing %s"
                             % _format_addr(self.active_addr))
                    self._show_panel(ctrl)
                else:
                    self._refresh_panel_text()
                return
            in_view = _cell_in_visible_range(ctrl, self.active_addr)
            vis = ctrl.getVisibleRange()
            if in_view:
                self._hide_panel()
                self._panel_state.set(
                    "hidden",
                    "cell still visible — scroll formula cell off-screen for floating editor")
                msg = "in-view|%s|%s" % (_format_addr(self.active_addr), _format_vis(vis))
                if msg != self._visibility_log:
                    self._visibility_log = msg
                    log.info("panel", "%s still in viewport %s"
                             % (_format_addr(self.active_addr), _format_vis(vis)))
                    log.info("panel",
                             "Calc keeps the active cell visible when you scroll with "
                             "the wheel — drag the scrollbar, or put the formula in a "
                             "distant row (e.g. A1000) then Ctrl+Home")
            else:
                msg = "off-screen|%s|%s" % (_format_addr(self.active_addr), _format_vis(vis))
                if msg != self._visibility_log:
                    self._visibility_log = msg
                    log.info("panel", "%s off-screen (viewport %s) — showing formula panel"
                             % (_format_addr(self.active_addr), _format_vis(vis)))
                self._show_panel(ctrl)
                self._refresh_panel_text()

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
            if self.active_addr is None:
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
            self._committing = True
            try:
                text = self.panel_text
                if self.edit_control is not None:
                    try:
                        text = self.edit_control.getText()
                    except Exception:
                        pass
                self._user_dismissed = True
                self._cell_edit_active = False
                self._commit_to_cell(text)
                self._hide_panel()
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
            if self._floater_is_open():
                return
            ctrl = controller or self._effective_controller()
            if ctrl is None or self.active_addr is None or self.document is None:
                return
            px, py, pw, ph = _panel_anchor_rect(ctrl, self.document, self.active_addr)
            log.info("panel", "creating formula floater for %s at %d,%d %dx%d"
                     % (_format_addr(self.active_addr), px, py, pw, ph))
            try:
                smgr = self.ctx.ServiceManager
                dlg_model = smgr.createInstanceWithContext(
                    "com.sun.star.awt.UnoControlDialogModel", self.ctx)
                dlg_model.PositionX = px
                dlg_model.PositionY = py
                dlg_model.Width = pw
                dlg_model.Height = ph
                dlg_model.Title = ""
                dlg_model.Closeable = False
                dlg_model.Moveable = False
                dlg_model.Sizeable = False
                dlg_model.DesktopAsParent = True

                pad = 1
                edit_model = dlg_model.createInstance(
                    "com.sun.star.awt.UnoControlEditModel")
                edit_model.PositionX = pad
                edit_model.PositionY = pad
                edit_model.Width = max(8, pw - 2 * pad)
                edit_model.Height = max(8, ph - 2 * pad)
                edit_model.MultiLine = False
                edit_model.Border = 1
                edit_model.Text = self.panel_text
                dlg_model.insertByName("FormulaEdit", edit_model)

                dialog = smgr.createInstanceWithContext(
                    "com.sun.star.awt.UnoControlDialog", self.ctx)
                dialog.setModel(dlg_model)

                toolkit = smgr.createInstanceWithContext(
                    "com.sun.star.awt.Toolkit", self.ctx)
                dialog.setVisible(False)
                dialog.createPeer(toolkit, None)

                self.edit_control = dialog.getControl("FormulaEdit")
                self._text_listener = _TextListener(self)
                self._edit_key_listener = _EditKeyListener(self)
                self.edit_control.addTextListener(self._text_listener)
                self.edit_control.addKeyListener(self._edit_key_listener)
                self._hook_floater_key_handler()
                dialog.setVisible(True)
                try:
                    self.edit_control.setFocus()
                except Exception:
                    pass
                try:
                    dialog.toFront()
                except Exception:
                    log.exception("panel", "dialog.toFront failed")
                self.dialog = dialog
                self._floater_visible = True
                self._panel_state.set("shown", _format_addr(self.active_addr))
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
            self.panel._commit_to_cell(event.Source.getText())

        def disposing(self, event):
            pass


    class _EditKeyListener(unohelper.Base, XKeyListener):
        def __init__(self, panel):
            self.panel = panel

        def keyPressed(self, event):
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
            if not self.panel._floater_is_open():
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
            if _is_return_key(code) and not self.panel._user_dismissed:
                if self.panel._should_track_cell():
                    self.panel._cell_edit_active = True
                    log.debug("panel", "edit session started (Return)")
            elif _is_escape_key(code):
                self.panel._cell_edit_active = False
                self.panel._hide_panel()
            self.panel._on_view_input("key")
            return False

        def mousePressed(self, event):
            return False

        def mouseReleased(self, event):
            self.panel._on_view_input("mouse")
            try:
                if (int(event.ClickCount) >= 2 and not self.panel._user_dismissed
                        and self.panel._should_track_cell()):
                    self.panel._cell_edit_active = True
                    log.debug("panel", "edit session started (double-click)")
            except Exception:
                pass
            return False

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

def _panel_skip_offscreen():
    """Debug: LIKESHEETS_PANEL_ALWAYS=1 skips off-screen check (still requires edit mode)."""
    return os.environ.get("LIKESHEETS_PANEL_ALWAYS", "").strip().lower() in (
        "1", "true", "yes")


def _panel_always_visible():
    return _panel_skip_offscreen()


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
        log.info("config", "Calc Input defaults applied (SwitchToEditMode, ShowReference)")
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
        return formula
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
    env = _parse_job_environment(args)
    log.info("job", "LikeSheetsJob.execute() event=%r" % (env.get("EventName"),))
    try:
        _apply_calc_input_defaults(ctx)
        if not _desktop_hooked:
            _hook_desktop(ctx)
        _attach_from_job_environment(ctx, env)
        log.info("job", "done attached_views=%d" % len(_doc_controllers))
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
