#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Drive Calc via UNO: formula in A1000, scroll away, expect LikeSheets panel log."""
from __future__ import print_function

import os
import sys
import time

PORT = int(os.environ.get("LIKESHEETS_TEST_PORT", "2083"))
HOST = os.environ.get("LIKESHEETS_TEST_HOST", "127.0.0.1")
WAIT_SEC = float(os.environ.get("LIKESHEETS_TEST_WAIT", "2.0"))
TARGET_ROW = int(os.environ.get("LIKESHEETS_TEST_ROW", "999"))  # A1000


def _connect(ctx_factory, port, attempts=40):
    url = "uno:socket,host=%s,port=%d;urp;StarOffice.ComponentContext" % (HOST, port)
    last = None
    for _ in range(attempts):
        try:
            return ctx_factory(url)
        except Exception as exc:
            last = exc
            time.sleep(0.25)
    raise RuntimeError("UNO connect failed after %d tries: %s" % (attempts, last))


def main():
    import uno
    from com.sun.star.beans import PropertyValue

    local = uno.getComponentContext()
    resolver = local.ServiceManager.createInstanceWithContext(
        "com.sun.star.bridge.UnoUrlResolver", local)
    ctx = _connect(resolver.resolve, PORT)
    smgr = ctx.ServiceManager
    desktop = smgr.createInstanceWithContext("com.sun.star.frame.Desktop", ctx)

    doc = desktop.getCurrentComponent()
    if doc is None or not doc.supportsService("com.sun.star.sheet.SpreadsheetDocument"):
        prop = PropertyValue("Hidden", 0, False, 0)
        doc = desktop.loadComponentFromURL(
            "private:factory/scalc", "_blank", 0, (prop,))

    controller = doc.getCurrentController()
    print("UNO current controller id=%#x" % id(controller))
    sheet = doc.Sheets.getByIndex(0)
    cell = sheet.getCellByPosition(0, TARGET_ROW)
    cell.setFormula("=SUM(1,2,3)")

    try:
        controller.select(cell)
    except Exception:
        rng = sheet.getCellRangeByPosition(0, TARGET_ROW, 0, TARGET_ROW)
        controller.select(rng)

    time.sleep(1.0)
    vis_before = controller.getVisibleRange()
    print("visible before scroll: rows %d-%d" % (vis_before.StartRow, vis_before.EndRow))

    if TARGET_ROW <= vis_before.EndRow:
        controller.setFirstVisibleRow(0)
        controller.setFirstVisibleColumn(0)
        time.sleep(WAIT_SEC)
        # Force a repaint so the extension's paint listener can react to scroll.
        try:
            frame = controller.getFrame()
            for win in (frame.getComponentWindow(), frame.getContainerWindow()):
                if win is not None and hasattr(win, "invalidate"):
                    win.invalidate(0)
        except Exception:
            pass
        for _ in range(10):
            time.sleep(0.2)

    vis_after = controller.getVisibleRange()
    print("visible after scroll: rows %d-%d" % (vis_after.StartRow, vis_after.EndRow))
    in_view = (
        vis_after.StartRow <= TARGET_ROW <= vis_after.EndRow
        and vis_after.StartColumn <= 0 <= vis_after.EndColumn
    )
    print("target row %d in view: %s" % (TARGET_ROW, in_view))
    return 0 if not in_view else 1


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception:
        import traceback
        traceback.print_exc()
        sys.exit(2)
