"""Writes lumenmesh/build.json: version, GitHub repository and runtime id.

The runtime id is a fingerprint of everything that ends up in the compiled
"engine" (Python, Qt, FFmpeg… as chosen by requirements.txt, the launcher and
the PyInstaller spec). Releases with the same runtime id can update by
downloading only the small LumenMesh-app.zip; a different id means the full
installer/app must be downloaded.

Usage:  python packaging/build_info.py [--repo owner/name]
"""
import hashlib
import json
import os
import re
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RUNTIME_FILES = ["requirements.txt", "run.py", "LumenMesh.spec", "packaging/runtime.txt"]


def version():
    with open(os.path.join(ROOT, "lumenmesh", "__init__.py"), encoding="utf-8") as f:
        return re.search(r'__version__\s*=\s*"([^"]+)"', f.read()).group(1)


def runtime_id():
    h = hashlib.sha256()
    for rel in RUNTIME_FILES:
        p = os.path.join(ROOT, rel)
        if os.path.isfile(p):
            with open(p, "rb") as f:
                # line endings differ between Windows and macOS checkouts
                h.update(rel.encode() + b"\0" + f.read().replace(b"\r\n", b"\n") + b"\0")
    return h.hexdigest()[:16]


def repo_from_git():
    try:
        url = subprocess.run(["git", "-C", ROOT, "remote", "get-url", "origin"],
                             capture_output=True, text=True, timeout=10).stdout.strip()
    except Exception:
        return None
    m = re.search(r"github\.com[:/]+([^/]+/[^/]+?)(?:\.git)?/?$", url)
    return m.group(1) if m else None


def build_info(repo=None):
    repo = repo or os.environ.get("LUMEN_REPO") or os.environ.get("GITHUB_REPOSITORY") or repo_from_git()
    return {"version": version(), "repo": repo, "runtime": runtime_id()}


def write(repo=None):
    info = build_info(repo)
    with open(os.path.join(ROOT, "lumenmesh", "build.json"), "w", encoding="utf-8") as f:
        json.dump(info, f, indent=1)
    return info


if __name__ == "__main__":
    repo = sys.argv[sys.argv.index("--repo") + 1] if "--repo" in sys.argv else None
    print(json.dumps(write(repo)))
