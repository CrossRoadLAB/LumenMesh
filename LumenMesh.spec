# PyInstaller spec – builds LumenMesh.
#   Windows: dist/LumenMesh.exe, one single portable file (default)
#            dist/LumenMesh/ folder with LUMEN_ONEDIR=1 (packed by the installer, packaging/LumenMesh.iss)
#   macOS:   dist/LumenMesh.app (then packed into one .dmg by the build scripts)
# Usage:  pyinstaller --noconfirm LumenMesh.spec
#
# Updates: only run.py (the launcher) is frozen into the engine. The LumenMesh
# code is copied as a normal folder, app/lumenmesh, so small updates can replace
# it without reinstalling (see run.py and lumenmesh/updater.py).
import os
import re
import sys

from PyInstaller.utils.hooks import collect_all

ROOT = os.path.abspath(SPECPATH)
IS_MAC = sys.platform == "darwin"
IS_WIN = sys.platform == "win32"
ONEFILE = not IS_MAC and os.environ.get("LUMEN_ONEDIR") != "1"

sys.path.insert(0, os.path.join(ROOT, "packaging"))
import build_info  # noqa: E402

INFO = build_info.write()          # lumenmesh/build.json: version, repo, runtime id
VERSION = INFO["version"]
print("LumenMesh build info:", INFO)

# the app code as plain files (replaceable by updates), without caches
datas = []
pkg_dir = os.path.join(ROOT, "lumenmesh")
for dirpath, dirnames, filenames in os.walk(pkg_dir):
    dirnames[:] = [d for d in dirnames if d != "__pycache__"]
    rel = os.path.relpath(dirpath, ROOT)
    for fn in filenames:
        if not fn.endswith((".pyc", ".pyo")):
            datas.append((os.path.join(dirpath, fn), os.path.join("app", rel)))
datas += [
    (os.path.join(ROOT, "LICENSE"), "."),
    (os.path.join(ROOT, "THIRD_PARTY_NOTICES.md"), "."),
    (os.path.join(ROOT, "licenses"), "licenses"),
]

# everything the app code imports is analysed, so the engine contains it...
app_modules = ["lumenmesh." + os.path.splitext(f)[0] for f in os.listdir(pkg_dir)
               if f.endswith(".py") and f != "__init__.py"]
hiddenimports = ["lumenmesh"] + app_modules + ["sounddevice", "mido", "mido.backends.rtmidi", "certifi"]
# ...plus standard modules that future updates may use without needing a new engine
hiddenimports += [
    "json", "urllib.request", "urllib.parse", "ssl", "hashlib", "hmac", "zipfile", "shutil",
    "subprocess", "tempfile", "threading", "queue", "ctypes", "uuid", "random", "datetime",
    "csv", "base64", "struct", "socket", "platform", "webbrowser", "glob", "fnmatch",
    "statistics", "colorsys", "dataclasses", "enum", "functools", "itertools", "collections",
    "pathlib", "xml.etree.ElementTree", "wave", "array", "secrets", "heapq", "bisect",
    "textwrap", "string", "logging", "http.server", "socketserver", "concurrent.futures",
    "PySide6.QtNetwork", "PySide6.QtSvg",
]
if IS_WIN:
    hiddenimports += ["ctypes.wintypes", "winreg"]
binaries = []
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
# ...but the app code itself is not frozen: it lives in app/lumenmesh
a.pure = [m for m in a.pure if not (m[0] == "lumenmesh" or m[0].startswith("lumenmesh."))]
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
