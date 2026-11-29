@echo off
rem Double-click this file on Windows to start NOVX2. Close this window to quit.
cd /d "%~dp0"
where py >nul 2>nul && (py -3 server\run.py) || (python server\run.py)
pause
