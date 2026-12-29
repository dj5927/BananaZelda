"""Link and Samus as they look in this game, chosen sprites and all, out of the ROM that was built: the player's mark
on the map, standing. make() -> their pictures, a row for each mail or suit."""
import struct

LINK, SAMUS = (18, 26), (40, 50)        # a cell of each picture; Samus's is made smaller, see SMALL
SMALLER = (28, 35)                      # a cell once it is
SMALL = 2 / 3
_HEAD, _BODY = (1, 0), (3, 1)           # Link from the front: (column, row) of 16x16 on his sheet
_END = ((1, 2), 9), ((2, 0), 1)         # and with the Triforce, from behind: these, and how far down
_MAILS, _SUITS = 0x1BD308, (0x9B9400, 0x9B9520, 0x9B9800)
WHITE, CLEAR = b"\xff\xff\xff\xff", bytes(4)


class _Rom:
    def __init__(self, f):
        self.f = f

    def sm(self, a, n):
        self.f.seek((a >> 16 & 0x7F) << 16 | a & 0xFFFF)
        return self.f.read(n)

    def z3(self, a, n):
        self.f.seek(0x400000 + ((a >> 16 & 0x7F) << 16 | a & 0xFFFF))
        return self.f.read(n)

    def word(self, a):
        return struct.unpack("<H", self.sm(a, 2))[0]


def _colors(b):
    five = lambda v: (v & 31) * 255 // 31
    return [None] + [bytes((five(v), five(v >> 5), five(v >> 10), 255)) for v in struct.unpack("<15H", b)]


def _tile(d, at):
    t = d[at:at + 32]
    return [[t[y] >> k & 1 | (t[y + 1] >> k & 1) << 1 | (t[y + 16] >> k & 1) << 2 | (t[y + 17] >> k & 1) << 3
             for k in range(7, -1, -1)] for y in range(0, 16, 2)]


def _link(rom, parts=((_BODY, 9), (_HEAD, 1))):
    """him as {(x, y): colour's number}, in a cell with one pixel to spare all round"""
    sheet = rom.z3(0x108000, 0x7000)

    out = {}
    for (col, row), y0 in parts:
        for ty in (0, 1):
            for tx in (0, 1):
                for y, line in enumerate(_tile(sheet, ((row * 2 + ty) * 16 + col * 2 + tx) * 32)):
                    for x, v in enumerate(line):
                        if v:
                            out[1 + tx * 8 + x, y0 + ty * 8 + y] = v
    return out


def _pose(rom, pose, frame):
    """one picture of Samus, the way the game puts it together -> {(x, y): colour's number}, about her middle"""
    vram = {}
    e = rom.sm(0x920000 | rom.word(0x92D94E + 2 * pose) + 4 * frame, 4)
    for table, group, n, base in ((0x92D91E, e[0], e[1], 0), (0x92D938, e[2], e[3], 8)):
        if group == 0xFF:
            continue
        d = rom.sm(0x920000 | rom.word(table + 2 * group) + 7 * n, 7)
        one, two = struct.unpack_from("<2H", d, 3)
        data = rom.sm(d[0] | d[1] << 8 | d[2] << 16, one + two)
        for i in range(one // 32):
            vram[base + i] = data, i * 32
        for i in range(two // 32):
            vram[16 + base + i] = data, one + i * 32
    out = {}
    for table in (0x929263, 0x92945D):
        at = rom.word(0x92808D + 2 * (rom.word(table + 2 * pose) + frame))
        if not at:
            continue
        n = rom.word(0x920000 | at)
        d = rom.sm(0x920000 | at + 2, n * 5)
        for k in reversed(range(n)):
            x, y, a = struct.unpack_from("<HbH", d, k * 5)
            size, x, flip, over = 1 + (x >> 15), (x & 511) - (x & 256) * 2, a >> 14 & 1, a >> 15
            for ty in range(size):
                for tx in range(size):
                    t = (a & 511) + (size - 1 - ty if over else ty) * 16 + (size - 1 - tx if flip else tx)
                    if t in vram:
                        for j, line in enumerate(_tile(*vram[t])):
                            for i, v in enumerate(line):
                                if v:
                                    out[x + tx * 8 + (7 - i if flip else i), y + ty * 8 + (7 - j if over else j)] = v
    return out


def _smaller(px, k):
    """{(x, y): RGBA} at another size, each new pixel the mean of what it covers"""
    out, n = {}, 3
    xs, ys = [p[0] for p in px], [p[1] for p in px]
    for y in range(int(min(ys) * k) - 1, int(max(ys) * k) + 2):
        for x in range(int(min(xs) * k) - 1, int(max(xs) * k) + 2):
            got = [px.get((int((x + (i + .5) / n) // k), int((y + (j + .5) / n) // k)))
                   for j in range(n) for i in range(n)]
            got = [c for c in got if c]
            if len(got) * 2 > n * n:
                out[x, y] = bytes(sum(c[q] for c in got) // len(got) for q in range(3)) + b"\xff"
    return out


def _sheet(rows, w, h, line=True):
    """pictures {(x, y): RGBA}, each with a white line around it, so that it stands out on any map"""
    out = []
    for px in rows:
        lines = [[CLEAR] * w for _ in range(h)]
        edge = {(x + i, y + j) for x, y in px for i, j in ((0, 1), (1, 0), (0, -1), (-1, 0))}
        for spots in (dict.fromkeys(edge if line else (), WHITE), px):
            for (x, y), c in spots.items():
                if 0 <= x < w and 0 <= y < h:
                    lines[y][x] = c
        out += [b"".join(line) for line in lines]
    return w, h * len(rows), b"".join(out)


def make(path):
    """-> {name: (w, h, RGBA)}: me.z, me.s and, smaller, me.s-, and me.end for the last scene; nothing if the ROM isn't as expected"""
    try:
        return _make(path)
    except (ValueError, IndexError, struct.error):
        return {}


def _make(path):
    with open(path, "rb") as f:
        rom = _Rom(f)
        link, end = _link(rom), _link(rom, _END)
        mails = [_colors(rom.z3(_MAILS + 30 * i, 30)) for i in range(3)]
        samus = [_pose(rom, 0, 0)] + [_pose(rom, 0x9B, 0)] * 2      # (in the first suit, and with the wider shoulders)
        suits = [_colors(rom.sm(a + 2, 30)) for a in _SUITS]
    if not link or not all(samus):
        raise ValueError("no pictures of the players")
    end = [{(x - 1, y): ink[v] for (x, y), v in end.items()} for ink in mails]
    link = [{p: ink[v] for p, v in link.items()} for ink in mails]
    samus = [{p: ink[v] for p, v in s.items()} for s, ink in zip(samus, suits)]
    w, h = SAMUS
    move = lambda px, x, y: {(a + x, b + y): c for (a, b), c in px.items()}
    a, b = SMALLER
    return {"me.end": _sheet(end, 16, 26, False), "me.z": _sheet(link, *LINK),
            "me.s": _sheet([move(p, w // 2, 18) for p in samus], w, h),
            "me.s-": _sheet([move(_smaller(p, SMALL), a // 2, 13) for p in samus], a, b)}
