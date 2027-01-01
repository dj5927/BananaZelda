"""Synthetic title extraction; no game assets are distributed."""
import hashlib
from pathlib import Path
import struct
import tempfile
import unittest
from smz3 import native_title as t

def fixture():
    rom = bytearray(0x200000)
    pos = t.TITLE_ADDR
    for addr,n,fill in t.STRIPES:
        struct.pack_into(">HH",rom,pos,addr,(n-1)|(0x4000 if fill else 0))
        pos+=4
        count=1 if fill else n//2
        for i in range(count):
            struct.pack_into("<H",rom,pos,0x100+(i%128))
            pos+=2
    assert pos==t.TITLE_ADDR+288
    rom[pos]=0xff
    for index,offset,value in ((64,0x10000,0x12),(65,0x11000,0x34)):
        rom[0x4fc0+index]=offset>>15
        snes=0x8000|(offset&0x7fff)
        rom[0x509f+index]=snes>>8;rom[0x517e+index]=snes&255
        # Two extended byte-fill commands of 768 bytes each.
        rom[offset:offset+7]=bytes((0xe6,0xff,value,0xe6,0xff,value,0xff))
    rom[0x4fc0+123]=4; rom[0x509f+123]=0x80; rom[0x517e+123]=0x00
    rom[0x20000:0x20600]=bytes([0x56])*1536
    return rom

class NativeTitleTests(unittest.TestCase):
    def test_exact_bounds(self):
        rom=fixture()
        data=t.extract(rom)
        self.assertEqual(len(data),10290)
        self.assertEqual(data[:8],t.MAGIC)
        self.assertEqual(struct.unpack_from("<H",data,8)[0],0x100)
        self.assertEqual(data[4104:4120],bytes([0x12])*16)
        self.assertEqual(data[6152:6168],bytes([0x34])*16)

    def test_bad_stripe_and_pack_rejected(self):
        rom=fixture();rom[t.TITLE_ADDR]=0xff
        with self.assertRaises(ValueError):t.extract(rom)
        rom=fixture();rom[0x10002]=0;rom[0x10003]=0xff
        with self.assertRaises(ValueError):t.extract(rom)
        rom=fixture();rom[t.TITLE_ADDR+4:t.TITLE_ADDR+6]=bytes(2)
        with self.assertRaises(ValueError):t.extract(rom)

    def test_versioned_cache_keeps_old_profiles_and_saves(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            rom=root/"one.sfc";rom.write_bytes(fixture())
            old=root/"prepared-v2"/hashlib.sha256(rom.read_bytes()).hexdigest()
            old.mkdir(parents=True)
            dat=old/"zelda3_jpkr.dat";dat.write_bytes(b"gameplay profile")
            saved=root/"native"/"existing"/"saves"/"zelda3_jpkr.srm"
            saved.parent.mkdir(parents=True);saved.write_bytes(b"existing progress")
            cache=t.prepare(rom,root)
            before=cache.read_bytes();mtime=cache.stat().st_mtime_ns
            self.assertEqual(t.prepare(rom,root),cache)
            self.assertEqual(cache.stat().st_mtime_ns,mtime)
            cache.write_bytes(b"truncated")
            self.assertEqual(t.prepare(rom,root).read_bytes(),before)
            variant=fixture();variant[0x10002]^=1
            other=root/"two.sfc";other.write_bytes(variant)
            second=t.prepare(other,root)
            self.assertNotEqual(second,cache)
            self.assertNotEqual(second.read_bytes(),before)
            self.assertEqual(cache.read_bytes(),before)
            self.assertEqual(dat.read_bytes(),b"gameplay profile")
            self.assertEqual(saved.read_bytes(),b"existing progress")
if __name__=="__main__":unittest.main()
