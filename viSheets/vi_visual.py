# -*- coding: utf-8 -*-
"""Visual mode: extend selection, yank/cut via LO clipboard."""

from __future__ import print_function

import vi_log as log
import vi_modes as modes
import vi_navigation as nav
import vi_uno as u


def enter(state, controller):
    addr = u.cell_address(controller.getSelection())
    if addr is None:
        return
    state.visual_anchor = (addr.Sheet, addr.Column, addr.Row)
    state.mode = modes.MODE_VISUAL
    log.info("visual", "enter anchor=%s" % u.format_addr(addr))


def handle_key(ctx, controller, state, ch, code, mod):
    if nav.handle_motion(ctx, controller, state, ch, code, visual=True):
        return True
    if ch == "y":
        u.dispatch(ctx, controller, ".uno:Copy")
        state.mode = modes.MODE_COMMAND
        state.visual_anchor = None
        log.info("visual", "yank -> command")
        return True
    if ch in ("d", "x"):
        u.dispatch(ctx, controller, ".uno:Cut")
        state.mode = modes.MODE_COMMAND
        state.visual_anchor = None
        log.info("visual", "cut -> command")
        return True
    if u.is_return(code):
        u.dispatch(ctx, controller, ".uno:Copy")
        state.mode = modes.MODE_COMMAND
        state.visual_anchor = None
        return True
    if u.is_escape(code):
        state.mode = modes.MODE_COMMAND
        state.visual_anchor = None
        return True
    return False
