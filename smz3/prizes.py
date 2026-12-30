"""What the bosses give, as both games' own maps mark it: pendants, crystals with their numbers, and the tokens of the
four of Zebes. The pictures are read out of the built game, which the randomizer has put its own into."""
import struct

from . import logic
from .mapmaker import _rgb

SIZE, BEAT = 18, 16 / 60.0988       # a picture with its dark edge; how long each shows: 16 frames, as in the game
SHEET, COLORS = 0x119100, 0x1BD218  # the map's own tiles; the colours of what moves
LOADER = 0x00E4A2                   # from here the game jumps to where it finds the tokens' tiles
NUMBERS = {2: 1, 0x10: 2, 0x40: 3, 0x20: 4, 4: 5, 1: 6, 8: 7}       # a crystal's bit -> its number
BOSSES = "kraid", "phantoon", "draygon", "ridley"
ZEBES = dict(zip(("Kraid", "WreckedShip", "MaridiaInner", "NorfairLowerEast"), BOSSES))     # where each of them is
PLACES = {logic.REGIONS[r][0]: r for r in logic.BOSSES if r not in ZEBES}                   # a dungeon's name -> its region
_CODES = {r: logic.KEYS.get(r) for r in PLACES.values()}
_PENDANTS = {4: ("Green pendant", 0), 1: ("Red pendant", 1), 2: ("Blue pendant", 2)}
CELLS = 16                          # pendants 0-2, blue and red crystal, numbers 5-11, tokens 12-15


def pictures(f):
    """out of a built ROM -> (w, h, RGBA): the cells side by side"""
    def at(addr, n):
        f.seek(logic._at(addr))
        return f.read(n)
    colors = at(COLORS, 120)
    inks = lambda n: [None] + [tuple(_rgb(c)) for c in struct.unpack_from("<7H", colors, (n - 1) * 30 + 16)]
    own, more = at(SHEET, 0x300), _tokens(at)

    def tile(d, t):
        d = d[t * 24:t * 24 + 24]
        return [[d[2 * y] >> k & 1 | (d[2 * y + 1] >> k & 1) << 1 | (d[16 + y] >> k & 1) << 2 for k in range(7, -1, -1)]
                for y in range(8)]

    def four(d, t, n):
        ink = inks(n)
        return [[ink[v] for v in a + b] for u in (t, t + 16) for a, b in zip(tile(d, u), tile(d, u + 1))]

    def number(t):                  # (twice its size: it is as large as the crystal then)
        ink = inks(1)
        return [[ink[v] for v in row for _ in (0, 1)] for row in tile(own, t - 0x60) for _ in (0, 1)]
    cells = [four(own, 2, 4), four(own, 0, 1), four(own, 0, 2), four(own, 4, 2), four(own, 4, 1)] + \
        [number(t) for t in (0x7F, 0x79, 0x6C, 0x6D, 0x6E, 0x6F, 0x7C)] + \
        [four(more, k * 2, n) for k, n in enumerate((4, 2, 2, 1))]
    rows = [bytearray() for _ in range(SIZE)]
    for px in cells:
        there = lambda x, y: 0 <= x < 16 and 0 <= y < 16 and px[y][x]
        for y in range(SIZE):
            for x in range(SIZE):
                p = there(x - 1, y - 1)
                edge = any(there(x - 1 + a, y - 1 + b) for a in (-1, 0, 1) for b in (-1, 0, 1))
                rows[y] += bytes(p) + b"\xff" if p else b"\x0b\x11\x16\xff" if edge else b"\0\0\0\0"
    return SIZE * CELLS, SIZE, b"".join(rows)


def _tokens(at):
    """the tokens' tiles: behind the jump the game loads their bank, and the high and the low byte of where they are, out
    of tables whose second entry is theirs"""
    code = at(LOADER, 4)
    if code[0] != 0x5C:
        raise ValueError("no tokens")
    code = at(int.from_bytes(code[1:], "little"), 64)
    tables, i = [], code.find(b"\x29\x0f\xaa")
    while i >= 0 and len(tables) < 3:
        i = code.find(b"\xbf", i + 1)
        if i >= 0:
            tables.append(int.from_bytes(code[i + 1:i + 4], "little"))
            i += 3
    if len(tables) < 3:
        raise ValueError("no tokens")
    bank, high, low = (at(t + 1, 1)[0] for t in tables)
    return at(bank << 16 | high << 8 | low, 0x300)


def waiting(rules, have, region):
    """-> (its words, the cells that take turns, None where nothing shows) of what the boss there still has; None once
    the player has it, or while a seed with keysanity has not given them that map"""
    prize = rules and rules.marks.get(region)
    if not prize or have is None:
        return None
    kind, bit = prize
    if rules.keysanity:
        if region in ZEBES:
            if ZEBES[region] not in have.get("markers", ()):
                return None
        elif _CODES[region] not in have.get("maps", ()):
            return None
    if kind == 0x40 and bit in NUMBERS:
        if have.get("crystal_bits", 0) & bit:
            return None
        red = bit in (1, 4)
        return "%s crystal, number %d" % ("Red" if red else "Blue", NUMBERS[bit]), (3 + red, 4 + NUMBERS[bit])
    if kind == 0 and bit in _PENDANTS:
        name, cell = _PENDANTS[bit]
        return None if have.get("pendant_bits", 0) & bit else (name, (cell, None))
    if kind == 0x80 and bit in (1, 2, 4, 8):
        n = bit.bit_length() - 1
        return None if have.get(BOSSES[n]) else (BOSSES[n].title() + "'s token", (12 + n, None))
    return None
