"""Offline validation of a user-supplied cartridge with a local libretro core.
No video/audio captured, no saves written. Reports only runtime states and memory mapping.
Usage: python tools/test_real_core.py <core.dll or .so> <owned-rom>
"""
import ctypes as C
import hashlib
import sys
from pathlib import Path
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from smz3 import zelda, zelda_rom

ENV = C.CFUNCTYPE(C.c_bool, C.c_uint, C.c_void_p)
VIDEO = C.CFUNCTYPE(None,C.c_void_p,C.c_uint,C.c_uint,C.c_size_t)
AUDIO = C.CFUNCTYPE(None,C.c_int16,C.c_int16)
BATCH = C.CFUNCTYPE(C.c_size_t,C.c_void_p,C.c_size_t)
POLL = C.CFUNCTYPE(None)
INPUT = C.CFUNCTYPE(C.c_int16,C.c_uint,C.c_uint,C.c_uint,C.c_uint)

class Info(C.Structure):
    _fields_ = [("path",C.c_char_p),("data",C.c_void_p),("size",C.c_size_t),("meta",C.c_char_p)]

class Harness:
    def __init__(self, dll, rom):
        self.lib = C.CDLL(str(Path(dll).resolve()))
        self.frame_count = 0
        self.last_frame = None
        self.buttons = set()
        self.tmp = tempfile.TemporaryDirectory()
        self.dir_bytes = self.tmp.name.encode()
        self.lib.retro_get_memory_data.argtypes = [C.c_uint]
        self.lib.retro_get_memory_data.restype = C.c_void_p
        self.lib.retro_get_memory_size.argtypes = [C.c_uint]
        self.lib.retro_get_memory_size.restype = C.c_size_t
        self.lib.retro_load_game.argtypes = [C.POINTER(Info)]
        self.lib.retro_load_game.restype = C.c_bool
        self.callbacks = []
        def bind(name, proto, fn):
            cb = proto(fn)
            self.callbacks.append(cb)
            f = getattr(self.lib, name)
            f.argtypes = [proto]
            f(cb)
        def env(cmd, data):
            if cmd in (9,31):
                C.cast(data,C.POINTER(C.c_char_p))[0] = self.dir_bytes
                return True
            if cmd in (3,17):
                C.cast(data,C.POINTER(C.c_bool))[0] = cmd == 3
                return True
            if cmd in (10,11,16,18,37):
                return True
            return False
        def video(data,w,h,pitch):
            if data and w and h and data != C.c_void_p(-1).value:
                self.frame_count += 1
                self.last_frame = hashlib.sha256(C.string_at(data,pitch*h)).hexdigest()
        bind("retro_set_environment",ENV,env)
        bind("retro_set_video_refresh",VIDEO,video)
        bind("retro_set_audio_sample",AUDIO,lambda l,r:None)
        bind("retro_set_audio_sample_batch",BATCH,lambda p,n:n)
        bind("retro_set_input_poll",POLL,lambda:None)
        bind("retro_set_input_state",INPUT,lambda p,d,i,k:int(p==0 and k in self.buttons))
        self.lib.retro_init()
        matched=zelda_rom.locate([rom])
        self.data = C.create_string_buffer(matched[2])
        self.info = Info(str(rom).encode("utf-8"),C.cast(self.data,C.c_void_p),len(matched[2]),None)
        if not self.lib.retro_load_game(C.byref(self.info)):
            raise RuntimeError("core rejected ROM")
        self.lib.retro_set_controller_port_device(0,1)
        self.ptr=self.lib.retro_get_memory_data(2)
        self.size=self.lib.retro_get_memory_size(2)
        assert self.ptr and self.size >= 0x10000
    def step(self,n,buttons=()):
        self.buttons=set(buttons)
        for _ in range(n):
            self.lib.retro_run()
        self.buttons.clear()
    def pulse(self,k,wait=60):
        self.step(2,(k,))
        self.step(wait)
    def read(self,a,n):
        off=a-0x7E0000
        return C.string_at(self.ptr+off,n)
    def snapshot(self):
        return zelda.parse_snapshot({p:self.read(*p) for p in zelda.READS})
    def module(self):
        return self.read(0x7E0010,2).hex()
    def close(self):
        self.lib.retro_unload_game()
        self.lib.retro_deinit()
        self.tmp.cleanup()

def main():
    h=Harness(sys.argv[1],Path(sys.argv[2]))
    try:
        h.step(720)
        print("boot frames",h.frame_count,"module",h.module())
        assert h.frame_count > 100 and h.last_frame
        for key in [3,3,3,8,8,8,8,8,8,3,3,3]:
            h.pulse(key,90)
            s=h.snapshot()
            print("module",h.module(),"playing",s["playing"],"position",s["pos"])
            if s["playing"] and s["pos"]:
                break
        assert h.snapshot()["playing"] and h.snapshot()["pos"], "not yet in gameplay; inspect input sequence"
        # The opening wakes Link after a cutscene; advance text, then test actual motion.
        h.step(900)
        for i in range(26):
            h.pulse((8, 0, 3, 1, 9)[i % 5], 120)
        before=h.snapshot()
        moved=False
        for key in (4, 6, 5, 7):
            h.step(90,(key,))
            after=h.snapshot()
            if after["pos"] and before["pos"] != after["pos"]:
                moved=True
                break
        print("gameplay",before["pos"],"->",after["pos"],"hearts",after["items"]["hearts"],"frames",h.frame_count)
        assert after["playing"] and moved, "position did not change"
    finally:
        h.close()

if __name__=="__main__":
    main()
