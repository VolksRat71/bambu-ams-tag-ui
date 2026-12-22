#!/bin/bash
# Sets up everything the app needs, inside this folder. Safe to run again.
set -euo pipefail
cd "$(dirname "$0")"
export PATH="/opt/homebrew/bin:/usr/local/bin:$PATH"
LIB=d27781108dc077a0a47cf633babe89f0593a027c # tag library version this app was tested with
[ "$(uname)" = Darwin ] || { echo "This app only works on a Mac for now."; exit 1; }
command -v brew >/dev/null || { echo "Install Homebrew first: https://brew.sh"; exit 1; }
command -v pm3 >/dev/null || { echo "Installing the Proxmark software..."; brew install rfidresearchgroup/proxmark3/proxmark3; }
new() { python3 -c 'import sys; sys.exit(sys.version_info < (3, 10))' 2>/dev/null; }
new || { echo "Installing Python..."; brew install python; hash -r; }
new || { echo "Python 3.10 or newer is needed."; exit 1; }
[ -x .venv/bin/python ] || python3 -m venv .venv
.venv/bin/python -m pip install -q --disable-pip-version-check paho-mqtt==2.1.0 pywebview==6.2.1
if [ ! -f library/README.md ]; then
  echo "Downloading the tag library (about 300 MB on disk)..."
  rm -rf library.part
  git init -q library.part
  git -C library.part fetch -q --depth 1 https://github.com/queengooborg/Bambu-Lab-RFID-Library.git "$LIB"
  git -C library.part checkout -q FETCH_HEAD
  mv library.part library
fi
# A real Mac app, so Finder, Spotlight and Launchpad list it. It runs the code in this folder.
APPS="${APPS:-/Applications}"; [ -w "$APPS" ] || { APPS="$HOME/Applications"; mkdir -p "$APPS"; }
APP="$APPS/AMS Tag Writer.app"
rm -rf "$APP"; mkdir -p "$APP/Contents/MacOS" "$APP/Contents/Resources"
cp mac/icon.icns "$APP/Contents/Resources/icon.icns"
cat > "$APP/Contents/Info.plist" <<'P'
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0"><dict>
<key>CFBundleName</key><string>AMS Tag Writer</string>
<key>CFBundleIdentifier</key><string>io.github.volksrat71.ams-tag-writer</string>
<key>CFBundleVersion</key><string>1</string><key>CFBundleShortVersionString</key><string>1.0</string>
<key>CFBundlePackageType</key><string>APPL</string><key>CFBundleExecutable</key><string>run</string>
<key>CFBundleIconFile</key><string>icon</string><key>NSHighResolutionCapable</key><true/>
<key>NSLocalNetworkUsageDescription</key><string>Used to ask your printer what its AMS reads.</string>
</dict></plist>
P
cat > "$APP/Contents/MacOS/run" <<R
#!/bin/bash
export PATH="/opt/homebrew/bin:/usr/local/bin:\$PATH"
cd $(printf %q "$PWD") 2>/dev/null || { osascript -e 'display alert "AMS Tag Writer" message "Its folder was moved or deleted. Run install.sh again from the new place."'; exit 1; }
exec .venv/bin/python mac/window.py >app.log 2>&1
R
chmod +x "$APP/Contents/MacOS/run"; codesign -s - --force "$APP" 2>/dev/null
echo "Ready. Open AMS Tag Writer from $APPS."
