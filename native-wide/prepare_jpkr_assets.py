#!/usr/bin/env python3
"""Build a JP Passion Pay profile from a structurally compatible 2 MiB Korean ROM.
The clean USA-derived engine asset pack supplies native engine-only tables.
All Korean dialogue/font and the regional sprite, background and Link palette
data are read from the JP-KR ROM. No USA-KR translation data is used.
"""
import argparse
from pathlib import Path
import struct

SIG=bytes([90,101,108,100,97,51,95,118,48,32,32,32,32,32,10,0,27,174,233,45,74,174,252,50,49,27,153,197,27,43,216,197,132,101,173,169,36,108,15,155,176,169,57,131,174,101,51,207])
ARG={0x6b,0x6c,0x6d,0x6e,0x77,0x78,0x79,0x7a}
SIMPLE={0xf6:0x73,0xf7:0x74,0xf8:0x75,0xf9:0x76,0xfa:0x7e}
# Two extra USA selection cursor entries come after 10. Following US messages
# index the JP script two places lower (verified control stream + digging actor).
def unpack(b):
    if len(b)<2:raise ValueError("short packed array")
    t=struct.unpack_from("<H",b,len(b)-2)[0]
    w=4 if t>=8192 else 2
    n=t%8192+1; start=(n-1)*w
    if start>len(b)-2:raise ValueError("invalid packed header")
    pos=[0]+list(struct.unpack_from("<"+str(n-1)+("I" if w==4 else "H"),b))+[len(b)-2-start]
    if pos!=sorted(pos):raise ValueError("invalid packed offsets")
    return [b[start+i:start+j] for i,j in zip(pos,pos[1:])]

def pack(arr):
    total=sum(map(len,arr)); wide=total>=65536 or len(arr)>8192
    offs=[];offset=0
    for item in arr[:-1]:
        offset+=len(item);offs.append(offset)
    return struct.pack("<"+str(len(offs))+("I" if wide else "H"),*offs)+b"".join(arr)+struct.pack("<H",len(arr)-1+(8192 if wide else 0))

def split_assets(b):
    if len(b)<748 or b[:48]!=SIG:raise ValueError("not a Zelda3 asset pack")
    n,ks=struct.unpack_from("<II",b,80)
    if n!=165:raise ValueError("wrong asset count")
    off=88+4*n+ks; header=b[:off];arr=[]
    for size in struct.unpack_from("<165I",b,88):
        off=(off+3)&~3
        if off+size>len(b):raise ValueError("truncated asset")
        arr.append(b[off:off+size]);off+=size
    return header,arr

def write_assets(header,arr):
    o=bytearray(header)
    struct.pack_into("<165I",o,88,*map(len,arr))
    for part in arr:o.extend(bytes((-len(o))%4));o.extend(part)
    return bytes(o)

def extract_dialogue(rom):
    ptrs=struct.unpack_from("<396H",rom,0x170000)
    messages=[];used=set()
    for i,ptr in enumerate(ptrs[:395]):
        bank=0x150000 if i<256 else 0x160000
        p=bank+ptr-0x8000;start=p
        if not bank<=p<bank+0x8000:raise ValueError("bad message pointer")
        out=bytearray()
        while p<bank+0x8000 and p-start<4096:
            c=rom[p];p+=1
            if c==0xfb:break
            if c==0xfe:
                k=rom[p];p+=1
                if not 0x67<=k<=0x7e:raise ValueError(f"invalid command in message {i}")
                out.append(k)
                if k in ARG:out.append(rom[p]);p+=1
                continue
            if c==0xfc:
                out.extend((0x7a,rom[p]));p+=1;continue
            if c in SIMPLE:
                out.append(SIMPLE[c]);continue
            if c in (0xf2,0xf3,0xfd):
                glyph=((1 if c==0xfd else c&3)<<8)|rom[p];p+=1
            else:glyph=c
            used.add(glyph)
            out.extend((0x80+(glyph>>8),glyph&255))
        else:raise ValueError(f"unterminated message {i}")
        # The final pointer is a sentinel; one additional source command stream
        # may be adjacent to it. Never read beyond the next pointer in a bank.
        if p>bank+0x8000 or (i<394 and i!=255 and p>bank+ptrs[i+1]-0x8000):
            raise ValueError(f"message {i} crosses next pointer")
        if len(out)>3000:raise ValueError("message exceeds native text buffer")
        messages.append(bytes(out))
    # Native USA-specific cursor variants are derived from the JP cursor tiles,
    # changing only the final choice control, not adding translated content.
    extra=[]
    for m in (messages[1],messages[2]):
        if not m.endswith(b"\x68"):raise ValueError("unexpected choice cursor")
        extra.append(m[:-1]+b"\x6f")
    return messages[:11]+extra+messages[11:],used

def extract_font(rom):
    ptrs=struct.unpack_from("<1024H",rom,0x140000)
    atlas=bytearray()
    for i,ptr in enumerate(ptrs):
        mask=rom[0x144000+i*5:0x144005+i*5]
        glyph=bytearray(44);p=0x100000+ptr
        if not 0x100000<=p<0x108000:raise ValueError("invalid JP-KR font pointer")
        for j in range(40):
            if mask[j//8]&(0x80>>(j%8)):
                if p>=0x108000:raise ValueError("glyph data overflow")
                glyph[4+j]=rom[p];p+=1
        if i<1023 and p!=0x100000+ptrs[i+1]:
            raise ValueError(f"font pointer mismatch {i}")
        atlas.extend(glyph)
    return bytes(atlas)

def gfx_stream(rom,p):
    start=p;expanded=0
    while p<len(rom):
        b=rom[p];p+=1
        if b==255:return rom[start:p],expanded
        if b&0xe0==0xe0:
            if p>=len(rom):raise ValueError("truncated graphic command")
            cmd=(b>>2)&7;length=((b&3)*256+rom[p])+1;p+=1
        else:cmd=b>>5;length=(b&31)+1
        if cmd>6:raise ValueError("bad graphic command")
        p+=length if cmd==0 else 1 if cmd in (1,3) else 2
        if p>len(rom):raise ValueError("truncated graphic stream")
        expanded+=length
        if expanded>0x20000:raise ValueError("graphic decompression exceeds limit")
    raise ValueError("unterminated graphics")

def jp_graphics(rom):
    bg=[];spr=[]
    for i in range(223):
        p=((rom[0x4fc0+i]&0x7f)<<15)|((rom[0x509f+i]<<8|rom[0x517e+i])&0x7fff)
        if not 0<=p<len(rom):raise ValueError("invalid JP-KR graphics pointer")
        if 115<=i<127:
            item=rom[p:p+0x600]
            if len(item)!=0x600:raise ValueError("truncated JP-KR raw sprite")
        else:item,_=gfx_stream(rom,p)
        (bg if i<115 else spr).append(item)
    return pack(spr),pack(bg)

# Exact Passion Pay JP table addresses: verified via the bank 0D indexed
# LDA operands at 6ECD2/6EBD7/6EC0E/6EC7C/6EC45/6ECB2/6E824/6E6F7.
# JP mirror has two alternate names; subsequent tables shift by 0x20.
HUD_TABLES=((0x6f1c9,320),(0x6f449,128),(0x6f549,16),(0x6f569,32),
            (0x6f5a9,32),(0x6f5e9,48),(0x6f951,20),(0x6f979,80))

def extract_hud(rom):
    out=bytearray(b"BZHUD01\0")
    for offset,count in HUD_TABLES:
        part=rom[offset:offset+count*2]
        if len(part)!=count*2 or any((v&0x3ff)>=384 for v in struct.unpack("<"+str(count)+"H",part)):
            raise ValueError("invalid JP-KR HUD table")
        out.extend(part)
    return bytes(out)

def extract_profile_sections(rom):
    # Recognize Passion Pay by the actual expanded dialogue, glyph, HUD and
    # graphics tables, never the cartridge's whole-file hash. Cosmetic Link
    # graphics/palette and copier/header metadata changes are accepted.
    if len(rom)==0x200200:rom=rom[512:]
    if len(rom)!=0x200000:raise ValueError("Passion Pay must be a 2 MiB JP-KR ROM")
    messages,used=extract_dialogue(rom)
    if len(messages)!=397 or len(used)<256:
        raise ValueError("not the Passion Pay expanded dialogue layout")
    atlas=extract_font(rom)
    if len(atlas)!=1024*44 or not any(atlas):
        raise ValueError("not the Passion Pay font layout")
    hud=extract_hud(rom)
    jp_spr,jp_bg=jp_graphics(rom)
    if len(unpack(jp_spr))!=108 or len(unpack(jp_bg))!=115:
        raise ValueError("invalid JP-KR graphics bank")
    return rom,messages,used,atlas,hud,jp_spr,jp_bg

def validate_layout(rom):
    extract_profile_sections(rom)
    return True

def convert(base,rom):
    rom,messages,used,atlas,hud,jp_spr,jp_bg=extract_profile_sections(rom)
    header,a=split_assets(base)
    dialogue=unpack(a[94]);fonts=unpack(a[95]);maps=unpack(a[96])
    if len(dialogue)!=1 or len(fonts)!=1 or len(maps)!=1:
        raise ValueError("base must be clean USA profile, not USA-KR")
    base_dict,_=unpack(dialogue[0]);base_font=unpack(fonts[0])
    dialogue.append(pack([base_dict,pack(messages)]))
    # Base free-form name/digit glyphs remain available to the US-native file
    # name workflow; the JP-KR dialogue uses its own direct glyph IDs.
    fonts.append(pack([base_font[0],base_font[1],atlas,hud]))
    maps.append(pack([b"jpkr",bytes([1,1,2|8])]))
    a[94:97]=[pack(dialogue),pack(fonts),pack(maps)]
    a[57]=rom[0x80000:0x87000]  # original Link sprite tiles
    a[81]=rom[0xdd308:0xdd308+150] # original JP-KR Link palette
    # The native engine retains USA title/file-select tilemaps and name cursor
    # layout. Keep every JP-KR sheet in its original slot, and add matching
    # USA sheets as a separate bank for those screens only. The gameplay bank
    # remains the exact JP-KR extraction; dialogue and Link stay JP-KR.
    for i,jp,count in ((64,jp_spr,108),(65,jp_bg,115)):
        regional,ui=unpack(jp),unpack(a[i])
        if len(regional)!=count or len(ui)!=count:
            raise ValueError("unexpected sheet count")
        a[i]=pack(regional+ui)
    print(f"JP-KR: 395 source messages, {len(messages)} native slots, {len(used)} referenced glyphs, 1024 font records; JP graphics extracted")
    return write_assets(header,a)

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--base",type=Path,required=True);p.add_argument("--jp-rom",type=Path,required=True);p.add_argument("--output",type=Path,required=True)
    a=p.parse_args()
    if a.output.exists():raise SystemExit("output already exists")
    out=convert(a.base.read_bytes(),a.jp_rom.read_bytes())
    with a.output.open("xb") as f:f.write(out)
    print("Local profile bytes:",len(out))

if __name__=="__main__":main()
