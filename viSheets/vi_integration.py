# -*- coding: utf-8 -*-
"""In-process integration scenario runner (VISHEETS_RUN_INTEGRATION=1)."""

from __future__ import print_function

import glob
import json
import os
import sys
import traceback


def scenario_dir():
    env = os.environ.get("VISHEETS_SCENARIO_DIR", "").strip()
    if env:
        return env
    ext_dir = os.path.dirname(os.path.abspath(__file__))
    for candidate in (
        os.path.join(ext_dir, "tests", "integration", "scenarios"),
        os.path.join(ext_dir, "scenarios"),
    ):
        if os.path.isdir(candidate):
            return candidate
    return os.path.join(ext_dir, "scenarios")


def get_sheet(doc, sheet=0):
    return doc.Sheets.getByIndex(int(sheet))


def set_cell(doc, col, row, text, sheet=0):
    cell = get_sheet(doc, sheet).getCellByPosition(int(col), int(row))
    if text is not None and str(text).startswith("="):
        cell.setFormula(str(text)[1:])
    else:
        cell.setString("" if text is None else str(text))


def select_cell(doc, ctrl, col, row, sheet=0):
    sh = get_sheet(doc, sheet)
    cell = sh.getCellByPosition(int(col), int(row))
    ctrl.select(cell)


def normalize_selection(sel):
    if sel is None:
        return None
    if isinstance(sel, dict):
        return {
            "sheet": int(sel.get("sheet", 0)),
            "column": int(sel.get("column", sel.get("col", 0))),
            "row": int(sel.get("row", 0)),
        }
    return sel


def run_step(ctx, doc, ctrl, driver, step, scenario_name):
    if "set_cell" in step:
        c = step["set_cell"]
        set_cell(doc, c["col"], c["row"], c.get("text", ""), c.get("sheet", 0))
        return
    if "select" in step:
        s = step["select"]
        select_cell(doc, ctrl, s["col"], s["row"], s.get("sheet", 0))
        return
    if "key" in step:
        mod = int(step.get("modifiers", 0))
        ok = driver.simulateKey(step["key"], mod)
        if not ok and step["key"] not in ("Return", "Enter"):
            raise AssertionError("simulateKey(%r) returned False" % step["key"])
        return
    if "gui_key" in step:
        mod = int(step.get("modifiers", 0))
        ok = driver.simulateGuiKey(step["gui_key"], mod)
        if not ok:
            raise AssertionError("simulateGuiKey(%r) returned False" % step["gui_key"])
        return
    if "wait_ms" in step:
        driver.waitMs(int(step["wait_ms"]))
        return
    if "assert_mode" in step:
        mode = driver.getMode()
        want = step["assert_mode"]
        if mode != want:
            raise AssertionError("mode: got %r want %r" % (mode, want))
        return
    if "assert_title_contains" in step:
        title = driver.getFrameTitle()
        want = step["assert_title_contains"]
        if want not in title:
            raise AssertionError("title: got %r want substring %r" % (title, want))
        return
    if "assert_key_handlers" in step:
        want = bool(step["assert_key_handlers"])
        got = driver.hasKeyHandlers()
        if got != want:
            raise AssertionError("key handlers: got %r want %r" % (got, want))
        return
    if "assert_single_panel" in step:
        if step["assert_single_panel"]:
            count = driver.panelCount()
            if count != 1:
                raise AssertionError("panel count: got %d want 1" % count)
        return
    if "assert_selection" in step:
        got = normalize_selection(driver.getSelection())
        want = step["assert_selection"]
        for k in ("col", "column"):
            if k in want:
                want_col = int(want.get("column", want.get("col")))
                if got is None or int(got["column"]) != want_col:
                    raise AssertionError("selection col: got %r want %d" % (got, want_col))
        for k in ("row",):
            if k in want:
                if got is None or int(got["row"]) != int(want["row"]):
                    raise AssertionError("selection row: got %r want %d" % (got, want["row"]))
        return
    if "assert_cell" in step:
        c = step["assert_cell"]
        got = driver.getCellString(int(c["col"]), int(c["row"]), int(c.get("sheet", 0)))
        want = c.get("text", "")
        if got != want:
            raise AssertionError("cell (%d,%d): got %r want %r" % (
                c["col"], c["row"], got, want))
        return
    raise AssertionError("unknown step: %r" % step)


def run_scenario(ctx, doc, ctrl, driver, path, log=sys.stderr):
    with open(path, "r", encoding="utf-8") as f:
        data = json.load(f)
    name = data.get("name", os.path.basename(path))
    for i, step in enumerate(data.get("steps", [])):
        try:
            run_step(ctx, doc, ctrl, driver, step, name)
        except Exception as e:
            raise AssertionError("%s step %d %r failed: %s" % (name, i, step, e))
    print("PASS: %s" % name, file=log, flush=True)
    return True


def run_all(ctx, log=None):
    import vi_controller
    import vi_testdriver

    if log is None:
        log = sys.stderr

    pattern = os.path.join(scenario_dir(), "*.json")
    files = sorted(glob.glob(pattern))
    if not files:
        print("error: no scenarios matching %s" % pattern, file=log, flush=True)
        return 1

    panels = vi_controller.all_controllers()
    if panels:
        doc = panels[0].document
        ctrl = panels[0].controller
    else:
        smgr = ctx.ServiceManager
        desktop = smgr.createInstanceWithContext("com.sun.star.frame.Desktop", ctx)
        doc = desktop.getCurrentComponent()
        if doc is None:
            print("error: no current Calc document", file=log, flush=True)
            return 1
        ctrl = doc.getCurrentController()
    if doc is None:
        print("error: no Calc document", file=log, flush=True)
        return 1
    if ctrl is None:
        print("error: no controller", file=log, flush=True)
        return 1

    driver = vi_testdriver.ViSheetsTestDriver(ctx)
    mode = driver.getMode()
    if not mode:
        print("warn: getMode() empty — handler may not be attached yet", file=log, flush=True)

    failed = 0
    for path in files:
        try:
            run_scenario(ctx, doc, ctrl, driver, path, log=log)
        except Exception as e:
            failed += 1
            print("FAIL: %s" % os.path.basename(path), file=log, flush=True)
            print("  %s" % e, file=log, flush=True)

    if failed:
        print("%d/%d scenarios failed" % (failed, len(files)), file=log, flush=True)
        return 1
    print("OK: %d scenarios passed" % len(files), file=log, flush=True)
    return 0
