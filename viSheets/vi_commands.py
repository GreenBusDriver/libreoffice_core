# -*- coding: utf-8 -*-
"""Command-mode keys, pending commands, two-char sheet ops."""

from __future__ import print_function

import time

import vi_log as log
import vi_modes as modes
import vi_navigation as nav
import vi_uno as u
import vi_visual as visual
import vi_ex as ex
import vi_cell_edit as cell_edit
import vi_yank as yank


def _arm_pending(controller, state, pending_char, on_timeout):
    state.clear_pending()
    state.pending_command = pending_char
    state.pending_deadline = time.time() + modes.PENDING_TIMEOUT_MS / 1000.0
    state.pending_on_timeout = on_timeout


def process_pending(ctx, controller, document, state):
    if state.pending_command is None or state.pending_deadline is None:
        return False
    if time.time() < state.pending_deadline:
        return False
    pending = state.pending_command
    on_timeout = state.pending_on_timeout
    state.clear_pending()
    if on_timeout is not None:
        on_timeout(pending)
    return True


def _sheet(document, addr):
    return document.Sheets.getByIndex(addr.Sheet)


def insert_rows(document, addr, before, count):
    sheet = _sheet(document, addr)
    idx = int(addr.Row) if before else int(addr.Row) + 1
    sheet.Rows.insertByIndex(idx, int(count))


def insert_cols(document, addr, before, count):
    sheet = _sheet(document, addr)
    idx = int(addr.Column) if before else int(addr.Column) + 1
    sheet.Columns.insertByIndex(idx, int(count))


def delete_rows(document, addr, count):
    sheet = _sheet(document, addr)
    sheet.Rows.removeByIndex(int(addr.Row), int(count))


def delete_cols(document, addr, count):
    sheet = _sheet(document, addr)
    sheet.Columns.removeByIndex(int(addr.Column), int(count))


def cut_cell(ctx, controller, document, state, addr):
    state.yank = yank.capture_cell(document, addr)
    u.select_cell(controller, document, addr)
    u.dispatch(ctx, controller, ".uno:Cut")


def copy_cell(ctx, controller, document, state, addr):
    state.yank = yank.capture_cell(document, addr)
    u.select_cell(controller, document, addr)
    u.dispatch(ctx, controller, ".uno:Copy")


def cut_rows(ctx, controller, document, state, addr, count):
    state.yank = yank.capture_row(document, addr, count)
    delete_rows(document, addr, count)
    log.info("cmd", "cut row x%d at %s (removed)" % (count, u.format_addr(addr)))


def cut_cols(ctx, controller, document, state, addr, count):
    state.yank = yank.capture_col(document, addr, count)
    delete_cols(document, addr, count)
    log.info("cmd", "cut col x%d at %s (removed)" % (count, u.format_addr(addr)))


def copy_rows(ctx, controller, document, state, addr, count):
    state.yank = yank.capture_row(document, addr, count)
    u.select_row_range(controller, document, addr, count)
    u.dispatch(ctx, controller, ".uno:Copy")
    log.info("cmd", "yank row x%d at %s" % (count, u.format_addr(addr)))


def copy_cols(ctx, controller, document, state, addr, count):
    state.yank = yank.capture_col(document, addr, count)
    u.select_col_range(controller, document, addr, count)
    u.dispatch(ctx, controller, ".uno:Copy")
    log.info("cmd", "yank col x%d at %s" % (count, u.format_addr(addr)))


def paste_yank(ctx, controller, document, state):
    addr = u.cell_address(controller.getSelection())
    if addr is None:
        return False
    if state.yank is not None and yank.paste(document, addr, state.yank):
        return True
    log.debug("cmd", "paste fallback to LO clipboard at %s" % u.format_addr(addr))
    return u.dispatch(ctx, controller, ".uno:Paste")


def handle_two_char(ctx, controller, document, state, ch, code):
    pending = state.pending_command
    if pending is None:
        return False
    state.clear_pending()
    if u.is_escape(code):
        return True
    n = state.consume_count()
    addr = u.cell_address(controller.getSelection())
    if addr is None:
        return True
    pair = (pending, ch)
    log.info("cmd", "two-char %s%s count=%d" % (pending, ch, n))
    if pair == ("i", "r"):
        insert_rows(document, addr, True, n)
        return True
    if pair == ("a", "r"):
        insert_rows(document, addr, False, n)
        return True
    if pair == ("i", "c"):
        insert_cols(document, addr, True, n)
        return True
    if pair == ("a", "c"):
        insert_cols(document, addr, False, n)
        return True
    if pair == ("d", "r"):
        cut_rows(ctx, controller, document, state, addr, n)
        state.mode = modes.MODE_COMMAND
        return True
    if pair == ("d", "c"):
        cut_cols(ctx, controller, document, state, addr, n)
        state.mode = modes.MODE_COMMAND
        return True
    if pair == ("d", "d"):
        cut_cell(ctx, controller, document, state, addr)
        state.mode = modes.MODE_COMMAND
        return True
    if pair == ("y", "y"):
        copy_cell(ctx, controller, document, state, addr)
        state.mode = modes.MODE_COMMAND
        return True
    if pair == ("y", "r"):
        copy_rows(ctx, controller, document, state, addr, n)
        state.mode = modes.MODE_COMMAND
        return True
    if pair == ("y", "c"):
        copy_cols(ctx, controller, document, state, addr, n)
        state.mode = modes.MODE_COMMAND
        return True
    # d+other, y+other, i/a+unknown: no-op per spec
    log.debug("cmd", "two-char %s%s unmatched -> noop" % (pending, ch))
    return True


def _pending_timeout(ctx, controller, document, state, pending_char):
    log.debug("cmd", "pending timeout %r" % pending_char)
    if pending_char == "i":
        cell_edit.enter_insert(ctx, controller, document, state, at_end=False)
    elif pending_char == "a":
        cell_edit.enter_insert(ctx, controller, document, state, at_end=True)
    elif pending_char in ("d", "y"):
        pass  # no-op on timeout
    elif pending_char == "I":
        cell_edit.enter_insert(ctx, controller, document, state, at_end=False)
    elif pending_char == "A":
        cell_edit.enter_insert(ctx, controller, document, state, at_end=True)


def handle_command(ctx, controller, document, desktop, state, ch, code, mod):
    process_pending(ctx, controller, document, state)

    if state.pending_command is not None:
        if handle_two_char(ctx, controller, document, state, ch, code):
            return True

    if ch and ch.isdigit():
        digit = int(ch)
        if state.repeat_count is None:
            if digit > 0:
                state.repeat_count = digit
        else:
            state.repeat_count = state.repeat_count * 10 + digit
        return True

    if nav.handle_motion(ctx, controller, state, ch, code, visual=False):
        return True

    if ch == "g":
        count = state.repeat_count
        state.clear_repeat()
        if u.is_shift(mod):
            if count == 1:
                nav.go_a1(ctx, controller, document)
            else:
                nav.go_bottom(ctx, controller)
        else:
            nav.go_top(ctx, controller)
        return True

    if code == u.KEY_TAB:
        if u.is_shift(mod):
            nav.tab_left(ctx, controller)
        else:
            nav.tab_right(ctx, controller)
        state.clear_repeat()
        return True

    if ch == "h" and u.is_ctrl(mod):
        return False  # allow ctrl+h if any

    if ch == "i" and not u.is_ctrl(mod) and not u.is_alt(mod):
        _arm_pending(controller, state, "i",
                     lambda p: _pending_timeout(ctx, controller, document, state, p))
        return True
    if ch == "a" and not u.is_ctrl(mod):
        _arm_pending(controller, state, "a",
                     lambda p: _pending_timeout(ctx, controller, document, state, p))
        return True
    if ch == "I":
        _arm_pending(controller, state, "i",
                     lambda p: _pending_timeout(ctx, controller, document, state, p))
        return True
    if ch == "A":
        _arm_pending(controller, state, "a",
                     lambda p: _pending_timeout(ctx, controller, document, state, p))
        return True

    if u.is_return(code):
        state.clear_repeat()
        cell_edit.enter_insert(ctx, controller, document, state, at_end=True)
        return True

    if ch == "v" and not u.is_ctrl(mod):
        state.clear_repeat()
        visual.enter(state, controller)
        return True

    if ch == ":":
        state.clear_repeat()
        ex.enter(state)
        return True

    if ch in ("p", "P"):
        state.clear_repeat()
        paste_yank(ctx, controller, document, state)
        return True

    if ch == "x" and not u.is_ctrl(mod):
        state.clear_repeat()
        addr = u.cell_address(controller.getSelection())
        if addr is not None:
            cut_cell(ctx, controller, document, state, addr)
        return True

    if ch == "d" and not u.is_ctrl(mod):
        _arm_pending(controller, state, "d",
                     lambda p: _pending_timeout(ctx, controller, document, state, p))
        return True
    if ch == "D":
        _arm_pending(controller, state, "d",
                     lambda p: _pending_timeout(ctx, controller, document, state, p))
        return True

    if ch == "y" and not u.is_ctrl(mod):
        _arm_pending(controller, state, "y",
                     lambda p: _pending_timeout(ctx, controller, document, state, p))
        return True

    if ch == "u" and not u.is_ctrl(mod):
        state.clear_repeat()
        u.dispatch(ctx, controller, ".uno:Undo")
        return True

    if u.is_escape(code):
        state.clear_pending()
        state.clear_repeat()
        return True

    if cell_edit.start_typing(ctx, controller, document, state, ch, code, mod):
        return True

    # Swallow unhandled keys so Calc does not also act on them (double nav, stray edit).
    return True
