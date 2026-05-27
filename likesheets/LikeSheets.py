# -*- coding: utf-8 -*-
#
# LikeSheets — Google Sheets–like Calc UX for stock LibreOffice (Milestone 1).
#

import traceback
import uno
import unohelper

from com.sun.star.awt import XTextListener, XWindowListener
from com.sun.star.awt.PosSize import POS, SIZE
from com.sun.star.frame import XTopWindowListener
from com.sun.star.lang import EventObject
from com.sun.star.task import XJobExecutor
from com.sun.star.util import XActionListener, XModifyListener
from com.sun.star.view import XSelectionChangeListener

CALC_DOC = "com.sun.star.sheet.SpreadsheetDocument"
CALC_VIEW = "com.sun.star.sheet.SpreadsheetView"
SHEET_CELL = "com.sun.star.sheet.SheetCell"

_desktop_hooked = False
_doc_controllers = {}


def _log(msg):
    try:
        print("LikeSheets: %s" % msg, flush=True)
    except Exception:
        pass


def _apply_calc_input_defaults(ctx):
    try:
        smgr = ctx.ServiceManager
        provider = smgr.createInstanceWithContext(
            "com.sun.star.configuration.ConfigurationProvider", ctx)
        prop = uno.createUnoStruct("com.sun.star.beans.PropertyValue")
        prop.Name = "nodepath"
        prop.Value = "/org.openoffice.Office.Calc/Input"
        access = provider.createInstanceWithArguments(
            "com.sun.star.configuration.ConfigurationUpdateAccess", (prop,))
        access.setPropertyValue("SwitchToEditMode", True)
        access.setPropertyValue("ShowReference", True)
        access.commitChanges()
        _log("Calc Input defaults applied")
    except Exception:
        traceback.print_exc()


def _cell_address(selection):
    if selection.supportsService(SHEET_CELL):
        return selection.getCellAddress()
    if selection.supportsService("com.sun.star.sheet.SheetCellRange"):
        r = selection.getRangeAddress()
        from com.sun.star.table import CellAddress
        return CellAddress(Sheet=r.Sheet, Column=r.StartColumn, Row=r.StartRow)
    return None


def _address_key(addr):
    return (addr.Sheet, addr.Column, addr.Row)


def _cell_in_visible_range(controller, addr):
    try:
        vis = controller.getVisibleRange()
        return (
            vis.StartColumn <= addr.Column <= vis.EndColumn
            and vis.StartRow <= addr.Row <= vis.EndRow
        )
    except Exception:
        return True


def _cell_display_text(cell):
    formula = cell.getFormula()
    if formula:
        return formula
    return cell.getString()


class _TimerListener(unohelper.Base, XActionListener):
    def __init__(self, controller):
        self.controller = controller

    def actionPerformed(self, event):
        self.controller.on_timer()

    def disposing(self, event):
        pass


class FormulaPanelController(object):
    """Per Calc view: floating formula editor when the active cell leaves the viewport."""

    POLL_MS = 250

    def __init__(self, ctx, controller):
        self.ctx = ctx
        self.controller = controller
        self.document = controller.getModel()
        self.active_addr = None
        self.panel_text = ""
        self.dialog = None
        self.edit_control = None
        self._syncing = False
        self._timer = None
        self._selection_listener = None
        self._modify_listener = None
        self._attach()

    def _attach(self):
        self._selection_listener = _SelectionListener(self)
        self.controller.addSelectionChangeListener(self._selection_listener)
        try:
            self._modify_listener = _ModifyListener(self)
            self.document.addModifyListener(self._modify_listener)
        except Exception:
            self._modify_listener = None
        smgr = self.ctx.ServiceManager
        self._timer = smgr.createInstanceWithContext("com.sun.star.util.Timer", self.ctx)
        self._timer.Interval = self.POLL_MS
        self._timer.addActionListener(_TimerListener(self))
        self._timer.start()
        _log("attached to Calc view")

    def dispose(self):
        self._hide_panel()
        if self._timer is not None:
            try:
                self._timer.stop()
            except Exception:
                pass
            self._timer = None
        if self._selection_listener is not None:
            try:
                self.controller.removeSelectionChangeListener(self._selection_listener)
            except Exception:
                pass
        if self._modify_listener is not None and self.document is not None:
            try:
                self.document.removeModifyListener(self._modify_listener)
            except Exception:
                pass
        self.controller = None
        self.document = None

    def on_selection_changed(self):
        self._update_active_cell()

    def on_document_modified(self):
        self._update_active_cell()

    def on_timer(self):
        self._update_panel_visibility()

    def _update_active_cell(self):
        addr = _cell_address(self.controller.getSelection())
        if addr is None:
            self.active_addr = None
            self.panel_text = ""
            self._hide_panel()
            return
        self.active_addr = addr
        try:
            self.panel_text = _cell_display_text(self._cell(addr))
        except Exception:
            self.panel_text = ""
        self._update_panel_visibility()

    def _update_panel_visibility(self):
        if self.active_addr is None:
            self._hide_panel()
            return
        text = self.panel_text
        # Show panel for formula cells (or any in-progress edit text) off-screen.
        if not text or (not text.startswith("=") and not self._cell_has_content(self.active_addr)):
            self._hide_panel()
            return
        if _cell_in_visible_range(self.controller, self.active_addr):
            self._hide_panel()
        else:
            self._show_panel()
            self._refresh_panel_text()

    def _cell_has_content(self, addr):
        try:
            cell = self._cell(addr)
            return bool(cell.getString()) or bool(cell.getFormula())
        except Exception:
            return False

    def _sheet(self, addr):
        return self.document.Sheets.getByIndex(addr.Sheet)

    def _cell(self, addr):
        return self._sheet(addr).getCellByPosition(addr.Column, addr.Row)

    def _refresh_panel_text(self):
        if self.active_addr is None:
            return
        try:
            text = _cell_display_text(self._cell(self.active_addr))
            self.panel_text = text
            if self.edit_control is not None and not self._syncing:
                self._syncing = True
                self.edit_control.setText(text)
                self._syncing = False
        except Exception:
            traceback.print_exc()

    def _commit_to_cell(self, text):
        if self.active_addr is None:
            return
        try:
            cell = self._cell(self.active_addr)
            if text.startswith("="):
                cell.setFormula(text)
            else:
                cell.setString(text)
            self.panel_text = text
        except Exception:
            traceback.print_exc()

    def _show_panel(self):
        if self.dialog is not None:
            return
        try:
            smgr = self.ctx.ServiceManager
            dlg_model = smgr.createInstanceWithContext(
                "com.sun.star.awt.UnoControlDialogModel", self.ctx)
            dlg_model.PositionX = 80
            dlg_model.PositionY = 80
            dlg_model.Width = 420
            dlg_model.Height = 72
            dlg_model.Title = "LikeSheets formula"
            dlg_model.Closeable = True
            dlg_model.Moveable = True
            dlg_model.Sizeable = True

            edit_model = dlg_model.createInstance(
                "com.sun.star.awt.UnoControlEditModel", 0)
            edit_model.PositionX = 8
            edit_model.PositionY = 8
            edit_model.Width = 400
            edit_model.Height = 24
            edit_model.MultiLine = False
            edit_model.Text = self.panel_text
            dlg_model.insertByName("FormulaEdit", edit_model)

            parent = self.controller.getFrame().getContainerWindow()
            dlg = dlg_model.createInstance("FormulaDialog", parent, POS | SIZE)
            self.edit_control = dlg.getControl("FormulaEdit")
            self.edit_control.addTextListener(_TextListener(self))
            dlg.addWindowListener(_DialogWindowListener(self))
            dlg.setVisible(True)
            self.dialog = dlg
        except Exception:
            traceback.print_exc()
            self.dialog = None
            self.edit_control = None

    def _hide_panel(self):
        if self.dialog is None:
            return
        try:
            self.dialog.setVisible(False)
            self.dialog.dispose()
        except Exception:
            pass
        self.dialog = None
        self.edit_control = None


class _TextListener(unohelper.Base, XTextListener):
    def __init__(self, panel):
        self.panel = panel

    def textChanged(self, event):
        if self.panel._syncing:
            return
        self.panel._commit_to_cell(event.Source.getText())

    def disposing(self, event):
        pass


class _DialogWindowListener(unohelper.Base, XWindowListener):
    def __init__(self, panel):
        self.panel = panel

    def windowShown(self, event):
        pass

    def windowHidden(self, event):
        pass

    def windowResized(self, event):
        pass

    def windowMoved(self, event):
        pass

    def disposing(self, event):
        self.panel._hide_panel()


class _SelectionListener(unohelper.Base, XSelectionChangeListener):
    def __init__(self, panel):
        self.panel = panel

    def selectionChanged(self, event):
        self.panel.on_selection_changed()

    def disposing(self, event):
        pass


class _ModifyListener(unohelper.Base, XModifyListener):
    def __init__(self, panel):
        self.panel = panel

    def modified(self, event):
        self.panel.on_document_modified()

    def disposing(self, event):
        pass


class _TopWindowListener(unohelper.Base, XTopWindowListener):
    def __init__(self, ctx):
        self.ctx = ctx

    def windowOpened(self, event):
        try:
            frame = event.Source
            controller = frame.getController()
            if controller is None:
                return
            model = controller.getModel()
            if model is None or not model.supportsService(CALC_DOC):
                return
            if not controller.supportsService(CALC_VIEW):
                return
            key = id(frame)
            if key in _doc_controllers:
                return
            _doc_controllers[key] = FormulaPanelController(self.ctx, controller)
        except Exception:
            traceback.print_exc()

    def windowClosed(self, event):
        panel = _doc_controllers.pop(id(event.Source), None)
        if panel is not None:
            panel.dispose()

    def windowActivated(self, event):
        pass

    def windowDeactivated(self, event):
        pass

    def disposing(self, event):
        pass


def _hook_desktop(ctx):
    global _desktop_hooked
    if _desktop_hooked:
        return
    desktop = ctx.ServiceManager.createInstanceWithContext(
        "com.sun.star.frame.Desktop", ctx)
    desktop.addTopWindowListener(_TopWindowListener(ctx))
    _desktop_hooked = True
    _log("desktop listener registered")
    frames = desktop.getFrames()
    enum = frames.createEnumeration()
    listener = _TopWindowListener(ctx)
    while enum.hasMoreElements():
        ev = EventObject()
        ev.Source = enum.nextElement()
        listener.windowOpened(ev)


class LikeSheetsJob(unohelper.Base, XJobExecutor):
    def __init__(self, ctx):
        self.ctx = ctx

    def trigger(self, args):
        _apply_calc_input_defaults(self.ctx)
        _hook_desktop(self.ctx)
        try:
            if args and hasattr(args, "supportsService") and args.supportsService(CALC_DOC):
                ctrl = args.getCurrentController()
                if ctrl is not None:
                    ev = EventObject()
                    ev.Source = ctrl.getFrame()
                    _TopWindowListener(self.ctx).windowOpened(ev)
        except Exception:
            pass


g_ImplementationHelper = unohelper.ImplementationHelper()
g_ImplementationHelper.addImplementation(
    LikeSheetsJob,
    "org.likesheets.LikeSheetsJob",
    ("com.sun.star.task.Job",),
)
