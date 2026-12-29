#!/usr/bin/env python3
"""Draws smz3/data/theme.pack: the title picture, the backdrops, the emblems and the menu letters.
python3 tools/bake_theme.py [FOLDER for a look at them as PNGs]"""
import math
import os
import random
import struct
import sys
import zlib

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from smz3 import mapmaker  # noqa: E402

W, H = 320, 240             # shown at twice the size, as a Super Nintendo's picture would be
BAYER = ((0, 8, 2, 10), (12, 4, 14, 6), (3, 11, 1, 9), (15, 7, 13, 5))
rnd = random.Random(3)
rgb = lambda s: tuple(int(s[i:i + 2], 16) for i in (1, 3, 5))
mix = lambda a, b, t: tuple(round(p + (q - p) * t) for p, q in zip(a, b))
near = lambda a, b, t: max(0.0, min(1.0, (t - a) / (b - a)))


def ramp(stops, t, x, y, steps=4):
    """a colour out of (place, colour) stops, in few steps with a pattern between them"""
    for (a, c), (b, d) in zip(stops, stops[1:]):
        if t <= b:
            k = near(a, b, t) * steps
            k = min(steps, int(k + (BAYER[y & 3][x & 3] + .5) / 16))
            return mix(rgb(c), rgb(d), k / steps)
    return rgb(stops[-1][1])


def inside(p, a, b):
    hit = False
    for (x0, y0), (x1, y1) in zip(p, p[1:] + p[:1]):
        if (y0 > b) != (y1 > b) and a < x0 + (b - y0) * (x1 - x0) / (y1 - y0):
            hit = not hit
    return hit


def ridge(seed, base, high, step):
    """a broken line of rocks or hills: x -> y"""
    r = random.Random(seed)
    at = [base - r.random() * high for _ in range(W // step + 3)]
    return lambda x: at[x // step] + (at[x // step + 1] - at[x // step]) * (x % step) / step


# ---- letters ---------------------------------------------------------------

FONT = dict(zip("ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789'-.,/:!?&+", (
    "7E1111117E 7F49494936 3E41414122 7F4141221C 7F49494941 7F09090901 3E4149497A 7F0808087F 417F41 2040413F01 "
    "7F08142241 7F40404040 7F020C027F 7F0408107F 3E4141413E 7F09090906 3E4151215E 7F09192946 4649494931 01017F0101 "
    "3F4040403F 1F2040201F 3F4038403F 6314081463 0708700807 6151494543 "
    "3E4141413E 427F40 4261514946 2141454B31 1814127F10 2745454539 3C4A494930 0171090503 3649494936 064949291E "
    "0503 0808080808 6060 5030 2010080402 3636 5F 0201510906 3649552250 08083E0808").split()))
WIDE = {"M": "7F7F060C067F7F", "W": "7F7F3018307F7F"}       # (these two would fill up)
TINTS = {"z": ("#FFFFFF", "#7FE07A", "#06200E"), "s": ("#FFFFFF", "#C08BFF", "#1A0630"),
         "g": ("#FFF6C8", "#E8A92E", "#2A1804"), "k": ("#0B1116", "#0B1116", None),
         "d": ("#A7B4AE", "#7F8F96", "#0B1116"), "r": ("#FFD0C4", "#F0604E", "#2A0606")}


def letters():
    """-> the sheet, 18x18 a cell, a row for each tint; where each letter is and how wide"""
    px, info = {}, {}
    for n, (ch, code) in enumerate(FONT.items()):
        cols = list(bytes.fromhex(code)) + [0]
        bold = [c | (cols[i - 1] if i else 0) for i, c in enumerate(cols)]
        if ch in WIDE:
            bold = list(bytes.fromhex(WIDE[ch]))
        on = {(x, y) for x, c in enumerate(bold) for y in range(7) if c >> y & 1}
        info[ch] = [n * 18, (len(bold) + 1) * 2]
        for row, (top, low, edge) in enumerate(TINTS.values()):
            for y in range(9):
                for x in range(9):
                    c = None
                    if (x - 1, y - 1) in on:
                        c = mix(rgb(top), rgb(low), near(1, 6, y - 1))
                    elif edge and any((x - 1 + a, y - 1 + b) in on for a in (-1, 0, 1) for b in (-1, 0, 1)):
                        c = rgb(edge)
                    if c:
                        for k in range(4):
                            px[n * 18 + x * 2 + k % 2, row * 18 + y * 2 + k // 2] = c
    w, h = len(FONT) * 18, len(TINTS) * 18
    return (w, h, b"".join(bytes(px[x, y]) + b"\xff" if (x, y) in px else bytes(4) for y in range(h)
                           for x in range(w))), info


LOGO = (((1, 0), (10, 0), (10, 3), (3, 3), (3, 4.5), (9, 4.5), (10, 5.5), (10, 11), (9, 12), (0, 12), (0, 9), (7, 9),
         (7, 7.5), (1, 7.5), (0, 6.5), (0, 1)),
        ((0, 12), (0, 0), (3, 0), (6, 5), (9, 0), (12, 0), (12, 12), (9, 12), (9, 5.6), (6, 10.4), (3, 5.6), (3, 12)),
        ((0, 0), (10, 0), (10, 3), (4, 9), (10, 9), (10, 12), (0, 12), (0, 9), (6, 3), (0, 3)),
        ((0, 0), (9, 0), (10, 1), (10, 5), (9, 6), (10, 7), (10, 11), (9, 12), (0, 12), (0, 9), (7, 9), (7, 7.5),
         (2, 7.5), (2, 4.5), (7, 4.5), (7, 3), (0, 3)))


def logo(px, x, y, s):
    for n, p in enumerate(LOGO):
        w = max(a for a, _ in p)
        on = {(i, j) for i in range(int(w * s) + 1) for j in range(int(12 * s) + 1)
              if inside(list(p), (i + .5) / s, (j + .5) / s)}
        ink = [(0, "#F6E9FF"), (.45, "#C79BFF"), (.5, "#7A3FD0"), (1, "#E3A8FF")] if n < 2 else \
            [(0, "#F4FFE0"), (.45, "#8CE878"), (.5, "#2E9A48"), (1, "#D8F08A")]
        dark, rim = (rgb("#16042B"), rgb("#FFFFFF")) if n < 2 else (rgb("#03200E"), rgb("#FFFFFF"))
        for a, b in on:
            for i in range(-3, 4):
                for j in range(-3, 6):
                    if abs(i) + abs(j if j < 0 else max(0, j - 2)) < 4 and (a + i, b + j) not in on:
                        px[x + a + i, y + b + j] = dark
        for a, b in on:
            edge = (a, b - 1) not in on or (a - 1, b) not in on
            px[x + a, y + b] = rim if edge else ramp(ink, b / 12 / s, a, b, 5)
        x += round((w + 1.2) * s)


# ---- things ----------------------------------------------------------------

def triforce(w, h):
    """-> {(x, y): colour}, with a light and a dark side"""
    out = {}
    for y in range(h):
        for x in range(w):
            u, v = (x + .5) / w, (y + .5) / h
            if abs(u - .5) * 2 > v or (v > .5 and abs(u - .5) * 2 < 1 - v):
                continue
            t = v * 2 % 1
            own = abs(u - .5) * 2 if v < .5 else abs(abs(u - .5) * 2 - .5) * 2 / 2
            low = t > 1 - 2.4 / h * 2
            out[x, y] = rgb("#FFF7CC" if t < .22 or own > v % .5 - 1.6 / w * 1.2 and u < .5 else
                            "#B8791A" if low else "#F2C23E")
    return out


def metroid(s):
    """-> {(x, y): (r, g, b)} in a box of 40 x 36 times s"""
    out = {}
    n = lambda v: v / s
    for j in range(int(36 * s)):
        for i in range(int(40 * s)):
            x, y = n(i + .5) - 20, n(j + .5)
            d = math.hypot(x / 18, (y - 14) / 13)
            if d < 1 and y < 21:
                c = ramp([(0, "#7FE8A0"), (.6, "#3FB87A"), (.86, "#1F7F66"), (1, "#D8FFE0")], d, i, j, 3)
                for a, b, r in ((-8, 14, 5), (8, 14, 5), (0, 9, 5)):
                    q = math.hypot(x - a, y - b)
                    if q < r:
                        c = rgb("#FF8C7A" if math.hypot(x - a + 1.6, y - b + 1.6) < 1.7 else "#C8283C" if q < r - 1
                                else "#6A1030")
                if math.hypot((x + 9) / 5, (y - 5) / 2) < 1:
                    c = rgb("#F2FFF4")
                out[i, j] = c
            else:
                for a, w, y0, y1, lean in ((-12, 3.2, 20, 34, .45), (12, 3.2, 20, 34, -.45), (-4, 2.4, 20, 29, .15),
                                           (4, 2.4, 20, 29, -.15)):
                    if y0 <= y < y1 and abs(x - a - lean * (y - y0) * (y - y0) / 8) < w * (1 - (y - y0) / (y1 - y0)):
                        out[i, j] = rgb("#E8D8FF" if y > y1 - 6 else "#8C6AC8")
    return out


def outlined(d, w, h, c):
    e = {(x + a, y + b): rgb(c) for x, y in d for a, b in ((-1, 0), (1, 0), (0, -1), (0, 1))}
    e.update(d)
    return w, h, b"".join(bytes(e[x, y]) + b"\xff" if (x, y) in e else bytes(4) for y in range(h) for x in range(w))


def shift(d, x, y):
    return {(a + x, b + y): c for (a, b), c in d.items()}


# ---- pictures --------------------------------------------------------------

def flat(px):
    return W, H, b"".join(bytes(px[x, y]) + b"\xff" for y in range(H) for x in range(W))


seam = lambda y: 160 + (H / 2 - y) * .28


def title():
    px = {}
    rocks, far = ridge(5, 214, 34, 7), ridge(8, 196, 40, 11)
    hills, woods = ridge(2, 196, 12, 40), ridge(9, 222, 10, 9)
    for y in range(H):
        for x in range(W):
            if x < seam(y):
                c = ramp([(0, "#0C0418"), (.35, "#2A0F4E"), (.62, "#6A2A9C"), (.82, "#D06AC8")], y / H, x, y)
            else:
                c = ramp([(0, "#03120A"), (.35, "#0A3A24"), (.62, "#2E8A48"), (.82, "#D6E87A")], y / H, x, y)
            px[x, y] = c
    for _ in range(110):
        x, y = rnd.randrange(W), rnd.randrange(150)
        px[x, y] = mix(px[x, y], (255, 255, 255), rnd.choice((.4, .7, 1)))
    # Zebes
    for y in range(H):
        for x in range(150):
            d = math.hypot(x - 66, y - 158) / 46
            if d < 1:
                lit = max(0, 1 - math.hypot(x - 50, y - 138) / 74)
                lit += .1 * math.sin(y / 3.1 + math.sin(x / 9) * 2)
                for a, b, r in ((50, 142, 9), (78, 150, 6), (60, 164, 5), (86, 134, 4)):
                    q = math.hypot(x - a, y - b) / r
                    lit += -.2 if q < .8 else .16 if q < 1.1 else 0
                px[x, y] = ramp([(0, "#1A0833"), (.35, "#4E1F86"), (.7, "#A24FD0"), (1, "#F2B0F0")], lit, x, y)
            elif d < 1.13:
                px[x, y] = mix(px[x, y], rgb("#E08CFF"), (1.13 - d) * 3)
    # the light behind the castle
    tx, ty = 240, 122
    for y in range(H):
        for x in range(int(seam(y)) + 1, W):
            d = math.hypot(x - tx - 24, y - ty - 24)
            ray = .5 + .5 * math.cos(math.atan2(y - ty - 24, x - tx - 24) * 14)
            k = max(0, 1 - d / 92) * (.35 + .5 * (ray > .55))
            px[x, y] = mix(px[x, y], rgb("#FFF2A0"), int(k * 6 + BAYER[y & 3][x & 3] / 16) / 6)
    px.update(shift(triforce(48, 42), tx, ty - 6))

    def keep(x, y, w, h, roof=0):
        for b in range(int(y), 215):
            for a in range(x, x + w):
                if b < y + h and a > seam(b):
                    edge = a == x or b == y
                    px[a, b] = rgb("#2C6A40" if edge else "#0B2E1A")
        for a in range(x, x + w, 4):                # battlements
            for k in range(2):
                for j in range(1, 4):
                    if not roof and a + k < x + w:
                        px[a + k, y - j] = rgb("#0B2E1A")
        for j in range(roof):
            for a in range(int(w / 2 * (1 - j / roof)) + 1):
                for q in (x + w // 2 - a, x + w // 2 + a - 1):
                    px[q, y - 1 - j] = rgb("#3E8A50" if q < x + w // 2 - a + 1 and a else "#0F3A22")
        for b in range(int(y) + 7, int(y + h) - 6, 11):
            for j in range(3):
                px[x + w // 2, b + j] = rgb("#FFE27A")
    for t in ((224, 164, 14, 40, 14), (290, 164, 14, 40, 14), (238, 176, 52, 30, 0), (250, 158, 28, 30, 0),
              (257, 150, 14, 20, 18)):
        keep(*t)
    for y in range(H):
        for x in range(W):
            if x < seam(y):
                if y > rocks(x):
                    px[x, y] = rgb("#7A3FB0") if y < rocks(x) + 1.4 else \
                        ramp([(0, "#2A1048"), (1, "#0C0416")], near(rocks(x), H, y), x, y)
                elif y > far(x):
                    px[x, y] = rgb("#8A4FC0") if y < far(x) + 1 else rgb("#4A1F78")
            else:
                if y > woods(x) - 5 * abs(math.sin(x / 4.3)):
                    px[x, y] = ramp([(0, "#0F4A28"), (.4, "#07281A"), (1, "#03120A")], near(205, H, y), x, y)
                elif y > hills(x):
                    px[x, y] = ramp([(0, "#5FBF5A"), (1, "#1A6A38")], near(hills(x), 222, y), x, y)
    glow(px, 1)
    logo(px, 41, 30, 5.2)
    return flat(px)


def glow(px, k):
    """the border between the two worlds"""
    for y in range(H):
        s = seam(y) + 1.6 * math.sin(y / 5) * (y % 3 - 1)
        for x in range(int(s) - 12, int(s) + 13):
            d = abs(x + .5 - s)
            v = 1 if d < 1.1 else max(0, .7 - d / 14)
            v = int(v * 8 + BAYER[y & 3][x & 3] / 16) / 8 * k
            px[x, y] = mix(px[x, y], (255, 255, 255) if d < 1.1 else rgb("#D79CFF" if x < s else "#B8FF9A"), v)


def zelda():
    """woven like the wall of a palace, a small triforce in every other lozenge"""
    px, tri = {}, triforce(9, 8)
    for y in range(H):
        for x in range(W):
            c = ramp([(0, "#0D2E1A"), (.5, "#0A2415"), (1, "#05140B")], y / H, x, y)
            a, b = (x + y) % 32, (x - y) % 32
            if a in (0, 1) or b in (0, 1):
                c = mix(c, rgb("#4FA860"), .2 if a == 0 or b == 0 else .1)
            i, j = (x + 4) % 32, (y + 20) % 32
            if (i, j) in tri:
                c = mix(c, rgb("#8FD070"), .2)
            px[x, y] = c
    return px


def metroids():
    """the map of a station: a grid, and rooms in it"""
    px, r, cells = {}, random.Random(11), {}
    for _ in range(26):
        x, y, across = r.randrange(40), r.randrange(30), r.random() < .6
        for k in range(r.randrange(2, 8)):
            cells[(x + k, y) if across else (x, y + k)] = _
    for y in range(H):
        for x in range(W):
            c = ramp([(0, "#22103E"), (.5, "#190B30"), (1, "#0D051B")], y / H, x, y)
            if x % 8 == 0 or y % 8 == 0:
                c = mix(c, rgb("#A070F0"), .09)
            i, j = x // 8, y // 8
            n = cells.get((i, j))
            if n is not None:
                c = mix(c, rgb("#8A4FE0"), .16)
                for a, b, on in ((-1, 0, x % 8 == 0), (1, 0, x % 8 == 7), (0, -1, y % 8 == 0), (0, 1, y % 8 == 7)):
                    if on and (i + a, j + b) not in cells:
                        c = mix(c, rgb("#D0A8FF"), .22)
            px[x, y] = c
    return px


def main():
    z, s = zelda(), metroids()
    both = {(x, y): (s if x < seam(y) else z)[x, y] for x, y in z}
    glow(both, .55)
    sheet, info = letters()
    d = {"bg.title": title(), "bg.both": flat(both), "bg.z": flat(z), "bg.s": flat(s), "letters": sheet,
         "metroid": outlined(shift(metroid(1), 1, 1), 42, 38, "#12042A"),
         "em.s": outlined(shift(metroid(.5), 1, 1), 22, 20, "#12042A"),
         "em.z": outlined(shift(triforce(20, 17), 1, 1), 22, 20, "#2A1804")}
    with open(os.path.join(ROOT, "smz3", "data", "theme.pack"), "wb") as f:
        f.write(mapmaker.pack(d))
    with open(os.path.join(ROOT, "smz3", "data", "letters.json"), "w") as f:
        import json
        json.dump({"at": info, "tints": list(TINTS)}, f)
    if len(sys.argv) > 1:
        for n, (w, h, raw) in d.items():
            part = lambda k, b: struct.pack(">I", len(b)) + k + b + struct.pack(">I", zlib.crc32(k + b))
            rows = b"".join(b"\0" + raw[y * w * 4:(y + 1) * w * 4] for y in range(h))
            with open(os.path.join(sys.argv[1], n + ".png"), "wb") as f:
                f.write(b"\x89PNG\r\n\x1a\n" + part(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 6, 0, 0, 0)) +
                        part(b"IDAT", zlib.compress(rows, 9)) + part(b"IEND", b""))


if __name__ == "__main__":
    main()
