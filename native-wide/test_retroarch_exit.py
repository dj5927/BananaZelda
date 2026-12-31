import os, pathlib, queue, subprocess, sys, tempfile, threading, time, struct, zlib
sys.path.insert(0,str(pathlib.Path.cwd()))
from smz3.emu import Emulator
root,ra,core,data=(str(pathlib.Path(x).resolve()) for x in sys.argv[1:])
for mode in ('sigterm',):
 with tempfile.TemporaryDirectory(prefix='zelda-exit-') as tmp:
  p=pathlib.Path(tmp);cfg=p/'qa.cfg';cfg.write_text('\n'.join(f'{k} = "{v}"' for k,v in {'video_driver':'null','audio_driver':'null','input_driver':'null','joypad_driver':'null','video_vsync':'false','stdin_cmd_enable':'true','network_cmd_enable':'false','cheevos_enable':'false','audio_enable':'false','config_save_on_exit':'false','savestate_file_compression':'false','sort_savestates_enable':'false','savestate_auto_save':'false','savestate_auto_load':'false','savefile_directory':tmp,'savestate_directory':tmp,'system_directory':tmp,'autosave_interval':'15','sort_savefiles_enable':'false','sort_savefiles_by_content_enable':'false'}.items())+'\n')
  env=dict(os.environ,HOME=tmp,XDG_CONFIG_HOME=tmp,XDG_RUNTIME_DIR=tmp)
  proc=subprocess.Popen(['qemu-aarch64','-L',root,'-E','LD_LIBRARY_PATH=/lib:/usr/lib',ra,'--config',str(cfg),'-L',core,data],cwd=tmp,env=env,stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,bufsize=1)
  q=queue.Queue();threading.Thread(target=lambda:[q.put(x.strip()) for x in proc.stdout],daemon=True).start()
  def ask(cmd,prefix):
   proc.stdin.write(cmd+'\n');proc.stdin.flush();deadline=time.monotonic()+8
   while time.monotonic()<deadline:
    try:s=q.get(timeout=.2)
    except queue.Empty:continue
    if prefix in s:return s.split(prefix,1)[1]
   raise RuntimeError(cmd)
  try:
   time.sleep(4);assert ask('READ_CORE_MEMORY 7e0010 2','READ_CORE_MEMORY 7e0010 ')
   # Write a marker only in disposable SRAM tail, never any user file.
   assert ask('WRITE_CORE_MEMORY 1001ff0 12 34 56 78','WRITE_CORE_MEMORY 1001ff0 ').strip()=='4'
   assert ask('READ_CORE_MEMORY 1001ff0 4','READ_CORE_MEMORY 1001ff0 ').strip().lower()=='12 34 56 78'
   runner=Emulator();runner.proc=proc;runner.native_menu=True;runner.native_state_dir=tmp;runner.native_state_stem=pathlib.Path(data).stem
   def send(cmd):
    proc.stdin.write(cmd+'\n');proc.stdin.flush();return True
   runner.send=send
   threading.Thread(target=runner._press,args=(proc,runner.keys),daemon=True).start()
   t=time.monotonic();runner.press('SAVE_STATE');runner.stop();assert proc.returncode==0
   state=next(p.rglob('*.state'));raw=state.read_bytes();off=raw.index(b'BZJPKR01');size=struct.unpack_from('<I',raw,off+16)[0];crc=struct.unpack_from('<I',raw,off+28)[0];assert size>270000 and zlib.crc32(raw[off+32:off+32+size])==crc
   print('EXIT with queued state',root,proc.returncode,time.monotonic()-t,'state bytes',state.stat().st_size,flush=True)
   saves=list(p.rglob('*.srm'));assert saves,saves;raw=saves[0].read_bytes();assert raw[0x1ff0:0x1ff4]==b'\x12\x34\x56\x78',(len(raw),raw[0x1ff0:0x1ff4]);print('SRAM flushed',len(raw),flush=True)
  finally:
   if proc.poll() is None:proc.terminate();proc.wait(timeout=5)