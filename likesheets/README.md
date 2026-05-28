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
3. Restart when prompted.

## Verify

| Test | Expected |
|------|----------|
| Tools → Options → Calc → Input → **Press Enter to switch to edit mode** | On |
| **Show references in color** | On |
| **Ctrl+Shift+V** after copy | Paste values only |
| **Ctrl+V** after copy | Paste Special dialog |
| **Backspace** | Clears contents (no dialog) |
| **Delete** | Delete/clear dialog |
| Edit a formula, scroll cell off-screen | Floating **LikeSheets formula** panel |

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
