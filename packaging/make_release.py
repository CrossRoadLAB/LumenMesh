"""Prepares the update files for a GitHub release.

  python packaging/make_release.py --repo owner/LumenMesh --assets dist

Creates in the assets folder:
  LumenMesh-app.zip  the app code only (light update, a few MB)
  update.json        what the app reads to know that a new version exists

The other files already in the assets folder (installer, portable .exe, .dmg)
are listed in update.json with their size and SHA-256.
Pass --base-url to point the download links somewhere else (used for tests).
"""
import argparse
import hashlib
import json
import os
import re
import sys
import zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "packaging"))
import build_info  # noqa: E402


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def changelog_notes(version):
    """Section of CHANGELOG.md for this version, split into English / Italiano."""
    try:
        text = open(os.path.join(ROOT, "CHANGELOG.md"), encoding="utf-8").read()
    except OSError:
        return {}
    m = re.search(r"^## \[" + re.escape(version) + r"\][^\n]*\n(.*?)(?=^## \[|\Z)", text, re.S | re.M)
    if not m:
        return {}
    body = m.group(1).strip()
    parts = re.split(r"^### .*?(English|Italiano)\s*$", body, flags=re.M)
    notes = {}
    for i in range(1, len(parts) - 1, 2):
        notes["en" if parts[i] == "English" else "it"] = parts[i + 1].strip()
    return notes or {"en": body}


def make_app_zip(dest):
    pkg = os.path.join(ROOT, "lumenmesh")
    with zipfile.ZipFile(dest, "w", zipfile.ZIP_DEFLATED) as z:
        for dirpath, dirnames, filenames in os.walk(pkg):
            dirnames[:] = [d for d in dirnames if d != "__pycache__"]
            for fn in sorted(filenames):
                if fn.endswith((".pyc", ".pyo")):
                    continue
                full = os.path.join(dirpath, fn)
                z.write(full, os.path.relpath(full, ROOT).replace(os.sep, "/"))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--repo", default=None)
    ap.add_argument("--assets", default="dist")
    ap.add_argument("--base-url", default=None)
    a = ap.parse_args()

    info = build_info.write(a.repo)
    v, repo = info["version"], info["repo"]
    if not repo and not a.base_url:
        sys.exit("repository unknown: pass --repo owner/name")
    base = (a.base_url or f"https://github.com/{repo}/releases/download/v{v}").rstrip("/")
    os.makedirs(a.assets, exist_ok=True)
    make_app_zip(os.path.join(a.assets, "LumenMesh-app.zip"))

    def asset(name):
        p = os.path.join(a.assets, name)
        if not os.path.isfile(p):
            return None
        return {"url": f"{base}/{name}", "size": os.path.getsize(p), "sha256": sha256(p)}

    manifest = {
        "version": v,
        "runtime": info["runtime"],
        "page": f"https://github.com/{repo}/releases/tag/v{v}" if repo else None,
        "notes": changelog_notes(v),
        "app": asset("LumenMesh-app.zip"),
        "windows": {"installer": asset("LumenMesh-Setup-windows-x64.exe"),
                    "portable": asset("LumenMesh-portable-windows-x64.exe")},
        "macos": {"arm64": asset("LumenMesh-macos-apple-silicon.dmg"),
                  "x86_64": asset("LumenMesh-macos-intel.dmg")},
    }
    with open(os.path.join(a.assets, "update.json"), "w", encoding="utf-8") as f:
        json.dump(manifest, f, ensure_ascii=False, indent=1)
    print(json.dumps({k: manifest[k] for k in ("version", "runtime")}), "->", a.assets)


if __name__ == "__main__":
    main()
