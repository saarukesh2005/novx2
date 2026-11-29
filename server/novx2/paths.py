"""Where things live on Mac and Windows.

Emulator data folder rules come from PCSX2's EmuFolders::SetDataDirectory:
- portable.ini / portable.txt next to the app  -> data folder is next to the app
- Windows                                      -> Documents/PCSX2
- macOS                                        -> ~/Library/Application Support/PCSX2
Settings always live in <data folder>/inis/PCSX2.ini.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path
from typing import Optional

EMULATOR_NAMES = ("armsx2", "pcsx2")


def platform_name() -> str:
    if sys.platform == "darwin":
        return "mac"
    if os.name == "nt":
        return "windows"
    return "linux"


def home() -> Path:
    return Path(os.path.expanduser("~"))


def novx2_data_dir() -> Path:
    """NOVX2's own data folder (settings, cover cache, per-game configs)."""
    override = os.environ.get("NOVX2_DATA_DIR")
    if override:
        return Path(override)
    plat = platform_name()
    if plat == "mac":
        return home() / "Library" / "Application Support" / "NOVX2"
    if plat == "windows":
        appdata = os.environ.get("APPDATA")
        return Path(appdata) / "NOVX2" if appdata else home() / "NOVX2"
    return home() / ".config" / "NOVX2"


def emulator_candidates() -> list[Path]:
    """Common install locations, best choice first (ARMSX2 is native on Apple Silicon)."""
    plat = platform_name()
    if plat == "mac":
        roots = [Path("/Applications"), home() / "Applications"]
        names = ["ARMSX2.app", "PCSX2.app", "PCSX2-v2.app"]
        return [root / name for name in names for root in roots]
    if plat == "windows":
        program_files = Path(os.environ.get("ProgramFiles", r"C:\Program Files"))
        local = Path(os.environ.get("LOCALAPPDATA", str(home() / "AppData" / "Local")))
        return [
            program_files / "PCSX2" / "pcsx2-qt.exe",
            local / "Programs" / "PCSX2" / "pcsx2-qt.exe",
            program_files / "ARMSX2" / "armsx2.exe",
        ]
    return [Path("/usr/bin/pcsx2-qt"), Path("/usr/local/bin/pcsx2-qt")]


def resolve_executable(path: Path) -> Optional[Path]:
    """Turn an app path (a macOS .app bundle or an .exe) into the program to run."""
    if path.suffix.lower() == ".app" and path.is_dir():
        macos_dir = path / "Contents" / "MacOS"
        if not macos_dir.is_dir():
            return None
        programs = sorted(p for p in macos_dir.iterdir() if p.is_file() and os.access(p, os.X_OK))
        preferred = [p for p in programs if any(n in p.name.lower() for n in EMULATOR_NAMES)]
        chosen = (preferred or programs or [None])[0]
        return chosen
    if path.is_file():
        return path
    return None


def detect_emulator() -> Optional[Path]:
    for candidate in emulator_candidates():
        if candidate.exists() and resolve_executable(candidate):
            return candidate
    return None


def emulator_kind(app_path: Optional[Path]) -> str:
    if not app_path:
        return "none"
    name = app_path.name.lower()
    return "armsx2" if "armsx2" in name else "pcsx2"


def _app_root(app_path: Path) -> Path:
    # On macOS PCSX2 treats the folder containing the .app as its AppRoot.
    return app_path.parent


def emulator_data_dir(app_path: Path) -> Path:
    root = _app_root(app_path)
    if (root / "portable.ini").exists() or (root / "portable.txt").exists():
        portable_txt = root / "portable.txt"
        custom = portable_txt.read_text(encoding="utf-8", errors="ignore").strip() if portable_txt.exists() else ""
        return (root / custom) if custom else root

    plat = platform_name()
    folder = "ARMSX2" if emulator_kind(app_path) == "armsx2" else "PCSX2"
    if plat == "mac":
        base = home() / "Library" / "Application Support"
        # Prefer a folder that already exists; ARMSX2 builds may still use "PCSX2".
        for name in (folder, "PCSX2"):
            if (base / name).exists():
                return base / name
        return base / folder
    if plat == "windows":
        return home() / "Documents" / "PCSX2"
    return home() / ".config" / "PCSX2"


def emulator_settings_file(app_path: Path) -> Path:
    return emulator_data_dir(app_path) / "inis" / "PCSX2.ini"
