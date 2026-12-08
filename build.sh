#!/bin/bash
# Mistery from source on macOS or Linux: build the engine (once) and start the app.
#   bash build.sh          build if needed, then open the GUI
#   bash build.sh --build  only build
# Needs cmake, ninja, a C++ compiler, liblzma and Python 3 with tkinter (see INSTALL.txt).
set -euo pipefail
cd "$(dirname "$0")"
if [ ! -x build/mistral-cv/mistral-cv ] || [ "${1:-}" = "--build" ]; then
  cmake -G Ninja -S . -B build -DCMAKE_BUILD_TYPE=Release
  ninja -C build
fi
[ "${1:-}" = "--build" ] && exit 0
exec python3 rbf2src/gui.py
