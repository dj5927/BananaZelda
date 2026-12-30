#!/usr/bin/env python3
"""Draws smz3/data/glyphs.png and glyphs.json: the Play tab's icons (white, coloured in when loaded) and, below
them, the player's mark in the steps of its pulse. python3 tools/bake_glyphs.py"""
import json
import math
import os
import struct
import zlib

DATA = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "smz3", "data")
N = 8                       # samples each way


def rect(x, y, w, h):
    return lambda a, b: x <= a < x + w and y <= b < y + h


def circle(x, y, r):
    return lambda a, b: (a - x) ** 2 + (b - y) ** 2 < r * r


def poly(*p):
    def inside(a, b):
        hit = False
        for (x0, y0), (x1, y1) in zip(p, p[1:] + p[:1]):
            if (y0 > b) != (y1 > b) and a < x0 + (b - y0) * (x1 - x0) / (y1 - y0):
                hit = not hit
        return hit
    return inside


def stroke(width, *p):
    def on(a, b):
        for (x0, y0), (x1, y1) in zip(p, p[1:]):
            dx, dy = x1 - x0, y1 - y0
            t = max(0, min(1, ((a - x0) * dx + (b - y0) * dy) / (dx * dx + dy * dy)))
            if math.hypot(a - x0 - t * dx, b - y0 - t * dy) < width / 2:
                return True
        return False
    return on


def any_of(*f):
    return lambda a, b: any(g(a, b) for g in f)


def less(f, *g):
    return lambda a, b: f(a, b) and not any(h(a, b) for h in g)


def tri(x, y, w, h=10):
    return poly((x, y - h), (x + w, y), (x, y + h))


def turned(f, k):
    c, s = math.cos(k), math.sin(k)
    return lambda a, b: f((a - 16) * c + (b - 16) * s, (b - 16) * c - (a - 16) * s)


teeth = [turned(rect(-3, -14, 6, 8), i * math.pi / 4) for i in range(8)]
lens = [less(circle(13, 13, 10), circle(13, 13, 6)), stroke(4, (19, 19), (27, 27)), rect(9, 11.8, 8, 2.4)]
wing = [(37, 7), (15, 16.5), (25, 19), (27.5, 29)]
edge = stroke(2.5, *(wing + wing[:1]))
almond = lambda r: lambda a, b: math.hypot(a - 16, b - 25) < r and math.hypot(a - 16, b - 7) < r
eye = any_of(less(almond(17), almond(14.2)), less(circle(16, 16, 4.6), circle(17.6, 14.4, 1.4)))
ICONS = {                   # drawn in a 32x32 box: name: (size, shape)
    "save": (34, any_of(less(rect(4, 4, 24, 24), rect(9, 4, 13, 8), rect(8, 17, 16, 11)), rect(17, 5, 3, 6),
                        rect(11, 20, 10, 2), rect(11, 24, 10, 2))),
    "load": (34, any_of(less(any_of(rect(3, 6, 10, 4), rect(3, 9, 24, 18)), rect(6, 13, 26, 14)),
                        poly((8, 15), (31, 15), (26, 27), (3, 27)))),
    "rewind": (34, any_of(tri(16, 16, -13), tri(29, 16, -13))), "fast": (34, any_of(tri(3, 16, 13), tri(16, 16, 13))),
    "pause": (34, any_of(rect(7, 5, 7, 22), rect(18, 5, 7, 22))), "play": (34, tri(7, 16, 20, 12)),
    "shot": (34, any_of(less(any_of(rect(3, 9, 26, 18), rect(11, 5, 10, 5)), circle(16, 18, 6.5)), circle(16, 18, 3.5))),
    "gear": (26, less(any_of(circle(16, 16, 10), *teeth), circle(16, 16, 4.5))),
    "up": (32, poly((6, 21), (16, 10), (26, 21))), "down": (32, poly((6, 11), (16, 22), (26, 11))),
    "up_s": (24, poly((6, 21), (16, 10), (26, 21))), "down_s": (24, poly((6, 11), (16, 22), (26, 11))),
    "left_s": (24, poly((21, 6), (10, 16), (21, 26))),
    "zoom_in": (24, any_of(rect(11.8, 9, 2.4, 8), *lens)), "zoom_out": (24, any_of(*lens)),
    "sun": (26, any_of(circle(16, 16, 6.5), *[turned(rect(-1.6, -15, 3.2, 6), i * math.pi / 4) for i in range(8)])),
    "moon": (26, less(circle(15, 16, 12), circle(21, 12, 10.5))),
    "bolt": (16, poly((19, 1), (7, 18), (15, 18), (12, 31), (25, 13), (17, 13))),
    "trash": (26, any_of(rect(5, 7, 22, 3), rect(12, 3, 8, 3), less(rect(7, 12, 18, 17), rect(11, 14, 2, 12),
                                                                   rect(15, 14, 2, 12), rect(19, 14, 2, 12)))),
    "wait": (18, any_of(rect(5, 1, 22, 4), rect(5, 27, 22, 4), poly((8, 6), (24, 6), (17.5, 16), (24, 26), (8, 26),
                                                                  (14.5, 16)))),
    "coffee": (28, any_of(poly((5, 12), (23, 12), (21.5, 26), (6.5, 26)), less(circle(23, 17.5, 6), circle(23, 17.5, 3.2)),
                          rect(3, 28, 22, 2.6), *[stroke(2.2, (x, 9.5), (x + 1.6, 7), (x - .4, 4.5), (x + 1.2, 2))
                                                  for x in (9, 13.6, 18.2)])),
    "eye": (32, eye), "eye_off": (32, any_of(less(eye, stroke(7, (6, 27), (26, 5))), stroke(2.6, (6, 27), (26, 5))))}


def cover(f, x, y, k):
    return sum(f((x + (i + .5) / N) / k, (y + (j + .5) / N) / k) for i in range(N) for j in range(N)) / N / N


sheet, where, at = {}, {}, 0
for name, (size, f) in ICONS.items():
    where[name] = [at, 0, size, size]
    for y in range(size):
        for x in range(size):
            sheet[at + x, y] = (255, 255, 255, round(255 * cover(f, x, y, size / 32)))
    at += size
for name, f in (("follow", any_of(poly(*wing), edge)), ("look", edge)):
    where[name] = [at, 0, 52, 36]
    for y in range(36):
        for x in range(52):
            sheet[at + x, y] = (255, 255, 255, round(255 * cover(f, x, y, 1)))
    at += 52
PHASES, S = 5, 44
for p in range(PHASES):
    t = p / PHASES
    where["me%d" % p] = [p * S, 36, S, S]
    layers = [(less(circle(22, 22, 8.5 + t * 13), circle(22, 22, 5.5 + t * 13)), (255, 255, 255), 1 - t),
              (circle(22, 22, 8.5), (11, 17, 22), 1), (circle(22, 22, 7), (255, 255, 255), 1),
              (circle(22, 22, 4.5), (47, 155, 232), 1)]
    for y in range(S):
        for x in range(S):
            c, a = (0, 0, 0), 0
            for f, ink, k in layers:
                v = cover(f, x, y, 1) * k
                if v:
                    n = v + a * (1 - v)
                    c = tuple((i * v + o * a * (1 - v)) / n for i, o in zip(ink, c))
                    a = n
            sheet[p * S + x, 36 + y] = tuple(round(v) for v in c) + (round(255 * a),)
for i, ink in enumerate(((201, 140, 255), (120, 224, 96))):     # the ways to Super Metroid, to A Link to the Past
    where["warp_" + "sz"[i]] = [PHASES * S + i * 30, 36, 30, 30]
    # three arms that turn inwards, about a dark middle for the number

    def arms(x, y):
        r, t = math.hypot(x - 15, y - 15), math.atan2(y - 15, x - 15)
        return 8 <= r <= 13 and (t / math.tau * 3 + (r - 8) / 9) % 1 < .74
    for y in range(30):
        for x in range(30):
            out, on = cover(circle(15, 15, 14.5), x, y, 1), cover(arms, x, y, 1)
            c = tuple(round(a * on + b * (1 - on)) for a, b in zip(ink, (11, 17, 22)))
            sheet[PHASES * S + i * 30 + x, 36 + y] = c + (round(255 * out),)
RINGS, ACROSS = 36, 12
for p in range(RINGS):                  # two rings that spread about the player's picture, one after the other
    left, top = p % ACROSS * S, 36 + S + p // ACROSS * S
    where["ring%d" % p] = [left, top, S, S]
    for y in range(S):
        for x in range(S):
            c, a = (0, 0, 0), 0
            for t in (p / RINGS, (p / RINGS + .5) % 1):
                r, fade = 11 + t * 10, (1 - t) ** .8 * min(1, t * 6)
                for f, ink in ((less(circle(22, 22, r + .8), circle(22, 22, r - 3.2)), (11, 17, 22)),
                               (less(circle(22, 22, r), circle(22, 22, r - 2.4)), (255, 255, 255))):
                    v = cover(f, x, y, 1) * fade
                    if v:
                        n = v + a * (1 - v)
                        c = tuple((i * v + o * a * (1 - v)) / n for i, o in zip(ink, c))
                        a = n
            sheet[left + x, top + y] = tuple(round(v) for v in c) + (round(255 * a),)
# places on Zelda's maps, pixel by pixel: a dungeon, a cave, a house; large and small, and dimmed once they are empty
PLACES = {
    "dungeon": ("""
aa.aa.........aa.aa.
aabaa.........aabaa.
abbbc.........abbbc.
abbbcaa.aa.aa.abbbc.
abkbcab.bb.bc.abkbc.
abkbcabbbbbbc.abkbc.
abkbcabbbbbbcaabkbc.
abbbcabbkkbbcbabbbc.
abbbcabkkkkbcbabbbc.
abbbcbkkkkkkcbabbbc.
abbbcbkykkykcbabbbc.
abbbcbkykkykcbabbbc.
abbbcbkykkykcbabbbc.
abbbcbkykkykcbabbbc.
abbbcbkykkykcbabbbc.
bbbbcckykkykccbbbbc.""", """
aa......aa.
abc....abc.
abcaaaaabc.
abcbkkbbbc.
kbckkkkbkc.
abckkkkbbc.
abckykykbc.
abckykykbc.
bbckykykcc.""", "aA#CFE0FF bB#6E8CF0 cC#3A4BB0 kK#10131C yY#E0A83A"),
    "cave": ("""
.......aaaaa........
.....aaabbbbba......
....aabbbbbbbbb.....
...aabbbbbbbbbbc....
..aabbbbccccbbbbc...
..abbbcckkkkccbbcc..
.aabbckkkkkkkkcbbc..
.abbckkkkkkkkkkcbcc.
.abbckkkkkkkkkkcbbc.
aabckkkkkkkkkkkkcbcc
abbckkkkkkkkkkkkcbbc
abbckkkkkkkkkkkkcbbc
abbckkkkkkkkkkkkcbbc
abbckkkkkkkkkkkkcbbc
bbcckkkkkkkkkkkkccbc
bccckkkkkkkkkkkkcccc""", """
...aaaa....
..abbbbbc..
.abbcccbbc.
.abckkkcbc.
abckkkkkcbc
abckkkkkcbc
abckkkkkcbc
bbckkkkkcbc
bcckkkkkccc""", "aA#E8CFA0 bB#B48A56 cC#6E4C2A kK#0C0A0E"),
    "house": ("""
....aaaaaaaaaaaa....
...abbbbbbbbbbbbc...
..abbbbbbbbbbbbbbc..
..acccccccccccccccc.
.abbbbbbbbbbbbbbbbc.
.abbbbbbbbbbbbbbbbbc
acccccccccccccccccc.
abbbbbbbbbbbbbbbbbbc
cccccccccccccccccccc
.wwwwwwwwwwwwwwwwww.
.wggwwwkkkkkkwwggww.
.wggwwwkddddkwwggww.
.wggwwwkddddkwwggww.
.wwwwwwkdddykwwwwww.
.wwwwwwkddddkwwwwww.
.vvvvvvkddddkvvvvvv.""", """
..aaaaaaa..
.abbbbbbbc.
abbbbbbbbbc
ccccccccccc
.wwwwwwwww.
.wgwkkkwgw.
.wgwkdkwgw.
.wwwkdkwww.
.vvvkdkvvv.""", "aA#FF9A80 bB#D8493A cC#8E2320 wW#F4E6C4 vV#C4AE84 kK#1C1008 dD#7A4A22 yY#F0C545 gG#58A8E8"),
}
MARK, MINI = (24, 20), (14, 12)
for i, (name, (big, small, inks)) in enumerate(PLACES.items()):
    inks = {q[0]: tuple(int(q[3:][k:k + 2], 16) for k in (0, 2, 4)) for q in inks.split()}
    for j, (art, (w, h)) in enumerate(((big, MARK), (small, MINI))):
        art = art.strip("\n").split("\n")
        dots = {(x + 1 + (w - 2 - max(map(len, art))) // 2, y + 1 + (h - 2 - len(art)) // 2): inks[q]
                for y, r in enumerate(art) for x, q in enumerate(r) if q in inks}
        for empty in (0, 1):
            left, top = (i * 2 + empty) * 40 + j * 25, 36 + 4 * S
            where["%s%d%d" % (name, j, empty)] = [left, top, w, h]
            for x, y in {(x + a, y + b) for x, y in dots for a in (-1, 0, 1) for b in (-1, 0, 1)}:
                c = dots.get((x, y))
                if c and empty:             # half as bright, and grayer
                    gray = sum(c) / 3
                    c = tuple(round((v * .4 + gray * .6) * .55) for v in c)
                sheet[left + x, top + y] = (c or (11, 17, 22)) + (255,)
w, h = max(at, PHASES * S + 60, ACROSS * S), 36 + 4 * S + MARK[1]
raw = b"".join(b"\0" + b"".join(bytes(sheet.get((x, y), (0, 0, 0, 0))) for x in range(w)) for y in range(h))
part = lambda k, d: struct.pack(">I", len(d)) + k + d + struct.pack(">I", zlib.crc32(k + d))
with open(os.path.join(DATA, "glyphs.png"), "wb") as f:
    f.write(b"\x89PNG\r\n\x1a\n" + part(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 6, 0, 0, 0)) +
            part(b"IDAT", zlib.compress(raw, 9)) + part(b"IEND", b""))
json.dump({"icons": where, "tint": 36, "phases": PHASES, "rings": RINGS}, open(os.path.join(DATA, "glyphs.json"), "w"))
print(w, h)
