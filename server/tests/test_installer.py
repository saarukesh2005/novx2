import hashlib
import io
import tarfile

import pytest

from novx2 import installer
from novx2.installer import Asset, InstallError, extract_app, pick_asset


def release(assets, draft=False):
    return {"draft": draft, "assets": assets}


def asset(name, digest="sha256:" + "a" * 64, url=None):
    return {"name": name, "digest": digest, "size": 10,
            "browser_download_url": url or f"https://github.com/o/r/releases/download/x/{name}"}


def test_pick_asset_takes_newest_matching_with_digest():
    releases = [
        release([asset("ARMSX2-nightly-macOS-arm64.tar.xz", digest=None)]),  # no fingerprint -> skipped
        release([asset("ARMSX2-Windows-arm64.zip"), asset("ARMSX2-nightly-2-macOS-arm64.tar.xz")]),
        release([asset("ARMSX2-nightly-1-macOS-arm64.tar.xz")]),
    ]
    picked = pick_asset(releases, installer.SOURCES["mac"]["pattern"])
    assert picked.name == "ARMSX2-nightly-2-macOS-arm64.tar.xz"
    assert picked.sha256 == "a" * 64


def test_pick_asset_rejects_drafts_and_foreign_urls():
    releases = [
        release([asset("x-macOS-arm64.tar.xz")], draft=True),
        release([asset("y-macOS-arm64.tar.xz", url="https://evil.example/y.tar.xz")]),
    ]
    assert pick_asset(releases, installer.SOURCES["mac"]["pattern"]) is None
    win = pick_asset([release([asset("pcsx2-v2.8.2-windows-x64-installer.exe")])], installer.SOURCES["windows"]["pattern"])
    assert win.name.endswith("installer.exe")


class FakeResponse(io.BytesIO):
    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False


def test_download_checks_fingerprint(tmp_path, monkeypatch):
    body = b"official build" * 100
    monkeypatch.setattr(installer.urllib.request, "urlopen", lambda req, timeout: FakeResponse(body))
    good = Asset("a.bin", "https://github.com/a.bin", len(body), hashlib.sha256(body).hexdigest())
    progress = []
    out = installer.download(good, tmp_path / "a.bin", progress.append)
    assert out.read_bytes() == body and progress[-1] == 1.0

    bad = Asset("b.bin", "https://github.com/b.bin", len(body), "0" * 64)
    with pytest.raises(InstallError, match="fingerprint"):
        installer.download(bad, tmp_path / "b.bin", lambda f: None)
    assert not (tmp_path / "b.bin").exists()


def test_extract_app_finds_bundle_and_blocks_path_escape(tmp_path):
    archive = tmp_path / "good.tar.xz"
    with tarfile.open(archive, "w:xz") as tar:
        data = b"#!/bin/sh\n"
        info = tarfile.TarInfo("Thing.app/Contents/MacOS/Thing")
        info.size = len(data)
        tar.addfile(info, io.BytesIO(data))
    out = tmp_path / "out"
    out.mkdir()
    assert extract_app(archive, out).name == "Thing.app"

    evil = tmp_path / "evil.tar.xz"
    with tarfile.open(evil, "w:xz") as tar:
        info = tarfile.TarInfo("../escape.txt")
        info.size = 1
        tar.addfile(info, io.BytesIO(b"x"))
    out2 = tmp_path / "out2"
    out2.mkdir()
    with pytest.raises(Exception):
        extract_app(evil, out2)
    assert not (tmp_path / "escape.txt").exists()
