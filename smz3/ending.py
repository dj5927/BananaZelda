"""The end of the game: the numbers both games counted, and the room of the Triforce to show them in."""
import struct

from . import game
from .mapmaker import Rooms, _rgb, _tile, _unpack_fast
from .z3cpu import I, M, X, Cpu

CREDITS = 0x11              # what the save RAM says instead of a game while the shared credits run
FILE = "ending-1"           # the room's file; another number whenever it is drawn anew
WIDE, HIGH, TOP = 256, 192, 32      # the part of the screen that is kept, and where it starts
LINK, TRIFORCE = (120, 118, 16, 26), (114, 97, 28, 28)       # their places in it
_ZELDA, _METROID = 0x0420, 0x3A00   # the counters in the save RAM

# ---- the numbers ---------------------------------------------------------------
# name: (offset, kind) from the combo's credits.asm: 1 a byte, 2 a word, 4 a long one (frames), "h" and "l" the high and
# low half of a byte, "k" its low five bits
_Z = {"z.time": (0x43E, 4), "z.menus": (0x444, 4), "sword": (0x458, 4), "boots": (0x45C, 4), "flute": (0x460, 4),
      "mirror": (0x464, 4), "bonks": (0x420, 1), "quits": (0x42D, 1), "deaths": (0x449, 1), "fairies": (0x453, 1),
      "gtkey": (0x42A, "k"), "boss0": (0x452, "h"), "boss1": (0x425, "h"), "boss2": (0x425, "l"),
      "boss3": (0x426, "h"), "boss4": (0x426, "l")}
_S = {"s.time": (0, 4), "doors": (2, 2), "indoors": (3, 4), "aligning": (5, 2), "crateria": (7, 4), "brinstar": (9, 4),
      "norfair": (11, 4), "ship": (13, 4), "maridia": (15, 4), "tourian": (17, 4), "charged": (20, 2), "sbas": (21, 2),
      "missiles": (22, 2), "supers": (23, 2), "pbs": (24, 2), "bombs": (26, 2), "to_sm": (27, 2), "to_z3": (28, 2)}


def running(mem, flag):
    """whether the credits do; flag: where the save RAM says which game it is"""
    return mem.sram(flag, 1)[0] == CREDITS


def read(mem):
    """-> {name: number}, times in frames"""
    z, s, out = mem.sram(_ZELDA, 0x48), mem.sram(_METROID, 0x40), {}
    for name, (at, kind) in _Z.items():
        b = z[at - _ZELDA:]
        out[name] = struct.unpack_from("<I", b)[0] if kind == 4 else b[0] >> 4 if kind == "h" else \
            b[0] & 15 if kind == "l" else b[0] & 31 if kind == "k" else b[0]
    for name, (n, kind) in _S.items():
        out[name], = struct.unpack_from("<I" if kind == 4 else "<H", s, n * 2)
    return out


def clock(frames):
    s = int(frames) // 60
    return "%d:%02d:%02d" % (s // 3600, s // 60 % 60, s % 60)


def places(done):
    """-> what is found of each game's: (Zelda's, Metroid's)"""
    got = [0, 0], [0, 0]
    for i in game.LOCATIONS:
        got[i < 256][0] += i in done
        got[i < 256][1] += 1
    return ["%d/%d" % tuple(g) for g in got]


# ---- the room --------------------------------------------------------------------

_MODULE, _MUSIC = 0x029EE3, 0x008888


def _run(z3):
    """The game's own routine for Link's way into the room, up to where the Triforce comes: it lays out the tiles"""
    def quiet(c):
        c.pc = c.pull2() + 1 & 0xFFFF
        return True
    c = Cpu(z3)
    w = c.w
    w[0xF940:0xFE00] = b"\xff" * (0xFE00 - 0xF940)
    w[0x10], w[0x13] = 0x19, 15
    c.hooks[Rooms.UNPACK], c.hooks[_MUSIC] = _unpack_fast, quiet
    for _ in range(80):
        w[0x12], w[0x1A] = 0, w[0x1A] + 1 & 255
        c.p, c.db = M | X | I, 2
        c.call(_MODULE)
        if w[0xB0] >= 5:
            break
    if w[0xB0] != 5 or w[0x8A] != 0x88:
        raise ValueError("not the Triforce's room")
    return c


def make(z3):
    """-> {name: (w, h, RGBA)}: the room, the same in the dark for what is written on it, and the Triforce"""
    c = _run(z3)
    w, vram, tiles = c.w, c.vram, {}
    colors = [(v & 31, v >> 5 & 31, v >> 10 & 31) for v in struct.unpack_from("<256H", w, 0xC300)]
    blocks = struct.unpack_from("<4096H", w, 0x2000)

    def dot(x, y):
        """the colour there, None where it is clear"""
        i = (y >> 4) * 64 + (x >> 4)
        at = 0x78000 + blocks[i] * 8 + (y >> 3 & 1) * 4 + (x >> 3 & 1) * 2
        t = z3[at] | z3[at + 1] << 8
        if t not in tiles:
            rows, q = _tile(vram, 0x4000 + (t & 1023) * 32 & 0xFFFF), (t >> 10 & 7) * 16
            rows = rows[::-1] if t >> 15 else rows
            tiles[t] = [colors[q + v] if v else None for r in rows for v in (r[::-1] if t >> 14 & 1 else r)]
        return tiles[t][(y & 7) * 8 + (x & 7)]
    room, dark, none, mixed = bytearray(), bytearray(), (0, 0, 0), {}
    for y in range(TOP + 1, TOP + 1 + HIGH):            # (the first line of a screen is never seen)
        for x in range(WIDE):
            two = dot(x, y), dot(x + 256, y)            # the thin curtain beside it shines through
            if two not in mixed:
                a, b = (p or none for p in two)
                r, g, l = (min(31, p + q) for p, q in zip(a, b))
                px = _rgb(r | g << 5 | l << 10)
                mixed[two] = px + b"\xff", bytes(v * 4 // 25 for v in px) + b"\xff"
            p = mixed[two]
            room += p[0]
            dark += p[1]
    return {"room": (WIDE, HIGH, bytes(room)), "dark": (WIDE, HIGH, bytes(dark)), "triforce": _triforce()}


def _triforce():
    x0, y0, w, h = TRIFORCE
    out = bytearray(w * h * 4)
    for px, py, right in ((127, 98, 0), (121, 110, 0), (134, 110, 1)):      # the tips of the three
        for y in range(13):
            for x in range(px - (y + right) // 2, px + (y + 1 - right) // 2 + 1):
                at = ((py - y0 + y) * w + x - x0) * 4
                out[at:at + 4] = bytes((255, 214, 0, 255))
    return w, h, bytes(out)
