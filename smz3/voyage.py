"""The way from one world to another on the touch screen: a tunnel that opens from the middle, turns while the game
loads, and opens again on the map of where one comes out; for Metroid's elevators a shaft that runs past, and covers
the page from the side one goes to. Its pixels are worked out once; only its colours run."""
import math
import os
import zlib

from . import ui
from .ui import BLACK, DARK, GOLD, INK, METROID, W, ZELDA
from .zebes import RIDES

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
    "play": ("spiral", 40, ((0, "#081640"), (14, "#1D4BB8"), (26, "#2FB4FF"), (33, "#F2FFFF"), (37, "#FFD95A"),
                            (44, "#EE4B2E"), (54, "#8A1220"), (60, "#2A0710")), "Play"),     # (launch.py's)
    "win": ("spiral", 26, ((0, "#1A0B3C"), (14, "#4A1E8C"), (26, "#8A3FD0"), (35, "#DB9A22"), (43, "#FFD95A"),
                           (50, "#FFF6CF"), (55, "#F0A52A"), (60, "#5A2A12")), "The end"),        # (finale.py's)
}
# where an elevator goes: the wall's own colour, that of its lamps
AREAS = {"Crateria": ("#4A5A78", "#BFE4FF"), "Green Brinstar": ("#2C6E3A", "#B8FF7A"),
         "Blue Brinstar": ("#2A4C9C", "#8FD0FF"), "Red Brinstar": ("#8C2C48", "#FF9AB0"),
         "Brinstar": ("#8C2C48", "#FF9AB0"), "Norfair": ("#9A4A1C", "#FFD060"), "Lower Norfair": ("#8A2414", "#FF9A3C"),
         "Maridia": ("#1C6A7C", "#8CF4E8"), "Tourian": ("#5C5E48", "#FFF08C"),
         "Wrecked Ship": ("#5A6472", "#D8F0A0")}
# into an area by a state or a new start: "area:" and its number
STARTS = {"area:%d" % n: (None, "down", name) for n, name in enumerate((
    "Crateria", "Brinstar", "Norfair", "Wrecked Ship", "Maridia", "Tourian"))}
PASSES = {**RIDES, **STARTS}
_mix = lambda c, k: "#" + "".join("%02X" % min(255, int(int(c[i:i + 2], 16) * k)) for i in (1, 3, 5))
for _kind, (_to, _way, _name) in PASSES.items():        # a wall's plate, from its lit edge to its seam, and the lamp
    _wall, _lamp = AREAS[_name]
    KINDS[_kind] = _way, 52 if _way in ("down", "right") else -52, (
        (0, _mix(_wall, 1.5)), (3, _wall), (18, _mix(_wall, 0.82)), (27, _mix(_wall, 0.3)), (30, _mix(_wall, 1.3)),
        (33, _wall), (44, _mix(_wall, 0.75)), (50, _lamp), (56, _mix(_wall, 0.75)), (61, _mix(_wall, 0.3))), _name
RIDE = 15.0                             # at most, by elevator: the one up from Blue Brinstar takes ten
_STREAKS = [(i * 2.39996, i * 0.381966 % 1, 0.7 + i * 5 % 7 / 10) for i in range(26)]      # angle, start, speed
_shapes, _tables = {}, {}
PACK = os.path.join(ui.HERE, "data", "tunnel.pack")     # every shape, worked out by tools/bake_tunnel.py
SHAPES = "down", "left", "right", "shaft", "spiral", "up"


def shape(name):
    """-> (for each pixel its shade, 0 to 3, times 64 and its place along a stripe; how far out it is, 0 to 250)"""
    if name not in _shapes:
        colour, out = bytearray(), bytearray()
        far = math.hypot(ACROSS / 2, DOWN / 2)
        for j in range(DOWN):
            for i in range(ACROSS):
                x, y = i - ACROSS / 2 + 0.5, j - DOWN / 2 + 0.5
                if name in ("up", "down", "left", "right"):     # near walls at the sides, the far one at half the speed
                    flat = name in ("left", "right")            # (a tunnel: the shaft on its side)
                    a, along, far = (abs(y) * 4 / 3, i, ACROSS) if flat else (abs(x), j, DOWN)
                    near = a > 46
                    shade = (0 if a < 26 else 1) if not near else 0 if a < 49 else 3 if a < 53 else 2 if a < 72 else 1
                    colour.append(shade << 6 | int((along if near else 2 * along + (20 if a < 26 else 0)) * 64 / 60) & 63)
                    out.append(round((along if name in ("up", "left") else far - 1 - along) * 250 / (far - 1)))
                    continue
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


def load():
    """the shapes as they come with the app: a slow handheld takes seconds to work them out"""
    size = ACROSS * DOWN
    try:
        with open(PACK, "rb") as f:
            d = zlib.decompress(f.read())
    except (OSError, zlib.error):
        return
    if len(d) == 2 * size * len(SHAPES):
        for n, name in enumerate(SHAPES):
            _shapes.setdefault(name, (d[2 * n * size:(2 * n + 1) * size], d[(2 * n + 1) * size:(2 * n + 2) * size]))


def ready():
    """works out what takes a moment"""
    load()
    for kind in KINDS:
        shape(KINDS[kind][0])
        _table(kind)


def known(kind):
    return KINDS[kind][0] in _shapes and kind in _tables


def _table(kind):
    """the colours of the 256 numbers: three tables, red, green and blue, for each of 64 steps"""
    if kind not in _tables:
        stops = [(at, [int(c[k:k + 2], 16) for k in (1, 3, 5)]) for at, c in KINDS[kind][2]]
        stripe = [next(c for at, c in reversed(stops) if at <= n) for n in range(64)]
        lit = [[bytes(int(c[k] * shade) for c in stripe) for shade in (0.25, 0.5, 0.78, 1)] for k in range(3)]
        _tables[kind] = [[b"".join(b[step:] + b[:step] for b in lit[k]) for k in range(3)] for step in range(64)]
    return _tables[kind]


def picture(kind, t, inner, outer):
    """the tunnel at the time t between two distances from the middle, with a bright rim at each -> pixels, blue green
    red alpha"""
    colour, out = shape(KINDS[kind][0])
    planes = [colour.translate(p) for p in _table(kind)[int(t * KINDS[kind][1]) % 64]]
    whole = inner <= 0 and outer >= 250
    data = bytearray(b"\xff") * (len(colour) * 4)
    if not whole:
        edge = 4 if kind in PASSES else 9
        rim = int.from_bytes(out.translate(bytes(255 if inner <= n < inner + edge and inner > 0 or
                                                 outer - edge < n <= outer < 250 else 0 for n in range(256))), "little")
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

    def opens(self, now):
        """whether it still spreads over the page, which must not change until it is out of sight"""
        return now - self.began < OPENS and (self.ends is None or now < self.ends)

    def covers(self, now):
        """whether nothing else is to be seen"""
        return now - self.began >= OPENS and (self.ends is None or now < self.ends)

    def there(self, where):
        """whether that, where.read()'s answer, is where they go"""
        if self.kind in STARTS:
            return where["g"] == "s" and "area:%d" % where["a"] == self.kind
        if self.kind in RIDES:
            return where.get("id") == RIDES[self.kind][0]
        if self.kind in ("light", "dark") and "room" in where:      # (indoors either will do)
            return True
        return self.kind in (where["g"], {0: "light", 1: "dark"}.get(where.get("w")))

    def draw(self, c, now):
        """-> whether there is more to come"""
        t = now - self.began
        if self.ends is None and t > (RIDE if self.kind in PASSES else MOST):
            self.ends = now
        left = 0 if self.ends is None else max(0, now - self.ends)
        if left >= ENDS:
            return False
        inner = (left / ENDS) ** 1.6 * 262 if left else 0
        outer = min(1, t / OPENS) ** 1.5 * 262
        c.pixels(0, 0, W, ui.H, ACROSS, DOWN, *picture(self.kind, t, inner, outer))
        lo, hi = inner / 250 * 400, outer / 250 * 400
        ride = PASSES.get(self.kind)
        if ride:
            far = W if ride[1] in ("left", "right") else ui.H
            self._pass(c, t, ride[1], inner / 250 * far, outer / 250 * far)
        for angle, start, speed in () if ride else _STREAKS:        # sparks that fly past
            far = 30 + ((start + t * speed) % 1) ** 2 * 380
            size = 2 + far / 55
            x, y = W / 2 + math.cos(angle) * far, ui.H / 2 + math.sin(angle) * far
            if lo < far < hi and size < x < W - size and size < y < ui.H - size:
                c.rect(round(x - size / 2), round(y - size / 2), round(size), round(size), INK, 2 if size > 5 else 0)
        show = min(1, (t - 0.45) / 0.25) - left / 0.18
        if show > 0:
            self._name(c, t, min(1, show))
        return True

    @staticmethod
    def _pass(c, t, way, lo, hi):
        """streaks of light that run past in the shaft or the tunnel, and arrows the way it goes"""
        flat, back = way in ("left", "right"), way in ("down", "right")
        far, wide = (W, ui.H) if flat else (ui.H, W)
        for n, start, speed in _STREAKS[:16]:
            x, high = round(wide * 0.24 + n * 0.7549 % 1 * wide * 0.52), round(22 + 34 * speed)
            y = (start + t * speed * 1.3) % 1 * (far - high)            # (how far it has come)
            if lo < y and y + high < hi:
                y = round(far - high - y if back else y)
                c.rect(*((y, x, high, 3) if flat else (x, y, 3, high)), INK)
        for k in range(3):
            if int(t * 6) % 4 <= k:
                continue
            if flat:                                                    # (under the name)
                if lo < W / 2 - 60 and W / 2 + 60 < hi:
                    x = W // 2 + (k * 24 - 34 if back else 34 - k * 24)
                    for i in range(9):
                        for side in (-1, 1):
                            c.rect(x + 2 * i * (1 if back else -1), ui.H // 2 + 100 + side * (18 - 2 * i) - 2, 6, 4, GOLD)
                continue
            off = 86 + 24 * k                                           # (from the middle)
            if lo < ui.H / 2 - off - 24 and ui.H / 2 + off + 24 < hi:
                for i in range(9):
                    y = ui.H / 2 + off + 2 * i if back else ui.H / 2 - off - 2 * i - 4
                    for side in (-1, 1):
                        c.rect(W // 2 + side * (18 - 2 * i) - 2, round(y), 4, 6, GOLD)

    def _name(self, c, t, show):
        c.th = METROID if self.kind == "s" or self.kind in PASSES else DARK if self.kind == "dark" else ZELDA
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
