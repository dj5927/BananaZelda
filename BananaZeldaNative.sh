#!/bin/bash
# JP-KR native standalone launcher; only local user ROMs.
BASE=$(CDPATH= cd "$(dirname "$0")" && pwd -P) || exit 1
GAMEDIR="$BASE/bananazelda-native"
[ -d "$GAMEDIR" ] || { echo "Missing game folder: $GAMEDIR" >&2; exit 1; }
[ -r /etc/os-release ] && . /etc/os-release
banana=0
if [ "${ID:-}" = bananaos ] || [ -r /etc/banana/hardware.env ]; then banana=1; fi
pm_ready=0
if [ "$banana" = 1 ]; then
    export ZELDA_DISPLAY_BACKEND=drm
    export ZELDA_DATA="${ZELDA_DATA:-/data/zelda-companion-native}"
    LOG_DIR="${ZELDA_LOG_DIR:-/data/banana/logs}"
else
    export ZELDA_DISPLAY_BACKEND=wayland
    export ZELDA_DATA="${ZELDA_DATA:-$GAMEDIR/userdata}"
    LOG_DIR="${ZELDA_LOG_DIR:-$ZELDA_DATA}"
fi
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
    if [ "$pm_ready" = 1 ] && declare -F pm_finish >/dev/null; then
        pm_finish >> "$LOG" 2>&1 || :
    fi
    exit "$rc"
}
# A custom PortMaster module can export the complete controller database,
# exceeding Linux's single exec environment entry limit. Never pass it twice.
normalize_pm_controller(){
    local LC_ALL=C
    local __zelda_pm_mapping="${sdl_controllerconfig:-${SDL_GAMECONTROLLERCONFIG:-}}"
    local db="${SDL_GAMECONTROLLERCONFIG_FILE:-}" tmp dest
    # Keep the existing priority for a short PortMaster map, or an existing
    # small SDL override when PortMaster supplies only the full database.
    if [ "${#__zelda_pm_mapping}" -ge 100000 ] && [ -n "${SDL_GAMECONTROLLERCONFIG:-}" ] && [ "${#SDL_GAMECONTROLLERCONFIG}" -lt 100000 ]; then
        __zelda_pm_mapping="$SDL_GAMECONTROLLERCONFIG"
    fi
    export -n sdl_controllerconfig SDL_GAMECONTROLLERCONFIG __zelda_pm_mapping
    unset SDL_GAMECONTROLLERCONFIG
    if [ -n "$__zelda_pm_mapping" ]; then
        if [ "${#__zelda_pm_mapping}" -lt 100000 ]; then
            export SDL_GAMECONTROLLERCONFIG="$__zelda_pm_mapping"
        else
            if [ -n "$db" ] && [ -f "$db" ] && [ -r "$db" ] && [[ "$__zelda_pm_mapping" == "$(< "$db")" ]]; then
                export SDL_GAMECONTROLLERCONFIG_FILE="$db"
            else
                dest="$ZELDA_DATA/portmaster-controllerdb.txt"
                [ ! -L "$dest" ] && [ ! -d "$dest" ] || { note "unsafe controller DB path"; finish 1; }
                tmp=$(mktemp "$ZELDA_DATA/.portmaster-controllerdb.XXXXXX") || { note "controller DB state is not writable"; finish 1; }
                if ! printf '%s\n' "$__zelda_pm_mapping" > "$tmp" || ! mv -f "$tmp" "$dest"; then
                    rm -f "$tmp"
                    note "controller DB state is not writable"
                    finish 1
                fi
                export SDL_GAMECONTROLLERCONFIG_FILE="$dest"
            fi
            note "PortMaster large controller mapping passed through SDL database file"
        fi
    fi
    export SDL_GAMECONTROLLERCONFIG_FILE
}
note 'JP-KR Native 0.2.7 launcher starting'
[ "$have_log" = 1 ] || { note "data directory not writable: $ZELDA_DATA"; finish 1; }
note "launcher directory=$BASE; firmware=${ID:-unknown}; backend=$ZELDA_DISPLAY_BACKEND; log=$LOG"
display_needed=1
case "${1:-}" in --prepare-only|--inspect|--make-map) display_needed=0 ;; esac
[ "$(uname -m)" = aarch64 ] || { note "ARM64 Linux required"; finish 1; }
if [ "$banana" = 1 ]; then
    if [ -r /etc/banana/hardware.env ]; then
        . /etc/banana/hardware.env
        export BANANA_TOP BANANA_BOTTOM BANANA_TOP_ROTATION BANANA_TOUCH
    fi
    note "hardware top=${BANANA_TOP:-unset} bottom=${BANANA_BOTTOM:-unset} rotation=${BANANA_TOP_ROTATION:-unset} touch=${BANANA_TOUCH:-unset}"
    # Native Zelda owns both panels; refuse the Banana top-only lease early.
    if [ "$display_needed" = 1 ] && [ -n "${BANANA_DRM_LEASE_FD:-}" ]; then
        note "display handoff: top-only lease inherited; need both panels"
        note "requesting BananaOS short-failure retry without port game panel; if no retry, turn off Port game panel in settings"
        finish 1
    fi
    note "display handoff: direct dual-panel mode (lease=${BANANA_DRM_LEASE_FD:-none})"
else
    # The standard PortMaster lifecycle is only used outside BananaOS.
    # Use the script's actual location rather than replacing an SD2 path.
    export XDG_DATA_HOME="${XDG_DATA_HOME:-$HOME/.local/share}"
    controlfolder=""
    for d in /opt/system/Tools/PortMaster /opt/tools/PortMaster "$XDG_DATA_HOME/PortMaster" "$BASE/PortMaster" /roms/ports/PortMaster /storage/roms/ports/PortMaster /storage/.config/PortMaster; do
        if [ -r "$d/control.txt" ]; then controlfolder="$d"; break; fi
    done
    [ -n "$controlfolder" ] || { note "PortMaster control.txt not found"; finish 1; }
    source "$controlfolder/control.txt" >> "$LOG" 2>&1 || { note "PortMaster control initialization failed"; finish 1; }
    if [ -n "${CFW_NAME:-}" ] && [ -r "$controlfolder/mod_${CFW_NAME}.txt" ]; then
        source "$controlfolder/mod_${CFW_NAME}.txt" >> "$LOG" 2>&1 || { note "PortMaster firmware module failed"; finish 1; }
    fi
    pm_ready=1
    declare -F get_controls >/dev/null && get_controls >> "$LOG" 2>&1
    normalize_pm_controller
    unset BANANA_DRM_LEASE_FD
    export ZELDA_DISPLAY_BACKEND=wayland
    if [ "$display_needed" = 1 ]; then
        # KWin and sway own DRM on supported alternate firmwares. Do not
        # suspend the compositor, change outputs or borrow Banana's shim.
        if [ -z "${WAYLAND_DISPLAY:-}" ] && [ -n "${XDG_RUNTIME_DIR:-}" ]; then
            sockets=()
            for socket in "$XDG_RUNTIME_DIR"/wayland-*; do [ -S "$socket" ] && sockets+=("$socket"); done
            if [ "${#sockets[@]}" = 1 ]; then export WAYLAND_DISPLAY="${sockets[0]##*/}"; fi
        fi
        [ -n "${WAYLAND_DISPLAY:-}" ] || { note "Two active Wayland panels required (ROCKNIX dual-screen session)"; finish 1; }
        export SDL_VIDEODRIVER=wayland
        export ZELDA_RETROARCH="${ZELDA_RETROARCH:-$(command -v retroarch || command -v retroarch64 || true)}"
        [ -n "$ZELDA_RETROARCH" ] || { note "64-bit RetroArch missing"; finish 1; }
        if [ -z "${ZELDA_RETROARCH_CONFIG:-}" ]; then
            for f in /storage/.config/retroarch/retroarch.cfg "$HOME/.config/retroarch/retroarch.cfg" /etc/retroarch.cfg; do
                if [ -r "$f" ]; then export ZELDA_RETROARCH_CONFIG="$f"; break; fi
            done
        fi
        if [ -z "${ZELDA_RA_AUTOCONFIG:-}" ]; then
            # Respect an actual firmware config and standard locations.
            for d in /tmp/joypads /storage/.config/retroarch/autoconfig /usr/config/retroarch/autoconfig /usr/share/libretro/autoconfig /usr/share/retroarch/autoconfig; do
                if [ -d "$d" ] && find "$d" -name '*.cfg' -print -quit | grep -q .; then export ZELDA_RA_AUTOCONFIG="$d"; break; fi
            done
        fi
        if declare -F pm_platform_helper >/dev/null; then pm_platform_helper "$ZELDA_RETROARCH" >> "$LOG" 2>&1 || :; fi
        note "PortMaster Wayland mode: companion lower window and independent RetroArch upper window"
    fi
fi
cd "$GAMEDIR" || finish 1
missing=0
for f in cores/bananazelda_native_libretro.so smz3/zelda.py smz3/native_prepare.py native-wide/headless_extract.py; do
    if [ ! -f "$f" ]; then note "missing file: $f"; missing=1; fi
done
[ "$missing" = 0 ] || finish 1
command -v python3 >/dev/null 2>&1 || { note "python3 executable not found"; finish 1; }
note 'preparing local ROM and starting Python companion'
roms=()
if [ "$banana" = 1 ]; then roms+=(--rom-dir "${BANANA_PORT_DATA:-/data}/roms/snes"); fi
for d in "$BASE/../snes" "$BASE/../sfc" "$BASE/../snesh"; do
    if [ -d "$d" ]; then roms+=(--rom-dir "$d"); fi
done
if [ "$banana" = 0 ] && [ -n "${directory:-}" ]; then
    for d in "/$directory/snes" "/$directory/sfc"; do [ -d "$d" ] && roms+=(--rom-dir "$d"); done
fi
python3 -u -m smz3.native_prepare --content content --data "$ZELDA_DATA" --core cores/bananazelda_native_libretro.so "${roms[@]}" --view "${ZELDA_NATIVE_VIEW:-auto}" -- "$@" >> "$LOG" 2>&1 &
child=$!
trap 'kill -TERM "$child" 2>/dev/null || :; wait "$child" 2>/dev/null || :; finish 143' TERM HUP INT
wait "$child"
finish "$?"
