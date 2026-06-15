#!/usr/bin/env bash
# Install viSheets, start headless Calc with in-process integration runner.
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
INSTDIR="${INSTDIR:-$SCRIPT_DIR/../instdir}"
PROGRAM="$INSTDIR/program"
SCALC="$PROGRAM/scalc"
STDERR_LOG="${STDERR_LOG:-/tmp/visheets-integration.stderr}"
RESULT_FILE="${VISHEETS_RESULT_FILE:-/tmp/visheets-integration-result}"
RESULT_LOG="${VISHEETS_RESULT_LOG:-${RESULT_FILE}.log}"
WAIT_SEC="${WAIT_SEC:-30}"

if [[ -z "${PYTHON:-}" ]]; then
  PYTHON="$(command -v python3 2>/dev/null || true)"
fi
if [[ -z "$PYTHON" || ! -x "$PYTHON" ]]; then
  PYTHON="$(ls /nix/store/*-python3-*/bin/python3 2>/dev/null | head -1)"
fi

export VISHEETS_TEST=1
export VISHEETS_RUN_INTEGRATION=1
export VISHEETS_LOG="${VISHEETS_LOG:-debug}"
export VISHEETS_RESULT_FILE="$RESULT_FILE"
export VISHEETS_RESULT_LOG="$RESULT_LOG"
export SAL_USE_VCLPLUGIN="${SAL_USE_VCLPLUGIN:-gen}"
export PYTHONPATH="$PROGRAM:${PYTHONPATH:-}"
export URE_BOOTSTRAP="vnd.sun.star.pathname:$PROGRAM/fundamentalrc"
export UNO_PATH="$PROGRAM"
export PATH="$PROGRAM:${PATH:-}"

echo "=== viSheets integration tests ==="

if [[ "${VISHEETS_SKIP_INSTALL:-}" != "1" ]]; then
  "$SCRIPT_DIR/dev-install.sh"
else
  echo "Skipping install (VISHEETS_SKIP_INSTALL=1)"
fi

pkill -f "$PROGRAM/soffice" 2>/dev/null || true
sleep 1
: >"$STDERR_LOG"
rm -f "$RESULT_FILE" "$RESULT_LOG"

echo "Starting Calc (VISHEETS_RUN_INTEGRATION=1)..."
"$SCALC" --headless --norestore "private:factory/scalc" >>"$STDERR_LOG" 2>&1 &
SCALC_PID=$!

cleanup() {
  kill "$SCALC_PID" 2>/dev/null || true
  wait "$SCALC_PID" 2>/dev/null || true
}
trap cleanup EXIT

echo "Waiting for integration result (up to ${WAIT_SEC}s)..."
PY_EXIT=1
for _ in $(seq 1 "$WAIT_SEC"); do
  if [[ -f "$RESULT_FILE" ]]; then
    PY_EXIT="$(tr -d '[:space:]' <"$RESULT_FILE")"
    break
  fi
  sleep 1
done

if [[ ! -f "$RESULT_FILE" ]]; then
  echo "FAIL: timed out waiting for $RESULT_FILE" >&2
  PY_EXIT=1
fi

echo "--- integration log ---"
if [[ -f "$RESULT_LOG" ]]; then
  cat "$RESULT_LOG"
else
  echo "(no log at $RESULT_LOG)"
fi

echo "--- viSheets stderr (last 30 lines) ---"
tail -30 "$STDERR_LOG" 2>/dev/null || true

if grep -qE 'viSheets \[error\]' "$STDERR_LOG" 2>/dev/null; then
  echo "FAIL: viSheets errors in stderr" >&2
  grep 'viSheets \[error\]' "$STDERR_LOG" >&2 || true
  exit 1
fi

if [[ "$PY_EXIT" -ne 0 ]]; then
  echo "FAIL: integration scenarios exit $PY_EXIT" >&2
  exit "$PY_EXIT"
fi

echo "=== integration tests passed ==="
