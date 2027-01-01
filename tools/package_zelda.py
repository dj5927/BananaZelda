#!/usr/bin/env python3
"""Create a ROM-independent Beta package; a strict allowlist keeps private data out."""
from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED, ZipInfo
import sys

ROOT = Path(__file__).resolve().parents[1]
FILES = [
    "smz3/__init__.py", "smz3/__main__.py", "smz3/zelda.py", "smz3/zelda_rom.py", "smz3/emu.py",
    "smz3/device.py", "smz3/ui.py", "smz3/bananamenu.py", "smz3/native_msu.py", "smz3/zelda_mapcache.py", "smz3/zelda_items.py", "smz3/hotkeys.py", "smz3/icons.py",
    "smz3/mapmaker.py", "smz3/rom.py", "smz3/z3cpu.py", "smz3/smalls.py",
    "smz3/border.py", "smz3/game.py", "smz3/data/game.json",
    "smz3/data/places.json", "smz3/data/doors.json", "smz3/data/icons.json", "smz3/data/icons.png",
    "smz3/data/letters.json", "smz3/data/glyphs.json", "smz3/data/glyphs.png",
    "smz3/fonts/NanumGothic-Regular.ttf", "smz3/fonts/NanumGothic-Bold.ttf",
    "smz3/fonts/NanumGothic-OFL.txt", "smz3/fonts/Inter-LICENSE.txt",
    "LICENSE", "THIRD_PARTY.md", "README_KR.md", "ZELDA_VERSION", "launch.sh",
]

def build(output):
    with ZipFile(output, "w", ZIP_DEFLATED, compresslevel=9) as z:
        for src, dest in [("BananaZelda.sh", "BananaZelda.sh")] + [
                (name, "bananazelda/" + name) for name in FILES]:
            raw = (ROOT / src).read_bytes()
            if src.endswith((".py", ".sh", ".md", ".txt")):
                raw = raw.replace(b"\r\n", b"\n")
            info = ZipInfo(dest, (2026,12,31,0,0,0))
            info.create_system = 3
            info.external_attr = (0o100755 if src.endswith(".sh") else 0o100644) << 16
            z.writestr(info, raw, compress_type=ZIP_DEFLATED, compresslevel=9)
        assert z.testzip() is None
    return output

if __name__ == "__main__":
    print(build(Path(sys.argv[1] if len(sys.argv)>1 else ROOT / "BananaZelda-0.1.0-test.1.zip")))
