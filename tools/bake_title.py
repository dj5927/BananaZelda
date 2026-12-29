#!/usr/bin/env python3
"""Puts the title's drawing (a PNG with a clear background, 1920x1080) in front of a night sky: smz3/data/title.pack.
python3 tools/bake_title.py DRAWING"""
import math
import os
import random
import sys

from bake_theme import ROOT, mapmaker, mix, ramp
from smz3 import ui

W, H = 640, 480
LEFT, TOP, RIGHT, BOTTOM = 330, 84, 1560, 1018      # what is drawn on
SCALE, X, Y = 0.4545, 34, 1                         # and where it goes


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


def main():
    with open(sys.argv[1], "rb") as f:
        art = smaller(*ui.read_png(f.read()))
    back, out = sky(), bytearray()
    for y in range(H):
        for x in range(W):
            c, p = back[x // 2, y // 2], art.get((x - X, y - Y))
            out += bytes(mix(c, p[:3], p[3]) if p else c) + b"\xff"
    with open(os.path.join(ROOT, "smz3", "data", "title.pack"), "wb") as f:
        f.write(mapmaker.pack({"bg.title": (W, H, bytes(out))}))


if __name__ == "__main__":
    main()
