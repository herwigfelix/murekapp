# i18n.py — murekapp spricht Deutsch und Englisch.
#
# Die Texte stehen auf Deutsch im Code und werden mit _() markiert; die
# englischen Fassungen liegen in lang_en.py (Schlüssel = deutscher Text,
# auch mit &-Kürzel und %-Platzhaltern genau wie im Code).
#
# Sprache: Einstellung "language" = "auto" (Systemsprache: Deutsch → Deutsch,
# sonst Englisch), "de" oder "en". Sie gilt ab dem nächsten Start — viele
# Texte werden beim Import bzw. Fensteraufbau einmal übersetzt.
#
#   python3 -m murekapp.i18n --check   fehlende englische Texte auflisten

from __future__ import annotations

import os
import subprocess
import sys

LANGS = (("auto", None), ("de", "Deutsch"), ("en", "English"))

_lang = None
_system = None


def system_lang() -> str:
    """'de' oder 'en' nach der Sprache des Betriebssystems."""
    global _system
    if _system:
        return _system
    code = ""
    try:
        if sys.platform == "darwin":
            out = subprocess.run(["/usr/bin/defaults", "read", "-g",
                                  "AppleLanguages"], capture_output=True,
                                 text=True, timeout=3).stdout
            code = out.replace("(", "").replace('"', "").split()[0] \
                if out.strip("()\n ") else ""
        elif sys.platform == "win32":
            import ctypes
            lid = ctypes.windll.kernel32.GetUserDefaultUILanguage()
            code = "de" if lid & 0x3FF == 0x07 else "en"
    except Exception:           # noqa: BLE001
        code = ""
    if not code:
        for var in ("LC_ALL", "LC_MESSAGES", "LANG", "LANGUAGE"):
            if os.environ.get(var):
                code = os.environ[var]
                break
    _system = "de" if code.lower().startswith("de") else "en"
    return _system


def setting() -> str:
    from .settings import Settings
    v = Settings().get("language", "auto")
    return v if v in ("auto", "de", "en") else "auto"


def resolve(value: str) -> str:
    return system_lang() if value == "auto" else value


def lang() -> str:
    """Die Sprache dieses Laufs: 'de' oder 'en' (einmal festgelegt)."""
    global _lang
    if _lang is None:
        try:
            _lang = resolve(setting())
        except Exception:       # noqa: BLE001
            _lang = "de"
    return _lang


def set_lang(code: str):
    """Nur für Tests: Sprache des Laufs festlegen."""
    global _lang
    _lang = code


def _(text: str) -> str:
    if lang() == "de":
        return text
    from .lang_en import EN
    return EN.get(text, text)


def browser_lang() -> str:
    """--lang für Chrome und Accept-Language bei Mureka."""
    return "de-DE" if lang() == "de" else "en-US"


def apply_wx_locale():
    """wx-eigene Texte (Ja/Nein, Abbrechen, Systemmenü) in derselben
    Sprache. Nach wx.App() aufrufen; das Objekt muss am Leben bleiben."""
    import wx
    here = os.path.join(os.path.dirname(wx.__file__), "locale")
    if os.path.isdir(here):
        wx.Locale.AddCatalogLookupPathPrefix(here)
    code = wx.LANGUAGE_GERMAN if lang() == "de" else wx.LANGUAGE_ENGLISH
    try:
        with wx.LogNull():
            return wx.Locale(code)
    except Exception:           # noqa: BLE001
        return None


def apply_macos_bundle_lang(value: str | None = None):
    """Gebaute macOS-App: Systemdialoge (Sichern, Öffnen) in der gewählten
    Sprache — derselbe Schlüssel, den macOS unter Einstellungen > Sprache &
    Region > Apps setzt. "auto" entfernt ihn wieder."""
    if sys.platform != "darwin" or not getattr(sys, "frozen", False):
        return
    value = value or setting()
    dom = "app.murekapp"
    try:
        if value == "auto":
            subprocess.run(["/usr/bin/defaults", "delete", dom,
                            "AppleLanguages"], capture_output=True, timeout=3)
        else:
            subprocess.run(["/usr/bin/defaults", "write", dom,
                            "AppleLanguages", "-array", value],
                           capture_output=True, timeout=3)
    except Exception:           # noqa: BLE001
        pass


# ------------------------------------------------------------------ Prüfung
_PH = r"%[-#0-9.]*[sdif%]"


def check_table() -> list[str]:
    """Englische Fassungen mit anderen %-Platzhaltern als das Deutsche
    (läuft auch im gebauten Paket, im Selbsttest)."""
    import re
    from .lang_en import EN
    ph = re.compile(_PH)
    return [k for k, v in EN.items() if ph.findall(k) != ph.findall(v)]


def check() -> list[str]:
    """Alle _("…")-Texte im Quellcode ohne (passende) englische Fassung —
    die %-Platzhalter müssen in beiden Sprachen dieselben sein."""
    import ast
    import re
    ph = re.compile(_PH)
    from .lang_en import EN
    root = os.path.dirname(os.path.abspath(__file__))
    missing = []
    for d, _dirs, files in os.walk(root):
        for f in sorted(files):
            if not f.endswith(".py") or f == "lang_en.py":
                continue
            path = os.path.join(d, f)
            tree = ast.parse(open(path, encoding="utf-8").read())
            for n in ast.walk(tree):
                if isinstance(n, ast.Call) and getattr(n.func, "id", "") \
                        == "_" and n.args and isinstance(n.args[0],
                                                         ast.Constant):
                    s = n.args[0].value
                    where = "%s:%d" % (os.path.relpath(path, root), n.lineno)
                    if s not in EN:
                        missing.append("%s %r" % (where, s))
                    elif ph.findall(s) != ph.findall(EN[s]):
                        missing.append("%s Platzhalter passen nicht: %r"
                                       % (where, s))
    return missing


if __name__ == "__main__" and "--check" in sys.argv:
    m = check()
    print("\n".join(m) or "Alle Texte übersetzt.")
    sys.exit(1 if m else 0)
