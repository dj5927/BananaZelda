"""The drawing list and the widgets. Screens draw on a 640x480 canvas; a backend turns the list
into pixels (SDL on the device, a web page on a computer)."""
import functools
import json
import math
import os
import struct
import zlib

W, H = 640, 480
BG, PANEL, RAISED, LINE = "#0B1116", "#141C23", "#1F2A33", "#2E3C47"
INK, DIM, FAINT = "#EAF0F3", "#9DB0BC", "#5F7482"
GOLD, GREEN, ORANGE, RED, BLACK = "#F0C545", "#5FBF7F", "#F08A45", "#EC6A5A", "#0B1116"
HERE = os.path.dirname(os.path.abspath(__file__))


class Theme:
    """A game's colours. Pairs run from the top of a box to its bottom."""
    def __init__(self, name, tint, back, panel, raised, edge, line, lit, dim, faint):
        self.name, self.tint, self.back = name, tint, back      # tint: of the menu letters; back: the picture behind
        self.panel, self.raised, self.edge, self.line, self.lit = panel, raised, edge, line, lit
        self.back_low = panel[1]        # an empty place in a panel
        self.plain = {PANEL: panel[1], RAISED: raised[0], LINE: line, DIM: dim, FAINT: faint}


ZELDA = Theme("z", "z", "bg.z", ("#17482A", "#0E2E1B"), ("#2F7A45", "#1C5230"), "#74C765", "#2F6B40", "#B6F26A",
              "#A9D1B2", "#6B9A78")
DARK = Theme("z", "v", "bg.d", ("#0A2E34", "#05181C"), ("#14626A", "#0B3A40"), "#2CC0BC", "#1A4C52", "#5CF4E0",
             "#9CCCCA", "#5C8A8C")       # Zelda's in the Dark World
METROID = Theme("s", "s", "bg.s", ("#38215F", "#22123F"), ("#6640A6", "#43277A"), "#A878F0", "#56378A", "#E0A2FF",
                "#C6B2E6", "#8D76B4")
BOTH = Theme("", "g", "bg.both", ("#22263A", "#141724"), ("#3A4060", "#262B42"), "#C9A045", "#4A5070", "#F0C545",
             "#B4BCD0", "#7A829C")
CHAT = Theme("", "g", "bg.both", ("#2560AC", "#153C74"), ("#3A7ACB", "#1F5296"), "#8CD0FF", "#3E74B8", "#BFE6FF",
             "#CFE3F8", "#9DBBDD")      # what players say, among what they found
FONTS = {0: os.path.join(HERE, "fonts", "Inter-Medium.ttf"), 1: os.path.join(HERE, "fonts", "Inter-Bold.ttf")}
LINE_H = 1.21


class Metrics:
    """Advance widths out of a TrueType file, so every backend lays text out the same."""
    def __init__(self, path):
        with open(path, "rb") as f:
            d = f.read()
        n, = struct.unpack_from(">H", d, 4)
        t = {d[12 + i * 16:16 + i * 16]: struct.unpack_from(">II", d, 20 + i * 16) for i in range(n)}
        self.em, = struct.unpack_from(">H", d, t[b"head"][0] + 18)
        nh, = struct.unpack_from(">H", d, t[b"hhea"][0] + 34)
        at = t[b"hmtx"][0]
        self.adv = [struct.unpack_from(">H", d, at + i * 4)[0] for i in range(nh)]
        cm = t[b"cmap"][0]
        self.map = {}
        for i in range(struct.unpack_from(">H", d, cm + 2)[0]):
            sub = cm + struct.unpack_from(">I", d, cm + 8 + i * 8)[0]
            if struct.unpack_from(">H", d, sub)[0] == 12:
                for g in range(struct.unpack_from(">I", d, sub + 12)[0]):
                    a, b, s = struct.unpack_from(">III", d, sub + 16 + g * 12)
                    for c in range(a, min(b, a + 0x10000) + 1):
                        self.map[c] = s + c - a
            elif struct.unpack_from(">H", d, sub)[0] == 4:
                k = struct.unpack_from(">H", d, sub + 6)[0] // 2
                ends, starts = sub + 14, sub + 16 + k * 2
                for g in range(k):
                    e, = struct.unpack_from(">H", d, ends + g * 2)
                    s, = struct.unpack_from(">H", d, starts + g * 2)
                    delta, = struct.unpack_from(">H", d, starts + k * 2 + g * 2)
                    ro_at = starts + k * 4 + g * 2
                    ro, = struct.unpack_from(">H", d, ro_at)
                    for c in range(s, min(e, 0xFFFE) + 1):
                        gid = c + delta if not ro else struct.unpack_from(">H", d, ro_at + ro + (c - s) * 2)[0]
                        if ro and gid:
                            gid += delta
                        self.map.setdefault(c, gid & 0xFFFF)

    def width(self, text, size):
        a, m = self.adv, self.map
        return sum(a[min(m.get(ord(c), 0), len(a) - 1)] for c in text) * size / self.em


_metrics = {}


@functools.lru_cache(8192)
def width(text, size, bold=0):
    if bold not in _metrics:
        _metrics[bold] = Metrics(FONTS[bold])
    return _metrics[bold].width(text, size)


def fit(text, size, bold, room):
    if width(text, size, bold) <= room:
        return text
    lo, hi = 0, len(text)
    while lo < hi:
        mid = (lo + hi + 1) // 2
        if width(text[:mid].rstrip() + "…", size, bold) <= room:
            lo = mid
        else:
            hi = mid - 1
    return text[:lo].rstrip() + "…"


def wrap(text, size, bold, room):
    out = []
    for para in text.split("\n"):
        line = ""
        for word in para.split(" "):
            while width(word, size, bold) > room:       # a word wider than the column (a link)
                k = len(word)
                while k > 1 and width(word[:k], size, bold) > room:
                    k -= 1
                if line:
                    out.append(line)
                    line = ""
                out.append(word[:k])
                word = word[k:]
            t = line + " " + word if line else word
            if width(t, size, bold) <= room:
                line = t
            else:
                out.append(line)
                line = word
        out.append(line)
    return out


def moved(ops, dx, dy):
    """the same, somewhere else"""
    out = []
    for op in ops:
        n = 6 if op[0] == "i" else 1
        out.append(op if op[0] == "u" else op[:n] + (op[n] + dx, op[n + 1] + dy) + op[n + 2:])
    return out


def flat(ops):
    """without sheets: what is on them lies there itself"""
    out = []
    for op in ops:
        out += moved(op[7], op[1] - op[5], op[2] - op[6]) if op[0] == "s" else [op]
    return out


class Canvas:
    """ops: ("r", x, y, w, h, colour, notch), ("t", x, y, text, size, bold, colour), ("c", x, y, w, h) clip,
    ("u",) unclip, ("g", x, y, w, h, top colour, bottom colour, notch),
    ("i", image, sx, sy, sw, sh, x, y, w, h, 1 to smooth it; 2: also between two pixels, where it drifts),
    ("v", x, y, w, h, across, down, pixels, whether they hide all) pixels made for this moment: blue green red alpha,
    ("z", x, y, w, h, k, dx, dy, ground, pins) a sheet's map in a window while it is brought closer: a place at a, b on
    the sheet is at a * k + dx, b * k + dy; the ground grows, the pins, (a, b, ops) each, only move
    ("s", x, y, w, h, x0, y0, ops) a sheet: ops for a box at x0, y0, drawn once and laid down at x, y
    hits: what a touch or the d-pad can reach"""
    def __init__(self, focus=None, pressed=None):
        self.ops, self.hits, self.areas, self.pans = [], [], [], []
        self.focus, self.pressed = focus, pressed
        self.tops = []              # what moves on top of it all: (clip, theme, fn(canvas), whether it goes by shift)
        self.shift = 0, 0           # how far the sheet has slid
        self.short = False          # whether that is further than it reaches
        self.grown = None           # while its map is brought closer: (how much, dx, dy), from where a place was on it
        self.pins = None            # what keeps its size then: [(x, y, its ops)]; the first op is the ground
        self.clip_box = None
        self.th = BOTH

    def rect(self, x, y, w, h, color, notch=0):
        """color: the plain grays turn into the theme's; a pair of colours runs from the top to the bottom"""
        if w > 0 and h > 0:
            if isinstance(color, tuple):
                self.ops.append(("g", x, y, w, h) + color + (notch,))
            else:
                self.ops.append(("r", x, y, w, h, self.th.plain.get(color, color), notch))

    def plate(self, x, y, w, h, fill=None, edge=None):
        """a button's or a row's box: rounded and lined for Hyrule, cut and bracketed for Zebes"""
        th = self.th
        fill, edge = fill or th.raised, edge or th.line
        n = min(6 if th is not METROID else 9, h / 4)
        self.rect(x, y, w, h, edge, n)
        self.rect(x + 2, y + 2, w - 4, h - 4, fill, max(0, n - 1))
        if edge == th.line and h > 30:
            if th is METROID:
                self.rect(x + n, y, 16, 2, th.edge)
                self.rect(x + w - n - 16, y + h - 2, 16, 2, th.edge)
            else:
                self.rect(x + n, y + 2, w - 2 * n, 1, th.edge)

    def frame(self, x, y, w, h, title="", right="", emblem=False, fill=None, edge=None):
        """a window of the game's menu, with its name in the frame; what is in it starts 26 below with a title"""
        th = self.th
        n = 6 if th is not METROID else 12
        self.rect(x, y, w, h, BLACK, n)
        self.rect(x + 1, y + 1, w - 2, h - 2, edge or th.edge, n)
        self.rect(x + 3, y + 3, w - 6, h - 6, BLACK, n - 1)
        self.rect(x + 4, y + 4, w - 8, h - 8, fill or th.panel, n - 1)
        if th is METROID:
            for a, b in ((x + 1, y + h // 2 - 9), (x + w - 5, y + h // 2 - 9)):
                self.rect(a, b, 4, 18, th.lit)
        elif h > 60:
            for a in (x + 6, x + w - 11):
                for b in (y + 6, y + h - 11):
                    self.rect(a, b, 5, 5, GOLD, 2)
        if title:
            self.rect(x + 14, y + 25, w - 28, 1, th.line)
            at = x + 16
            if emblem:
                self.image("em." + (th.name or "z"), (0, 0, 22, 20), at, y + 4, 22, 20)
                at += 28
            self.menu(at, y + 6, title, th.tint)
            if right:
                self.mid(x + w - 18, y + 4, 21, right, 14, DIM, 1, "r")

    def menu(self, x, y, s, tint="g", align="l", room=None):
        """a line in the menu's own letters, 18 high; ordinary ones where it lacks some or they don't fit"""
        s = str(s).upper()
        w = menu_width(s)
        if w is None or room is not None and w > room:
            self.text(x, y - 1, s if w else s.title(), 16, {"k": BLACK, "d": FAINT, "r": RED}.get(tint, INK), 1, align,
                      room)
            return
        x = round(x - (w / 2 if align == "c" else w if align == "r" else 0))
        row = _L["tints"].index(tint) * 18
        for ch in s:
            if ch == " ":
                x += 10
                continue
            at, cw = _L["at"][ch]
            self.image("letters", (at, row, cw + 2, 18), x, y, cw + 2, 18)
            x += cw

    def text(self, x, y, s, size=17, color=INK, bold=0, align="l", room=None):
        """y: the top of the line; align l, c, r about x"""
        s = "".join(c if c >= " " else " " for c in str(s))
        if room is not None:
            s = fit(s, size, bold, room)
        if not s:
            return
        if align != "l":
            w = width(s, size, bold)
            x -= w / 2 if align == "c" else w
        self.ops.append(("t", round(x, 1), round(y, 1), s, size, bold, self.th.plain.get(color, color)))

    def mid(self, x, y, h, s, size=17, color=INK, bold=0, align="l", room=None):
        """a line centred on the height h"""
        self.text(x, y + (h - size * LINE_H) / 2, s, size, color, bold, align, room)

    def para(self, x, y, room, s, size=17, color=DIM, bold=0, align="l", gap=1.35):
        for line in wrap(s, size, bold, room):
            self.text(x, y, line, size, color, bold, align)
            y += size * gap
        return y

    def image(self, name, src, x, y, w, h, smooth=False):
        self.ops.append(("i", name) + tuple(src) + (x, y, w, h, int(smooth)))

    def pixels(self, x, y, w, h, across, down, data, whole=False):
        self.ops.append(("v", x, y, w, h, across, down, data, whole))

    def glyph(self, name, x, y, w, h, color=INK):
        """one of the icons, in the middle of the box"""
        s = glyph(name, color)
        self.image("glyphs", s, x + (w - s[2]) // 2, y + (h - s[3]) // 2, s[2], s[3])

    def tool(self, key, x, y, w, h, icon, fn=None, hold=None, on=False, off=False, lit=False):
        """a button with an icon; lit: looks pressed, for a hotkey"""
        fill, ink = (self.th.lit, BLACK) if on else (PANEL, FAINT) if off else (None, INK)
        if (self.pressed == key or lit) and not off:
            fill, ink = INK, BLACK
        self.plate(x, y, w, h, fill, fill if ink == BLACK else None)
        self.glyph(icon, x, y, w, h, ink)
        if not off:
            self.hit(key, x, y, w, h, fn, hold)
            self.ring(key, x, y, w, h)

    def pan(self, x, y, w, h, start, pinch=None):
        """start() as a finger goes down here -> move(dx, dy), as it is dragged; pinch(x, y, far) as there are two, by
        what is between them -> move(x, y, far)"""
        self.pans.append(((x, y, w, h), start, pinch))

    def clip(self, x, y, w, h):
        self.clip_box = (x, y, w, h)
        self.ops.append(("c", x, y, w, h))

    def on_top(self, fn):
        """fn(canvas) draws something that moves, over everything else and in the clip that holds now; it is asked
        again for each step, while the rest stays"""
        self.tops.append((self.clip_box, self.th, fn, False))

    def sheet(self, x, y, w, h, more, draw):
        """a picture that slides behind a window. draw(canvas) makes it once, larger by more on each side; from then on
        only self.shift changes, and what is touched or drawn on top of it goes along. more: or the box itself"""
        c = Canvas(None, self.pressed)
        c.th, window = self.th, (x, y, w, h)
        c.clip_box = box = more if isinstance(more, tuple) else (x - more, y - more, w + 2 * more, h + 2 * more)
        draw(c)
        ops = tuple(c.ops)
        pins = tuple(c.pins or ())
        self.tops.append((window, self.th, lambda o: o.ops.append(
            ("z",) + window + self.grown + (ops[:1], pins) if self.grown else
            ("s", box[0] + self.shift[0], box[1] + self.shift[1]) + box[2:] + box[:2] + (ops,)), False))
        self.tops += [(window, th, fn, True) for _, th, fn, _ in c.tops]
        self.hits += [dict(h, clip=window, slides=True) for h in c.hits]

    def box(self, hit):
        """where a hit is now"""
        x, y, w, h = hit["box"]
        return (x + self.shift[0], y + self.shift[1], w, h) if hit.get("slides") else (x, y, w, h)

    def over(self):
        """-> the ops of all that, as it is now"""
        c = Canvas()
        for clip, c.th, fn, slides in self.tops:
            if clip:
                c.clip(*clip)
            if slides:
                part = Canvas()
                part.th = c.th
                fn(part)
                c.ops += self._spread(part.ops) if self.grown else moved(part.ops, *self.shift)
            else:
                fn(c)
            if clip:
                c.unclip()
        return c.ops

    def _spread(self, ops):
        """what moves on a map that is brought closer: each picture keeps its size, and so do boxes, as one"""
        k, dx, dy = self.grown
        out, boxes = [], [op for op in ops if op[0] == "r"]
        for op in ops:
            if op[0] == "i":
                x, y, w, h = op[6:10]
                x, y = x + w / 2, y + h / 2
                out += moved([op], round(x * k + dx - x), round(y * k + dy - y))
        if boxes:
            x = (min(o[1] for o in boxes) + max(o[1] + o[3] for o in boxes)) / 2
            y = (min(o[2] for o in boxes) + max(o[2] + o[4] for o in boxes)) / 2
            out += moved(boxes, round(x * k + dx - x), round(y * k + dy - y))
        return out

    def pin(self, x, y, start):
        """the ops since start are one mark at that place"""
        if self.pins is not None and len(self.ops) > start:
            self.pins.append((x, y, tuple(self.ops[start:])))

    def unclip(self):
        self.clip_box = None
        self.ops.append(("u",))

    def hit(self, key, x, y, w, h, fn, hold=None, near=False):
        """fn() on release; hold(down) instead, for a button that acts while it is held. near: one of many that
        may lie over each other, the closest is meant"""
        self.hits.append({"key": key, "box": (x, y, w, h), "fn": fn, "hold": hold, "clip": self.clip_box,
                          "near": near})

    def ring(self, key, x, y, w, h):
        if self.focus == key:
            for a in ((x, y, w, 3), (x, y + h - 3, w, 3), (x, y, 3, h), (x + w - 3, y, 3, h)):
                self.rect(*a, GOLD)

    def button(self, key, x, y, w, h, label, fn=None, hold=None, kind="plain", sub="", on=False, off=False, size=17,
               menu=False, emblem=None):
        """menu: in the menu's letters; emblem: a picture at its left, a dark one while it is off; kind: plain, main (the one
        thing to do here, in gold), second (in the game's own color), danger; on: a switch that is on; off: can't be used now"""
        fill, ink = {"plain": (None, INK), "main": (("#FFE48A", "#DB9A22"), BLACK), "second": ((self.th.lit, self.th.edge), BLACK), "danger": (None, RED)}[kind]
        edge, main = None, kind in ("main", "second") and not off and not on and self.pressed != key
        if on:
            fill, ink, edge = self.th.lit, BLACK, self.th.lit
        if off:
            fill, ink, edge = PANEL, FAINT, None
        if self.pressed == key and not off:
            fill, ink, edge = INK, BLACK, INK
        self.plate(x, y, w, h, fill, edge)
        if main:                            # metal: a white line and a dark one around it, thicker once the pad is on it
            n = 5 if self.focus == key else 2
            for i, color in ((0, INK), (n, "#3B1D00" if kind == "main" else self.th.back_low), (n + 3, fill)):
                self.rect(x + i, y + i, w - 2 * i, h - 2 * i, color, max(1, 6 - i))
        mid, room = x + w / 2, w - 12
        if emblem:
            pic = ("t.em", (22 * (emblem == "em.z"), 0, 22, 20)) if off else (emblem, (0, 0, 22, 20))
            self.image(*pic, x + 14, y + (h - 40) // 2, 44, 40)
            mid, room = mid + 26, room - 56
        tall = 18 if menu else size * LINE_H
        top = y + (h - tall - (14 * LINE_H + 3 if sub else 0)) / 2
        if menu:
            self.menu(mid, round(top), label, {BLACK: "k", FAINT: "d", RED: "r"}.get(ink, self.th.tint), "c", room)
        else:
            self.text(mid, top, label, size, ink, 1, "c", room)
        if sub:
            self.text(mid, top + tall + 3, sub, 14, ink if ink == BLACK or off else DIM, 0, "c", room)
        if not off:
            self.hit(key, x, y, w, h, fn, hold)
            if not main:
                self.ring(key, x, y, w, h)

    def row(self, key, x, y, w, h, title, value="", fn=None, sub="", color=None, mark=None, off=False,
            wait="", done=None):
        """a line of a list: a title, what it is set to, a smaller second line, a colour mark at its left; wait: words
        on a plate with an hourglass at its right; done: (percent or None, whether each is beaten, Super Metroid first):
        above the value, and both games' emblems, each dark until then"""
        fill, ink, dim = PANEL, INK, DIM
        if self.pressed == key:
            fill, ink, dim = INK, BLACK, BLACK
        self.plate(x, y, w, h - 4, self.th.panel if fill == PANEL else fill, None if fill == PANEL else fill)
        if mark:
            self.rect(x + 2, y + 6, 5, h - 16, mark)
        left, right = x + 16, x + w - 14
        vw = min(width(value, 16, 0), w * 0.55) if value else 0
        if wait:
            w_ = round(width(wait, 13, 1)) + 34
            self.rect(right - w_ + 6, y + (h - 4) / 2 - 12, w_, 24, GOLD, 5)
            self.glyph("wait", right - w_ + 10, y + (h - 4) // 2 - 12, 18, 24, BLACK)
            self.mid(right - w_ + 31, y + (h - 4) / 2 - 12, 24, wait, 13, BLACK, 1)
            right -= w_ + 4
        if done:
            for k in (1, 0):                    # the Triforce at the far right, the Metroid beside it
                right -= 33
                pic = ("em." + "sz"[k], (0, 0, 22, 20)) if done[1][k] else ("t.em", (22 * k, 0, 22, 20))
                self.image(*pic, right + 4, y + (h - 34) // 2, 33, 30)
                right -= 4
            right -= 4
            vw = min(vw, w * 0.45)
        over = done and done[0] is not None
        if over:
            top, much = y + (h - 4 - 17 * LINE_H - 15 * LINE_H) / 2, "%d%%" % done[0]
            self.text(right, top, much, 17, ink, 1, "r")
            self.text(right, top + 17 * LINE_H, value, 15, dim, 0, "r", w * 0.45)
            vw, value = max(width(much, 17, 1), min(width(value, 15, 0), w * 0.45)), ""
        room = right - left - (vw + 14 if value or over else 0)
        if sub:
            top = y + (h - 4 - 17 * LINE_H - 15 * LINE_H) / 2
            self.text(left, top, title, 17, FAINT if off else ink, 1, "l", room)
            self.text(left, top + 17 * LINE_H, sub, 15, dim, 0, "l", room)
        else:
            self.mid(left, y, h - 4, title, 17, FAINT if off else ink, 0, "l", room)
        if value:
            self.mid(right, y, h - 4, value, 16, color if color and fill == PANEL else dim, 0, "r", w * 0.55)
        if fn and not off:
            self.hit(key, x, y, w, h - 4, fn)
            self.ring(key, x, y, w, h - 4)

    def chip(self, key, x, y, w, h, label, on, size=16, bar=True):
        """one of a few to choose from; bar: a line under the one that is on"""
        down = self.pressed == key
        self.plate(x, y, w, h, INK if down else self.th.raised if on else self.th.panel, INK if down else
                   self.th.edge if on else None)
        if on and bar and not down:
            self.rect(x + 8, y + h - 5, w - 16, 3, self.th.lit)
        self.mid(x + w / 2, y, h, label, size, BLACK if down else INK if on else DIM, int(on), "c", w - 12)

    def segments(self, key, x, y, w, h, names, current, pick):
        each = (w + 6) / len(names)
        for i, n in enumerate(names):
            k, on = "%s:%d" % (key, i), i == current
            bx = x + i * each
            self.chip(k, bx, y, each - 6, h, n, on)
            self.hit(k, bx, y, each - 6, h, lambda i=i: pick(i))
            self.ring(k, bx, y, each - 6, h)


# ---- the menu's letters and pictures ----------------------------------------

with open(os.path.join(HERE, "data", "letters.json"), encoding="utf-8") as _f:
    _L = json.load(_f)


def menu_width(s):
    """None: it can't be written with them"""
    if any(ch != " " and ch not in _L["at"] for ch in s):
        return None
    return sum(10 if ch == " " else _L["at"][ch][1] for ch in s)


def big(c, x, y, s, tint="g", k=2):
    """a word in the menu's own letters at k times their size, 18 high, about x"""
    s = s.upper()
    x, row = round(x - k * menu_width(s) / 2), _L["tints"].index(tint) * 18
    for ch in s:
        if ch == " ":
            x += k * 10
            continue
        at, cw = _L["at"][ch]
        c.image("letters", (at, row, cw + 2, 18), x, y, k * (cw + 2), k * 18)
        x += k * cw


def battery(c, x, y, percent, charging):
    """84 by 36"""
    color = GREEN if charging or percent > 20 else ORANGE if percent > 10 else RED
    c.plate(x, y, 84, 36, c.th.panel)
    c.rect(x + 8, y + 11, 24, 14, DIM, 3)
    c.rect(x + 32, y + 15, 2, 6, DIM)
    c.rect(x + 10, y + 13, 20, 10, BLACK, 1)
    c.rect(x + 10, y + 13, 20 if charging else max(2, round(percent / 5)), 10, color, 1)
    if charging:
        c.glyph("bolt", x + 8, y + 10, 24, 16, BLACK)
    c.mid(x + 78, y, 36, "%d%%" % percent, 13, INK if color == GREEN else color, 1, "r")


def level(c, what, percent):
    """a change of the volume or the brightness, in the middle of the top bar, on every page"""
    x, y, w, h = W // 2 - 140, 6, 280, 40
    c.rect(x - 2, y - 2, w + 4, h + 4, BLACK, 8)
    c.rect(x, y, w, h, GOLD, 7)
    c.rect(x + 2, y + 2, w - 4, h - 4, PANEL, 6)
    if what == "brightness":
        c.glyph("sun", x + 8, y, 36, h, INK)
    else:                                   # a speaker, and a wave for each third
        c.rect(x + 14, y + 16, 6, 8, INK)
        for i in range(5):
            c.rect(x + 20 + i, y + 15 - i, 1, 10 + 2 * i, INK)
        for i in range(3):
            c.rect(x + 29 + i * 5, y + 16 - i * 3, 2, 8 + i * 6, INK if percent > i * 33 else LINE)
    c.rect(x + 52, y + 15, 160, 10, BLACK, 3)
    if percent:
        c.rect(x + 52, y + 15, max(6, round(1.6 * percent)), 10, GOLD, 3)
    c.mid(x + w - 12, y, h, "%d%%" % percent if percent or what == "brightness" else "Muted", 16, INK, 1, "r")


# ---- icons -----------------------------------------------------------------

with open(os.path.join(HERE, "data", "glyphs.json"), encoding="utf-8") as _f:
    _G = json.load(_f)
PHASES, RINGS = _G["phases"], _G["rings"]
BLUE = "#4DB0F5"
GHOST, SHADE = "#FFFFFFD8", "#000000A8"         # to see through
_TINTS = [INK, BLACK, FAINT, BLUE, GHOST, SHADE]


def glyph(name, color=INK):
    """where it is on the sheet, in this colour"""
    x, y, w, h = _G["icons"][name]
    return x, y + _G["tint"] * (_TINTS.index(color) if y < _G["tint"] else len(_TINTS) - 1), w, h


def soft(w, h, shapes):
    """shapes: (x, y, w, h, how round) -> RGBA of them all as one, to see through as the sun is on the map: GHOST with a
    shade of SHADE around it, and edges as soft as a glyph's"""
    def cover(x, y):
        best = 0.0
        for a, b, k, m, r in shapes:
            dx, dy = max(abs(x + .5 - a - k / 2) - k / 2 + r, 0), max(abs(y + .5 - b - m / 2) - m / 2 + r, 0)
            best = max(best, min(1, max(0, .5 - (math.hypot(dx, dy) - r) / 1.6)))
        return best
    has = [[cover(x, y) for x in range(-2, w + 2)] for y in range(-2, h + 2)]
    ghost, shade, out = int(GHOST[7:], 16) / 255, int(SHADE[7:], 16) / 255, bytearray()
    for y in range(2, h + 2):
        for x in range(2, w + 2):
            left = 1.0
            for dx, dy in ((-2, 0), (2, 0), (0, -2), (0, 2)):
                left *= 1 - shade * has[y + dy][x + dx]
            g = has[y][x] * ghost
            a = g + (1 - g) * (1 - left)
            out += bytes([round(255 * g / a) if a else 0] * 3 + [round(255 * a)])
    return bytes(out)


def glyph_sheet():
    with open(os.path.join(HERE, "data", "glyphs.png"), "rb") as f:
        w, h, px = read_png(f.read())
    n = w * _G["tint"]
    out = b""
    for c in _TINTS:
        row = bytearray(px[:n * 4])
        for k in range(3):
            row[k::4] = bytes([int(c[1 + 2 * k:3 + 2 * k], 16)]) * n
        if len(c) > 7:
            row[3::4] = row[3::4].translate(bytes(v * int(c[7:], 16) // 255 for v in range(256)))
        out += row
    out += px[n * 4:]
    return w, len(out) // w // 4, bytes(out)


# ---- PNG, for samus.link's sprite sheets -----------------------------------

def write_png(w, h, px):
    """px: as a panel has it, blue green red and a fourth byte -> the file"""
    rgb = bytearray(w * h * 3)
    for k in range(3):
        rgb[k::3] = px[2 - k::4]
    chunk = lambda k, d: struct.pack(">I", len(d)) + k + d + struct.pack(">I", zlib.crc32(k + d))
    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0)) + chunk(b"IDAT", zlib.compress(
        b"".join(b"\0" + rgb[y * w * 3:(y + 1) * w * 3] for y in range(h)), 6)) + chunk(b"IEND", b"")


def read_png(data):
    """8-bit RGBA or RGB, not interlaced -> (width, height, RGBA bytes)"""
    if data[:8] != b"\x89PNG\r\n\x1a\n":
        raise ValueError("not a PNG")
    at, body, size = 8, b"", None
    while at + 8 <= len(data):
        n, kind = struct.unpack_from(">I4s", data, at)
        part = data[at + 8:at + 8 + n]
        if kind == b"IHDR":
            w, h, depth, color, _, _, lace = struct.unpack(">IIBBBBB", part)
            if depth != 8 or color not in (2, 6) or lace or w * h > 4000000:
                raise ValueError("a kind of PNG not read here")
            size = w, h, 4 if color == 6 else 3
        elif kind == b"IDAT":
            body += part
        at += 12 + n
    w, h, bpp = size
    raw, stride = zlib.decompress(body), w * bpp
    prev, out = bytearray(stride), bytearray()
    for y in range(h):
        f = raw[y * (stride + 1)]
        line = bytearray(raw[y * (stride + 1) + 1:(y + 1) * (stride + 1)])
        if f == 1:
            for i in range(bpp, stride):
                line[i] = line[i] + line[i - bpp] & 255
        elif f == 2:
            for i in range(stride):
                line[i] = line[i] + prev[i] & 255
        elif f == 3:
            for i in range(stride):
                line[i] = line[i] + ((line[i - bpp] if i >= bpp else 0) + prev[i] >> 1) & 255
        elif f == 4:
            for i in range(stride):
                a, b, c = (line[i - bpp], prev[i], prev[i - bpp]) if i >= bpp else (0, prev[i], 0)
                p = a + b - c
                pa, pb, pc = abs(p - a), abs(p - b), abs(p - c)
                line[i] = line[i] + (a if pa <= pb and pa <= pc else b if pb <= pc else c) & 255
        if bpp == 3:
            wide = bytearray(b"\xff" * (w * 4))
            for k in range(3):
                wide[k::4] = line[k::3]
            out += wide
        else:
            out += line
        prev = line
    return w, h, bytes(out)
