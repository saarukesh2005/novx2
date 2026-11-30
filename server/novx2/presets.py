"""Look presets and mods, turned into real PCSX2 setting names.

Setting names were checked against PCSX2's source (pcsx2/Pcsx2Config.cpp):
[EmuCore] EnableWideScreenPatches, EnableNoInterlacingPatches, EnableCheats, EnableFastBoot
[EmuCore/GS] upscale_multiplier, AspectRatio, fxaa, TVShader, ShadeBoost*, LoadTextureReplacements
[Framerate] TurboScalar
[Achievements] Enabled      [Folders] MemoryCards, Savestates, Bios
[DEV9/Eth] EthEnable, EthApi, ModeDNS1, DNS1
"""

from __future__ import annotations

from typing import Any, Iterable, Mapping, Optional

from .mods import clean_selection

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
    "hdrLook": ("HDR-style colours", "Punchier highlights, deeper shadows, richer colour. (Real HDR output isn't supported by the emulator.)", False),
    "texturePacks": ("HD texture packs", "Uses texture packs you put in the textures folder.", False),
    "cheats": ("Cheats", "Uses cheat files (.pnach) you put in the cheats folder.", False),
    "fastBoot": ("Fast boot", "Skips the console start-up screen.", True),
    "fastForward": ("Fast-forward speed", "How fast the fast-forward key runs.", 2.0),
}


def default_options() -> dict[str, Any]:
    # "mods" = names of the mods & cheats picked on the Mods & Cheats screen.
    return {"preset": None, **{key: spec[2] for key, spec in MODS.items()}, "mods": []}


def clean_options(raw: Mapping[str, Any]) -> dict[str, Any]:
    """Validate options coming from the screen. Unknown keys are dropped."""
    out: dict[str, Any] = {}
    if "preset" in raw and (raw["preset"] is None or raw["preset"] in PRESETS):
        out["preset"] = raw["preset"]
    if "mods" in raw:
        out["mods"] = clean_selection(raw["mods"])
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


def game_config(
    options: Mapping[str, Any], default_preset: str, enabled_mods: Iterable[str] = ()
) -> dict[str, dict[str, Any]]:
    """Per-game settings file contents, passed to the emulator with -gamecfg.

    `enabled_mods` are .pnach group names NOVX2 wrote to the emulator's cheats folder;
    they are switched on with [Cheats] Enable = <name> (one line each).
    """
    merged = {**default_options(), **options}
    preset_key = merged.get("preset") or default_preset
    preset = PRESETS.get(preset_key, PRESETS[DEFAULT_PRESET])
    hdr_look = bool(merged["hdrLook"])
    colour = bool(merged["colourBoost"]) or hdr_look

    gs: dict[str, Any] = {
        "upscale_multiplier": float(preset["upscale"]),
        "AspectRatio": "16:9" if merged["widescreen"] else "Auto 4:3/3:2",
        "fxaa": bool(merged["smoothEdges"]),
        "TVShader": TV_SHADER_LOTTES_CRT if merged["crt"] else 0,
        "ShadeBoost": colour,
        "LoadTextureReplacements": bool(merged["texturePacks"]),
    }
    if hdr_look:  # wins over plain colour boost
        gs.update({"ShadeBoost_Brightness": 52, "ShadeBoost_Contrast": 64, "ShadeBoost_Saturation": 72, "ShadeBoost_Gamma": 46})
    elif colour:
        gs.update({"ShadeBoost_Brightness": 50, "ShadeBoost_Contrast": 55, "ShadeBoost_Saturation": 65})

    mods = list(enabled_mods)
    config: dict[str, dict[str, Any]] = {
        "EmuCore": {
            "EnableWideScreenPatches": bool(merged["widescreen"]),
            "EnableNoInterlacingPatches": bool(merged["noInterlace"]),
            "EnableCheats": bool(merged["cheats"]) or bool(mods),
            "EnableFastBoot": bool(merged["fastBoot"]),
        },
        "EmuCore/GS": gs,
        "Framerate": {"TurboScalar": float(merged["fastForward"])},
    }
    if mods:
        config["Cheats"] = {"Enable": mods}
    return config


PS_REWIRED_DNS = "67.222.156.250"  # fan-run online servers (not affiliated with Sony)

# Controller vibration. PCSX2 allows 0.0-2.0 for each motor ([Pad1] LargeMotorScale / SmallMotorScale).
# The large motor gives the deep "thump"; the small motor the fast buzz. Stronger levels boost the
# large motor more than the small one so rumble feels punchy rather than buzzy.
VIBRATION_LEVELS: dict[str, dict[str, Any]] = {
    "off": {"label": "Off", "large": 0.0, "small": 0.0},
    "soft": {"label": "Soft", "large": 0.7, "small": 0.6},
    "normal": {"label": "Normal", "large": 1.0, "small": 1.0},
    "strong": {"label": "Strong", "large": 1.5, "small": 1.25},
    "max": {"label": "Max", "large": 2.0, "small": 1.6},
}
DEFAULT_VIBRATION = "normal"
VIBRATION_PADS = ("Pad1", "Pad2")


# Which NOVX2 settings touch the emulator's main PCSX2.ini.
GLOBAL_SETTING_KEYS = frozenset({"achievements", "biosDir", "cloudSaves", "cloudDir", "onlinePlay", "onlineDns", "vibration"})


def global_updates(settings: Mapping[str, Any], changed: Optional[Iterable[str]] = None) -> dict[str, dict[str, Any]]:
    """Changes to the emulator's main PCSX2.ini (things that are not per-game).

    Only the parts belonging to `changed` setting keys are returned, so NOVX2 never
    overwrites choices the person made inside the emulator itself. `changed=None`
    means "everything" (used by tests and a full re-apply).
    """
    want = set(GLOBAL_SETTING_KEYS if changed is None else changed) & GLOBAL_SETTING_KEYS
    updates: dict[str, dict[str, Any]] = {}

    if "achievements" in want:
        updates["Achievements"] = {"Enabled": bool(settings.get("achievements"))}

    folders: dict[str, Any] = {}
    if "biosDir" in want and settings.get("biosDir"):
        folders["Bios"] = settings["biosDir"]
    if want & {"cloudSaves", "cloudDir"}:
        cloud = settings.get("cloudDir")
        if settings.get("cloudSaves") and cloud:
            folders.update({"MemoryCards": f"{cloud}/memcards", "Savestates": f"{cloud}/sstates"})
        elif "cloudSaves" in want:
            folders.update({"MemoryCards": "memcards", "Savestates": "sstates"})  # PCSX2 defaults
    if folders:
        updates["Folders"] = folders

    if want & {"onlinePlay", "onlineDns"}:
        if settings.get("onlinePlay"):
            updates["DEV9/Eth"] = {
                "EthEnable": True,
                "EthApi": "Sockets",
                "ModeDNS1": "Manual",
                "DNS1": settings.get("onlineDns") or PS_REWIRED_DNS,
            }
        elif "onlinePlay" in want:
            updates["DEV9/Eth"] = {"EthEnable": False}

    if "vibration" in want:
        level = VIBRATION_LEVELS.get(settings.get("vibration") or DEFAULT_VIBRATION, VIBRATION_LEVELS[DEFAULT_VIBRATION])
        for pad in VIBRATION_PADS:
            updates[pad] = {"LargeMotorScale": float(level["large"]), "SmallMotorScale": float(level["small"])}
    return updates


def describe() -> dict[str, Any]:
    """What the screen needs to draw the options panel."""
    return {
        "presets": [{"key": k, "label": v["label"]} for k, v in PRESETS.items()],
        "vibration": [{"key": k, "label": v["label"], "large": v["large"], "small": v["small"]}
                      for k, v in VIBRATION_LEVELS.items()],
        "mods": [
            {"key": k, "label": label, "help": help_text, "default": default,
             "choices": list(FAST_FORWARD_SPEEDS) if k == "fastForward" else None}
            for k, (label, help_text, default) in MODS.items()
        ],
    }
