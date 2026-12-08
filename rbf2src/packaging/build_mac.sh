#!/bin/bash
# Build Mistery.app for this Mac (Apple Silicon or Intel) and a zip to share.
# Run from anywhere:  bash rbf2src/packaging/build_mac.sh
# Result: rbf2src/dist/Mistery.app and rbf2src/release/Mistery-macos-<arch>-<version>.zip
set -euo pipefail
cd "$(dirname "$0")/../.."

command -v brew >/dev/null || { echo "Homebrew is needed: https://brew.sh"; exit 1; }
for f in cmake ninja xz python-tk; do
  brew list --formula "$f" >/dev/null 2>&1 || brew install "$f"
done

PY="$(brew --prefix)/bin/python3"
"$PY" -c "import tkinter" || { echo "this Python has no tkinter: brew install python-tk"; exit 1; }

# PyInstaller in a private venv (nothing installed system-wide)
if [ ! -x build/venv/bin/python ]; then
  "$PY" -m venv build/venv
fi
build/venv/bin/python -m pip install --quiet --upgrade pip pyinstaller

build/venv/bin/python rbf2src/packaging/build_app.py "$@"
echo
echo "Done. Open rbf2src/dist/Mistery.app, or share the zip in rbf2src/release/."
