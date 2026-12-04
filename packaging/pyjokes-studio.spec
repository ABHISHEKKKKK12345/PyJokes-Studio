# PyInstaller spec - one file drives Windows, Linux and macOS builds.
# Build with:  pyinstaller --noconfirm packaging/pyjokes-studio.spec
import sys
from pathlib import Path

ROOT = Path(SPECPATH).parent  # noqa: F821 - SPECPATH is injected by PyInstaller
ASSETS = ROOT / "src" / "pyjokes_studio" / "assets"

a = Analysis(  # noqa: F821
    [str(ROOT / "scripts" / "launcher.py")],
    pathex=[str(ROOT / "src")],
    datas=[
        (str(ASSETS), "pyjokes_studio/assets"),  # fonts + OFL.txt + SHA256SUMS
        (str(ROOT / "THIRD_PARTY_NOTICES.md"), "pyjokes_studio/assets"),
    ],
    hiddenimports=["pyjokes"],
    excludes=["PySide6.QtWebEngineCore", "PySide6.QtQml", "PySide6.QtQuick", "tkinter"],
)
pyz = PYZ(a.pure)  # noqa: F821
exe = EXE(  # noqa: F821
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="PyJokesStudio",
    console=False,
    icon=None,
)
coll = COLLECT(exe, a.binaries, a.datas, name="PyJokesStudio")  # noqa: F821
if sys.platform == "darwin":
    app = BUNDLE(  # noqa: F821
        coll,
        name="PyJokes Studio.app",
        bundle_identifier="io.github.pyjokes-studio",
        info_plist={"NSHighResolutionCapable": True, "CFBundleShortVersionString": "1.0.0"},
    )
