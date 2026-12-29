"""The title screen: two worlds afloat, what travels between them, and the look for the two source games"""
import math
import os
import random
import time

from . import ui
from .ui import BLACK, H, METROID, W, ZELDA

# where the drawing's parts are, on the screen and in tools/bake_title.py: x, y, w, h
HYRULE, ZEBES, RIBBON, LOGO = (100, 0, 440, 170), (30, 112, 284, 312), (313, 126, 200, 250), (505, 312, 100, 74)
EDGE = 11                       # the border's width
CORNER = 22
GLOWS = ("gold", "purple", "cyan", "white", "lime")
LEVELS = 5
GOLD, PURPLE, CYAN, WHITE, LIME = range(5)
NAMES = "Super Metroid", "A Link to the Past"        # as app.missing() says them
SCAN = 1.9                      # seconds a look for a game takes at least
STARS = [(r.random() * W, r.random() * (H - 30) + 14, r.choice((1, 1, 2)), r.random() * 7)
         for r in [random.Random(7)] for _ in range(54)]
KNOTS = ((425, 137), (445, 170), (455, 205), (441, 243), (405, 262), (379, 240), (393, 212), (440, 203), (480, 224),
         (502, 270), (482, 318), (440, 348), (390, 357), (340, 345), (290, 322), (240, 302), (205, 303), (187, 330),
         (183, 384))
WATER = ((298, 148), (322, 151), (343, 143), (366, 135), (392, 130), (358, 126), (333, 135), (382, 141), (310, 141))
AROUND = 2 * (W + H - 2 * EDGE)


def _curve(knots, steps=10):
    out = []
    for i in range(len(knots) - 1):
        a, b, c, d = (knots[max(0, min(len(knots) - 1, i + k))] for k in (-1, 0, 1, 2))
        for k in range(steps):
            u = k / steps
            out.append(tuple(.5 * (2 * b[n] + (c[n] - a[n]) * u + (2 * a[n] - 5 * b[n] + 4 * c[n] - d[n]) * u * u +
                                   (3 * b[n] - a[n] - 3 * c[n] + d[n]) * u ** 3) for n in (0, 1)))
    return out


PATH = _curve(KNOTS)


def version():
    try:
        with open(os.path.join(os.path.dirname(ui.HERE), "VERSION"), encoding="utf-8") as f:
            return f.read().strip()
    except OSError:
        return ""


def ease(v):
    v = max(0, min(1, v))
    return v * v * (3 - 2 * v)


def leap(v):
    """to 1, a little past it and back"""
    v = max(0, min(1, v)) - 1
    return 1 + 2.7 * v ** 3 + 1.7 * v * v


def mix(a, b, t):
    p, q = ([int(c[i:i + 2], 16) for i in (1, 3, 5)] for c in (a, b))
    return "#%02X%02X%02X" % tuple(round(x + (y - x) * t) for x, y in zip(p, q))


LAMP = [mix("#1B0F3A", "#7DF0FF", k / 4) for k in range(5)]
STAR = [mix("#141A3C", "#FFFFFF", k / 4) for k in range(5)]


def around(d):
    """a place on the border, d along it"""
    d, w, h, o = d % AROUND, W - EDGE, H - EDGE, EDGE / 2
    if d < w:
        return o + d, o
    d -= w
    if d < h:
        return W - o, o + d
    d -= h
    if d < w:
        return W - o - d, H - o
    return o, H - o - (d - w)


def glow(c, x, y, color, level, small=False):
    n, k = (18, min(LEVELS - 1, int(level * LEVELS))) if small else (36, min(LEVELS - 1, int(level * LEVELS)))
    if level > 0.04:
        c.image("t.small" if small else "t.glow", (k * n, color * n, n, n), round(x) - n // 2, round(y) - n // 2, n, n, True)


class Check:
    """the look for one source game: since when, when it was over, and whether it is there"""
    def __init__(self, i):
        self.i, self.name = i, NAMES[i]
        self.since, self.over, self.good = None, None, False

    def step(self, now, missing, looking):
        good = self.name not in missing
        if self.since is None or self.over is not None and not good and looking and not self.good \
                and now - self.over > 1:
            self.since, self.over = now, None           # (looked for again)
        elif self.over is None:
            if now - self.since > SCAN + .5 + .35 * self.i and (good or not looking):
                self.over, self.good = now, good
        elif good != self.good and not (looking and self.good):
            self.over, self.good = now, good


class Title:
    def __init__(self, app):
        self.app = app
        self.version = version()
        self.checks = [Check(0), Check(1)]
        self.born = time.monotonic()

    def draw(self, c, now):
        t = now - self.born
        missing = self.app.missing()
        for k in self.checks:
            k.step(now, missing, self.app.finding)
        power = [0 if not k.good or k.over is None else 1 if now - k.over > .6 else
                 1 if int((now - k.over) * 18) % 2 else 0 for k in self.checks]
        self.sky(c, t)
        self.border(c, t, power)
        self.worlds(c, t, now)
        self.logo(c, t)
        for k in self.checks:
            self.check(c, k, now, t)
        c.th = ui.BOTH

    # -- the parts -------------------------------------------------------

    @staticmethod
    def sky(c, t):
        for x, y, z, p in STARS:
            c.rect(int((x - t * z * 3) % W), int(y), z, z, STAR[min(4, int(1.4 * z + 1.4 * (1 + math.sin(t * 2.2 + p)) / 2))])
        q = t % 7 / .8
        if q < 1:
            c.image("t.shoot", (min(2, int(q * 3)) * 80, 0, 80, 36), int(600 - q * 260), int(24 + q * 110), 80, 36)

    @staticmethod
    def border(c, t, power):
        for i, on in enumerate(power):
            x, half = i * (W // 2), W // 2
            for n, y in enumerate((0, H - CORNER)):
                c.image("t.across", (x, (2 * on + n) * CORNER, half, CORNER), x, y, half, CORNER, True)
            tall = H - 2 * CORNER
            c.image("t.down", ((2 * on + i) * CORNER, 0, CORNER, tall), i * (W - CORNER), CORNER, CORNER, tall, True)
            if not on:
                continue
            for y in (EDGE, H - EDGE):
                glow(c, i * (W - CORNER) + 11, y, GOLD if i else PURPLE, .4 + .3 * math.sin(t * 3 + y))
        lamps = [(34 + n * 24, y, 9, 3, n) for n in range(12) for y in (5, H - EDGE + 5)] + \
            [(5, 36 + n * 25, 3, 9, n) for n in range(17)] if power[0] else ()
        for x, y, w, h, n in lamps:
            on = max(0, math.sin(t * 4 - n * .55)) ** 3
            if on > .12:
                c.rect(x, y, w, h, LAMP[round(on * 4)])
                if on > .6:
                    glow(c, x + w / 2, y + h / 2, CYAN, on * .8, True)
        gems = [(336 + n * 23, y, n) for n in range(13) for y in (3, H - EDGE + 3)] + \
            [(W - EDGE + 1, 26 + n * 23, n + 13) for n in range(19)] if power[1] else ()
        for x, y, n in gems:
            on = max(0, math.sin(t * 3 - n * .6)) ** 4
            if on > .12:
                c.image("t.gem", (min(3, int(on * 4)) * 10, 0, 10, 6), x, y, 9, 5)
                if on > .6:
                    glow(c, x + 4, y + 3, GOLD, on * .7, True)
        if all(power):
            for d, color in ((t * 230, GOLD), (t * 230 + AROUND / 2, PURPLE)):
                for k in range(7, -1, -1):
                    glow(c, *around(d - k * 12), color, 1 - k / 8, k > 0)
                x, y = around(d)
                c.rect(int(x) - 2, int(y) - 2, 4, 4, "#FFFFFF")
        for y in (EDGE / 2, H - EDGE / 2):              # where the two meet
            glow(c, W / 2, y, WHITE, .6 + .35 * math.sin(t * 9 + y))
            for k in range(4):
                a, side = (t * 2.3 + k * .25) % 1, 1 if k % 2 else -1
                if a < .8:
                    c.rect(int(W / 2 + side * a * (20 + 14 * (k % 3))), int(y + math.sin(k * 9 + int(t * 2.3 + k * .25) * 5) * 6 * a),
                           2, 2, "#FFE37A" if side > 0 else "#D9A8FF")
            c.rect(W // 2 - 1, int(y - EDGE / 2), 2, EDGE, "#FFFFFF")

    def worlds(self, c, t, now):
        up, low = round(4 * math.sin(t * 1.1)), round(4 * math.sin(t * 1.1 + 2.2))
        sway = lambda y: round(up + (low - up) * ease((y - 135) / 165))
        x, y, w, h = RIBBON
        start = y - 5                                   # the ribbon gives: bands of it, each as far as its height asks
        while start < y + h + 5:
            by, end = sway(start), start + 1
            while end < y + h + 5 and sway(end) == by:
                end += 1
            a, b = max(y, start - by), min(y + h, end - by)
            if b > a:
                c.image("t.ribbon", (0, a - y, w, b - a), x, a + by, w, b - a)
            start = end
        x, y, w, h = ZEBES
        c.image("t.zebes", (0, 0, w, h), x, y + low, w, h, True)
        c.image("t.door", (min(2, int(1.5 + 1.5 * math.sin(t * 3))) * 92, 0, 92, 92), 46, 201 + low, 92, 92, True)
        x, y, w, h = HYRULE
        c.image("t.hyrule", (0, 0, w, h), x, y + up, w, h, True)
        for i, (x, y) in enumerate(WATER):
            u = (t * .35 + i / 9) % 1
            n = round(7 * math.sin(u * math.pi))
            if n > 2:
                c.rect(int(x + u * 8), y + up, n, 1, "#BFEAFA")
        spot = lambda u: PATH[int(max(0, min(1, u)) * (len(PATH) - 1))]
        for k in range(2):
            for color, u, way in ((GOLD, (t * .13 + k / 2) % 1, 1), (PURPLE, 1 - (t * .13 + k / 2 + .25) % 1, -1)):
                for n in range(4, -1, -1):
                    x, y = spot(u - way * n * .014)
                    glow(c, x, y + sway(y), color, 1 if not n else .75 * (1 - n / 5), n > 0)
                c.rect(int(x) - 2, int(y + sway(y)) - 2, 4, 4, "#FFFFFF")
        if all(k.good and k.over is not None for k in self.checks):
            burst = (now - max(k.over for k in self.checks) - .4) / 1.1
            if 0 < burst < 1:                           # both are there: a flash runs down the ribbon
                for n in range(12):
                    x, y = spot(burst - n * .02)
                    glow(c, x, y + sway(y), WHITE, .9 * (1 - n / 12))

    def logo(self, c, t):
        by, (x, y, w, h) = round(1.5 * math.sin(t * 1.6)) - 14, LOGO
        c.image("t.logo", (0, 0, w, h), x, y + by, w, h, True)
        hop, x = int(t % 4 * 9), 554 - ui.menu_width("BANANA") / 2
        for i, ch in enumerate("BANANA"):
            c.menu(x, 300 + by - (4 if hop == i else 2 if hop == i + 1 else 0), ch, "g")
            x += ui.menu_width(ch)
        if self.version:
            c.menu(554, 378, "v" + self.version, "g", "c")

    @staticmethod
    def check(c, k, now, t):
        i, th = k.i, (METROID, ZELDA)[k.i]
        w, h, y = 296, 56, 406
        x = (18, 326)[i] + round((1 if i else -1) * (1 - leap((now - k.since - i * .12) / .5)) * 320)
        u = None if k.over is None else now - k.over
        bad = u is not None and not k.good
        if bad and u < .4:
            x += round(math.sin(u * 70) * 5 * (1 - u / .4))
        c.th = th
        c.rect(x - 1, y - 1, w + 2, h + 2, BLACK, 4)
        c.rect(x, y, w, h, "#FF7D6A" if bad else th.lit if u is not None else th.edge, 4)
        c.rect(x + 2, y + 2, w - 4, h - 4, ("#4A1F24", "#1E0D12") if bad else th.panel, 3)
        name, tx, tint = ("Super Metroid", "Link to the Past")[i], x + 58, "sz"[i]
        em = "em." + tint
        if u is None:
            scan = (now - k.since - .5 - .35 * i) / SCAN
            if scan > 1:                                # (still looking: over it again and again)
                scan = 1 - abs((scan - 1) % 2 - 1) if (scan - 1) % 2 > 1 else 1 - (scan - 1) % 2
            scan = max(0, min(1, scan))
            bar = round(scan * w)
            c.image("t.em", (i * 22, 0, 22, 20), x + 8, y + 8, 44, 40)
            c.menu(tx, y + 8, name, "d")
            if bar > 0:
                c.clip(x, y, bar, h)
                c.image(em, (0, 0, 22, 20), x + 8, y + 8, 44, 40)
                c.menu(tx, y + 8, name, tint)
                c.unclip()
            for n in range(22):
                c.rect(tx + n * 10, y + 34, 8, 10, th.lit if n / 22 < scan else BLACK)
            if bar > 0:
                glow(c, x + bar, y + 18, LIME if i else PURPLE, .9)
                glow(c, x + bar, y + 38, LIME if i else PURPLE, .9)
                c.rect(x + bar - 1, y + 2, 2, h - 4, "#FFFFFF")
            return
        if bad:
            c.image("t.em", (44 + i * 22, 0, 22, 20), x + 8, y + 8, 44, 40)
            c.menu(x + 30, y + 19, "?", "r", "c")
            c.menu(tx, y + 8, name, "d")
            if int(u * 2.2) % 4 or u < .4:
                c.menu(tx, y + 31, "Not found", "r")
        else:
            glow(c, x + 30, y + 28, GOLD if i else PURPLE, .5 + .2 * math.sin(t * 3))
            if i:                                       # three pieces fly together
                for n, (a, b, p, q, dx, dy) in enumerate(((0, 0, 22, 10, 0, -46), (0, 10, 11, 10, -50, 20),
                                                          (11, 10, 11, 10, 50, 20))):
                    far = 1 - ease((u - n * .14) / .32)
                    c.image(em, (a, b, p, q), round(x + 8 + a * 2 + dx * far), round(y + 8 + b * 2 + dy * far), p * 2, q * 2)
            else:                                       # it breathes
                size = leap(u / .45)
                a, b = round(44 * size * (1 + .09 * math.sin(t * 4))), round(40 * size * (1 - .09 * math.sin(t * 4)))
                c.image(em, (0, 0, 22, 20), x + 30 - a // 2, round(y + 28 - b // 2 + 1.5 * math.sin(t * 2)), a, b)
            if u < 1:
                at = tx
                for n, ch in enumerate(name.upper()):
                    wave = max(0, min(1, (u - n * .035) / .3))
                    c.menu(at, round(y + 8 - 7 * math.sin(wave * math.pi)), ch, tint)
                    at += ui.menu_width(ch)
            else:
                c.menu(tx, y + 8, name, tint)
            if u > .08:
                c.menu(tx, y + 31 - (0 if u > .22 else 3), "Ready", "g")
            if u < .5:
                for n in range(18):
                    a, r = n * 2.4, u * 150 * (.5 + n % 5 / 6)
                    c.rect(int(x + 30 + math.cos(a) * r), int(y + 28 + math.sin(a) * r * .6), 3, 3, th.lit if n % 2 else "#FFFFFF")
            s = (t * .35 + i * .4) % 2.2
            if s < 1:
                c.clip(x + 3, y + 3, w - 6, h - 6)
                c.image("t.shine", (0, 0, 44, 56), round(x + s * (w + 60) - 50), y, 44, 56)
                c.unclip()
        if u < .22:
            c.image("t.flash", (min(3, int(u / .055)) + (4 if bad else 0), 0, 1, 1), x + 2, y + 2, w - 4, h - 4)
