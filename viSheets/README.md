# viSheets

vi-style modal keybindings for LibreOffice Calc.

## Requirements

- LibreOffice 7.0+ with Python UNO (`python3-uno`)
- **Remove LikeSheets** before installing viSheets — they are mutually exclusive

## LikeSheets vs viSheets

| Topic | Detail |
|-------|--------|
| Coexistence | **Not supported.** Both hook Calc input; install one or the other. |
| Before viSheets | `unopkg remove -f org.likesheets.extension` |
| Install guard | `dev-install.sh` refuses to install if LikeSheets is still registered |
| Runtime check | On load, viSheets logs an error if LikeSheets is still present |
| Returning to LikeSheets | Remove viSheets, then re-enable or reinstall LikeSheets (see below) |

LikeSheets remaps global accelerators and adds a floating formula panel. viSheets uses modal `XKeyHandler` interception only while its modes are active and ships **no** `Accelerators.xcu`.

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

- **Navigate:** `hjkl`, arrows, `Tab` / `Shift+Tab`, `g` (top of data), `Shift+G` (bottom of data), `1`+`Shift+G` (cell A1 on current sheet)
- **Mode indicator:** document title suffix `— vi:CMD` / `INS` / `CELL` / `VIS` / `EX`; in edit modes `cur N/M [text|here]` shows the internal cursor (Calc does not show a native caret during extension-driven edit sync)
- **Insert:** `i`/`I` at beginning of cell; `a`/`A`/`Enter` at end (after ~250ms if `i`/`a` alone, or use `ir`/`ic`/`ar`/`ac` quickly for sheet ops)
- **Yank/cut/paste:** `yy`/`dd`/`x` cell; `yr`/`dr` row; `yc`/`dc` column. `p` inserts a row/column for row/col yanks (like header paste), or writes a cell for `yy`/`dd`.
- **Sheet ops:** `ir`/`ar`/`ic`/`ac` insert row/col; `dr`/`dc` structural delete row/col
- **Pending `d` alone:** no-op after 250ms
- **Undo:** `u` → `.uno:Undo`
- **Ex:** `:w` `:q` `:q!` `:wq` `:x` `:e` (mapped to Save / Close / Open)
- **CellCommand:** `hjkl` (j/k no-op), `w`/`b`, `0`/`$`, `x`/`X`, `dd`, `dw`, `r`, `i`/`a`/`I`/`A` → Insert

Ctrl+V, Backspace, and Delete are **not** remapped globally.

## Multi-window behavior

viSheets attaches one controller panel per spreadsheet document and registers key handlers on **every Calc view** of that document (including Window → New Window). Opening a document runs the UNO job hook; closing a document retires its panel and removes handlers. See `startup_smoke` and `multi_window_lifecycle` integration scenarios.

## Tests

```bash
./dev-test.sh
```

Unit tests cover mode routing, ex commands, undo, and controller lifecycle. Integration runs headless Calc scenarios including:

| Scenario | Checks |
|----------|--------|
| `startup_smoke` | Handler attached, title shows `vi:CMD`, GUI `j` moves selection |
| `ex_commands` | `:` → EX mode, `:w` returns to command, `Esc` cancels ex line |
| `undo_cut_cell` | `x` then `u` restores cell |
| `dd_cut_cell` / `yy_copy_cell` / `ir_insert_row` / `dr_delete_row` | Cut, yank/put, insert/delete row |
| `multi_window_lifecycle` | Second document gets a panel; close cleans up |
| `insert_esc_cell_command` | Insert → Esc → CELL with title cursor preview |
| `cell_edit_no_neighbor_leak` | Edit stays on original cell |

Set `VISHEETS_SKIP_INTEGRATION=1` to run unit tests only. Set `VISHEETS_LOG=debug` for stderr logging.

## Returning to LikeSheets

1. `unopkg remove org.visheets.extension`
2. Re-enable or reinstall LikeSheets (`unopkg add LikeSheets-*.oxt`)

## v2 (planned)

- Formula range pick while editing (`=SUM(` → Visual → insert `A1:B5`)
