# -*- coding: utf-8 -*-
"""Insert and CellCommand editing."""

from __future__ import print_function

import time

import vi_log as log
import vi_modes as modes
import vi_uno as u


def _safe_format_addr(addr):
    if addr is None:
        return "none"
    try:
        return u.format_addr(addr)
    except Exception:
        return "?"


def _log_edit(tag, state, controller, extra=""):
    sel = None
    if controller is not None:
        try:
            sel = u.cell_address(controller.getSelection())
        except Exception:
            pass
    want = state.edit_addr
    sel_ok = _same_addr(sel, want) if want is not None else True
    msg = (
        "mode=%s cell=%s sel=%s match=%s text=%d cur=%d formula_ui=%s"
        % (
            state.mode,
            _safe_format_addr(want),
            _safe_format_addr(sel),
            sel_ok,
            len(state.edit_text),
            state.edit_cursor,
            state.formula_ui_active,
        ))
    if extra:
        msg = "%s | %s" % (msg, extra)
    log.info("edit", "%s: %s" % (tag, msg))


def _word_end(text, pos):
    n = len(text)
    while pos < n and text[pos].isalnum():
        pos += 1
    while pos < n and text[pos].isspace():
        pos += 1
    return pos


def _word_start(text, pos):
    if pos <= 0:
        return 0
    pos -= 1
    while pos > 0 and text[pos].isspace():
        pos -= 1
    while pos > 0 and text[pos - 1].isalnum():
        pos -= 1
    return pos


def _delete_word(state):
    start = state.edit_cursor
    end = _word_end(state.edit_text, start)
    state.edit_text = state.edit_text[:start] + state.edit_text[end:]


def _same_addr(a, b):
    if a is None or b is None:
        return False
    try:
        return (
            int(a.Sheet) == int(b.Sheet)
            and int(a.Column) == int(b.Column)
            and int(a.Row) == int(b.Row)
        )
    except (TypeError, ValueError, AttributeError):
        return False


def _selection_drifted(controller, state):
    if state.edit_addr is None:
        return False
    if u.formula_expects_reference(state.edit_text):
        return False
    cur = u.cell_address(controller.getSelection())
    return not _same_addr(cur, state.edit_addr)


def _pull_live_formula(ctx, controller, state):
    """Merge Calc's live formula input line into the edit buffer when available."""
    if not state.edit_text.startswith("="):
        return False
    live = u.query_formula_state(ctx, controller)
    if live is None or live == state.edit_text:
        return False
    state.edit_text = live
    state.edit_cursor = len(state.edit_text)
    log.info("edit", "pulled live formula len=%d" % len(live))
    return True


def on_selection_changed(ctx, controller, document, state):
    """Handle mouse-driven cell reference picks during formula edit."""
    if state.mode not in (modes.MODE_INSERT, modes.MODE_CELL_COMMAND):
        return False
    if state.edit_addr is None:
        return False
    if not u.formula_expects_reference(state.edit_text):
        return False
    picked = u.cell_address(controller.getSelection())
    if picked is None or _same_addr(picked, state.edit_addr):
        return False
    if _same_addr(picked, state.last_ref_pick_addr):
        return True
    if _pull_live_formula(ctx, controller, state):
        state.last_ref_pick_addr = u.copy_addr(picked)
    else:
        ref = u.format_cell_ref(document, picked, state.edit_addr)
        state.edit_text = state.edit_text + ref
        state.edit_cursor = len(state.edit_text)
        state.last_ref_pick_addr = u.copy_addr(picked)
        log.info("edit", "formula ref pick: appended %s" % ref)
    u.select_cell(controller, document, state.edit_addr)
    _sync_edit(ctx, controller, document, state, commit=False)
    return True


def _abandon_stale_edit(state, controller, reason):
    cur = u.cell_address(controller.getSelection()) if controller else None
    log.info(
        "edit",
        "stale edit abandoned: edit=%s sel=%s reason=%s"
        % (_safe_format_addr(state.edit_addr), _safe_format_addr(cur), reason))
    state.reset_edit()
    state.mode = modes.MODE_COMMAND


def _ensure_edit_selection(controller, document, state):
    if state.edit_addr is None or controller is None or document is None:
        return
    cur = u.cell_address(controller.getSelection())
    if _same_addr(cur, state.edit_addr):
        return
    log.info(
        "edit",
        "selection_fix: grid=%s edit=%s (re-selecting edit cell)"
        % (u.format_addr(cur), u.format_addr(state.edit_addr)))
    u.select_cell(controller, document, state.edit_addr)


def _prepare_live_edit(ctx, controller, state):
    """Re-enter formula edit before each live EnterString sync.

    Calc's EnterString(DontCommit) ends with SetInputMode(NONE), so we must
    call SetInputMode before every live sync, not only the first.
    """
    u.dispatch(ctx, controller, ".uno:SetInputMode")
    u.dispatch(ctx, controller, ".uno:FocusInputLine")
    if not state.formula_ui_active:
        state.formula_ui_active = True
        log.info("edit", "formula_ui: live edit session started")


def _deactivate_formula_ui(ctx, controller, state, reason):
    if not state.formula_ui_active:
        log.info("edit", "formula_ui: AcceptFormula (%s, ui already inactive)" % reason)
    else:
        log.info("edit", "formula_ui: AcceptFormula (%s)" % reason)
    u.dispatch(ctx, controller, ".uno:AcceptFormula")
    state.formula_ui_active = False


def _sync_edit(ctx, controller, document, state, commit=False):
    if commit:
        _pull_live_formula(ctx, controller, state)
    else:
        _ensure_edit_selection(controller, document, state)
    text = state.edit_text
    if commit:
        if u.formula_expects_reference(text):
            log.info("edit", "commit deferred — finish formula or pick a cell")
            return False
        log.info(
            "edit",
            "sync_commit: len=%d cur=%d cell=%s"
            % (len(text), state.edit_cursor, u.format_addr(state.edit_addr)))
        ok = u.dispatch_enter_string(ctx, controller, text, commit=True)
        if ok:
            _deactivate_formula_ui(ctx, controller, state, "commit")
        else:
            log.warn("edit", "sync_commit: EnterString failed")
        return ok
    _ensure_edit_selection(controller, document, state)
    _prepare_live_edit(ctx, controller, state)
    ok = u.dispatch_enter_string(ctx, controller, text, commit=False)
    if not ok:
        log.warn("edit", "sync_live: EnterString failed len=%d" % len(text))
    return ok


def _insert_char(state, ch):
    pos = state.edit_cursor
    state.edit_text = state.edit_text[:pos] + ch + state.edit_text[pos:]
    state.edit_cursor = pos + 1


def _delete_char(state, before=False):
    text = state.edit_text
    pos = state.edit_cursor
    if before:
        if pos <= 0:
            return
        state.edit_text = text[:pos - 1] + text[pos:]
        state.edit_cursor = pos - 1
    else:
        if pos >= len(text):
            return
        state.edit_text = text[:pos] + text[pos + 1:]


def _handle_backspace_delete(ctx, controller, document, state, ch, code):
    if code in (u.KEY_BACKSPACE, 8) or ch == "\b":
        _delete_char(state, before=True)
        _sync_edit(ctx, controller, document, state, commit=False)
        return True
    if code in (u.KEY_DELETE, 127):
        _delete_char(state, before=False)
        _sync_edit(ctx, controller, document, state, commit=False)
        return True
    return False


def _insert_typed_char(state, ch, code, mod):
    ch_type = u.typing_char(ch, code)
    if not ch_type or len(ch_type) != 1 or not ch_type.isprintable():
        return False
    if u.is_ctrl(mod):
        return False
    if u.is_shift(mod) and ch_type.isalpha():
        ch_type = ch_type.upper()
    _insert_char(state, ch_type)
    return True


def start_typing(ctx, controller, document, state, ch, code, mod):
    """Command-mode printable: replace cell content and enter insert."""
    addr = u.cell_address(controller.getSelection())
    if addr is None:
        return False
    ch_type = u.typing_char(ch, code)
    if not ch_type or len(ch_type) != 1 or not ch_type.isprintable():
        return False
    if u.is_ctrl(mod) or u.is_alt(mod):
        return False
    state.edit_addr = u.copy_addr(addr)
    state.edit_text = ""
    state.edit_cursor = 0
    state.append_mode = False
    state.last_ref_pick_addr = None
    state.mode = modes.MODE_INSERT
    if u.is_shift(mod) and ch_type.isalpha():
        ch_type = ch_type.upper()
    _insert_char(state, ch_type)
    _sync_edit(ctx, controller, document, state, commit=False)
    _log_edit("start_typing", state, controller, "ch=%r" % ch_type)
    return True


def _check_cell_pending(state):
    if state.pending_command is None or state.pending_deadline is None:
        return
    if time.time() >= state.pending_deadline:
        state.clear_pending()


def _arm_cell_pending(state, ch):
    state.pending_command = ch
    state.pending_deadline = time.time() + modes.PENDING_TIMEOUT_MS / 1000.0


def enter_insert(ctx, controller, document, state, at_end=True):
    addr = u.cell_address(controller.getSelection())
    if addr is None:
        return
    text = u.cell_text(document, addr)
    state.edit_addr = u.copy_addr(addr)
    state.edit_text = text
    state.edit_cursor = len(text) if at_end else 0
    state.append_mode = at_end
    state.last_ref_pick_addr = None
    state.mode = modes.MODE_INSERT
    _sync_edit(ctx, controller, document, state, commit=False)
    _log_edit("insert_enter", state, controller, "begin=%s" % (not at_end))


def enter_cell_command(ctx, controller, document, state, from_insert=False):
    prev_mode = state.mode
    addr = state.edit_addr or u.cell_address(controller.getSelection())
    if addr is None:
        log.info("edit", "cell_command: no address -> command mode")
        state.mode = modes.MODE_COMMAND
        return
    if state.edit_addr is None:
        state.edit_addr = u.copy_addr(addr)
    elif prev_mode != modes.MODE_INSERT:
        state.edit_text = u.cell_text(document, state.edit_addr)
    state.edit_cursor = min(state.edit_cursor, len(state.edit_text))
    state.mode = modes.MODE_CELL_COMMAND
    if from_insert:
        _log_edit(
            "cell_command", state, controller,
            "from insert: skip sync (Esc #1 -> CELL)")
    else:
        _sync_edit(ctx, controller, document, state, commit=False)
        _log_edit("cell_command", state, controller, "from=%s synced" % prev_mode)


def commit_cell(ctx, controller, document, state, move_down=False):
    _log_edit("commit_begin", state, controller)
    _ensure_edit_selection(controller, document, state)
    if not _sync_edit(ctx, controller, document, state, commit=True):
        _log_edit("commit_deferred", state, controller)
        return
    if move_down:
        u.dispatch(ctx, controller, ".uno:GoDown")
        log.info("edit", "commit: GoDown after Enter")
    state.reset_edit()
    state.mode = modes.MODE_COMMAND
    _log_edit("commit_done", state, controller, "-> command")


def handle_insert(ctx, controller, document, state, ch, code, mod):
    if _selection_drifted(controller, state):
        _abandon_stale_edit(state, controller, "grid moved during insert")
        return False
    if u.is_return(code):
        commit_cell(ctx, controller, document, state, move_down=True)
        return True
    if code == u.KEY_TAB:
        _sync_edit(ctx, controller, document, state, commit=True)
        if u.is_shift(mod):
            u.dispatch(ctx, controller, ".uno:GoLeft")
            state.reset_edit()
            state.mode = modes.MODE_COMMAND
        else:
            u.dispatch(ctx, controller, ".uno:GoRight")
            addr = u.cell_address(controller.getSelection())
            if addr is not None:
                state.edit_addr = u.copy_addr(addr)
                state.edit_text = u.cell_text(document, addr)
                state.edit_cursor = len(state.edit_text)
                state.append_mode = True
                state.mode = modes.MODE_INSERT
                _sync_edit(ctx, controller, document, state, commit=False)
            else:
                state.reset_edit()
                state.mode = modes.MODE_COMMAND
        return True
    if u.is_escape(code):
        if state.edit_text:
            log.info("edit", "insert Esc: text present -> cell_command (Esc 1/2)")
            enter_cell_command(
                ctx, controller, document, state, from_insert=True)
        else:
            log.info("edit", "insert Esc: empty -> command (AcceptFormula)")
            _deactivate_formula_ui(ctx, controller, state, "insert abort")
            state.reset_edit()
            state.mode = modes.MODE_COMMAND
            _log_edit("insert_abort", state, controller)
        return True
    if _handle_backspace_delete(ctx, controller, document, state, ch, code):
        return True
    if _insert_typed_char(state, ch, code, mod):
        _sync_edit(ctx, controller, document, state, commit=False)
        return True
    return True


def _enter_insert_from_cell(state, at_end):
    """Legacy helper — prefer explicit i/a/I/A handlers."""
    state.mode = modes.MODE_INSERT
    state.append_mode = at_end
    if at_end:
        state.edit_cursor = len(state.edit_text)
    # 'i' keeps cursor; caller sets position before calling


def handle_cell_command(ctx, controller, document, state, ch, code, mod):
    if _selection_drifted(controller, state):
        _abandon_stale_edit(state, controller, "grid moved during cell_command")
        return False
    _check_cell_pending(state)

    if state.pending_command == "r":
        state.clear_pending()
        ch_type = u.typing_char(ch, code)
        if ch_type and len(ch_type) == 1 and ch_type.isprintable() and not u.is_ctrl(mod):
            if u.is_shift(mod) and ch_type.isalpha():
                ch_type = ch_type.upper()
            pos = state.edit_cursor
            text = state.edit_text
            if pos < len(text):
                state.edit_text = text[:pos] + ch_type + text[pos + 1:]
            else:
                state.edit_text = text + ch_type
            _sync_edit(ctx, controller, document, state, commit=False)
        return True

    if u.is_return(code):
        commit_cell(ctx, controller, document, state, move_down=True)
        return True
    if u.is_escape(code):
        log.info("edit", "cell_command Esc: commit -> command (Esc 2/2)")
        commit_cell(ctx, controller, document, state, move_down=False)
        return True
    if _handle_backspace_delete(ctx, controller, document, state, ch, code):
        return True

    if ch == "h":
        if state.edit_cursor > 0:
            state.edit_cursor -= 1
        _sync_edit(ctx, controller, document, state, commit=False)
        return True
    if ch in ("j", "k"):
        return True
    if ch == "l":
        if state.edit_cursor < len(state.edit_text):
            state.edit_cursor += 1
        _sync_edit(ctx, controller, document, state, commit=False)
        return True
    if ch == "w":
        if state.pending_command == "d":
            state.clear_pending()
            _delete_word(state)
            _sync_edit(ctx, controller, document, state, commit=False)
            return True
        state.edit_cursor = _word_end(state.edit_text, state.edit_cursor)
        _sync_edit(ctx, controller, document, state, commit=False)
        return True
    if ch == "b":
        state.edit_cursor = _word_start(state.edit_text, state.edit_cursor)
        _sync_edit(ctx, controller, document, state, commit=False)
        return True
    if ch == "0":
        state.edit_cursor = 0
        _sync_edit(ctx, controller, document, state, commit=False)
        return True
    if ch == "$":
        state.edit_cursor = len(state.edit_text)
        _sync_edit(ctx, controller, document, state, commit=False)
        return True
    if ch == "x":
        _delete_char(state, before=u.is_shift(mod))
        _sync_edit(ctx, controller, document, state, commit=False)
        return True
    if ch == "d":
        if state.pending_command == "d":
            state.clear_pending()
            state.edit_text = ""
            state.edit_cursor = 0
            _sync_edit(ctx, controller, document, state, commit=False)
            return True
        _arm_cell_pending(state, "d")
        return True
    if ch == "r":
        state.clear_pending()
        state.pending_command = "r"
        state.pending_deadline = None
        return True
    if ch == "i":
        if u.is_shift(mod):
            state.edit_cursor = 0
        state.mode = modes.MODE_INSERT
        state.append_mode = False
        _sync_edit(ctx, controller, document, state, commit=False)
        return True
    if ch == "a":
        if u.is_shift(mod):
            state.edit_cursor = len(state.edit_text)
        elif state.edit_cursor < len(state.edit_text):
            state.edit_cursor += 1
        state.mode = modes.MODE_INSERT
        state.append_mode = True
        _sync_edit(ctx, controller, document, state, commit=False)
        return True

    if state.pending_command == "d":
        state.clear_pending()

    if ch == "f":
        return True

    if _insert_typed_char(state, ch, code, mod):
        state.mode = modes.MODE_INSERT
        state.append_mode = False
        _sync_edit(ctx, controller, document, state, commit=False)
        log.info(
            "edit",
            "cell_command: typed '%s' -> insert at %d (use i/a for h/j/k/l words)"
            % (state.edit_text[state.edit_cursor - 1], state.edit_cursor - 1))
        return True

    return True
