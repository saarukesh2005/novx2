"""One-click emulator install from the official GitHub releases.

Mac:     newest ARMSX2 macOS arm64 build (ARMSX2/ARMSX2)  -> ~/Applications/ARMSX2.app
Windows: newest PCSX2 Windows installer (PCSX2/pcsx2)     -> runs the official installer

Every download must match the SHA-256 fingerprint GitHub publishes for it.
"""

from __future__ import annotations

import hashlib
import json
import logging
import re
import shutil
import subprocess
import tarfile
import tempfile
import threading
import urllib.request
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable, Optional

from . import paths

log = logging.getLogger(__name__)

API = "https://api.github.com"
ALLOWED_DOWNLOAD_PREFIX = "https://github.com/"
USER_AGENT = "NOVX2-launcher"
MAX_BYTES = 400 * 1024 * 1024
CHUNK = 256 * 1024
TIMEOUT_S = 30

SOURCES: dict[str, dict[str, Any]] = {
    "mac": {"name": "ARMSX2", "repo": "ARMSX2/ARMSX2", "pattern": r"macOS-arm64\.tar\.xz$"},
    "windows": {"name": "PCSX2", "repo": "PCSX2/pcsx2", "pattern": r"windows-x64-installer\.exe$"},
}


class InstallError(Exception):
    """A problem shown to the user."""


@dataclass(frozen=True)
class Asset:
    name: str
    url: str
    size: int
    sha256: str


def _get_json(url: str) -> Any:
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT, "Accept": "application/vnd.github+json"})
    with urllib.request.urlopen(req, timeout=TIMEOUT_S) as resp:
        return json.loads(resp.read())


def pick_asset(releases: list[dict[str, Any]], pattern: str) -> Optional[Asset]:
    """Newest release asset whose name matches `pattern` and that has a SHA-256 digest."""
    regex = re.compile(pattern)
    for release in releases:
        if release.get("draft"):
            continue
        for a in release.get("assets", []):
            digest = a.get("digest") or ""
            url = a.get("browser_download_url") or ""
            if regex.search(a.get("name", "")) and digest.startswith("sha256:") and url.startswith(ALLOWED_DOWNLOAD_PREFIX):
                return Asset(a["name"], url, int(a.get("size", 0)), digest.split(":", 1)[1].lower())
    return None


def download(asset: Asset, dest: Path, on_progress: Callable[[float], None]) -> Path:
    if asset.size > MAX_BYTES:
        raise InstallError("The download is unexpectedly large, so NOVX2 stopped.")
    digest = hashlib.sha256()
    done = 0
    req = urllib.request.Request(asset.url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=TIMEOUT_S) as resp, dest.open("wb") as out:
        while chunk := resp.read(CHUNK):
            done += len(chunk)
            if done > MAX_BYTES:
                raise InstallError("The download is unexpectedly large, so NOVX2 stopped.")
            digest.update(chunk)
            out.write(chunk)
            if asset.size:
                on_progress(min(1.0, done / asset.size))
    if digest.hexdigest() != asset.sha256:
        dest.unlink(missing_ok=True)
        raise InstallError("The download didn't match its official fingerprint, so NOVX2 deleted it.")
    return dest


def extract_app(archive: Path, work: Path) -> Path:
    """Unpack a .tar.xz safely and return the .app inside it."""
    with tarfile.open(archive, "r:xz") as tar:
        tar.extractall(work, filter="data")  # blocks absolute paths, '..' and odd file types
    apps = sorted(p for p in work.iterdir() if p.suffix == ".app" and p.is_dir())
    if not apps:
        raise InstallError("The download didn't contain an app.")
    return apps[0]


def initialise_emulator(app_path: Path) -> None:
    """Let the emulator create its settings file (so NOVX2 can manage it right away)."""
    exe = paths.resolve_executable(app_path)
    if not exe:
        return
    try:
        subprocess.run([str(exe), "-testconfig"], timeout=60, capture_output=True)
    except (OSError, subprocess.TimeoutExpired) as err:
        log.warning("Emulator first-run setup did not finish: %s", err)


class Installer:
    def __init__(self, data_dir: Path, on_installed: Callable[[Path], None]):
        self.work_root = data_dir / "downloads"
        self.on_installed = on_installed
        self._lock = threading.Lock()
        self._state: dict[str, Any] = {"state": "idle", "percent": 0, "message": ""}

    def status(self) -> dict[str, Any]:
        with self._lock:
            return dict(self._state)

    def _set(self, **changes: Any) -> None:
        with self._lock:
            self._state = {**self._state, **changes}

    def start(self) -> dict[str, Any]:
        plat = paths.platform_name()
        if plat not in SOURCES:
            raise InstallError("Automatic install isn't available on this computer.")
        with self._lock:
            if self._state["state"] in ("checking", "downloading", "installing"):
                return dict(self._state)
            self._state = {"state": "checking", "percent": 0, "message": f"Finding the latest {SOURCES[plat]['name']}…"}
        threading.Thread(target=self._run, args=(plat,), daemon=True).start()
        return self.status()

    def _run(self, plat: str) -> None:
        source = SOURCES[plat]
        try:
            releases = _get_json(f"{API}/repos/{source['repo']}/releases?per_page=30")
            asset = pick_asset(releases if isinstance(releases, list) else [], source["pattern"])
            if not asset:
                raise InstallError(f"Couldn't find an official {source['name']} download right now.")
            self.work_root.mkdir(parents=True, exist_ok=True)
            with tempfile.TemporaryDirectory(dir=self.work_root) as tmp:
                work = Path(tmp)
                self._set(state="downloading", message=f"Downloading {source['name']}…")
                file = download(asset, work / asset.name, lambda f: self._set(percent=int(f * 100)))
                self._set(state="installing", percent=100, message=f"Installing {source['name']}…")
                installed = self._install_mac(file, work) if plat == "mac" else self._install_windows(file)
            if installed:
                initialise_emulator(installed)
                self.on_installed(installed)
                self._set(state="done", message=f"{source['name']} is installed.")
            else:
                self._set(state="done", message=f"Finish the {source['name']} installer, then press Check again.")
        except InstallError as err:
            self._set(state="error", message=str(err))
        except Exception as err:  # noqa: BLE001 - network/disk problems: show a friendly message
            log.exception("Emulator install failed")
            self._set(state="error", message=f"Install failed ({type(err).__name__}). Check your internet and try again.")

    def _install_mac(self, archive: Path, work: Path) -> Path:
        target = paths.home() / "Applications" / "ARMSX2.app"
        if target.exists():
            return target  # already installed; keep the user's copy
        unpacked = work / "unpacked"
        unpacked.mkdir()
        app = extract_app(archive, unpacked)
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.move(str(app), str(target))
        return target

    def _install_windows(self, installer: Path) -> Optional[Path]:
        # Run the official PCSX2 installer and wait for the person to finish it.
        kept = self.work_root / installer.name
        shutil.copy2(installer, kept)
        try:
            subprocess.run([str(kept)], timeout=30 * 60)
        finally:
            kept.unlink(missing_ok=True)
        return paths.detect_emulator()
