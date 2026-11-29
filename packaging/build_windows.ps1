# Builds NOVX2 for Windows into dist\NOVX2\ (run NOVX2.exe inside it).
# Needs Python 3.12 with: pip install pywebview pyinstaller pillow
# Usage (PowerShell):  packaging\build_windows.ps1 [-Python python]
param([string]$Python = "python")
$ErrorActionPreference = "Stop"

$Root = Resolve-Path (Join-Path $PSScriptRoot "..")
Set-Location $Root
Remove-Item -Recurse -Force "build\pyinstaller", "dist\NOVX2" -ErrorAction SilentlyContinue

& $Python -m PyInstaller `
  --noconfirm --clean --windowed `
  --name NOVX2 `
  --icon "$Root\assets\icon-1024.png" `
  --add-data "$Root\ui;ui" `
  --paths "$Root\server" `
  --distpath "$Root\dist" `
  --workpath "$Root\build\pyinstaller" `
  --specpath "$Root\build" `
  "$Root\server\desktop.py"
if ($LASTEXITCODE -ne 0) { throw "PyInstaller failed" }

Write-Host "Built $Root\dist\NOVX2\NOVX2.exe"
