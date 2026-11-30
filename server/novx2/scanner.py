"""Find games in the games folder and work out their names and serials."""

from __future__ import annotations

import hashlib
import os
import re
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Optional

from .iso9660 import read_boot_info

GAME_EXTENSIONS = {".iso", ".bin", ".chd", ".cso", ".zso", ".gz"}
SERIAL_IN_NAME = re.compile(r"\b([A-Z]{4})[_-]?(\d{3})\.?(\d{2})\b")
MAX_DEPTH = 3
MAX_GAMES = 2000

# A small palette so games without covers still look nice and different.
PALETTE = (
    ("#ff3d7f", "#3a0ca3"), ("#4cc9f0", "#0b3d91"), ("#f77f00", "#5a1e02"),
    ("#90e0ef", "#2d6a4f"), ("#e63946", "#1d3557"), ("#b5179e", "#240046"),
    ("#ffd60a", "#c1121f"), ("#06d6a0", "#073b4c"), ("#ff9e00", "#3c096c"),
)


@dataclass(frozen=True)
class Game:
    id: str
    title: str
    path: str
    serial: Optional[str]
    crc: Optional[str]
    format: str
    sizeMb: int
    colors: tuple[str, str]

    def to_dict(self) -> dict:
        return asdict(self)


def game_id(path: Path) -> str:
    return hashlib.sha1(str(path).encode("utf-8")).hexdigest()[:12]


def clean_title(stem: str) -> str:
    title = re.sub(r"[\(\[].*?[\)\]]", "", stem)  # drop (USA), [SLUS-12345] etc.
    title = re.sub(r"[_.]+", " ", title)
    title = re.sub(r"\s{2,}", " ", title).strip(" -")
    return title or stem


def serial_from_name(name: str) -> Optional[str]:
    match = SERIAL_IN_NAME.search(name.upper())
    return f"{match.group(1)}-{match.group(2)}{match.group(3)}" if match else None


def _walk(root: Path):
    root_depth = len(root.parts)
    for dirpath, dirnames, filenames in os.walk(root):
        depth = len(Path(dirpath).parts) - root_depth
        dirnames[:] = [d for d in dirnames if not d.startswith(".")] if depth < MAX_DEPTH else []
        for name in filenames:
            if not name.startswith(".") and Path(name).suffix.lower() in GAME_EXTENSIONS:
                yield Path(dirpath) / name


def scan(folder: str) -> list[Game]:
    root = Path(folder).expanduser()
    if not folder or not root.is_dir():
        return []
    games: list[Game] = []
    for path in _walk(root):
        if len(games) >= MAX_GAMES:
            break
        if looks_like_bios(path):
            continue  # BIOS dumps are .bin files too, but they aren't games
        suffix = path.suffix.lower()
        serial, crc = read_boot_info(path) if suffix in {".iso", ".bin"} else (None, None)
        serial = serial or serial_from_name(path.name)
        gid = game_id(path)
        try:
            size_mb = path.stat().st_size // (1024 * 1024)
        except OSError:
            continue
        games.append(Game(
            id=gid,
            title=clean_title(path.stem),
            path=str(path),
            serial=serial,
            crc=crc,
            format=suffix.lstrip("."),
            sizeMb=size_mb,
            colors=PALETTE[int(gid, 16) % len(PALETTE)],
        ))
    return sorted(games, key=lambda g: g.title.lower())


BIOS_SIZES = {4 * 1024 * 1024, 8 * 1024 * 1024}
BIOS_NAME_RE = re.compile(r"(^|[^a-z])(bios|rom[0-2]|scph[-_ ]?\d{4,5})", re.IGNORECASE)
GAME_MIN_BYTES = 16 * 1024 * 1024  # real PS2 game images are far bigger than a BIOS


def looks_like_bios(path: Path) -> bool:
    """True for BIOS-style files (4/8 MB .bin, or small files named like a BIOS)."""
    if path.suffix.lower() != ".bin":
        return False
    try:
        size = path.stat().st_size
    except OSError:
        return False
    return size in BIOS_SIZES or (size < GAME_MIN_BYTES and bool(BIOS_NAME_RE.search(path.stem)))


def find_bios(folder: str) -> list[str]:
    """PS2 BIOS dumps are 4 MB (or 8 MB for some models). Returns matching file names."""
    root = Path(folder).expanduser()
    if not folder or not root.is_dir():
        return []
    found = []
    for path in root.iterdir():
        try:
            if path.is_file() and path.stat().st_size in BIOS_SIZES and path.suffix.lower() in {".bin", ".rom0", ""}:
                found.append(path.name)
        except OSError:
            continue
    return sorted(found)
