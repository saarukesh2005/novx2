"""NOVX2 as a real desktop app: its own full-screen window, no browser.

Starts the NOVX2 helper on a free local port in the background, then shows
the home screen in a native window (WebKit on Mac, Edge WebView2 on Windows).
Closing the window quits NOVX2.
"""

from __future__ import annotations

import logging
import sys
import threading
from logging.handlers import RotatingFileHandler
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import webview  # noqa: E402

from novx2 import paths  # noqa: E402
from novx2.app import NovApp, make_server  # noqa: E402

BACKGROUND = "#05060a"
LOG_BYTES = 512 * 1024


def resource_dir() -> Path:
    """Where ui/ lives: inside the packed app, or next to server/ when run from source."""
    packed = getattr(sys, "_MEIPASS", None)
    return Path(packed) if packed else Path(__file__).resolve().parent.parent


def setup_logging(data_dir: Path) -> None:
    data_dir.mkdir(parents=True, exist_ok=True)
    handler = RotatingFileHandler(data_dir / "novx2.log", maxBytes=LOG_BYTES, backupCount=1, encoding="utf-8")
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
        handlers=[handler, logging.StreamHandler()],
    )


def main() -> int:
    data_dir = paths.novx2_data_dir().expanduser().resolve()
    setup_logging(data_dir)
    log = logging.getLogger("novx2.desktop")

    ui_dir = resource_dir() / "ui"
    if not (ui_dir / "index.html").exists():
        log.error("Home screen files are missing: %s", ui_dir)
        return 1

    app = NovApp(data_dir)
    server = make_server(app, ui_dir, 0)  # 0 = any free port
    port = server.server_address[1]
    threading.Thread(target=server.serve_forever, name="novx2-helper", daemon=True).start()
    log.info("NOVX2 helper on port %s (data: %s)", port, data_dir)

    webview.create_window(
        "NOVX2",
        url=f"http://127.0.0.1:{port}/",
        width=1280,
        height=800,
        min_size=(900, 600),
        fullscreen=True,
        background_color=BACKGROUND,
    )
    try:
        webview.start(private_mode=False, storage_path=str(data_dir / "webview"))
    finally:
        server.shutdown()
        server.server_close()
        log.info("NOVX2 closed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
