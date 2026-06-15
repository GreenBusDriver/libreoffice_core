# -*- coding: utf-8 -*-
"""Grid navigation via .uno:Go* dispatch."""

from __future__ import print_function

import vi_log as log
import vi_uno as u


MOVE_MAP = {
    "h": ".uno:GoLeft",
    "j": ".uno:GoDown",
    "k": ".uno:GoUp",
    "l": ".uno:GoRight",
}

SEL_MAP = {
    "h": ".uno:GoLeftSel",
    "j": ".uno:GoDownSel",
    "k": ".uno:GoUpSel",
    "l": ".uno:GoRightSel",
}

ARROW_MAP = {}
ARROW_SEL_MAP = {}


def _load_key_constants():
    global ARROW_MAP, ARROW_SEL_MAP
    try:
        from com.sun.star.awt import Key
        ARROW_MAP = {
            int(Key.LEFT): ".uno:GoLeft",
            int(Key.RIGHT): ".uno:GoRight",
            int(Key.UP): ".uno:GoUp",
            int(Key.DOWN): ".uno:GoDown",
        }
        ARROW_SEL_MAP = {
            int(Key.LEFT): ".uno:GoLeftSel",
            int(Key.RIGHT): ".uno:GoRightSel",
            int(Key.UP): ".uno:GoUpSel",
            int(Key.DOWN): ".uno:GoDownSel",
        }
    except Exception:
        ARROW_MAP = {
            1024: ".uno:GoLeft",
            1025: ".uno:GoRight",
            1026: ".uno:GoUp",
            1027: ".uno:GoDown",
        }
        ARROW_SEL_MAP = {
            1024: ".uno:GoLeftSel",
            1025: ".uno:GoRightSel",
            1026: ".uno:GoUpSel",
            1027: ".uno:GoDownSel",
        }


_load_key_constants()


def command_for_key(ch, code, visual=False):
    if not ch and code >= 0:
        ch = u.letter_from_key_code(code)
    if ch in MOVE_MAP:
        return SEL_MAP[ch] if visual else MOVE_MAP[ch]
    mapping = ARROW_SEL_MAP if visual else ARROW_MAP
    return mapping.get(code)


def move(ctx, controller, command, times=1):
    ok = True
    for _ in range(max(1, int(times))):
        if not u.dispatch(ctx, controller, command):
            ok = False
            break
    return ok


def handle_motion(ctx, controller, state, ch, code, visual=False):
    cmd = command_for_key(ch, code, visual=visual)
    if not cmd:
        return False
    n = state.consume_count()
    move(ctx, controller, cmd, n)
    log.debug("nav", "motion %s x%d -> %s" % (ch or code, n, cmd))
    return True


def go_top(ctx, controller):
    u.dispatch(ctx, controller, ".uno:GoUpToStartOfData")


def go_bottom(ctx, controller):
    u.dispatch(ctx, controller, ".uno:GoDownToEndOfData")


def go_a1(ctx, controller, document):
    addr = u.cell_address(controller.getSelection())
    if addr is None:
        return False
    target = u.copy_addr(addr)
    target.Column = 0
    target.Row = 0
    u.select_cell(controller, document, target)
    log.debug("nav", "jump A1 at sheet %d" % int(target.Sheet))
    return True


def tab_right(ctx, controller):
    u.dispatch(ctx, controller, ".uno:GoRight")


def tab_left(ctx, controller):
    u.dispatch(ctx, controller, ".uno:GoLeft")
