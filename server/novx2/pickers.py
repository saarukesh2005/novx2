"""Open the system's own "choose a folder / choose an app" window."""

from __future__ import annotations

import subprocess
from typing import Optional

from .paths import platform_name

PICK_TIMEOUT_S = 300

PROMPTS = {
    "bios": "Choose the folder with your PS2 BIOS file",
    "games": "Choose your games folder",
    "cloud": "Choose a cloud folder for your saves (iCloud Drive or Google Drive)",
    "emulator": "Choose the emulator app (ARMSX2 or PCSX2)",
}


def _run(cmd: list[str]) -> Optional[str]:
    try:
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=PICK_TIMEOUT_S)
    except (OSError, subprocess.TimeoutExpired):
        return None
    if result.returncode != 0:
        return None  # user pressed Cancel
    value = result.stdout.strip()
    return value or None


def _mac(kind: str) -> Optional[str]:
    prompt = PROMPTS.get(kind, "Choose a folder").replace('"', "")
    if kind == "emulator":
        script = f'POSIX path of (choose file with prompt "{prompt}" of type {{"app"}} default location "/Applications")'
    else:
        script = f'POSIX path of (choose folder with prompt "{prompt}")'
    picked = _run(["osascript", "-e", script])
    return picked.rstrip("/") if picked else None


def _windows(kind: str) -> Optional[str]:
    if kind == "emulator":
        ps = (
            "Add-Type -AssemblyName System.Windows.Forms;"
            "$d=New-Object System.Windows.Forms.OpenFileDialog;"
            "$d.Filter='Programs (*.exe)|*.exe';"
            "if($d.ShowDialog() -eq 'OK'){$d.FileName}"
        )
    else:
        ps = (
            "Add-Type -AssemblyName System.Windows.Forms;"
            "$d=New-Object System.Windows.Forms.FolderBrowserDialog;"
            "if($d.ShowDialog() -eq 'OK'){$d.SelectedPath}"
        )
    return _run(["powershell", "-NoProfile", "-STA", "-Command", ps])


def pick(kind: str) -> Optional[str]:
    if kind not in PROMPTS:
        return None
    plat = platform_name()
    if plat == "mac":
        return _mac(kind)
    if plat == "windows":
        return _windows(kind)
    return None
