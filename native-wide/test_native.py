#!/usr/bin/env python3
"""Native core test: use local assets only, no audio/video written."""
import ctypes as C
import hashlib
import os
import sys
from pathlib import Path
import time
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from smz3 import zelda

ENV=C.CFUNCTYPE(C.c_bool,C.c_uint,C.c_void_p)
VIDEO=C.CFUNCTYPE(None,C.c_void_p,C.c_uint,C.c_uint,C.c_size_t)
AUDIO=C.CFUNCTYPE(None,C.c_int16,C.c_int16)
BATCH=C.CFUNCTYPE(C.c_size_t,C.c_void_p,C.c_size_t)
POLL=C.CFUNCTYPE(None)
INPUT=C.CFUNCTYPE(C.c_int16,C.c_uint,C.c_uint,C.c_uint,C.c_uint)
class Info(C.Structure):
    _fields_=[("path",C.c_char_p),("data",C.c_void_p),("size",C.c_size_t),("meta",C.c_char_p)]
class Var(C.Structure):
    _fields_=[("key",C.c_char_p),("value",C.c_char_p)]
class Descriptor(C.Structure):
    _fields_=[("flags",C.c_uint64),("ptr",C.c_void_p),("offset",C.c_size_t),("start",C.c_size_t),("select",C.c_size_t),("disconnect",C.c_size_t),("length",C.c_size_t),("space",C.c_char_p)]
class Map(C.Structure):
    _fields_=[("descriptors",C.POINTER(Descriptor)),("count",C.c_uint)]

def main():
    if os.name=="nt" and "NATIVE_DLL_DIR" in os.environ: dll_dir=os.add_dll_directory(os.environ["NATIVE_DLL_DIR"])
    lib=C.CDLL(str(Path(sys.argv[1]).resolve()))
    view=sys.argv[3].encode() if len(sys.argv)>3 else b"16:9"
    buttons=set()
    analog=[0,0]; right_analog=[0,0]
    frames=0; dim=None; last=None; audio_frames=0; maps=[]
    callbacks=[]
    def bind(name,typ,fn):
        cb=typ(fn);callbacks.append(cb); f=getattr(lib,name);f.argtypes=[typ];f(cb)
    def env(cmd,data):
        if cmd==15:
            C.cast(data,C.POINTER(Var))[0].value=view
            return True
        if cmd==(36|65536):
            m=C.cast(data,C.POINTER(Map))[0]
            maps.extend((m.descriptors[i].start,m.descriptors[i].length) for i in range(m.count))
            return True
        return cmd in (10,16)
    def video(p,w,h,pitch):
        nonlocal frames,dim,last
        frames+=1;dim=(w,h,pitch)
        last=C.string_at(p,pitch*h)
    def audio(p,n):
        nonlocal audio_frames
        audio_frames+=n;return n
    bind("retro_set_environment",ENV,env);bind("retro_set_video_refresh",VIDEO,video)
    bind("retro_set_audio_sample",AUDIO,lambda l,r:None)
    bind("retro_set_audio_sample_batch",BATCH,audio);bind("retro_set_input_poll",POLL,lambda:None)
    def input_state(p,d,i,k):
        if p!=0:return 0
        if d==5 and k in (0,1):return (analog if i==0 else right_analog)[k]
        return int(d==1 and k in buttons)
    bind("retro_set_input_state",INPUT,input_state)
    lib.retro_load_game.argtypes=[C.POINTER(Info)];lib.retro_load_game.restype=C.c_bool
    lib.retro_get_memory_data.argtypes=[C.c_uint];lib.retro_get_memory_data.restype=C.c_void_p
    lib.retro_get_memory_size.argtypes=[C.c_uint];lib.retro_get_memory_size.restype=C.c_size_t
    lib.retro_init()
    bad=C.create_string_buffer(b"invalid")
    assert not lib.retro_load_game(C.byref(Info(None,C.cast(bad,C.c_void_p),7,None)))
    data=Path(sys.argv[2]).read_bytes(); buf=C.create_string_buffer(data)
    assert lib.retro_load_game(C.byref(Info(None,C.cast(buf,C.c_void_p),len(data),None)))
    ptr=lib.retro_get_memory_data(2)
    assert ptr and lib.retro_get_memory_size(2)==0x20000 and lib.retro_get_memory_size(0)==0x2000
    assert (0x7e0000,0x20000) in maps
    def read(a,n):return C.string_at(ptr+a-0x7e0000,n)
    def snap():return zelda.parse_snapshot({p:read(*p) for p in zelda.READS})
    def step(n,keys=()):
        buttons.clear();buttons.update(keys)
        for _ in range(n):lib.retro_run()
        buttons.clear()
    def pulse(k,n=90):step(2,[k]);step(n)
    def capture(name):
        if not os.getenv("NATIVE_CAPTURE_DIR") or not last:return
        from PIL import Image
        out=Path(os.environ["NATIVE_CAPTURE_DIR"]);out.mkdir(parents=True,exist_ok=True)
        Image.frombytes("RGB",dim[:2],last,"raw","BGRX",dim[2]).save(out/(name+".png"))
    try:
        t=time.perf_counter();step(720)
        print("boot",frames,dim,"module",read(0x7e0010,2).hex(),"fps",round(frames/(time.perf_counter()-t)),flush=True)
        assert dim[:2]=={b"16:9":(398,224),b"5:3":(400,240),b"4:3":(256,224)}[view]
        assert audio_frames==frames*735 and len(set(last))>3
        for k in [3,3,3,8,8,8,8,8,8,3,3,3]:
            pulse(k)
            s=snap();print("module",read(0x7e0010,2).hex(),"playing",s["playing"],"pos",s["pos"],flush=True)
            if s["playing"] and s["pos"]:break
        assert snap()["playing"] and snap()["pos"]
        step(300)
        capture("intro-dialogue")
        print("dialogue index",read(0x7e1cf0,2).hex(),"font buffer nonzero",sum(bool(x) for x in read(0x7f0000,0x7e0)),flush=True)
        step(600)
        for i in range(26):pulse((8,0,3,1,9)[i%5],120)
        before=snap()
        for k in (4,6,5,7):
            step(90,[k]);after=snap()
            if after["pos"] and after["pos"]!=before["pos"]:break
        print("gameplay",before["pos"],"->",after["pos"],"frames",frames,flush=True)
        assert after["playing"] and before["pos"]!=after["pos"]
        if os.getenv("NATIVE_TEST_STATE"):
            lib.retro_serialize_size.restype=C.c_size_t
            lib.retro_serialize.argtypes=[C.c_void_p,C.c_size_t];lib.retro_serialize.restype=C.c_bool
            lib.retro_unserialize.argtypes=[C.c_void_p,C.c_size_t];lib.retro_unserialize.restype=C.c_bool
            n=lib.retro_serialize_size();assert 0<n<1024*1024
            state=C.create_string_buffer(n);assert lib.retro_serialize(state,n)
            original=snap()["pos"];step(90,[5]);moved=snap()["pos"];assert original!=moved
            corrupt=C.create_string_buffer(state.raw);corrupt[n-1]=bytes([corrupt.raw[n-1]^1])
            assert not lib.retro_unserialize(corrupt,n) and snap()["pos"]==moved
            assert lib.retro_unserialize(state,n) and snap()["pos"]==original
            step(90,[5]);assert snap()["pos"]==moved
            assert lib.retro_unserialize(state,n) and snap()["pos"]==original
            print("PASS native state roundtrip, corruption rejection, deterministic movement",n,flush=True)
            # Compare raw libretro analog callbacks with exact D-pad movement
            # from the same restored native state, without frontend mapping.
            def directions(keys=(),left=(0,0),right=(0,0)):
                assert lib.retro_unserialize(state,n)
                analog[:]=left;right_analog[:]=right
                step(90,keys)
                analog[:]=right_analog[:]=[0,0]
                return snap()["pos"]
            moved_count=0
            for key,axis in ((4,(0,-28000)),(5,(0,28000)),(6,(-28000,0)),(7,(28000,0))):
                digital=directions((key,));raw=directions(left=axis)
                assert raw==digital,(key,digital,raw)
                if raw!=original:moved_count+=1
            assert moved_count>0
            neutral=directions();assert directions(left=(8000,-8000))==neutral
            assert directions(right=(28000,-28000))==neutral
            assert directions((7,),left=(-28000,0))==directions((7,))
            assert lib.retro_unserialize(state,n)
            print("PASS raw left-stick movement, deadzone, D-pad priority, right stick ignored",moved_count,flush=True)
        capture("gameplay")
        if os.getenv("NATIVE_CAPTURE_DIR"):
            pulse(3,90);capture("inventory");pulse(3,90)
        if os.getenv("NATIVE_CAPTURE_DIR"):
            for k,n in ((7,19),(5,180),(5,180),(7,12),(5,180),(6,24),(5,180)):
                step(n,[k]); ss=snap()
                print("walk",ss["pos"],flush=True)
                if ss["pos"] and ss["pos"][0].startswith("z"):
                    capture("overworld-wide");break
        print("PASS view, WRAM, SRAM, input, audio callback",flush=True)
    finally:
        lib.retro_unload_game();lib.retro_deinit()

if __name__=="__main__":main()
