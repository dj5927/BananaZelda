"""Generate a title-only visual sidecar from the owner's Passion Pay ROM.
The gameplay DAT remains byte-for-byte unchanged, including save identity.
"""
import hashlib
import os
from pathlib import Path
import struct
import tempfile

MAGIC = b"BZTITLE2"
TITLE_ADDR = 0x65ce7
TITLE_MAP_WORDS = 0x800
BLANK = 0x1ec
# Verified JP title stripe destinations/control lengths against VRAM captured
# from the original JP-KR cartridge. Only these bounded writes are accepted.
STRIPES = ((0x1000, 1919, True), (0x10a0, 895, True),
           (0x1125, 24, False), (0x1139, 4, False),
           (0x1145, 44, False), (0x1165, 44, False),
           (0x1185, 44, False), (0x11a5, 44, False),
           (0x11c5, 44, False))

def stripe_map(rom):
    pos = TITLE_ADDR
    words = [BLANK] * TITLE_MAP_WORDS
    for expected_addr, expected_len, expected_fill in STRIPES:
        addr, ctrl = struct.unpack_from(">HH", rom, pos)
        pos += 4
        n = (ctrl & 0x3fff) + 1
        fill = bool(ctrl & 0x4000)
        if (addr, n, fill) != (expected_addr, expected_len, expected_fill) or ctrl & 0x8000:
            raise ValueError("unsupported JP title stripe layout")
        if not fill and n % 2:
            raise ValueError("unaligned JP title stripe")
        count = (n + 1)//2
        j = addr - 0x1000
        if j < 0 or j + count > len(words):
            raise ValueError("JP title stripe out of range")
        if fill:
            value, = struct.unpack_from("<H", rom, pos)
            vals = [value] * count
            pos += 2
        else:
            vals = struct.unpack_from("<"+"H"*count, rom, pos)
            pos += n
        if any(not (0x100 <= (v & 0x3ff) <= 0x17f or (v & 0x3ff) == BLANK) for v in vals):
            raise ValueError("JP title tile outside the two original packs")
        words[j:j+count] = vals
    if pos != TITLE_ADDR+288 or not rom[pos] & 0x80:
        raise ValueError("JP title stripe terminator missing")
    return struct.pack("<"+"H"*len(words), *words)

def gfx_pack(rom, index, raw=False):
    """Bounded decoder of the cartridge's existing 3bpp graphics stream."""
    p = ((rom[0x4fc0+index]&0x7f)<<15) | ((rom[0x509f+index]<<8 | rom[0x517e+index])&0x7fff)
    out = bytearray()
    if raw:
        out.extend(rom[p:p+1536])
        if len(out)!=1536: raise ValueError("JP title raw pack truncated")
        p = len(rom)
    while not raw and p < len(rom):
        b = rom[p]; p += 1
        if b == 255:
            if len(out) != 1536:
                raise ValueError("JP title pack wrong length")
            break
        if b & 0xe0 == 0xe0:
            n = ((b&3)<<8) + rom[p]+1; p += 1
            kind = (b>>2)&7
        else:
            n = (b&31)+1; kind = b>>5
        if len(out)+n > 1536 or kind > 6:
            raise ValueError("JP title pack overflow")
        if kind == 0:
            if p+n > len(rom): raise ValueError("JP title pack truncated")
            out.extend(rom[p:p+n]); p += n
        elif kind == 1:
            out.extend(bytes([rom[p]])*n); p += 1
        elif kind == 2:
            if p+2 > len(rom): raise ValueError("JP title pack truncated")
            out.extend((rom[p:p+2]*((n+1)//2))[:n]); p += 2
        elif kind == 3:
            out.extend((rom[p]+i)&255 for i in range(n)); p += 1
        else:
            off, = struct.unpack_from("<H",rom,p); p += 2
            if off >= len(out): raise ValueError("JP title pack invalid copy")
            for i in range(n): out.append(out[off+i])
    else:
        if not raw: raise ValueError("JP title pack missing terminator")
    # SNES title uses the original 3bpp high-color mapping, in slots 4 and 5.
    result = bytearray()
    for i in range(0,len(out),24):
        t = out[i:i+24]
        result.extend(t[:16])
        for row,x in enumerate(t[16:]):
            result.extend((x,t[row*2]|t[row*2+1]|x))
    return bytes(result)

def extract(rom):
    if len(rom) != 0x200000:
        raise ValueError("JP title requires headerless 2 MiB Korean ROM")
    # Copyright and the Korean subtitle are separate sprites in the Japanese
    # intro, in original raw common sprite pack 8 (table index 115+8).
    # The actual rendered title uses BG palettes 2/6 and OBJ palette 6;
    # the seven high colors for each are verified at these original offsets.
    colors = b"".join(rom[p:p+14] for p in (0xde8ea,0xde8f8,0xdd48c))
    if len(colors)!=42 or any(v&0x8000 for v, in struct.iter_unpack("<H",colors)):
        raise ValueError("invalid original JP title colors")
    return MAGIC+stripe_map(rom)+gfx_pack(rom,64)+gfx_pack(rom,65)+gfx_pack(rom,123,raw=True)+colors

def prepare(rom_path, data):
    """Separate title cache; never touches the existing gameplay DAT or saves."""
    rom = Path(rom_path).read_bytes()
    visual = extract(rom)
    key = hashlib.sha256(rom).hexdigest()
    folder = Path(data)/"prepared-title-v2"/key
    folder.mkdir(parents=True,exist_ok=True)
    target = folder/"title.bin"
    if target.is_file() and target.stat().st_size == len(visual) and target.read_bytes() == visual:
        return target
    fd,tmp = tempfile.mkstemp(prefix="title-",suffix=".tmp",dir=folder)
    try:
        with os.fdopen(fd,"wb") as f:
            f.write(visual)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp,target)
    finally:
        if os.path.exists(tmp):
            os.unlink(tmp)
    return target
