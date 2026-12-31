#!/usr/bin/env python3
"""Compare locally rendered UI frames without writing or publishing media.
Usage: test_ui_compat.py CORE OLD_JPKR NEW_JPKR USA_BASE
All three asset packs must be prepared from the owner's own cartridges.
"""
import ctypes as C
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
from test_native import ENV, VIDEO, AUDIO, BATCH, POLL, INPUT, Info, Var
from prepare_jpkr_assets import split_assets, unpack


def render(core, asset, view):
    if os.name == 'nt' and os.getenv('NATIVE_DLL_DIR'):
        dll_dir=os.add_dll_directory(os.environ['NATIVE_DLL_DIR'])
    lib=C.CDLL(str(Path(core).resolve())); data=Path(asset).read_bytes()
    keys=set(); last=None; callbacks=[]; frames={}
    def bind(name,typ,fn):
        cb=typ(fn); callbacks.append(cb); f=getattr(lib,name); f.argtypes=[typ]; f(cb)
    def env(cmd,ptr):
        if cmd==15:
            C.cast(ptr,C.POINTER(Var))[0].value=view.encode(); return True
        return cmd in (10,16)
    def video(p,w,h,pitch):
        nonlocal last
        last=hashlib.sha256(C.string_at(p,pitch*h)).hexdigest()
    bind('retro_set_environment',ENV,env); bind('retro_set_video_refresh',VIDEO,video)
    bind('retro_set_audio_sample',AUDIO,lambda *a:None); bind('retro_set_audio_sample_batch',BATCH,lambda p,n:n)
    bind('retro_set_input_poll',POLL,lambda:None); bind('retro_set_input_state',INPUT,lambda p,d,i,k:int(k in keys))
    lib.retro_load_game.argtypes=[C.POINTER(Info)]; lib.retro_load_game.restype=C.c_bool
    lib.retro_get_memory_data.argtypes=[C.c_uint]; lib.retro_get_memory_data.restype=C.c_void_p
    lib.retro_init(); buf=C.create_string_buffer(data)
    assert lib.retro_load_game(C.byref(Info(None,C.cast(buf,C.c_void_p),len(data),None)))
    ptr=lib.retro_get_memory_data(2)
    def module():return C.string_at(ptr+0x10,2).hex()
    def step(n,k=None):
        keys.clear()
        if k is not None:keys.add(k)
        for _ in range(n):lib.retro_run()
        keys.clear()
    def capture(name,expected):
        assert int(module()[:2],16)==expected,(name,module())
        frames[name]=last
    try:
        step(720); capture('title',0)
        step(2,3); step(90); step(2,8); step(90); capture('files',1)
        step(2,8); step(90); capture('name',4)
        step(2,3); step(90)
        for k in (3,3,8,8,8,8,8,8,3,3,3):
            step(2,k); step(90)
            if int(module()[:2],16) in (7,9):break
        step(450); capture('dialogue',14)
        print(json.dumps(frames))
    finally:
        lib.retro_unload_game(); lib.retro_deinit()


def compare(core,old,new,base):
    a=split_assets(Path(old).read_bytes())[1]; b=split_assets(Path(new).read_bytes())[1]
    c=split_assets(Path(base).read_bytes())[1]
    for i,(x,y,z) in enumerate(zip(a,b,c)):
        if i in (64,65):assert unpack(y)==unpack(x)+unpack(z)
        else:assert x==y,i
    print('PASS: unchanged JP-KR graphics, original dialogue/font/Link and all other assets')
    for view in ('16:9','4:3'):
        results=[]
        for asset in (old,new,base):
            out=subprocess.check_output([sys.executable,__file__,'--render',core,asset,view],text=True)
            results.append(json.loads(out.strip().splitlines()[-1]))
        old_frames,new_frames,base_frames=results
        for scene in ('title','files','name'):
            assert old_frames[scene]!=base_frames[scene],(view,scene,'control did not reproduce')
            assert new_frames[scene]==base_frames[scene],(view,scene,'remaining pixel mismatch')
        assert old_frames['dialogue']==new_frames['dialogue']!=base_frames['dialogue'],view
        print('PASS',view,'title/file/name pixel equality; JP-KR dialogue pixels unchanged')

if __name__=='__main__':
    if len(sys.argv)==5 and sys.argv[1]=='--render':render(*sys.argv[2:])
    elif len(sys.argv)==5:compare(*sys.argv[1:])
    else:raise SystemExit(__doc__)