from pathlib import Path

from novx2 import ini, presets, scanner
from novx2.iso9660 import parse_serial, read_serial
from novx2.store import Store, clean_settings


# ---------- ini ----------
def test_apply_updates_replaces_existing_keys_and_keeps_others():
    text = "[EmuCore]\nEnableCheats = false\nOther = 1\n\n[EmuCore/GS]\nfxaa = false\n"
    out = ini.apply_updates(text, {"EmuCore": {"EnableCheats": True}, "EmuCore/GS": {"fxaa": True}})
    assert "EnableCheats = true" in out
    assert "Other = 1" in out
    assert "fxaa = true" in out
    assert out.count("EnableCheats") == 1


def test_apply_updates_adds_missing_keys_inside_section_and_new_sections():
    text = "[EmuCore]\nOther = 1\n\n[Pad]\nX = 2\n"
    out = ini.apply_updates(text, {"EmuCore": {"EnableFastBoot": True}, "Achievements": {"Enabled": True}})
    lines = out.splitlines()
    assert lines.index("EnableFastBoot = true") < lines.index("[Pad]")
    assert "[Achievements]" in lines and "Enabled = true" in lines


def test_update_file_makes_one_backup(tmp_path):
    path = tmp_path / "PCSX2.ini"
    path.write_text("[EmuCore]\nEnableCheats = false\n")
    ini.update_file(path, {"EmuCore": {"EnableCheats": True}})
    ini.update_file(path, {"EmuCore": {"EnableCheats": False}})
    backup = tmp_path / "PCSX2.ini.novx2-backup"
    assert "EnableCheats = false" in backup.read_text()  # first original kept
    assert "EnableCheats = false" in path.read_text()


# ---------- serials ----------
def test_parse_serial_variants():
    assert parse_serial("BOOT2 = cdrom0:\\SLUS_209.46;1") == "SLUS-20946"
    assert parse_serial("BOOT2=cdrom0:\\SCES_500.00;1") == "SCES-50000"
    assert parse_serial("nothing here") is None


def test_read_serial_from_real_iso(make_iso):
    assert read_serial(make_iso()) == "SLUS-20946"


def test_read_serial_returns_none_for_junk(tmp_path):
    junk = tmp_path / "junk.iso"
    junk.write_bytes(b"\0" * 100_000)
    assert read_serial(junk) is None


# ---------- scanner ----------
def test_clean_title_and_serial_from_name():
    assert scanner.clean_title("Neon_Drift (USA) [SLUS-20946]") == "Neon Drift"
    assert scanner.serial_from_name("Game [SLUS-20946].chd") == "SLUS-20946"
    assert scanner.serial_from_name("Game SLUS_209.46.iso") == "SLUS-20946"


def test_scan_finds_games_and_reads_serials(tmp_path, make_iso):
    games_dir = tmp_path / "games"
    (games_dir / "sub").mkdir(parents=True)
    make_iso("a.iso").rename(games_dir / "Alpha Game.iso")
    (games_dir / "sub" / "Beta (Europe) [SCES-50000].chd").write_bytes(b"x")
    (games_dir / "notes.txt").write_text("not a game")
    (games_dir / ".hidden.iso").write_bytes(b"x")

    games = scanner.scan(str(games_dir))
    assert [g.title for g in games] == ["Alpha Game", "Beta"]
    assert games[0].serial == "SLUS-20946"
    assert games[1].serial == "SCES-50000"
    assert scanner.scan(str(tmp_path / "missing")) == []


def test_scan_skips_bios_files(tmp_path):
    (tmp_path / "SCPH-70004 BIOS.bin").write_bytes(b"\0" * (4 * 1024 * 1024))
    (tmp_path / "rom1.bin").write_bytes(b"\0" * 1024)
    (tmp_path / "Half-Life.bin").write_bytes(b"\0" * 1024)  # small test file, not BIOS-named
    assert [g.title for g in scanner.scan(str(tmp_path))] == ["Half-Life"]


def test_find_bios_by_size(tmp_path):
    (tmp_path / "SCPH-77004.bin").write_bytes(b"\0" * (4 * 1024 * 1024))
    (tmp_path / "small.bin").write_bytes(b"\0" * 10)
    assert scanner.find_bios(str(tmp_path)) == ["SCPH-77004.bin"]


# ---------- presets ----------
def test_game_config_uses_preset_and_mods():
    cfg = presets.game_config({"preset": "best", "widescreen": True, "crt": True, "colourBoost": True}, "sharp")
    gs = cfg["EmuCore/GS"]
    assert gs["upscale_multiplier"] == 3.0
    assert gs["AspectRatio"] == "16:9"
    assert gs["TVShader"] == presets.TV_SHADER_LOTTES_CRT
    assert gs["ShadeBoost"] is True and gs["ShadeBoost_Saturation"] == 65
    assert cfg["EmuCore"]["EnableWideScreenPatches"] is True


def test_hdr_style_look_wins_over_colour_boost():
    gs = presets.game_config({"hdrLook": True, "colourBoost": True}, "sharp")["EmuCore/GS"]
    assert gs["ShadeBoost"] is True
    assert gs["ShadeBoost_Contrast"] == 64 and gs["ShadeBoost_Gamma"] == 46


def test_game_config_falls_back_to_default_preset():
    cfg = presets.game_config({}, "original")
    assert cfg["EmuCore/GS"]["upscale_multiplier"] == 1.0
    assert cfg["EmuCore/GS"]["AspectRatio"] == "Auto 4:3/3:2"
    assert cfg["EmuCore"]["EnableFastBoot"] is True


def test_clean_options_rejects_bad_values():
    cleaned = presets.clean_options({"preset": "ultra", "widescreen": "yes", "cheats": True, "fastForward": 9, "evil": 1})
    assert cleaned == {"cheats": True}
    assert presets.clean_options({"fastForward": 3})["fastForward"] == 3.0


def test_changing_one_option_keeps_the_chosen_look(tmp_path):
    # Regression: saving {"widescreen": True} used to reset the preset to default.
    store = Store(tmp_path)
    store.update_game("g", presets.clean_options({"preset": "best"}))
    store.update_game("g", presets.clean_options({"widescreen": True}))
    assert store.game("g")["preset"] == "best"
    assert presets.clean_options({"preset": None}) == {"preset": None}


def test_global_updates_cloud_online_and_achievements():
    upd = presets.global_updates({"achievements": True, "cloudSaves": True, "cloudDir": "/c", "onlinePlay": True, "biosDir": "/b"})
    assert upd["Achievements"]["Enabled"] is True
    assert upd["Folders"] == {"Bios": "/b", "MemoryCards": "/c/memcards", "Savestates": "/c/sstates"}
    assert upd["DEV9/Eth"]["EthEnable"] is True and upd["DEV9/Eth"]["DNS1"] == presets.PS_REWIRED_DNS
    assert presets.global_updates({})["DEV9/Eth"] == {"EthEnable": False}


def test_global_updates_only_touch_changed_settings():
    # Regression: saving one setting used to rewrite achievements, online play and vibration too.
    settings = {"achievements": True, "onlinePlay": True, "vibration": "strong", "biosDir": "/b"}
    assert presets.global_updates(settings, {"vibration"}) == {
        "Pad1": {"LargeMotorScale": 1.5, "SmallMotorScale": 1.25},
        "Pad2": {"LargeMotorScale": 1.5, "SmallMotorScale": 1.25},
    }
    assert presets.global_updates(settings, {"emulatorPath", "gamesDir"}) == {}
    assert presets.global_updates({"cloudSaves": False}, {"cloudSaves"})["Folders"] == {"MemoryCards": "memcards", "Savestates": "sstates"}


def test_vibration_levels_write_both_motors_within_pcsx2_limits():
    strong = presets.global_updates({"vibration": "strong"})
    assert strong["Pad1"] == {"LargeMotorScale": 1.5, "SmallMotorScale": 1.25}
    assert strong["Pad2"] == strong["Pad1"]
    assert presets.global_updates({})["Pad1"] == {"LargeMotorScale": 1.0, "SmallMotorScale": 1.0}
    assert presets.global_updates({"vibration": "off"})["Pad1"]["LargeMotorScale"] == 0.0
    for level in presets.VIBRATION_LEVELS.values():
        assert 0.0 <= level["small"] <= level["large"] <= 2.0  # PCSX2 range; big motor never weaker
    assert clean_settings({"vibration": "strong", "menuVibration": False}) == {"vibration": "strong", "menuVibration": False}
    assert clean_settings({"vibration": "ultra"}) == {}
    assert clean_settings({"confirmButton": "right"}) == {"confirmButton": "right"}
    assert clean_settings({"confirmButton": "left"}) == {}


# ---------- store ----------
def test_clean_settings_validation():
    cleaned = clean_settings({
        "achievements": "true", "cloudSaves": True, "defaultPreset": "nope",
        "onlineDns": "999.1.1.1", "coverUrl": "http://x/{serial}", "gamesDir": " /g ",
    })
    assert cleaned == {"cloudSaves": True, "gamesDir": "/g"}


def test_store_persists_settings_and_play_time(tmp_path):
    store = Store(tmp_path)
    store.update_settings({"gamesDir": "/games", "achievements": True})
    store.add_play_time("abc", 90.6, 1000.0)
    store.add_play_time("abc", 30, 2000.0)

    again = Store(tmp_path)
    assert again.settings["gamesDir"] == "/games"
    assert again.game("abc")["playSeconds"] == 120
    assert again.game("abc")["lastPlayed"] == 2000.0
    assert again.game("new")["preset"] is None


def test_store_survives_corrupt_file(tmp_path):
    (tmp_path / "novx2.json").write_text("{not json")
    assert Store(tmp_path).settings["setupDone"] is False


def test_paths_resolve_app_bundle(tmp_path):
    from novx2 import paths

    macos = tmp_path / "ARMSX2.app" / "Contents" / "MacOS"
    macos.mkdir(parents=True)
    exe = macos / "ARMSX2"
    exe.write_text("#!/bin/sh\n")
    exe.chmod(0o755)
    assert paths.resolve_executable(tmp_path / "ARMSX2.app") == exe
    assert paths.emulator_kind(tmp_path / "ARMSX2.app") == "armsx2"
    assert paths.resolve_executable(tmp_path / "Missing.app") is None
    (tmp_path / "portable.txt").write_text("")
    assert paths.emulator_settings_file(tmp_path / "ARMSX2.app") == tmp_path / "inis" / "PCSX2.ini"
    assert isinstance(Path(paths.novx2_data_dir()), Path)
