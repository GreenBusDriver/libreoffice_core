# viSheets

vi-style modal keybindings for LibreOffice Calc.

## Requirements

- LibreOffice 7.0+ with Python UNO (`python3-uno`)
- **Remove LikeSheets** before installing viSheets — they are mutually exclusive

## Install

```bash
# Remove LikeSheets if present
../instdir/program/unopkg remove -f org.likesheets.extension

# Install viSheets
INSTDIR=../instdir ./dev-install.sh
```

Restart Calc after installing.

## Modes

| Mode | Enter | Exit |
|------|-------|------|
| Command | default | — |
| Insert | `i`, `a`, `Enter` | `Esc`, `Enter` (commit) |
| CellCommand | `Esc` from Insert (with content) | `Esc`, `Enter` |
| Visual | `v` | `Esc`, after y/d/x |
| Ex | `:` | `Enter`, `Esc` |

## Keybindings (summary)

- **Navigate:** `hjkl`, arrows, `Tab` / `Shift+Tab`, `g` / `G`
- **Insert:** `i`/`I` at beginning of cell; `a`/`A`/`Enter` at end (after ~250ms if `i`/`a` alone, or use `ir`/`ic`/`ar`/`ac` quickly for sheet ops)
- **Yank/cut/paste:** Visual `y` Copy, `d`/`x` Cut; Command `x` Cut cell; `yy` Copy cell; `dd` Cut cell; `dr`/`dc` Cut row/col; `p` Paste
- **Sheet ops:** `ir`/`ar`/`ic`/`ac` insert row/col
- **Pending `d` alone:** no-op after 250ms
- **Ex:** `:w` `:q` `:q!` `:wq` `:x` `:e`

Ctrl+V, Backspace, and Delete are **not** remapped globally.

## Tests

```bash
./dev-test.sh
```

Set `VISHEETS_LOG=debug` for stderr logging.

## Returning to LikeSheets

1. `unopkg remove org.visheets.extension`
2. Re-enable or reinstall LikeSheets (`unopkg add LikeSheets-*.oxt`)

## v2 (planned)

- Formula range pick while editing (`=SUM(` → Visual → insert `A1:B5`)
