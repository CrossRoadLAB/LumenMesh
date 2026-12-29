"""Aggiornamenti automatici da GitHub Releases.

Ogni release pubblica un `update.json` con la versione, l'id del "motore"
(runtime) e i file scaricabili. Se il motore installato è lo stesso basta
scaricare `LumenMesh-app.zip` (pochi MB, solo il codice dell'app): viene
estratto in <config>/updates/<versione> e il launcher (run.py) lo usa al
prossimo avvio. Se il motore è cambiato si scarica il programma completo:
installer su Windows, nuovo .exe per la versione portatile, .dmg su macOS.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import ssl
import subprocess
import sys
import tempfile
import threading
import urllib.request
import zipfile

from . import __version__
from .model import config_dir

HERE = os.path.dirname(os.path.abspath(__file__))
UA = f"LumenMesh/{__version__} (+https://github.com)"


# ------------------------------------------------------------------ info sulla build
def build_info() -> dict:
    try:
        with open(os.path.join(HERE, "build.json"), encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {}


def ver(v) -> tuple:
    return tuple(int(x) for x in re.findall(r"\d+", str(v))[:3])


def install_kind() -> str:
    """source | installed | portable | folder | macos"""
    if not getattr(sys, "frozen", False):
        return "source"
    if sys.platform == "darwin":
        return "macos"
    exe_dir = os.path.dirname(os.path.abspath(sys.executable))
    meipass = os.path.abspath(getattr(sys, "_MEIPASS", exe_dir))
    if not meipass.startswith(exe_dir):          # file unico: scompattato in una cartella temporanea
        return "portable"
    if any(n.startswith("unins") and n.endswith(".exe") for n in os.listdir(exe_dir)):
        return "installed"
    return "folder"


def manifest_url() -> str | None:
    override = os.environ.get("LUMEN_UPDATE_URL")       # per le prove
    if override:
        return override
    repo = build_info().get("repo")
    return f"https://github.com/{repo}/releases/latest/download/update.json" if repo else None


def available() -> bool:
    return manifest_url() is not None


def updates_dir() -> str:
    d = os.path.join(config_dir(), "updates")
    os.makedirs(d, exist_ok=True)
    return d


# ------------------------------------------------------------------ rete
def _ctx():
    try:
        import certifi
        return ssl.create_default_context(cafile=certifi.where())
    except Exception:
        return ssl.create_default_context()


def _check_url(url):
    if not (url.startswith("https://") or (os.environ.get("LUMEN_UPDATE_URL") and url.startswith("http://"))):
        raise ValueError("indirizzo non sicuro")


def fetch_manifest(timeout=10) -> dict:
    url = manifest_url()
    _check_url(url)
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Cache-Control": "no-cache"})
    with urllib.request.urlopen(req, timeout=timeout, context=_ctx()) as r:
        return json.loads(r.read().decode("utf-8"))


def download(url, dest, sha256=None, progress=None, cancel=None):
    _check_url(url)
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    h = hashlib.sha256()
    tmp = dest + ".part"
    with urllib.request.urlopen(req, timeout=30, context=_ctx()) as r, open(tmp, "wb") as f:
        total = int(r.headers.get("Content-Length") or 0)
        done = 0
        while True:
            if cancel is not None and cancel.is_set():
                raise InterruptedError("annullato")
            chunk = r.read(1 << 16)
            if not chunk:
                break
            f.write(chunk)
            h.update(chunk)
            done += len(chunk)
            if progress:
                progress(done, total)
    if sha256 and h.hexdigest().lower() != sha256.lower():
        os.remove(tmp)
        raise ValueError("file scaricato danneggiato (controllo SHA-256 fallito)")
    os.replace(tmp, dest)
    return dest


# ------------------------------------------------------------------ cosa scaricare
class Plan:
    """Che tipo di aggiornamento serve per passare alla versione del manifest."""

    def __init__(self, manifest: dict):
        self.m = manifest
        self.version = str(manifest.get("version", "0"))
        self.kind = install_kind()
        info = build_info()
        same_engine = manifest.get("runtime") and manifest.get("runtime") == info.get("runtime")
        self.light = bool(same_engine and manifest.get("app") and self.kind in ("installed", "portable", "folder", "macos"))
        self.asset = None
        if self.light:
            self.asset = manifest["app"]
        elif self.kind == "installed":
            self.asset = (manifest.get("windows") or {}).get("installer")
        elif self.kind == "portable":
            self.asset = (manifest.get("windows") or {}).get("portable")
        elif self.kind == "macos":
            import platform
            arch = "arm64" if platform.machine() == "arm64" else "x86_64"
            self.asset = (manifest.get("macos") or {}).get(arch)
        self.page = manifest.get("page")          # pagina della release (fallback)

    @property
    def size(self) -> int:
        return int((self.asset or {}).get("size") or 0)

    def notes(self, lang: str) -> str:
        n = self.m.get("notes") or {}
        return n.get(lang) or n.get("en") or next(iter(n.values()), "")


def newer(manifest: dict) -> bool:
    return ver(manifest.get("version")) > ver(__version__)


# ------------------------------------------------------------------ applicare
def apply_light(plan: Plan, progress=None, cancel=None) -> str:
    """Scarica ed estrae il solo codice dell'app. Ritorna la cartella pronta."""
    a = plan.asset
    base = updates_dir()
    tmpzip = os.path.join(base, f"app-{plan.version}.zip")
    download(a["url"], tmpzip, a.get("sha256"), progress, cancel)
    target = os.path.join(base, plan.version)
    work = target + ".tmp"
    shutil.rmtree(work, ignore_errors=True)
    try:
        with zipfile.ZipFile(tmpzip) as z:
            for n in z.namelist():                   # niente percorsi fuori dalla cartella
                if n.startswith("/") or ".." in n.replace("\\", "/").split("/"):
                    raise ValueError("archivio non valido")
            z.extractall(work)
        meta = json.load(open(os.path.join(work, "lumenmesh", "build.json"), encoding="utf-8"))
        if meta.get("runtime") != build_info().get("runtime") or not os.path.isfile(
                os.path.join(work, "lumenmesh", "app.py")):
            raise ValueError("aggiornamento non compatibile con questa installazione")
        shutil.rmtree(target, ignore_errors=True)
        os.replace(work, target)
        with open(os.path.join(target, "ok"), "w") as f:
            f.write(plan.version)
    finally:
        shutil.rmtree(work, ignore_errors=True)
        try:
            os.remove(tmpzip)
        except OSError:
            pass
    cleanup(keep=plan.version)
    return target


def cleanup(keep=None):
    """Toglie gli aggiornamenti vecchi o non più utilizzabili (ne tiene al massimo uno di riserva)."""
    try:
        base = updates_dir()
        info = build_info()
        entries = []
        for n in os.listdir(base):
            p = os.path.join(base, n)
            if not os.path.isdir(p):
                continue
            meta = {}
            try:
                meta = json.load(open(os.path.join(p, "lumenmesh", "build.json"), encoding="utf-8"))
            except Exception:
                pass
            if n.endswith(".tmp") or os.path.exists(os.path.join(p, "bad")) or meta.get("runtime") != info.get("runtime"):
                shutil.rmtree(p, ignore_errors=True)
            else:
                entries.append((ver(meta.get("version")), p))
        entries.sort(reverse=True)
        for _, p in entries[2:]:
            if os.path.basename(p) != keep:
                shutil.rmtree(p, ignore_errors=True)
    except Exception:
        pass


def restart():
    """Riavvia LumenMesh (il launcher sceglierà il codice aggiornato)."""
    args = [sys.executable] + ([] if getattr(sys, "frozen", False) else [os.path.abspath(sys.argv[0])])
    kw = {}
    if sys.platform == "win32":
        kw["creationflags"] = 0x00000008 | 0x00000200       # DETACHED_PROCESS | NEW_PROCESS_GROUP
    subprocess.Popen(args + [a for a in sys.argv[1:] if a != "--no-splash"], close_fds=True, **kw)


INNO_LANG = {"it": "italian", "en": "english", "es": "spanish", "fr": "french",
             "de": "german", "pt": "portuguese", "ja": "japanese"}


def apply_full(plan: Plan, lang="en", progress=None, cancel=None) -> str:
    """Scarica il programma completo e lo avvia/sostituisce. Ritorna cosa fare dopo:
    'quit' (l'app deve chiudersi) oppure 'opened' (macOS: il .dmg è aperto)."""
    a = plan.asset
    name = os.path.basename(a["url"].split("?")[0])
    if plan.kind == "installed":
        dest = download(a["url"], os.path.join(tempfile.gettempdir(), name), a.get("sha256"), progress, cancel)
        subprocess.Popen([dest, "/SILENT", "/SUPPRESSMSGBOXES", "/NORESTART", "/CLOSEAPPLICATIONS",
                          "/LANG=" + INNO_LANG.get(lang, "english")], close_fds=True)
        return "quit"
    if plan.kind == "portable":
        exe = os.path.abspath(sys.executable)
        new = download(a["url"], exe + ".new", a.get("sha256"), progress, cancel)
        script = os.path.join(tempfile.gettempdir(), "lumenmesh-update.cmd")
        with open(script, "w", encoding="utf-8") as f:
            f.write("@echo off\r\nset n=0\r\n:wait\r\ntimeout /t 1 /nobreak >nul\r\n"
                    f'move /y "{new}" "{exe}" >nul 2>&1 && goto done\r\n'
                    "set /a n+=1\r\nif %n% lss 60 goto wait\r\n"
                    f':done\r\nstart "" "{exe}"\r\ndel "%~f0"\r\n')
        subprocess.Popen(["cmd", "/c", script], close_fds=True, creationflags=0x08000000)  # CREATE_NO_WINDOW
        return "quit"
    if plan.kind == "macos":
        folder = os.path.expanduser("~/Downloads")
        os.makedirs(folder, exist_ok=True)
        dest = download(a["url"], os.path.join(folder, name), a.get("sha256"), progress, cancel)
        subprocess.Popen(["open", dest])
        return "opened"
    raise RuntimeError("aggiornamento completo non disponibile per questa copia")


class Job:
    """Esegue una funzione in un thread e riporta il risultato con callback
    (da collegare a segnali Qt per tornare nel thread dell'interfaccia)."""

    def __init__(self, fn, on_done, on_error):
        self.cancel = threading.Event()
        self.fn, self.on_done, self.on_error = fn, on_done, on_error
        threading.Thread(target=self._run, daemon=True).start()

    def _run(self):
        try:
            res = self.fn(self.cancel)
        except Exception as e:
            self.on_error(e)
        else:
            self.on_done(res)
