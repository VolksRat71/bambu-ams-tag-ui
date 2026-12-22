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
.venv/bin/python -m pip install -q --disable-pip-version-check paho-mqtt==2.1.0
if [ ! -f library/README.md ]; then
  echo "Downloading the tag library (about 300 MB on disk)..."
  rm -rf library.part
  git init -q library.part
  git -C library.part fetch -q --depth 1 https://github.com/queengooborg/Bambu-Lab-RFID-Library.git "$LIB"
  git -C library.part checkout -q FETCH_HEAD
  mv library.part library
fi
echo 'Ready. Open "AMS Tag Writer.command" to start.'
