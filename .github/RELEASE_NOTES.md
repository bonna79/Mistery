## Mistery v1.2

**New: SEARCH / EDIT window** (button in the main window, or `python rbf2src/search.py`)
- Search the rebuildable source `NAME.v`: block names, types, parameter names, values, wires (text or regex)
- Edit or delete parameters, clear a block, replace in all hits; SAVE keeps a `.bak` and checks the file still rebuilds
- PARENTS / CHILDREN: the chain of driving / driven blocks, level by level with counts (LAB/MLAB per ALM)
- IS CHILD OF: is a block driven by another one, and by which path
- LOGIC: every `LUT_MASK` shown as hex, as a boolean expression of the ALM inputs and in plain words
- `_rtl.v` / `_sim.v` open in text mode (line search/edit, dependencies from `assign` / `<=`)

**macOS and Linux**
- Builds and runs on macOS (Apple Silicon) and Linux; OPEN OUTPUT opens Finder / the file manager
- Mac app with its own icon; monospace font per system

### Downloads
| File | For |
| --- | --- |
| `Mistery-macos-arm64-v1.2.zip` | macOS, Apple Silicon. Unzip, right-click `Mistery.app` > Open (first time only) |
| `Mistery-windows-x64-v1.2.zip` | Windows 10/11 x64. Unzip, run `Mistery.exe` |
| `Mistery-linux-x86_64-v1.2.tar.gz` | Linux x86_64 (glibc 2.35+, e.g. Ubuntu 22.04+). Extract, run `./Mistery` |
| `Mistery-src-v1.2.zip` | Source, see `INSTALL.txt` |
| `Mistery-manual-EN.pdf` / `Mistery-manual-IT.pdf` | User manual, English / Italian |
