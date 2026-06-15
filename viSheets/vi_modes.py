# -*- coding: utf-8 -*-
"""Input modes and transition helpers."""

from __future__ import print_function

MODE_COMMAND = "command"
MODE_INSERT = "insert"
MODE_CELL_COMMAND = "cell_command"
MODE_VISUAL = "visual"
MODE_VIM_COMMAND = "vim_command"

ALL_MODES = (
    MODE_COMMAND,
    MODE_INSERT,
    MODE_CELL_COMMAND,
    MODE_VISUAL,
    MODE_VIM_COMMAND,
)

PENDING_TIMEOUT_MS = 250


def mode_label(mode):
    return {
        MODE_COMMAND: "COMMAND",
        MODE_INSERT: "INSERT",
        MODE_CELL_COMMAND: "CELL",
        MODE_VISUAL: "VISUAL",
        MODE_VIM_COMMAND: "EX",
    }.get(mode, mode.upper())


def mode_label_short(mode):
    return {
        MODE_COMMAND: "CMD",
        MODE_INSERT: "INS",
        MODE_CELL_COMMAND: "CELL",
        MODE_VISUAL: "VIS",
        MODE_VIM_COMMAND: "EX",
    }.get(mode, mode.upper())


class ModeState(object):
    """Per-view modal input state."""

    def __init__(self):
        self.mode = MODE_COMMAND
        self.repeat_count = None
        self.pending_command = None
        self.pending_deadline = None
        self.pending_on_timeout = None
        self.visual_anchor = None  # (sheet, col, row)
        self.edit_text = ""
        self.edit_cursor = 0
        self.edit_addr = None
        self.command_buffer = ""
        self.append_mode = False  # 'a' insert at end vs 'i' at start
        self.yank = None
        self.formula_ui_active = False  # InputLineVisible is a toggle — call once per session
        self.last_ref_pick_addr = None

    def clear_pending(self):
        self.pending_command = None
        self.pending_deadline = None
        self.pending_on_timeout = None

    def clear_repeat(self):
        self.repeat_count = None

    def count(self):
        return self.repeat_count if self.repeat_count else 1

    def consume_count(self):
        n = self.count()
        self.repeat_count = None
        return n

    def reset_edit(self):
        self.edit_text = ""
        self.edit_cursor = 0
        self.edit_addr = None
        self.append_mode = False
        self.formula_ui_active = False
        self.last_ref_pick_addr = None
