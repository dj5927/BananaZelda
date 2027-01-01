import os
from pathlib import Path
import struct
import tempfile
import unittest
from unittest.mock import patch
from smz3 import native_msu, zelda

class Backend:
    def __init__(self, events):self.events=iter(events);self.captures=[];self.frames=[]
    def menu_capture(self, on):self.captures.append(on)
    def present(self, top, bottom):self.frames.append(bottom)
    def poll(self, wait):return [next(self.events)]

class MsuTests(unittest.TestCase):
    def test_choice_both_and_cancel(self):
        zelda.set_fonts()
        for events, result in [
            ([("key",305,True)],False),
            ([("key",547,True),("key",305,True),("key",305,True)],True),
            ([("key",304,True)],None),
            ([("touch","down",470,350),("touch","up",470,350),
              ("touch","down",470,350),("touch","up",470,350)],True),
        ]:
            b=Backend(events)
            self.assertIs(native_msu.choose(b,Path("msu")),result)
            self.assertEqual(b.captures,[True,False])
            self.assertTrue(any(op[0]=="t" and "배경음악이 나오지" in op[3] for op in b.frames[0]))
    def test_preferences_and_strict_mode(self):
        with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ,{},clear=True):
            d=Path(tmp);pref=d/"mode"
            self.assertIsNone(native_msu.read_mode(pref))
            native_msu.save_mode(pref,True)
            self.assertIs(native_msu.read_mode(pref),True)
            native_msu.configure(d,True)
            self.assertEqual(os.environ["BANANA_ZELDA_MSU_PREFIX"],str(d/"msu1-"))
            native_msu.save_mode(pref,False)
            self.assertIs(native_msu.read_mode(pref),False)
            native_msu.configure(d,False)
            self.assertNotIn("BANANA_ZELDA_MSU_PREFIX",os.environ)
    def test_header_and_loop_validation(self):
        with tempfile.TemporaryDirectory() as tmp:
            d=Path(tmp)
            (d/"msu1-1.pcm").write_bytes(b"MSU1"+struct.pack("<Ihh",0,250,-250))
            (d/"msu1-2.pcm").write_bytes(b"MSU1"+struct.pack("<Ihh",1,250,-250))
            (d/"msu1-3.pcm").write_bytes(b"MSU1")
            self.assertEqual(native_msu.track_count(d),1)
    def test_one_alternate_prefix_without_mixing(self):
        with tempfile.TemporaryDirectory() as tmp:
            d=Path(tmp)
            b=b"MSU1"+struct.pack("<Ihh",0,250,-250)
            (d/"alttp_msu-1.pcm").write_bytes(b)
            (d/"alttp_msu-2.pcm").write_bytes(b)
            self.assertEqual(native_msu.pack(d),("alttp_msu-",2))
            (d/"other-1.pcm").write_bytes(b)
            self.assertEqual(native_msu.pack(d),("msu1-",0))
            (d/"msu1-1.pcm").write_bytes(b)
            self.assertEqual(native_msu.pack(d),("msu1-",1))

if __name__=="__main__":unittest.main()
