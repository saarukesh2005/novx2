#!/bin/sh
# Wraps dist/NOVX2.app into a drag-to-install disk image: dist/NOVX2-<version>-mac.dmg
# Open the .dmg, drag NOVX2 onto the Applications shortcut, done.
# Usage: packaging/make_dmg.sh <version>
set -eu

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
VERSION="${1:?version required}"
APP="$ROOT/dist/NOVX2.app"
DMG="$ROOT/dist/NOVX2-$VERSION-mac.dmg"
STAGE="$ROOT/build/dmg"

[ -d "$APP" ] || { echo "Build NOVX2.app first (packaging/build_mac.sh)"; exit 1; }

rm -rf "$STAGE" "$DMG"
mkdir -p "$STAGE"
ditto "$APP" "$STAGE/NOVX2.app"
ln -s /Applications "$STAGE/Applications"
cat > "$STAGE/How to install.txt" <<'EOF'
1. Drag NOVX2 onto the Applications folder.
2. Open NOVX2 from Applications (or Launchpad).
   First time only: right-click NOVX2 > Open, then press Open.
3. In NOVX2, press "Install ARMSX2 for me" and follow the 3 steps.
EOF

hdiutil create -volname "NOVX2 $VERSION" -srcfolder "$STAGE" -ov -format UDZO -fs HFS+ "$DMG" >/dev/null
hdiutil verify "$DMG" >/dev/null
rm -rf "$STAGE"  # don't leave an extra NOVX2.app copy lying around
echo "Built $DMG"
