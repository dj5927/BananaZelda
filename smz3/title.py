"""The title screen: two worlds afloat, what travels between them, and the look for the two source games"""
import math
import os
import random
import time

from . import ui
from .ui import BLACK, H, METROID, W, ZELDA

# where the drawing's parts are, on the screen and in tools/bake_title.py: x, y, w, h
HYRULE, ZEBES, RIBBON, LOGO = (128, 27, 381, 146), (68, 122, 246, 270), (312, 134, 174, 217), (478, 295, 87, 65)
ASIDE = 18                      # the logo stands further to the right than in the drawing
EDGE = 11                       # the border's width
CORNER = 22
GLOWS = ("gold", "purple", "cyan", "white", "lime")
LEVELS = 5
GOLD, PURPLE, CYAN, WHITE, LIME = range(5)
NAMES = "Super Metroid", "A Link to the Past"        # as app.missing() says them
BURST = .55                     # seconds the button that starts a game goes off for, at least
GOLD_LINE = "#F0C545"
SCAN = 1.9                      # seconds a look for a game takes at least
STARS = [(r.random() * W, r.random() * (H - 30) + 14, r.choice((1, 1, 2)), r.random() * 7)
         for r in [random.Random(7)] for _ in range(54)]
KNOTS = ((409, 144), (426, 173), (435, 203), (423, 236), (392, 252), (370, 233), (382, 209), (422, 201),
         (457, 219), (476, 259), (458, 300), (422, 326), (379, 334), (336, 324), (293, 304), (250, 287),
         (219, 287), (204, 311), (201, 357))
WATER = ((300, 154), (320, 156), (339, 149), (358, 143), (381, 138), (351, 135), (330, 143), (372, 148), (310, 148))


LAMPS = [([(34 + n * 24, 5, 9, 3), (34 + n * 24, H - EDGE + 5, 9, 3)] if n < 12 else []) + [(5, 36 + n * 25, 3, 9)]
         for n in range(17)]
GEMS = [[(336 + n * 23, 3), (336 + n * 23, H - EDGE + 3)] for n in range(13)] + [[(W - EDGE + 1, 26 + n * 23)] for n in range(19)]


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
# the way through each world, from the ribbon's end and back to it; it waits a moment at the places with a 1
HYRULE_WAY = ((424, 124), (438, 108), (429, 99, 1), (449, 92), (440, 82), (404, 81, 1), (372, 90), (338, 100), (299, 96, 1),
              (268, 110), (236, 104, 1), (196, 100), (170, 86), (200, 72), (244, 66), (290, 58, 1), (344, 62), (378, 84),
              (396, 106), (412, 124))
ZEBES_WAY = ((186, 344), (170, 318, 1), (146, 300), (126, 280), (121, 243, 1), (118, 206), (140, 182), (182, 188, 1),
             (216, 206), (222, 236), (196, 258, 1), (206, 284), (238, 270), (262, 226), (280, 206, 1), (272, 246), (282, 290, 1),
             (250, 306), (226, 316, 1), (212, 336))
PACE = 165                      # pixels a second on the way, 0.4 seconds at each of those places


def _tour(steps=30):
    """where the one dot is, steps times a second, until it all starts again: [(x, y, 0 in Hyrule, 1 on the ribbon, 2 on
    Zebes)]"""
    runs, run = [], []
    ends = PATH[0], PATH[-1]
    for where, way, before, after in ((0, HYRULE_WAY, ends[0], ends[0]), (1, None, 0, 0), (2, ZEBES_WAY, ends[1], ends[1]),
                                      (1, None, 1, 1)):
        if way is None:
            run += [(x, y, 1) for x, y in (PATH[::-1] if before else PATH)]
            continue
        knots = [before] + [k[:2] for k in way] + [after]
        points, stops = _curve(knots), {(n + 1) * 10 for n, k in enumerate(way) if len(k) > 2}
        for n, (x, y) in enumerate(points):
            run.append((x, y, where))
            if n in stops:
                runs.append(run)
                run = [(x, y, where)]
    runs[0] = run + runs[0]                             # (round: from the last place on Zebes to the first in Hyrule)
    out = []
    for run in runs:
        far = [0]
        for a, b in zip(run, run[1:]):
            far.append(far[-1] + math.hypot(b[0] - a[0], b[1] - a[1]))
        count, at = max(1, round(far[-1] / PACE * 1.25 * steps)), 0
        for n in range(count):
            u = n / count
            d = far[-1] * (u + (ease(u) - u) * min(1, 60 / far[-1] + .35))     # (it sets off and arrives gently)
            while far[at + 1] < d:
                at += 1
            a, b, k = run[at], run[at + 1], (d - far[at]) / max(.001, far[at + 1] - far[at])
            out.append((a[0] + (b[0] - a[0]) * k, a[1] + (b[1] - a[1]) * k, a[2]))
        out += [run[-1]] * int(.4 * steps)
    return out


def version():
    try:
        with open(os.path.join(os.path.dirname(ui.HERE), "VERSION"), encoding="utf-8") as f:
            return f.read().strip()
    except OSError:
        return ""


def ease(v):
    v = max(0, min(1, v))
    return v * v * (3 - 2 * v)


TOUR = _tour()


def leap(v):
    """to 1, a little past it and back"""
    v = max(0, min(1, v)) - 1
    return 1 + 2.7 * v ** 3 + 1.7 * v * v


def mix(a, b, t):
    p, q = ([int(c[i:i + 2], 16) for i in (1, 3, 5)] for c in (a, b))
    return "#%02X%02X%02X" % tuple(round(x + (y - x) * t) for x, y in zip(p, q))


LAMP = [mix("#1B0F3A", "#7DF0FF", k / 4) for k in range(5)]
STAR = [mix("#141A3C", "#FFFFFF", k / 4) for k in range(5)]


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
        self.born = self.last = time.monotonic()
        self.stars, self.turn = [None] * len(STARS), 0
        self.struck = None          # since when the button that starts a game is held
        self.still = {}             # panels that don't change any more: drawn once

    def draw(self, c, now):
        now = self.last = max(now, self.last)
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
        power = self.app.power
        if power:
            x, y = W - EDGE - 94, EDGE + 10
            self.panel(c, x, y, 84, 36, power, lambda c: ui.battery(c, x, y, *power))

    # -- the parts -------------------------------------------------------

    def sky(self, c, t):
        self.turn = (self.turn + 1) % 6
        for n in range(self.turn, len(STARS), 6) if self.stars[-1] else range(len(STARS)):      # some at a time
            x, y, z, p = STARS[n]
            self.stars[n] = ("r", int((x - t * z * 3) % W), int(y), z, z,
                             STAR[min(4, int(1.4 * z + 1.4 * (1 + math.sin(t * 2.2 + p)) / 2))], 0)
        c.ops += self.stars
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
        for n in range(17) if power[0] else ():
            on = max(0, math.sin(t * 4 - n * .55)) ** 3
            if on > .12:
                for x, y, w, h in LAMPS[n]:
                    c.rect(x, y, w, h, LAMP[round(on * 4)])
                    if on > .6:
                        glow(c, x + w / 2, y + h / 2, CYAN, on * .8, True)
        for n in range(32) if power[1] else ():
            on = max(0, math.sin(t * 3 - n * .6)) ** 4
            if on > .12:
                for x, y in GEMS[n]:
                    c.image("t.gem", (min(3, int(on * 4)) * 10, 0, 10, 6), x, y, 10, 6)
                    if on > .6:
                        glow(c, x + 4, y + 3, GOLD, on * .7, True)
        for y in (EDGE / 2, H - EDGE / 2):              # where the two meet
            glow(c, W / 2, y, WHITE, .6 + .35 * math.sin(t * 9 + y))
            for k in range(4):
                a, side = (t * 2.3 + k * .25) % 1, 1 if k % 2 else -1
                if a < .8:
                    c.rect(int(W / 2 + side * a * (20 + 14 * (k % 3))), int(y + math.sin(k * 9 + int(t * 2.3 + k * .25) * 5) * 6 * a),
                           2, 2, "#FFE37A" if side > 0 else "#D9A8FF")
            c.rect(W // 2 - 1, int(y - EDGE / 2), 2, EDGE, "#FFFFFF")

    def worlds(self, c, t, now):
        up, low = 4 * math.sin(t * 1.1), 4 * math.sin(t * 1.1 + 2.2)
        sway = lambda y: round((up + (low - up) * ease((y - 143) / 142)) * 4) / 4
        x, y, w, h = RIBBON
        start = y - 5                                   # the ribbon gives: bands of it, each as far as its height asks
        while start < y + h + 5:
            by, end = sway(start), start + 1
            while end < y + h + 5 and sway(end) == by:
                end += 1
            whole = math.floor(by)
            a, b = max(y, start - whole), min(y + h, end - whole)
            if b > a:
                c.image("t.ribbon", (0, a - y, w, b - a), x, a + by, w, b - a, 2)
            start = end
        x, y, w, h = ZEBES
        c.image("t.zebes", (0, 0, w, h), x, y + low, w, h, 2)
        c.image("t.door", (min(2, int(1.5 + 1.5 * math.sin(t * 3))) * 80, 0, 80, 80), 82, round(199 + low), 80, 80)
        x, y, w, h = HYRULE
        c.image("t.hyrule", (0, 0, w, h), x, y + up, w, h, 2)
        for i, (x, y) in enumerate(WATER):
            u = (t * .35 + i / 9) % 1
            n = round(7 * math.sin(u * math.pi))
            if n > 2:
                c.rect(int(x + u * 8), round(y + up), n, 1, "#BFEAFA")
        spot = lambda u: PATH[int(max(0, min(1, u)) * (len(PATH) - 1))]
        now_at = t * 30
        for n in range(4, -1, -1):                      # one goes from world to world, and about in each
            i, k = divmod(now_at - n * 1.6, 1)
            (x, y, where), (x2, y2, _) = TOUR[int(i) % len(TOUR)], TOUR[int(i + 1) % len(TOUR)]
            x, y = x + (x2 - x) * k, y + (y2 - y) * k
            y += (up, sway(y), low)[where]
            glow(c, x, y, PURPLE if where == 2 or where and y > 215 else GOLD, 1 if not n else .75 * (1 - n / 5), n > 0)
        c.rect(round(x) - 2, round(y) - 2, 4, 4, "#FFFFFF")
        if all(k.good and k.over is not None for k in self.checks):
            burst = (now - max(k.over for k in self.checks) - .4) / 1.1
            if 0 < burst < 1:                           # both are there: a flash runs down the ribbon
                for n in range(12):
                    x, y = spot(burst - n * .02)
                    glow(c, x, y + sway(y), WHITE, .9 * (1 - n / 12))

    def logo(self, c, t):
        by, (x, y, w, h) = 1.5 * math.sin(t * 1.6), LOGO
        c.image("t.logo", (0, 0, w, h), x + ASIDE, y + by, w, h, 2)
        by, mid = round(by), 520 + ASIDE
        hop, x = int(t % 4 * 9), mid - ui.menu_width("BANANA") / 2
        for i, ch in enumerate("BANANA"):
            c.menu(x, 281 + by - (4 if hop == i else 2 if hop == i + 1 else 0), ch, "g")
            x += ui.menu_width(ch)
        if self.version:
            c.menu(mid, 363, "v" + self.version, "g", "c")

    def panel(self, c, x, y, w, h, key, draw):
        """what draw(canvas) makes there, as one picture"""
        op = self.still.get(key)
        if not op:
            more = ui.Canvas()
            more.th = c.th
            draw(more)
            box = x - 1, y - 1, w + 2, h + 2
            op = self.still[key] = ("s",) + box + box[:2] + (tuple(more.ops),)
        c.ops.append(op)

    def check(self, c, k, now, t):
        i, th = k.i, (METROID, ZELDA)[k.i]
        w, h, y = 296, 56, 406
        x = (18, 326)[i] + round((1 if i else -1) * (1 - leap((now - k.since - i * .12) / .5)) * 320)
        u = None if k.over is None else now - k.over
        bad = u is not None and not k.good
        if bad and u < .4:
            x += round(math.sin(u * 70) * 5 * (1 - u / .4))
        c.th = th
        name, tx, tint = ("Super Metroid", "Link to the Past")[i], x + 58, "sz"[i]
        em = "em." + tint
        done = u is not None and u >= 1

        def box(c):
            c.rect(x - 1, y - 1, w + 2, h + 2, BLACK, 4)
            c.rect(x, y, w, h, "#FF7D6A" if bad else th.lit if u is not None else th.edge, 4)
            c.rect(x + 2, y + 2, w - 4, h - 4, ("#4A1F24", "#1E0D12") if bad else th.panel, 3)
            if done:
                c.menu(tx, y + 8, name, "d" if bad else tint)
                if not bad:
                    c.menu(tx, y + 31, "Ready", "g")
        if x == (18, 326)[i]:
            self.panel(c, x, y, w, h, (i, u is None, bad, done), box)
        else:
            box(c)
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
            if not done:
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
            if u > .08 and not done:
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


def bursting(app):
    """a tap is short: what it sets off goes on for a moment"""
    return app.title.struck is not None and app.now - app.title.struck < BURST


def play(c, app, x, y, w, h, fn):
    """the big button that starts a game: a red frame with lights around a blue middle, colours the page behind doesn't
    have; what comes from the Metroid and from the Triforce runs together in the word"""
    if c.pressed == "play" and not bursting(app):
        app.title.struck = app.now
    down, on, mid = bursting(app) or c.pressed == "play", c.focus == "play", x + w // 2
    if down:
        app.again(BURST)
    n = 5 if on else 2
    c.rect(x, y, w, h, GOLD_LINE if on else "#FFFFFF", 7)
    c.rect(x + n, y + n, w - 2 * n, h - 2 * n, BLACK, 6)
    n += 2
    c.rect(x + n, y + n, w - 2 * n, h - 2 * n, ("#FFD95A", "#F07A1C") if down else ("#EE4B2E", "#8A1220"), 4)
    c.rect(x + n + 11, y + n + 11, w - 2 * n - 22, h - 2 * n - 22, "#5A1204" if down else "#2A0710", 5)
    blues = (("#1674E8", "#0B3FA8"), ("#2FB4FF", "#1478E0"), ("#8DE9FF", "#3DB8FA")) if down else \
        (("#16358C", "#0C1D55"), ("#1D4BB8", "#12307C"), ("#2C6BE0", "#1A45A6"))
    for k, colors in enumerate(blues):
        far = n + 13 + k * 46
        c.rect(x + far, y + n + 13 + k * 5, w - 2 * far, h - 2 * n - 26 - k * 10, colors, 5 + 2 * k)
    c.hit("play", x, y, w, h, fn)
    lights = [(x + 30 + k * 29, y + n + 2) for k in range(20)] + [(x + w - 41 - k * 29, y + h - n - 9) for k in range(20)]

    def moves(c):
        t = app.now
        app.animate(0 if down else .05)
        for k, (a, b) in enumerate(lights):             # Zebes's lamps and Hyrule's gems in turn, lit one after the other
            bright = max(0, math.sin(t * 5 - k * .63)) ** 3
            color = "#FFF3B8" if bright > .6 else "#FFC04A" if bright > .15 else "#B5402A"
            if down:                                    # (now all of them, every other one at a time)
                bright = (int(t * 12) + k) % 2
                color = "#FFFFFF" if bright else "#C93A16"
            if k % 2:
                for i in range(4):
                    c.rect(a + 5 - i, b + i * 2, 2 + i * 2, 2, color)
            else:
                c.rect(a, b + 2, 12, 3, color)
            if bright > .6:
                glow(c, a + 6, b + 4, GOLD, bright * .7, True)
        left, right, up, shake = x + 52, x + w - 52, y + h // 2, 0
        if down:
            since = max(0, t - app.title.struck)
            box = x + n + 13, y + n + 13, w - 2 * n - 26, h - 2 * n - 26
            c.clip(*box)
            for k in range(26):                         # streaks fly out of the word, over and over
                u, side = (since * 2.6 + k // 2 * .618 + k % 2 * .3) % 1, 1 if k % 2 else -1
                far, v = 60 + 250 * u, box[1] + 3 + (k // 2 * 25 + k % 2 * 11) % (box[3] - 6)
                long = 14 + int(46 * u)
                c.rect(round(mid + side * far - (long if side < 0 else 0)), v, long, 2 + k % 2,
                       ("#FFFFFF", "#FFF3A0", "#C8F6FF")[k % 3])
            for k in range(2):                          # shock waves
                u = since * 2.2 - k * .5
                u = u if u < 1 else (u + k * .5) % 1
                if u > 0:
                    a, thick = round(80 + 230 * u), max(2, round(8 * (1 - u)))
                    for side in (-1, 1):
                        for v in range(0, box[3], 6):       # (round, as a wave is)
                            bent = round(26 * (2 * (v + 3) / box[3] - 1) ** 2)
                            c.rect(mid + side * (a - bent) - thick // 2, box[1] + v, thick, 6, "#FFFFFF")
                        glow(c, mid + side * a, up, WHITE, 1 - u * .6)
            c.unclip()
            for a in range(-90, 91, 30):
                glow(c, mid + a, up, WHITE, .75 + .25 * math.sin(t * 20 + a))
            shake = round(3 * math.sin(t * 55) * max(.35, 1 - since * 2))
        else:
            for k in range(14):
                u, side = (t * .75 + k / 14) % 1, 1 if k % 2 else -1
                far = 215 - 135 * u * u
                a, b = mid + side * far, up + math.sin(k * 2.4 + u * 5) * 20 * (1 - u)
                glow(c, a, b, GOLD if side > 0 else LIME, .35 + .6 * u, True)
                c.rect(round(a) - 1, round(b) - 1, 3, 3, "#FFFFFF")
            for side in (-1, 1):
                glow(c, mid + side * 70, up, CYAN, .5 + .4 * math.sin(t * 4))
        for side, a in ((-1, left), (1, right)):
            glow(c, a, up, GOLD if side > 0 else LIME, 1 if down else .6 + .25 * math.sin(t * 3 + side))
        beat = .13 * abs(math.sin(t * 16)) if down else .05 * math.sin(t * 4)
        a, b = round(66 * (1 + beat)), round(60 * (1 + beat if down else 1 - beat))
        c.image("em.s", (0, 0, 22, 20), left - a // 2 - shake, round(up - b / 2 + (0 if down else 1.5 * math.sin(t * 2))), a, b)
        a, b = (a, b) if down else (66, 60)
        c.image("em.z", (0, 0, 22, 20), right - a // 2 + shake, round(up - b / 2 + (0 if down else 1.5 * math.sin(t * 2 + 2))), a, b)
        ui.big(c, mid + shake, up - 27 - (abs(shake) if down else 0), "Play", "g", 3)
    c.on_top(moves)
