import struct

from novx2 import ini, mods, presets
from novx2.iso9660 import elf_crc, read_boot_info
from novx2.mods import ModLibrary, clean_selection, parse_pnach

OFFICIAL = mods.SOURCES[0]

SAMPLE = """gametitle=Some Game [SLUS-20946] [2C6BE434]
// a comment
patch=1,EE,00100000,extended,00000001

[Max Money / translated]
author=someone
description=Lots of money
patch=1,EE,107096B4,extended,0000FFFF
patch=1,EE,107096B8,extended,0000FFFF

[Broken]
patch=1,EE,NOTHEX,extended,1
not a patch line

[60 FPS]
comment=Smoother
patch=1,EE,D066804C,extended,00000002 // conditional
"""


def test_parse_pnach_keeps_labelled_valid_groups_only():
    groups = parse_pnach(SAMPLE, OFFICIAL)
    assert [g.name for g in groups] == ["Max Money / translated", "60 FPS"]
    money, fps = groups
    assert money.label == "Max Money" and money.author == "someone" and len(money.lines) == 2
    assert fps.description == "Smoother" and fps.kind == "mod" and fps.source == "official"


def test_clean_selection():
    assert clean_selection(["60 FPS", "60 FPS", "bad]name", 5, " Max Money "]) == ["60 FPS", "Max Money"]
    assert clean_selection("60 FPS") == []


def test_elf_crc_is_xor_of_little_endian_words():
    data = struct.pack("<3I", 0x11111111, 0x22222222, 0x0F0F0F0F) + b"\x01"  # trailing byte ignored
    assert elf_crc(data) == 0x11111111 ^ 0x22222222 ^ 0x0F0F0F0F


def test_read_boot_info_reads_serial_and_crc(make_iso):
    elf = struct.pack("<2I", 0x2C6BE434, 0)  # XOR of the words = 2C6BE434
    iso = make_iso(extra={"SLUS_209.46": elf})
    assert read_boot_info(iso) == ("SLUS-20946", "2C6BE434")


def test_library_downloads_caches_and_writes_only_chosen(tmp_path, monkeypatch):
    calls = []

    def fake_download(self, url):
        calls.append(url)
        return SAMPLE if "pcsx2_patches" in url else ""

    monkeypatch.setattr(ModLibrary, "_download", fake_download)
    lib = ModLibrary(tmp_path / "data")
    (lib.user_dir / "SLUS-20946_2C6BE434_mine.pnach").write_text("[My Cheat]\npatch=1,EE,00200000,word,00000001\n")

    names = [g.name for g in lib.groups_for("SLUS-20946", "2C6BE434")]
    assert names == ["Max Money / translated", "60 FPS", "My Cheat"]
    lib.groups_for("SLUS-20946", "2C6BE434")
    assert len(calls) == len(mods.SOURCES)  # second call used the cache
    assert lib.groups_for("bad", "2C6BE434") == []

    cheats = tmp_path / "emu" / "cheats"
    written = lib.write_for_emulator(cheats, "SLUS-20946", "2C6BE434", ["60 FPS", "My Cheat", "Not real"])
    assert written == ["60 FPS", "My Cheat"]
    text = (cheats / "SLUS-20946_2C6BE434_novx2.pnach").read_text()
    assert "[60 FPS]" in text and "[My Cheat]" in text and "Max Money" not in text

    assert lib.write_for_emulator(cheats, "SLUS-20946", "2C6BE434", []) == []
    assert not (cheats / "SLUS-20946_2C6BE434_novx2.pnach").exists()


def test_game_config_enables_chosen_mods_as_string_list():
    cfg = presets.game_config({}, "sharp", ["60 FPS", "Max Money / translated"])
    assert cfg["EmuCore"]["EnableCheats"] is True
    text = ini.render(cfg)
    assert "Enable = 60 FPS\nEnable = Max Money / translated" in text
    assert "Cheats" not in presets.game_config({}, "sharp")


def test_ini_list_replaces_all_old_lines():
    old = "[Cheats]\nEnable = A\nEnable = B\nOther = 1\n"
    out = ini.apply_updates(old, {"Cheats": {"Enable": ["C"]}})
    assert out.count("Enable") == 1 and "Enable = C" in out and "Other = 1" in out


def test_options_keep_mods_selection():
    assert presets.clean_options({"mods": ["60 FPS", "x]"]}) == {"mods": ["60 FPS"]}
    assert presets.default_options()["mods"] == []
