#!/usr/bin/env python3
"""Check the original JP-KR inventory tilemaps in the actual game.
CLI: CORE NEW_PROFILE OLD_PROFILE JP_ROM DISPOSABLE_TEST6_STATE.
All original data and optional rendered screenshots stay local."""
import ctypes as C
import hashlib
import os
from pathlib import Path
import sys
from test_native import ENV, VIDEO, AUDIO, BATCH, POLL, INPUT, Info, Var, Map
from prepare_jpkr_assets import split_assets, unpack, pack, write_assets, HUD_TABLES
from smz3.zelda_rom import native_identity, native_save_identity

def main():
    core,new,old,rom,fixture=map(Path,sys.argv[1:6])
    original=rom.read_bytes()
    if len(original)==0x200200:original=original[512:]
    header,assets=split_assets(new.read_bytes())
    fonts=unpack(assets[95]);parts=unpack(fonts[1])
    assert len(parts)==4
    raw_tables=parts[3]
    assert raw_tables==b'BZHUD01\0'+b''.join(original[o:o+n*2] for o,n in HUD_TABLES)
    fonts[1]=pack(parts[:3]);assets[95]=pack(fonts)
    assert write_assets(header,assets)==old.read_bytes(),"non-HUD data changed"
    assert native_identity(new)==native_identity(old)
    assert native_save_identity(native_identity(new))==native_save_identity(native_identity(old))
    if os.name=='nt' and os.getenv('NATIVE_DLL_DIR'):
        dll_dir=os.add_dll_directory(os.environ['NATIVE_DLL_DIR'])
    lib=C.CDLL(str(core.resolve())); data=new.read_bytes(); callbacks=[]; buttons=set(); maps={}; last=None
    def bind(name,typ,fn):
        cb=typ(fn);callbacks.append(cb);f=getattr(lib,name);f.argtypes=[typ];f(cb)
    def env(cmd,p):
        if cmd==15:
            C.cast(p,C.POINTER(Var))[0].value=b'16:9';return True
        if cmd==(36|65536):
            m=C.cast(p,C.POINTER(Map))[0]
            for i in range(m.count):
                d=m.descriptors[i];maps[d.start]=d.ptr
            return True
        return cmd in (10,16)
    def video(p,w,h,pitch):
        nonlocal last
        if p:last=(w,h,pitch,C.string_at(p,pitch*h))
    bind('retro_set_environment',ENV,env);bind('retro_set_video_refresh',VIDEO,video)
    bind('retro_set_audio_sample',AUDIO,lambda *a:None);bind('retro_set_audio_sample_batch',BATCH,lambda p,n:n)
    bind('retro_set_input_poll',POLL,lambda:None);bind('retro_set_input_state',INPUT,lambda p,d,i,k:int(p==0 and d==1 and k in buttons))
    lib.retro_load_game.argtypes=[C.POINTER(Info)];lib.retro_load_game.restype=C.c_bool
    lib.retro_get_memory_data.argtypes=[C.c_uint];lib.retro_get_memory_data.restype=C.c_void_p
    lib.retro_serialize_size.restype=C.c_size_t
    lib.retro_unserialize.argtypes=[C.c_void_p,C.c_size_t];lib.retro_unserialize.restype=C.c_bool
    lib.retro_init();buf=C.create_string_buffer(data);assert lib.retro_load_game(C.byref(Info(None,C.cast(buf,C.c_void_p),len(data),None)))
    ram=lib.retro_get_memory_data(2);box=maps[0x1100000];sram=lib.retro_get_memory_data(0)
    def read(off,n=1):return C.string_at(ram+off,n)
    def step(n,keys=()):
        buttons.clear();buttons.update(keys)
        for _ in range(n):lib.retro_run()
        buttons.clear()
    def equip(i,v):
        b=C.string_at(box,16);seq=(b[9]+1)&255
        C.memmove(box+5,bytes((seq,i,v,0xa5)),4)
        step(2);a=C.string_at(box,16);assert a[9]==seq and a[10]==1,(i,v,a.hex())
    def tile_text():
        return b''.join(read(0x1000+2*(r*32+22),16) for r in (8,9))
    def check(i,v,offset):
        C.memmove(ram+0xf340+i-1,bytes([v]),1)
        equip(i,v)
        assert read(0x202)==bytes([i])
        actual=tile_text();expected=original[offset:offset+32]
        assert actual==expected,(i,v,hex(offset),hashlib.sha256(actual).hexdigest(),hashlib.sha256(expected).hexdigest())
        if i==11 and os.getenv('NATIVE_CAPTURE_DIR'):
            from PIL import Image
            target=Path(os.environ['NATIVE_CAPTURE_DIR']);target.mkdir(exist_ok=True,parents=True)
            w,h,p,b=last;Image.frombytes('RGB',(w,h),b,'raw','BGRX',p).save(target/'lamp.png')
    try:
        state=fixture.read_bytes();assert len(state)==lib.retro_serialize_size()
        assert lib.retro_unserialize(C.create_string_buffer(state),len(state)),"Test 6 state incompatible"
        step(20)
        inventory=bytes((1,2,1,3,1,1,1,1,1,1,1,1,1,1,1,0,1,1,1,2))
        C.memmove(ram+0xf340,inventory,len(inventory))
        C.memmove(ram+0xf379,b'\xff',1)
        C.memmove(ram+0xf354,b'\x01',1)
        equip(11,1);step(2,[3]);step(60)
        assert read(0x10,2)==b'\x0e\x01' and read(0x200)==b'\x04'
        # All 19 touch-accessible Y slots including alternate names.
        n=0
        for i,v in enumerate(inventory,1):
            if i==16:continue
            offset=0x6f5a9 if i==20 else 0x6f1c9+32*(i-1)
            check(i,v,offset);n+=1
        for i,v,offset in ((1,2,0x6f5e9),(1,3,0x6f609),(1,4,0x6f629),
                (5,2,0x6f549),(13,2,0x6f569),(13,3,0x6f589),(20,3,0x6f5c9)):
            check(i,v,offset);n+=1
        # The two glove ability rows are read from the original JP table.
        for j in range(2):
            actual=read(0x1000+2*((22+j)*32+4),10)
            assert actual==original[0x6f951+j*10:0x6f951+(j+1)*10]
        for row in range(2):
            for col in range(3):
                if row==col==0:continue # gloves replace this label
                offset=0x6f979+row*80+col*20
                for j in range(2):
                    actual=read(0x1000+2*((22+row*2+j)*32+4+col*5),10)
                    assert actual==original[offset+j*10:offset+(j+1)*10],(row,col,j)
        # Exercise original bottle cursor via the actual directional input;
        # no unsupported synthetic touch equip is used for bottles.
        C.memmove(ram+0xf34f,b'\x01',1)
        C.memmove(ram+0xf35c,b'\x02\x00\x00\x00',4)
        equip(15,1);step(2,[7]);step(90)
        assert read(0x202)==b'\x10' and read(0x200)==b'\x0a'
        for v in range(1,9):
            C.memmove(ram+0xf35c,bytes([v]),1);step(3)
            offset=0x6f449+(v-1)*32
            assert tile_text()==original[offset:offset+32],v
            n+=1
        print('PASS exact original JP-KR menu tilemap rows:',n,'item/bottle states; ability/glove rows; old Test6 snapshot; unchanged non-HUD asset bytes')
    finally:
        lib.retro_unload_game();lib.retro_deinit()

if __name__=='__main__':main()