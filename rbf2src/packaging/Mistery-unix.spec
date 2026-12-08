# PyInstaller spec for macOS and Linux: GUI (Mistery) + CLI (mistery-convert) in one folder,
# on macOS also wrapped as Mistery.app. Build with packaging/build_app.py (it adds mistral-cv afterwards).
import sys
from pathlib import Path
R = Path(SPECPATH).parent                       # rbf2src/
paths = [str(R), str(R / "netlist")]
datas = [(str(R / "sim" / "rbf_prims.v"), "sim"), (str(R / "build" / "tables" / "p2p.txt"), "tables"),
         (str(R / "packaging" / "mistery.png"), ".")]
hidden = ["btir", "sitev", "simv", "alm", "rtlv", "search", "search_gui"]
gui = Analysis([str(R / "gui.py")], pathex=paths, datas=datas, hiddenimports=hidden, excludes=["numpy"])
cli = Analysis([str(R / "convert.py")], pathex=paths, datas=datas, hiddenimports=hidden, excludes=["numpy", "tkinter"])
MERGE((gui, "Mistery", "Mistery"), (cli, "mistery-convert", "mistery-convert"))
gexe = EXE(PYZ(gui.pure), gui.scripts, [], exclude_binaries=True, name="Mistery", console=False)
cexe = EXE(PYZ(cli.pure), cli.scripts, [], exclude_binaries=True, name="mistery-convert", console=True)
coll = COLLECT(gexe, gui.binaries, gui.datas, cexe, cli.binaries, cli.datas, name="Mistery")
if sys.platform == "darwin":
    app = BUNDLE(coll, name="Mistery.app", icon=str(R / "packaging" / "mistery.icns"), bundle_identifier="local.mistery.rbf2src",
                 info_plist={"NSHighResolutionCapable": True, "CFBundleShortVersionString": "1.2"})
