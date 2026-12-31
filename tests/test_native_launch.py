import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from smz3 import emu, zelda_rom

class NativeLaunchTests(unittest.TestCase):
    def test_duo_uses_firmware_rotation(self):
        self.check_config({'BANANA_TOP':'DSI-1','BANANA_BOTTOM':'DP-1','BANANA_TOP_ROTATION':'270',
                           'SDL_BANANA_READBACK':'1','EGL_PLATFORM':'surfaceless'}, True)
    def test_rgds_keeps_original_backend(self):
        self.check_config({'BANANA_TOP':'DSI-2','BANANA_BOTTOM':'DSI-1','BANANA_TOP_ROTATION':'0'}, False)
    def check_config(self, env, duo):
        with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ,env,clear=True), \
             patch('smz3.emu.subprocess.Popen') as proc, patch('smz3.emu.threading.Thread'):
            runner=emu.Emulator(command=['fake-retroarch'])
            saves=str(Path(tmp)/'old-profile'/'saves')
            folder=str(Path(tmp)/'test4')
            runner.start('test.dat',folder,{'native_core':'test.so','native_view':'16:9','save_dir':saves,'top_messages':True,'native_fps':True},23)
            runner.log.close()
            cfg=(Path(folder)/'companion.cfg').read_text()
            child=proc.call_args.kwargs['env']
            self.assertIn(f'savefile_directory = "{saves}"',cfg)
            self.assertIn('input_player1_analog_dpad_mode = "1"',cfg)
            for k,v in emu.NATIVE_SILENT_OSD.items():
                self.assertIn(f'{k} = "{v}"',cfg)
            for k in ('input_menu_toggle','input_pause_toggle','input_fps_toggle'):
                self.assertIn(f'{k} = "nul"',cfg)
            self.assertEqual(proc.call_args.kwargs['pass_fds'],(23,))
            if duo:
                for key,value in {'video_rotation':'1','video_context_driver':'kms','video_fullscreen_x':'1080',
                                  'video_fullscreen_y':'1920','video_driver':'gl'}.items():
                    self.assertIn(f'{key} = "{value}"',cfg)
                for key in ('BANANA_NATIVE_MENU_ROTATION','BANANA_DUO_OZONE_PORTRAIT_TRIAL','BANANA_DUO_OSD_PORTRAIT'):
                    self.assertEqual(child[key],'1')
                self.assertNotIn('SDL_BANANA_READBACK',child)
                self.assertNotIn('EGL_PLATFORM',child)
            else:
                self.assertNotIn('video_rotation',cfg)
                self.assertNotIn('BANANA_NATIVE_MENU_ROTATION',child)
    def test_legacy_top_messages_not_changed(self):
        with tempfile.TemporaryDirectory() as tmp, patch('smz3.emu.subprocess.Popen'), patch('smz3.emu.threading.Thread'):
            runner=emu.Emulator(command=['fake-retroarch'])
            runner.start('test.sfc',tmp,{'top_messages':True},23);runner.log.close()
            cfg=(Path(tmp)/'companion.cfg').read_text()
            self.assertNotIn('video_font_enable',cfg)
            self.assertNotIn('notification_show_autoconfig',cfg)

    def test_known_profile_preserves_only_sram(self):
        old='aef73f65f4fa6220aff550b293720e2978977c4272d3f3bd5dc7ee1c25d83edb'
        new='9848ea8663d70b896b2b9ba17263cdb1590002a256e04213825170f8fc44bd45'
        self.assertEqual(zelda_rom.native_save_identity(new),old)
        self.assertEqual(zelda_rom.native_save_identity(old),old)
        self.assertEqual(zelda_rom.native_save_identity('other'),'other')

if __name__=='__main__':unittest.main()