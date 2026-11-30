import json
import threading
import time
import urllib.error
import urllib.request

import pytest

from novx2 import launcher as launcher_mod
from novx2.app import NovApp, make_server
from novx2.launcher import LaunchError, Launcher, build_command


def fake_emulator(tmp_path, seconds: float = 0.3, code: int = 0):
    """A tiny script that pretends to be the emulator and records its arguments."""
    args_file = tmp_path / "args.json"
    script = tmp_path / "FakeSX2"
    script.write_text(
        "#!/usr/bin/env python3\n"
        "import json, sys, time\n"
        f"json.dump(sys.argv[1:], open({str(args_file)!r}, 'w'))\n"
        f"time.sleep({seconds}); sys.exit({code})\n"
    )
    script.chmod(0o755)
    return script, args_file


def wait_until(check, timeout=5.0):
    end = time.time() + timeout
    while time.time() < end:
        if check():
            return True
        time.sleep(0.05)
    return False


def test_build_command_flags(tmp_path):
    cmd = build_command(tmp_path / "pcsx2", "/g/a.iso", tmp_path / "a.ini", fullscreen=True, fast_boot=False)
    assert cmd[1:] == ["-batch", "-gamecfg", str(tmp_path / "a.ini"), "-fullscreen", "-slowboot", "--", "/g/a.iso"]


def test_launch_writes_gamecfg_and_records_play_time(tmp_path):
    exe, args_file = fake_emulator(tmp_path)
    game_file = tmp_path / "a.iso"
    game_file.write_bytes(b"x")
    finished = []
    lnch = Launcher(tmp_path / "data", lambda gid, secs, end: finished.append((gid, secs)))
    game = {"id": "g1", "title": "Alpha", "path": str(game_file)}
    settings = {"emulatorPath": str(exe), "defaultPreset": "best", "fullscreen": False}

    lnch.launch(game, {"widescreen": True, "fastBoot": True}, settings)
    assert lnch.status()["running"] is True
    with pytest.raises(LaunchError):
        lnch.launch(game, {}, settings)

    assert wait_until(lambda: finished)
    assert finished[0][0] == "g1" and finished[0][1] > 0.2
    args = json.loads(args_file.read_text())
    assert args[-2:] == ["--", str(game_file)] and "-nofullscreen" in args and "-fastboot" in args
    cfg = (tmp_path / "data" / "gamecfg" / "g1.ini").read_text()
    assert "upscale_multiplier = 3.0" in cfg and "AspectRatio = 16:9" in cfg
    assert lnch.status()["running"] is False


def test_launch_reports_quick_crash(tmp_path):
    exe, _ = fake_emulator(tmp_path, seconds=0, code=1)
    game_file = tmp_path / "a.iso"
    game_file.write_bytes(b"x")
    done = threading.Event()
    lnch = Launcher(tmp_path / "data", lambda *a: done.set())
    lnch.launch({"id": "g", "title": "A", "path": str(game_file)}, {}, {"emulatorPath": str(exe)})
    assert done.wait(5)
    assert "closed right away" in lnch.status()["lastError"]


def test_launch_errors_are_friendly(tmp_path):
    lnch = Launcher(tmp_path, lambda *a: None)
    with pytest.raises(LaunchError, match="Emulator not found"):
        lnch.launch({"id": "g", "title": "A", "path": "/nope"}, {}, {"emulatorPath": ""})


def test_apply_global_settings_needs_existing_ini(tmp_path, monkeypatch):
    ini_path = tmp_path / "inis" / "PCSX2.ini"
    monkeypatch.setattr(launcher_mod.paths, "emulator_settings_file", lambda app: ini_path)
    settings = {"emulatorPath": "/x.app", "achievements": True}
    assert launcher_mod.apply_global_settings(settings) == "open-emulator-once"
    ini_path.parent.mkdir()
    ini_path.write_text("[Achievements]\nEnabled = false\n")
    assert launcher_mod.apply_global_settings(settings) == "ok"
    assert "Enabled = true" in ini_path.read_text()


# ---------- HTTP ----------
@pytest.fixture
def server(tmp_path, monkeypatch, make_iso):
    monkeypatch.setattr("novx2.paths.detect_emulator", lambda: None)
    games = tmp_path / "games"
    games.mkdir()
    make_iso("x.iso").rename(games / "Alpha.iso")
    app = NovApp(tmp_path / "data")
    app.store.update_settings({"gamesDir": str(games), "coversEnabled": False})
    app.rescan()
    ui = tmp_path / "ui"
    ui.mkdir()
    (ui / "index.html").write_text("<h1>hi</h1>")
    srv = make_server(app, ui, 0)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{srv.server_address[1]}", app
    srv.shutdown()
    srv.server_close()


def request(url, data=None, headers=None):
    body = json.dumps(data).encode() if data is not None else None
    hdrs = {"Content-Type": "application/json", **(headers or {})}
    req = urllib.request.Request(url, data=body, headers=hdrs, method="POST" if body is not None else "GET")
    try:
        with urllib.request.urlopen(req, timeout=5) as resp:
            return resp.status, json.loads(resp.read() or b"null")
    except urllib.error.HTTPError as err:
        return err.code, json.loads(err.read() or b"null")


def test_state_lists_games(server):
    base, _ = server
    status, body = request(f"{base}/api/state")
    assert status == 200
    assert body["games"][0]["title"] == "Alpha"
    assert body["games"][0]["serial"] == "SLUS-20946"
    assert any(m["key"] == "widescreen" for m in body["options"]["mods"])


def test_static_page_served(server):
    base, _ = server
    with urllib.request.urlopen(f"{base}/index.html", timeout=5) as resp:
        assert b"hi" in resp.read()
        assert resp.headers["Cache-Control"] == "no-cache"  # updated screens are never served stale


def test_save_options_and_settings(server):
    base, app = server
    gid = app.state()["games"][0]["id"]
    status, body = request(f"{base}/api/games/{gid}/options", {"preset": "best", "crt": True, "bad": 1})
    assert status == 200 and body["options"]["preset"] == "best" and body["options"]["crt"] is True
    status, body = request(f"{base}/api/settings", {"achievements": True, "setupDone": True})
    assert status == 200 and body["settings"]["achievements"] is True
    assert body["emulatorSettings"] == "no-emulator"


def test_rejects_wrong_host_origin_and_non_json(server):
    base, _ = server
    assert request(f"{base}/api/state", headers={"Host": "evil.com"})[0] == 403
    assert request(f"{base}/api/settings", {"a": 1}, {"Origin": "https://evil.com"})[0] == 403
    req = urllib.request.Request(f"{base}/api/settings", data=b"a=1", method="POST",
                                 headers={"Content-Type": "application/x-www-form-urlencoded"})
    with pytest.raises(urllib.error.HTTPError) as err:
        urllib.request.urlopen(req, timeout=5)
    assert err.value.code == 400


def test_unknown_game_and_bad_cover(server):
    base, _ = server
    assert request(f"{base}/api/games/nope/launch", {})[0] == 404
    assert request(f"{base}/covers/../../etc.jpg")[0] == 404
