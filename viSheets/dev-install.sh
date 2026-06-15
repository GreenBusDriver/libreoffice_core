#!/usr/bin/env bash
# Build and install viSheets into instdir user profile.
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
INSTDIR="${INSTDIR:-$SCRIPT_DIR/../instdir}"
UNOPKG="$INSTDIR/program/unopkg"
OXT="$SCRIPT_DIR/viSheets-${VERSION:-1.0.0}.oxt"
ID="org.visheets.extension"
LIKESHEETS_ID="org.likesheets.extension"

if [[ ! -x "$UNOPKG" ]]; then
  echo "error: unopkg not found at $UNOPKG (set INSTDIR)" >&2
  exit 1
fi

if "$UNOPKG" list -v "$LIKESHEETS_ID" &>/dev/null; then
  echo "error: LikeSheets is installed ($LIKESHEETS_ID)." >&2
  echo "Remove it before installing viSheets:" >&2
  echo "  $UNOPKG remove -f $LIKESHEETS_ID" >&2
  exit 1
fi

build_oxt() {
  local zipbin=""
  if command -v zip >/dev/null 2>&1; then
    zipbin="zip"
  else
    zipbin="$(ls /nix/store/*/bin/zip 2>/dev/null | head -1)"
  fi
  if [[ -z "$zipbin" || ! -x "$zipbin" ]]; then
    echo "error: need zip to build $OXT" >&2
    exit 1
  fi
  (cd "$SCRIPT_DIR" && rm -f "$(basename "$OXT")" && "$zipbin" -qr "$(basename "$OXT")" \
    META-INF/manifest.xml description.xml ViSheets.py vi_*.py \
    tests/integration/scenarios \
    registry/Settings.xcu registry/Jobs.xcu \
    pkg-description/pkg-description.en registration/license.txt)
}

build_oxt

export PATH="$INSTDIR/program:${PATH:-}"

rm -f "$INSTDIR/.lock"

echo "Removing old viSheets extension (if any)..."
"$UNOPKG" remove -f "$ID" 2>/dev/null || true

echo "Installing $OXT ..."
"$UNOPKG" add -f --suppress-license "$OXT"

echo "Installed:"
"$UNOPKG" list -v "$ID"
