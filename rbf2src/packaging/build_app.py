#!/usr/bin/env python3
"""Build the Mistery app for macOS (Apple Silicon or Intel) or Linux, ready to distribute.

Steps: build mistral-cv (cmake + ninja in build/), write its pin table (rbf2src/build/tables/p2p.txt),
bundle the Python app with PyInstaller (packaging/Mistery-unix.spec), put mistral-cv next to it, archive it.

Output:
  macOS  rbf2src/dist/Mistery.app                     double-click app (mistral-cv inside Contents/MacOS)
         rbf2src/release/Mistery-macos-arm64-vX.zip   the .app + the command line version + README
  Linux  rbf2src/dist/Mistery/                        Mistery (GUI), mistery-convert (CLI), mistral-cv/
         rbf2src/release/Mistery-linux-x86_64-vX.tar.gz

Needs: cmake, ninja, a C++ compiler, liblzma (xz), Python 3 with tkinter and PyInstaller.
macOS: brew install cmake ninja xz python-tk ; the wrapper build_mac.sh sets up PyInstaller in a venv.
Usage: python3 rbf2src/packaging/build_app.py [--skip-engine] [--no-archive]
"""
import platform, shutil, subprocess, sys, tarfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
R = HERE.parent                 # rbf2src/
ROOT = R.parent                 # repository
BUILD = ROOT / "build"
MODEL = "5CSEBA6U23I7"


def version():
    for line in (R / "gui.py").read_text().splitlines():
        if line.startswith("VERSION"):
            return line.split("=")[1].strip().strip('"')
    return "dev"


def run(cmd, **kw):
    print("+", " ".join(map(str, cmd)), flush=True)
    subprocess.run([str(c) for c in cmd], check=True, **kw)


def build_engine():
    run(["cmake", "-G", "Ninja", "-S", ROOT, "-B", BUILD, "-DCMAKE_BUILD_TYPE=Release"])
    run(["ninja", "-C", BUILD])


def main(argv):
    mac = sys.platform == "darwin"
    if not mac and not sys.platform.startswith("linux"):
        sys.exit("macOS or Linux only: on Windows use packaging/build_exe.py")
    try:
        import tkinter  # noqa: F401
    except ImportError:
        sys.exit("this Python has no tkinter (macOS: brew install python-tk; Linux: apt install python3-tk)")
    if "--skip-engine" not in argv:
        build_engine()
    mcv = BUILD / "mistral-cv" / "mistral-cv"
    if not mcv.is_file():
        sys.exit(f"missing {mcv}: build the engine first (run without --skip-engine)")

    p2p = R / "build" / "tables" / "p2p.txt"
    p2p.parent.mkdir(parents=True, exist_ok=True)
    print("+ mistral-cv p2p >", p2p, flush=True)
    p2p.write_text(subprocess.run([str(mcv), "p2p", MODEL], capture_output=True, text=True, check=True).stdout)

    work, dist = R / "build" / "pyinstaller", R / "dist"
    shutil.rmtree(dist, ignore_errors=True)
    run([sys.executable, "-m", "PyInstaller", "--noconfirm", "--clean", "--workpath", work, "--distpath", dist,
         HERE / "Mistery-unix.spec"])
    shutil.rmtree(work, ignore_errors=True)

    folder = dist / "Mistery"
    targets = [folder]
    if mac:
        targets.append(dist / "Mistery.app" / "Contents" / "MacOS")
    for t in targets:
        (t / "mistral-cv").mkdir(parents=True, exist_ok=True)
        shutil.copy2(mcv, t / "mistral-cv" / "mistral-cv")
    shutil.copy2(HERE / "README-unix.txt", folder / "README.txt")
    if mac:   # the bundle changed after PyInstaller signed it: sign it again (ad hoc, for this Mac and others)
        run(["codesign", "--force", "--deep", "--sign", "-", dist / "Mistery.app"])

    if "--no-archive" in argv:
        return 0
    rel = R / "release"
    rel.mkdir(exist_ok=True)
    arch = platform.machine().lower().replace("aarch64", "arm64").replace("amd64", "x86_64")
    name = f"Mistery-{'macos' if mac else 'linux'}-{arch}-{version()}"
    if mac:
        out = rel / f"{name}.zip"
        out.unlink(missing_ok=True)
        # ditto keeps the app's symlinks, permissions and signature intact
        stage = rel / name
        shutil.rmtree(stage, ignore_errors=True)
        stage.mkdir()
        run(["cp", "-R", dist / "Mistery.app", stage / "Mistery.app"])
        run(["cp", "-R", folder, stage / "Mistery-commandline"])
        shutil.copy2(HERE / "README-unix.txt", stage / "README.txt")
        run(["ditto", "-c", "-k", "--keepParent", stage, out])
        shutil.rmtree(stage)
    else:
        out = rel / f"{name}.tar.gz"
        with tarfile.open(out, "w:gz") as tf:
            tf.add(folder, arcname=name)
    print(f"release {out} ({out.stat().st_size / 1e6:.0f} MB)")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
