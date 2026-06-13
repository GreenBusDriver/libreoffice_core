#!/usr/bin/env bash
# Run viSheets unit tests and (optionally) UNO integration tests.
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
cd "$SCRIPT_DIR"

export PYTHONPATH="$SCRIPT_DIR${PYTHONPATH:+:$PYTHONPATH}"

if command -v python3 >/dev/null 2>&1; then
  PYTHON=python3
elif command -v python >/dev/null 2>&1; then
  PYTHON=python
else
  PYTHON="$(ls /nix/store/*-python3-*/bin/python3 2>/dev/null | head -1)"
fi
if [[ -z "$PYTHON" || ! -x "$PYTHON" ]]; then
  echo "error: need python3 for unit tests" >&2
  exit 1
fi

echo "=== viSheets unit tests ==="
if command -v pytest >/dev/null 2>&1; then
  pytest -q tests/unit "$@"
else
  "$PYTHON" -m unittest discover -s tests/unit -p 'test_*.py' -v "$@"
fi

if [[ "${VISHEETS_SKIP_INTEGRATION:-}" == "1" ]]; then
  echo "Skipping integration (VISHEETS_SKIP_INTEGRATION=1)"
  exit 0
fi

if [[ ! -x "${INSTDIR:-$SCRIPT_DIR/../instdir}/program/scalc" ]]; then
  echo "Skipping integration: instdir scalc not found (set INSTDIR=)"
  exit 0
fi

echo ""
"$SCRIPT_DIR/dev-integration-test.sh"
