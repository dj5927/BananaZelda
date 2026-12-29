#!/usr/bin/env python3
"""Makes smz3/data/places.json: the outline of every room of A Link to the Past, the dungeons' floors, and
where each check stands. Positions only; the pictures are drawn on the device (smz3/mapmaker.py).
    python3 tools/bake_maps.py Z3_ROM BUILT_SMZ3_ROM
tools/spots.json has the places on the two worlds and in Super Metroid's areas, some set by hand."""
import base64
import json
import multiprocessing
import os
import struct
import sys
import zlib

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
OUT = os.path.join(ROOT, "smz3", "data", "places.json")
if not os.path.exists(OUT):
    json.dump({"masks": "", "main": [], "places": {}, "z": [], "s": []}, open(OUT, "w"))
from smz3 import game, mapmaker  # noqa: E402
from smz3.z3cpu import I, M, X, Cpu  # noqa: E402

Z = open(sys.argv[1], "rb").read()
Z = Z[len(Z) % 1024:]
BUILT = open(sys.argv[2], "rb").read()
ROOMS = 0x128
word = lambda d, a: d[a] | d[a + 1] << 8

# floors: 5x5 rooms each, 0x0F none, in the game's own map tables
GRIDS = 0x57712 - 25 * 14
DUNGEONS = [
    ("Sewers", 5, "B1 1F 2F", 1), ("Hyrule Castle", 8, "B3 B2 B1 1F 2F", 4), ("Eastern Palace", 13, "1F 2F", 5),
    ("Desert Palace", 15, "B1 1F 2F", 18), ("Castle Tower", 19, "2F 3F 4F 5F 6F 7F", 4),
    ("Swamp Palace", 25, "B2 B1 1F", 8), ("Palace of Darkness", 28, "B1 1F", 7), ("Misery Mire", 30, "B2 B1 1F", 12),
    ("Skull Woods", 33, "B2 B1", 9), ("Ice Palace", 35, "B7 B6 B5 B4 B3 B2 B1 1F", 11),
    ("Tower of Hera", 43, "1F 2F 3F 4F 5F 6F", 5), ("Thieves' Town", 49, "B2 B1 1F", 10),
    ("Turtle Rock", 52, "B3 B2 B1 1F", 13), ("Ganon's Tower", 56, "B1 1F 2F 3F 4F 5F 6F 7F", 14)]
START = {"Hyrule Castle": "1F", "Eastern Palace": "1F", "Desert Palace": "1F", "Castle Tower": "2F",
         "Swamp Palace": "1F", "Palace of Darkness": "1F", "Misery Mire": "1F", "Skull Woods": "B1",
         "Ice Palace": "1F", "Tower of Hera": "2F", "Thieves' Town": "B1", "Turtle Rock": "1F", "Ganon's Tower": "1F"}


def floors(first, labels):
    out = []
    for k, l in enumerate(labels.split()):
        g = Z[GRIDS + (first + k) * 25:][:25]
        out.append((l, [(i % 5, i // 5, r) for i, r in enumerate(g) if r != 15]))
    return out


FLOORS = {n: floors(g, ls) for n, g, ls, _ in DUNGEONS}
main = [6] * ROOMS
known = set()
for i in range(133):
    r = word(Z, 0x14577 + 2 * i)
    main[r] = Z[0x150E5 + i]
    known.add(r)
for n, _, _, m in DUNGEONS:
    for _, q in FLOORS[n]:
        for _, _, r in q:
            main[r] = m
for r, m in ((5, 6), (0x16, 18), (0xF1, 6)):
    main[r] = m

rooms = mapmaker.Rooms(Z)
chests, sprites, doors, masks, hidden = {}, {}, {}, [], 0
DUNGEON_ROOMS = {r for f in FLOORS.values() for _, q in f for _, _, r in q}


def pieces(out):
    """the parts of a room that hang together (corners count) -> list of sets of tiles"""
    left = {(x, y) for y in range(64) for x in range(64)} - out
    parts = []
    while left:
        todo, part = [left.pop()], set()
        while todo:
            p = todo.pop()
            part.add(p)
            for a in (-1, 0, 1):
                for b in (-1, 0, 1):
                    q = p[0] + a, p[1] + b
                    if q in left:
                        left.discard(q)
                        todo.append(q)
        parts.append(part)
    return parts


def one(r):
    """-> mask, chests, sprites, how many unused parts are hidden"""
    hidden = 0
    try:
        c = rooms.load(r, main[r])
    except (RuntimeError, IndexError):
        return b"\xff" * 512, [], [], 0
    w = c.w
    up = struct.unpack_from("<4096H", w, 0x2000)
    low = struct.unpack_from("<4096H", w, 0x4000)
    g = lambda x, y: up[y * 64 + x]
    chests[r] = [v for v in struct.unpack_from("<6H", w, 0x6E0) if v]
    doors[r] = [v for v in struct.unpack_from("<16H", w, 0x19A0) if v]
    stairs = [v for v in struct.unpack_from("<28H", w, 0x6A8) if v and v < 0x4000]      # (then come the chests)
    # outside: what the first tiles are, from the edge inward
    base = {g(x, y) for x in range(4) for y in range(2)}
    out, todo = set(), [(x, y) for x in range(64) for y in (0, 63)] + [(x, y) for y in range(64) for x in (0, 63)]
    while todo:
        p = todo.pop()
        x, y = p
        if p in out or not (0 <= x < 64 and 0 <= y < 64) or g(x, y) not in base:
            continue
        out.add(p)
        todo += [(x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)]
    # the floor laid under a whole room also lies outside its walls: gone too, unless something stands on it
    p = Z[0xF8000 + r * 3] | Z[0xF8001 + r * 3] << 8 | Z[0xF8002 + r * 3] << 16
    b = Z[(p >> 16 & 127) << 15 | p & 0x7FFF]
    floor = {word(Z, 0x1B52 + f + 2 * i) for f in (b & 0xF0, (b & 15) << 4) for i in range(8)}
    more, todo = set(), [(x + a, y + d) for x, y in out for a, d in ((1, 0), (-1, 0), (0, 1), (0, -1))]
    while todo:
        q = todo.pop()
        x, y = q
        if q in out or q in more or not (0 <= x < 64 and 0 <= y < 64) or g(x, y) not in floor:
            continue
        more.add(q)
        todo += [(x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)]
    near = {((v & 0x1FFF) // 2 % 64 + a, (v & 0x1FFF) // 2 // 64 + d) for v in chests[r]
            for a in range(-1, 3) for d in range(-1, 3)}
    if not more & near:
        out |= more
    for qx in (0, 32):          # a quarter with next to nothing in it was never used
        for qy in (0, 32):
            cells = {(x, y) for x in range(qx, qx + 32) for y in range(qy, qy + 32)} - out
            if cells and len({(g(*q), low[q[1] * 64 + q[0]]) for q in cells}) <= 17 and \
                    all(g(*q) in floor for q in cells) and not near & cells:
                out |= cells
    c.db, c.p = 0, M | X | I
    try:
        c.call(0x09C114)
        sprites[r] = [(w[0xE20 + j], (w[0xD30 + j] << 8 | w[0xD10 + j]) & 511, (w[0xD20 + j] << 8 | w[0xD00 + j]) & 511)
                      for j in range(16) if w[0xDD0 + j]]
    except RuntimeError:
        sprites[r] = []
    if r in DUNGEON_ROOMS:      # a part no door or stairs lead to, with nothing in it: never used either
        ways = [((v & 0x1FFF) // 2 % 64, (v & 0x1FFF) // 2 // 64) for v in doors[r]]
        ways += [(v % 64, v % 4096 // 64) for v in stairs]          # (tiles; the doors are in bytes)
        full = [(x // 8, y // 8) for _, x, y in sprites[r]]
        for part in pieces(out):
            around = {(x + a, y + b) for x, y in part for a in (-1, 0, 1) for b in (-1, 0, 1)}
            if not any(p in around for p in ways) and not any(p in part for p in full) and not near & part:
                if "-v" in sys.argv:
                    print("unused in", hex(r), len(part), min(part), max(part))
                out |= part
                hidden += 1
    m = bytearray(512)
    for x, y in out:
        m[y * 8 + (x >> 3)] |= 1 << (x & 7)
    return bytes(m), chests[r], sprites[r], hidden


with multiprocessing.get_context("fork").Pool(max(2, os.cpu_count() - 2)) as pool:
    for r, (m, ch, sp, n) in enumerate(pool.map(one, range(ROOMS), 8)):
        chests[r], sprites[r], hidden = ch, sp, hidden + n
        masks.append(m)
print(hidden, "unused parts hidden")

# ---- where the checks are: id -> room, x, y in tiles ------------------------
name = lambda i: game.LOCATIONS[i][0]
at = {}
SPRITE = {0x102: 0x1F, 0x107: 0x3B, 0x109: 0xE9, 0xE3: 0x3A, 0x55: 0x73, 0x105: 0x16}
PEOPLE = {289: 0x102, 496: 0x107, 296: 0x109, 291: 0xE3, 300: 0x105, 355: 0x55}
# (the randomizer's own chests, from a built ROM's rooms and chest table)
built = game.checks_for(BUILT[game.CHESTS:game.CHESTS + 3 * game.CHEST_COUNT])
ADDED = {(0x114, 0x10): (13, 50), (0x114, 0x20): (19, 50), (0x116, 0x10): (45, 50), (0x116, 0x20): (51, 50)}
for i, k in built.items():
    if i in PEOPLE:
        r = PEOPLE[i]
        x, y = next((x, y) for a, x, y in sprites[r] if a == SPRITE[r])
        at[i] = r, x / 8 + 1, y / 8 + 1
    elif k[0] == "room" and k[1:] in ADDED:
        at[i] = (k[1],) + ADDED[k[1:]]
    elif k[0] == "room":
        r, b = k[1], k[2]
        if b == 0x800:
            n = [(x, y) for a, x, y in sprites[r] if a != 0x8D]
            at[i] = r, sum(x for x, _ in n) / len(n) / 8 + 1.5, sum(y for _, y in n) / len(n) / 8 + 1.5
        elif b >= 0x200 and not (b == 0x200 and len(chests[r]) > 5):
            n = [(x, y) for a, x, y in sprites[r] if a in (0xEB, 0xE4, 0xBB, 0x3B)]
            x, y = n[1] if r == 0x11B and b != 0x200 else n[0]
            at[i] = r, x / 8 + 1, y / 8 + 1
        else:
            v = chests[r][{0x10: 0, 0x20: 1, 0x40: 2, 0x80: 3, 0x100: 4, 0x200: 5}[b]]
            big, q = v >> 15, (v & 0x1FFF) >> 1
            at[i] = r, q % 64 + (2 if big else 1), q // 64 + (1.5 if big else 1)


def outside(r):
    m = masks[r]
    return {(x, y) for y in range(64) for x in range(64) if m[y * 8 + (x >> 3)] >> (x & 7) & 1}


def box(cells):
    x0, y0 = min(x for x, _ in cells), min(y for _, y in cells)
    return [x0, y0, max(x for x, _ in cells) + 1 - x0, max(y for _, y in cells) + 1 - y0]


short = lambda i: name(i).split(" - ", 1)[-1]
half = lambda v: round(v * 2) / 2
places = {}


def dungeon(n, key, label=""):
    for l, q in FLOORS[key]:
        q = [(x, y, r) for x, y, r in q if len(outside(r)) < 4096]
        if not q:
            continue
        cells = {(x * 64 + a, y * 64 + b) for x, y, r in q for b in range(64) for a in range(64)
                 if not masks[r][b * 8 + (a >> 3)] >> (a & 7) & 1}
        its = [[half(x * 64 + at[i][1]), half(y * 64 + at[i][2]), short(i), [i]]
               for x, y, r in q for i in sorted(at) if at[i][0] == r]
        places.setdefault(n, []).append({"l": label + l, "r": q, "b": box(cells), "i": its})


for n, *_ in DUNGEONS:
    if n != "Sewers":
        dungeon(n, n)
dungeon("Hyrule Castle", "Sewers", "S ")
inside = {i: n for n, p in places.items() for f in p for t in f["i"] for i in t[3]}
spots = json.load(open(os.path.join(ROOT, "tools", "spots.json")))
for z in spots["z"]:
    here = [i for i in z[4] if i in at]
    n = next((inside[i] for i in z[4] if i in inside), None)
    if n and not z[3].startswith("Secret"):
        z.append(n)
        continue
    if not here:
        z.append(None)
        continue
    r = at[here[0]][0]
    parts = pieces(outside(r))
    cells = set()
    for i in here:
        p = int(at[i][1]), int(at[i][2])
        cells |= next(q for q in parts if p in q or (p[0], p[1] + 1) in q)
    n = z[3] if z[3] not in places else z[3] + " "
    places[n] = [{"l": "", "r": [(0, 0, r)], "b": box(cells), "c": [list(min(q)) for q in parts if q & cells],
                  "i": [[half(at[i][1]), half(at[i][2]), short(i), [i]] for i in here]}]
    z.append(n)
start = {n: next(i for i, f in enumerate(places[n]) if f["l"] == l) for n, l in START.items()}
have = {i for p in places.values() for f in p for t in f["i"] for i in t[3]}
print(len(places), "places,", sum(map(len, places.values())), "floors,", len(have), "checks inside, outdoors:",
      sum(1 for z in spots["z"] for i in z[4] if i not in have))
assert len(have) + sum(1 for z in spots["z"] for i in z[4] if i not in have) == 216
data = {"main": main, "start": start, "places": places, "z": spots["z"], "s": spots["s"],
        "masks": base64.b64encode(zlib.compress(b"".join(masks), 9)).decode()}
with open(OUT, "w", encoding="utf-8") as f:
    json.dump(data, f, separators=(",", ":"), ensure_ascii=False)
print(os.path.getsize(OUT), "bytes")
