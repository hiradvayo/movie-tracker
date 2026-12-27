"""Languages for the PC app: English and Persian (فارسی).

Every visible text in the app is written in English and passed through t(). For Persian,
t() looks the English text up in fa_texts.FA; a text without a translation simply stays in
English. Placeholders look like {name}:

    t("Welcome back, {name}", name="Sara")

The chosen language is saved in a small file in the app's data folder (language.txt), so it
is remembered for every profile. The environment variable MOVIE_TRACKER_LANG ("en" or "fa")
overrides it, which is handy for testing.

The window layout stays left to right (Tk cannot mirror a whole window), but all text is
shown in Persian and Persian paragraphs read right to left by themselves.
"""

import os

import profiles
from fa_texts import FA

LANGUAGES = [("en", "English"), ("fa", "فارسی")]

_lang = None


def _file():
    return os.path.join(profiles.data_root(), "language.txt")


def get_lang():
    global _lang
    if _lang is None:
        wanted = os.environ.get("MOVIE_TRACKER_LANG", "").strip().lower()
        if wanted not in ("en", "fa"):
            try:
                with open(_file(), encoding="utf-8") as file:
                    wanted = file.read().strip().lower()
            except OSError:
                wanted = ""
        _lang = wanted if wanted in ("en", "fa") else "en"
    return _lang


def set_lang(value):
    """Remember the language. The screens are drawn again by the caller."""
    global _lang
    if value not in ("en", "fa"):
        return
    _lang = value
    try:
        os.makedirs(profiles.data_root(), exist_ok=True)
        with open(_file(), "w", encoding="utf-8") as file:
            file.write(value)
    except OSError:
        pass          # the choice still applies until the app is closed


def reset():
    """Forget the cached choice (used by tests)."""
    global _lang
    _lang = None


def t(text, **values):
    """Translate an English text and fill its {placeholders}."""
    out = FA.get(text, text) if get_lang() == "fa" else text
    return out.format(**values) if values else out
