#!/usr/bin/env python3
"""Check every intro frame against the previous build using owned assets.
Usage: test_title_animation.py PREVIOUS_CORE FIXED_CORE JPKR_ASSETS
Only image hashes and nonblack pixel counts are generated, no media files.
"""
import ctypes as C
import hashlib
import json
import os
from pathlib import Path
import struct
import subprocess
import sys
from test_native import ENV, VIDEO, AUDIO, BATCH, POLL, INPUT, Info, Var


def render(core, asset, view):
    if os.name=='nt' and os.getenv('NATIVE_DLL_DIR'):
        dll_dir=os.add_dll_directory(os.environ['NATIVE_DLL_DIR'])
    lib=C.CDLL(str(Path(core).resolve())); data=Path(asset).read_bytes()
    last=None; callbacks=[]; records=[]
    def bind(name,typ,fn):
        cb=typ(fn);callbacks.append(cb);f=getattr(lib,name);f.argtypes=[typ];f(cb)
    def env(cmd,ptr):
        if cmd==15:
            C.cast(ptr,C.POINTER(Var))[0].value=view.encode();return True
        return cmd in (10,16)
    def video(p,w,h,pitch):
        nonlocal last
        last=(w,h,pitch,C.string_at(p,pitch*h))
    bind('retro_set_environment',ENV,env);bind('retro_set_video_refresh',VIDEO,video)
    bind('retro_set_audio_sample',AUDIO,lambda *a:None);bind('retro_set_audio_sample_batch',BATCH,lambda p,n:n)
    bind('retro_set_input_poll',POLL,lambda:None);bind('retro_set_input_state',INPUT,lambda *a:0)
    lib.retro_load_game.argtypes=[C.POINTER(Info)];lib.retro_load_game.restype=C.c_bool
    lib.retro_get_memory_data.argtypes=[C.c_uint];lib.retro_get_memory_data.restype=C.c_void_p
    lib.retro_init();buf=C.create_string_buffer(data);assert lib.retro_load_game(C.byref(Info(None,C.cast(buf,C.c_void_p),len(data),None)))
    ptr=lib.retro_get_memory_data(2)
    try:
        for frame in range(1,901):
            lib.retro_run();state=C.string_at(ptr+0x10,2).hex()
            w,h,pitch,b=last;off=(w-256)//2
            # Central 192x102 title area. The broken fast renderer drops
            # most logo pixels after the palette/subscreen switch.
            count=0
            if state in ('0005','0006'):
                for y in range(50,152):
                    start=y*pitch+(off+32)*4
                    count+=sum(bool(v[0]&0xffffff) for v in struct.iter_unpack('<I',b[start:start+192*4]))
            records.append([state,hashlib.sha256(b).hexdigest(),count])
        print(json.dumps(records))
    finally:
        lib.retro_unload_game();lib.retro_deinit()


def compare(before,after,asset):
    for view in ('16:9','4:3','5:3'):
        old,new=[json.loads(subprocess.check_output([sys.executable,__file__,'--render',core,asset,view],text=True).strip().splitlines()[-1]) for core in (before,after)]
        assert len(old)==len(new)==900
        assert [r[0] for r in old]==[r[0] for r in new],view
        for i,(a,b) in enumerate(zip(old,new),1):
            if a[0] not in ('0005','0006'):assert a[1]==b[1],(view,i,a[0])
        window_old=min(r[2] for r in old[631:664]);window_new=min(r[2] for r in new[631:664])
        assert window_old<2000 and window_new>6000,(view,window_old,window_new)
        print('PASS',view,'900 frames; minimum logo coverage',window_old,'->',window_new,'; other title phases unchanged',flush=True)

if __name__=='__main__':
    if len(sys.argv)==5 and sys.argv[1]=='--render':render(*sys.argv[2:])
    elif len(sys.argv)==4:compare(*sys.argv[1:])
    else:raise SystemExit(__doc__)