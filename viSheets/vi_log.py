# -*- coding: utf-8 -*-
"""Structured logging for viSheets."""

from __future__ import print_function

import os
import sys
from datetime import datetime

_LOG_LEVEL_ERROR = 40
_LOG_LEVEL_WARN = 30
_LOG_LEVEL_INFO = 20
_LOG_LEVEL_DEBUG = 10

_LEVELS = {
    "error": _LOG_LEVEL_ERROR,
    "warn": _LOG_LEVEL_WARN,
    "warning": _LOG_LEVEL_WARN,
    "info": _LOG_LEVEL_INFO,
    "debug": _LOG_LEVEL_DEBUG,
}

_threshold = _LOG_LEVEL_INFO
_file = None
_initialized = False


def init(ctx=None):
    global _threshold, _file, _initialized
    if _initialized:
        return
    raw = os.environ.get("VISHEETS_LOG", "info").strip().lower()
    _threshold = _LEVELS.get(raw, _LOG_LEVEL_INFO)
    path = os.environ.get("VISHEETS_LOG_FILE", "").strip()
    if not path:
        home = os.environ.get("HOME", "")
        if home:
            path = os.path.join(
                home, ".config/libreoffice/4/user/visheets.log")
    if path:
        try:
            parent = os.path.dirname(path)
            if parent and not os.path.isdir(parent):
                os.makedirs(parent, exist_ok=True)
            _file = open(path, "a", encoding="utf-8")
        except OSError:
            _file = None
    _initialized = True
    info("log", "viSheets logging threshold=%s file=%s" % (raw, path or "stderr"))


def _write(level, tag, msg):
    if level < _threshold:
        return
    ts = datetime.now().strftime("%H:%M:%S.%f")[:-3]
    line = "%s viSheets [%s] %s: %s" % (ts, level_name(level), tag, msg)
    try:
        print(line, file=sys.stderr, flush=True)
    except Exception:
        pass
    if _file is not None:
        try:
            _file.write(line + "\n")
            _file.flush()
        except Exception:
            pass


def level_name(level):
    for name, val in _LEVELS.items():
        if val == level and name != "warning":
            return name
    return str(level)


def error(tag, msg):
    _write(_LOG_LEVEL_ERROR, tag, msg)


def warn(tag, msg):
    _write(_LOG_LEVEL_WARN, tag, msg)


def info(tag, msg):
    _write(_LOG_LEVEL_INFO, tag, msg)


def debug(tag, msg):
    _write(_LOG_LEVEL_DEBUG, tag, msg)


def exception(tag, msg):
    import traceback
    error(tag, "%s\n%s" % (msg, traceback.format_exc()))
