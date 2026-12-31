#!/bin/sh
# BananaZelda for BananaOS. It never edits the user's original ROM.
cd "$(dirname "$0")/bananazelda" || exit 1
export ZELDA_DATA="/data/zelda-companion"
mkdir -p "$ZELDA_DATA" || exit 1
LOG="$ZELDA_DATA/companion.log"
[ ! -f "$LOG" ] || mv -f "$LOG" "$LOG.old"
exec python3 -m smz3.zelda "$@" > "$LOG" 2>&1
