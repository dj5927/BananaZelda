"""The two item screens, after each game's own menu. The pictures are made of the player's two games by the map
maker (make), once: every page twice, with nothing in it and with everything. draw() puts one over the other."""
import struct

from . import game, icons, mapmaker
from .z3cpu import I, M, X, Cpu

W, H = 320, 184             # of a page, shown twice as big
BLACK, WHITE, GRAY = (0, 0, 0), (255, 255, 255), (130, 130, 136)

# ---- where everything is: name -> (x, y, w, h) on its page -------------------

# as the game's item menu has them: name -> its place there, where the game keeps it, and what for each level
ITEMS = {"bow": (0, 0x340, 1, 4), "boomerang": (1, 0x341, 1, 2), "hookshot": (2, 0x342, 1), "mushroom": (4, 0x344, 1),
         "powder": (4, 0x344, 2), "firerod": (5, 0x345, 1), "icerod": (6, 0x346, 1), "bombos": (7, 0x347, 1),
         "ether": (8, 0x348, 1), "quake": (9, 0x349, 1), "lamp": (10, 0x34A, 1), "hammer": (11, 0x34B, 1),
         "shovel": (12, 0x34C, 1), "flute": (12, 0x34C, 2), "net": (13, 0x34D, 1), "book": (14, 0x34E, 1),
         "bottle": (15, 0x35C, 3), "somaria": (16, 0x350, 1), "byrna": (17, 0x351, 1), "cape": (18, 0x352, 1),
         "mirror": (19, 0x353, 2)}
DO = {"boots": (4, 0x355, 1), "glove": (8, 0x354, 1, 2), "flippers": (12, 0x356, 1), "pearl": (16, 0x357, 1)}
DO_NAMES = ("RUN", "LIFT", "SWIM", "PEARL")
WORN = {"sword": (22, 0x359, 1, 2, 3, 4), "shield": (25, 0x35A, 1, 2, 3), "mail": (28, 0x35B, 1, 2)}
LEVELS = [(k, n) for d in (ITEMS, DO, WORN) for k, v in d.items() if len(v) > 3 for n in range(1, len(v) - 1)]
# by the bits the game keeps them in
PENDANTS = (("Pendant of Wisdom", 223, 53), ("Pendant of Power", 209, 75), ("Pendant of Courage", 237, 75))
CRYSTALS = ((6, 272, 56), (1, 288, 56), (5, 264, 69), (7, 280, 69), (2, 296, 69), (4, 272, 82), (3, 288, 82))

Z3 = {k: (14 + i % 7 * 26, 16 + i // 7 * 28, 16, 16) for i, k in enumerate(ITEMS)}
Z3.update({k: (15 + i * 46, 128, 32, 32) for i, k in enumerate(DO)})
Z3.update({k: (214 + i * 38, 122, 16, 16) for i, k in enumerate(WORN)})
Z3.update({k: (214 + i * 38, 150, 16, 16) for i, k in enumerate(("hearts", "pieces"))})
Z3["magic"] = 290, 152, 16, 16          # (its picture sits higher in its 16 than the hearts do)
Z3.update({"pendant%d" % i: (x, y, 16, 16) for i, (_, x, y) in enumerate(PENDANTS)})
Z3.update({"crystal%d" % i: (x, y, 16, 8) for i, (_, x, y) in enumerate(CRYSTALS)})

SUPPLY = ("etank", "reserve", "missile", "super", "pb")
# Super Metroid's boxes: x, y, w, h in tiles, its name (or where on the game's screen that is), the width of its rows,
# and in each row an item and its label (or where that is)
BOXES = (
    (2, 43, 19, 6, (5, 9, 4), 0, ()),
    (224, 39, 11, 4, (24, 8, 3), 72, (("varia", (21, 9)), ("gravity", (21, 10)))),
    (224, 71, 11, 8, (24, 12, 3), 72, (("morph", (21, 13)), ("bombs", (21, 14)), ("spring", (21, 15)),
                                      ("screw", (21, 16)), ("grapple", "GRAPPLE"), ("xray", "X-RAY"))),
    (224, 135, 11, 5, (24, 18, 3), 72, (("hijump", (21, 19)), ("space", (21, 20)), ("speed", (21, 21)))),
    (88, 95, 7, 7, (5, 15, 3), 40, (("charge", (4, 16)), ("ice", (4, 17)), ("wave", (4, 18)), ("spazer", (4, 19)),
                                    ("plasma", (4, 20)))),
    (2, 95, 10, 6, "BOSSES", 64, tuple((k, n.upper()) for k, n in game.BOSSES)))
SM = {k: (14 + i * 28, 56, 16, 16) for i, k in enumerate(SUPPLY)}
SM.update({k: (x + 8, y + 8 + i * 8, w, 8) for x, y, _, _, _, w, rows in BOXES for i, (k, _) in enumerate(rows)})

# ---- letters -----------------------------------------------------------------

BIG = dict(zip("ABCDEFGHIJKLMNOPQRSTUVWXYZ'-0123456789", (
    "0E11111F111111 1E11111E11111E 0E11101010110E 1E11111111111E 1F10101E10101F 1F10101E101010 0E11101711110E "
    "1111111F111111 0E04040404040E 0702020202120C 11121418141211 1010101010101F 111B1515111111 11191513111111 "
    "0E11111111110E 1E11111E101010 0E11111115120D 1E11111E141211 0F10100E01011E 1F040404040404 1111111111110E "
    "11111111110A04 1111111515150A 11110A040A1111 1111110A040404 1F01020408101F 04040800000000 0000001F000000 "
    "0E11131519110E 040C040404040E 0E11010204081F 1F02040201110E 02060A121F0202 1F101E0101110E 0608101E11110E "
    "1F010204080808 0E11110E11110E 0E11110F01020C").split()))
SMALL = dict(zip("ABCDEGHIKLNOPRSTXY-", (
    "0E111F1111 1E111E111E 0F1010100F 1E1111111E 1F101E101F 0F1013110F 11111F1111 0E0404040E 11121C1211 101010101F "
    "1119151311 0E1111110E 1E111E1010 1E111E1211 0F100E011E 1F04040404 110A040A11 110A040404 00000E0000").split()))


# ---- making the pictures -------------------------------------------------------

class Picture:
    def __init__(self, w, h):
        self.w, self.h, self.px = w, h, bytearray(w * h * 4)

    def dot(self, x, y, c):
        if 0 <= x < self.w and 0 <= y < self.h:
            i = (y * self.w + x) * 4
            self.px[i:i + 4] = bytes(c) + b"\xff"

    def rect(self, x, y, w, h, c):
        for b in range(y, y + h):
            for a in range(x, x + w):
                self.dot(a, b, c)

    def text(self, x, y, s, c, font=BIG):
        for i, ch in enumerate(s):
            for r, bits in enumerate(bytes.fromhex(font.get(ch, ""))):
                for k in range(5):
                    if bits >> 4 - k & 1:
                        self.dot(x + i * 6 + k, y + r, c)

    def icon(self, sheet, name, x, y, look=None):
        w, _, px = sheet
        a, b, _, _ = icons.source(name, True)
        for i in range(256):
            at = ((b + i // 16) * w + a + i % 16) * 4
            if px[at + 3]:
                c = tuple(px[at:at + 3])
                self.dot(x + i % 16, y + i // 16, (look(c) or BLACK) if look else c)


class Tiles:
    """A game's tiles, and how its tile maps colour them"""
    def __init__(self, data, planes, colors):
        self.data, self.planes, self.colors, self.kept = data, planes, colors, {}

    def pixels(self, cell):
        """64 colours, None where one sees through"""
        if cell not in self.kept:
            n, at = self.planes, (cell & 1023) * self.planes * 8
            d, out = self.data[at:at + n * 8], []
            if len(d) == n * 8:
                for y in range(8):
                    r = (7 - y if cell >> 15 else y) * 2
                    for x in range(8):
                        bit = x if cell >> 14 & 1 else 7 - x
                        v = sum((d[r + p % 2 + p // 2 * 16] >> bit & 1) << p for p in range(n))
                        out.append(self.colors[((cell >> 10 & 7) << n) + v] if v else None)
            self.kept[cell] = out
        return self.kept[cell]

    def put(self, to, x, y, cells, across, look=None):
        for i, cell in enumerate(cells):
            for k, c in enumerate(self.pixels(cell)):
                if c and look:
                    c = look(c)
                if c:
                    to.dot(x + i % across * 8 + k % 8, y + i // across * 8 + k // 8, c)


def _dim(c):
    v = c[0] * 0.3 + c[1] * 0.59 + c[2] * 0.11
    return None if v < 8 else (int(26 + v * 0.22), int(28 + v * 0.23), int(30 + v * 0.25))


def _part(screen, x, y, w, h):
    return [screen[(y + b) * 32 + x + a] for b in range(h) for a in range(w)]


def _colors(d, at, n):
    return [mapmaker._rgb(c) for c in struct.unpack_from("<%dH" % n, d, at)]


class Zelda:
    MENU, COLORS = 0x0DDDAB, 0xDD660            # the game's routine that lays its menu out; the colours of it
    SHEETS = 0x4FC0, 0x509F, 0x517E             # where its packed tiles are: bank, high, low

    def __init__(self, z3, sheet):
        self.z3, self.sheet = z3, sheet
        tiles = b""
        for n in (0x71, 0x72, 0xDC):
            bank, high, low = (z3[t + n] for t in self.SHEETS)
            tiles += bytes(mapmaker._lz(z3, (bank & 127) << 15 | (high & 127) << 8 | low))[:2048]
        self.tiles = Tiles(tiles, 2, _colors(z3, self.COLORS, 64))
        self.empty = self.menu({})

    def menu(self, have):
        """the game's menu for these things: 32x32 tiles"""
        c = Cpu(self.z3)
        for at, v in have.items():
            c.w[0xF000 + at] = v
        c.db, c.p, c.w[0x202] = 0x0D, M | X | I, 1
        struct.pack_into("<1024H", c.w, 0x1000, *[0x207F] * 1024)
        c.call(self.MENU, long=False)
        return struct.unpack_from("<1024H", c.w, 0x1000)

    def art(self, k, level):
        """the four tiles of a thing"""
        if k in ITEMS:
            place, at, *levels = ITEMS[k]
            x, y = 4 + place % 5 * 3, 7 + place // 5 * 3
        else:
            x, at, *levels = (DO if k in DO else WORN)[k]
            y = 27 if k in DO else 23
        return _part(self.menu({at: levels[level - 1], **({0x34F: 1} if k == "bottle" else {})}), x, y, 2, 2)

    def box(self, p, x, y, w, h, color, name=0):
        """name: tiles of the top edge left out for it"""
        k, put = 0x2000 | color << 10, lambda a, b, cell: self.tiles.put(p, x + a * 8, y + b * 8, [k | cell], 1)
        p.rect(x + 4, y + 4, w * 8 - 8, h * 8 - 8, BLACK)
        for a in range(1, w - 1):
            if not 2 <= a < 2 + name:
                put(a, 0, 0xF9)
            put(a, h - 1, 0x80F9)
        for b in range(1, h - 1):
            put(0, b, 0xFC)
            put(w - 1, b, 0x40FC)
        for a, b, flip in ((0, 0, 0), (w - 1, 0, 0x4000), (0, h - 1, 0x8000), (w - 1, h - 1, 0xC000)):
            put(a, b, 0xFB | flip)

    def page(self, full):
        p, look = Picture(W, H), None if full else _dim
        put = self.tiles.put
        self.box(p, 0, 0, 25, 13, 7, 2)
        put(p, 16, 0, _part(self.empty, 3, 5, 2, 1), 2)
        self.box(p, 0, 104, 25, 10, 1, 2)
        put(p, 16, 104, _part(self.empty, 3, 21, 2, 1), 2)
        self.box(p, 200, 0, 15, 4, 7)
        self.box(p, 200, 32, 15, 9, 2)
        p.text(208, 42, "PENDANTS", WHITE, SMALL)
        p.text(265, 42, "CRYSTALS", WHITE, SMALL)
        self.box(p, 200, 104, 15, 10, 2)
        put(p, 208, 111, _part(self.empty, 22, 22, 5, 1), 5)
        for x in range(208, 312, 5):
            p.rect(x, 144, 3, 1, WHITE)
        for k in list(ITEMS) + list(DO) + list(WORN):
            x, y, w, _ = Z3[k]
            if not full or (k, 1) not in LEVELS:        # (those with levels are put there by draw())
                put(p, x + w // 2 - 8, y, self.art(k, 1), 2, look)
        for k, name in zip(DO, DO_NAMES):
            p.text(Z3[k][0] + 16 - len(name) * 3, 152, name, WHITE if full else (92, 92, 96))
        for k in ("hearts", "pieces", "magic"):
            p.icon(self.sheet, k, *Z3[k][:2], look)
        won = self.menu({0x374: 7})
        for i, at in enumerate(((25, 14), (23, 17), (27, 17))):
            put(p, *Z3["pendant%d" % i][:2], _part(won, *at, 2, 2), 2, look)
        for i in range(7):
            put(p, *Z3["crystal%d" % i][:2], (0x2D44, 0x2D45), 2, look)
        return p

    def levels(self):
        """all levels side by side, and the letters: white with a black edge, and gray"""
        p = Picture(max(len(LEVELS) * 16, len(BIG) * 7), 34)
        for i, (k, n) in enumerate(LEVELS):
            self.tiles.put(p, i * 16, 0, self.art(k, n), 2)
        for i, ch in enumerate(BIG):
            for n in range(9):
                p.text(i * 7 + n % 3, 16 + n // 3, ch, BLACK)
            p.text(i * 7 + 1, 17, ch, WHITE)
            p.text(i * 7 + 1, 26, ch, GRAY)
        return p


class Metroid:
    TILES, SCREEN, COLORS = 0x1B0000, 0x1B6800, 0x1B7000       # of the game's status screen
    ON, ON_INK, OFF, OFF_INK = (255, 181, 0), (24, 12, 0), (34, 28, 44), (126, 114, 146)
    # its corners, and its top, bottom, left and right
    EDGES = ((20, 8), (30, 8), (20, 11), (30, 11), (21, 8), (24, 11), (20, 9), (30, 9))

    def __init__(self, sm, sheet):
        self.sheet = sheet
        self.tiles = Tiles(sm[self.TILES:self.TILES + 0x6000], 4, _colors(sm, self.COLORS, 256))
        self.screen = struct.unpack_from("<1024H", sm, self.SCREEN)

    def cell(self, p, x, y, at, look=None):
        self.tiles.put(p, x, y, [self.screen[at[1] * 32 + at[0]]], 1, look)

    def box(self, p, x, y, w, h, name):
        tl, tr, bl, br, top, bottom, left, right = self.EDGES
        p.rect(x + 4, y + 4, w * 8 - 8, h * 8 - 8, BLACK)
        for b in range(h):
            for a in range(w):
                side = (tl if a == 0 else tr if a == w - 1 else top) if b == 0 else \
                    (bl if a == 0 else br if a == w - 1 else bottom) if b == h - 1 else \
                    left if a == 0 else right if a == w - 1 else None
                if side:
                    self.cell(p, x + a * 8, y + b * 8, side)
        size = len(name) * 6 + 4 if isinstance(name, str) else name[2] * 8
        at = x + (w * 8 - size) // 2
        p.rect(at - 2, y, size + 4, 8, BLACK)
        if isinstance(name, str):
            p.text(at + 2, y, name, WHITE)
        else:
            for i in range(name[2]):
                self.cell(p, at + i * 8, y, (name[0] + i, name[1]))

    def row(self, p, x, y, w, label, full):
        p.rect(x, y, w, 8, self.ON if full else self.OFF)
        ink = self.ON_INK if full else self.OFF_INK
        own = isinstance(label, str)
        for i in range(1 if own else w // 8):
            at = (label[0] + i, label[1]) if i else (21, 13)        # (the dot: that one is red)
            px = [c or BLACK for c in self.tiles.pixels(self.screen[at[1] * 32 + at[0]])]
            if i < 2:                   # what the dot is on, then the letters
                back = max(set(px), key=px.count)
            for k, c in enumerate(px):
                if c != back:
                    v = int(c[0] * 0.3 + c[1] * 0.59 + c[2] * 0.11) // 4
                    p.dot(x + i * 8 + k % 8, y + k // 8, ink if i else c if full else (40 + v, 34 + v, 52 + v))
        if own:
            p.text(x + 9, y + 2, label, ink, SMALL)

    def page(self, full):
        p = Picture(W, H)
        for y in range(6, 25):                          # Samus, and the lines from her to the boxes
            for x in range(10, 20):
                if x > 11 or y > 14:
                    self.cell(p, x * 8 + 64, y * 8 - 25, (x, y))
        for x in range(9, 23):
            self.cell(p, x * 8 + 64, 15, (x, 5), lambda c: c if any(c) else None)
        for x, y, w, h, name, _, rows in BOXES:
            self.box(p, x, y, w, h, name)
            for k, label in rows:
                self.row(p, *SM[k][:3], label, full)
        for k in SUPPLY:
            p.icon(self.sheet, k, *SM[k][:2], None if full else _dim)
        return p


def make(z3, sm):
    """-> {name: (w, h, RGBA)}, a page's empty picture above its full one"""
    sheet = icons.sheet(sm)
    z, s = Zelda(z3, sheet), Metroid(sm, sheet)
    if z.menu({0x342: 1}) == z.empty:
        raise ValueError("not the menu")
    bits = z.levels()
    return {"z": (W, H * 2, bytes(z.page(False).px + z.page(True).px)),
            "s": (W, H * 2, bytes(s.page(False).px + s.page(True).px)), "bits": (bits.w, bits.h, bytes(bits.px))}


def gray(page):
    """Super Metroid's pictures as make() has them -> the full one without its colours, for what is switched off there"""
    w, h, px = page
    px = px[w * h * 2:]
    out = bytearray(px)
    v = bytes((r * 19 + g * 37 + b * 7) // 100 for r, g, b in zip(px[::4], px[1::4], px[2::4]))
    for k in range(3):
        out[k::4] = v
    return w, h // 2, bytes(out)


# ---- showing them ----------------------------------------------------------------

_TILES = {t[0]: t for t in game.TRACKER}
_LETTERS = {ch: i for i, ch in enumerate(BIG)}


def owned(have):
    """as read_items() has it, with the pendants and crystals one by one"""
    out = dict(have)
    for name, n in (("pendant", 3), ("crystal", 7)):
        out.update({name + str(i): have.get(name + "_bits", 0) >> i & 1 for i in range(n)})
    return out


def name(k, v):
    if k[:-1] in ("pendant", "crystal"):
        i = int(k[-1])
        s = PENDANTS[i][0] if k[0] == "p" else "Crystal %d" % CRYSTALS[i][0]
        return s if v else s + ": Not found"
    boss = dict(game.BOSSES).get(k)
    return boss + (" is beaten" if v else ": Not beaten") if boss else game.tile_name(_TILES[k], v)


def wrap(s, n=17):
    """a name on one line or two, for the box in the corner"""
    first, _, rest = s.partition(": ")
    if rest and not rest.isdigit():
        return [first, rest]
    s = first + (" " + rest if rest else "")
    cut = s.rfind(" ", 0, n + 1) if len(s) > n else -1
    return [s] if cut < 0 else [s[:cut], s[cut + 1:]]


def draw(c, top, metroid, have, tell, told):
    """top: of the page on the screen; tell(key, text): a thing was tapped; told: the last one, (key, text)"""
    page, spots, have = "menu.s" if metroid else "menu.z", SM if metroid else Z3, owned(have)

    def put(image, src, x, y):
        c.image(image, src, x * 2, top + y * 2, src[2] * 2, src[3] * 2)

    def word(x, y, s, gray=False):
        for i, ch in enumerate(s.upper()):
            if ch in _LETTERS:
                put("menu.bits", (_LETTERS[ch] * 7, 25 if gray else 16, 7, 9), x + i * 6 - 1, y - 1)

    off = have.get("off", ()) if metroid else ()
    put(page, (0, 0, W, H), 0, 0)
    for k, (x, y, w, h) in spots.items():
        v = have.get(k, 0)
        if v:
            put(*(("menu.off", (x, y, w, h)) if k in off else (page, (x, H + y, w, h))), x, y)
            if (k, 1) in LEVELS:
                n = min(v, max(n for q, n in LEVELS if q == k))
                put("menu.bits", (LEVELS.index((k, n)) * 16, 0, 16, 16), x + w // 2 - 8, y)
            if k in _TILES and _TILES[k][3] is None:
                n = str(v)
                word(x + 8 - len(n) * 3 if metroid else x + 20 - len(n) * 5, y + (18 if metroid else 10), n)
        box = (x * 2 - 6, top + y * 2 - 6, w * 2 + 12, h * 2 + 12) if w == 16 else (x * 2, top + y * 2, w * 2, h * 2)
        if metroid and w == 16:
            box = box[:3] + (h * 2 + 28,)
        key = "i:" + k
        c.hit(key, *box, lambda k=k, v=v: tell(k, name(k, v) + (": Turned off" if k in off else "")), near=True)
        c.ring(key, *box)
        if told[1] and told[0] == k and not metroid:
            a, b, r, d = box
            for q in (a, a + r - 10):
                for s in (b, b + d - 2):
                    c.rect(q, s, 10, 2, "#21C629")
            for q in (a, a + r - 2):
                for s in (b, b + d - 10):
                    c.rect(q, s, 2, 10, "#21C629")
    if not metroid:
        lines = wrap(told[1]) if told[1] else ["Tap an item"]
        for i, s in enumerate(lines):
            word(260 - len(s) * 3, 12 if len(lines) == 1 else 7 + i * 11, s, not told[1] or s in ("Not found", "Not beaten"))
