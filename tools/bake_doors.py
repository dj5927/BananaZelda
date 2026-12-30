#!/usr/bin/env python3
"""Makes smz3/data/doors.json: where the stairs, holes, warps and ways out of each room in A Link to the Past lead.
Positions only. After tools/bake_maps.py, whose places it goes by:
    python3 tools/bake_doors.py Z3_ROM"""
import json
import multiprocessing
import os
import struct
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from smz3 import mapmaker, where  # noqa: E402
from smz3.z3cpu import I, M, X  # noqa: E402

Z = open(sys.argv[1], "rb").read()
Z = Z[len(Z) % 1024:]
word = lambda a, i=0: struct.unpack_from("<H", Z, a + 2 * i)[0]
ROOMS = mapmaker.Rooms(Z)
HURT = {word(0x190C, i) for i in range(57)}         # falling costs a heart there and leads nowhere
STAIRS, HOLE, WARP, EXIT = range(0x30, 0x38), 0x20, 0x4B, 0x8E


def one(r):
    """-> the room's header, what each tile does"""
    c = ROOMS.load(r, mapmaker.PLACES["main"][r])
    header = bytes(c.w[0xC000:0xC005])
    for bank, routine in ((0, 0x0FFD2A), (0, 0x0FFD65), (1, 0x01B8BF)):     # (which tile does what; then each one's)
        c.p, c.db = M | X | I, bank
        c.call(routine)
    return header, bytes(c.w[0x12000:0x14000])


def clumps(acts, kind, near=1):
    """the places in a room where such tiles lie together -> [(x, y of the middle, how many)]"""
    left, out = {(i & 63, i >> 6 & 63) for i, v in enumerate(acts) if v == kind}, []
    while left:
        todo, part = [left.pop()], []
        while todo:
            p = todo.pop()
            part.append(p)
            close = {q for q in left if abs(q[0] - p[0]) <= near and abs(q[1] - p[1]) <= near}
            left -= close
            todo += close
        mx, my = (sum(p[k] for p in part) / len(part) for k in (0, 1))
        if kind == HOLE:            # (the middle of a ring of holes is no hole)
            mx, my = min(part, key=lambda p: abs(p[0] - mx) + abs(p[1] - my))
        out.append((mx + .5, my + .5, len(part)))
    return sorted(out)


def main():
    where._index()
    every = range(len(mapmaker.PLACES["main"]))
    with multiprocessing.get_context("fork").Pool(max(2, os.cpu_count() - 2)) as pool:
        rooms = dict(zip(every, pool.map(one, every, 4)))
    dungeon = lambda r: where._floors[r][0][0] if r in where._floors else None
    stairs = {r: [(v, x, y, h[1 + (v & 3)] | r & 256) for v in STAIRS for x, y, n in clumps(a, v)
                  if n == 2 and x % 1 == 0]              # (two side by side: others are steps within the room)
              for r, (h, a) in rooms.items()}
    outs = {}                       # room -> (where one stands on coming in, where that is on the world)
    for i in range(129):
        area, p, e = word(0xDB96F, i), word(0xDBA71, i), Z[0xDBB73 + i]
        if area < 0x80:
            x, y = (area & 7) * 32 + (p >> 1 & 63) + 1, (area >> 3 & 7) * 32 + (p >> 7) + 1
            outs.setdefault(word(0x14577, e), []).append(
                ((word(0x14DC7, e) & 511) / 8 + 1, (word(0x14CBD, e) & 511) / 8 + 1.5, area >> 6, x, y))
    out = {}
    for r, (h, a) in rooms.items():
        ways = []
        for v, x, y, to in stairs[r]:
            back = [s for s in stairs.get(to, ()) if s[3] == r]
            if back and dungeon(to) == dungeon(r):
                _, bx, by, _ = min(back, key=lambda s: abs(s[1] - x) + abs(s[2] - y))
                ways.append([x, y, "down" if v & 4 else "up", to, bx, by])
        to = h[0] | r & 256
        if to in rooms and dungeon(to) == dungeon(r) and to != r and to & 255:
            if r not in HURT:
                ways += [[x, y, "hole", to, x, y] for x, y, _ in clumps(a, HOLE, 8)]
            for x, y, _ in clumps(a, WARP, 8):
                ends = clumps(rooms[to][1], WARP) or [(x, y, 0)]
                ways.append([x, y, "warp", to] + list(min(ends, key=lambda s: abs(s[0] - x) + abs(s[1] - y))[:2]))
        for x, y, _ in clumps(a, EXIT):
            near = min(outs.get(r, ()), key=lambda o: abs(o[0] - x) + abs(o[1] - y), default=None)
            if near and abs(near[0] - x) < 8 and abs(near[1] - y) < 12:
                ways.append([x, y, "out"] + list(near[2:]))
            elif "-v" in sys.argv:
                print("no way out at", hex(r), x, y, near)
        if ways:
            out[r] = [[round(v, 1) if isinstance(v, float) else v for v in w] for w in ways]
    with open(os.path.join(ROOT, "smz3", "data", "doors.json"), "w") as f:
        json.dump(out, f, separators=(",", ":"))
    print(sum(map(len, out.values())), "ways in", len(out), "rooms")


if __name__ == "__main__":
    main()
