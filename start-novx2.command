#!/bin/sh
# Double-click this file on a Mac to start NOVX2. Close this window to quit.
cd "$(dirname "$0")" || exit 1
exec python3 server/run.py
