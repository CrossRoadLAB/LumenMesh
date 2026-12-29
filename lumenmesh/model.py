"""Stato dell'app, geometria delle forme e salvataggio su disco.

Le coordinate delle forme sono normalizzate (0..1) rispetto all'uscita video,
così la stessa maschera funziona su proiettori con risoluzioni diverse.
Esportazione/importazione restano compatibili con le maschere della versione
Electron (spazio 1280×720); si importano anche le maschere esportate con "app": "lumamesh".
"""
from __future__ import annotations

import copy
import json
import math
import os
import sys

NSCENES = 5
PARAMS = [
    {"k": "speed", "min": 0.0, "max": 3.0, "v": 1.0},
    {"k": "inten", "min": 0.0, "max": 2.0, "v": 1.0},
    {"k": "hue", "min": 0.0, "max": 1.0, "v": 0.1},
    {"k": "sens", "min": 0.2, "max": 3.0, "v": 1.0},
    {"k": "pulse", "min": 0.0, "max": 1.0, "v": 0.0},
]
NSLOTS = 8
MAX_OUTPUTS = 6
MEDIA_BASE = 1000          # scena >= 1000 → media con id (scena - 1000)
INPUT_BASE = 900           # scena 900..902 → ingresso video IN 1..3 (punta a un media)
NINPUTS = 3
BLACK = -2                 # ingresso vuoto: nero
LEGACY_W, LEGACY_H = 1280, 720

VIDEO_EXT = {".mp4", ".mov", ".mkv", ".avi", ".webm", ".m4v", ".wmv", ".mpg", ".mpeg", ".gif", ".flv", ".ts"}
IMAGE_EXT = {".png", ".jpg", ".jpeg", ".bmp", ".webp", ".tif", ".tiff"}

RECT0 = [[440 / 1280, 210 / 720], [840 / 1280, 210 / 720], [840 / 1280, 510 / 720], [440 / 1280, 510 / 720]]
TRI0 = [[640 / 1280, 210 / 720], [850 / 1280, 510 / 720], [430 / 1280, 510 / 720]]


def config_dir() -> str:
    if sys.platform == "win32":
        base = os.environ.get("APPDATA") or os.path.expanduser("~")
        d = os.path.join(base, "LumenMesh")
    elif sys.platform == "darwin":
        d = os.path.expanduser("~/Library/Application Support/LumenMesh")
    else:
        d = os.path.join(os.environ.get("XDG_CONFIG_HOME", os.path.expanduser("~/.config")), "lumenmesh")
    old = d.replace("LumenMesh", "LumaMesh").replace("lumenmesh", "lumamesh")
    if not os.path.isdir(d) and old != d and os.path.isdir(old):
        try:
            os.rename(old, d)
            f_old, f_new = os.path.join(d, "lumamesh.json"), os.path.join(d, "lumenmesh.json")
            if os.path.isfile(f_old) and not os.path.isfile(f_new):
                os.rename(f_old, f_new)
        except OSError:
            pass
    os.makedirs(d, exist_ok=True)
    return d


# ---------------------------------------------------------------- geometria
def bil(p, u, v):
    """Interpolazione bilineare dentro un quadrilatero p0 TL, p1 TR, p2 BR, p3 BL."""
    ax = (1 - u) * p[0][0] + u * p[1][0]
    ay = (1 - u) * p[0][1] + u * p[1][1]
    cx = (1 - u) * p[3][0] + u * p[2][0]
    cy = (1 - u) * p[3][1] + u * p[2][1]
    return [(1 - v) * ax + v * cx, (1 - v) * ay + v * cy]


def outline(shape, n=48):
    if shape["type"] == "ell":
        return [bil(shape["pts"], 0.5 + 0.5 * math.cos(i / n * 2 * math.pi),
                    0.5 + 0.5 * math.sin(i / n * 2 * math.pi)) for i in range(n)]
    return [list(q) for q in shape["pts"]]


def centroid(pts):
    n = len(pts)
    return sum(q[0] for q in pts) / n, sum(q[1] for q in pts) / n


def valid_shape(x) -> bool:
    try:
        return (x["type"] in ("rect", "tri", "ell")
                and len(x["pts"]) == (3 if x["type"] == "tri" else 4)
                and all(len(q) == 2 and all(math.isfinite(float(c)) for c in q) for q in x["pts"]))
    except Exception:
        return False


def make_shape(kind, offset_i=0):
    o = (offset_i % 6) * 0.022
    base = TRI0 if kind == "tri" else RECT0
    return {"type": kind, "scene": -1, "fit": False, "pts": [[q[0] + o, q[1] + o * 16 / 9] for q in base]}


# ---------------------------------------------------------------- stato
class Output:
    def __init__(self, idx: int, screen: str = ""):
        self.name = f"OUT {idx + 1}"
        self.screen = screen          # nome dello schermo Qt, "" = finestra
        self.enabled = False          # non salvato: all'avvio le uscite sono spente
        self.scene = 0
        self.fit = "cover"
        self.layouts = [[] for _ in range(NSLOTS)]

    def to_dict(self):
        return {"name": self.name, "screen": self.screen, "scene": self.scene,
                "fit": self.fit, "layouts": self.layouts}

    @classmethod
    def from_dict(cls, idx, d):
        o = cls(idx, d.get("screen", ""))
        o.name = str(d.get("name", o.name))[:24]
        o.scene = int(d.get("scene", 0))
        o.fit = "contain" if d.get("fit") == "contain" else "cover"
        lay = d.get("layouts") or []
        for i in range(NSLOTS):
            if i < len(lay) and isinstance(lay[i], list):
                o.layouts[i] = [s for s in lay[i] if valid_shape(s)]
        return o


class State:
    def __init__(self):
        self.path = os.path.join(config_dir(), "lumenmesh.json")
        self.params = {p["k"]: p["v"] for p in PARAMS}
        self.lfo_target = ""
        self.lfo_rate = 0.3
        self.lfo_depth = 0.4
        self.presets = [None] * NSLOTS
        self.active_preset = 0
        self.active_layout = 0
        self.outputs = [Output(i) for i in range(3)]
        self.selected = 0
        self.media = []               # [{id, path, name, type}]
        self.next_media_id = 1
        self.lang = "it"
        self.snap = True
        self.vsync = False
        self.auto_update = True
        self.skip_version = ""
        self.win_geom = ""         # geometria finestra principale (base64 Qt)
        self.win_mode = "normal"   # normal | max | full
        self.panel = True
        self.midi_map = {}            # CC → chiave parametro
        self.inputs = [{"media": None} for _ in range(NINPUTS)]
        self.edit = True

    # -- comodità
    @property
    def out(self) -> Output:
        return self.outputs[self.selected]

    def shapes(self, o: Output | None = None):
        return (o or self.out).layouts[self.active_layout]

    def set_shapes(self, shapes, o: Output | None = None):
        (o or self.out).layouts[self.active_layout] = shapes

    def input_media(self, i):
        """Id del media assegnato all'ingresso i, o None."""
        mid = self.inputs[i].get("media") if 0 <= i < NINPUTS else None
        if mid is not None and any(m["id"] == mid and not m.get("missing") for m in self.media):
            return mid
        return None

    def scene_of(self, o: Output, shape=None) -> int:
        v = shape["scene"] if shape is not None and shape.get("scene", -1) >= 0 else o.scene
        if INPUT_BASE <= v < INPUT_BASE + NINPUTS:
            mid = self.input_media(v - INPUT_BASE)
            return BLACK if mid is None else MEDIA_BASE + mid
        if v >= MEDIA_BASE and not any(m["id"] == v - MEDIA_BASE for m in self.media):
            return 0
        if 0 <= v < NSCENES or v >= MEDIA_BASE:
            return v
        return 0

    # -- disco
    def load(self):
        try:
            with open(self.path, encoding="utf-8") as f:
                d = json.load(f)
        except Exception:
            return False
        try:
            for p in PARAMS:
                if p["k"] in d.get("params", {}):
                    self.params[p["k"]] = min(p["max"], max(p["min"], float(d["params"][p["k"]])))
            self.lfo_target = d.get("lfo_target", "") if d.get("lfo_target") in ("", "hue", "speed", "inten") else ""
            self.lfo_rate = float(d.get("lfo_rate", 0.3))
            self.lfo_depth = float(d.get("lfo_depth", 0.4))
            pr = d.get("presets")
            if isinstance(pr, list) and len(pr) == NSLOTS:
                self.presets = pr
            self.active_preset = min(NSLOTS - 1, max(0, int(d.get("active_preset", 0))))
            self.active_layout = min(NSLOTS - 1, max(0, int(d.get("active_layout", 0))))
            outs = d.get("outputs") or []
            if outs:
                self.outputs = [Output.from_dict(i, o) for i, o in enumerate(outs[:MAX_OUTPUTS])]
            self.selected = min(len(self.outputs) - 1, max(0, int(d.get("selected", 0))))
            self.media = [m for m in d.get("media", []) if isinstance(m, dict) and "id" in m and "path" in m]
            self.next_media_id = max([int(d.get("next_media_id", 1))] + [m["id"] + 1 for m in self.media])
            from . import i18n
            self.lang = d.get("lang") if d.get("lang") in i18n.LANGS else "en"
            self.snap = bool(d.get("snap", True))
            self.vsync = bool(d.get("vsync", False))
            self.auto_update = bool(d.get("auto_update", True))
            self.skip_version = str(d.get("skip_version", ""))
            self.win_geom = str(d.get("win_geom", ""))
            self.win_mode = d.get("win_mode") if d.get("win_mode") in ("normal", "max", "full") else "normal"
            self.panel = bool(d.get("panel", True))
            self.midi_map = {int(k): v for k, v in (d.get("midi_map") or {}).items()}
            for i, x in enumerate((d.get("inputs") or [])[:NINPUTS]):
                mid = x.get("media") if isinstance(x, dict) else None
                self.inputs[i]["media"] = int(mid) if isinstance(mid, int) else None
        except Exception:
            return False
        return True

    def save(self):
        d = {
            "app": "lumenmesh", "version": 1,
            "params": self.params, "lfo_target": self.lfo_target, "lfo_rate": self.lfo_rate,
            "lfo_depth": self.lfo_depth, "presets": self.presets, "active_preset": self.active_preset,
            "active_layout": self.active_layout, "outputs": [o.to_dict() for o in self.outputs],
            "selected": self.selected, "media": self.media, "next_media_id": self.next_media_id,
            "lang": self.lang, "snap": self.snap, "vsync": self.vsync, "auto_update": self.auto_update, "skip_version": self.skip_version,
            "win_geom": self.win_geom, "win_mode": self.win_mode, "panel": self.panel,
            "midi_map": {str(k): v for k, v in self.midi_map.items()},
            "inputs": self.inputs,
        }
        tmp = self.path + ".tmp"
        try:
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump(d, f, ensure_ascii=False, separators=(",", ":"))
            os.replace(tmp, self.path)
        except Exception:
            pass


# ---------------------------------------------------------------- maschere
def _portable_scene(v) -> bool:
    """Scene che hanno senso anche in un altro PC: le 5 scene e gli ingressi IN 1–3 (non i singoli file)."""
    return 0 <= v < NSCENES or INPUT_BASE <= v < INPUT_BASE + NINPUTS


def export_mask(shapes) -> dict:
    r = lambda v: round(v, 1)
    return {
        "app": "lumenmesh", "version": 1, "width": LEGACY_W, "height": LEGACY_H,
        "shapes": [{
            "type": s["type"], "fit": bool(s.get("fit")),
            "scene": s["scene"] if _portable_scene(s.get("scene", -1)) else -1,
            "pts": [[r(q[0] * LEGACY_W), r(q[1] * LEGACY_H)] for q in s["pts"]],
        } for s in shapes],
    }


def _from_old(o):
    c, n = math.cos(o["rot"]), math.sin(o["rot"])
    w, h = o["w"], o["h"]
    hh = ([[0, -h / 2], [w / 2, h / 2], [-w / 2, h / 2]] if o["type"] == "tri"
          else [[-w / 2, -h / 2], [w / 2, -h / 2], [w / 2, h / 2], [-w / 2, h / 2]])
    return {"type": o["type"], "scene": -1, "fit": False,
            "pts": [[o["x"] + x * c - y * n, o["y"] + x * n + y * c] for x, y in hh]}


def import_mask(data) -> list:
    """Restituisce le forme normalizzate o solleva ValueError."""
    if isinstance(data, list):
        arr = [x if "pts" in x else _from_old(x) for x in data]
        W, H = LEGACY_W, LEGACY_H
    elif isinstance(data, dict) and data.get("app") in ("lumenmesh", "lumamesh", "stage-vj") and isinstance(data.get("shapes"), list):
        arr = data["shapes"]
        W, H = float(data.get("width") or LEGACY_W), float(data.get("height") or LEGACY_H)
    else:
        raise ValueError("formato")
    if not arr or len(arr) > 64 or not all(valid_shape(x) for x in arr):
        raise ValueError("formato")
    out = []
    for x in arr:
        sc = x.get("scene", -1)
        out.append({"type": x["type"], "fit": bool(x.get("fit")),
                    "scene": sc if isinstance(sc, int) and _portable_scene(sc) else -1,
                    "pts": [[float(q[0]) / W, float(q[1]) / H] for q in x["pts"]]})
    return out


def clone(x):
    return copy.deepcopy(x)
