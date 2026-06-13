# -*- coding: utf-8 -*-
"""TestDriver for automated integration tests (in-process)."""

from __future__ import print_function

import uno
import unohelper

import vi_log as log
import vi_controller as ctrl
import vi_uno as u


class ViSheetsTestDriver(unohelper.Base):
    def __init__(self, ctx):
        self.ctx = ctx

    def _panel(self):
        panels = ctrl.unique_panels()
        if not panels:
            return None
        return panels[0]

    def simulateKey(self, key, modifiers=0):
        panel = self._panel()
        if panel is None:
            return False
        ch = ""
        code = 0
        if len(key) == 1:
            code = u.letter_key_code(key)
        elif key in ("Return", "Enter"):
            code = u.KEY_RETURN
        elif key == "Escape":
            code = u.KEY_ESCAPE
        elif key == "Tab":
            code = u.KEY_TAB
        else:
            ch = key
        return panel.simulate_key(ch, code, int(modifiers))

    def simulateGuiKey(self, key, modifiers=0):
        """Press a key through XKeyHandler.keyPressed (Calc GUI path)."""
        panel = self._panel()
        if panel is None:
            return False
        code = 0
        ch = ""
        if len(key) == 1:
            ch = key
        elif key in ("Return", "Enter"):
            code = u.KEY_RETURN
        elif key == "Escape":
            code = u.KEY_ESCAPE
        elif key == "Tab":
            code = u.KEY_TAB
        else:
            return False
        return panel.press_gui_key(ch=ch, code=code, mod=int(modifiers))

    def getMode(self):
        panel = self._panel()
        if panel is None:
            return ""
        return panel.get_mode()

    def getSelection(self):
        panel = self._panel()
        if panel is None:
            return None
        return panel.get_selection()

    def getFrameTitle(self):
        panel = self._panel()
        if panel is None:
            return ""
        try:
            controller = panel._effective_controller()
            if controller is None:
                return ""
            frame = controller.getFrame()
            if frame is None:
                return ""
            return frame.getTitle() or ""
        except Exception:
            log.exception("test", "getFrameTitle failed")
            return ""

    def hasKeyHandlers(self):
        panel = self._panel()
        if panel is None:
            return False
        panel.ensure_view_handlers()
        return bool(panel._handler_map)

    def panelCount(self):
        return len(ctrl.unique_panels())

    def getCellString(self, column, row, sheet=0):
        panel = self._panel()
        if panel is None:
            return ""
        try:
            doc = panel.document
            a = uno.createUnoStruct("com.sun.star.table.CellAddress")
            a.Sheet = int(sheet)
            a.Column = int(column)
            a.Row = int(row)
            return u.cell_text(doc, a)
        except Exception:
            log.exception("test", "getCellString failed")
            return ""

    def waitMs(self, ms):
        import time
        end = time.time() + int(ms) / 1000.0
        while time.time() < end:
            panel = self._panel()
            if panel is not None:
                import vi_commands
                vi_commands.process_pending(
                    panel.ctx, panel.controller, panel.document, panel.state)
            time.sleep(0.01)
        return True
