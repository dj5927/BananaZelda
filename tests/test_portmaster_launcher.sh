#!/bin/bash
set -euo pipefail
ROOT=$(cd "$(dirname "$0")/.." && pwd)
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
mkdir -p "$tmp/ports/bananazelda-native/"{cores,smz3,native-wide,content,userdata} "$tmp/ports/PortMaster" "$tmp/bin" "$tmp/home" "$tmp/snes"
cp "$ROOT/BananaZeldaNative.sh" "$tmp/ports/"
touch "$tmp/ports/bananazelda-native/"{cores/bananazelda_native_libretro.so,smz3/zelda.py,smz3/native_prepare.py,native-wide/headless_extract.py}
printf 'existing-save\n' > "$tmp/ports/bananazelda-native/userdata/sram-marker"
cat > "$tmp/ports/PortMaster/control.txt" <<'EOF'
CFW_NAME=fixture
directory=roms
get_controls() {
  case "${SIM_MAP:-short}" in
    long|short_override)
      printf -v sdl_controllerconfig '%*s' 180000 ''
      sdl_controllerconfig=${sdl_controllerconfig// /x}
      export sdl_controllerconfig ;;
    stock)
      export SDL_GAMECONTROLLERCONFIG_FILE="$SIM_STOCK_FILE"
      sdl_controllerconfig="$(< "$SIM_STOCK_FILE")" ;;
    long_both)
      printf -v sdl_controllerconfig '%*s' 180000 ''
      sdl_controllerconfig=${sdl_controllerconfig// /y}
      export sdl_controllerconfig
      export SDL_GAMECONTROLLERCONFIG="$sdl_controllerconfig" ;;
    *) sdl_controllerconfig=fixture-pad ;;
  esac
  echo controls
}
pm_platform_helper() { echo helper "$1"; }
pm_finish() { echo finished; }
EOF
cat > "$tmp/bin/uname" <<'EOF'
#!/bin/sh
echo aarch64
EOF
cat > "$tmp/bin/python3" <<'EOF'
#!/bin/sh
set -e
test -z "${sdl_controllerconfig:-}"
case "${SIM_MAP:-short}" in
  long|long_both)
    test -z "${SDL_GAMECONTROLLERCONFIG:-}"
    test "$(wc -c < "$SDL_GAMECONTROLLERCONFIG_FILE")" = 180001
    ;;
  stock)
    test -z "${SDL_GAMECONTROLLERCONFIG:-}"
    test "$SDL_GAMECONTROLLERCONFIG_FILE" = "$SIM_STOCK_FILE"
    test "$(wc -c < "$SDL_GAMECONTROLLERCONFIG_FILE")" = 472286
    ;;
  short_override) test "$SDL_GAMECONTROLLERCONFIG" = custom-map ;;
esac
printf 'backend=%s data=%s pad=%s video=%s\n' "$ZELDA_DISPLAY_BACKEND" "$ZELDA_DATA" "$SDL_GAMECONTROLLERCONFIG" "$SDL_VIDEODRIVER"
printf 'argv=%s\n' "$*"
EOF
printf '#!/bin/sh\nexit 0\n' > "$tmp/bin/retroarch"
chmod +x "$tmp/bin/"*
export PATH="$tmp/bin:$PATH" HOME="$tmp/home" XDG_DATA_HOME="$tmp/home" WAYLAND_DISPLAY=fixture-wayland
unset ZELDA_DATA ZELDA_LOG_DIR ZELDA_RETROARCH ZELDA_RETROARCH_CONFIG ZELDA_RA_AUTOCONFIG
bash "$tmp/ports/BananaZeldaNative.sh"
log="$tmp/ports/bananazelda-native/userdata/companion.log"
grep -q 'backend=wayland .*pad=fixture-pad video=wayland' "$log"
grep -q 'argv=.*--rom-dir .*../snes' "$log"
grep -q 'helper' "$log"
grep -q 'finished' "$log"
grep -q 'existing-save' "$tmp/ports/bananazelda-native/userdata/sram-marker"
export SIM_STOCK_FILE="$tmp/stock-controllerdb.txt"
printf '%0472285d\n' 0 > "$SIM_STOCK_FILE"
for sim in long stock long_both; do
    SIM_MAP="$sim" bash "$tmp/ports/BananaZeldaNative.sh"
    grep -q 'argv=' "$log"
    grep -q 'existing-save' "$tmp/ports/bananazelda-native/userdata/sram-marker"
    echo "PortMaster map $sim: PASS"
done
SIM_MAP=short_override SDL_GAMECONTROLLERCONFIG=custom-map bash "$tmp/ports/BananaZeldaNative.sh"
unset WAYLAND_DISPLAY XDG_RUNTIME_DIR
if bash "$tmp/ports/BananaZeldaNative.sh"; then exit 1; fi
grep -q 'Two active Wayland panels required' "$log"
! grep -q 'argv=' "$log"
echo 'PortMaster entry-point fixtures passed'
