"""The way from one world to another on the touch screen: a tunnel that opens from the middle, turns while the game
loads, and opens again on the map of where one comes out. Its pixels are worked out once; only its colours run."""
import math

from . import ui
from .ui import BLACK, GOLD, INK, METROID, W, ZELDA

ACROSS, DOWN = 160, 120                 # its pixels
OPENS, LEAST, MOST, ENDS = 0.55, 1.7, 9.0, 0.7      # seconds: covering all; at least until it ends; at most; ending
# what each looks like: (its shape, how fast it runs, the colours along a stripe: (where, 0 to 64, colour)), its name
KINDS = {
    "s": ("shaft", 46, ((0, "#12061F"), (18, "#3A1466"), (34, "#7A35C8"), (46, "#C98CFF"), (53, "#A5FFFF"),
                        (56, "#F2FFFF"), (59, "#5A2A9A")), "Zebes"),
    "z": ("spiral", 40, ((0, "#04160B"), (16, "#0E4A22"), (32, "#2F9A45"), (44, "#8CE05A"), (52, "#FFE48A"),
                         (57, "#FFFFFF"), (60, "#DB9A22")), "Hyrule"),
    "dark": ("spiral", -44, ((0, "#0B0512"), (16, "#33103F"), (32, "#7A1F5C"), (45, "#D8493A"), (54, "#FFB066"),
                             (58, "#5A1840")), "Dark World"),
    "light": ("spiral", 44, ((0, "#0A2A55"), (16, "#1F6BB0"), (32, "#58B8E8"), (46, "#C8F0FF"), (54, "#FFFFFF"),
                             (58, "#FFE48A")), "Light World"),
}
_STREAKS = [(i * 2.39996, i * 0.381966 % 1, 0.7 + i * 5 % 7 / 10) for i in range(26)]      # angle, start, speed
_shapes, _tables = {}, {}


def shape(name):
    """-> (for each pixel its shade, 0 to 3, times 64 and its place along a stripe; how far out it is, 0 to 250)"""
    if name not in _shapes:
        colour, out = bytearray(), bytearray()
        far = math.hypot(ACROSS / 2, DOWN / 2)
        for j in range(DOWN):
            for i in range(ACROSS):
                x, y = i - ACROSS / 2 + 0.5, j - DOWN / 2 + 0.5
                r, turn = math.hypot(x, y), math.atan2(y, x) / math.tau
                if name == "shaft":                     # eight walls, their plates set off from one another
                    a, b = abs(x), abs(y)
                    q = max(a, b, (a + b) * 0.7071)
                    along = -34 * math.log(q + 2) + (32 if int(turn * 16 + 16) % 2 else 0)
                else:                                   # three arms, as the warps' rings have on the maps
                    q, along = r, -30 * math.log(r + 2) + 192 * turn
                colour.append(min(3, int(q / 15)) << 6 | int(along) & 63)
                out.append(min(250, int(250 * q / far + (3 * math.sin(turn * math.tau * 6) if name != "shaft" else 0)
                                        + 3)))
        _shapes[name] = bytes(colour), bytes(out)
    return _shapes[name]


def ready():
    """works out what takes a moment"""
    for kind in KINDS:
        shape(KINDS[kind][0])
        _table(kind)


def _table(kind):
    """the colours of the 256 numbers: three tables, red, green and blue, for each of 64 steps"""
    if kind not in _tables:
        stops = [(at, [int(c[k:k + 2], 16) for k in (1, 3, 5)]) for at, c in KINDS[kind][2]]
        stripe = [next(c for at, c in reversed(stops) if at <= n) for n in range(64)]
        _tables[kind] = [[bytes(int(stripe[(n + step) % 64][k] * (0.25, 0.5, 0.78, 1)[shade]) for shade in range(4)
                                for n in range(64)) for k in range(3)] for step in range(64)]
    return _tables[kind]


def picture(kind, t, inner, outer):
    """the tunnel at the time t between two distances from the middle, with a bright rim at each -> pixels, blue green
    red alpha"""
    colour, out = shape(KINDS[kind][0])
    planes = [colour.translate(p) for p in _table(kind)[int(t * KINDS[kind][1]) % 64]]
    whole = inner <= 0 and outer >= 250
    data = bytearray(b"\xff") * (len(colour) * 4)
    if not whole:
        rim = int.from_bytes(out.translate(bytes(255 if inner <= n < inner + 9 and inner > 0 or
                                                 outer - 9 < n <= outer < 250 else 0 for n in range(256))), "little")
        planes = [(int.from_bytes(p, "little") | rim).to_bytes(len(colour), "little") for p in planes]
        data[3::4] = out.translate(bytes(255 if inner <= n <= outer else 0 for n in range(256)))
    data[2::4], data[1::4], data[0::4] = planes
    return bytes(data), whole


class Voyage:
    def __init__(self, kind, now):
        self.kind, self.began, self.ends = kind, now, None

    def arrive(self, now):
        """they are there: it may end"""
        if self.ends is None:
            self.ends = max(now, self.began + LEAST)

    def covers(self, now):
        """whether nothing else is to be seen"""
        return now - self.began >= OPENS and (self.ends is None or now < self.ends)

    def draw(self, c, now):
        """-> whether there is more to come"""
        t = now - self.began
        if self.ends is None and t > MOST:
            self.ends = now
        left = 0 if self.ends is None else max(0, now - self.ends)
        if left >= ENDS:
            return False
        inner = (left / ENDS) ** 1.6 * 262 if left else 0
        outer = min(1, t / OPENS) ** 1.5 * 262
        c.pixels(0, 0, W, ui.H, ACROSS, DOWN, *picture(self.kind, t, inner, outer))
        lo, hi = inner / 250 * 400, outer / 250 * 400
        for angle, start, speed in _STREAKS:            # sparks that fly past
            far = 30 + ((start + t * speed) % 1) ** 2 * 380
            size = 2 + far / 55
            x, y = W / 2 + math.cos(angle) * far, ui.H / 2 + math.sin(angle) * far
            if lo < far < hi and size < x < W - size and size < y < ui.H - size:
                c.rect(round(x - size / 2), round(y - size / 2), round(size), round(size), INK, 2 if size > 5 else 0)
        show = min(1, (t - 0.45) / 0.25) - left / 0.18
        if show > 0:
            self._name(c, t, min(1, show))
        return True

    def _name(self, c, t, show):
        c.th = METROID if self.kind == "s" else ZELDA
        half = round(58 * (1 - (1 - show) ** 3))
        y = ui.H // 2
        c.rect(0, y - half - 5, W, 2 * half + 10, BLACK)
        c.rect(0, y - half - 2, W, 2 * half + 4, GOLD if c.th is ZELDA else c.th.lit)
        c.rect(0, y - half, W, 2 * half, BLACK)
        if half < 50:
            return
        big = 4
        name = KINDS[self.kind][3]
        word = ui.Canvas()                              # (the menus' letters, twice their size)
        word.th = c.th
        word.menu(0, 0, name, c.th.tint)
        wide = (ui.menu_width(name.upper()) or 0) * 2
        x = (W - 22 * big - 24 - wide) // 2
        lift = round(3 * math.sin(t * 5))
        c.image("em." + (c.th.name or "z"), (0, 0, 22, 20), x, y - 10 * big + lift, 22 * big, 20 * big)
        for op in word.ops:
            if op[0] == "i":
                a, b, w, h = op[6:10]
                c.image(op[1], op[2:6], x + 22 * big + 24 + a * 2, y - 18 + b * 2, w * 2, h * 2)
