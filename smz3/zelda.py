"""Zelda-only companion: one normal cartridge, no seed, network or SRAM writes."""
import argparse
import os
from pathlib import Path
import signal
import struct
import sys
import threading
import time
import traceback

from . import bananamenu, emu, hotkeys, icons, ui, zelda_rom, zelda_items, native_msu
from .zelda_mapcache import MapCache, create_map

DATA = "/data/zelda-companion"
READS = ((0x7E0010, 0x92), (0x7E010C, 3), (0x7EF340, 0x50))
ITEMS = (
    ("sword", "검", 0x59, ("sword1", "sword2", "sword3", "sword4")),
    ("shield", "방패", 0x5A, ("shield1", "shield2", "shield3")),
    ("mail", "갑옷", 0x5B, ("mail1", "mail2")),
    ("bow", "활", 0x40, ("bow", "bow2")),
    ("boom", "부메랑", 0x41, ("boom1", "boom2")),
    ("hookshot", "훅샷", 0x42, ("hookshot",)),
    ("bombs", "폭탄", 0x43, ()),
    ("mushroom", "버섯", 0x44, ("mushroom",)),
    ("powder", "마법 가루", 0x44, ("powder",)),
    ("firerod", "파이어 로드", 0x45, ("firerod",)),
    ("icerod", "아이스 로드", 0x46, ("icerod",)),
    ("bombos", "봄보스", 0x47, ("bombos",)),
    ("ether", "에테르", 0x48, ("ether",)),
    ("quake", "퀘이크", 0x49, ("quake",)),
    ("lamp", "램프", 0x4A, ("lamp",)),
    ("hammer", "해머", 0x4B, ("hammer",)),
    ("shovel", "삽", 0x4C, ("shovel",)),
    ("flute", "피리", 0x4C, ("flute",)),
    ("net", "잠자리채", 0x4D, ("net",)),
    ("book", "책", 0x4E, ("book",)),
    ("somaria", "소마리아", 0x50, ("somaria",)),
    ("byrna", "바이나", 0x51, ("byrna",)),
    ("cape", "망토", 0x52, ("cape",)),
    ("mirror", "거울", 0x53, ("mirror",)),
    ("glove", "장갑", 0x54, ("glove1", "glove2")),
    ("boots", "페가수스 신발", 0x55, ("boots",)),
    ("flippers", "물갈퀴", 0x56, ("flippers",)),
    ("pearl", "문 펄", 0x57, ("pearl",)),
)


def set_fonts():
    root = Path(ui.HERE) / "fonts"
    for bold, fname in ((0, "NanumGothic-Regular.ttf"), (1, "NanumGothic-Bold.ttf")):
        path = root / fname
        if not path.is_file():
            raise RuntimeError("Missing Korean font: " + fname)
        ui.FONTS[bold] = str(path)
    ui._metrics.clear()
    ui.width.cache_clear()


def roots():
    out = ["/data/roms/snes", "/data/roms/sfc", "/data/roms/snesh"]
    try:
        second = Path("/run/banana/sd2/roms").read_text().strip()
        if second:
            out += [second + "/snes", second + "/sfc", second + "/snesh"]
    except OSError:
        pass
    return out


def parse_snapshot(parts):
    b, ctl, z = (parts[p] for p in READS)
    module = b[0]
    word = lambda a: struct.unpack_from("<H", b, a - 0x10)[0]
    x, y = word(0x22), word(0x20)
    menu = module == 0x0E
    if menu:
        module = ctl[0]
    elif module == 0x10:
        module = 0x07 if b[0x0B] else 0x09
    pos = None
    playing = module in (7, 9, 11, 15, 21)
    if module == 7 and b[0x0B]:
        room = word(0xA0) & 0x1FF
        if menu or not b[1] or (y >> 9) * 16 + (x >> 9) == room:
            pos = ("r%03x" % room, (x & 511) / 8 + 1, (y & 511) / 8 + 1.5)
    elif module in (9, 11, 21) and not b[0x0B]:
        area = b[0x7A]
        if area < 0x80:
            pos = ("z%d" % (area >> 6 & 1), min(x / 16 + .5, 256) + 4,
                   min(y / 16 + .75, 256) + 4)
        elif area <= 0x82:
            if area == 0x80:
                xx, yy = (181, 178) if (x & 511) >= 256 else (10, 12)
            else:
                xx, yy = 247, 37
            pos = ("z0", xx + 4, yy + 4)
    if not playing:
        return {"pos": None, "items": None, "playing": False,"module":b[0],"submodule":b[1]}
    val = lambda a: z[a - 0x40]
    items = {key: val(a) for key, _, a, _ in ITEMS}
    items["mushroom"] = int(val(0x44) == 1)
    items["powder"] = int(val(0x44) == 2)
    items["shovel"] = int(val(0x4C) == 1)
    items["flute"] = int(val(0x4C) >= 2)
    items["bow"] = 2 if val(0x40) >= 3 else int(bool(val(0x40)))
    items["mirror"] = int(val(0x53) >= 2)
    items["sword"] = min(val(0x59), 4)
    items["hearts"] = val(0x6D) / 8
    items["max_hearts"] = val(0x6C) / 8
    items["bottle"] = sum(bool(val(0x5C+i)) for i in range(4))
    items["rupees"] = struct.unpack_from("<H", z, 0x62 - 0x40)[0]
    items["pendants"] = (val(0x74) & 7).bit_count()
    items["crystals"] = (val(0x7A) & 0x7F).bit_count()
    return {"pos": pos, "items": items, "playing": True,"module":b[0],"submodule":b[1],
            "inventory_raw": bytes(z[:20]), "equip_ready": (b[0] in (7,9,11) and b[1]==0) or (b[0]==14 and b[1]==1 and ctl[0] in (7,9,11))}


SELECTED_ITEM_READ=(0x7E0202,1)
NATIVE_FRAME_READ=(0x110000D,3)

class FrameRate:
    """Actual native simulation frames per second; no RA overlay/font needed."""
    def __init__(self):self.reset()
    def reset(self):
        self.base=None;self.value=None
    def sample(self,ticks,now):
        if ticks is None:
            self.reset();return None
        base=self.base
        if base is None:
            self.base=(ticks,now);return None
        start,t=base;dt=now-t
        if dt<0 or dt>2.5:
            self.reset();self.base=(ticks,now);return None
        if dt>=.75:
            frames=(ticks-start)&0xffffff
            self.value=round(frames/dt) if frames<=dt*1000 else None
            self.base=(ticks,now)
        return self.value

def read_snapshot(emulator, native=False, measure_fps=False):
    requests=READS+(SELECTED_ITEM_READ,) if native else READS
    if native and measure_fps:requests+=(NATIVE_FRAME_READ,)
    parts=emulator.read_all(requests)
    snap=parse_snapshot(parts)
    if native:snap["selected_item"]=parts.get(SELECTED_ITEM_READ,b"\0")[0]
    if native and measure_fps:
        ticks=parts.get(NATIVE_FRAME_READ)
        if ticks is not None and len(ticks)==3:snap["frame_ticks"]=int.from_bytes(ticks,"little")
    return snap


class Companion:
    def __init__(self, backend, emulator, rom_path, folder, native_assets=None, native_core=None, native_view="auto", native_save_dir=None):
        self.backend, self.emu = backend, emulator
        self.rom_path, self.folder = rom_path, folder
        self.native_assets, self.native_core = native_assets, native_core
        self.native_view = native_view
        self.native_save_dir = native_save_dir
        self.quit = False
        self.tab = 0
        self.mode = "auto"
        self.pos = None
        self.items = None
        self.status = "게임 시작 중"
        self.snapshot = None
        self.frame_rate=FrameRate()
        self.stop_reading = threading.Event()
        self.thread = None
        self.cache = MapCache(backend, rom_path, folder)
        self.hotkeys = hotkeys.Hotkeys(hotkeys.NATIVE_DEFAULTS if self.native_core else hotkeys.DEFAULTS)
        self.canvas = ui.Canvas()
        self.touch = None
        self.confirm = None
        self.confirm_until = 0
        self.notice = ""
        self.render_failures = 0
        self.notice_until = 0
        self.shader = 0
        self.available_shaders = emu.shaders()
        self.f_tap = False
        self.menu = bananamenu.BananaMenu(self) if self.native_core else None
        self.backend.image("items", *icons.sheet(), bottom=True)

    def start(self):
        self.draw(True)
        fd = self.backend.lease()
        try:
            options = dict(integer=False, rewind=False, ff_speed=2, resume=False, top_messages=True)
            if self.native_core:
                options["native_core"] = str(self.native_core)
                if self.menu is None:self.menu=bananamenu.BananaMenu(self)
                if hasattr(self.backend,"enable_tab_stick"):self.backend.enable_tab_stick()
                options.update(self.menu.launch_options())
                view = self.native_view
                if view == "auto":view=options["native_view"]
                if view == "auto":
                    panel = self.backend.display.panels[0]
                    view = "16:9" if max(panel.w,panel.h)/min(panel.w,panel.h) >= 1.65 else "4:3"
                options["native_view"] = view
                if getattr(self.backend,"compositor",False):
                    options["top_monitor"] = self.backend.display.panels[0].index + 1
                if self.native_save_dir is not None:
                    options["save_dir"] = str(self.native_save_dir)
            self.emu.start(str(self.native_assets or self.rom_path), str(self.folder), options, fd)
        except Exception:
            self.backend.unlease()
            raise
        self.backend.leased()
        self.thread = threading.Thread(target=self.monitor, daemon=True)
        self.thread.start()

    def monitor(self):
        while not self.stop_reading.is_set() and self.emu.running:
            try:
                if (self.menu and self.menu.opened) or time.monotonic() < self.emu.quiet_until or self.emu.held:
                    self.frame_rate.reset()
                    self.stop_reading.wait(.20)
                    continue
                measure=bool(self.menu and self.menu.prefs["fps"])
                snap=read_snapshot(self.emu,bool(self.native_core),measure)
                if measure:self.frame_rate.sample(snap.get("frame_ticks"),time.monotonic())
                else:self.frame_rate.reset()
                self.snapshot=snap
                delay = .15
            except (emu.EmuError, OSError, ValueError, struct.error):
                self.frame_rate.reset()
                self.snapshot = {"error": True}
                delay = .8
            self.stop_reading.wait(delay)

    def tick(self):
        for event in self.backend.poll(.08):
            self.input(event)
            if self.quit:return
        snap = self.snapshot
        if snap:
            if snap.get("error"):
                self.status = "게임 정보 연결 대기 중"
            elif not snap["playing"]:
                self.pos, self.items = None, None
                self.status = "게임에서 파일을 시작하세요"
            else:
                self.status = "실시간 게임 정보"
                self.items = snap["items"]
                if snap["pos"] is not None:
                    self.pos = snap["pos"]
        if not self.emu.running:
            self.quit = True
        if not self.quit and self.render_failures < 3:
            try:
                self.draw()
                self.render_failures = 0
            except Exception:
                # A broken lower panel must not terminate the running game.
                self.render_failures += 1
                traceback.print_exc()

    def action(self, key, pressed=True):
        if key == "rewind":
            if pressed:
                self.toast("되감기는 시험판에서 비활성화되어 있습니다")
            return
        if not pressed:
            return
        if key == "panel":
            if not self.menu:self.tab = (self.tab + 1) % 3
        elif key == "save":
            self.emu.save_state()
            self.toast("상태 저장 요청")
        elif key == "load":
            self.emu.load_state()
            self.toast("상태 불러오기 요청")
        elif key in ("slot_up", "slot_down"):
            self.emu.set_slot(self.emu.slot + (1 if key == "slot_up" else -1))
        elif key == "pause":
            try:self.emu.toggle_pause()
            except emu.EmuError:self.toast("일시정지 전환 실패")
        elif key == "fast":
            self.emu.toggle_fast()
        elif key == "quit":
            self.quit = True
        elif key == "menu":
            if self.menu:self.menu.open()
            else:self.emu.press("MENU_TOGGLE")
        elif key == "fps":
            if self.menu:self.menu.toggle_fps()
            else:self.emu.press("FPS_TOGGLE")
        elif key == "screenshot":
            self.emu.press("SCREENSHOT")
        elif key in ("shader", "shader_next") and self.available_shaders:
            if self.menu:
                delta=1 if key=="shader_next" else (-self.shader if self.shader else 1)
                self.menu.toggle_shader(delta)
            else:
                self.shader = (self.shader + 1) % len(self.available_shaders) if key == "shader_next" else (0 if self.shader else min(1, len(self.available_shaders)-1))
                self.emu.set_shader(self.available_shaders[self.shader][1])

    def toast(self, text):
        self.notice, self.notice_until = text, time.monotonic() + 2

    def safe(self, key):
        if self.confirm == key and time.monotonic() < self.confirm_until:
            self.confirm = None
            self.action(key)
        else:
            self.confirm, self.confirm_until = key, time.monotonic() + 3
            self.toast("한 번 더 누르면 실행됩니다")

    def input(self, event):
        if event[0]=="quit":
            self.quit=True
            return
        if event[0]=="rightstick":
            if self.menu and not self.menu.opened and hotkeys.F not in self.hotkeys.down:
                self.tab=(self.tab+event[1])%3
            return
        if event[0] == "key":
            code,pressed=event[1:3]
            if self.menu and self.menu.opened:
                self.menu.key(code,pressed);return
            tap=False
            if self.menu:
                if code==hotkeys.F:
                    if pressed:
                        if code not in self.hotkeys.down:self.f_tap=True
                    else:tap=self.f_tap;self.f_tap=False
                elif pressed and hotkeys.F in self.hotkeys.down:
                    # Latch for the entire F hold, regardless of which key
                    # is released first. F+R2 etc must never open the menu.
                    self.f_tap=False
            for action, down in self.hotkeys.feed(code,pressed):
                self.action(action,down)
            if tap:self.menu.open()
        elif event[0] == "touch" and len(event) == 4:
            _, phase, x, y = event
            def hit():
                return next((h for h in reversed(self.canvas.hits)
                             if h["box"][0] <= x < h["box"][0] + h["box"][2]
                             and h["box"][1] <= y < h["box"][1] + h["box"][3]), None)
            if phase == "down":
                h = hit()
                self.touch = h["key"] if h else None
            elif phase == "up":
                h = hit()
                if h and h["key"] == self.touch and h["fn"]:
                    h["fn"]()
                self.touch = None

    def switch(self, tab):
        self.tab = tab

    def draw(self, starting=False):
        c = ui.Canvas()
        if self.menu and self.menu.opened:
            self.menu.draw(c);self.canvas=c;self.backend.present(None,c.ops);return
        c.th = ui.DARK if self.pos and self.pos[0] == "z1" else ui.ZELDA
        c.rect(0, 0, 640, 480, "#0c1d15")
        c.text(16, 10, "젤다 · Companion", 22, ui.INK, 1)
        c.text(624, 15, self.status, 15, ui.DIM, align="r", room=240)
        if self.menu and self.menu.prefs["fps"]:
            fps=self.frame_rate.value
            c.text(350,15,"FPS --" if fps is None else f"FPS {fps}",15,ui.GOLD,align="r",room=95)
        for i, label in enumerate(("지도", "아이템", "설정" if self.menu else "빠른 설정")):
            c.button("tab%d" % i, 14 + i*205, 43, 200, 42, label,
                     lambda i=i: self.switch(i), on=self.tab == i, size=20)
        if self.tab == 0:
            self.draw_map(c)
        elif self.tab == 1:
            self.draw_items(c)
        else:
            self.draw_controls(c)
        if time.monotonic() < self.notice_until:
            c.rect(86, 426, 468, 41, "#152937", 8)
            c.text(320, 437, self.notice, 18, ui.INK, 1, "c")
        self.canvas = c
        top = None
        if starting:
            t = ui.Canvas()
            t.rect(0, 0, 640, 480, "#081912")
            t.text(320, 210, "젤다의 전설", 36, ui.INK, 1, "c")
            t.text(320, 264, "게임 시작 중", 22, ui.DIM, 0, "c")
            top = t.ops
        self.backend.present(top, c.ops)

    def draw_map(self, c):
        key = self.pos[0] if self.mode == "auto" and self.pos else ("z1" if self.mode == "z1" else "z0")
        size = 264 if key.startswith("z") else 384
        left, top, side = 14, 98, 362
        c.rect(left, top, side, side, "#07110d")
        if self.cache.service(key,self.pos[1:] if self.pos and self.pos[0]==key else None):
            c.image(key, (0,0,size,size), left, top, side, side)
            if self.pos and self.pos[0] == key:
                factor = side/(264 if key.startswith("z") else 64)
                x, y = left+self.pos[1]*factor, top+self.pos[2]*factor
                c.rect(x-5, y-5, 10, 10, "#101719")
                c.rect(x-3, y-3, 6, 6, "#fff05a")
        else:
            c.text(left+side/2, top+side/2-10,
                   "지도 생성 중" if key not in self.cache.failed else "지도 생성 실패",
                   18, ui.DIM, 0, "c")
        c.text(390, 105, "현재 지도", 20, ui.INK, 1)
        label = {"z0": "빛의 세계", "z1": "어둠의 세계"}.get(key, "던전 방 " + key[1:].upper())
        c.text(390, 137, label, 18, ui.GOLD, room=230)
        for i, (mode, label) in enumerate((("auto","자동 추적"),("z0","빛의 세계"),("z1","어둠의 세계"))):
            c.button("map"+mode, 386, 174+i*54, 239, 46, label,
                     lambda mode=mode: setattr(self, "mode", mode), on=self.mode==mode, size=19)
        if self.items:
            c.text(390, 349, "하트  %g / %g" % (self.items["hearts"],self.items["max_hearts"]),18, ui.INK)
            c.text(390, 378, "루피  %d" % self.items["rupees"],18,ui.INK)
            c.text(390, 407, "크리스탈  %d / 7" % self.items["crystals"],17,ui.GOLD)

    def equip_item(self,key):
        if not self.native_core or (self.menu and self.menu.opened):return
        snap=self.snapshot
        ok,notice=zelda_items.equip(self.emu,key,snap)
        if not ok:
            context=snap or {}
            print("BananaZelda equip rejected: item=%s module=%s submodule=%s ready=%s paused=%s reason=%s"%
                  (key,context.get("module"),context.get("submodule"),context.get("equip_ready"),
                   getattr(self.emu,"paused",False),notice),flush=True)
        self.toast(notice)

    def draw_items(self, c):
        if self.native_core and self.items is not None:
            c.text(320,105,"보유한 Y 아이템 터치 · 바로 장착",17,ui.GOLD,1,"c",room=590)
        if self.items is None:
            c.text(320, 105, "게임을 시작하면 아이템이 표시됩니다", 19, ui.DIM, 0, "c")
        for i, (key, name, _, variants) in enumerate(ITEMS):
            x, y = 14 + i%7*88, 138 + i//7*72
            value = self.items.get(key, 0) if self.items else 0
            selected=bool(self.native_core and zelda_items.is_selected(key,self.snapshot))
            selectable=bool(self.native_core and zelda_items.selectable(key,self.snapshot))
            c.rect(x,y,82,65,"#214b31" if value else "#15251d",5)
            if selected:
                c.rect(x,y,82,65,ui.GOLD,5)
                c.rect(x+2,y+2,78,61,"#305d39",4)
                c.text(x+72,y+3,"Y",14,ui.GOLD,1,"r")
            elif selectable:
                c.rect(x,y,82,65,"#49794a",5)
                c.rect(x+1,y+1,80,63,"#214b31",4)
            if selectable:c.hit("equip_"+key,x,y,82,65,lambda key=key:self.equip_item(key))
            if variants:
                icon = variants[min(max(value-1,0), len(variants)-1)]
                if icon in icons.NAMES:
                    c.image("items", icons.source(icon, bool(value)), x+25, y+4, 32,32)
            else:
                c.text(x+41,y+7,str(value),24,ui.GOLD if value else ui.DIM,1,"c")
            c.text(x+41,y+39,name,13,ui.INK if value else ui.DIM,0,"c",room=78)
        if self.items:
            c.text(18,437,"병 %d   펜던트 %d / 3   크리스탈 %d / 7" %
                   (self.items["bottle"], self.items["pendants"],self.items["crystals"]),18,ui.GOLD)

    def draw_controls(self, c):
        c.text(18, 106, "저장 슬롯 %d" % self.emu.slot, 22,ui.GOLD,1)
        for i,(label,action) in enumerate((("저장","save"),("불러오기","load"),("이전 슬롯","slot_down"),("다음 슬롯","slot_up"),
                                          ("일시정지 / 재개","pause"),("배속 전환","fast"),("게임 설정" if self.menu else "RetroArch 메뉴","menu"),("게임 종료","quit"))):
            c.button(action, 14+(i%2)*310, 145+(i//2)*72, 300,62,label,
                     lambda action=action: self.safe(action) if action in ("load","quit") else self.action(action),
                     size=21,on=(action=="fast" and self.emu.fast) or (action=="pause" and self.emu.paused))
        c.text(17,445,"F 메뉴 · F+R1 저장 · F+L1 불러오기 · F+R2 배속" if self.menu else "F + R1 저장 · F + L1 불러오기 · F + Start 종료",15,ui.DIM)

    def close(self):
        self.stop_reading.set()
        # Pause/exit the actual game before waiting for a map or monitor.
        # A busy lower-screen worker must not keep the game simulation alive.
        try:
            self.emu.stop()
        finally:
            if self.thread:
                self.thread.join(timeout=.3)
            try:self.cache.close()
            finally:self.backend.unlease()


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--rom", type=Path)
    p.add_argument("--native-assets", type=Path, help="locally prepared JP-KR native asset pack")
    p.add_argument("--native-core", type=Path, help="native libretro .so")
    p.add_argument("--native-view", choices=("auto","16:9","5:3","4:3"), default="auto")
    p.add_argument("--data", default=os.environ.get("ZELDA_DATA", DATA))
    p.add_argument("--inspect", action="store_true", help="identify only; no writes or display")
    p.add_argument("--make-map", nargs=3, help=argparse.SUPPRESS)
    args = p.parse_args()
    if args.make_map:
        create_map(*args.make_map)
        return 0
    match = zelda_rom.locate([args.rom] if args.rom else zelda_rom.discover(roots()), bool(args.native_assets))
    if args.inspect:
        print(match[0], match[1], len(match[2]))
        return 0
    path, folder = zelda_rom.materialize(match, args.data)
    if bool(args.native_assets) != bool(args.native_core):
        p.error("--native-assets and --native-core must be provided together")
    native_save_dir = None
    if args.native_assets:
        if match[0] != "ko" or not args.native_assets.is_file() or not args.native_core.is_file():
            p.error("Native mode requires the verified JP-KR ROM, local assets and core")
        native_sha = zelda_rom.native_identity(args.native_assets)
        native_save_dir = Path(args.data) / "native" / zelda_rom.native_save_identity(native_sha) / "saves"
        folder = Path(args.data) / "native" / native_sha
        folder.mkdir(parents=True, exist_ok=True)

    set_fonts()
    from . import device
    backend = device.Backend()
    app = None
    try:
        msu_pref = None
        if args.native_assets:
            msu_pref = Path(args.data) / "msu-mode.txt"
            msu_dir = Path(__file__).resolve().parents[1] / "msu"
            enabled = native_msu.read_mode(msu_pref)
            if enabled is None:
                enabled = native_msu.choose(backend, msu_dir)
                if enabled is None:return 0
                native_msu.save_mode(msu_pref, enabled)
            native_msu.configure(msu_dir, enabled)
        app = Companion(backend, emu.Emulator(), path, folder, args.native_assets, args.native_core, args.native_view, native_save_dir)
        app.msu_pref = msu_pref
        def stop(*_):
            app.quit = True
            backend.wake()
        for s in (signal.SIGTERM, signal.SIGINT, signal.SIGHUP):
            signal.signal(s, stop)
        app.start()
        while not app.quit:
            app.tick()
    finally:
        try:
            if app is not None:
                app.close()
        finally:
            backend.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
