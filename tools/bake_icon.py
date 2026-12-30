#!/usr/bin/env python3
"""Draws the app's icon out of its own art: the Metroid and the Triforce before the tunnel between the worlds.
icon.png for the menu, store/apps/bananasmz3/icon-2.png for the Store.    python3 tools/bake_icon.py"""
import math
import os
import struct
import sys
import zlib

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from smz3 import mapmaker  # noqa: E402

with open(os.path.join(ROOT, "smz3", "data", "theme.pack"), "rb") as f:
    ART = mapmaker.unpack(f.read())
RGB = lambda s: tuple(int(s[i:i + 2], 16) for i in (1, 3, 5))
MIX = lambda a, b, t: tuple(round(p + (q - p) * max(0, min(1, t))) for p, q in zip(a, b))
ZEBES, HYRULE = [[RGB(c) for c in s] for s in (("#1B0A3C", "#4B1F96", "#8A48E6", "#D9A8FF"),
                                              ("#03200F", "#0E5A2A", "#2FA848", "#B6F26A"))]
DARK, GOLD, PALE, WHITE = RGB("#07060F"), RGB("#C98A1C"), RGB("#FFE48A"), (255, 255, 255)


def draw(n, scale, places, rim):
    """n x n pixels; places: where the two are; rim: the frame's width"""
    px, mid, round_by = [[None] * n for _ in range(n)], (n - 1) / 2, n * .19
    for y in range(n):
        for x in range(n):
            dx, dy = x - mid, y - mid
            a, b = max(0, abs(dx) - (n / 2 - round_by)), max(0, abs(dy) - (n / 2 - round_by))
            deep = round_by - math.hypot(a, b) if a and b else min(n / 2 - abs(dx), n / 2 - abs(dy))
            if deep <= 0:
                continue
            if deep < rim:
                px[y][x] = MIX(PALE, GOLD, (x + y) / (2 * n) * 1.5)
                continue
            r = math.hypot(dx, dy) / (n / 2)
            turn = math.atan2(dy, dx) / math.tau
            arm = (turn * 6 + 1.5 * math.log(r + .12)) % 2          # purple and green arms in turn
            side, u = (ZEBES, HYRULE)[int(arm)], arm % 1
            k = (1 if u < .3 else 2 if u < .72 else 3) if r > .3 else 2
            c = MIX(side[0], side[k], .35 + .65 * min(1, r * 1.1))
            c = MIX(WHITE, c, (r - .08) / .34) if r < .42 else c    # the light at its end
            px[y][x] = MIX(DARK, c, .25 + (deep - rim) / (n * .05)) if deep < rim + n * .04 else c
    for name, x0, y0 in places:                                     # with a dark edge, to stand out from it
        w, h, art = ART[name]
        there = lambda u, v: 0 <= u < w and 0 <= v < h and art[(v * w + u) * 4 + 3] > 127
        for v in range(-1, h + 1):
            for u in range(-1, w + 1):
                if there(u, v):
                    c = tuple(art[(v * w + u) * 4:][:3])
                elif any(there(u + a, v + b) for a, b in ((-1, 0), (1, 0), (0, -1), (0, 1))):
                    c = DARK
                else:
                    continue
                for q in range(scale):
                    for p in range(scale):
                        x, y = x0 + u * scale + p, y0 + v * scale + q
                        if 0 <= x < n and 0 <= y < n and px[y][x]:
                            px[y][x] = c
    return px


def save(path, px, k):
    n = len(px) * k
    rows = b"".join((b"\0" + b"".join((bytes(c + (255,)) if c else bytes(4)) * k for c in row)) * k for row in px)
    chunk = lambda t, d: struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t + d))
    with open(path, "wb") as f:
        f.write(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", n, n, 8, 6, 0, 0, 0)) +
                chunk(b"IDAT", zlib.compress(rows, 9)) + chunk(b"IEND", b""))


save(os.path.join(ROOT, "icon.png"), draw(128, 3, (("em.s", 8, 10), ("em.z", 50, 55)), 3), 4)
save(os.path.join(ROOT, "store", "apps", "bananasmz3", "icon-2.png"), draw(32, 1, (("em.s", 1, 2), ("em.z", 8, 10)), 1), 1)
