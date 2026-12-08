#!/usr/bin/env python3
"""Source package to distribute: every file git tracks (committed state of HEAD), as .zip and .tar.gz.

Output: rbf2src/release/Mistery-src-<version>.zip and .tar.gz (folder Mistery-src-<version>/ inside).
The receiver follows INSTALL.txt (macOS, Linux, Windows).
Usage: python3 rbf2src/packaging/make_source_dist.py
"""
import subprocess, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
R = HERE.parent
ROOT = R.parent


def version():
    for line in (R / "gui.py").read_text().splitlines():
        if line.startswith("VERSION"):
            return line.split("=")[1].strip().strip('"')
    return "dev"


def main():
    if subprocess.run(["git", "-C", str(ROOT), "status", "--porcelain"], capture_output=True, text=True).stdout.strip():
        print("note: uncommitted changes are not included (the package is the committed HEAD)")
    rel = R / "release"
    rel.mkdir(exist_ok=True)
    name = f"Mistery-src-{version()}"
    for fmt, ext in (("zip", "zip"), ("tar.gz", "tar.gz")):
        out = rel / f"{name}.{ext}"
        subprocess.run(["git", "-C", str(ROOT), "archive", f"--format={fmt}", f"--prefix={name}/", "-o", str(out),
                        "HEAD"], check=True)
        print(f"wrote {out} ({out.stat().st_size / 1e6:.1f} MB)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
