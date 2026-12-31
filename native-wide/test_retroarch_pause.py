#!/usr/bin/env python3
"""Actual ARM firmware RA first F pause/resume with native heartbeat.
The only synthetic input is the companion event (physical pad is not needed).
All state/config stay in a temporary directory, with owner-local data only.
"""
import os,pathlib,subprocess,sys,tempfile,threading,time
from unittest.mock import patch
ROOT=pathlib.Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT),str(ROOT/'tests')]
from smz3 import emu,zelda
from test_banana_menu import Backend

def run(root,ra,core,data):
    root,ra,core,data=map(lambda x:str(pathlib.Path(x).resolve()),(root,ra,core,data))
    with tempfile.TemporaryDirectory(prefix='zelda-pause-') as tmp:
        p=pathlib.Path(tmp);cfg=p/'qa.cfg'
        # Simulate a stock/user config that explicitly ENABLES every OSD
        # category; the real generated appendconfig must supersede them.
        settings={k:("true" if v=="false" else "1") for k,v in emu.NATIVE_SILENT_OSD.items()}
        settings.update({'video_driver':'null','audio_driver':'null','input_driver':'null','joypad_driver':'null','video_vsync':'false','stdin_cmd_enable':'true','network_cmd_enable':'false','cheevos_enable':'false','audio_enable':'false','config_save_on_exit':'true','savestate_auto_save':'false','savestate_auto_load':'false','savefile_directory':tmp,'savestate_directory':tmp,'system_directory':tmp,'quit_press_twice':'false'})
        cfg.write_text('\n'.join(f'{k} = "{v}"' for k,v in settings.items())+'\n')
        scratch=p/'profile'
        generated=emu.Emulator(command=['config-only'])
        with patch('smz3.emu.subprocess.Popen'), patch('smz3.emu.threading.Thread'):
            generated.start(data,str(scratch),{'native_core':core,'native_fps':True,'top_messages':True},None)
        generated.log.close()
        append=scratch/'companion.cfg'
        # Use only the generated OSD/input controls on the headless QA
        # profile, leaving hardware/rendering and storage setup in QA base.
        controls=dict(line.split(' = ',1) for line in append.read_text().splitlines())
        keys=tuple(emu.NATIVE_SILENT_OSD)+('input_menu_toggle','input_pause_toggle','input_fps_toggle')
        append.write_text('\n'.join(f'{k} = {controls[k]}' for k in keys)+'\n')
        env=dict(os.environ,HOME=tmp,XDG_CONFIG_HOME=tmp,XDG_RUNTIME_DIR=tmp)
        runner=emu.Emulator();runner.native_menu=True;runner.log=open(p/'ra.log','wb')
        proc=subprocess.Popen(['qemu-aarch64','-L',root,'-E','LD_LIBRARY_PATH=/lib:/usr/lib',ra,'--verbose','--config',str(cfg),'--appendconfig',str(append),'-L',core,data],cwd=tmp,env=env,stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=runner.log)
        runner.proc=proc
        threading.Thread(target=runner._read,args=(proc,runner.replies),daemon=True).start()
        threading.Thread(target=runner._press,args=(proc,runner.keys),daemon=True).start()
        zelda.set_fonts();app=zelda.Companion(Backend(),runner,p/'owned.sfc',p,native_assets=data,native_core=core)
        def tap(k):app.input(('key',k,True));app.input(('key',k,False))
        def heartbeat():return int.from_bytes(runner.read(0x1100000,16)[13:16],'little')
        def assert_running(wanted):
            a=heartbeat();time.sleep(.45);b=heartbeat();assert (a!=b)==wanted,(a,b,wanted)
        try:
            time.sleep(4);deadline=time.monotonic()+12
            while True:
                try:assert_running(True);break
                except emu.EmuError:
                    if time.monotonic()>=deadline:raise
                    time.sleep(.3)
            a=zelda.read_snapshot(runner,True,True)['frame_ticks'];t=time.monotonic()
            rate=zelda.FrameRate();rate.sample(a,t)
            time.sleep(.85)
            b=zelda.read_snapshot(runner,True,True)['frame_ticks']
            fps=rate.sample(b,time.monotonic());assert fps is not None and fps>0
            print('PASS real lower FPS counter',fps,'frames/s (virtual test)',flush=True)
            tap(316);assert app.menu.opened;assert_running(False)
            tap(316);assert not app.menu.opened;assert_running(True)
            # Reproduce first F close being lost by transport, confirming the
            # retry observes that the real core is still paused before toggling.
            tap(316);assert_running(False);send=runner.send;dropped=[]
            def lose_once(line):
                if line=='PAUSE_TOGGLE' and not dropped:dropped.append(line);return True
                return send(line)
            runner.send=lose_once;tap(316);runner.send=send;assert dropped and not app.menu.opened;assert_running(True)
            # First-launch/preexisting pause with stale shadow must still be
            # resumed on the first F close (there is no independent F+B now).
            runner.send('PAUSE_TOGGLE');time.sleep(.5);assert_running(False);runner.paused=False
            tap(316);assert app.menu.opened;assert_running(False);tap(316);assert not app.menu.opened;assert_running(True)
            for key in (304,307,308):
                app.input(('key',316,True));tap(key);app.input(('key',316,False));assert not app.menu.opened;assert_running(True)
            print('PASS actual firmware first F pause/resume, one lost resume recovery, prepaused stale shadow and retired F chords',root,flush=True)
        except Exception:
            print((p/'ra.log').read_text(errors='replace')[-5000:],flush=True)
            raise
        finally:
            app.close()
            if proc.poll() is None:proc.terminate();proc.wait(timeout=5)
        assert proc.returncode==0
        effective=dict(line.split(' = ',1) for line in cfg.read_text().splitlines() if ' = ' in line)
        for k,v in emu.NATIVE_SILENT_OSD.items():
            assert effective.get(k)==f'"{v}"',(k,effective.get(k),v)
        print('PASS actual RetroArch config precedence: all native top notifications, pause widget and FPS disabled',root,flush=True)
if __name__=='__main__':run(*sys.argv[1:])