"""Translations: one JSON file per language in lumenmesh/locales/.

To add a language, copy en.json to <code>.json, translate the values and keep
the {placeholders}; it appears in the menu automatically.
"""
import json
import os

DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "locales")
ORDER = ["it", "en", "es", "fr", "de", "pt", "ja", "zh"]
LANGS = {}

for fn in sorted(os.listdir(DIR)):
    if fn.endswith(".json"):
        try:
            with open(os.path.join(DIR, fn), encoding="utf-8") as f:
                LANGS[fn[:-5]] = json.load(f)
        except Exception:
            pass

CODES = [c for c in ORDER if c in LANGS] + sorted(c for c in LANGS if c not in ORDER)
FALLBACK = LANGS.get("en", {})


def t(lang, key, **kw):
    s = LANGS.get(lang, FALLBACK).get(key) or FALLBACK.get(key, key)
    return s.format(**kw) if kw else s


def name(lang):
    return LANGS.get(lang, {}).get("_name", lang.upper())


def scenes(lang):
    return LANGS.get(lang, FALLBACK).get("_scenes") or FALLBACK["_scenes"]


def system_lang():
    try:
        from PySide6.QtCore import QLocale
        code = QLocale.system().name().split("_")[0].lower()
    except Exception:
        code = "en"
    return code if code in LANGS else "en"
