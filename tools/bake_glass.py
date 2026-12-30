"""Makes smz3/data/glass.png and glass.json: the pane that lies over the touch screen in Maridia's Glass Tunnel, its cracks
in three steps, and its shards. All of it is drawn here, nothing comes out of the game. (python3 tools/bake_glass.py)"""
import json
import math
import os
import random
import struct
import zlib

W, H = 320, 240
DATA = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "smz3", "data")
# glints: how far down, how wide on each side of the middle, how bright; the same again at both edges, half as wide
GLINTS = ((30, 44, .35), (47, 28, .3), (59, 72, .55), (78, 96, .5), (83, 110, .75), (100, 104, .6), (112, 122, .8), (116, 160, 1),
          (120, 84, .5), (131, 112, .7), (152, 92, .6), (157, 60, .45), (178, 74, .55), (193, 34, .3), (208, 50, .35))
RINGS = (1, 0), (7, 26), (11, 62), (14, 104), (15, 150), (12, 196)       # the shards' middles: how many, how far out


def pane():
    """-> [(red, green, blue, alpha)] of the whole pane"""
    out = []
    for y in range(H):
        edge = min(y, H - 1 - y)
        for x in range(W):
            r, g, b, a = 96, 136, 208, 30
            if edge < 5:                                    # the rail it stands in
                k = (.55, 1.25, 1, .8, .4)[edge] * (.6 if x % 20 == 0 else 1)
                r, g, b, a = 74 * k, 122 * k, 76 * k, 235
                if edge == 2 and x % 20 == 10:
                    r, g, b = 20, 34, 22
            elif edge < 26 and (x + y) % 2 and (edge < 14 or (x // 2 + y) % 3):     # it is thicker there
                r, g, b, a = 112, 140, 200, 70 if edge < 14 else 48
            for at, wide, lit in GLINTS:
                far = min(abs(x - W / 2 + .5) / wide, min(x, W - 1 - x) / (wide / 2))
                if y == at and far < 1:
                    k = lit * (1 if far < .35 else .72 if far < .7 else .45)
                    r, g, b, a = 150 + 90 * k, 176 + 74 * k, 240 + 15 * k, 40 + 130 * k
            out.append((min(255, int(r)), min(255, int(g)), min(255, int(b)), int(a)))
    return out


def main():
    rnd = random.Random(0xCEFB)
    middles = []
    for n, far in RINGS:
        for i in range(n):
            turn = (i + rnd.uniform(-.3, .3)) / n * math.tau + far
            r = far * rnd.uniform(.86, 1.14)
            middles.append((W / 2 + r * math.cos(turn), H / 2 + r * math.sin(turn) * .86))
    whose = [min(range(len(middles)), key=lambda i: (x - middles[i][0]) ** 2 + (y - middles[i][1]) ** 2)
             for y in range(H) for x in range(W)]
    glass = pane()
    split = [x + 1 < W and whose[y * W + x + 1] != whose[y * W + x] or y + 1 < H and whose[(y + 1) * W + x] != whose[y * W + x]
             for y in range(H) for x in range(W)]
    rows = [glass[y * W:(y + 1) * W] for y in range(H)]
    none = (0, 0, 0, 0)
    for reach in (62, 128, 999):                            # as far as the cracks have come
        for y in range(H):
            rows.append([(236, 246, 255, 225) if split[y * W + x] and math.hypot(x - W / 2, y - H / 2) <
                         reach * (1 + .3 * math.sin(whose[y * W + x] * 2.4)) else none for x in range(W)])
    cut, boxes = [], {}
    for i, k in enumerate(whose):
        x, y = i % W, i // W
        b = boxes.setdefault(k, [x, y, x, y])
        b[:] = min(b[0], x), min(b[1], y), max(b[2], x), max(b[3], y)
    left, top, high = 0, len(rows), 0
    for k, (x0, y0, x1, y1) in sorted(boxes.items(), key=lambda q: q[1][1] - q[1][3]):
        w, h = x1 - x0 + 1, y1 - y0 + 1
        if left + w > W:
            left, top, high = 0, top + high, 0
        high = max(high, h)
        rows += [[none] * W for _ in range(top + h - len(rows))]
        for y in range(h):
            for x in range(w):
                at = (y0 + y) * W + x0 + x
                if whose[at] == k:
                    r, g, b, a = glass[at]
                    rows[top + y][left + x] = (236, 246, 255, 235) if split[at] else (r, g, b, min(255, a + 60))
        cut.append([left, top, w, h, x0, y0])
        left += w
    raw = b"".join(b"\0" + b"".join(map(bytes, row)) for row in rows)
    part = lambda kind, d: struct.pack(">I", len(d)) + kind + d + struct.pack(">I", zlib.crc32(kind + d))
    with open(os.path.join(DATA, "glass.png"), "wb") as f:
        f.write(b"\x89PNG\r\n\x1a\n" + part(b"IHDR", struct.pack(">IIBBBBB", W, len(rows), 8, 6, 0, 0, 0)) +
                part(b"IDAT", zlib.compress(raw, 9)) + part(b"IEND", b""))
    with open(os.path.join(DATA, "glass.json"), "w") as f:
        json.dump(cut, f, separators=(",", ":"))
    print(len(cut), "shards,", len(rows), "rows")


if __name__ == "__main__":
    main()
