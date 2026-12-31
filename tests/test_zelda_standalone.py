import hashlib
from pathlib import Path
import struct
import tempfile
import unittest
from unittest.mock import patch
from zipfile import ZipFile

from smz3 import zelda, zelda_rom, ui

class RomTests(unittest.TestCase):
    def setUp(self):
        self.data = bytes(0x200000)
        self.sha = hashlib.sha256(self.data).hexdigest()

    def test_reject_random_rom(self):
        self.assertIsNone(zelda_rom.identify(self.data))
        self.assertIsNone(zelda_rom.identify(b"small"))

    def test_single_zip_header_and_duplicate(self):
        with tempfile.TemporaryDirectory() as d, patch.object(zelda_rom, "KR_SHA256", self.sha):
            root = Path(d)
            p = root / "anything.sfc"
            p.write_bytes(self.data)
            archive = root / "any.zip"
            with ZipFile(archive, "w") as z:
                z.writestr("headered.smc", bytes(512) + self.data)
            self.assertEqual(zelda_rom.locate([p]), zelda_rom.locate([archive]))
            paths = zelda_rom.discover([root])
            self.assertEqual(len(paths), 2)
            original = p.read_bytes()
            rom, folder = zelda_rom.materialize(zelda_rom.locate(paths), root/"private")
            self.assertEqual(rom.read_bytes(), original)
            self.assertEqual(zelda_rom.materialize(zelda_rom.locate([archive]),root/"private"),(rom,folder))
            self.assertEqual(p.read_bytes(), original)

    def test_corrupt_cache_never_overwritten(self):
        with tempfile.TemporaryDirectory() as d:
            match = ("ko",self.sha,self.data)
            rom, folder = zelda_rom.materialize(match,d)
            rom.write_bytes(b"conflict")
            with self.assertRaises(zelda_rom.RomError):
                zelda_rom.materialize(match,d)
            self.assertEqual(rom.read_bytes(),b"conflict")

def fake_parts(module=7, inside=True, x=0x80, y=0x90):
    b, ctl, z = bytearray(0x92), bytearray(3), bytearray(0x50)
    b[0], b[0x0b] = module, int(inside)
    struct.pack_into("<H",b,0x22-0x10,x)
    struct.pack_into("<H",b,0x20-0x10,y)
    struct.pack_into("<H",b,0xA0-0x10,0x104)
    b[0x7A] = 0x40
    z[0x59-0x40],z[0x6C-0x40],z[0x6D-0x40] = 1,24,16
    return dict(zip(zelda.READS,[b,ctl,z]))

class SnapshotTests(unittest.TestCase):
    def test_title_not_gameplay(self):
        self.assertIsNone(zelda.parse_snapshot(fake_parts(1))["items"])

    def test_current_room_and_item(self):
        s=zelda.parse_snapshot(fake_parts())
        self.assertEqual(s["pos"],("r104",17,19.5))
        self.assertEqual(s["items"]["sword"],1)
        self.assertEqual(s["items"]["hearts"],2)
        self.assertEqual(s["items"]["max_hearts"],3)

    def test_dark_world(self):
        s=zelda.parse_snapshot(fake_parts(9,False,512,1024))
        self.assertEqual(s["pos"],("z1",36.5,68.75))

    def test_read_only_wram(self):
        class Reader:
            def read_all(self, parts):
                self.parts=parts
                return fake_parts()
        r=Reader()
        zelda.read_snapshot(r)
        self.assertTrue(all(0x7E0000 <= a and a+n <= 0x800000 for a,n in r.parts))
        self.assertEqual(r.parts,zelda.READS)

class MockBackend:
    def __init__(self):
        self.images={}
        self.lease_count=0
        self.released=0
    def image(self,name,w,h,rgba,bottom=False):
        assert len(rgba)==w*h*4
        self.images[name]=(w,h)
    def drop(self,name):
        self.images.pop(name,None)
    def present(self,top,bottom):
        self.top,self.bottom=top,bottom
    def lease(self):
        self.lease_count+=1
        return 23
    def leased(self):
        self.released+=1
    def unlease(self):
        self.released+=1
    def poll(self, wait):
        return []

class MockEmu:
    def __init__(self):
        self.running=False
        self.slot=0
        self.fast=self.paused=False
        self.quiet_until=0
        self.held=set()
        self.commands=[]
    def start(self,path,folder,opts,fd):
        self.commands.append(("start",path,fd))
        self.opts=opts
        self.running=True
    def read_all(self,parts):
        return fake_parts()
    def stop(self):
        self.running=False
    def save_state(self):
        self.commands.append("save")
    def load_state(self):
        self.commands.append("load")
    def set_slot(self,n):
        self.slot=n%10

class CompanionTests(unittest.TestCase):
    def setUp(self):
        zelda.set_fonts()
        self.temp=tempfile.TemporaryDirectory()
        self.backend=MockBackend()
        self.emu=MockEmu()
        self.c=zelda.Companion(self.backend,self.emu,Path(self.temp.name)/"owned.sfc",self.temp.name)
        self.c.cache.service=lambda *args: False
    def tearDown(self):
        self.c.close()
        self.temp.cleanup()
    def test_automatic_start_and_touch(self):
        self.c.start()
        self.assertEqual(self.backend.lease_count,1)
        self.assertEqual(self.emu.commands[0][0],"start")
        self.assertEqual(self.emu.commands[0][2],23)
        self.c.draw()
        self.c.input(("touch","down",250,63))
        self.c.input(("touch","up",250,63))
        self.assertEqual(self.c.tab,1)
        self.c.draw()
        self.assertTrue(any(o[0]=="t" and "아이템" in o[3] for o in self.backend.bottom))
        self.c.input(("key",316,True))
        self.c.input(("key",311,True))
        self.c.input(("key",311,False))
        self.c.input(("key",316,False))
        self.assertIn("save",self.emu.commands)
    def test_native_geometry_and_controls(self):
        from types import SimpleNamespace
        for w,h,view in ((640,480,"4:3"),(1080,1920,"16:9")):
            self.backend.display=SimpleNamespace(panels=[SimpleNamespace(w=w,h=h)])
            self.c.native_assets=Path(self.temp.name)/"jpkr.dat"
            self.c.native_core=Path(self.temp.name)/"native.so"
            self.c.start()
            self.assertEqual(self.emu.opts["native_view"],view)
            self.assertEqual(self.emu.opts["native_core"],str(self.c.native_core))
            self.assertEqual(self.emu.commands[-1][1],str(self.c.native_assets))
            self.c.action("save")
            self.assertIn("save",self.emu.commands)
            self.c.stop_reading.set()
            self.emu.stop()
            self.c.thread.join(timeout=1)
            self.c.stop_reading.clear()
    def test_two_press_load(self):
        self.c.safe("load")
        self.assertNotIn("load",self.emu.commands)
        self.c.safe("load")
        self.assertIn("load",self.emu.commands)
    def test_font_glyphs_present(self):
        for bold in (0,1):
            metrics=ui.Metrics(ui.FONTS[bold])
            for ch in "젤다 지도 아이템 빠른 설정 빛의 세계":
                self.assertGreater(metrics.map.get(ord(ch),0),0)

if __name__=="__main__":
    unittest.main()
