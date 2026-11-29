"""Download and cache game covers by serial (default: the community ps2-covers repo)."""

from __future__ import annotations

import logging
import re
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Optional

log = logging.getLogger(__name__)

SERIAL_RE = re.compile(r"^[A-Z]{4}-\d{5}$")
MAX_BYTES = 5 * 1024 * 1024
TIMEOUT_S = 8
RETRY_MISS_AFTER_S = 7 * 24 * 3600
USER_AGENT = "NOVX2-launcher"


def is_valid_serial(serial: str) -> bool:
    return bool(SERIAL_RE.match(serial or ""))


class Covers:
    def __init__(self, cache_dir: Path):
        self.dir = cache_dir
        self.dir.mkdir(parents=True, exist_ok=True)

    def cached(self, serial: str) -> Optional[Path]:
        path = self.dir / f"{serial}.jpg"
        return path if is_valid_serial(serial) and path.exists() else None

    def _recent_miss(self, serial: str) -> bool:
        miss = self.dir / f"{serial}.miss"
        return miss.exists() and time.time() - miss.stat().st_mtime < RETRY_MISS_AFTER_S

    def fetch(self, serial: str, url_template: str) -> Optional[Path]:
        if not is_valid_serial(serial):
            return None
        hit = self.cached(serial)
        if hit or self._recent_miss(serial):
            return hit
        url = url_template.replace("{serial}", serial)
        if not url.startswith("https://"):
            return None
        try:
            req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
            with urllib.request.urlopen(req, timeout=TIMEOUT_S) as resp:
                kind = resp.headers.get("Content-Type", "")
                body = resp.read(MAX_BYTES + 1)
            if not kind.startswith("image/") or len(body) > MAX_BYTES or len(body) < 100:
                raise ValueError(f"not a usable image ({kind}, {len(body)} bytes)")
        except (urllib.error.URLError, OSError, ValueError) as err:
            log.info("No cover for %s: %s", serial, err)
            (self.dir / f"{serial}.miss").touch()
            return None
        path = self.dir / f"{serial}.jpg"
        path.write_bytes(body)
        return path
