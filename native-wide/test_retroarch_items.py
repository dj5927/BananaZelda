#!/usr/bin/env python3
"""Actual firmware RA command bridge for native item mailbox, under QEMU.
All data and states are temporary, title stays unmodified and requests reject.
"""
import os, pathlib, queue, subprocess, sys, tempfile, threading, time
ADDR=0x1100000
MAGIC=b"BZIT\x01"

def run(root,ra,core,data):
    root,ra,core,data=(str(pathlib.Path(x).resolve()) for x in (root,ra,core,data))
    with tempfile.TemporaryDirectory(prefix='zelda-item-ra-') as tmp:
        p=pathlib.Path(tmp); cfg=p/'qa.cfg'
        cfg.write_text('\n'.join(f'{k} = "{v}"' for k,v in {
            'video_driver':'null','audio_driver':'null','input_driver':'null','joypad_driver':'null',
            'video_fullscreen':'false','video_vsync':'false','audio_enable':'false','stdin_cmd_enable':'true',
            'network_cmd_enable':'false','cheevos_enable':'false','config_save_on_exit':'false',
            'savestate_auto_save':'false','savestate_auto_load':'false','savefile_directory':tmp,
            'savestate_directory':tmp,'system_directory':tmp,'core_options_path':str(p/'options.cfg'),
            'savestate_file_compression':'false','sort_savestates_enable':'false','sort_savestates_by_content_enable':'false'
        }.items())+'\n')
        env=dict(os.environ,HOME=tmp,XDG_CONFIG_HOME=tmp,XDG_RUNTIME_DIR=tmp)
        proc=subprocess.Popen(['qemu-aarch64','-L',root,'-E','LD_LIBRARY_PATH=/lib:/usr/lib',ra,'--config',str(cfg),'-L',core,data],cwd=tmp,env=env,stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,bufsize=1)
        q=queue.Queue();history=[]
        threading.Thread(target=lambda:[q.put(x.strip()) for x in proc.stdout],daemon=True).start()
        def ask(cmd,prefix):
            proc.stdin.write(cmd+'\n');proc.stdin.flush();deadline=time.monotonic()+8
            while time.monotonic()<deadline:
                try:s=q.get(timeout=.2)
                except queue.Empty:
                    if proc.poll() is not None:break
                    continue
                history.append(s)
                # RA LOAD_STATE_SLOT acknowledges without a newline on some
                # firmware; the next reply can share that physical line.
                if prefix in s:return s.split(prefix,1)[1]
            raise RuntimeError((cmd,history[-10:]))
        def read(addr,n):return bytes.fromhex(ask(f'READ_CORE_MEMORY {addr:x} {n}',f'READ_CORE_MEMORY {addr:x} '))
        try:
            time.sleep(4);before=read(ADDR,16);assert len(before)==16 and before[:5]==MAGIC,before
            inventory=read(0x7ef340,20);selected=read(0x7e0202,1);seq=(before[9]+1)&255
            # Title input must fail safely; proves actual RA custom descriptor
            # write reaches core, core executes the handshake, not game memory.
            response=ask(f'WRITE_CORE_MEMORY {ADDR+5:x} {seq:02X} 0B 01 A5',f'WRITE_CORE_MEMORY {ADDR+5:x} ')
            print('item write reply',response,flush=True);assert response.split()[0]=='4',response
            deadline=time.monotonic()+8
            while True:
                after=read(ADDR,16)
                if after[8]==0 and after[9]==seq:break
                assert time.monotonic()<deadline,after;time.sleep(.05)
            assert after[10]==3,after
            assert read(0x7ef340,20)==inventory and read(0x7e0202,1)==selected
            print('PASS actual RA isolated mailbox write/ack + safe title rejection; inventory unchanged',root,flush=True)
            fixture=os.getenv('NATIVE_ITEMS_TEST_STATE')
            if fixture:
                payload=pathlib.Path(fixture).read_bytes()
                assert payload.startswith(b'BZJPKR01') and len(payload)>270000
                proc.stdin.write('SAVE_STATE\n');proc.stdin.flush();deadline=time.monotonic()+10
                saved=None
                while time.monotonic()<deadline:
                    saved=next((f for f in p.rglob('*.state') if f.stat().st_size>=len(payload)),None)
                    if saved:break
                    time.sleep(.1)
                assert saved,'RA generated state missing'
                raw=saved.read_bytes();off=raw.find(b'BZJPKR01')
                assert off>=0 and raw.count(b'BZJPKR01')==1 and off+len(payload)<=len(raw)
                saved.write_bytes(raw[:off]+payload+raw[off+len(payload):])
                proc.stdin.write('LOAD_STATE_SLOT 0\n');proc.stdin.flush();time.sleep(1.0);deadline=time.monotonic()+15
                while True:
                    module=read(0x7e0010,2)
                    expected=bytes.fromhex(os.getenv('NATIVE_ITEMS_TEST_MODULE','0700'))
                    if module==expected:break
                    assert time.monotonic()<deadline,module;time.sleep(.1)
                real=read(0x7ef340,20);assert real[3]==3 and real[10]==1,real
                for item,value,y_mode in [(11,1,9),(4,3,1)]:
                    before=read(ADDR,16);seq=(before[9]+1)&255
                    response=ask(f'WRITE_CORE_MEMORY {ADDR+5:x} {seq:02X} {item:02X} {value:02X} A5',f'WRITE_CORE_MEMORY {ADDR+5:x} ')
                    assert response.split()[0]=='4',response;deadline=time.monotonic()+8
                    while True:
                        after=read(ADDR,16)
                        if after[8]==0 and after[9]==seq:break
                        assert time.monotonic()<deadline,after;time.sleep(.05)
                    assert after[10]==1 and after[11]==item,after
                    assert read(0x7e0202,1)==bytes([item]) and read(0x7e0303,1)==bytes([y_mode])
                    assert read(0x7ef340,20)==real
                print('PASS actual RA core state module'+expected.hex()+'; positive equip lamp and bombs on real mailbox, HUD/action selection correct, inventory untouched',root,flush=True)
        finally:
            if proc.poll() is None:
                proc.stdin.write('QUIT\n');proc.stdin.flush()
                try:proc.wait(timeout=5)
                except subprocess.TimeoutExpired:proc.terminate();proc.wait(timeout=5)
            if history:print('last RA lines:',history[-8:],flush=True)

if __name__=='__main__':
    if len(sys.argv)!=5:raise SystemExit('usage: test_retroarch_items.py <root> <retroarch> <core> <data>')
    run(*sys.argv[1:])