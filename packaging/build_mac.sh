#!/bin/sh
# Builds NOVX2.app (Mac, Apple Silicon) into dist/.
# Needs a Python with pywebview + pyinstaller, e.g.:
#   conda create -n novx2-build python=3.12 && conda run -n novx2-build pip install pywebview pyinstaller
# Usage: packaging/build_mac.sh [path/to/python]
set -eu

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
PY="${1:-python3}"
VERSION="$("$PY" -c "import sys; sys.path.insert(0, '$ROOT/server'); import novx2; print(novx2.__version__)")"

cd "$ROOT"
rm -rf build/pyinstaller dist/NOVX2.app dist/NOVX2
# Keep build copies out of Spotlight/Launchpad so only the installed NOVX2 shows up.
mkdir -p build dist && touch build/.metadata_never_index dist/.metadata_never_index

"$PY" -m PyInstaller \
  --noconfirm --clean --windowed \
  --name NOVX2 \
  --icon "$ROOT/assets/NOVX2.icns" \
  --osx-bundle-identifier io.github.novx2 \
  --add-data "$ROOT/ui:ui" \
  --paths "$ROOT/server" \
  --distpath "$ROOT/dist" \
  --workpath "$ROOT/build/pyinstaller" \
  --specpath "$ROOT/build" \
  "$ROOT/server/desktop.py"

PLIST="$ROOT/dist/NOVX2.app/Contents/Info.plist"
/usr/libexec/PlistBuddy -c "Set :CFBundleShortVersionString $VERSION" "$PLIST"
/usr/libexec/PlistBuddy -c "Add :CFBundleVersion string $VERSION" "$PLIST" 2>/dev/null || \
  /usr/libexec/PlistBuddy -c "Set :CFBundleVersion $VERSION" "$PLIST"
/usr/libexec/PlistBuddy -c "Add :LSApplicationCategoryType string public.app-category.games" "$PLIST" 2>/dev/null || true
/usr/libexec/PlistBuddy -c "Add :NSHighResolutionCapable bool true" "$PLIST" 2>/dev/null || true

# Re-sign after editing Info.plist (ad-hoc signature, fine for running on your own Mac).
codesign --force --deep --sign - "$ROOT/dist/NOVX2.app"
codesign --verify --deep --strict "$ROOT/dist/NOVX2.app"
rm -rf "$ROOT/dist/NOVX2"  # PyInstaller's helper folder; everything is inside NOVX2.app

echo "Built $ROOT/dist/NOVX2.app (version $VERSION)"
