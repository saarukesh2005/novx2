"""The NOVX2 helper: a small local web server for the home screen.

It only listens on this computer (127.0.0.1) and only answers requests
from its own page.
"""

from __future__ import annotations

import json
import logging
import threading
from concurrent.futures import ThreadPoolExecutor
from functools import partial
from http import HTTPStatus
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any, Optional
from urllib.parse import urlparse

from . import __version__, paths, pickers, presets, scanner
from .covers import Covers, is_valid_serial
from .installer import InstallError, Installer
from .launcher import LaunchError, Launcher, apply_global_settings
from .mods import ModLibrary
from .store import Store

log = logging.getLogger(__name__)

MAX_BODY = 64 * 1024
ALLOWED_HOSTS = {"127.0.0.1", "localhost"}


class NovApp:
    def __init__(self, data_dir: Path):
        data_dir.mkdir(parents=True, exist_ok=True)
        self.store = Store(data_dir)
        self.covers = Covers(data_dir / "covers")
        self.launcher = Launcher(data_dir, self.store.add_play_time)
        self.installer = Installer(data_dir, self._emulator_installed)
        self.mods = ModLibrary(data_dir)
        self._games: list[scanner.Game] = []
        self._games_lock = threading.Lock()
        self._cover_pool = ThreadPoolExecutor(max_workers=4)
        self._autodetect_emulator()
        self.rescan()

    # ---------- setup ----------
    def _autodetect_emulator(self) -> None:
        if not self.store.settings.get("emulatorPath"):
            found = paths.detect_emulator()
            if found:
                self.store.update_settings({"emulatorPath": str(found)})

    def rescan(self) -> int:
        games = scanner.scan(self.store.settings.get("gamesDir", ""))
        with self._games_lock:
            self._games = games
        self._prefetch_covers(games)
        return len(games)

    def _prefetch_covers(self, games: list[scanner.Game]) -> None:
        settings = self.store.settings
        if not settings.get("coversEnabled"):
            return
        for game in games:
            if game.serial and not self.covers.cached(game.serial):
                self._cover_pool.submit(self.covers.fetch, game.serial, settings["coverUrl"])

    def find_game(self, game_id: str) -> Optional[scanner.Game]:
        with self._games_lock:
            return next((g for g in self._games if g.id == game_id), None)

    # ---------- views ----------
    def state(self) -> dict[str, Any]:
        settings = self.store.settings
        app_path = settings.get("emulatorPath")
        app = Path(app_path) if app_path else None
        with self._games_lock:
            games = list(self._games)
        return {
            "version": __version__,
            "platform": paths.platform_name(),
            "settings": settings,
            "emulator": {
                "path": app_path,
                "found": bool(app and app.exists()),
                "kind": paths.emulator_kind(app),
                "settingsFileFound": bool(app and paths.emulator_settings_file(app).exists()),
            },
            "bios": scanner.find_bios(settings.get("biosDir", "")),
            "options": presets.describe(),
            "games": [self._game_view(g, settings) for g in games],
            "status": self.launcher.status(),
        }

    def _game_view(self, game: scanner.Game, settings: dict[str, Any]) -> dict[str, Any]:
        saved = self.store.game(game.id)
        has_cover = bool(settings.get("coversEnabled") and game.serial and self.covers.cached(game.serial))
        return {
            **game.to_dict(),
            "cover": f"/covers/{game.serial}.jpg" if has_cover else None,
            "options": {k: saved[k] for k in presets.default_options()},
            "playSeconds": saved.get("playSeconds", 0),
            "lastPlayed": saved.get("lastPlayed"),
        }

    # ---------- actions ----------
    def save_settings(self, changes: dict[str, Any]) -> dict[str, Any]:
        before = self.store.settings
        after = self.store.update_settings(changes)
        if after.get("gamesDir") != before.get("gamesDir") or after.get("coversEnabled") != before.get("coversEnabled"):
            self.rescan()
        # Only write the emulator settings that actually changed in NOVX2.
        changed = {key for key in after if after.get(key) != before.get(key)}
        try:
            emulator_status = apply_global_settings(after, changed)
        except OSError as err:
            log.warning("Could not update emulator settings: %s", err)
            emulator_status = "write-failed"
        return {"settings": after, "emulatorSettings": emulator_status}

    def save_game_options(self, game_id: str, raw: dict[str, Any]) -> dict[str, Any]:
        if not self.find_game(game_id):
            raise KeyError(game_id)
        saved = self.store.update_game(game_id, presets.clean_options(raw))
        return {k: saved[k] for k in presets.default_options()}

    def _emulator_installed(self, app_path: Path) -> None:
        self.save_settings({"emulatorPath": str(app_path)})

    # ---------- mods & cheats ----------
    def game_mods(self, game_id: str) -> dict[str, Any]:
        game = self.find_game(game_id)
        if not game:
            raise KeyError(game_id)
        if not game.serial or not game.crc:
            return {"serial": game.serial, "crc": game.crc, "groups": [],
                    "note": "NOVX2 can only read the exact version of .iso and .bin games."}
        selected = set(self.store.game(game_id).get("mods") or [])
        groups = self.mods.groups_for(game.serial, game.crc)
        return {
            "serial": game.serial,
            "crc": game.crc,
            "groups": [g.to_view(g.name in selected) for g in groups],
            "note": "" if groups else "No mods or cheats found for this exact version yet.",
        }

    def _write_mods_for_emulator(self, game: scanner.Game, settings: dict[str, Any]) -> list[str]:
        selected = self.store.game(game.id).get("mods") or []
        app_path = settings.get("emulatorPath")
        if not app_path or not game.serial or not game.crc:
            return []
        cheats_dir = paths.emulator_data_dir(Path(app_path)) / "cheats"
        try:
            return self.mods.write_for_emulator(cheats_dir, game.serial, game.crc, selected)
        except OSError as err:
            log.warning("Could not write mods & cheats for %s: %s", game.title, err)
            return []

    def launch(self, game_id: str) -> dict[str, Any]:
        game = self.find_game(game_id)
        if not game:
            raise KeyError(game_id)
        # Per-game settings go in via -gamecfg; the emulator's main settings are left alone.
        settings = self.store.settings
        enabled = self._write_mods_for_emulator(game, settings)
        self.launcher.launch(game.to_dict(), self.store.game(game_id), settings, enabled)
        return self.launcher.status()


class Handler(SimpleHTTPRequestHandler):
    server_version = "NOVX2"

    def __init__(self, *args: Any, app: NovApp, **kwargs: Any):
        self.app = app
        super().__init__(*args, **kwargs)

    def log_message(self, fmt: str, *args: Any) -> None:
        log.debug("%s - %s", self.address_string(), fmt % args)

    # ---------- safety checks ----------
    def _host_ok(self) -> bool:
        host = (self.headers.get("Host") or "").rsplit(":", 1)[0].strip("[]")
        return host in ALLOWED_HOSTS

    def _origin_ok(self) -> bool:
        origin = self.headers.get("Origin")
        if not origin:
            return True
        return (urlparse(origin).hostname or "") in ALLOWED_HOSTS

    def _send_json(self, payload: Any, status: HTTPStatus = HTTPStatus.OK) -> None:
        body = json.dumps(payload).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def _error(self, message: str, status: HTTPStatus) -> None:
        self._send_json({"ok": False, "error": message}, status)

    def _read_json(self) -> Optional[dict[str, Any]]:
        if "application/json" not in (self.headers.get("Content-Type") or ""):
            return None
        length = int(self.headers.get("Content-Length") or 0)
        if length > MAX_BODY:
            return None
        try:
            data = json.loads(self.rfile.read(length) or b"{}")
        except ValueError:
            return None
        return data if isinstance(data, dict) else None

    def end_headers(self) -> None:
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("X-Frame-Options", "DENY")
        self.send_header("Referrer-Policy", "no-referrer")
        if getattr(self, "_is_static", False):
            # Always re-check screen files so an updated NOVX2 never shows an old, cached screen.
            self.send_header("Cache-Control", "no-cache")
        super().end_headers()

    # ---------- GET ----------
    def do_GET(self) -> None:
        if not self._host_ok():
            return self._error("Forbidden", HTTPStatus.FORBIDDEN)
        route = urlparse(self.path).path
        if route == "/api/state":
            return self._send_json({"ok": True, **self.app.state()})
        parts = route.rstrip("/").split("/")
        if len(parts) == 5 and parts[1:3] == ["api", "games"] and parts[4] == "mods":
            try:
                return self._send_json({"ok": True, **self.app.game_mods(parts[3])})
            except KeyError:
                return self._error("Game not found. Try scanning again.", HTTPStatus.NOT_FOUND)
        if route == "/api/install-status":
            return self._send_json({"ok": True, **self.app.installer.status()})
        if route == "/api/status":
            return self._send_json({"ok": True, **self.app.launcher.status()})
        if route.startswith("/covers/"):
            return self._serve_cover(route[len("/covers/"):])
        if route in ("/", "/index.html"):
            log.info("Home screen loaded")
        self._is_static = True
        return super().do_GET()

    def _serve_cover(self, name: str) -> None:
        serial = name.removesuffix(".jpg")
        path = self.app.covers.cached(serial) if is_valid_serial(serial) else None
        if not path:
            return self._error("No cover", HTTPStatus.NOT_FOUND)
        body = path.read_bytes()
        self.send_response(HTTPStatus.OK)
        self.send_header("Content-Type", "image/jpeg")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "max-age=86400")
        self.end_headers()
        self.wfile.write(body)

    # ---------- POST ----------
    def do_POST(self) -> None:
        if not self._host_ok() or not self._origin_ok():
            return self._error("Forbidden", HTTPStatus.FORBIDDEN)
        body = self._read_json()
        if body is None:
            return self._error("Expected a small JSON body", HTTPStatus.BAD_REQUEST)
        route = urlparse(self.path).path.rstrip("/")
        parts = route.split("/")
        try:
            if route == "/api/settings":
                return self._send_json({"ok": True, **self.app.save_settings(body)})
            if route == "/api/scan":
                return self._send_json({"ok": True, "count": self.app.rescan()})
            if route == "/api/install-emulator":
                return self._send_json({"ok": True, **self.app.installer.start()})
            if route == "/api/pick":
                picked = pickers.pick(str(body.get("kind", "")))
                return self._send_json({"ok": True, "path": picked})
            if len(parts) == 5 and parts[1:3] == ["api", "games"] and parts[4] == "options":
                return self._send_json({"ok": True, "options": self.app.save_game_options(parts[3], body)})
            if len(parts) == 5 and parts[1:3] == ["api", "games"] and parts[4] == "launch":
                return self._send_json({"ok": True, "status": self.app.launch(parts[3])})
        except KeyError:
            return self._error("Game not found. Try scanning again.", HTTPStatus.NOT_FOUND)
        except InstallError as err:
            return self._error(str(err), HTTPStatus.CONFLICT)
        except LaunchError as err:
            return self._error(str(err), HTTPStatus.CONFLICT)
        except Exception:  # noqa: BLE001 - never leak details to the page
            log.exception("Request failed: %s", route)
            return self._error("Something went wrong. See the NOVX2 window for details.", HTTPStatus.INTERNAL_SERVER_ERROR)
        return self._error("Not found", HTTPStatus.NOT_FOUND)


def make_server(app: NovApp, ui_dir: Path, port: int) -> ThreadingHTTPServer:
    handler = partial(Handler, app=app, directory=str(ui_dir))
    return ThreadingHTTPServer(("127.0.0.1", port), handler)
