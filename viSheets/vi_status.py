# -*- coding: utf-8 -*-
"""Window title, status line, and formula bar visibility."""

from __future__ import print_function

import vi_log as log
import vi_modes as modes
import vi_uno as u

_STATUS_BAR = "private:resource/statusbar/statusbar"
_status_bar_checked = False
_STATUS_PREFIX = " — vi:"


def ensure_status_bar_visible(ctx, controller):
    global _status_bar_checked
    if _status_bar_checked or controller is None:
        return
    try:
        frame = controller.getFrame()
        if frame is None:
            return
        lm = None
        if hasattr(frame, "getLayoutManager"):
            lm = frame.getLayoutManager()
        elif hasattr(frame, "LayoutManager"):
            lm = frame.LayoutManager
        if lm is not None and hasattr(lm, "isElementVisible"):
            if not lm.isElementVisible(_STATUS_BAR):
                if hasattr(lm, "requestElement"):
                    lm.requestElement(_STATUS_BAR)
                else:
                    u.dispatch(ctx, controller, ".uno:StatusBarVisible")
                log.info("status", "status bar shown")
        _status_bar_checked = True
    except Exception:
        log.exception("status", "ensure_status_bar_visible failed")


def _doc_title(panel, frame):
    stored = getattr(panel, "_doc_title", None)
    if stored:
        return stored
    title = ""
    try:
        title = frame.getTitle() or ""
    except Exception:
        pass
    if _STATUS_PREFIX in title:
        title = title.split(_STATUS_PREFIX, 1)[0]
    panel._doc_title = title
    return title


def _cursor_preview(text, pos, width=24):
    text = text or ""
    pos = max(0, min(int(pos), len(text)))
    if len(text) <= width:
        return text[:pos] + "|" + text[pos:]
    half = max(8, width // 2)
    start = max(0, pos - half)
    end = min(len(text), start + width)
    if end - start < width:
        start = max(0, end - width)
    snippet = text[start:end]
    pos_in = pos - start
    return snippet[:pos_in] + "|" + snippet[pos_in:]


def status_text(state):
    parts = [modes.mode_label_short(state.mode)]
    if state.repeat_count is not None:
        parts.append(str(state.repeat_count))
    if state.pending_command:
        parts.append("%s_" % state.pending_command)
    if state.mode in (modes.MODE_INSERT, modes.MODE_CELL_COMMAND):
        if state.edit_addr is not None:
            parts.append("@%s" % u.format_addr(state.edit_addr))
        n = len(state.edit_text)
        c = state.edit_cursor
        parts.append("cur %d/%d" % (c, n))
        preview = _cursor_preview(state.edit_text, state.edit_cursor, width=28)
        if preview:
            parts.append("[%s]" % preview)
    return " ".join(parts)


def _set_status_indicator(controller, text):
    try:
        if not hasattr(controller, "getStatusIndicator"):
            return
        ind = controller.getStatusIndicator()
        if ind is None:
            return
        ind.start(text, 100)
        ind.setText(text)
    except Exception:
        pass


def update(panel):
    try:
        controller = panel._effective_controller()
        if controller is None:
            return
        ensure_status_bar_visible(panel.ctx, controller)
        frame = controller.getFrame()
        if frame is None:
            return
        state = panel.state
        line = status_text(state)
        doc = _doc_title(panel, frame)
        if doc:
            frame.setTitle("%s%s%s" % (doc, _STATUS_PREFIX, line))
        else:
            frame.setTitle("vi:%s" % line)
        _set_status_indicator(controller, line)
    except Exception:
        log.exception("status", "update failed")
