"""Mods & cheats: find .pnach groups for a game (by serial + CRC) and apply the chosen ones.

Where they come from (downloaded on demand, cached for a week, never bundled with NOVX2):
- Official PCSX2 patches (widescreen, 60 FPS, fixes):  github.com/PCSX2/pcsx2_patches
- Community cheats (money, health, ...):                see COMMUNITY_SOURCES below
- Your own files: drop any .pnach into the "my-mods" folder in NOVX2's data folder.

How they're applied: NOVX2 writes only the groups you picked into the emulator's cheats
folder as "<serial>_<crc>_novx2.pnach", and the per-game settings file turns cheats on and
enables those group names ([Cheats] Enable = <name>). Pick nothing and the file is removed.
"""

from __future__ import annotations

import logging
import re
import time
import urllib.error
import urllib.request
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any, Iterable, Optional

log = logging.getLogger(__name__)

SERIAL_RE = re.compile(r"^[A-Z]{4}-\d{5}$")
CRC_RE = re.compile(r"^[0-9A-F]{8}$")
PATCH_LINE_RE = re.compile(
    r"^patch=[01],(EE|IOP),[0-9A-Fa-f]{8},(byte|short|word|extended|double|beshort|beword|bedouble),[0-9A-Fa-f]{1,16}\s*(//.*)?$"
)
MAX_FILE_BYTES = 512 * 1024
MAX_NAME = 120
MAX_SELECTED = 60
CACHE_DAYS = 7
TIMEOUT_S = 10
USER_AGENT = "NOVX2-launcher"
NOVX2_SUFFIX = "_novx2.pnach"

SOURCES: tuple[dict[str, str], ...] = (
    {
        "key": "official",
        "label": "Official PCSX2 patch",
        "kind": "mod",
        "url": "https://raw.githubusercontent.com/PCSX2/pcsx2_patches/main/patches/{serial}_{crc}.pnach",
    },
    # Community cheat collections. Unofficial and untested: shown as such on screen.
    {
        "key": "community",
        "label": "Community cheat (untested)",
        "kind": "cheat",
        "url": "https://raw.githubusercontent.com/SogiKingu/oasis-play/main/payload/Emulators/PCSX2/cheats/{serial}_{crc}.pnach",
    },
)


@dataclass(frozen=True)
class ModGroup:
    name: str  # exact group name, used to enable it
    label: str  # short name for the screen
    description: str
    author: str
    source: str  # source key
    sourceLabel: str
    kind: str  # "mod" or "cheat"
    lines: tuple[str, ...]

    def to_view(self, enabled: bool) -> dict[str, Any]:
        view = asdict(self)
        view.pop("lines")
        return {**view, "enabled": enabled, "codeCount": len(self.lines)}


def is_valid_name(name: str) -> bool:
    return 0 < len(name) <= MAX_NAME and not any(ch in name for ch in "[]\r\n")


def short_label(name: str) -> str:
    # Some files add a translation after " / " - keep the first part for the screen.
    return name.split(" / ")[0].strip() or name


def parse_pnach(text: str, source: dict[str, str]) -> list[ModGroup]:
    """Labelled groups with at least one valid code line. Unlabelled codes are ignored."""
    groups: list[ModGroup] = []
    name: Optional[str] = None
    meta: dict[str, str] = {}
    lines: list[str] = []

    def flush() -> None:
        if name and lines and is_valid_name(name):
            groups.append(ModGroup(
                name=name, label=short_label(name), description=meta.get("description", "")[:300],
                author=meta.get("author", "")[:120], source=source["key"], sourceLabel=source["label"],
                kind=source["kind"], lines=tuple(lines),
            ))

    for raw in text.splitlines():
        line = raw.strip()
        if not line or line.startswith("//"):
            continue
        if line.startswith("[") and line.endswith("]"):
            flush()
            name, meta, lines = line[1:-1].strip(), {}, []
            continue
        if name is None:
            continue
        key, _, value = line.partition("=")
        key = key.strip().lower()
        if key in ("author", "description", "comment"):
            meta[key if key != "comment" else "description"] = value.strip()
        elif key == "patch" and PATCH_LINE_RE.match(line.replace(" ", "")):
            lines.append(line)
    flush()
    return groups


def clean_selection(raw: Any) -> list[str]:
    if not isinstance(raw, list):
        return []
    out: list[str] = []
    for item in raw[:MAX_SELECTED]:
        if isinstance(item, str) and is_valid_name(item.strip()) and item.strip() not in out:
            out.append(item.strip())
    return out


def render_pnach(serial: str, crc: str, groups: Iterable[ModGroup]) -> str:
    out = [f"gametitle={serial} {crc} (written by NOVX2 - edit your choices in NOVX2)", ""]
    for g in groups:
        out.append(f"[{g.name}]")
        if g.author:
            out.append(f"author={g.author}")
        if g.description:
            out.append(f"description={g.description}")
        out.extend(g.lines)
        out.append("")
    return "\n".join(out)


class ModLibrary:
    def __init__(self, data_dir: Path):
        self.cache_dir = data_dir / "modlib"
        self.user_dir = data_dir / "my-mods"
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        self.user_dir.mkdir(parents=True, exist_ok=True)

    def _download(self, url: str) -> Optional[str]:
        req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
        try:
            with urllib.request.urlopen(req, timeout=TIMEOUT_S) as resp:
                body = resp.read(MAX_FILE_BYTES + 1)
        except urllib.error.HTTPError as err:
            if err.code == 404:
                return ""  # nothing for this game: remember that
            raise
        if len(body) > MAX_FILE_BYTES:
            raise ValueError("cheat file too large")
        return body.decode("utf-8", "replace")

    def _source_text(self, source: dict[str, str], serial: str, crc: str) -> str:
        cached = self.cache_dir / f"{serial}_{crc}.{source['key']}.pnach"
        fresh = cached.exists() and time.time() - cached.stat().st_mtime < CACHE_DAYS * 86400
        if not fresh:
            try:
                text = self._download(source["url"].format(serial=serial, crc=crc))
                if text is not None:
                    cached.write_text(text, encoding="utf-8")
            except (urllib.error.URLError, OSError, ValueError) as err:
                log.info("Mods source %s unavailable for %s_%s: %s", source["key"], serial, crc, err)
        return cached.read_text(encoding="utf-8", errors="replace") if cached.exists() else ""

    def _user_groups(self, serial: str, crc: str) -> list[ModGroup]:
        source = {"key": "mine", "label": "Your file", "kind": "cheat"}
        groups: list[ModGroup] = []
        for path in sorted(self.user_dir.glob("*.pnach")):
            name = path.name.upper()
            if name.startswith(f"{serial}_{crc}") or name.startswith(crc) or name.startswith(f"{serial}_00000000"):
                groups.extend(parse_pnach(path.read_text(encoding="utf-8", errors="replace"), source))
        return groups

    def groups_for(self, serial: Optional[str], crc: Optional[str]) -> list[ModGroup]:
        if not serial or not crc or not SERIAL_RE.match(serial) or not CRC_RE.match(crc):
            return []
        found: list[ModGroup] = []
        for source in SOURCES:
            found.extend(parse_pnach(self._source_text(source, serial, crc), source))
        found.extend(self._user_groups(serial, crc))
        seen: set[str] = set()
        unique = []
        for g in found:  # first source wins when two use the same name
            if g.name not in seen:
                seen.add(g.name)
                unique.append(g)
        return unique

    def write_for_emulator(self, cheats_dir: Path, serial: str, crc: str, selected: list[str]) -> list[str]:
        """Write the chosen groups for the emulator. Returns the group names actually written."""
        target = cheats_dir / f"{serial}_{crc}{NOVX2_SUFFIX}"
        chosen = [g for g in self.groups_for(serial, crc) if g.name in set(selected)]
        if not chosen:
            target.unlink(missing_ok=True)
            return []
        cheats_dir.mkdir(parents=True, exist_ok=True)
        target.write_text(render_pnach(serial, crc, chosen), encoding="utf-8")
        return [g.name for g in chosen]
