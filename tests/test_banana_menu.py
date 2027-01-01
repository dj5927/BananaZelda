import json
from pathlib import Path
from types import SimpleNamespace
import tempfile
import threading
import unittest
from smz3 import zelda, emu
from test_zelda_standalone import MockBackend, MockEmu, fake_parts

class Backend(MockBackend):
    def __init__(self):super().__init__();self.captures=[];self.display=SimpleNamespace(panels=[SimpleNamespace(w=1920,h=1080)])
    def menu_capture(self,on):self.captures.append(on)
class Emulator(MockEmu):
    def set_paused(self,on):
        old=self.paused;self.paused=on;self.commands.append(('paused',on));return old
    def toggle_fast(self):self.fast=not self.fast;self.commands.append('fast')
    def press(self,key):self.commands.append(key)
    def reset(self):self.commands.append('reset')
    def set_shader(self,path):self.commands.append(('shader',path))

class NativeMenuTests(unittest.TestCase):
    def setUp(self):
        zelda.set_fonts();self.temp=tempfile.TemporaryDirectory();self.backend=Backend();self.emulator=Emulator()
        self.c=zelda.Companion(self.backend,self.emulator,Path(self.temp.name)/'owned.sfc',self.temp.name,
                  Path(self.temp.name)/'jpkr.dat',Path(self.temp.name)/'native.so')
        self.c.cache.service=lambda *a:False
    def tearDown(self):self.c.close();self.temp.cleanup()
    def key(self,k,v):self.c.input(('key',k,v))
    def tap(self,k):self.key(k,True);self.key(k,False)
    def test_f_tap_menu_pause_resume(self):
        self.key(316,True);self.assertFalse(self.c.menu.opened)
        self.key(316,False);self.assertTrue(self.c.menu.opened);self.assertTrue(self.emulator.paused)
        self.c.draw();self.assertTrue(any(op[0]=='t' and 'F+R2' in op[3] for op in self.backend.bottom))
        self.tap(316);self.assertFalse(self.c.menu.opened);self.assertFalse(self.emulator.paused)
        self.assertEqual(self.backend.captures,[True,False]);self.assertNotIn('MENU_TOGGLE',self.emulator.commands)
    def test_msu_setting_changes_next_launch_only(self):
        from smz3 import native_msu
        self.c.msu_pref=Path(self.temp.name)/"msu-mode.txt"
        native_msu.save_mode(self.c.msu_pref,False)
        self.tap(316);self.c.menu.change_page("settings")
        self.c.menu.row=next(i for i,row in enumerate(self.c.menu.rows()) if row[0]=="msu")
        self.tap(547)
        self.assertIs(native_msu.read_mode(self.c.msu_pref),True)
        self.assertTrue(self.emulator.paused)
        self.tap(546)
        self.assertIs(native_msu.read_mode(self.c.msu_pref),False)
        self.tap(316)
        self.assertFalse(self.emulator.paused)
    def test_f_r2_both_release_orders(self):
        for first,last in ((313,316),(316,313)):
            self.key(316,True);self.key(313,True);self.key(first,False);self.key(last,False)
            self.assertFalse(self.c.menu.opened)
        self.assertEqual(self.emulator.commands.count('fast'),2);self.assertEqual(self.backend.captures,[])
        self.tap(316);self.assertTrue(self.c.menu.opened)
    def test_removed_f_chords_and_modal_keys_are_not_hotkeys(self):
        for key in (304,307,308):
            self.key(316,True);self.key(key,True);self.key(key,False);self.key(316,False)
            self.assertFalse(self.c.menu.opened);self.assertFalse(self.emulator.paused)
        self.assertNotIn('FPS_TOGGLE',self.emulator.commands)
        self.tap(316);self.assertTrue(self.c.menu.opened)
        self.tap(545);self.assertEqual(self.c.menu.row,1)
        self.tap(547);self.assertEqual(self.emulator.slot,1)
        self.tap(304);self.assertFalse(self.c.menu.opened)
        self.assertNotIn('MENU_TOGGLE',self.emulator.commands)
    def test_menu_confirm_load_and_resume_even_preexisting_pause(self):
        self.emulator.paused=True;self.tap(316);self.c.menu.row=3;self.tap(305)
        self.assertEqual(self.c.menu.confirm,'load');self.tap(305);self.assertNotIn('load',self.emulator.commands)
        self.tap(305);self.tap(547);self.tap(305);self.assertIn('load',self.emulator.commands)
        self.tap(316);self.assertFalse(self.emulator.paused)
    def test_ratio_setting_persists_and_applies_on_restart(self):
        self.tap(316);self.c.menu.row=5;self.tap(305);self.assertEqual(self.c.menu.page,'settings')
        self.tap(547);self.assertEqual(self.c.menu.prefs['view'],'4:3')
        self.assertEqual(json.loads((Path(self.temp.name)/'banana-menu.json').read_text())['view'],'4:3')
        self.c.menu.row=5;self.tap(305);self.c.draw()
        self.assertTrue(any(op[0]=='t' and op[3]=='F+R2' for op in self.backend.bottom))
        self.tap(304);self.tap(304);self.tap(316)
        self.c.start();self.assertEqual(self.emulator.opts['native_view'],'4:3')
    def test_fps_local_only_measures_real_counter(self):
        self.assertFalse(self.c.menu.prefs['fps'])
        self.c.menu.toggle_fps()
        self.assertTrue(self.c.menu.prefs['fps'])
        self.assertNotIn('FPS_TOGGLE',self.emulator.commands)
        rate=self.c.frame_rate
        self.assertIsNone(rate.sample(0xffffe0,10.0))
        self.assertEqual(rate.sample(28,11.0),60) # includes 24-bit wrap
        self.c.draw()
        self.assertTrue(any(op[0]=='t' and op[3]=='FPS 60' for op in self.backend.bottom))
        self.assertEqual(rate.sample(148,12.0),120)
        self.assertIsNone(rate.sample(150,15.0)) # stale timing; no phantom rate
        self.c.menu.toggle_fps();self.c.draw()
        self.assertFalse(any(op[0]=='t' and op[3].startswith('FPS ') for op in self.backend.bottom))
        self.assertNotIn('FPS_TOGGLE',self.emulator.commands)
        self.assertFalse(json.loads((Path(self.temp.name)/'banana-menu.json').read_text())['fps'])

    def test_touch_settings_does_not_invoke_retroarch_menu(self):
        self.c.tab=2;self.c.draw();hit=next(h for h in self.c.canvas.hits if h['key']=='menu');x,y,w,h=hit['box'];x+=w/2;y+=h/2
        self.c.input(('touch','down',x,y));self.c.input(('touch','up',x,y));self.assertTrue(self.c.menu.opened)
        self.assertNotIn('MENU_TOGGLE',self.emulator.commands)
    def test_right_stick_cycles_tabs_and_ignores_open_menu(self):
        for expected in (1,2,0):
            self.c.input(('rightstick',1));self.assertEqual(self.c.tab,expected)
        self.c.input(('rightstick',-1));self.assertEqual(self.c.tab,2)
        self.tap(316);self.c.input(('rightstick',-1));self.assertEqual(self.c.tab,2)
        self.tap(316);self.c.input(('rightstick',-1));self.assertEqual(self.c.tab,1)

    def test_f_chords_and_menu_preserve_current_tab(self):
        for tab in range(3):
            self.c.tab=tab
            # Both hotkey orders and the retired F+Down tab binding.
            for key in (313,311,310,545):
                self.key(316,True);self.key(key,True)
                self.c.input(('rightstick',1))
                self.key(key,False);self.key(316,False)
                self.assertEqual(self.c.tab,tab)
            self.tap(316);self.assertTrue(self.c.menu.opened)
            self.c.input(('rightstick',-1));self.tap(316)
            self.assertEqual(self.c.tab,tab)

    def test_items_touch_only_owned_y_items_highlights_selected(self):
        from unittest.mock import patch
        parts=fake_parts();inventory=parts[zelda.READS[2]]
        inventory[0]=2;inventory[4]=1 # usable bow and mushroom, not powder
        snap=zelda.parse_snapshot(parts);snap['selected_item']=5
        self.c.snapshot=snap;self.c.items=snap['items'];self.c.tab=1;self.c.draw()
        keys={h['key'] for h in self.c.canvas.hits}
        self.assertIn('equip_bow',keys);self.assertIn('equip_mushroom',keys)
        for k in ('equip_powder','equip_hookshot','equip_sword','equip_shield','equip_mail'):
            self.assertNotIn(k,keys)
        self.assertTrue(any(op[0]=='t' and op[3]=='Y' for op in self.backend.bottom))
        hit=next(h for h in self.c.canvas.hits if h['key']=='equip_bow');x,y,w,h=hit['box'];x+=w/2;y+=h/2
        with patch('smz3.zelda.zelda_items.equip',return_value=(True,'OK')) as equip:
            self.c.input(('touch','down',x,y));self.c.input(('touch','up',x,y));equip.assert_called_once_with(self.emulator,'bow',snap)
        self.c.snapshot['equip_ready']=False;self.c.draw()
        self.assertFalse(any(h['key'].startswith('equip_') for h in self.c.canvas.hits))

        # A real in-game Start inventory menu is module 14/submodule 1;
        # unlike the map, message, save or other submodules it allows equip.
        parts[zelda.READS[0]][0:2]=bytes((14,1))
        parts[zelda.READS[1]][0]=7
        self.c.snapshot=zelda.parse_snapshot(parts);self.c.draw()
        self.assertTrue(self.c.snapshot['equip_ready'])
        self.assertIn('equip_bow',{h['key'] for h in self.c.canvas.hits})
        parts[zelda.READS[0]][1]=2
        self.assertFalse(zelda.parse_snapshot(parts)['equip_ready'])

    def test_failed_pause_returns_capture(self):
        def fail(*args):raise emu.EmuError('no pause')
        self.emulator.set_paused=fail;self.tap(316);self.assertFalse(self.c.menu.opened);self.assertEqual(self.backend.captures,[True,False])

class CommandOrderTests(unittest.TestCase):
    def test_exit_pauses_before_cleanup_and_quits_without_resume(self):
        from unittest.mock import Mock
        runner=emu.Emulator();runner.proc=Mock();runner.proc.poll.return_value=None
        runner.native_menu=True;runner.proc.returncode=0;commands=[]
        runner.send=lambda cmd:(commands.append(cmd) or True)
        runner.proc.terminate.side_effect=lambda:commands.append('SIGTERM')
        worker=threading.Thread(target=runner._press,args=(runner.proc,runner.keys),daemon=True)
        worker.start();runner.press('SAVE_STATE');runner.stop()
        self.assertIn('PAUSE_TOGGLE',commands);self.assertEqual(commands[-1],'SIGTERM')
        self.assertLess(commands.index('SAVE_STATE'),commands.index('SIGTERM'))
        runner.proc.poll.return_value=0
        worker.join(.6)
        runner.proc=Mock();runner.proc.poll.return_value=None;runner.proc.returncode=0;commands.clear()
        runner.proc.terminate.side_effect=lambda:commands.append('SIGTERM')
        worker=threading.Thread(target=runner._press,args=(runner.proc,runner.keys),daemon=True)
        worker.start();runner.paused=True;runner.stop();self.assertEqual(commands,['SIGTERM'])
        runner.proc.poll.return_value=0;worker.join(.6)

    def test_pause_resume_follows_pending_save(self):
        from unittest.mock import Mock
        runner=emu.Emulator();runner.proc=Mock();runner.proc.poll.return_value=None
        runner.paused=False;runner.native_menu=True;commands=[]
        actual=[False]
        def send(command):
            commands.append(command)
            if command=='PAUSE_TOGGLE':actual[0]=not actual[0]
            return True
        runner.send=send;runner._native_paused=lambda:actual[0]
        worker=threading.Thread(target=runner._press,args=(runner.proc,runner.keys),daemon=True)
        worker.start()
        try:
            self.assertFalse(runner.set_paused(True))
            runner.save_state();self.assertTrue(runner.set_paused(False))
            self.assertEqual(commands,['PAUSE_TOGGLE','SAVE_STATE','PAUSE_TOGGLE'])
        finally:
            runner.proc.poll.return_value=0;worker.join(timeout=1)

if __name__=='__main__':unittest.main()