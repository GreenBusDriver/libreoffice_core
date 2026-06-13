# -*- coding: utf-8 -*-
"""Ex command line (:w :q :e)."""

from __future__ import print_function

import vi_log as log
import vi_modes as modes
import vi_uno as u


def enter(state):
    state.mode = modes.MODE_VIM_COMMAND
    state.command_buffer = ":"
    log.debug("ex", "enter")


def handle_key(ctx, controller, document, desktop, state, ch, code, mod):
    if u.is_escape(code):
        state.mode = modes.MODE_COMMAND
        state.command_buffer = ""
        return True
    if u.is_return(code):
        execute(ctx, controller, document, desktop, state, state.command_buffer)
        state.mode = modes.MODE_COMMAND
        state.command_buffer = ""
        return True
    if code in (u.KEY_BACKSPACE, 1283) or ch == "\b":
        if len(state.command_buffer) > 1:
            state.command_buffer = state.command_buffer[:-1]
        return True
    if ch and len(ch) == 1 and ch.isprintable():
        state.command_buffer += ch
        return True
    return True


def execute(ctx, controller, document, desktop, state, line):
    text = (line or "").strip()
    if not text.startswith(":"):
        return
    cmd = text[1:].strip()
    parts = cmd.split()
    if not parts:
        return
    op = parts[0]
    log.info("ex", "execute %r" % cmd)
    if op in ("w", "save"):
        if len(parts) > 1:
            u.dispatch(ctx, controller, ".uno:SaveAs")
        else:
            u.dispatch(ctx, controller, ".uno:Save")
    elif op in ("q", "quit"):
        if document is not None:
            try:
                modifiable = document
                if document.isModified():
                    log.warn("ex", ":q with unsaved changes — closing anyway")
            except Exception:
                pass
        u.dispatch(ctx, controller, ".uno:CloseDoc")
    elif op == "q!":
        u.dispatch(ctx, controller, ".uno:CloseDoc")
    elif op in ("wq", "x"):
        u.dispatch(ctx, controller, ".uno:Save")
        u.dispatch(ctx, controller, ".uno:CloseDoc")
    elif op in ("e", "edit"):
        u.dispatch(ctx, controller, ".uno:Open")
