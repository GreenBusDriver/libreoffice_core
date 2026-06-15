# -*- coding: utf-8 -*-
"""Unit tests for multi-document controller attach/detach (no LibreOffice)."""

import os
import sys
import types
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

if "uno" not in sys.modules:
    _uno = types.ModuleType("uno")
    _uno.createUnoStruct = lambda name: mock.Mock()
    sys.modules["uno"] = _uno

import vi_controller as ctrl


class ControllerLifecycleTests(unittest.TestCase):
    def setUp(self):
        ctrl._controllers.clear()

    def tearDown(self):
        ctrl._controllers.clear()

    def _calc_controller(self, model_id=1):
        controller = mock.Mock()
        controller.getVisibleRange = mock.Mock(return_value=mock.Mock())
        model = mock.Mock()
        model.supportsService.return_value = True
        model.__eq__ = lambda self, other: id(self) == id(other)
        controller.getModel.return_value = model
        setattr(model, "_id", model_id)
        return controller, model

    @mock.patch.object(ctrl.ViSheetsController, "ensure_view_handlers", return_value=True)
    def test_controller_for_reuses_panel_for_same_model(self, _ensure):
        ctx = mock.Mock()
        c1, model = self._calc_controller()
        p1 = ctrl.controller_for(ctx, c1, "test")
        c2, _ = self._calc_controller()
        c2.getModel.return_value = model
        p2 = ctrl.controller_for(ctx, c2, "test2")
        self.assertIs(p1, p2)
        self.assertEqual(len(ctrl.unique_panels()), 1)

    @mock.patch.object(ctrl.ViSheetsController, "ensure_view_handlers", return_value=True)
    def test_retire_for_model_detaches_panel(self, _ensure):
        ctx = mock.Mock()
        controller, model = self._calc_controller()
        panel = ctrl.controller_for(ctx, controller, "test")
        panel.detach = mock.Mock()
        ctrl.retire_for_model(model)
        panel.detach.assert_called_once()
        self.assertEqual(len(ctrl.unique_panels()), 0)


if __name__ == "__main__":
    unittest.main()
