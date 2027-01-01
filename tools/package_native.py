#!/usr/bin/env python3
"""Create an experimental Native JP-KR PortMaster-style package.
The public-capable ZIP contains source, the core and notices only.
An optional private test folder contains the owner's original ROM and local profile.
"""
import argparse
from pathlib import Path
import shutil
from zipfile import ZipFile, ZIP_DEFLATED, ZipInfo
from package_zelda import FILES, ROOT

EXTRA=["smz3/portmaster_display.py","smz3/native_prepare.py","smz3/native_title.py","README.md","README_NATIVE_KR.md","native-wide/headless_extract.py","native-wide/README.md","native-wide/include/libretro.h","native-wide/build_native.py",
       "native-wide/native_core.c","native-wide/native_title.inc","native-wide/jpkr_render.inc","native-wide/jpkr_hud.inc","native-wide/native_state.inc","native-wide/native_items.inc","native-wide/prepare_jpkr_assets.py","native-wide/patch_msu_audio.py"]
EXTRACTOR_FILES=[
    "LICENSE.txt","PROVENANCE.md","compile_music.py","compile_resources.py",
    "decode_music.py","extract_music.py","extract_resources.py","sprite_sheet_info.py",
    "sprite_sheets.py","tables.py","text_compression.py","util.py",
]
EXTRA += ["native-wide/asset_tools/"+name for name in EXTRACTOR_FILES]

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--core",type=Path,required=True)
    p.add_argument("--upstream",type=Path,required=True)
    p.add_argument("--zip",type=Path,required=True)
    p.add_argument("--private-dir",type=Path)
    p.add_argument("--jp-rom",type=Path)
    p.add_argument("--assets",type=Path)
    a=p.parse_args()
    if a.zip.exists():raise SystemExit("ZIP already exists")
    header=a.core.read_bytes()[:64]
    if header[:6]!=b"\x7fELF\x02\x01" or header[18:20]!=b"\xb7\x00":
        raise SystemExit("expected little-endian AArch64 ELF core")
    engine=a.upstream/"app/jni/src"
    prefix="bananazelda-native/"
    files=[(ROOT/"BananaZeldaNative.sh","BananaZeldaNative.sh")]
    files.extend((ROOT/name,prefix+name) for name in FILES+EXTRA if name not in ("README_KR.md","launch.sh"))
    files.extend([(a.core,prefix+"cores/bananazelda_native_libretro.so"),
                  (engine/"LICENSE.txt",prefix+"native-wide/LICENSE-upstream.txt"),
                  (engine/"third_party/opus-1.3.1-stripped/COPYING",prefix+"native-wide/LICENSE-opus.txt")])
    with ZipFile(a.zip,"x",ZIP_DEFLATED,compresslevel=9) as z:
        for path,name in files:
            b=path.read_bytes()
            if path.suffix.lower() in (".py",".sh",".md",".txt",".c",".h",".inc"):b=b.replace(b"\r\n",b"\n")
            info=ZipInfo(name,(2026,12,31,0,0,0));info.create_system=3
            info.external_attr=(0o100755 if path.suffix in (".sh",".so") else 0o100644)<<16
            z.writestr(info,b,compress_type=ZIP_DEFLATED,compresslevel=9)
        directory=ZipInfo(prefix+"content/",(2026,12,31,0,0,0));directory.create_system=3
        directory.external_attr=(0o40755<<16)|16
        z.writestr(directory,b"")
        msu=ZipInfo(prefix+"msu/",(2026,12,31,0,0,0));msu.create_system=3
        msu.external_attr=(0o40755<<16)|16
        z.writestr(msu,b"")
        assert z.testzip() is None
        assert not any(n.endswith((".sfc",".smc",".dat",".srm",".state",".pcm",".msu",".opuz")) for n in z.namelist())
    print("ROM-free ZIP:",a.zip,a.zip.stat().st_size)
    if a.private_dir:
        if not a.jp_rom or not a.assets:raise SystemExit("private folder requires both user-owned files")
        if a.private_dir.exists():raise SystemExit("private folder already exists")
        rom=a.jp_rom.read_bytes()
        if len(rom)==0x200200:rom=rom[512:]
        import sys
        sys.path.insert(0,str(ROOT))
        from smz3.zelda_rom import native_identity, is_jpkr_layout
        if not is_jpkr_layout(rom):
            raise SystemExit("unsupported Passion Pay ROM structure")
        native_identity(a.assets)
        a.private_dir.mkdir(parents=True)
        with ZipFile(a.zip) as z:z.extractall(a.private_dir)
        d=a.private_dir/prefix/"content";d.mkdir(exist_ok=True)
        (d/"zelda.sfc").write_bytes(rom)
        shutil.copyfile(a.assets,d/"zelda3_jpkr.dat")
        print("Owner's private direct-run test folder:",a.private_dir)
if __name__=="__main__":main()
