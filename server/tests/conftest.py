import shutil
import subprocess
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

SYSTEM_CNF = "BOOT2 = cdrom0:\\SLUS_209.46;1\r\nVER = 1.00\r\nVMODE = NTSC\r\n"


@pytest.fixture
def make_iso(tmp_path):
    """Build a tiny real ISO 9660 image containing SYSTEM.CNF (needs macOS hdiutil)."""
    if not shutil.which("hdiutil"):
        pytest.skip("hdiutil not available")

    def _make(name: str = "game.iso", cnf: str = SYSTEM_CNF, extra: dict | None = None) -> Path:
        src = tmp_path / f"src_{Path(name).stem}"  # a folder name ending in .iso confuses hdiutil
        src.mkdir()
        (src / "SYSTEM.CNF").write_text(cnf)
        for filename, data in (extra or {}).items():
            (src / filename).write_bytes(data)
        out = tmp_path / name
        subprocess.run(
            ["hdiutil", "makehybrid", "-iso", "-o", str(out), str(src)],
            check=True, capture_output=True,
        )
        return out

    return _make
