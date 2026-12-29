#!/usr/bin/env python3
"""Takes the title's drawing (a PNG with a clear background, 1920x1080) apart, and draws its sky, border and lights:
smz3/data/title.pack.
python3 tools/bake_title.py DRAWING"""
import math
import os
import random
import sys

from bake_theme import ROOT, mapmaker, mix, ramp
from smz3 import title, ui

W, H = 640, 480
LEFT, TOP, RIGHT, BOTTOM = 330, 84, 1560, 1018      # what is drawn on
SCALE, X, Y = 0.392, 72, 27                         # and where it goes


def sky():
    r, px = random.Random(3), {}
    for y in range(H // 2):
        for x in range(W // 2):
            px[x, y] = ramp([(0, "#05060F"), (.35, "#0A0E22"), (.7, "#141A3C"), (1, "#262B5C")], y / (H / 2), x, y)
    for _ in range(170):
        at = r.randrange(W // 2), r.randrange(214)
        px[at] = mix(px[at], (255, 255, 255), r.choice((.25, .5, .9)))
    return px


def smaller(w, h, d):
    """the drawing at its size on the screen: {(x, y): (red, green, blue, how much covers)}"""
    out = {}
    for j in range(int((BOTTOM - TOP) * SCALE)):
        y0, y1 = TOP + j / SCALE, TOP + (j + 1) / SCALE
        for i in range(int((RIGHT - LEFT) * SCALE)):
            x0, x1 = LEFT + i / SCALE, LEFT + (i + 1) / SCALE
            sums, cover, area = [0, 0, 0], 0, 0
            for y in range(int(y0), min(h, math.ceil(y1))):
                for x in range(int(x0), min(w, math.ceil(x1))):
                    part = (min(y + 1, y1) - max(y, y0)) * (min(x + 1, x1) - max(x, x0))
                    at = (y * w + x) * 4
                    a = d[at + 3] * part
                    sums = [s + d[at + k] * a for k, s in enumerate(sums)]
                    cover, area = cover + a, area + part
            if cover:
                out[i, j] = [s / cover for s in sums] + [cover / area / 255]
    return out


def cut(art, box, whose):
    x0, y0, w, h = box
    out = bytearray(w * h * 4)
    for (i, j), p in art.items():
        x, y = i + X - x0, j + Y - y0
        if whose(i + X, j + Y) and 0 <= x < w and 0 <= y < h:
            out[(y * w + x) * 4:(y * w + x) * 4 + 4] = bytes([min(255, round(v)) for v in p[:3]] + [round(p[3] * 255)])
    return w, h, bytes(out)


def part(x, y):
    """which of the drawing's parts a pixel belongs to"""
    x, y = LEFT + (x - X) / SCALE, TOP + (y - Y) / SCALE       # (in the drawing)
    if x > 1366 and y > 768:
        return title.LOGO
    if y < (319 + (x - 442) * .27 if x < 1003 else 460 - (x - 1003) * .36):
        return title.HYRULE
    return title.ZEBES if x <= 944 else title.RIBBON


class Picture:
    def __init__(self, w, h):
        self.w, self.h, self.px = w, h, bytearray(w * h * 4)

    def put(self, x, y, color, alpha=255):
        if 0 <= x < self.w and 0 <= y < self.h:
            self.px[(y * self.w + x) * 4:(y * self.w + x) * 4 + 4] = bytes(color) + bytes((alpha,))

    def box(self, x, y, w, h, color, alpha=255):
        for j in range(y, y + h):
            for i in range(x, x + w):
                self.put(i, j, color, alpha)

    def lay(self, pic, x, y, change=lambda c: c):
        w, h, px = pic
        for j in range(h):
            for i in range(w):
                p = px[(j * w + i) * 4:(j * w + i) * 4 + 4]
                if p[3] > 127:
                    self.put(x + i, y + j, change(tuple(p[:3])))

    def done(self):
        return self.w, self.h, bytes(self.px)


hexed = lambda s: tuple(int(s[i:i + 2], 16) for i in (1, 3, 5))
TINTS = "#FFC93C", "#B878FF", "#4AD8FF", "#FFFFFF", "#C8F56A"


def halo(n, out, x0, y0, color, most):
    for y in range(n):
        for x in range(n):
            d = math.hypot(x + .5 - n / 2, y + .5 - n / 2) / (n / 2)
            if d < 1:
                k = (1 - d) ** 1.6
                out.put(x0 + x, y0 + y, mix(color, (255, 255, 255), k * .6), round(255 * most * k))


def border(on, emblems):
    """the whole of it, one state"""
    p, e = Picture(W, H), title.EDGE
    for i, names in enumerate((("#0D0618", "#4A2D8A", "#8D5FE0", "#2A1758"), ("#120D02", "#7A5A12", "#FFD75E", "#3D2C08"))):
        dark = hexed(names[0])
        k, m, l, d = [dark] + [hexed(n) if on else mix(dark, hexed(n), .4) for n in names[1:]]
        x0, left = i * W // 2, not i
        side = 0 if left else W - e
        p.box(x0, 0, W // 2, e, k), p.box(x0, H - e, W // 2, e, k), p.box(side, 0, e, H, k)
        a = x0 + (2 if left else 0)
        p.box(a, 2, 318, e - 4, m), p.box(a, H - e + 2, 318, e - 4, m), p.box(side + 2, 2, e - 4, H - 4, m)
        inner, long = x0 + (e - 1 if left else 0), W // 2 - e + 1
        p.box(a, 2, 318, 2, l), p.box(inner, H - e, long, 1, l), p.box(inner, e - 1, long, 1, l)
        p.box(e - 1 if left else W - e, e - 1, 1, H - 2 * e + 2, l), p.box(2 if left else W - 4, 2, 2, H - 4, l)
        if left:
            for n in range(13):
                p.box(26 + n * 24, 4, 2, 5, d), p.box(26 + n * 24, H - e + 4, 2, 5, d)
            for n in range(18):
                p.box(4, 28 + n * 25, 5, 2, d)
            for n in range(12):
                p.box(34 + n * 24, 5, 9, 3, hexed("#1B0F3A")), p.box(34 + n * 24, H - e + 5, 9, 3, hexed("#1B0F3A"))
            for n in range(17):
                p.box(5, 36 + n * 25, 3, 9, hexed("#1B0F3A"))
        else:
            for x, y in [(336 + n * 23, y) for n in range(13) for y in (3, H - e + 3)] + \
                    [(W - e + 1, 26 + n * 23) for n in range(19)]:
                gem(p, x, y, d)
        for y in (0, H - title.CORNER):
            x, n = 0 if left else W - title.CORNER, title.CORNER
            p.box(x, y, n, n, k), p.box(x + 2, y + 2, n - 4, n - 4, m), p.box(x + 2, y + 2, n - 4, 2, l)
            p.box(x + 4, y + 4, n - 8, n - 8, d)
            w, h, px = emblems[i]
            for v in range(12):
                for u in range(14):
                    q = px[(v * h // 12 * w + u * w // 14) * 4:][:4]
                    if q[3] > 127:
                        p.put(x + 4 + u, y + 5 + v, tuple(q[:3]) if on else mix((0, 0, 0), q[:3], .3))
    return p


def gem(p, x, y, color, alpha=255):
    for q in range(5):
        p.box(x + 4 - q, y + q, q * 2 + 1, 1, color, alpha)


def main():
    with open(sys.argv[1], "rb") as f:
        art = smaller(*ui.read_png(f.read()))
    with open(os.path.join(ROOT, "smz3", "data", "theme.pack"), "rb") as f:
        theme = mapmaker.unpack(f.read())
    emblems = theme["em.s"], theme["em.z"]
    back, out = sky(), {}
    out["bg.title"] = W // 2, H // 2, b"".join(bytes(back[x, y]) + b"\xff" for y in range(H // 2) for x in range(W // 2))
    for name, box in (("hyrule", title.HYRULE), ("zebes", title.ZEBES), ("ribbon", title.RIBBON), ("logo", title.LOGO)):
        out["t." + name] = cut(art, box, lambda x, y: part(x, y) is box)
    n, tall = title.CORNER, H - 2 * title.CORNER
    across, down = Picture(W, 4 * n), Picture(4 * n, tall)
    for on in (0, 1):
        p = border(on, emblems)
        for k, y0 in enumerate((0, H - n)):
            at = (2 * on + k) * n * W * 4
            across.px[at:at + n * W * 4] = p.px[y0 * W * 4:(y0 + n) * W * 4]
        for y in range(tall):
            for k, x0 in enumerate((0, W - n)):
                at = (y * 4 * n + (2 * on + k) * n) * 4
                down.px[at:at + n * 4] = p.px[((y + n) * W + x0) * 4:((y + n) * W + x0 + n) * 4]
    out["t.across"], out["t.down"] = across.done(), down.done()
    for name, size in (("glow", 36), ("small", 18)):
        p = Picture(size * title.LEVELS, size * len(TINTS))
        for j, color in enumerate(TINTS):
            for i in range(title.LEVELS):
                halo(size, p, i * size, j * size, hexed(color), (i + 1) / title.LEVELS)
        out["t." + name] = p.done()
    p = Picture(80 * 3, 80)
    for i in range(3):
        halo(80, p, i * 80, 0, hexed("#4AA8FF"), .12 + .14 * i)
    out["t.door"] = p.done()
    p = Picture(40, 6)
    for i in range(4):
        gem(p, i * 10, 0, hexed("#FFF6C8"), 64 * (i + 1) - 1)
    out["t.gem"] = p.done()
    p = Picture(88, 20)
    for i, e in enumerate(emblems):
        p.lay(e, i * 22, 0, lambda c: mix((0, 0, 0), c, .28))
        p.lay(e, 44 + i * 22, 0, lambda c: (12, 6, 9))
    out["t.em"] = p.done()
    p = Picture(8, 1)
    for i in range(4):
        p.put(i, 0, (255, 255, 255), (215, 160, 105, 50)[i]), p.put(4 + i, 0, (255, 106, 85), (215, 160, 105, 50)[i])
    out["t.flash"] = p.done()
    p = Picture(44, 56)
    for y in range(56):
        p.box(round((55 - y) * .36), y, 22, 1, (255, 255, 255), 40)
    out["t.shine"] = p.done()
    p = Picture(240, 36)
    for k in range(3):
        for i in range(26):
            p.box(k * 80 + i * 3, 33 - round(i * 1.25), 3 if not i else 2, 2, (207, 230, 255), round(255 * (1 - i / 26) * (1 - k / 3.5)))
    out["t.shoot"] = p.done()
    with open(os.path.join(ROOT, "smz3", "data", "title.pack"), "wb") as f:
        f.write(mapmaker.pack(out))


if __name__ == "__main__":
    main()
