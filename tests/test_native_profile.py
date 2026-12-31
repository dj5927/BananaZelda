import hashlib
import struct
import tempfile
import unittest
from pathlib import Path
from smz3 import zelda_rom

def pack(parts):
    off=[];pos=0
    for part in parts[:-1]:
        pos+=len(part);off.append(pos)
    return struct.pack("<"+"H"*len(off),*off)+b"".join(parts)+struct.pack("<H",len(parts)-1)

def assets(code,flags):
    first=pack([b"en",bytes(3)])
    second=pack([code,bytes((1,1,flags))])
    a=bytearray(748)
    a[:16]=b"Zelda3_v0     \n\0"
    struct.pack_into("<I",a,80,165)
    data=pack([first,second])
    struct.pack_into("<I",a,88+96*4,len(data))
    a.extend(data)
    return bytes(a)

class NativeProfileTests(unittest.TestCase):
    def test_only_jpkr_is_accepted(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"test.dat"
            good=assets(b"jpkr",10);p.write_bytes(good)
            self.assertEqual(zelda_rom.native_identity(p),hashlib.sha256(good).hexdigest())
            p.write_bytes(assets(b"ko",6))
            with self.assertRaises(zelda_rom.RomError):zelda_rom.native_identity(p)
            p.write_bytes(good[:-1])
            with self.assertRaises(zelda_rom.RomError):zelda_rom.native_identity(p)
