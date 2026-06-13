# -*- coding: utf-8 -*-
"""Insert and CellCommand editing."""

from __future__ import print_function

import vi_log as log
import vi_modes as modes
import vi_navigation as nav
import vi_uno as u


def _sync_edit(ctx, controller, text, commit=False):
    if u.dispatch_enter_string(ctx, controller, text, commit=commit):
        if not commit:
            u.dispatch(ctx, controller, ".uno:AcceptFormula")
        return True
    return False


def enter_insert(ctx, controller, document, state, at_end=True):
    addr = u.cell_address(controller.getSelection())
    if addr is None:
        return
    text = u.cell_text(document, addr)
    state.edit_addr = u.copy_addr(addr)
    state.edit_text = text
    state.edit_cursor = len(text) if at_end else 0
    state.append_mode = at_end
    state.mode = modes.MODE_INSERT
    u.dispatch(ctx, controller, ".uno:SetInputMode")
    log.info("edit", "insert at=%s begin=%s len=%d" % (
        u.format_addr(addr), not at_end, len(text)))


def enter_cell_command(ctx, controller, document, state):
    addr = u.cell_address(controller.getSelection())
    if addr is None:
        state.mode = modes.MODE_COMMAND
        return
    text = state.edit_text
    if not text:
        text = u.cell_text(document, addr)
    state.edit_addr = u.copy_addr(addr)
    state.edit_text = text
    state.edit_cursor = len(text)
    state.mode = modes.MODE_CELL_COMMAND
    u.dispatch(ctx, controller, ".uno:SetInputMode")
    _sync_edit(ctx, controller, text, commit=False)
    log.info("edit", "cell_command at=%s len=%d" % (u.format_addr(addr), len(text)))


def commit_cell(ctx, controller, state, move_down=False):
    text = state.edit_text
    u.dispatch_enter_string(ctx, controller, text, commit=True)
    u.dispatch(ctx, controller, ".uno:AcceptFormula")
    if move_down:
        u.dispatch(ctx, controller, ".uno:GoDown")
    state.reset_edit()
    state.mode = modes.MODE_COMMAND


def handle_insert(ctx, controller, document, state, ch, code, mod):
    if u.is_return(code):
        u.dispatch(ctx, controller, ".uno:AcceptFormula")
        u.dispatch(ctx, controller, ".uno:GoDown")
        state.reset_edit()
        state.mode = modes.MODE_COMMAND
        return True
    if code == u.KEY_TAB:
        u.dispatch(ctx, controller, ".uno:AcceptFormula")
        if u.is_shift(mod):
            u.dispatch(ctx, controller, ".uno:GoLeft")
            state.reset_edit()
            state.mode = modes.MODE_COMMAND
        else:
            u.dispatch(ctx, controller, ".uno:GoRight")
            state.reset_edit()
            u.dispatch(ctx, controller, ".uno:SetInputMode")
            state.mode = modes.MODE_INSERT
        return True
    if u.is_escape(code):
        u.dispatch(ctx, controller, ".uno:AcceptFormula")
        addr = u.cell_address(controller.getSelection())
        text = u.cell_text(document, addr) if addr else ""
        if text:
            state.edit_text = text
            enter_cell_command(ctx, controller, document, state)
        else:
            state.reset_edit()
            state.mode = modes.MODE_COMMAND
        return True
    return False  # pass typing to Calc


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


def handle_cell_command(ctx, controller, document, state, ch, code, mod):
    if u.is_return(code):
        commit_cell(ctx, controller, state, move_down=True)
        return True
    if u.is_escape(code):
        commit_cell(ctx, controller, state, move_down=False)
        return True

    if ch == "h":
        if state.edit_cursor > 0:
            state.edit_cursor -= 1
        _sync_edit(ctx, controller, state.edit_text, commit=False)
        return True
    if ch == "l":
        if state.edit_cursor < len(state.edit_text):
            state.edit_cursor += 1
        _sync_edit(ctx, controller, state.edit_text, commit=False)
        return True
    if ch == "0":
        state.edit_cursor = 0
        _sync_edit(ctx, controller, state.edit_text, commit=False)
        return True
    if ch == "$":
        state.edit_cursor = len(state.edit_text)
        _sync_edit(ctx, controller, state.edit_text, commit=False)
        return True
    if ch == "x":
        _delete_char(state, before=False)
        _sync_edit(ctx, controller, state.edit_text, commit=False)
        return True
    if ch == "X":
        _delete_char(state, before=True)
        _sync_edit(ctx, controller, state.edit_text, commit=False)
        return True
    if ch in ("i", "a", "I", "A"):
        state.mode = modes.MODE_INSERT
        u.dispatch(ctx, controller, ".uno:SetInputMode")
        return True
    if ch and len(ch) == 1 and ch.isprintable() and not u.is_ctrl(mod):
        pos = state.edit_cursor
        state.edit_text = state.edit_text[:pos] + ch + state.edit_text[pos:]
        state.edit_cursor = pos + 1
        _sync_edit(ctx, controller, state.edit_text, commit=False)
        return True
    return True
