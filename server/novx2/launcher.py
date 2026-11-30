"""Start a game in the emulator and measure how long it was played."""

from __future__ import annotations

import logging
import subprocess
import threading
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable, Iterable, Mapping, Optional

from . import ini, paths, presets

log = logging.getLogger(__name__)


class LaunchError(Exception):
    """A problem the user can fix (shown on screen)."""


@dataclass(frozen=True)
class Session:
    game_id: str
    title: str
    started: float
    pid: int


def build_command(executable: Path, game_path: str, cfg_path: Path, *, fullscreen: bool, fast_boot: bool) -> list[str]:
    # Flags confirmed in PCSX2's pcsx2-qt/QtHost.cpp. -batch closes the emulator when the game ends.
    cmd = [str(executable), "-batch", "-gamecfg", str(cfg_path)]
    cmd.append("-fullscreen" if fullscreen else "-nofullscreen")
    cmd.append("-fastboot" if fast_boot else "-slowboot")
    cmd += ["--", game_path]
    return cmd


def apply_global_settings(settings: Mapping[str, Any], changed: Optional[Iterable[str]] = None) -> str:
    """Write achievements/BIOS/cloud/online/vibration settings into the emulator's PCSX2.ini.

    Only settings listed in `changed` are written (None = all), so choices made inside
    the emulator are left alone. Returns a short status the screen can show.
    """
    updates = presets.global_updates(settings, changed)
    if not updates:
        return "unchanged"
    app = settings.get("emulatorPath")
    if not app:
        return "no-emulator"
    ini_path = paths.emulator_settings_file(Path(app))
    if not ini_path.exists():
        return "open-emulator-once"
    cloud = settings.get("cloudDir")
    if "Folders" in updates and settings.get("cloudSaves") and cloud:
        for sub in ("memcards", "sstates"):
            Path(cloud, sub).mkdir(parents=True, exist_ok=True)
    ini.update_file(ini_path, updates)
    return "ok"


class Launcher:
    def __init__(self, data_dir: Path, on_finished: Callable[[str, float, float], None]):
        self.cfg_dir = data_dir / "gamecfg"
        self.on_finished = on_finished
        self._lock = threading.Lock()
        self._session: Optional[Session] = None
        self._last_error: Optional[str] = None

    @property
    def session(self) -> Optional[Session]:
        return self._session

    def status(self) -> dict[str, Any]:
        s = self._session
        if not s:
            return {"running": False, "lastError": self._last_error}
        return {"running": True, "gameId": s.game_id, "title": s.title, "seconds": int(time.time() - s.started)}

    def launch(
        self,
        game: Mapping[str, Any],
        options: Mapping[str, Any],
        settings: Mapping[str, Any],
        enabled_mods: Iterable[str] = (),
    ) -> Session:
        with self._lock:
            if self._session:
                raise LaunchError(f"{self._session.title} is already running.")
            app = settings.get("emulatorPath")
            if not app or not Path(app).exists():
                raise LaunchError("Emulator not found. Choose it in Settings.")
            executable = paths.resolve_executable(Path(app))
            if not executable:
                raise LaunchError("Could not find the program inside the emulator app.")
            if not Path(game["path"]).exists():
                raise LaunchError("Game file is missing. Try scanning your games again.")

            cfg = presets.game_config(options, settings.get("defaultPreset", presets.DEFAULT_PRESET), enabled_mods)
            cfg_path = self.cfg_dir / f"{game['id']}.ini"
            ini.write_atomic(cfg_path, ini.render(cfg))
            cmd = build_command(
                executable, game["path"], cfg_path,
                fullscreen=bool(settings.get("fullscreen", True)),
                fast_boot=bool(options.get("fastBoot", True)),
            )
            log.info("Launching: %s", cmd)
            try:
                proc = subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            except OSError as err:
                raise LaunchError(f"Could not start the emulator: {err.strerror or err}") from err

            session = Session(game["id"], game["title"], time.time(), proc.pid)
            self._session = session
            self._last_error = None
            threading.Thread(target=self._wait, args=(proc, session), daemon=True).start()
            return session

    def _wait(self, proc: subprocess.Popen, session: Session) -> None:
        code = proc.wait()
        ended = time.time()
        played = ended - session.started
        with self._lock:
            self._session = None
            # Exiting within a few seconds with an error usually means it failed to start.
            if code != 0 and played < 5:
                self._last_error = "The emulator closed right away. Check your BIOS in the emulator."
        self.on_finished(session.game_id, played, ended)
