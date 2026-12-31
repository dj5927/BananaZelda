import hashlib
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import zipfile
from smz3 import native_prepare as prep
from smz3 import zelda_rom

class NativePrepTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.content = self.root/"content"; self.content.mkdir()
        self.data = self.root/"data"
        self.ko = b"K"*0x200000
        self.us = b"U"*0x100000
        self.ksha = hashlib.sha256(self.ko).hexdigest()
        self.usha = hashlib.sha256(self.us).hexdigest()
        self.patchers = [
            patch.object(zelda_rom, "KR_SHA256", self.ksha),
            patch.object(prep, "USA_SHA256", self.usha),
            patch.object(prep, "USA_SHA1", hashlib.sha1(self.us).hexdigest()),
        ]
        for p in self.patchers:
            p.start(); self.addCleanup(p.stop)

    def test_discover_header_zip_and_arbitrary_names(self):
        with zipfile.ZipFile(self.content/"any.zip", "w") as z:
            z.writestr("nested/korean.smc", b"\0"*512+self.ko)
            z.writestr("not-a-rom.txt", self.us)
        (self.content/"unrelated.sfc").write_bytes(self.us)
        found = prep.find_roms((self.content,))
        self.assertEqual(set(found), {"ko","us"})
        self.assertEqual(found["ko"][2], self.ko)
        self.assertEqual(found["us"][2], self.us)

    def test_missing_jp_or_usa_errors(self):
        with self.assertRaisesRegex(zelda_rom.RomError, "Missing supported"):
            prep.prepare(self.content, self.data)
        (self.content/"ko.sfc").write_bytes(self.ko)
        with self.assertRaisesRegex(zelda_rom.RomError, "First launch also requires"):
            prep.prepare(self.content, self.data)
        self.assertFalse(self.data.exists())

    def test_first_use_and_cache(self):
        (self.content/"ko.sfc").write_bytes(self.ko)
        (self.content/"us.sfc").write_bytes(self.us)
        def fake_convert(us, ko, folder):
            self.assertEqual(us[2], self.us)
            self.assertEqual(ko[2], self.ko)
            out=folder/"zelda3_jpkr.dat"; out.write_bytes(b"fixture"); return out
        with patch.object(prep, "verified_profile", side_effect=lambda p: p.is_file() and p.read_bytes()==b"fixture"), \
             patch.object(prep, "convert", side_effect=fake_convert) as convert:
            rom, profile = prep.prepare(self.content, self.data)
            self.assertEqual(rom.read_bytes(), self.ko)
            self.assertTrue(profile.is_relative_to(self.data))
            self.assertEqual(convert.call_count, 1)
            (self.content/"us.sfc").unlink()
            self.assertEqual(prep.prepare(self.content, self.data),(rom,profile))
            self.assertEqual(convert.call_count,1)
            self.assertEqual((self.content/"ko.sfc").read_bytes(),self.ko)

    def test_private_profile_preexisting(self):
        (self.content/"ko.sfc").write_bytes(self.ko)
        profile=self.content/"zelda3_jpkr.dat"; profile.write_bytes(b"fixture")
        with patch.object(prep,"verified_profile",side_effect=lambda p:p==profile), \
             patch.object(prep,"convert") as convert:
            self.assertEqual(prep.prepare(self.content,self.data)[1],profile)
            convert.assert_not_called()

    def test_corrupt_profile_rejected(self):
        f=self.content/"zelda3_jpkr.dat"; f.write_bytes(b"invalid")
        self.assertFalse(prep.verified_profile(f))

if __name__=="__main__": unittest.main()
