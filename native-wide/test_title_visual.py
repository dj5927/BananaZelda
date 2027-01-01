"""Local-only regression driver for original ROM-derived title visual and skip.
No game assets included; optional images are written only to a caller's QA folder.
"""
import ctypes as C
import hashlib,json,os,sys
from pathlib import Path
from test_native import ENV,VIDEO,AUDIO,BATCH,POLL,INPUT,Info,Var
def main():
    core,asset,view,scenario,out,*rest=sys.argv[1:]
    out=Path(out)
    out.mkdir(parents=True,exist_ok=True)
    if os.name=="nt" and os.getenv("NATIVE_DLL_DIR"):
        dll_dir=os.add_dll_directory(os.environ["NATIVE_DLL_DIR"])
    lib=C.CDLL(str(Path(core).resolve()))
    data=Path(asset).read_bytes();buf=C.create_string_buffer(data)
    buttons=0;last=None;pixfmt=1;records=[];callbacks=[];last_stage=None;frames=0
    def bind(n,t,f):
        cb=t(f);callbacks.append(cb);getattr(lib,n).argtypes=[t];getattr(lib,n)(cb)
    view_bytes=view.encode()
    def env(cmd,p):
        nonlocal pixfmt
        if cmd==15:
            C.cast(p,C.POINTER(Var))[0].value=view_bytes;return True
        if cmd==10:
            pixfmt=C.cast(p,C.POINTER(C.c_int))[0];return True
        if cmd in (9,31):
            C.cast(p,C.POINTER(C.c_char_p))[0].value=b'.';return True
        return cmd in (16,11,18,37)
    def video(p,w,h,pitch):
        nonlocal last
        if not p:return
        last=(w,h,pitch,C.string_at(p,pitch*h))
    bind("retro_set_environment",ENV,env)
    bind("retro_set_video_refresh",VIDEO,video)
    bind("retro_set_audio_sample",AUDIO,lambda *a:None)
    bind("retro_set_audio_sample_batch",BATCH,lambda p,n:n)
    bind("retro_set_input_poll",POLL,lambda:None)
    bind("retro_set_input_state",INPUT,lambda p,d,i,k:int(p==0 and d==1 and k==3 and buttons))
    lib.retro_load_game.argtypes=[C.POINTER(Info)];lib.retro_load_game.restype=C.c_bool
    lib.retro_get_memory_data.argtypes=[C.c_uint];lib.retro_get_memory_data.restype=C.c_void_p
    lib.retro_get_memory_size.argtypes=[C.c_uint];lib.retro_get_memory_size.restype=C.c_size_t
    lib.retro_serialize_size.restype=C.c_size_t
    lib.retro_serialize.argtypes=[C.c_void_p,C.c_size_t];lib.retro_serialize.restype=C.c_bool
    lib.retro_unserialize.argtypes=[C.c_void_p,C.c_size_t];lib.retro_unserialize.restype=C.c_bool
    lib.retro_init();assert lib.retro_load_game(C.byref(Info(str(Path(asset).resolve()).encode(),C.cast(buf,C.c_void_p),len(data),None)))
    ptr=lib.retro_get_memory_data(2);sram=lib.retro_get_memory_data(0)
    def state():
        return C.string_at(ptr+0x10,2).hex()
    def step(n=1,press=False):
        nonlocal buttons,frames,last_stage
        buttons=int(press)
        for _ in range(n):
            lib.retro_run();frames+=1
            stage=state()
            if last:
                records.append([frames,stage,hashlib.sha256(last[3]).hexdigest()])
            if stage!=last_stage:
                print("stage",frames,stage,flush=True)
                last_stage=stage
        buttons=0
    def dump_state(name):
        n=lib.retro_serialize_size();s=C.create_string_buffer(n)
        assert n and lib.retro_serialize(s,n)
        (out/(name+".state")).write_bytes(s.raw)
        return hashlib.sha256(s.raw).hexdigest()
    def shot(name):
        if os.getenv("NATIVE_TITLE_CAPTURE") and last and pixfmt==1:
            from PIL import Image
            w,h,p,b=last
            Image.frombytes("RGB",(w,h),b,"raw","BGRX",p).save(out/(name+".png"))
    try:
        if scenario=="load":
            sav=Path(rest[0]).read_bytes()
            s=C.create_string_buffer(sav)
            assert lib.retro_unserialize(s,len(sav))
            print("old save load PASS",state(),flush=True)
            step(4)
        elif scenario=="skip":
            # The built-in flag intentionally starts eligibility at phase 4,
            # not power-on; verify edge presses before and during merge.
            while state()!="0003" and frames<1000:step()
            assert state()=="0003"
            step(2,True);step(2)
            assert state().startswith("00")
            while state()!="0004" and frames<1200:step()
            assert state()=="0004"
            at=frames;step(2,True);step(2)
            assert state().startswith("01"),(at,frames,state())
            print("START phase 4 -> file select",at,frames,flush=True)
            step(130);assert state().startswith("01"),state()
            dump_state("file-select");shot("file-select")
        elif scenario=="merge":
            while state()!="0005" and frames<1500:step()
            assert state()=="0005"
            step(10);at=frames
            step(2,True);step(2)
            assert state().startswith("01"),(at,frames,state())
            print("START merge -> file select",at,frames,flush=True)
            step(130);assert state().startswith("01"),state()
        else:
            seen=set()
            while frames<1600:
                step()
                stage=state()
                if stage in ("0005","0006","0007","0008") and stage not in seen:
                    seen.add(stage)
                    shot("phase-"+stage)
                    dump_state("phase-"+stage)
                if stage=="0008":
                    step(8)
                    shot("logo")
                    dump_state("logo")
                    break
            assert seen=={"0005","0006","0007","0008"},seen
            step(2,True);step(130)
            assert state().startswith("01"),state()
            shot("file-select");dump_state("file-select")
        (out/"frames.json").write_text(json.dumps(records))
        print("PASS",view,scenario,frames, state(), "SRAM",hashlib.sha256(C.string_at(sram,8192)).hexdigest(),flush=True)
    finally:
        lib.retro_unload_game();lib.retro_deinit()

if __name__=="__main__":main()
