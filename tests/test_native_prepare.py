import hashlib
import json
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
        self.variant = b"V"+self.ko[1:]
        self.us = b"U"*0x100000
        self.ksha = hashlib.sha256(self.ko).hexdigest()
        self.usha = hashlib.sha256(self.us).hexdigest()
        self.patchers = [
            patch.object(zelda_rom, "KR_SHA256", self.ksha),
            patch.object(zelda_rom, "is_jpkr_layout", side_effect=lambda data:data in (self.ko,self.variant)),
            patch.object(prep, "USA_SHA256", self.usha),
            patch.object(prep, "USA_SHA1", hashlib.sha1(self.us).hexdigest()),
        ]
        for p in self.patchers:
            p.start(); self.addCleanup(p.stop)

    def test_discover_header_zip_and_arbitrary_names(self):
        with zipfile.ZipFile(self.content/"any.zip", "w") as z:
            z.writestr("nested/korean.smc", b"\0"*512+self.variant)
            z.writestr("not-a-rom.txt", self.us)
        (self.content/"unrelated.sfc").write_bytes(self.us)
        found = prep.find_roms((self.content,))
        self.assertEqual(set(found), {"ko","us"})
        self.assertEqual(found["ko"][2], self.variant)
        self.assertNotEqual(found["ko"][1],self.ksha)
        self.assertEqual(found["us"][2], self.us)
        self.assertEqual(zelda_rom.locate([self.content/"any.zip"],True)[2],self.variant)

    def test_missing_jp_or_usa_errors(self):
        with self.assertRaisesRegex(zelda_rom.RomError, "Missing compatible"):
            prep.prepare(self.content, self.data)
        (self.content/"ko.sfc").write_bytes(self.variant)
        with self.assertRaisesRegex(zelda_rom.RomError, "First launch also requires"):
            prep.prepare(self.content, self.data)
        self.assertFalse(self.data.exists())

    def fake_convert(self,us,ko,folder):
        self.assertEqual(us[2],self.us)
        out=folder/"zelda3_jpkr.dat"
        digest=hashlib.sha256(ko[2]).hexdigest()
        out.write_text(digest,encoding="utf-8")
        (folder/"profile.json").write_text(json.dumps(prep.cache_manifest(ko[1],digest)),encoding="utf-8")
        return out

    def test_first_use_and_cache_isolated_by_rom(self):
        kr=self.content/"ko.sfc"; kr.write_bytes(self.ko)
        us=self.content/"us.sfc"; us.write_bytes(self.us)
        with patch.object(prep,"profile_digest",side_effect=lambda p:p.read_text() if p.is_file() else None), \
             patch.object(prep,"convert",side_effect=self.fake_convert) as convert:
            rom,profile=prep.prepare(self.content,self.data)
            self.assertEqual(rom.read_bytes(),self.ko)
            self.assertTrue(profile.is_relative_to(self.data))
            self.assertEqual(convert.call_count,1)
            us.unlink()
            self.assertEqual(prep.prepare(self.content,self.data),(rom,profile))
            self.assertEqual(convert.call_count,1)
            kr.write_bytes(self.variant)
            with self.assertRaisesRegex(zelda_rom.RomError,"First launch also requires"):
                prep.prepare(self.content,self.data)
            us.write_bytes(self.us)
            rom2,profile2=prep.prepare(self.content,self.data)
            self.assertNotEqual(profile,profile2)
            self.assertEqual(rom2.read_bytes(),self.variant)
            self.assertEqual(convert.call_count,2)
            self.assertEqual(profile.read_text(),self.ksha)

    def test_private_profile_preexisting_only_matching_legacy_rom(self):
        kr=self.content/"ko.sfc"; kr.write_bytes(self.ko)
        profile=self.content/"zelda3_jpkr.dat"; profile.write_bytes(b"fixture")
        with patch.object(prep,"profile_digest",side_effect=lambda p:prep.LEGACY_PROFILE_SHA256 if p==profile else None), \
             patch.object(prep,"convert") as convert:
            self.assertEqual(prep.prepare(self.content,self.data)[1],profile)
            convert.assert_not_called()
            kr.write_bytes(self.variant)
            with self.assertRaisesRegex(zelda_rom.RomError,"First launch also requires"):
                prep.prepare(self.content,self.data)
            convert.assert_not_called()

    def test_corrupt_profile_rejected(self):
        f=self.content/"zelda3_jpkr.dat"; f.write_bytes(b"invalid")
        self.assertIsNone(prep.profile_digest(f))

    def test_cache_rejects_wrong_manifest(self):
        folder=self.data/"prepared-v2"/self.ksha; folder.mkdir(parents=True)
        (folder/"zelda3_jpkr.dat").write_bytes(b"fixture")
        manifest=folder/"profile.json"
        manifest.write_text(json.dumps(prep.cache_manifest("wrong-rom","asset")))
        with patch.object(prep,"profile_digest",return_value="asset"):
            self.assertIsNone(prep.cached_profile(folder,self.ksha))
            manifest.write_text(json.dumps(prep.cache_manifest(self.ksha,"wrong-asset")))
            self.assertIsNone(prep.cached_profile(folder,self.ksha))
            manifest.write_text(json.dumps(prep.cache_manifest(self.ksha,"asset")))
            self.assertIsNotNone(prep.cached_profile(folder,self.ksha))

if __name__=="__main__": unittest.main()
