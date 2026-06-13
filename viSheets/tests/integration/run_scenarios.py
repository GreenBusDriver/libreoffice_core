#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Run viSheets integration scenarios (external UNO client — optional).

The dev test harness runs scenarios in-process inside Calc via VISHEETS_RUN_INTEGRATION=1.
Use this script only for manual debugging against a socket-connected Calc instance.
"""

from __future__ import print_function

import argparse
import glob
import os
import sys
import time
import traceback

import uno
from com.sun.star.connection import NoConnectException

# Allow importing vi_integration from extension tree when PYTHONPATH is set.
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
EXT_DIR = os.path.abspath(os.path.join(SCRIPT_DIR, "..", ".."))
if EXT_DIR not in sys.path:
    sys.path.insert(0, EXT_DIR)

import vi_integration


def connect(port):
    local_ctx = uno.getComponentContext()
    resolver = local_ctx.ServiceManager.createInstanceWithContext(
        "com.sun.star.bridge.UnoUrlResolver", local_ctx)
    url = "uno:socket,host=127.0.0.1,port=%d;urp;StarOffice.ComponentContext" % port
    return resolver.resolve(url)


class BridgeDriver(object):
    """Wrap in-process TestDriver methods for UNO bridge (best-effort)."""

    def __init__(self, ctx):
        import vi_testdriver
        self._td = vi_testdriver.ViSheetsTestDriver(ctx)

    def simulateKey(self, key, modifiers=0):
        return self._td.simulateKey(key, modifiers)

    def getMode(self):
        return self._td.getMode()

    def getSelection(self):
        return self._td.getSelection()

    def getCellString(self, column, row, sheet=0):
        return self._td.getCellString(column, row, sheet)

    def waitMs(self, ms):
        return self._td.waitMs(ms)


def main():
    parser = argparse.ArgumentParser(description="viSheets integration scenarios (external)")
    parser.add_argument("--port", type=int, default=int(os.environ.get("VISHEETS_TEST_PORT", "2099")))
    parser.add_argument("--scenarios", default=None, help="glob for scenario JSON files")
    parser.add_argument("--in-process", action="store_true",
                        help="run in current process (requires bootstrapped ctx)")
    args = parser.parse_args()

    if args.scenarios:
        os.environ["VISHEETS_SCENARIO_DIR"] = os.path.dirname(args.scenarios)

    if args.in_process:
        ctx = uno.getComponentContext()
        return vi_integration.run_all(ctx)

    try:
        ctx = connect(args.port)
    except NoConnectException:
        print("error: cannot connect to Calc on port %d" % args.port, file=sys.stderr)
        print("hint: use ./dev-integration-test.sh for the standard harness", file=sys.stderr)
        return 1
    except Exception:
        traceback.print_exc()
        return 1

    smgr = ctx.ServiceManager
    desktop = smgr.createInstanceWithContext("com.sun.star.frame.Desktop", ctx)
    doc = desktop.getCurrentComponent()
    if doc is None:
        doc = desktop.loadComponentFromURL("private:factory/scalc", "_blank", 0, ())
    if doc is None:
        print("error: could not open Calc document", file=sys.stderr)
        return 1

    time.sleep(1.5)
    ctrl = doc.getCurrentController()
    if ctrl is None:
        print("error: no controller", file=sys.stderr)
        return 1

    pattern = args.scenarios or os.path.join(vi_integration.scenario_dir(), "*.json")
    files = sorted(glob.glob(pattern))
    if not files:
        print("error: no scenarios matching %s" % pattern, file=sys.stderr)
        return 1

    driver = BridgeDriver(ctx)
    failed = 0
    for path in files:
        try:
            vi_integration.run_scenario(ctx, doc, ctrl, driver, path, log=sys.stderr)
        except Exception as e:
            failed += 1
            print("FAIL: %s" % os.path.basename(path), file=sys.stderr)
            print("  %s" % e, file=sys.stderr)

    if failed:
        print("%d/%d scenarios failed" % (failed, len(files)), file=sys.stderr)
        return 1
    print("OK: %d scenarios passed" % len(files))
    return 0


if __name__ == "__main__":
    sys.exit(main())
