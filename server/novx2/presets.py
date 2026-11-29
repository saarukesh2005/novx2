"""Look presets and mods, turned into real PCSX2 setting names.

Setting names were checked against PCSX2's source (pcsx2/Pcsx2Config.cpp):
[EmuCore] EnableWideScreenPatches, EnableNoInterlacingPatches, EnableCheats, EnableFastBoot
[EmuCore/GS] upscale_multiplier, AspectRatio, fxaa, TVShader, ShadeBoost*, LoadTextureReplacements
[Framerate] TurboScalar
[Achievements] Enabled      [Folders] MemoryCards, Savestates, Bios
[DEV9/Eth] EthEnable, EthApi, ModeDNS1, DNS1
"""

from __future__ import annotations

from typing import Any, Mapping

PRESETS: dict[str, dict[str, Any]] = {
    "original": {"label": "Original", "upscale": 1},
    "sharp": {"label": "Sharp", "upscale": 2},
    "best": {"label": "Best", "upscale": 3},
    "battery": {"label": "Battery saver", "upscale": 1},
}
DEFAULT_PRESET = "sharp"

TV_SHADER_LOTTES_CRT = 5  # index in PCSX2's TV shader list
FAST_FORWARD_SPEEDS = (1.5, 2.0, 3.0, 4.0)

# key -> (label, help text, default)
MODS: dict[str, tuple[str, str, Any]] = {
    "widescreen": ("Widescreen", "Fills your whole TV (16:9) using built-in patches.", False),
    "noInterlace": ("Sharper picture", "Removes the shaky interlace effect in many games.", False),
    "smoothEdges": ("Smooth edges", "Softens jaggy lines (FXAA).", False),
    "crt": ("Retro TV look", "Old CRT TV style picture.", False),
    "colourBoost": ("Colour boost", "Brighter, richer colours.", False),
    "texturePacks": ("HD texture packs", "Uses texture packs you put in the textures folder.", False),
    "cheats": ("Cheats", "Uses cheat files (.pnach) you put in the cheats folder.", False),
    "fastBoot": ("Fast boot", "Skips the console start-up screen.", True),
    "fastForward": ("Fast-forward speed", "How fast the fast-forward key runs.", 2.0),
}


def default_options() -> dict[str, Any]:
    return {"preset": None, **{key: spec[2] for key, spec in MODS.items()}}


def clean_options(raw: Mapping[str, Any]) -> dict[str, Any]:
    """Validate options coming from the screen. Unknown keys are dropped."""
    out: dict[str, Any] = {}
    if "preset" in raw and (raw["preset"] is None or raw["preset"] in PRESETS):
        out["preset"] = raw["preset"]
    for key, (_, _, default) in MODS.items():
        if key not in raw:
            continue
        value = raw[key]
        if isinstance(default, bool):
            if isinstance(value, bool):
                out[key] = value
        elif key == "fastForward":
            if isinstance(value, (int, float)) and float(value) in FAST_FORWARD_SPEEDS:
                out[key] = float(value)
    return out


def game_config(options: Mapping[str, Any], default_preset: str) -> dict[str, dict[str, Any]]:
    """Per-game settings file contents, passed to the emulator with -gamecfg."""
    merged = {**default_options(), **options}
    preset_key = merged.get("preset") or default_preset
    preset = PRESETS.get(preset_key, PRESETS[DEFAULT_PRESET])
    colour = bool(merged["colourBoost"])

    gs: dict[str, Any] = {
        "upscale_multiplier": float(preset["upscale"]),
        "AspectRatio": "16:9" if merged["widescreen"] else "Auto 4:3/3:2",
        "fxaa": bool(merged["smoothEdges"]),
        "TVShader": TV_SHADER_LOTTES_CRT if merged["crt"] else 0,
        "ShadeBoost": colour,
        "LoadTextureReplacements": bool(merged["texturePacks"]),
    }
    if colour:
        gs.update({"ShadeBoost_Brightness": 50, "ShadeBoost_Contrast": 55, "ShadeBoost_Saturation": 65})

    return {
        "EmuCore": {
            "EnableWideScreenPatches": bool(merged["widescreen"]),
            "EnableNoInterlacingPatches": bool(merged["noInterlace"]),
            "EnableCheats": bool(merged["cheats"]),
            "EnableFastBoot": bool(merged["fastBoot"]),
        },
        "EmuCore/GS": gs,
        "Framerate": {"TurboScalar": float(merged["fastForward"])},
    }


PS_REWIRED_DNS = "67.222.156.250"  # fan-run online servers (not affiliated with Sony)


def global_updates(settings: Mapping[str, Any]) -> dict[str, dict[str, Any]]:
    """Changes to the emulator's main PCSX2.ini (things that are not per-game)."""
    updates: dict[str, dict[str, Any]] = {
        "Achievements": {"Enabled": bool(settings.get("achievements"))},
    }
    folders: dict[str, Any] = {}
    if settings.get("biosDir"):
        folders["Bios"] = settings["biosDir"]
    cloud = settings.get("cloudDir")
    if settings.get("cloudSaves") and cloud:
        folders["MemoryCards"] = f"{cloud}/memcards"
        folders["Savestates"] = f"{cloud}/sstates"
    if folders:
        updates["Folders"] = folders
    if settings.get("onlinePlay"):
        updates["DEV9/Eth"] = {
            "EthEnable": True,
            "EthApi": "Sockets",
            "ModeDNS1": "Manual",
            "DNS1": settings.get("onlineDns") or PS_REWIRED_DNS,
        }
    else:
        updates["DEV9/Eth"] = {"EthEnable": False}
    return updates


def describe() -> dict[str, Any]:
    """What the screen needs to draw the options panel."""
    return {
        "presets": [{"key": k, "label": v["label"]} for k, v in PRESETS.items()],
        "mods": [
            {"key": k, "label": label, "help": help_text, "default": default,
             "choices": list(FAST_FORWARD_SPEEDS) if k == "fastForward" else None}
            for k, (label, help_text, default) in MODS.items()
        ],
    }
