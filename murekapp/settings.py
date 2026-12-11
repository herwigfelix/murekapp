# settings.py — murekapps Einstellungen (~/.murekapp/settings.json).

from __future__ import annotations

import json
from pathlib import Path

BASE = Path.home() / ".murekapp"
FILE = BASE / "settings.json"

DEFAULTS = {
    "download_dir": str(Path.home() / "Music" / "murekapp"),
    "model": "",              # leer = Murekas Standardmodell
    "confirm_credits": False,  # vor jedem kostenpflichtigen Auftrag fragen
    "language": "auto",        # "auto" (Systemsprache), "de" oder "en"
}


class Settings(dict):
    def __init__(self):
        super().__init__(DEFAULTS)
        try:
            self.update(json.loads(FILE.read_text(encoding="utf-8")))
        except (OSError, ValueError):
            pass

    def save(self):
        BASE.mkdir(parents=True, exist_ok=True)
        FILE.write_text(json.dumps(self, indent=1, ensure_ascii=False),
                        encoding="utf-8")


def cache_dir() -> Path:
    d = BASE / "cache"
    d.mkdir(parents=True, exist_ok=True)
    return d
