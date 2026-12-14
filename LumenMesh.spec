# PyInstaller spec – builds LumenMesh.
#   Windows: one single file, dist/LumenMesh.exe (everything inside)
#   macOS:   dist/LumenMesh.app (then packed into one .dmg by the build scripts)
# Usage:  pyinstaller --noconfirm LumenMesh.spec
# Set LUMEN_ONEDIR=1 to get a folder build instead (faster start, easier debugging).
import os
import re
import sys

from PyInstaller.utils.hooks import collect_all

ROOT = os.path.abspath(SPECPATH)
IS_MAC = sys.platform == "darwin"
IS_WIN = sys.platform == "win32"
ONEFILE = not IS_MAC and os.environ.get("LUMEN_ONEDIR") != "1"

with open(os.path.join(ROOT, "lumenmesh", "__init__.py"), encoding="utf-8") as f:
    VERSION = re.search(r'__version__\s*=\s*"([^"]+)"', f.read()).group(1)

datas = [
    (os.path.join(ROOT, "lumenmesh", "assets"), "lumenmesh/assets"),
    (os.path.join(ROOT, "lumenmesh", "locales"), "lumenmesh/locales"),
    (os.path.join(ROOT, "lumenmesh", "style.qss"), "lumenmesh"),
    (os.path.join(ROOT, "LICENSE"), "."),
    (os.path.join(ROOT, "THIRD_PARTY_NOTICES.md"), "."),
    (os.path.join(ROOT, "licenses"), "licenses"),
]
binaries, hiddenimports = [], ["sounddevice", "mido", "mido.backends.rtmidi"]
for pkg in ("moderngl", "glcontext"):
    d, b, h = collect_all(pkg)
    datas += d
    binaries += b
    hiddenimports += h

a = Analysis(
    [os.path.join(ROOT, "run.py")],
    pathex=[ROOT],
    datas=datas,
    binaries=binaries,
    hiddenimports=hiddenimports,
    excludes=([] if IS_WIN else ["tkinter"]) + ["PySide6.QtWebEngineCore", "PySide6.Qt3DCore", "PySide6.QtQuick"],
)
pyz = PYZ(a.pure)

icon = os.path.join(ROOT, "packaging", "icon.icns") if IS_MAC else os.path.join(ROOT, "lumenmesh", "assets", "icon.ico")

# start-up image shown while the single .exe unpacks (needs Tcl/Tk on the build machine)
splash = None
import importlib.util
if ONEFILE and importlib.util.find_spec("tkinter") is not None:
    try:
        splash = Splash(os.path.join(ROOT, "packaging", "splash.png"), binaries=a.binaries, datas=a.datas,
                        text_pos=None, always_on_top=True)
    except BaseException as e:  # no usable Tcl/Tk: build without it
        print("Splash disabled:", e)

if ONEFILE:
    extra = [splash, splash.binaries] if splash else []
    exe = EXE(
        pyz,
        a.scripts,
        a.binaries,
        a.datas,
        *extra,
        name="LumenMesh",
        console=False,
        icon=icon,
        upx=False,
        runtime_tmpdir=None,
    )
else:
    exe = EXE(
        pyz,
        a.scripts,
        [],
        exclude_binaries=True,
        name="LumenMesh",
        console=False,
        icon=icon,
        upx=False,
    )
    coll = COLLECT(exe, a.binaries, a.datas, name="LumenMesh")

if IS_MAC:
    app = BUNDLE(
        coll,
        name="LumenMesh.app",
        icon=icon,
        bundle_identifier="lab.crossroad.lumenmesh",
        version=VERSION,
        info_plist={
            "CFBundleName": "LumenMesh",
            "CFBundleDisplayName": "LumenMesh",
            "CFBundleShortVersionString": VERSION,
            "CFBundleVersion": VERSION,
            "NSHumanReadableCopyright": "© 2026 CrossRoad LAB · MIT License",
            "NSMicrophoneUsageDescription": "LumenMesh listens to the microphone to follow the beat of the music.",
            "NSHighResolutionCapable": True,
            "LSMinimumSystemVersion": "11.0",
        },
    )
