"""RetroArch, run by the companion: started on the leased top screen, then driven through its
stdin commands (memory, states, shaders, speed)."""
import os
import queue
import re
import shutil
import subprocess
import threading
import time

from . import border, game

CORES = ("bananasnes", "snes9x2010")
CORE_DIRS = ("/data/retroarch/cores", "/usr/lib/libretro")
SHADERS = "/usr/share/libretro/shaders/glsl"
SHIM = "/usr/lib/banana/banana-leaseshim.so"
CFG = "/data/retroarch/retroarch.cfg"
# name, preset (under SHADERS); shown when the file is there
SHADER_LIST = [
    ("LCD grid", "handheld/zfast-lcd.glslp"), ("LCD 3x", "handheld/lcd3x.glslp"),
    ("LCD grid, soft", "handheld/lcd-grid-v2.glslp"), ("Dot matrix", "handheld/dot.glslp"),
    ("CRT", "crt/zfast-crt.glslp"), ("CRT, sharp", "crt/crt-pi.glslp"), ("CRT, curved", "crt/crt-easymode.glslp"),
    ("Scanlines", "scanlines/scanline.glslp"), ("Sharp bilinear", "interpolation/sharp-bilinear-simple.glslp"),
    ("Smooth pixels", "xbr/super-xbr-fast.glslp"), ("ScaleFX", "scalefx/scalefx.glslp")]

# RetroArch's hotkeys, by their names in its settings
RA_HOTKEYS = (
    "enable_hotkey", "exit_emulator", "menu_toggle", "fps_toggle", "load_state", "save_state", "state_slot_increase",
    "state_slot_decrease", "rewind", "toggle_fast_forward", "hold_fast_forward", "toggle_slowmotion",
    "hold_slowmotion", "pause_toggle", "frame_advance", "reset", "screenshot", "audio_mute", "shader_toggle",
    "shader_next", "shader_prev", "close_content")

# Both BananaOS firmware RetroArch builds expose these v1.22.2 notification
# settings. The global font flag also prevents graphics widget initialization;
# disabling a single message category cannot suppress the paused indicator.
NATIVE_SILENT_OSD = {k:"false" for k in (
    "video_font_enable","menu_enable_widgets","video_msg_bgcolor_enable",
    "fps_show","framecount_show","memory_show","statistics_show",
    "menu_show_load_content_animation",
    "notification_show_autoconfig","notification_show_autoconfig_fails",
    "notification_show_cheats_applied","notification_show_patch_applied",
    "notification_show_remap_load","notification_show_config_override_load",
    "notification_show_set_initial_disk","notification_show_disk_control",
    "notification_show_save_state","notification_show_fast_forward",
    "notification_show_screenshot","notification_show_refresh_rate",
    "notification_show_netplay_extra","notification_show_when_menu_is_alive")}
NATIVE_SILENT_OSD["notification_show_screenshot_flash"]="0"

STOCK = """#if defined(VERTEX)
#if __VERSION__ >= 130
#define COMPAT_VARYING out
#define COMPAT_ATTRIBUTE in
#else
#define COMPAT_VARYING varying
#define COMPAT_ATTRIBUTE attribute
#endif
COMPAT_ATTRIBUTE vec4 VertexCoord;
COMPAT_ATTRIBUTE vec4 TexCoord;
COMPAT_VARYING vec2 uv;
uniform mat4 MVPMatrix;
void main() { gl_Position = MVPMatrix * VertexCoord; uv = TexCoord.xy; }
#elif defined(FRAGMENT)
#ifdef GL_ES
precision mediump float;
#endif
#if __VERSION__ >= 130
#define COMPAT_VARYING in
#define COMPAT_TEXTURE texture
out vec4 FragColor;
#else
#define COMPAT_VARYING varying
#define COMPAT_TEXTURE texture2D
#define FragColor gl_FragColor
#endif
COMPAT_VARYING vec2 uv;
uniform sampler2D Texture;
void main() { FragColor = vec4(COMPAT_TEXTURE(Texture, uv).rgb, 1.0); }
#endif
"""


class EmuError(Exception):
    pass


def shaders():
    out = [("None", "")]
    for name, path in SHADER_LIST:
        full = os.path.join(SHADERS, path)
        if os.path.exists(full):
            out.append((name, full))
    return out


def find_core():
    for name in CORES:
        for d in CORE_DIRS:
            p = os.path.join(d, name + "_libretro.so")
            if os.path.exists(p):
                return p
    return None


def bound_hotkeys(path):
    """Every other hotkey with a button in RetroArch's own settings: without a hotkey button it would
    work on a plain press"""
    try:
        with open(path, encoding="utf-8", errors="replace") as f:
            found = re.findall(r'^(input_(?!player\d)\w+_(?:btn|axis))\s*=\s*"(?!nul")[^"]+"', f.read(), re.M)
    except OSError:
        return []
    return found


def pad_profile(dest, src=None):
    """The device's own pad profile without RetroArch's hotkeys: the companion does those. No hotkey
    button either: while one is held RetroArch reads no commands (input_driver_poll returns early), so
    nothing would happen until it is let go. device.Input keeps those presses from the game instead."""
    generic = src is not None
    src = src or "/usr/share/libretro/autoconfig"
    try:
        if generic:raise OSError()
        board = subprocess.run(["/usr/libexec/banana/board"], stdout=subprocess.PIPE, timeout=5).stdout
        if board.strip() == b"rgds-plus" and os.path.isdir(src + "-one-stick"):
            src += "-one-stick"
    except (OSError, subprocess.SubprocessError):
        pass
    if not os.path.isdir(src):
        return None
    shutil.rmtree(dest, ignore_errors=True)
    shutil.copytree(src, dest, copy_function=shutil.copyfile)
    drop = tuple("input_" + k for k in RA_HOTKEYS)
    for base, _, files in os.walk(dest):
        for f in files:
            if (generic and f.endswith(".cfg")) or "retrogame_joypad" in f:
                p = os.path.join(base, f)
                with open(p, encoding="utf-8", errors="replace") as h:
                    lines = [l for l in h if not l.startswith(drop)]
                with open(p, "w", encoding="utf-8") as h:
                    h.writelines(lines)
    return dest


class Emulator:
    """One running game. on_exit() is called from a thread when it ends."""

    def __init__(self, command=None):
        self.command = command          # tests and the simulator: another program in RetroArch's place
        self.proc = None
        self.lock = threading.RLock()   # one question to RetroArch at a time
        self.write_lock = threading.Lock()
        self.replies = queue.SimpleQueue()
        self.held = set()
        self.holding = threading.Event()        # something is held: _hold() needn't look for it all the time
        self.wram = self.sram = None
        self.slot = 0                   # the one chosen; RetroArch's own (at) is stepped after it
        self.at = 0
        self.keys = queue.SimpleQueue()       # key presses, sent one after another by one thread
        self.fast = self.paused = False
        self.quiet_until = 0.0          # no mailbox work before this: a state is loading, or the game rewinds
        self.loads, self.loaded_at = 0, -9.0    # states loaded so far, and when the last one was
        self.tuner = None               # music.Tuner, while a pack plays
        self.on_exit = lambda: None
        self.log = None
        self.native_state_dir = None
        self.native_state_stem = None
        self.pending_save = None

    # -- life ------------------------------------------------------------

    @property
    def running(self):
        return self.proc is not None and self.proc.poll() is None

    def start(self, rom, folder, options, lease_fd=None):
        """folder: where this game's config, saves and states live"""
        for d in ("saves", "states", "screenshots"):
            os.makedirs(os.path.join(folder, d), exist_ok=True)
        save_dir = options.get("save_dir") or (folder + "/saves")
        os.makedirs(save_dir, exist_ok=True)
        stock = os.path.join(folder, "none.glsl")
        with open(stock, "w") as f:
            f.write(STOCK)
        with open(os.path.join(folder, "none.glslp"), "w") as f:
            f.write('shaders = "1"\nshader0 = "none.glsl"\nfilter_linear0 = "false"\n')
        self.none = os.path.join(folder, "none.glslp")
        cfg = {
            "stdin_cmd_enable": "true", "config_save_on_exit": "false", "video_monitor_index": "1",
            "savefile_directory": save_dir, "savestate_directory": folder + "/states",
            "screenshot_directory": folder + "/screenshots",
            "sort_savefiles_enable": "false", "sort_savestates_enable": "false",
            "sort_savefiles_by_content_enable": "false", "sort_savestates_by_content_enable": "false",
            "savefiles_in_content_dir": "false", "savestates_in_content_dir": "false",
            "state_slot": "0", "savestate_auto_index": "false", "savestate_file_compression": "true",
            "savestate_auto_save": _b(options.get("resume")), "savestate_auto_load":
                _b(options.get("resume") and not options.get("anew")),
            "rewind_enable": _b(options.get("rewind")), "rewind_buffer_size": "67108864", "rewind_granularity": "2",
            "fastforward_ratio": str(options.get("ff_speed", "0")) + ".0",
            "video_shader_enable": "true", "auto_shaders_enable": "false", "autosave_interval": "15",
            "quit_press_twice": "false", "cheevos_enable": "false", "netplay_public_announce": "false",
            "network_cmd_enable": "false", "pause_nonactive": "false", "video_scale_integer":
                _b(options.get("integer")), "auto_overrides_enable": "false", "auto_remaps_enable": "false"}
        compositor = os.environ.get("ZELDA_DISPLAY_BACKEND") == "wayland"
        base_cfg = os.environ.get("ZELDA_RETROARCH_CONFIG", "") if compositor else CFG
        if compositor:
            cfg.update(video_context_driver="wayland", video_driver="gl", video_fullscreen="true",
                       video_windowed_fullscreen="true", video_fullscreen_x="0", video_fullscreen_y="0",
                       video_rotation="0", video_monitor_index=str(options.get("top_monitor", 1)),
                       input_driver="udev", input_joypad_driver="udev")
        # The Duo firmware's normal launcher supplies these exact hardware
        # settings and the matching menu/OSD transforms. A direct leased
        # RetroArch process must receive them too, not inherit the saved card
        # rotation. RG DS and other devices keep their previous settings.
        duo_portrait = (not compositor and options.get("native_core") and
                        os.environ.get("BANANA_TOP_ROTATION") == "270" and
                        os.environ.get("BANANA_TOP") == "DSI-1" and
                        os.environ.get("BANANA_BOTTOM") == "DP-1")
        if duo_portrait:
            cfg.update(video_driver="gl", video_context_driver="kms",
                       video_fullscreen="true", video_fullscreen_x="1080",
                       video_fullscreen_y="1920", video_rotation="1",
                       video_gpu_screenshot="false", input_driver="sdl2",
                       input_joypad_driver="sdl2")
        self.native_menu = bool(options.get("native_core"))
        self.native_state_dir = os.path.join(folder,"states")
        self.native_state_stem = os.path.splitext(os.path.basename(rom))[0]
        self.pending_save = None
        if self.native_menu:
            opt_path = os.path.join(folder, "native-options.cfg")
            with open(opt_path, "w") as f:
                f.write('bananazelda_native_view = "%s"\n' % options.get("native_view", "16:9"))
            cfg.update(savestate_auto_save="false", savestate_auto_load="false", rewind_enable="false",
                       video_scale_integer="false", aspect_ratio_index="22", video_shader_enable="false",
                       core_options_path=opt_path, input_player1_analog_dpad_mode="1",
                       input_menu_toggle="nul", input_menu_toggle_mbtn="nul", input_menu_toggle_gamepad_combo="0",
                       audio_mute_enable=_b(options.get("native_muted")), input_pause_toggle="nul", input_fps_toggle="nul")
            shader = options.get("native_shader")
            if shader and shader in [p for _,p in shaders()]:
                cfg.update(video_shader_enable="true",video_shader=shader)
        if options.get("integer") and options.get("border"):        # (its file, and the panel's size)
            cfg.update(border.settings(*options["border"]))
        # the hotkeys are the companion's: one bound in RetroArch's own settings too would work twice
        # (fast forward switched on and off again by one press)
        cfg.update({"input_%s_%s" % (k, how): "nul" for k in RA_HOTKEYS for how in ("btn", "axis")})
        cfg.update({k: "nul" for k in bound_hotkeys(base_cfg)})
        # nothing is written over the game: the companion says it all. RetroArch can leave out only some of it (not
        # that it rewinds, nor the slot), so its letters go altogether, with the frame counter
        if self.native_menu:
            # Always own notifications on the companion panel, even if the
            # system config enables them or native FPS has been requested.
            cfg.update(NATIVE_SILENT_OSD)
        elif not options.get("top_messages"):
            cfg.update(video_font_enable="false", menu_enable_widgets="false", fps_show="false")
        profile = None
        if self.command is None:
            if compositor:
                src=os.environ.get("ZELDA_RA_AUTOCONFIG")
                if src and os.path.isdir(src):profile=pad_profile(os.path.join(folder,"autoconfig"),src)
            else:
                profile = pad_profile(os.path.join(folder, "autoconfig"))
        if profile:
            cfg["joypad_autoconfig_dir"] = profile
        elif compositor:
            # SDL mapping was provided by PortMaster when no udev profiles exist.
            cfg["input_joypad_driver"] = "sdl2"
        path = os.path.join(folder, "companion.cfg")
        with open(path, "w") as f:
            f.writelines('%s = "%s"\n' % kv for kv in cfg.items())
        env = dict(os.environ)
        if duo_portrait:
            for k in ("EGL_PLATFORM", "SDL_VIDEODRIVER", "SDL_BANANA_PANELS", "SDL_BANANA_READBACK",
                      "BANANA_RA_VULKAN_LEASE_ONLY", "VK_DRIVER_FILES", "VK_ICD_FILENAMES",
                      "VK_ADD_DRIVER_FILES", "VK_LOADER_DRIVERS_SELECT", "VK_LOADER_DRIVERS_DISABLE",
                      "VK_LAYER_PATH", "VK_ADD_LAYER_PATH"):
                env.pop(k, None)
            env.update(BANANA_NATIVE_MENU_ROTATION="1", BANANA_DUO_OZONE_PORTRAIT_TRIAL="1",
                       BANANA_DUO_OSD_PORTRAIT="1",
                       SDL_GAMECONTROLLERCONFIG_FILE="/usr/share/banana/portmaster/gamecontrollerdb-duolite.txt")
            try:
                with open(env["SDL_GAMECONTROLLERCONFIG_FILE"]) as f:
                    env["SDL_GAMECONTROLLERCONFIG"] = f.read()
            except OSError:
                pass
            print("BananaZelda RetroArch: Duo portrait GLES/KMS, native frontend OSD suppressed", flush=True)
        if self.command is None:
            core = options.get("native_core") or find_core()
            if options.get("native_core") and not os.path.isfile(core):
                raise EmuError("Native core not found")
            if not core:
                raise EmuError("BananaSNES isn't in this Banana OS image")
            args = [os.environ.get("ZELDA_RETROARCH","retroarch") if compositor else "retroarch"] + (["--verbose"] if options.get("native_core") else [])
            if os.path.exists(base_cfg):
                args += ["--config", base_cfg]
            args += ["--appendconfig", path, "-L", core, rom]
            if not compositor:
                env.update(HOME="/data/retroarch", XDG_CONFIG_HOME="/data/retroarch")
            if lease_fd is not None and not compositor:
                env.update(BANANA_DRM_LEASE_FD=str(lease_fd), LD_PRELOAD=SHIM)
        else:
            args = list(self.command) + [rom, path]
        self.log = open(os.path.join(folder, "retroarch.log"), "wb")
        try:
            self.proc = subprocess.Popen(args, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=self.log,
                                         env=env, pass_fds=() if lease_fd is None else (lease_fd,))
        except OSError as e:
            self.log.close()
            raise EmuError("RetroArch didn't start: %s" % e.strerror)
        self.slot, self.at, self.fast, self.paused, self.wram, self.sram = 0, 0, False, False, None, None
        self.held.clear()
        self.replies = queue.SimpleQueue()
        self.keys = queue.SimpleQueue()
        threading.Thread(target=self._press, args=(self.proc, self.keys), daemon=True).start()
        threading.Thread(target=self._read, args=(self.proc, self.replies), daemon=True).start()
        threading.Thread(target=self._hold, args=(self.proc,), daemon=True).start()

    def _read(self, proc, replies):
        for line in iter(proc.stdout.readline, b""):
            replies.put(line.decode("utf-8", "replace").strip())
        proc.wait()
        replies.put(None)
        self.log.close()
        proc.stdout.close()
        with self.write_lock:
            try:
                proc.stdin.close()
            except OSError:         # (what was still to be written has nowhere to go)
                pass
        self.on_exit()

    def _press(self, proc, keys):
        # one press a frame, in the order asked for, and never two threads stepping the slot at once
        while proc.poll() is None:
            try:
                key, slot = keys.get(timeout=0.5)
            except queue.Empty:
                continue
            if isinstance(key,threading.Event):
                key.set();continue
            while slot is not None and self.at != slot and proc.poll() is None:
                # (RetroArch has no "go to slot n")
                up = slot > self.at
                self.send("STATE_SLOT_PLUS" if up else "STATE_SLOT_MINUS")
                self.at += 1 if up else -1
                time.sleep(0.05)
            if key and key.startswith("LOAD_STATE"):
                self.pending_save=None
                self.quiet_until = time.monotonic() + 1.5
                with self.lock:             # not in the middle of a mailbox exchange
                    self.send(key)
                self.loaded_at = time.monotonic()
                self.loads += 1
                self.quiet_until = self.loaded_at + 1.0
            elif key:
                if key=="RESET":self.pending_save=None
                if key=="SAVE_STATE" and getattr(self,"native_menu",False):
                    path=os.path.join(self.native_state_dir,self.native_state_stem+".state"+(str(self.at) if self.at else "")) if self.native_state_dir else None
                    self.pending_save=(path,self._state_stamp(path),time.monotonic())
                self.send(key)
            time.sleep(0.05 if key else 0)

    def _hold(self, proc):
        # a key command lasts one frame's poll: a held one is sent again and again
        while proc.poll() is None:
            if self.held:
                for k in list(self.held):
                    self.send(k)
                if "REWIND" in self.held:
                    self.quiet_until = time.monotonic() + 0.7
                time.sleep(0.008)
            else:
                self.holding.clear()
                if not self.held:               # (else it came just before)
                    self.holding.wait(0.5)

    def stop(self, wait=8.0):
        proc = self.proc
        if proc is None or proc.poll() is not None:
            return
        self.held.clear()
        if getattr(self,"native_menu",False):
            started=time.monotonic()
            # An open menu is already paused. Never resume it to quit.
            # Do not take the monitor lock. The firmware handles pause via
            # stdin, but its QUIT command can be ignored while paused.
            if not self.paused:
                self.paused=self.send("PAUSE_TOGGLE")
            # Preserve a prior explicitly requested save/slot command. The
            # queue's barrier means it has reached the frontend, not merely
            # that the UI has enqueued it. No new UI commands after quit.
            barrier=threading.Event();self.keys.put((barrier,None))
            barrier.wait(.65)
            # A command reaching stdin is not proof its save task ran. Wait
            # only when an explicit recent save is still unconfirmed.
            pending=self.pending_save
            if pending and pending[0]:
                path,previous,sent=pending
                deadline=min(sent+2.5,time.monotonic()+2.0)
                retried=False
                while proc.poll() is None and time.monotonic()<deadline:
                    if path and self._state_stamp(path) not in (None,previous):break
                    # The original command may have been coalesced with a
                    # simultaneous pause. Retry once, on the frozen frame.
                    if not retried and time.monotonic()-sent>=.40:
                        target=os.path.join(self.native_state_dir,self.native_state_stem+".state"+(str(self.at) if self.at else ""))
                        # Never retry a save into a subsequently selected slot.
                        if target==path:self.send("SAVE_STATE")
                        retried=True
                    time.sleep(.03)
                if path and self._state_stamp(path) in (None,previous):
                    print("BananaZelda exit: explicit state save not confirmed",flush=True)
            # The exact firmware RA catches SIGTERM, runs its normal exit
            # path and flushes SRAM. A verified direct signal avoids the
            # otherwise unnecessary eight-second stdin QUIT timeout.
            if proc.poll() is None:proc.terminate()
            print("BananaZelda exit: graceful SIGTERM %.3fs"%(time.monotonic()-started),flush=True)
            try:
                proc.wait(min(wait,3.0))
            except subprocess.TimeoutExpired:
                print("BananaZelda exit: waiting for orderly save flush",flush=True)
                try:proc.wait(3.0)
                except subprocess.TimeoutExpired:
                    # Never report an orderly exit or force-kill unflushed
                    # user SRAM. Keep the original save recovery semantics.
                    print("BananaZelda exit: frontend did not finish orderly shutdown",flush=True)
                    raise EmuError("frontend did not finish orderly shutdown")
            print("BananaZelda exit: frontend finished %.3fs rc=%s"%(time.monotonic()-started,proc.returncode),flush=True)
            return
        if self.paused:
            self.send("PAUSE_TOGGLE")
            time.sleep(0.05)
        self.send("QUIT")
        for step in (lambda: None, proc.terminate, proc.kill):
            step()
            try:
                proc.wait(wait)
                return
            except subprocess.TimeoutExpired:
                wait = 3.0

    @staticmethod
    def _state_stamp(path):
        try:
            st=os.stat(path)
            return (st.st_mtime_ns,st.st_size) if st.st_size else None
        except (OSError,TypeError):return None

    # -- commands --------------------------------------------------------

    def send(self, line):
        proc = self.proc
        if proc is None:
            return False
        try:
            with self.write_lock:
                proc.stdin.write(line.encode() + b"\n")
                proc.stdin.flush()
            return True
        except (OSError, ValueError):
            return False

    def press(self, key, slot=None):
        """soon, without waiting for it; with a slot, once RetroArch is on that one"""
        self.keys.put((key, slot))

    def ask(self, line, word, timeout=1.0):
        return self._ask(line, [word], timeout)[0]

    def _ask(self, line, words, timeout=1.0):
        """lines sent at once, which RetroArch answers in one go between two frames"""
        out = []
        with self.lock:
            if not self.running:
                raise EmuError("no game")
            while True:                 # answers nobody waited for
                try:
                    self.replies.get_nowait()
                except queue.Empty:
                    break
            if not self.send(line):
                raise EmuError("no game")
            end = time.monotonic() + timeout
            while True:
                left = end - time.monotonic()
                if left <= 0:
                    raise EmuError("no answer")
                try:
                    r = self.replies.get(timeout=left)
                except queue.Empty:
                    raise EmuError("no answer")
                if r is None:
                    raise EmuError("no game")
                # LOAD_STATE_SLOT in these firmware builds echoes without a
                # newline. A following memory reply may share that same line.
                prefix=words[len(out)]
                if prefix.startswith("READ_CORE_MEMORY ") and r.startswith("LOAD_STATE_SLOT ") and prefix in r:
                    r=r[r.index(prefix):]
                if r.startswith(prefix):
                    out.append(r[len(words[len(out)]):].split())
                    if len(out) == len(words):
                        return out

    def read(self, addr, n):
        out = b""
        while len(out) < n:
            size = min(512, n - len(out))
            at = addr + len(out)
            r = self.ask("READ_CORE_MEMORY %x %d" % (at, size), "READ_CORE_MEMORY %x " % at)
            if not r or r[0] == "-1" or len(r) != size:
                raise EmuError("memory %x can't be read" % at)
            out += _bytes(r)
        return out

    def read_all(self, parts):
        """several short ones at once: [(address, bytes)] -> {(address, bytes): data}"""
        got = self._ask("\n".join("READ_CORE_MEMORY %x %d" % p for p in parts),
                        ["READ_CORE_MEMORY %x " % p[0] for p in parts])
        if any(len(r) != p[1] for r, p in zip(got, parts)):
            raise EmuError("memory can't be read")
        return {p: _bytes(r) for p, r in zip(parts, got)}

    def write(self, addr, data):
        for i in range(0, len(data), 512):
            part = data[i:i + 512]
            r = self.ask("WRITE_CORE_MEMORY %x %s" % (addr + i, " ".join("%02X" % b for b in part)),
                         "WRITE_CORE_MEMORY %x " % (addr + i))
            if not r or r[0] != str(len(part)):
                raise EmuError("memory %x can't be written" % (addr + i))

    # -- the console's memory, whichever way the core lays it out ---------

    def find_memory(self):
        """True once the core answers. BananaSNES has the save RAM at $1000000, Snes9x 2010 on the
        console's own bus ($A0-$A3:6000)."""
        if self.sram is not None:
            return True
        for sram in ("flat", "bus"):
            try:
                self.read(0x7E0000, 2)
                self.read(0x1000000 + 0x46A0 if sram == "flat" else 0xA266A0, 2)
            except EmuError:
                continue
            self.sram = sram
            return True
        return False

    def sram_parts(self, off, n):
        while n > 0:
            size = n if self.sram == "flat" else min(n, 0x2000 - (off & 0x1FFF))
            yield (0x1000000 + off if self.sram == "flat" else
                   0xA06000 + ((off >> 13) << 16) + (off & 0x1FFF)), size
            off += size
            n -= size

    def read_sram(self, off, n):
        return b"".join(self.read(a, s) for a, s in self.sram_parts(off, n))

    def write_sram(self, off, data):
        at = 0
        for a, s in self.sram_parts(off, len(data)):
            self.write(a, data[at:at + s])
            at += s

    def memory(self):
        return game.Memory(self.read, self.read_sram)

    # -- what the panel and the hotkeys do -------------------------------

    def save_state(self):
        self.press("SAVE_STATE", self.slot)

    def load_state(self, slot=None):
        self.quiet_until = time.monotonic() + 1.5
        self.press("LOAD_STATE_SLOT %d" % (self.slot if slot is None else slot))    # after a save still to come

    @property
    def fresh(self):
        """whether a state was loaded just now: all that only looks at the game looks again at once, paused or not"""
        return time.monotonic() - self.loaded_at < 1.5

    def set_slot(self, slot):
        self.slot = slot % 10
        self.press(None, self.slot)

    def hold(self, key, down):
        if down:
            self.held.add(key)
            self.holding.set()
        else:
            self.held.discard(key)

    def toggle_fast(self, on=None):
        if on is None or on != self.fast:
            self.press("FAST_FORWARD")
            self.fast = not self.fast

    def set_paused(self, wanted):
        """Set and verify actual core pause, rather than shadow toggles.
        GET_STATUS is unsafe on the target firmware, so use the core's
        independent heartbeat in the read-only notification mailbox."""
        # Before resuming, finish queued slot/save/load/reset commands on the
        # same stdin stream; no snapshot command can run after resume merely
        # because the player hit A twice quickly. Never hold the read lock
        # while waiting (LOAD_STATE itself takes it).
        if not wanted and self.running:
            barrier=threading.Event();self.keys.put((barrier,None))
            if not barrier.wait(2.0):raise EmuError("menu command queue busy")
        with self.lock:
            previous=self._native_paused()
            actual=previous
            for _ in range(2):
                if actual==bool(wanted):break
                if not self.running or not self.send("PAUSE_TOGGLE"):
                    raise EmuError("pause command failed")
                # Let the frontend poll and release the edge-triggered
                # command before testing or making at most one retry.
                time.sleep(.12)
                actual=self._native_paused()
            self.paused=actual
            print("BananaZelda pause: requested=%s previous=%s actual=%s"%(bool(wanted),previous,actual),flush=True)
            if actual!=bool(wanted):raise EmuError("pause transition not verified")
            return previous

    def _native_paused(self):
        def frame():
            data=self.read(0x1100000,16)
            if len(data)!=16 or data[:5]!=b"BZIT\x01":
                raise EmuError("native heartbeat unavailable")
            return int.from_bytes(data[13:16],"little")
        first=frame()
        for _ in range(3):
            time.sleep(.10)
            if frame()!=first:return False
        return True

    def toggle_pause(self):
        if getattr(self,"native_menu",False):
            self.set_paused(not self.paused)
        else:
            self.press("PAUSE_TOGGLE")
            self.paused = not self.paused

    def reset(self):
        self.quiet_until = time.monotonic() + 1.0
        self.press("RESET")

    def set_shader(self, path):
        self.send("SET_SHADER " + (path or self.none))

    def message(self, text):
        self.send("SHOW_MSG " + " ".join(text.split()))


def _bytes(words):
    try:
        return bytes.fromhex(" ".join(words))
    except ValueError:                          # (not two digits each)
        return bytes(int(x, 16) for x in words)


def _b(v):
    return "true" if v else "false"


def rests(folder, rom):
    """whether the state is there that a game goes on from"""
    return os.path.exists(os.path.join(folder, "states", os.path.splitext(os.path.basename(rom))[0] + ".state.auto"))


def state_files(folder, rom):
    """{slot: when it was saved} for the ten slots"""
    base = os.path.join(folder, "states", os.path.splitext(os.path.basename(rom))[0] + ".state")
    out = {}
    for n in range(10):
        try:
            out[n] = os.path.getmtime(base + (str(n) if n else ""))
        except OSError:
            pass
    return out
