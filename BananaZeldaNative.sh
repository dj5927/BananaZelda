#!/bin/sh
# JP-KR native standalone launcher; takes only local user ROMs.
export ZELDA_DATA="${ZELDA_DATA:-/data/zelda-companion-native}"
LOG_DIR="${ZELDA_LOG_DIR:-/data/banana/logs}"
LOG="$ZELDA_DATA/companion.log"
MENU_LOG="$LOG_DIR/BananaZeldaNative.log"
have_log=0
if mkdir -p "$ZELDA_DATA" && [ -w "$ZELDA_DATA" ]; then
    [ ! -f "$LOG" ] || mv -f "$LOG" "$LOG.old"
    if : > "$LOG"; then have_log=1; fi
fi
mkdir -p "$LOG_DIR" 2>/dev/null || :
note() {
    printf 'BananaZeldaNative: %s\n' "$*" >&2
    if [ "$have_log" = 1 ]; then
        printf 'BananaZeldaNative: %s\n' "$*" >> "$LOG"
    elif [ -d "$LOG_DIR" ]; then
        printf 'BananaZeldaNative: %s\n' "$*" >> "$MENU_LOG" 2>/dev/null || :
    fi
}
finish() {
    rc="$1"
    note "exit=$rc"
    if [ "$have_log" = 1 ]; then
        cp "$LOG" "$MENU_LOG" 2>/dev/null || :
        if [ "$rc" -ne 0 ]; then tail -n 80 "$LOG" >&2; fi
    fi
    exit "$rc"
}
note 'JP-KR Native 0.2.5 launcher starting'
[ "$have_log" = 1 ] || { note "data directory not writable: $ZELDA_DATA"; finish 1; }
BASE=$(CDPATH= cd "$(dirname "$0")" && pwd -P) || { note "cannot resolve launcher directory: $0"; finish 1; }
note "launcher directory=$BASE; log=$LOG; menu log=$MENU_LOG"
if [ -r /etc/banana/hardware.env ]; then
    . /etc/banana/hardware.env
    export BANANA_TOP BANANA_BOTTOM BANANA_TOP_ROTATION BANANA_TOUCH
fi
note "hardware top=${BANANA_TOP:-unset} bottom=${BANANA_BOTTOM:-unset} rotation=${BANANA_TOP_ROTATION:-unset} touch=${BANANA_TOUCH:-unset}"
# Native Zelda owns both panels and must acquire DRM master itself.
# The RG DS port launcher initially lends only the upper panel when its
# game panel is enabled. Its documented short-failure retry releases both.
# Decline that attempt BEFORE first-run ROM extraction (which may take
# longer than Banana UI's eight-second retry window). Do not edit global
# settings or attempt to steal/revoke the menu's live DRM ownership.
display_needed=1
case "${1:-}" in --prepare-only|--inspect|--make-map) display_needed=0 ;; esac
if [ "$display_needed" = 1 ] && [ -n "${BANANA_DRM_LEASE_FD:-}" ]; then
    note "display handoff: top-only lease inherited; need both panels"
    note "requesting BananaOS short-failure retry without port game panel; if no retry, turn off Port game panel in settings"
    finish 1
fi
note "display handoff: direct dual-panel mode (lease=${BANANA_DRM_LEASE_FD:-none})"
cd "$BASE/bananazelda-native" || { note "missing game folder: $BASE/bananazelda-native"; finish 1; }
missing=0
for f in cores/bananazelda_native_libretro.so smz3/zelda.py smz3/native_prepare.py native-wide/headless_extract.py; do
    if [ ! -f "$f" ]; then note "missing file: $f"; missing=1; fi
done
[ "$missing" = 0 ] || finish 1
command -v python3 >/dev/null 2>&1 || { note "python3 executable not found"; finish 1; }
note 'preparing local ROM and starting Python companion'
python3 -u -m smz3.native_prepare --content content --data "$ZELDA_DATA" --core cores/bananazelda_native_libretro.so --rom-dir "${BANANA_PORT_DATA:-/data}/roms/snes" --view "${ZELDA_NATIVE_VIEW:-auto}" -- "$@" >> "$LOG" 2>&1 &
child=$!
trap 'kill -TERM "$child" 2>/dev/null || :; wait "$child" 2>/dev/null; finish 143' TERM HUP INT
wait "$child"
finish "$?"
