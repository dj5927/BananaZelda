"""The tracker's pictures: one sheet of 16x16 icons, in colour above, dark gray and light gray below. Most come with the
randomizer's own patch (data/icons.png); ammo and energy tanks are read from the owner's Super Metroid."""
import json
import os
import struct

from . import smalls, ui

HERE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data")
with open(os.path.join(HERE, "icons.json"), encoding="utf-8") as _f:
    _INFO = json.load(_f)
NAMES = {n: i for i, n in enumerate(_INFO["names"])}
NAMES.update({n: len(NAMES) + i for i, n in enumerate(smalls.DRAWN)})      # (after the others)
ROWS = (len(NAMES) + 15) // 16
SIZE = 16
# Super Metroid's tiles for every room (packed), the blocks made of them, and which blocks these are
TILES, BLOCKS = 0x1C8000, 0x1CA09D
FROM_ROM = {"etank": 74, "missile": 76, "super": 78, "pb": 80}


def unpack(d, i):
    """Super Metroid's own compression"""
    out = bytearray()
    while d[i] != 0xFF:
        kind = d[i] >> 5
        if kind == 7:
            kind, n = d[i] >> 2 & 7, ((d[i] & 3) << 8 | d[i + 1]) + 1
            i += 2
        else:
            n = (d[i] & 31) + 1
            i += 1
        if kind == 0:
            out += d[i:i + n]
            i += n
        elif kind == 1:
            out += d[i:i + 1] * n
            i += 1
        elif kind == 2:
            out += (d[i:i + 2] * n)[:n]
            i += 2
        elif kind == 3:
            out += bytes((d[i] + k) & 255 for k in range(n))
            i += 1
        else:
            if kind >= 6:
                at = len(out) - d[i]
                i += 1
            else:
                at = d[i] | d[i + 1] << 8
                i += 2
            flip = 255 if kind & 1 else 0
            for k in range(n):
                out.append(out[at + k] ^ flip)
        if len(out) > 0x10000:
            raise ValueError("not packed tiles")
    return bytes(out)


def _put_block(px, name, tiles, blocks):
    left, top = NAMES[name] % 16 * 16, NAMES[name] // 16 * 16
    for q in range(4):
        w, = struct.unpack_from("<H", blocks, FROM_ROM[name] * 8 + q * 2)
        at, colors = ((w & 1023) - 0x280) * 32, bytes.fromhex(_INFO["palettes"][str(w >> 10 & 7)])
        for y in range(8):
            row = at + (7 - y if w >> 15 else y) * 2
            for x in range(8):
                bit = x if w >> 14 & 1 else 7 - x
                v = sum((tiles[row + p % 2 + p // 2 * 16] >> bit & 1) << p for p in range(4))
                if v:
                    c, = struct.unpack_from("<H", colors, v * 2)
                    to = ((top + q // 2 * 8 + y) * 256 + left + q % 2 * 8 + x) * 4
                    px[to:to + 4] = bytes([(c >> s & 31) << 3 | (c >> s & 31) >> 2 for s in (0, 5, 10)] + [255])


def sheet(sm=None):
    """-> (width, height, RGBA). sm: Super Metroid's bytes; without it its four stay empty"""
    with open(os.path.join(HERE, "icons.png"), "rb") as f:
        w, h, px = ui.read_png(f.read())
    px = bytearray(px) + bytes(w * 4 * (ROWS * SIZE - h))
    h = ROWS * SIZE
    for n in smalls.DRAWN:
        left, top = source(n, True)[:2]
        for x, y, color in smalls.pixels(n):
            to = ((top + y) * w + left + x) * 4
            px[to:to + 4] = bytes(color) + b"\xff"
    if sm:
        try:
            tiles, blocks = unpack(sm, TILES), unpack(sm, BLOCKS)
            for n in FROM_ROM:
                _put_block(px, n, tiles, blocks)
        except (IndexError, KeyError, ValueError, struct.error):
            pass
    gray, pale = bytearray(px), bytearray(px)
    for i in range(0, len(px), 4):
        if px[i + 3]:
            light = px[i] * 0.3 + px[i + 1] * 0.59 + px[i + 2] * 0.11
            for to, v in (gray, int(light * 0.34 + 22)), (pale, int(light * 0.6 + 34)):
                to[i:i + 3] = bytes((v, int(v * 1.08), int(v * 1.18)))
    return w, h * 3, bytes(px + gray + pale)


def source(name, on, pale=False):
    """where it is on the sheet; pale: a lighter gray, for the small ones on a map"""
    i = NAMES[name]
    return i % 16 * 16, (i // 16 + (0 if on else ROWS * (1 + pale))) * 16, 16, 16
