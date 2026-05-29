# LikeSheets

Google Sheets–like Calc UX for **stock** LibreOffice (install as an extension; no core build required).

## Features

| Feature | How |
|---------|-----|
| Enter → edit | `SwitchToEditMode=true` (Calc → Input) |
| Colored formula references | `ShowReference=true` |
| Ctrl+V → Paste Special | Accelerator swap |
| Ctrl+Shift+V → Paste values only | Accelerator swap |
| Backspace → clear contents | Accelerator swap |
| Delete → delete/clear dialog | Accelerator swap |
| Floating formula editor | Python UNO panel when the active cell scrolls off-screen |

## Build

```bash
cd likesheets
make
```

Produces `LikeSheets-1.0.0.oxt`.

## Requirements

- **LibreOffice 7.0+** (declared as `LibreOffice-minimal-version` in the extension manifest; do not use legacy `OpenOffice.org-minimal-version` only — that checks a separate OOo compatibility number, not your LO version).

## Install

1. Quit LibreOffice (recommended).
2. Open Calc → **Tools → Extensions…** → **Add…** → select `LikeSheets-1.0.0.oxt`.
3. **Restart LibreOffice** when prompted (required for accelerators and the startup job).

If you had an older LikeSheets installed, remove it first, restart, then install the new `.oxt` so registry merges apply cleanly.

## Debugging / logs

LikeSheets logs to **stderr** (run Calc from a terminal to see output). Control verbosity with environment variables:

| Variable | Values | Default |
|----------|--------|---------|
| `LIKESHEETS_LOG` | `error`, `warn`, `info`, `debug`, `trace` | `info` |
| `LIKESHEETS_LOG_FILE` | path to a log file | (none; at `debug`/`trace` also writes `~/.config/libreoffice/4/user/likesheets.log` if that directory exists) |

Example (verbose, from a local build):

```bash
export LIKESHEETS_LOG=debug
export LIKESHEETS_LOG_FILE=$HOME/likesheets-debug.log
~/repos/libreoffice/instdir/program/scalc
```

Look for lines prefixed with `LikeSheets:`. Useful tags: `hook`, `attach`, `panel`, `visibility`, `frame`, `job`.

`LikeSheets.py` is the single registered Python module. Only `unohelper` and `XJob` are imported at extension install time; all other `com.sun.star` imports and listener classes are initialized in `_init_runtime()` when the startup job runs (pythonloader only wires UNO imports for the component module, not separate `pythonpath/` files).

## Verify

| Test | Expected |
|------|----------|
| Tools → Options → Calc → Input → **Press Enter to switch to edit mode** | On |
| **Show references in color** | On |
| **Ctrl+Shift+V** after copy | Paste values only |
| **Ctrl+V** after copy | Paste Special dialog |
| **Backspace** | Clears contents (no dialog) |
| **Delete** | Delete/clear dialog |
| Select a formula cell, scroll so the cell is fully off-screen | Floating **LikeSheets formula** panel (not shown while the cell is still visible) |

## Uninstall

**Tools → Extensions…** → LikeSheets → **Remove** → restart if asked.

## Develop / test with a local LO build

```bash
nix develop ~/repos/nix-dev-envs#libreoffice
cd ~/repos/libreoffice/likesheets && make
~/repos/libreoffice/instdir/program/scalc
```

Install the `.oxt` from within that Calc instance (or copy into the user profile extensions folder).

## Limitations

- Floating panel does not draw colored reference outlines on the sheet grid (see Milestone 2 / `formula-range-finder-bug.md`).
- Four-corner fill handles are out of scope.
