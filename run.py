"""LumenMesh launcher.

In the compiled app this file is the only Python code frozen into the engine.
The LumenMesh code itself is a normal folder (app/lumenmesh) that can be
replaced by small updates: at start-up the launcher picks the newest
downloaded update that fits this engine, and falls back to the bundled code
if an update is broken.
"""
import json
import os
import re
import shutil
import subprocess
import sys


def _config_dir():
    if sys.platform == "win32":
        return os.path.join(os.environ.get("APPDATA") or os.path.expanduser("~"), "LumenMesh")
    if sys.platform == "darwin":
        return os.path.expanduser("~/Library/Application Support/LumenMesh")
    return os.path.join(os.environ.get("XDG_CONFIG_HOME", os.path.expanduser("~/.config")), "lumenmesh")


def _ver(v):
    return tuple(int(x) for x in re.findall(r"\d+", str(v))[:3])


def _read_json(path):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return None


def _candidates():
    """Code folders to try, best first: newest valid update, then the bundled code."""
    bundled = os.path.join(getattr(sys, "_MEIPASS", ""), "app")
    info = _read_json(os.path.join(bundled, "lumenmesh", "build.json")) or {}
    found = []
    upd = os.path.join(_config_dir(), "updates")
    if os.path.isdir(upd) and info.get("runtime"):
        for name in os.listdir(upd):
            d = os.path.join(upd, name)
            meta = _read_json(os.path.join(d, "lumenmesh", "build.json")) or {}
            if (os.path.isfile(os.path.join(d, "ok")) and not os.path.exists(os.path.join(d, "bad"))
                    and meta.get("runtime") == info["runtime"]
                    and _ver(meta.get("version")) > _ver(info.get("version"))):
                found.append((_ver(meta["version"]), d))
    found.sort(reverse=True)
    return [d for _, d in found] + [bundled]


def _mark_bad(folder, err):
    try:
        with open(os.path.join(folder, "bad"), "w", encoding="utf-8") as f:
            f.write(repr(err))
    except Exception:
        shutil.rmtree(folder, ignore_errors=True)


def _forget_lumenmesh():
    for name in list(sys.modules):
        if name == "lumenmesh" or name.startswith("lumenmesh."):
            del sys.modules[name]


def main():
    if not getattr(sys, "frozen", False):          # running from source
        from lumenmesh.app import main as app_main
        return app_main()
    folders = _candidates()
    bundled = folders[-1]
    for folder in folders:
        sys.path.insert(0, folder)
        try:
            import lumenmesh.app as app
        except Exception as e:                       # broken update: try the next one
            sys.path.remove(folder)
            _forget_lumenmesh()
            if folder != bundled:
                _mark_bad(folder, e)
                continue
            raise
        try:
            return app.main()
        except Exception as e:
            if folder == bundled:
                raise
            _mark_bad(folder, e)                     # crashed while starting: restart on the previous code
            subprocess.Popen([sys.executable] + sys.argv[1:])
            return 1


if __name__ == "__main__":
    sys.exit(main())
