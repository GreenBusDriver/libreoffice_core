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


def clear_sheet(doc, sheet=0):
    """Clear a fixed prefix of the sheet so scenarios do not leak state."""
    sh = get_sheet(doc, sheet)
    try:
        rng = sh.getCellRangeByPosition(0, 0, 25, 499)
        rng.clearContents(7)
    except Exception:
        pass


def _collapse_duplicate_panels(ctx, primary_doc):
    """One open document must map to one panel (untitled docs share empty URL)."""
    import vi_controller
    desktop = _desktop(ctx)
    if int(desktop.getComponents().getCount()) != 1:
        return
    panels = vi_controller.unique_panels()
    if len(panels) <= 1:
        return
    keep = panels[0]
    keep.document = primary_doc
    for extra in panels[1:]:
        extra.detach()
    vi_controller._controllers.clear()
    vi_controller._controllers[id(primary_doc)] = keep


def _ensure_single_document(ctx, primary_doc):
    """Close extra Calc documents opened during multi-window tests."""
    import vi_controller
    desktop = _desktop(ctx)
    components = desktop.getComponents()
    n = int(components.getCount())
    for idx in range(n - 1, -1, -1):
        doc = components.getByIndex(idx)
        if vi_controller._same_document(doc, primary_doc):
            continue
        vi_controller.retire_for_model(doc)
        doc.close(True)


def _sync_controller_registry(ctx, primary_doc):
    import vi_controller
    _ensure_single_document(ctx, primary_doc)
    open_ids = set()
    desktop = _desktop(ctx)
    components = desktop.getComponents()
    for i in range(int(components.getCount())):
        open_ids.add(vi_controller._doc_identity(components.getByIndex(i)))
    for k, p in list(vi_controller._controllers.items()):
        if p._retired:
            vi_controller._controllers.pop(k, None)
            continue
        try:
            if vi_controller._doc_identity(p.document) not in open_ids:
                p.detach()
                vi_controller._controllers.pop(k, None)
        except Exception:
            vi_controller._controllers.pop(k, None)
    _collapse_duplicate_panels(ctx, primary_doc)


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


def _reset_panel_state(driver, doc):
    """Each scenario starts from command mode with a clean edit buffer and sheet."""
    import vi_controller
    import vi_modes as modes
    panel = driver._panel()
    if panel is None:
        return
    _sync_controller_registry(panel.ctx, doc)
    clear_sheet(doc)
    try:
        ctrl = panel._effective_controller()
        if ctrl is not None:
            import vi_uno as u
            u.dispatch(panel.ctx, ctrl, ".uno:AcceptFormula")
            select_cell(doc, ctrl, 0, 0)
    except Exception:
        pass
    panel.state.reset_edit()
    panel.state.mode = modes.MODE_COMMAND
    panel.state.clear_pending()
    panel.state.clear_repeat()
    vi_controller.refresh_status(panel)


def _desktop(ctx):
    smgr = ctx.ServiceManager
    return smgr.createInstanceWithContext("com.sun.star.frame.Desktop", ctx)


def _attach_open_document(ctx, doc, reason):
    import vi_controller
    ctrl = doc.getCurrentController()
    if ctrl is None:
        raise AssertionError("%s: no controller" % reason)
    panel = vi_controller.controller_for(ctx, ctrl, reason)
    if panel is None:
        raise AssertionError("%s: controller_for returned None" % reason)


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
    if "assert_panel_count" in step:
        got = driver.panelCount()
        want = int(step["assert_panel_count"])
        if got != want:
            raise AssertionError("panel count: got %d want %d" % (got, want))
        return
    if "open_calc_document" in step:
        desktop = _desktop(ctx)
        new_doc = desktop.loadComponentFromURL(
            "private:factory/scalc", "_blank", 0, ())
        if new_doc is None:
            raise AssertionError("open_calc_document: load failed")
        _attach_open_document(ctx, new_doc, "integration open")
        return
    if "close_calc_document" in step:
        import vi_controller
        desktop = _desktop(ctx)
        components = desktop.getComponents()
        n = int(components.getCount())
        if n <= 0:
            raise AssertionError("close_calc_document: no open documents")
        spec = step["close_calc_document"] or {}
        idx = spec.get("index", n - 1)
        idx = int(idx)
        if idx < 0:
            idx = n + idx
        if idx < 0 or idx >= n:
            raise AssertionError("close_calc_document: index %d out of range 0..%d" % (
                idx, n - 1))
        closing = components.getByIndex(idx)
        vi_controller.retire_for_model(closing)
        closing.close(True)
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
    if "assert_edit" in step:
        got = driver.getEditState()
        if got is None:
            raise AssertionError("edit state: no panel")
        want = step["assert_edit"]
        if "text" in want and got["text"] != want["text"]:
            raise AssertionError("edit text: got %r want %r" % (
                got["text"], want["text"]))
        if "cursor" in want and got["cursor"] != int(want["cursor"]):
            raise AssertionError("edit cursor: got %r want %r" % (
                got["cursor"], want["cursor"]))
        if "mode" in want and got["mode"] != want["mode"]:
            raise AssertionError("edit mode: got %r want %r" % (
                got["mode"], want["mode"]))
        if "addr" in want:
            addr = want["addr"]
            got_addr = got.get("addr")
            for k in ("col", "column"):
                if k in addr:
                    want_col = int(addr.get("column", addr.get("col")))
                    if got_addr is None or int(got_addr["column"]) != want_col:
                        raise AssertionError("edit addr col: got %r want %d" % (
                            got_addr, want_col))
            if "row" in addr:
                if got_addr is None or int(got_addr["row"]) != int(addr["row"]):
                    raise AssertionError("edit addr row: got %r want %d" % (
                        got_addr, addr["row"]))
        return
    raise AssertionError("unknown step: %r" % step)


def run_scenario(ctx, doc, ctrl, driver, path, log=sys.stderr):
    with open(path, "r", encoding="utf-8") as f:
        data = json.load(f)
    name = data.get("name", os.path.basename(path))
    _reset_panel_state(driver, doc)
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
    _sync_controller_registry(ctx, doc)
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
