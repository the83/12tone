#!/usr/bin/env bash
# Download the GeneralUser GS General MIDI soundfont (free license, by S. Christian Collins).
set -euo pipefail
DIR="$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)/soundfonts"
mkdir -p "$DIR"
DEST="$DIR/GeneralUser-GS.sf2"
if [[ -s "$DEST" ]]; then echo "Already present: $DEST"; exit 0; fi
URL="https://raw.githubusercontent.com/mrbumpy409/GeneralUser-GS/main/GeneralUser-GS.sf2"
echo "Downloading GeneralUser GS -> $DEST"
curl -fL --progress-bar -o "$DEST.part" "$URL"
mv "$DEST.part" "$DEST"
ls -lh "$DEST"
