"""Tiny INI editor that keeps everything it doesn't touch exactly as it was.

PCSX2 writes lines as `Key = Value` under `[Section/Sub]` headers.
"""

from __future__ import annotations

import os
import shutil
from pathlib import Path
from typing import Mapping

Updates = Mapping[str, Mapping[str, object]]


def format_value(value: object) -> str:
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, float):
        return f"{value:g}" if value != int(value) else f"{value:.1f}"
    return str(value)


def _key_of(line: str) -> str | None:
    stripped = line.strip()
    if not stripped or stripped.startswith((";", "#", "[")) or "=" not in stripped:
        return None
    return stripped.split("=", 1)[0].strip()


def _entry_lines(key: str, value: object) -> list[str]:
    """A list value becomes one `key = item` line per item (PCSX2 reads these as a string list)."""
    if isinstance(value, (list, tuple)):
        return [f"{key} = {format_value(item)}" for item in value]
    return [f"{key} = {format_value(value)}"]


def apply_updates(text: str, updates: Updates) -> str:
    """Return new INI text with `updates` applied. Unknown sections/keys are appended."""
    lines = text.splitlines()
    pending = {section: dict(values) for section, values in updates.items()}
    replaced: dict[str, set[str]] = {}  # keys already written (drop later duplicates of list keys)
    out: list[str] = []
    current: str | None = None

    def flush_section(section: str | None) -> None:
        if section is None or section not in pending:
            return
        for key, value in pending.pop(section).items():
            out.extend(_entry_lines(key, value))

    for line in lines:
        stripped = line.strip()
        if stripped.startswith("[") and stripped.endswith("]"):
            # Trim trailing blank lines so new keys sit inside the section.
            trailing = []
            while out and not out[-1].strip():
                trailing.append(out.pop())
            flush_section(current)
            out.extend(trailing)
            current = stripped[1:-1]
            out.append(line)
            continue
        key = _key_of(line)
        if current in pending and key is not None and key in pending[current]:
            out.extend(_entry_lines(key, pending[current].pop(key)))
            replaced.setdefault(current, set()).add(key)
            continue
        if current in replaced and key in replaced[current]:
            continue  # extra old lines of a key we just rewrote
        out.append(line)
    flush_section(current)

    for section, values in pending.items():
        if out and out[-1].strip():
            out.append("")
        out.append(f"[{section}]")
        for k, v in values.items():
            out.extend(_entry_lines(k, v))

    return "\n".join(out) + "\n"


def render(updates: Updates) -> str:
    return apply_updates("", updates)


def write_atomic(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".novx2-tmp")
    tmp.write_text(text, encoding="utf-8")
    os.replace(tmp, path)


def update_file(path: Path, updates: Updates) -> Path | None:
    """Apply updates to an existing INI, keeping a one-time backup. Returns the backup path."""
    if not path.exists():
        raise FileNotFoundError(path)
    backup = path.with_name(path.name + ".novx2-backup")
    if not backup.exists():
        shutil.copy2(path, backup)
    original = path.read_text(encoding="utf-8", errors="replace")
    write_atomic(path, apply_updates(original, updates))
    return backup
