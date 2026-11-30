"""NOVX2's saved settings, per-game options and play time (one JSON file)."""

from __future__ import annotations

import json
import logging
import threading
from pathlib import Path
from typing import Any, Mapping

from . import presets
from .ini import write_atomic

log = logging.getLogger(__name__)

COVER_URL_DEFAULT = "https://raw.githubusercontent.com/xlenore/ps2-covers/main/covers/default/{serial}.jpg"

DEFAULT_SETTINGS: dict[str, Any] = {
    "setupDone": False,
    "emulatorPath": "",
    "biosDir": "",
    "gamesDir": "",
    "defaultPreset": presets.DEFAULT_PRESET,
    "achievements": False,
    "cloudSaves": False,
    "cloudDir": "",
    "onlinePlay": False,
    "onlineDns": presets.PS_REWIRED_DNS,
    "coversEnabled": True,
    "coverUrl": COVER_URL_DEFAULT,
    "fullscreen": True,
    "vibration": presets.DEFAULT_VIBRATION,
    "menuVibration": True,
    "confirmButton": "bottom",
}
CONFIRM_BUTTONS = {"bottom", "right"}

BOOL_KEYS = {"setupDone", "achievements", "cloudSaves", "onlinePlay", "coversEnabled", "fullscreen", "menuVibration"}
PATH_KEYS = {"emulatorPath", "biosDir", "gamesDir", "cloudDir"}
MAX_TEXT = 1024


def clean_settings(raw: Mapping[str, Any]) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for key, value in raw.items():
        if key in BOOL_KEYS and isinstance(value, bool):
            out[key] = value
        elif key in PATH_KEYS and isinstance(value, str) and len(value) <= MAX_TEXT:
            out[key] = value.strip()
        elif key == "defaultPreset" and value in presets.PRESETS:
            out[key] = value
        elif key == "vibration" and value in presets.VIBRATION_LEVELS:
            out[key] = value
        elif key == "confirmButton" and value in CONFIRM_BUTTONS:
            out[key] = value
        elif key == "onlineDns" and isinstance(value, str) and _looks_like_ipv4(value):
            out[key] = value.strip()
        elif key == "coverUrl" and isinstance(value, str) and value.startswith("https://") and "{serial}" in value:
            out[key] = value.strip()[:MAX_TEXT]
    return out


def _looks_like_ipv4(value: str) -> bool:
    parts = value.strip().split(".")
    return len(parts) == 4 and all(p.isdigit() and 0 <= int(p) <= 255 for p in parts)


class Store:
    def __init__(self, data_dir: Path):
        self.path = data_dir / "novx2.json"
        self._lock = threading.Lock()
        self._data = self._load()

    def _load(self) -> dict[str, Any]:
        base = {"settings": dict(DEFAULT_SETTINGS), "games": {}}
        if not self.path.exists():
            return base
        try:
            saved = json.loads(self.path.read_text(encoding="utf-8"))
        except (OSError, ValueError) as err:
            log.warning("Could not read %s (%s); starting fresh", self.path, err)
            return base
        settings = {**base["settings"], **clean_settings(saved.get("settings", {}))}
        games = saved.get("games") if isinstance(saved.get("games"), dict) else {}
        return {"settings": settings, "games": games}

    def _save(self) -> None:
        write_atomic(self.path, json.dumps(self._data, indent=2))

    @property
    def settings(self) -> dict[str, Any]:
        with self._lock:
            return dict(self._data["settings"])

    def update_settings(self, changes: Mapping[str, Any]) -> dict[str, Any]:
        cleaned = clean_settings(changes)
        with self._lock:
            self._data = {**self._data, "settings": {**self._data["settings"], **cleaned}}
            self._save()
            return dict(self._data["settings"])

    def game(self, game_id: str) -> dict[str, Any]:
        with self._lock:
            saved = self._data["games"].get(game_id, {})
        return {**presets.default_options(), "playSeconds": 0, "lastPlayed": None, **saved}

    def update_game(self, game_id: str, changes: Mapping[str, Any]) -> dict[str, Any]:
        with self._lock:
            current = self._data["games"].get(game_id, {})
            games = {**self._data["games"], game_id: {**current, **changes}}
            self._data = {**self._data, "games": games}
            self._save()
        return self.game(game_id)

    def add_play_time(self, game_id: str, seconds: float, finished_at: float) -> None:
        current = self.game(game_id)
        self.update_game(game_id, {
            "playSeconds": int(current.get("playSeconds", 0) + max(0, seconds)),
            "lastPlayed": finished_at,
        })
