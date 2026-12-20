#!/bin/sh
# Plays the portfolio in your browser.
# The first run downloads the packaged web build (about 280 MB) from this repository's GitHub Releases;
# after that it starts a local server on port 8911 and opens the page.
# Needs: Python 3.8+, curl, unzip, and a desktop Chromium browser with WebGPU (Chrome or Edge).
set -e
cd "$(dirname "$0")"

REPO="mkhizer77/unreal-engine-web-portfolio"
DIR="WebSpike/Packaged"
ZIP="$DIR/WebSpike-Wasm.zip"

if [ ! -f "$DIR/Wasm/index.html" ]; then
  for tool in curl unzip; do
    command -v "$tool" >/dev/null 2>&1 || { echo "'$tool' is needed to download the build. Install it and run this again."; exit 1; }
  done
  echo "Downloading the packaged build..."
  mkdir -p "$DIR"
  curl -fL --progress-bar -o "$ZIP" "https://github.com/$REPO/releases/latest/download/WebSpike-Wasm.zip"
  unzip -q -o "$ZIP" -d "$DIR"
  rm -f "$ZIP"
fi

echo "Starting the local server. Close the browser tab to stop it."
exec sh "$DIR/play-webspike.sh"
