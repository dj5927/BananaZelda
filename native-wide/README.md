# BananaZelda Native JP-KR (experimental)

This branch combines the BananaSMZ3 lower-screen companion with the portable native Zelda3 widescreen engine from drillerboys-beep/zelda-alttp-3ds v3.2-KR1 (commit 8241b3b608b538163c8814ea778bf17d35998109). No 3DS executable, 3DS emulator, or emulated SNES main CPU is used. The native engine retains its software PPU and audio implementation. The existing cartridge/Snes9x release is unchanged.

## Release installation

The ROM-free distribution includes the native ARM64 core and a pinned, offline
standard-library only resource extractor. Put your own structurally compatible Passion Pay JP-KR and verified USA
ROMs (SFC/SMC/ZIP, arbitrary names) in `bananazelda-native/content/` or the
existing `roms/snes/` directory; launch BananaZeldaNative from Ports. The
initial extraction generates a ROM-specific profile under the writable data
partition. Later launches reuse its independently verified cache. An existing exact
private Test8 profile is accepted only for the corresponding original JP-KR ROM.
The Korean ROM has no fixed admission hash; its expanded dialogue/font/HUD/graphics
layout is validated. A cosmetic variant uses its own source assets. No downloaded game data or internet
connection is used. See [Korean installation](../README_NATIVE_KR.md).

## Required personal files

- Clean USA ROM (SHA-1 6d4f10a8b10e10dbe624cb23cf03b88bb8252973) for the existing native engine's common resource format.
- A structurally compatible Japanese-based Passion Pay Korean ROM (2 MiB, optional copier header accepted). The former exact hash is only a legacy cache identity; compatible cosmetic graphics changes are permitted.

The JP-KR converter extracts 395 original JP-KR dialogue messages, all 1024 compressed font records, 223 graphics sheets, and the Link tiles and palettes from that JP-KR cartridge. The US-native message indices include two extra cursor slots; these are derived from the original JP cursor messages. The separate USA-KR converter is an engineering control, not used in the JP-KR package or launcher. The native engine's remaining common resource tables and executable code are USA-based; JP regional game behavior and miscellaneous UI/credits require further validation. Do not call this an exact JP ROM emulator.

## Build

1. Obtain the pinned upstream source checkout; no bundled ROM, asset pack, music, or BPS download is required.
2. Run the upstream snesrev/zelda3 asset extractor against **your own** clean USA cartridge: `python assets/restool.py -r PATH/usa.sfc -e`. The output is zelda3_assets.dat.
3. Generate the personal JP-KR profile: `python native-wide/prepare_jpkr_assets.py --base PATH/zelda3_assets.dat --jp-rom PATH/jp-kr.sfc --output PATH/zelda3_jpkr.dat`.
4. Build the libretro core with `native-wide/build_native.py --upstream PATH/kr1 --out PATH/build --cc TARGET_GCC --sdl-include TARGET_SDL_INCLUDE --sdl-lib TARGET_SDL_LIB`. Windows adds `--windows`; ARM64 uses the firmware toolchain and SDL2. The build uses a generated source copy, never modifies the pinned source, and leaves original ROMs and SRAM unchanged.

For the experimental PortMaster-style launcher, place BananaZeldaNative.sh alongside a bananazelda-native folder containing the companion code. Put the local user-owned JP-KR cartridge at content/zelda.sfc, the locally generated asset pack at content/zelda3_jpkr.dat, and the ARM64 core at cores/bananazelda_native_libretro.so. The launcher verifies the Passion Pay layout and per-ROM JP-KR profile and uses an isolated native save folder. It starts the game directly. Automatic 4:3/16:9 selection uses panel geometry; ZELDA_NATIVE_VIEW may explicitly request 4:3, 5:3, or 16:9.

## Verification and limitations

- Windows: actual JP-KR native boots, Korean dialogue, Link movement, native 398x224 widescreen exterior, 256x224 mode, and 128 KiB WRAM/8 KiB SRAM.
- ARM64: cross-built against BananaOS Duo Lite's Buildroot toolchain; real ELF core under QEMU with firmware target libraries: 6093 frames, outdoor scene, non-black additional side content, movement, audio callback and SRAM data.
- Actual Duo Lite and RGDS firmware RetroArch headless processes under QEMU recognized the native core and returned WRAM via the same READ_CORE_MEMORY command used by the lower companion. The ARM64 core also passed the runtime smoke test using the RGDS userspace.
- Original JP-KR map extraction remains local; original non-native app tests pass.
- Physical Duo display boot and gameplay were reported by the owner; RGDS and sustained performance still require hardware validation. Test 6 physical feedback identified inventory text, F-chord tab switching, touch equip and exit latency bugs. JP-KR native immediate save/load is bound to profile and view; malformed state CRCs are rejected. Windows state restore and deterministic movement passed in all three view modes. The same 275497-byte state roundtrip, corruption rejection and real RetroArch SAVE_STATE / LOAD_STATE passed with both Duo Lite and RGDS target libraries under QEMU. Rewind and automatic resume remain disabled; normal in-game SRAM is separate from the existing emulated cartridge.
- Do not upload user ROMs, generated data, game screenshots, or saves to GitHub.

See original upstream source and licenses: [KR1](https://github.com/drillerboys-beep/zelda-alttp-3ds), [Zelda3](https://github.com/snesrev/zelda3), [libretro API header](https://github.com/libretro/RetroArch), and JP message-format reference [jpdasm](https://github.com/spannerisms/jpdasm). The JP converter and rendering glue were written for this project, using only the user's local patched cartridge for translation and graphics.

### Test 4: frontend screen compatibility
The native code retains USA layouts in title/file selection/copy/erase/name entry. Those specific modules now read a separate, locally extracted matching graphics bank from the user's USA ROM; every JP-KR graphics sheet remains in the first bank. The title and save-file menus are temporarily English rather than broken. JP-KR dialogue, Link assets and gameplay graphics remain from the Passion Pay ROM. This is not a complete JP-native UI port.

Duo Lite direct leased RetroArch now uses the stock firmware's GLES/KMS 1080x1920 rotation=1 and its separate Ozone/OSD portrait environment. The RG DS path is unchanged. Test 4 shares the known Test 3 profile's battery SRAM directory, but its save states use a separate full asset hash. In-game save remains the safest transfer method.

### Test 5: title merge and analog input
The fast scanline PPU loses most logo pixels at the intro fade/sword merge even with the USA-compatible UI bank and in 4:3. Use the engine's per-pixel reference renderer only in intro phases 5 and 6. Extend the matching solid backdrop into the wide margins without stretching the title. The normal gameplay renderer is unchanged. Local QA checks all 900 intro frames in each of the three view modes: other intro phases remain byte-identical, and the affected logo area stays visible throughout the previously broken interval.

The native launcher applies the firmware's left-stick-as-D-pad setting by default, and the native core independently supports raw left analog callbacks. Physical D-pad wins per axis; 40% deadzone; right analog unused. Test 5 uses the exact Test 4 data profile and the same save/state directories and serialization format.

### Test 6: Banana-style in-game settings and map cache
Tap and release F to open the lower-panel Banana menu; hold F and press R2 to toggle fast-forward without opening the menu. In Test 6, F+X and the quick-control Settings tile opened the same port-local menu (F+X is removed in Test 8). D-pad/touch navigate; B goes back, F/Start resume. The upper game is paused while the menu is open; Test 8 explicitly verifies resumption on closing. Pad capture lasts until menu input is released, and the original port retains both DRM panels. The menu offers save/load/slot, fast-forward, restart/quit confirmation, local screen filter/FPS/mute, screenshot and shortcuts. The 4:3/5:3/16:9/Auto ratio setting is saved to `banana-menu.json` and applied at the next launch; no global RetroArch or firmware configuration is changed. The Test 5 ROM/asset profile and save/state format are unchanged.

The map worker validates the JP-KR ROM once, caches a bounded number of decoded tilesets and current map textures, avoids copying whole ROM tails, renders only the necessary map size, and prepares nearby doors in the background. Existing `maps-z-3` data is reused. The visible room always has priority over queued lookahead; corrupted entries are regenerated individually. No ROM, save or map is uploaded.

The right stick switches the three lower tabs (map, items, settings) once per horizontal deflection using the stock RX/RY or Z/RZ evdev mapping and a recenter deadzone. It never changes Link's movement or selects tabs behind a modal menu.

Touch an acquired Y-usable item to equip it immediately. The companion reads the selected item and current inventory; only a dedicated versioned frontend mailbox is writable, never SRAM or the inventory. The native game validates exact current item ownership, variant, and safe gameplay state, then runs the engine's own HUD equip routine. Selected tiles have a yellow Y badge. Gear equipped automatically, unowned items, and the bottle count are read-only.

### Test 7: physical feedback fixes

- The previous profile combined USA inventory text tile indices with the JP-KR HUD font sheets. Extract all eight original Passion Pay inventory name, bottle, variant, glove and ability tables using addresses verified from the local ROM's indexed load instructions. The JP mirror variants include a second alternate entry. The additional font block is read only for this JP-KR profile; the dialogue atlas and all existing asset bytes remain unchanged. The original Korean label for Lamp is therefore restored from the user's patch, not a new translation. Local tests compare the real menu tilemap rows for 34 item/bottle states and glove/ability labels against the ROM. No original text table data is committed.
- The known exact HUD-only asset update retains Test 4–6's profile directory, state format/fingerprint and original SRAM alias. Same-view Test 6 states load in Test 7; different-ratio states remain incompatible. Use in-game save before changing ratio. Replace both the core and locally generated asset pack together.
- F capture release no longer synthesizes false right-stick navigation; F and its hotkey chords preserve the existing lower tab. An actual right-stick deflection still changes tabs.
- Equip uses the game's own item-switch gates and supports the real open inventory grid as well as ordinary gameplay. Passive gear and bottles retain their original interaction.
- Native exit pauses immediately, drains pending save/slot commands and sends the firmware's graceful termination signal before joining lower-screen workers. Both target RetroArch builds were tested with an isolated SRAM marker; clean process exit and the complete 8 KiB SRAM write were verified.

### Test 8: native-only notifications and verified F pause

- Test 7 inherited RetroArch notifications from the firmware because the port passed top_messages=True. The actual Duo GL2 firmware applies its OSD portrait transformation to plain text and message queues, not the pause/status indicators. Native launch now unconditionally disables the frontend font, widgets, message backgrounds, load animation, notification categories, screenshot flash and frontend counters, including when the global config enables them. The existing game viewport/rotation and system-wide firmware config are untouched. The settings FPS option instead samples actual native core frames and displays the measurement in the lower companion header.
- F alone opens/closes the Banana menu. Legacy native F+B (pause), F+Y (FPS), F+X (menu) and F+Down bindings are absent; the non-native SNES port keeps its own bindings. Closing the menu resumes the core rather than trusting a cached pause toggle. A read-only 24-bit native frame heartbeat in the existing isolated mailbox verifies pause/resume and permits one retry when an edge-triggered command was lost. It is not stored in states or SRAM.
- Both actual target firmware RetroArch builds under QEMU loaded the generated notification overrides against an intentionally enabled base config, confirmed native frame counts stopped/resumed for the first F cycle, recovered a deliberately dropped resume and initial pre-paused state, and showed no action for the retired chords. Same asset, save format and state directories as Test 7. Physical LCD appearance and button behavior remain to be confirmed by the owner.
