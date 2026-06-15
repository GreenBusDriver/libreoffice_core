# -*- coding: utf-8 -*-
"""Per-document controller and XKeyHandler."""

from __future__ import print_function

import vi_log as log
import vi_modes as modes
import vi_commands as commands
import vi_cell_edit as cell_edit
import vi_visual as visual
import vi_ex as ex
import vi_uno as u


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
            for sub in _walk_frames(frame.getFrames(), seen):
                yield sub
        except Exception:
            pass


def _frame_controller(frame):
    if frame is None:
        return None
    try:
        return frame.getController()
    except Exception:
        return None


def _all_view_controllers(ctx, model):
    smgr = ctx.ServiceManager
    desktop = smgr.createInstanceWithContext("com.sun.star.frame.Desktop", ctx)
    ctrls = []
    seen = set()
    for frame in _walk_frames(desktop.getFrames()):
        ctrl = _frame_controller(frame)
        if ctrl is None:
            continue
        try:
            if ctrl.getModel() != model:
                continue
        except Exception:
            continue
        if not hasattr(ctrl, "getVisibleRange"):
            continue
        key = id(ctrl)
        if key in seen:
            continue
        seen.add(key)
        ctrls.append(ctrl)
    return ctrls


class ViSheetsController(object):
    def __init__(self, ctx, controller):
        self.ctx = ctx
        self.controller = controller
        self.document = controller.getModel()
        self.state = modes.ModeState()
        self._handler_map = {}
        self._selection_map = {}
        self._retired = False
        self.ensure_view_handlers()

    def _effective_controller(self):
        doc = self.document
        if doc is not None:
            try:
                cur = doc.getCurrentController()
                if cur is not None and hasattr(cur, "getVisibleRange"):
                    return cur
            except Exception:
                pass
        ctrl = self.controller
        if ctrl is not None and hasattr(ctrl, "getVisibleRange"):
            return ctrl
        return None

    def _detach_selection_from(self, ctrl):
        if ctrl is None:
            return
        stale = []
        for key, (c, listener) in list(self._selection_map.items()):
            try:
                same = c == ctrl
            except Exception:
                same = key == id(ctrl)
            if not same:
                continue
            try:
                if hasattr(c, "removeSelectionChangeListener"):
                    c.removeSelectionChangeListener(listener)
            except Exception:
                log.exception("ctrl", "removeSelectionChangeListener failed")
            stale.append(key)
        for key in stale:
            self._selection_map.pop(key, None)

    def on_selection_changed(self):
        if self._retired:
            return
        ctrl = self._effective_controller()
        if ctrl is None:
            return
        try:
            cell_edit.on_selection_changed(
                self.ctx, ctrl, self.document, self.state)
        except Exception:
            log.exception("ctrl", "on_selection_changed failed")

    def ensure_view_handlers(self):
        """Attach key handlers to every Calc view controller for this document."""
        if self._retired:
            return False
        targets = _all_view_controllers(self.ctx, self.document)
        if not targets:
            log.warn("ctrl", "no Calc view controllers found")
            return False
        new_attach = False
        for ctrl in targets:
            if any(c == ctrl for c, _ in self._handler_map.values()):
                continue
            self._detach_handler_from(ctrl)
            self._detach_selection_from(ctrl)
            handler = create_key_handler(self)
            try:
                ctrl.addKeyHandler(handler)
                self._handler_map[id(ctrl)] = (ctrl, handler)
                sel_listener = create_selection_listener(self)
                ctrl.addSelectionChangeListener(sel_listener)
                self._selection_map[id(ctrl)] = (ctrl, sel_listener)
                log.info("ctrl", "key handler attached")
                new_attach = True
            except Exception:
                log.exception("ctrl", "addKeyHandler failed")
        eff = self._effective_controller()
        if eff is not None:
            self.controller = eff
            if new_attach:
                u.dispatch(self.ctx, eff, ".uno:AcceptFormula")
            refresh_status(self)
        return bool(self._handler_map)

    def _detach_handler_from(self, ctrl):
        """Remove our handler from *ctrl* (UNO object identity, not id())."""
        if ctrl is None:
            return
        stale = []
        for key, (c, handler) in list(self._handler_map.items()):
            try:
                same = c == ctrl
            except Exception:
                same = key == id(ctrl)
            if not same:
                continue
            try:
                if hasattr(c, "removeKeyHandler"):
                    c.removeKeyHandler(handler)
            except Exception:
                log.exception("ctrl", "removeKeyHandler failed")
            stale.append(key)
        for key in stale:
            self._handler_map.pop(key, None)

    def detach(self):
        if self._retired:
            return
        self._retired = True
        self.state.clear_pending()
        for key, (ctrl, handler) in list(self._handler_map.items()):
            try:
                if hasattr(ctrl, "removeKeyHandler"):
                    ctrl.removeKeyHandler(handler)
            except Exception:
                log.exception("ctrl", "removeKeyHandler failed")
        self._handler_map.clear()
        for key, (ctrl, listener) in list(self._selection_map.items()):
            try:
                if hasattr(ctrl, "removeSelectionChangeListener"):
                    ctrl.removeSelectionChangeListener(listener)
            except Exception:
                log.exception("ctrl", "removeSelectionChangeListener failed")
        self._selection_map.clear()

    def simulate_key(self, ch, code=0, mod=0):
        class E(object):
            pass
        e = E()
        if code:
            e.KeyCode = code
            e.KeyChar = ch or ""
        elif ch and len(ch) == 1:
            e.KeyCode = u.letter_key_code(ch)
            e.KeyChar = ""
        else:
            e.KeyCode = 0
            e.KeyChar = ch or ""
        e.Modifiers = mod
        return _dispatch_key(self, e)

    def press_gui_key(self, ch="", code=0, mod=0):
        """Feed a key through XKeyHandler.keyPressed (same path as Calc GUI)."""
        if self._retired:
            return False
        self.ensure_view_handlers()
        eff = self._effective_controller()
        if eff is None:
            return False
        entry = self._handler_map.get(id(eff))
        if entry is None:
            if not self._handler_map:
                log.warn("ctrl", "press_gui_key: no handlers attached")
                return False
            entry = next(iter(self._handler_map.values()))
        _, handler = entry
        event = u.gui_key_event(ch=ch, code=code, mod=mod)
        return handler.keyPressed(event)

    def get_mode(self):
        return self.state.mode

    def get_selection(self):
        ctrl = self._effective_controller()
        if ctrl is None:
            return None
        addr = u.cell_address(ctrl.getSelection())
        if addr is None:
            return None
        return {
            "sheet": int(addr.Sheet),
            "column": int(addr.Column),
            "row": int(addr.Row),
        }


def _dispatch_key(panel, event):
    if panel._retired:
        return False
    ch, code, mod = u.event_key(event)
    state = panel.state
    mode = state.mode
    prev_mode = mode
    ch_lower = u.latin_lower(ch) if ch else ch

    is_esc = u.is_escape(code)
    if is_esc or mode in (modes.MODE_INSERT, modes.MODE_CELL_COMMAND):
        log.info(
            "key",
            "mode=%s code=%s ch=%r mod=%d%s"
            % (mode, code, ch, mod, " ESC" if is_esc else ""))
    else:
        log.debug("key", "mode=%s code=%s ch=%r mod=%d" % (mode, code, ch, mod))

    ctx = panel.ctx
    controller = panel._effective_controller()
    if controller is None:
        return False
    panel.controller = controller
    document = panel.document
    if mode == modes.MODE_COMMAND:
        commands.process_pending(ctx, controller, document, state)
        mode = state.mode
    desktop = None
    try:
        smgr = ctx.ServiceManager
        desktop = smgr.createInstanceWithContext(
            "com.sun.star.frame.Desktop", ctx)
    except Exception:
        pass

    handled = False
    key = ch_lower if ch and len(ch) == 1 else ch

    if mode == modes.MODE_COMMAND:
        handled = commands.handle_command(
            ctx, controller, document, desktop, state, key, code, mod)
    elif mode == modes.MODE_INSERT:
        handled = cell_edit.handle_insert(
            ctx, controller, document, state, ch, code, mod)
        if not handled and state.mode == modes.MODE_COMMAND:
            log.info("key", "redispatch after stale insert edit")
            handled = commands.handle_command(
                ctx, controller, document, desktop, state, key, code, mod)
    elif mode == modes.MODE_CELL_COMMAND:
        handled = cell_edit.handle_cell_command(
            ctx, controller, document, state, ch, code, mod)
        if not handled and state.mode == modes.MODE_COMMAND:
            log.info("key", "redispatch after stale cell_command edit")
            handled = commands.handle_command(
                ctx, controller, document, desktop, state, key, code, mod)
    elif mode == modes.MODE_VISUAL:
        handled = visual.handle_key(ctx, controller, state, key, code, mod)
    elif mode == modes.MODE_VIM_COMMAND:
        handled = ex.handle_key(
            ctx, controller, document, desktop, state, ch, code, mod)

    if handled or prev_mode != state.mode:
        if handled and (prev_mode != state.mode or is_esc):
            log.info(
                "key",
                "transition: %s -> %s handled=%s esc=%s"
                % (prev_mode, state.mode, handled, is_esc))
        elif prev_mode != state.mode:
            log.info(
                "key",
                "transition: %s -> %s handled=%s (stale edit cleared)"
                % (prev_mode, state.mode, handled))
        _update_status(panel)
    elif is_esc:
        log.warn(
            "key",
            "Esc not handled in mode=%s (Calc may also react)" % prev_mode)
    return handled


def refresh_status(panel):
    import vi_status
    vi_status.update(panel)


def _update_status(panel):
    import vi_status
    vi_status.update(panel)


def create_key_handler(panel):
    import unohelper
    from com.sun.star.awt import XKeyHandler

    class ViKeyHandler(unohelper.Base, XKeyHandler):
        def __init__(self, p):
            self.panel = p

        def keyPressed(self, event):
            try:
                return _dispatch_key(self.panel, event)
            except Exception:
                log.exception("key", "keyPressed failed")
                return False

        def keyReleased(self, event):
            try:
                if self.panel.state.pending_command is not None:
                    commands.process_pending(
                        self.panel.ctx,
                        self.panel._effective_controller(),
                        self.panel.document,
                        self.panel.state)
                    if self.panel.state.mode != modes.MODE_COMMAND:
                        _update_status(self.panel)
            except Exception:
                log.exception("key", "keyReleased failed")
            return False

        def disposing(self, event):
            pass

    return ViKeyHandler(panel)


def create_selection_listener(panel):
    import unohelper
    from com.sun.star.view import XSelectionChangeListener

    class ViSelectionListener(unohelper.Base, XSelectionChangeListener):
        def __init__(self, p):
            self.panel = p

        def changed(self, event):
            try:
                self.panel.on_selection_changed()
            except Exception:
                log.exception("ctrl", "selection changed failed")

        def disposing(self, event):
            pass

    return ViSelectionListener(panel)


_controllers = {}


def _doc_identity(model):
    if model is None:
        return None
    try:
        loc = model.getLocation()
        if loc:
            return loc
    except Exception:
        pass
    return id(model)


def _same_document(a, b):
    if a is None or b is None:
        return False
    try:
        if a == b:
            return True
    except Exception:
        pass
    try:
        return _doc_identity(a) == _doc_identity(b)
    except Exception:
        return False


def _find_panel_for_model(model):
    """One panel per spreadsheet; pyuno may expose the same doc with different id()."""
    if model is None:
        return None
    panel = _controllers.get(id(model))
    if panel is not None and not panel._retired:
        return panel
    for panel in list(_controllers.values()):
        if panel._retired:
            continue
        try:
            if _same_document(panel.document, model):
                old_key = None
                for k, p in list(_controllers.items()):
                    if p is panel:
                        old_key = k
                        break
                if old_key is not None and old_key != id(model):
                    _controllers.pop(old_key, None)
                _controllers[id(model)] = panel
                panel.document = model
                return panel
        except Exception:
            pass
    return None


def unique_panels():
    """Panels deduplicated by document identity."""
    unique = []
    for panel in _controllers.values():
        if panel._retired:
            continue
        for existing in unique:
            try:
                if _same_document(existing.document, panel.document):
                    break
            except Exception:
                pass
        else:
            unique.append(panel)
    return unique


def controller_for(ctx, controller, reason=""):
    if controller is None:
        return None
    if not hasattr(controller, "getVisibleRange"):
        log.debug("ctrl", "skip: not a Calc view controller (%s)" % reason)
        return None
    model = controller.getModel()
    if model is None or not model.supportsService(u.CALC_DOC):
        return None
    panel = _find_panel_for_model(model)
    if panel is None or panel._retired:
        unique = unique_panels()
        if len(unique) == 1:
            try:
                smgr = ctx.ServiceManager
                desktop = smgr.createInstanceWithContext(
                    "com.sun.star.frame.Desktop", ctx)
                if int(desktop.getComponents().getCount()) == 1:
                    panel = unique[0]
                    panel.document = model
                    panel.controller = controller
                    panel.ensure_view_handlers()
                    _controllers[id(model)] = panel
                    log.info("ctrl", "reuse panel (%s)" % reason)
                    return panel
            except Exception:
                pass
        panel = ViSheetsController(ctx, controller)
        _controllers[id(model)] = panel
        log.info("ctrl", "new controller (%s)" % reason)
    else:
        panel.ensure_view_handlers()
    return panel


def retire_for_model(model):
    panel = _find_panel_for_model(model)
    if panel is None:
        key = id(model)
        panel = _controllers.pop(key, None)
    else:
        for k, p in list(_controllers.items()):
            if p is panel:
                _controllers.pop(k, None)
    if panel is not None:
        panel.detach()


def get_controller(model):
    return _find_panel_for_model(model)


def all_controllers():
    return list(_controllers.values())
