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
        mod = int(modifiers)
        if len(key) == 1:
            if key.isdigit():
                code = u.digit_key_code(key)
            elif key.isalpha():
                if key.isupper():
                    mod |= u.MOD_SHIFT
                code = u.letter_key_code(key.lower())
            else:
                code = u.punct_key_code(key)
                if not code:
                    ch = key
        elif key in ("Return", "Enter"):
            code = u.KEY_RETURN
        elif key == "Escape":
            code = u.KEY_ESCAPE
        elif key == "Tab":
            code = u.KEY_TAB
        elif key == "Backspace":
            code = u.KEY_BACKSPACE
        elif key == "Delete":
            code = u.KEY_DELETE
        else:
            ch = key
        return panel.simulate_key(ch, code, mod)

    def simulateGuiKey(self, key, modifiers=0):
        """Press a key through XKeyHandler.keyPressed (Calc GUI path)."""
        panel = self._panel()
        if panel is None:
            return False
        if len(key) == 1:
            mod = int(modifiers)
            if key.isdigit():
                return panel.press_gui_key(
                    ch="", code=u.digit_key_code(key), mod=mod)
            if key.isalpha():
                if key.isupper():
                    mod |= u.MOD_SHIFT
                return panel.press_gui_key(
                    ch="", code=u.letter_key_code(key.lower()), mod=mod)
            code = u.punct_key_code(key)
            if code:
                return panel.press_gui_key(ch="", code=code, mod=mod)
            return False
        if key in ("Return", "Enter"):
            code = u.KEY_RETURN
        elif key == "Escape":
            code = u.KEY_ESCAPE
        elif key == "Tab":
            code = u.KEY_TAB
        elif key == "Backspace":
            code = u.KEY_BACKSPACE
        elif key == "Delete":
            code = u.KEY_DELETE
        else:
            return False
        return panel.press_gui_key(ch="", code=code, mod=int(modifiers))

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
        panel = self._panel()
        if panel is not None:
            import vi_integration
            vi_integration._sync_controller_registry(panel.ctx, panel.document)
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

    def getEditState(self):
        panel = self._panel()
        if panel is None:
            return None
        state = panel.state
        addr = state.edit_addr
        sel = None
        if addr is not None:
            sel = {
                "sheet": int(addr.Sheet),
                "column": int(addr.Column),
                "row": int(addr.Row),
            }
        return {
            "mode": state.mode,
            "text": state.edit_text,
            "cursor": int(state.edit_cursor),
            "addr": sel,
        }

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
