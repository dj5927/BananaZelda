#!/bin/sh
# bananasmz3.zip: what goes into roms/ports on the card
set -e
cd "$(dirname "$0")/.."
T=$(mktemp -d)
mkdir "$T/bananasmz3"
cp "BananaSMZ3.sh" "$T/"
cp -R smz3 README.md THIRD_PARTY.md gameinfo.xml icon.png "$T/bananasmz3/"
find "$T" \( -name __pycache__ -o -name .DS_Store \) -prune -exec rm -rf {} +
rm -f bananasmz3.zip
(cd "$T" && zip -qrX out.zip "BananaSMZ3.sh" bananasmz3)
mv "$T/out.zip" bananasmz3.zip
rm -rf "$T"
