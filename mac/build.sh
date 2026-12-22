#!/bin/bash
# Builds the downloadable Mac app: dist/AMS-Tag-Writer-<version>-mac-arm64.zip
# Needs uv and the Xcode command line tools. Everything it downloads is pinned.
set -euo pipefail
cd "$(dirname "$0")/.."
VERSION=$(cat VERSION); export MACOSX_DEPLOYMENT_TARGET=12.0
PM3_TAG=v4.23346; PM3_SHA=dc0110c29d320e04b37ea436ee2924901407ae72; LZ4_TAG=v1.10.0; LZ4_SHA=ebb370ca83af193212df4dcbadcc5d87bc0de2f0
CACHE="${CACHE:-$HOME/Library/Caches/ams-tag-writer-build}"; mkdir -p "$CACHE"
[ "$(uname -m)" = arm64 ] || { echo "Build this on an Apple silicon Mac."; exit 1; }

# The Proxmark program, on its own: Homebrew's copy only runs on the macOS version it was built on.
PM3="$CACHE/proxmark3/client/proxmark3"
[ -d "$CACHE/proxmark3" ] || git clone -q --depth 1 --branch $PM3_TAG https://github.com/RfidResearchGroup/proxmark3.git "$CACHE/proxmark3"
[ "$(git -C "$CACHE/proxmark3" rev-parse HEAD)" = $PM3_SHA ] || { echo "The Proxmark source is not the pinned version."; exit 1; }
if [ ! -x "$PM3" ]; then
  [ -d "$CACHE/lz4" ] || git clone -q --depth 1 --branch $LZ4_TAG https://github.com/lz4/lz4.git "$CACHE/lz4"
  [ "$(git -C "$CACHE/lz4" rev-parse HEAD)" = $LZ4_SHA ] || { echo "The lz4 source is not the pinned version."; exit 1; }
  make -s -C "$CACHE/lz4/lib" liblz4.a; mkdir -p "$CACHE/static"; cp "$CACHE/lz4/lib/liblz4.a" "$CACHE/lz4/lib/"lz4*.h "$CACHE/static/"
  # USE_BREW=0: nothing outside the app may be linked
  PKG_CONFIG_LIBDIR=/nonexistent CPATH="$CACHE/static" LIBRARY_PATH="$CACHE/static" make -C "$CACHE/proxmark3" client \
    USE_BREW=0 USE_MACPORTS=0 SKIPQT=1 SKIPBT=1 SKIPPYTHON=1 SKIPGD=1 SKIPREADLINE=1 SKIPLUASYSTEM=1 SKIPJANSSONSYSTEM=1 SKIPWHEREAMISYSTEM=1 -j"$(sysctl -n hw.ncpu)"
fi
if otool -L "$PM3" | tail -n +2 | grep -vE '^\s+(/usr/lib|/System)/'; then echo "The Proxmark program depends on something outside the app."; exit 1; fi
[ "${1:-}" = pm3 ] && exit 0

# The app. uv's Python runs on older macOS versions too.
rm -rf build dist
uv run --no-project --exclude-newer 2026-12-22 --python-preference only-managed --python 3.12 --with pyinstaller==6.16.0 --with paho-mqtt==2.1.0 --with pywebview==6.2.1 \
  pyinstaller --noconfirm --log-level WARN --windowed --name "AMS Tag Writer" --icon "$PWD/mac/icon.icns" --osx-bundle-identifier io.github.volksrat71.ams-tag-writer \
  --specpath build --paths "$PWD" --hidden-import paho.mqtt.client --add-data "$PWD/index.html:." --add-data "$PWD/ams.py:." --add-data "$PWD/write_tag.py:." \
  --add-data "$PWD/spool-model/spool.bin:spool-model" mac/window.py
APP="dist/AMS Tag Writer.app"; R="$APP/Contents/Resources"
mkdir -p "$R/bin" "$R/licenses"; cp "$PM3" mac/pm3 "$R/bin/"
cp LICENSE "$R/licenses/AMS-Tag-Writer.txt"; cp spool-model/CREDIT.txt "$R/licenses/spool-model.txt"
cp "$CACHE/proxmark3/LICENSE.txt" "$R/licenses/proxmark3-GPL-3.0.txt"; cp "$CACHE/lz4/lib/LICENSE" "$R/licenses/lz4.txt"
echo "bin/proxmark3 is the Proxmark3 client, Iceman fork $PM3_TAG, unmodified, under GPL-3.0. Source: https://github.com/RfidResearchGroup/proxmark3/tree/$PM3_SHA . Build steps: mac/build.sh in https://github.com/VolksRat71/bambu-ams-tag-ui" > "$R/licenses/proxmark3-source.txt"
plutil -replace CFBundleShortVersionString -string "$VERSION" "$APP/Contents/Info.plist"; plutil -replace CFBundleVersion -string "$VERSION" "$APP/Contents/Info.plist"
plutil -replace LSMinimumSystemVersion -string 12.0 "$APP/Contents/Info.plist"
plutil -replace NSLocalNetworkUsageDescription -string "Used to ask your printer what its AMS reads." "$APP/Contents/Info.plist"
# Not registered with Apple, but sealed: without a valid seal a downloaded copy says "damaged" and offers no way to open it.
xattr -cr "$APP"; codesign --force -s - "$R/bin/proxmark3"; codesign --force --deep -s - "$APP"; codesign --verify --deep --strict "$APP"
new=$(find "$APP" -type f \( -name '*.so' -o -name '*.dylib' -o -perm +111 \) -exec sh -c 'v=$(otool -l "$1" 2>/dev/null | awk "/minos|LC_VERSION_MIN_MACOSX/{f=1} /minos/{print \$2}" | sort -V | tail -1); [ -n "$v" ] && [ "${v%%.*}" -gt 12 ] && echo "$v $1"' _ {} \;) || true
[ -z "$new" ] || { echo "These need a newer macOS than 12:"; echo "$new"; exit 1; }
ZIP="dist/AMS-Tag-Writer-$VERSION-mac-arm64.zip"; ditto -c -k --keepParent "$APP" "$ZIP"; du -h "$ZIP"; shasum -a 256 "$ZIP"
