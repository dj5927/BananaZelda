#!/usr/bin/env python3
"""Exercise the real native core's isolated Y command mailbox on owner-local assets.
Synthetic inventory writes are confined to this disposable in-process test
fixture only; production touches never write RAM/SRAM. No saved game touched.
"""
import ctypes as C
import os
from pathlib import Path
import sys
from test_native import ENV,VIDEO,AUDIO,BATCH,POLL,INPUT,Info,Var,Map

ADDRESS=0x1100000
MAGIC=b"BZIT\x01"
# Exact current_item_y values from pinned Hud_LookupInventoryItem old layout.
Y_ITEM=(0,3,2,14,1,10,5,6,15,16,17,9,4,8,7,12,11,18,13,19,20)


def main():
    if os.name=='nt' and os.getenv('NATIVE_DLL_DIR'):
        dll_dir=os.add_dll_directory(os.environ['NATIVE_DLL_DIR'])
    lib=C.CDLL(str(Path(sys.argv[1]).resolve()));data=Path(sys.argv[2]).read_bytes()
    callbacks=[];buttons=set();maps={}
    def bind(name,typ,fn):
        cb=typ(fn);callbacks.append(cb);f=getattr(lib,name);f.argtypes=[typ];f(cb)
    def env(cmd,p):
        if cmd==15:
            C.cast(p,C.POINTER(Var))[0].value=b'16:9';return True
        if cmd==(36|65536):
            m=C.cast(p,C.POINTER(Map))[0]
            for i in range(m.count):
                d=m.descriptors[i];maps[d.start]=(d.ptr,d.length)
            return True
        return cmd in (10,16)
    bind('retro_set_environment',ENV,env);bind('retro_set_video_refresh',VIDEO,lambda *a:None)
    bind('retro_set_audio_sample',AUDIO,lambda *a:None);bind('retro_set_audio_sample_batch',BATCH,lambda p,n:n)
    bind('retro_set_input_poll',POLL,lambda:None);bind('retro_set_input_state',INPUT,lambda p,d,i,k:int(p==0 and d==1 and k in buttons))
    lib.retro_load_game.argtypes=[C.POINTER(Info)];lib.retro_load_game.restype=C.c_bool
    lib.retro_get_memory_data.argtypes=[C.c_uint];lib.retro_get_memory_data.restype=C.c_void_p
    lib.retro_get_memory_size.argtypes=[C.c_uint];lib.retro_get_memory_size.restype=C.c_size_t
    lib.retro_serialize_size.restype=C.c_size_t
    lib.retro_serialize.argtypes=[C.c_void_p,C.c_size_t];lib.retro_serialize.restype=C.c_bool
    lib.retro_unserialize.argtypes=[C.c_void_p,C.c_size_t];lib.retro_unserialize.restype=C.c_bool
    lib.retro_init();buf=C.create_string_buffer(data);assert lib.retro_load_game(C.byref(Info(None,C.cast(buf,C.c_void_p),len(data),None)))
    ram=lib.retro_get_memory_data(2);sram=lib.retro_get_memory_data(0);box,length=maps[ADDRESS]
    assert length==16 and box and not ram<=box<ram+0x20000 and not sram<=box<sram+0x2000
    assert lib.retro_get_memory_size(0)==0x2000 and lib.retro_get_memory_size(2)==0x20000
    def read(off,n=1):return C.string_at(ram+off,n)
    def mb():return C.string_at(box,16)
    def step(n,keys=()):
        buttons.clear();buttons.update(keys)
        for _ in range(n):lib.retro_run()
        buttons.clear()
    def pulse(k,n=90):step(2,[k]);step(n)
    def request(slot,value,keys=()):
        b=mb();assert b[:5]==MAGIC and not b[8]
        seq=(b[9]+1)&255; C.memmove(box+5,bytes((seq,slot,value,0xA5)),4)
        step(1,keys);a=mb();assert not a[8] and a[9]==seq,(a,slot,value)
        return a[10]
    def state():
        n=lib.retro_serialize_size();d=C.create_string_buffer(n);assert lib.retro_serialize(d,n);return d
    try:
        step(720);assert read(0x10)[0]==0
        assert request(11,1)==3,'title must reject'
        for k in [3,3,3,8,8,8,8,8,8,3,3,3]:
            pulse(k)
            if read(0x10)[0] in (7,9,11,14) and read(0x10,2)!=b'\x0e\x03':break
        step(900)
        for i in range(26):pulse((8,0,3,1,9)[i%5],120)
        step(30)
        print('fixture module',read(0x10,2).hex(),'natural inventory',read(0xf340,20).hex(),flush=True)
        assert read(0x10)[0] in (7,9,11) and read(0x11)==b'\0',(read(0x10,2),)
        empty=next(i+1 for i,v in enumerate(read(0xf340,20)) if v==0 and i!=15)
        old=read(0x202);assert request(empty,1)==2 and read(0x202)==old,'unowned item must reject'
        # Populate a legal disposable fixture, no actual SRAM or file changed.
        inventory=bytes((1,2,1,3,2,1,1,1,1,1,1,1,3,1,1,0,1,1,1,2))
        C.memmove(ram+0xf340,inventory,len(inventory))
        before_sram=C.string_at(sram,0x2000)
        # Optional owner-local disposable core state for the ARM RA bridge QA.
        # This is not an end-user state, and must never be shipped or uploaded.
        fixture=os.getenv('NATIVE_ITEMS_TEST_STATE')
        if fixture:
            Path(fixture).write_bytes(state().raw)
        for item in range(1,21):
            if item==16:continue
            assert request(item,inventory[item-1])==1,(item,mb(),read(0x10,2),read(0x5d))
            assert read(0x202)[0]==item and read(0x303)[0]==Y_ITEM[item] and mb()[11]==item,(item,read(0x303),mb())
            assert read(0xf340,20)==inventory and C.string_at(sram,0x2000)==before_sram
        selected=read(0x202); assert request(5,1)==4 and read(0x202)==selected
        assert request(13,1)==4 and read(0x202)==selected
        assert request(16,1)==5 and read(0x202)==selected
        assert request(21,1)==5 and read(0x202)==selected
        assert request(11,1,[1])==3 and read(0x202)==selected # active Y button
        step(20);pulse(3,40);print('inventory menu',read(0x10,2).hex(),flush=True)
        assert read(0x10,2)==b'\x0e\x01' and read(0x200)==b'\x04'
        menu_fixture=os.getenv('NATIVE_ITEMS_TEST_MENU_STATE')
        if menu_fixture:
            Path(menu_fixture).write_bytes(state().raw)
        assert request(5,2)==1 and read(0x202)==b'\x05' and read(0x303)==b'\x0a'
        assert request(11,1)==1 and read(0x202)==b'\x0b'
        assert request(16,1)==5 and request(13,1)==4
        assert read(0xf340,20)==inventory and C.string_at(sram,0x2000)==before_sram
        pulse(3,40);step(10)
        assert read(0x10)[0] in (7,9,11)
        assert read(0x202)==b'\x0b' and read(0x303)==b'\x09'
        assert request(4,3)==1
        # This subsequent explicit Y input proves the normal game uses the
        # selected item. Equip itself did not consume bombs or alter inventory.
        assert read(0xf343)==b'\x03';pulse(1,10);assert read(0xf343)==b'\x02',read(0xf343)
        step(100)
        saved=state();before=mb();C.memmove(box+5,bytes(((before[9]+1)&255,11,1,0xA5)),4)
        assert state().raw==saved.raw,'mailbox must not serialize'
        assert lib.retro_unserialize(saved,len(saved)) and mb()[8]==0
        print('PASS real game title/unowned/stale/gear gates, open inventory menu touch and selection preserved after close, 19 Y items and exact HUD mappings; explicit Y consumed bomb, equip did not; mailbox omitted from save',flush=True)
        before=mb();C.memmove(box+5,bytes(((before[9]+1)&255,5,2,0xA5)),4)
        lib.retro_reset();assert mb()[:5]==MAGIC and mb()[8]==0
    finally:
        lib.retro_unload_game();lib.retro_deinit()

if __name__=='__main__':main()