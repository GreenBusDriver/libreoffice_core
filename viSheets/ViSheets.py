# -*- coding: utf-8 -*-
#
# viSheets UNO extension — vi modal keybindings for LibreOffice Calc.
#
# pythonloader exec's this file at install time; only unohelper + XJob at top level.

from __future__ import print_function

import os
import sys
import traceback

import uno
import unohelper
from com.sun.star.task import XJob


def _ensure_package_path():
    """Sibling vi_*.py modules live beside ViSheets.py in the .oxt."""
    pkg_dir = globals().get("__file__", "")
    if not pkg_dir:
        return
    pkg_dir = os.path.dirname(os.path.abspath(pkg_dir))
    if pkg_dir and pkg_dir not in sys.path:
        sys.path.insert(0, pkg_dir)


_ensure_package_path()

_extension_id = "org.visheets.extension"
_likesheets_id = "org.likesheets.extension"
_config_applied = False
_desktop_hooked = False
_frame_listener = None
_frames_with_listener = set()
_runtime_ready = False


def _init_runtime():
    global _runtime_ready
    if _runtime_ready:
        return
    _ensure_package_path()
    import vi_log
    import vi_controller
    import vi_uno
    _runtime_ready = True


def _parse_job_environment(args):
    env = {}
    if args is None:
        return env
    try:
        for outer in args:
            if getattr(outer, "Name", None) != "Environment":
                continue
            inner = outer.Value
            if inner is None:
                continue
            for nv in inner:
                env[getattr(nv, "Name", "")] = getattr(nv, "Value", None)
    except Exception:
        import vi_log
        vi_log.exception("job", "parse environment failed")
    return env


def _frame_controller(frame):
    if frame is None:
        return None
    try:
        return frame.getController()
    except Exception:
        return None


def _walk_frames(frames_container, seen=None):
    if frames_container is None:
        return
    if seen is None:
        seen = set()
    try:
        n = int(frames_container.getCount())
    except Exception:
        return
    for i in range(n):
        try:
            frame = frames_container.getByIndex(i)
        except Exception:
            continue
        fid = id(frame)
        if fid in seen:
            continue
        seen.add(fid)
        yield frame
        try:
            child = frame.getFrames()
            for sub in _walk_frames(child, seen):
                yield sub
        except Exception:
            pass


def _run_integration(ctx):
    if os.environ.get("VISHEETS_RUN_INTEGRATION", "").strip().lower() not in (
            "1", "true", "yes"):
        return
    import vi_log
    import vi_integration
    result_file = os.environ.get(
        "VISHEETS_RESULT_FILE", "/tmp/visheets-integration-result")
    log_file = os.environ.get(
        "VISHEETS_RESULT_LOG", result_file + ".log")
    exit_code = 1
    try:
        with open(log_file, "w", encoding="utf-8") as log_fp:
            exit_code = vi_integration.run_all(ctx, log=log_fp)
    except Exception:
        vi_log.exception("integration", "run_all failed")
        try:
            with open(log_file, "a", encoding="utf-8") as log_fp:
                traceback.print_exc(file=log_fp)
        except Exception:
            pass
    try:
        with open(result_file, "w", encoding="utf-8") as f:
            f.write(str(exit_code))
    except Exception:
        vi_log.exception("integration", "could not write %s" % result_file)


def _register_frame_listener(frame, listener):
    if frame is None:
        return
    key = id(frame)
    if key in _frames_with_listener:
        return
    try:
        frame.addFrameActionListener(listener)
        _frames_with_listener.add(key)
    except Exception:
        import vi_log
        vi_log.exception("hook", "addFrameActionListener failed")


def _attach_calc_controller(ctx, controller, reason=""):
    import vi_controller
    panel = vi_controller.controller_for(ctx, controller, reason)
    if panel is not None:
        vi_controller.refresh_status(panel)
    return panel


def _attach_from_job_environment(ctx, env):
    """Attach to the Calc view that triggered onDocumentOpened."""
    import vi_uno as u
    frame = env.get("Frame")
    model = env.get("Model")
    controller = _frame_controller(frame) if frame is not None else None
    if controller is None and model is not None and model.supportsService(u.CALC_DOC):
        smgr = ctx.ServiceManager
        desktop = smgr.createInstanceWithContext("com.sun.star.frame.Desktop", ctx)
        for fr in _walk_frames(desktop.getFrames()):
            ctrl = _frame_controller(fr)
            if ctrl is None:
                continue
            try:
                if ctrl.getModel() == model:
                    controller = ctrl
                    break
            except Exception:
                pass
    if controller is not None:
        _attach_calc_controller(ctx, controller, "job env")


def _make_frame_listener(ctx):
    from com.sun.star.frame import XFrameActionListener

    class Listener(unohelper.Base, XFrameActionListener):
        def __init__(self, context):
            self.ctx = context

        def frameAction(self, event):
            import vi_uno as u
            try:
                action = int(event.Action)
            except (TypeError, ValueError):
                action = event.Action
            frame = event.Frame
            if frame is not None:
                _register_frame_listener(frame, self)
            try:
                from com.sun.star.frame import FrameAction
                attached = int(FrameAction.COMPONENT_ATTACHED)
                detaching = int(FrameAction.COMPONENT_DETACHING)
                activated = int(FrameAction.FRAME_ACTIVATED)
                ui_activated = int(FrameAction.FRAME_UI_ACTIVATED)
            except Exception:
                attached = 3
                detaching = 4
                activated = 1
                ui_activated = 2
            if action in (attached, activated, ui_activated):
                controller = _frame_controller(frame)
                if controller is not None:
                    model = controller.getModel()
                    if model is not None and model.supportsService(u.CALC_DOC):
                        _attach_calc_controller(
                            self.ctx, controller, "frame action %s" % action)
            elif action in (detaching, 5):
                import vi_controller
                controller = _frame_controller(frame)
                if controller is not None:
                    model = controller.getModel()
                    if model is not None:
                        vi_controller.retire_for_model(model)
                if frame is not None:
                    _frames_with_listener.discard(id(frame))

        def disposing(self, event):
            pass

    return Listener(ctx)


def _bootstrap_open_calc_controllers(ctx, desktop):
    count = 0
    for frame in _walk_frames(desktop.getFrames()):
        controller = _frame_controller(frame)
        if controller is None:
            continue
        model = controller.getModel()
        if model is None:
            continue
        import vi_uno as u
        if not model.supportsService(u.CALC_DOC):
            continue
        if _attach_calc_controller(ctx, controller, "bootstrap") is not None:
            count += 1
    return count


def _hook_desktop(ctx):
    global _desktop_hooked, _frame_listener
    import vi_log

    smgr = ctx.ServiceManager
    desktop = smgr.createInstanceWithContext("com.sun.star.frame.Desktop", ctx)
    if not _desktop_hooked:
        _frame_listener = _make_frame_listener(ctx)
        seen = set()
        count = 0
        for frame in _walk_frames(desktop.getFrames(), seen):
            count += 1
            _register_frame_listener(frame, _frame_listener)
        _desktop_hooked = True
        vi_log.info("hook", "desktop hooked frames=%d" % count)
    attached = _bootstrap_open_calc_controllers(ctx, desktop)
    vi_log.info("hook", "bootstrap Calc controllers=%d" % attached)


def _apply_settings(ctx):
    global _config_applied
    import vi_uno as u
    import vi_log
    if _config_applied:
        return
    if u.apply_calc_settings(ctx):
        _config_applied = True
    else:
        vi_log.warn("config", "apply_calc_settings failed")


def _check_likesheets(ctx):
    import vi_uno as u
    import vi_log
    if u.likesheets_installed(ctx):
        msg = (
            "viSheets: LikeSheets extension is installed. "
            "Remove org.likesheets.extension before using viSheets."
        )
        vi_log.error("job", msg)
        print(msg, file=sys.stderr, flush=True)


def _run_job(ctx, args):
    _init_runtime()
    import vi_log
    vi_log.init(ctx)
    env = _parse_job_environment(args)
    vi_log.info("job", "ViSheetsJob.execute event=%r" % (env.get("EventName"),))
    try:
        _check_likesheets(ctx)
        _apply_settings(ctx)
        _attach_from_job_environment(ctx, env)
        _hook_desktop(ctx)
        _run_integration(ctx)
        vi_log.info("job", "ViSheetsJob finished ok")
    except Exception:
        vi_log.exception("job", "ViSheetsJob failed")
        raise
    return None


class ViSheetsJob(unohelper.Base, XJob):
    def __init__(self, ctx):
        self.ctx = ctx

    def execute(self, args):
        try:
            return _run_job(self.ctx, args)
        except Exception:
            try:
                print("viSheets: job failed\n%s" % traceback.format_exc(),
                      file=sys.stderr, flush=True)
            except Exception:
                pass
            raise


g_ImplementationHelper = unohelper.ImplementationHelper()
g_ImplementationHelper.addImplementation(
    ViSheetsJob,
    "org.visheets.ViSheetsJob",
    ("com.sun.star.task.Job",),
)
