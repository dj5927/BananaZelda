#!/bin/sh
# Experimental JP-KR native launcher; ROM and generated assets are user's own.
cd "$(dirname "$0")/bananazelda-native" || exit 1
export ZELDA_DATA="${ZELDA_DATA:-/data/zelda-companion-native}"
mkdir -p "$ZELDA_DATA" || exit 1
LOG="$ZELDA_DATA/companion.log"
[ ! -f "$LOG" ] || mv -f "$LOG" "$LOG.old"
echo "BananaZelda Native JP-KR Test 2" > "$LOG"
if [ ! -f content/zelda.sfc ] || [ ! -f content/zelda3_jpkr.dat ] || [ ! -f cores/bananazelda_native_libretro.so ]; then
    echo "Missing local JP-KR ROM, native assets, or native core." > "$LOG"
    exit 1
fi
exec python3 -m smz3.zelda --rom content/zelda.sfc --native-assets content/zelda3_jpkr.dat --native-core cores/bananazelda_native_libretro.so --native-view "${ZELDA_NATIVE_VIEW:-auto}" "$@" >> "$LOG" 2>&1
