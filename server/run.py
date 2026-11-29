"""Start NOVX2: python3 server/run.py  (then it opens in your browser)."""

from __future__ import annotations

import argparse
import logging
import sys
import webbrowser
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from novx2 import paths  # noqa: E402
from novx2.app import NovApp, make_server  # noqa: E402

UI_DIR = Path(__file__).resolve().parent.parent / "ui"
DEFAULT_PORT = 4330


def main() -> int:
    parser = argparse.ArgumentParser(description="NOVX2 launcher")
    parser.add_argument("--port", type=int, default=DEFAULT_PORT)
    parser.add_argument("--no-browser", action="store_true", help="don't open the browser")
    parser.add_argument("--data-dir", type=Path, default=None, help="where NOVX2 keeps its files")
    args = parser.parse_args()

    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    # Absolute, so the emulator can find per-game settings whatever folder it starts in.
    data_dir = (args.data_dir or paths.novx2_data_dir()).expanduser().resolve()
    app = NovApp(data_dir)
    try:
        server = make_server(app, UI_DIR, args.port)
    except OSError as err:
        logging.error("Port %s is busy (%s). Is NOVX2 already open?", args.port, err)
        return 1

    url = f"http://localhost:{args.port}"
    logging.info("NOVX2 is running at %s  (data: %s). Press Ctrl+C to quit.", url, data_dir)
    if not args.no_browser:
        webbrowser.open(url)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        logging.info("Bye!")
    finally:
        server.server_close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
