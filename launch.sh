#!/bin/bash
# BananaZelda standalone app launcher, with independent data and saves.
cd "$(dirname "$0")" || exit 1
export ZELDA_DATA="${ZELDA_DATA:-/data/zelda-companion}"
mkdir -p "$ZELDA_DATA"
LOG="$ZELDA_DATA/companion.log"
[ -f "$LOG" ] && mv -f "$LOG" "$LOG.old"
echo "BananaZelda $(cat ZELDA_VERSION)" > "$LOG"
# the clocks a Super Nintendo game and a port get: the Apps shelf's own ("balanced") are too slow for the game and the
# maps together. The menu puts its own back when the app ends.
banana-perf performance >> "$LOG" 2>&1
echo "clocks: $(cat /sys/devices/system/cpu/cpufreq/policy0/scaling_governor 2>/dev/null)" >> "$LOG"
exec python3 -m smz3.zelda "$@" >> "$LOG" 2>&1
