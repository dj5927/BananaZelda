#!/usr/bin/env python3
"""Convert locally extracted USA assets + user's supported USA-KR ROM.
Reuse only portable extraction routines from the pinned KR1 source checkout.
No assets, ROM, translation patch, or 3DS executable is downloaded.
"""
import argparse
import pathlib
import subprocess
import tempfile
import zlib
from build_native import UPSTREAM

HEAD = r"""
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "types.h"
#include "assets.h"
#include "util.h"
#include "ko_terms.h"
enum {kAssetIndex_SprGfx=64,kAssetIndex_BgGfx=65,kAssetIndex_Dialogue=94};
void ByteArray_Resize(ByteArray *a,size_t n) {
  if(n>a->capacity) {size_t cap=n*2+32;void *p=realloc(a->data,cap);if(!p)abort();a->data=p;a->capacity=cap;}
  a->size=n;
}
void ByteArray_AppendData(ByteArray *a,const uint8 *p,size_t n) {
  size_t off=a->size;ByteArray_Resize(a,off+n);memcpy(a->data+off,p,n);
}
void ByteArray_AppendByte(ByteArray *a,uint8 b){ByteArray_AppendData(a,&b,1);}
void ByteArray_Destroy(ByteArray *a){free(a->data);memset(a,0,sizeof(*a));}
"""
TAIL = r"""
static uint8 *read_local(const char *p,size_t *n) {
  FILE *f=fopen(p,"rb");if(!f)return NULL;
  if(fseek(f,0,SEEK_END)){fclose(f);return NULL;}
  long size=ftell(f);if(size<=0||size>64*1024*1024||fseek(f,0,SEEK_SET)){fclose(f);return NULL;}
  uint8 *b=malloc(size);if(!b||fread(b,1,size,f)!=(size_t)size){free(b);fclose(f);return NULL;}
  fclose(f);*n=size;return b;
}
int main(void) {
  size_t bn=0,rn=0,on=0;uint8 *base=read_local("base.dat",&bn),*rom=read_local("kr.sfc",&rn),*out=NULL;
  if(!base||!rom||rn!=kKoRomSize||KoCrc32SkipChecksum(rom,rn)!=kKoRomCrc||!RomLooksKoreanZelda(rom,rn))return 2;
  OwnedBlock dialogue={0},font={0},spr={0},bg={0};
  bool ok=KoBuildDialogue(rom,rn,base,bn,&dialogue)&&KoBuildFont(rom,rn,base,bn,&font)&&KoBuildGraphics(rom,rn,&spr,&bg);
  if(ok)ok=AddLanguageBlocksToAssets(base,bn,dialogue,font,kKoLanguageCode,kKoLanguageFlags,&spr,&bg,&out,&on);
  else {FreeBlocks(&dialogue,1);FreeBlocks(&font,1);}
  FreeBlocks(&spr,1);FreeBlocks(&bg,1);
  free(rom);free(base);
  if(!ok||!out)return 3;
  FILE *f=fopen("output.dat","wb");if(!f)return 4;
  bool written=fwrite(out,1,on,f)==on;int close_result=fclose(f);free(out);
  return written&&close_result==0?0:5;
}
"""

def cut(s,a,b):
    i=s.index(a)
    return s[i:s.index(b,i+len(a))]

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--upstream",type=pathlib.Path,required=True)
    p.add_argument("--base",type=pathlib.Path,required=True)
    p.add_argument("--kr-rom",type=pathlib.Path,required=True)
    p.add_argument("--output",type=pathlib.Path,required=True)
    p.add_argument("--cc",default="gcc")
    a=p.parse_args()
    up=a.upstream.resolve()
    rev=subprocess.check_output(["git","-C",str(up),"rev-parse","HEAD"],text=True).strip()
    if rev!=UPSTREAM:raise SystemExit("unexpected upstream revision")
    rom=a.kr_rom.read_bytes()
    if len(rom)==0x300200:rom=rom[512:]
    if len(rom)!=0x300000 or zlib.crc32(rom[:0x7fdc]+bytes(4)+rom[0x7fe0:])!=0xad9ec76a:
        raise SystemExit("unsupported Korean ROM; expected USA-KR 2013-01-16")
    if a.output.exists():raise SystemExit("output already exists")
    platform=up/"platform/3ds/source"
    engine=up/"app/jni/src/src"
    s=(platform/"platform_3ds.c").read_text(encoding="utf8")
    ko_start=s.rindex("enum {",0,s.index("kKoRomSize ="))
    ko_end=s.index("// Base assets strictly from a clean USA ROM",ko_start)
    code=HEAD+cut(s,"typedef struct OwnedBlock {","static uint64 SetupBpsDecodeInt")+cut(s,"static void FreeBlocks(","static bool ExtractTranslationLanguage(")+cut(s,"static bool AddLanguageBlocksToAssets(","static bool AddTranslatedLanguageToAssets(")+s[ko_start:ko_end]+TAIL
    # The temporary directory is private and all inputs/outputs stay local.
    with tempfile.TemporaryDirectory(prefix="bananazelda-kr-",dir=str(a.output.resolve().parent)) as td:
        d=pathlib.Path(td)
        (d/"convert.c").write_text(code,encoding="utf8")
        (d/"base.dat").write_bytes(a.base.read_bytes())
        (d/"kr.sfc").write_bytes(rom)
        exe=d/"convert.exe"
        subprocess.run([a.cc,"-std=gnu11","-O2","-iquote"+str(engine),"-I"+str(platform),str(d/"convert.c"),"-o",str(exe)],check=True)
        subprocess.run([str(exe)],cwd=d,check=True)
        with a.output.open("xb") as out:out.write((d/"output.dat").read_bytes())
    print("Local Korean asset pack generated:",a.output.stat().st_size,"bytes")

if __name__=="__main__":main()
