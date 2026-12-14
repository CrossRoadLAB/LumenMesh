#!/bin/bash
# LumenMesh – build the macOS app (double-click in Finder).
# Result: dist/LumenMesh.app and dist/LumenMesh.dmg (single file to share)
set -e
cd "$(dirname "$0")"

echo "== LumenMesh · macOS build =="

PY=python3
if ! command -v "$PY" >/dev/null 2>&1; then
  echo "Python 3 not found. Install it from https://www.python.org/downloads/macos/"
  read -r -p "Press Enter to close..." _
  exit 1
fi

if [ ! -x .venv/bin/python ]; then
  echo "Creating Python environment..."
  "$PY" -m venv .venv
fi

.venv/bin/python -m pip install --upgrade pip
.venv/bin/python -m pip install -r requirements.txt pyinstaller mido python-rtmidi

echo "Building..."
.venv/bin/pyinstaller --noconfirm LumenMesh.spec

# ad-hoc signature, needed to run on Apple Silicon
codesign --force --deep --sign - dist/LumenMesh.app 2>/dev/null || true

# one single file to share: LumenMesh.dmg (drag the app into Applications)
rm -rf dist/dmg dist/LumenMesh.dmg
mkdir -p dist/dmg
cp -R dist/LumenMesh.app dist/dmg/
ln -s /Applications dist/dmg/Applications
hdiutil create -volname LumenMesh -srcfolder dist/dmg -ov -format UDZO dist/LumenMesh.dmg
rm -rf dist/dmg

echo
echo "Done: $(pwd)/dist/LumenMesh.app"
echo "      $(pwd)/dist/LumenMesh.dmg"
open dist 2>/dev/null || true
read -r -p "Press Enter to close..." _
