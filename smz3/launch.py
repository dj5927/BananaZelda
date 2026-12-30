"""From the Play button to the running game on the touch screen: the button's burst becomes a tunnel in its colours, in
which the Metroid and the Triforce circle a core, faster with each step, until the page beneath knows where the player
is. Then they run into one another, and it opens on the map. That is for the way into the world itself: a game that
starts at its title screen has a short turn of the tunnel, and a page that waits until they have chosen their file."""
import math

from . import title, ui, voyage
from .ui import BLACK, BOTH, H, W

OPENS, LEAST, CRASH, ENDS = 0.5, 2.2, 0.35, 1.05    # seconds: covering all; at least until it ends; both running together; ending
MENU, MAPS, MOST = 3.0, 8.0, 25.0       # seconds at the game's own menu, where there is no place to show; at most for the maps; with
# a game that says nothing
LIGHTS = [(26 + k * 42, 2, k) for k in range(15)] + [(W - 10, 24 + k * 43, 15 + k) for k in range(11)] + \
    [(W - 38 - k * 42, H - 9, 26 + k) for k in range(15)] + [(-2, H - 32 - k * 43, 41 + k) for k in range(11)]
WORDS = "Entering World"
FLASH = 70                              # how far the flash reaches, as voyage.shape() counts
MID = 212                               # the core's height


class Launch:
    def __init__(self, now, chosen=False):
        """chosen: they come from the game's own menu"""
        self.began = self.last = now
        self.up = self.ends = self.placed = None    # since when the game runs; when it ends; since when their place is known
        self.chosen, self.menu = chosen, False      # menu: it was at its menu after all
        self.turn, self.speed = 0.0, 2.4

    def step(self, now, busy, running, room, maps):
        """busy: what is being done to start it, "" once that is over; maps: whether they are drawn"""
        if self.ends is not None:
            return
        if not running:
            if self.up is not None or not busy and now - self.began > .3:   # (closed again, or it never started)
                self.ends = now
            return
        self.up = self.up or now
        if room.where or room.resting and not self.chosen:
            self.placed = self.placed or now
        if self.placed and (maps or now - self.placed > MAPS) or now - self.up > MOST or \
                not self.placed and room.menu_at is not None and now - max(room.menu_at, self.up) > MENU:
            self.menu = not self.placed and room.menu_at is not None
            self.ends = max(now, self.began + LEAST)

    def has_shut(self, now):
        return now - self.began >= OPENS

    def opens(self, now):
        """whether it still spreads over the page, which stays as it was until it is out of sight"""
        return now - self.began < OPENS and (self.ends is None or now < self.ends)

    def covers(self, now):
        """whether nothing else is to be seen"""
        return now - self.began >= OPENS and (self.ends is None or now < self.ends + CRASH)

    def draw(self, c, now):
        """-> whether there is more to come"""
        t, passed = now - self.began, min(.2, max(0, now - self.last))
        self.last = now
        left = 0 if self.ends is None else max(0, now - self.ends)
        if left >= ENDS:
            return False
        fast = 2.4 if self.up is None else 4.6 if not self.placed else 6.5
        self.speed += (fast - self.speed) * min(1, passed * 2)
        self.turn += passed * self.speed
        opened = max(0, left - CRASH) / (ENDS - CRASH)
        inner = FLASH + opened ** 1.5 * (262 - FLASH) if opened else 0
        outer = min(1, t / OPENS) ** 1.5 * 262
        c.pixels(0, 0, W, H, voyage.ACROSS, voyage.DOWN, *voyage.picture("play", self.turn / 2.4, inner, outer))
        lo, hi = inner / 250 * 400, outer / 250 * 400
        for angle, start, speed in voyage._STREAKS:                 # sparks fly past
            far = 40 + ((start + self.turn * speed * .45) % 1) ** 2 * 380
            size = 2 + far / 60
            x, y = W / 2 + math.cos(angle) * far, H / 2 + math.sin(angle) * far
            if lo < far < hi and size < x < W - size and size < y < H - size:
                c.rect(round(x - size / 2), round(y - size / 2), round(size), round(size), "#FFF3B8", 2 if size > 5 else 0)
        if opened:
            for k in range(20):                                     # what is left of the two
                angle, far = k * 2.39996, lo + 20 + 90 * (k % 5) / 5
                title.glow(c, W / 2 + math.cos(angle) * far, H / 2 + math.sin(angle) * far * .8,
                           title.GOLD if k % 2 else title.LIME, 1 - opened, k % 3 > 0)
            return True
        show = min(1, max(0, (t - .3) / .3))
        if show:
            crash = min(1, left / CRASH)
            self._frame(c, t)
            self._core(c, t, title.ease(show), crash)
            self._say(c, t, title.ease(show) * (1 - crash))
            if crash > .5:                                          # a flash from the core, which the page then shows in
                far = FLASH * 1.6 * title.ease((crash - .5) / .5)
                mid = MID + (H / 2 - MID) * crash
                for edge, color in ((14, "#FFE48A"), (0, "#FFFFFF")):
                    r = far + edge
                    for k in range(-int(r // 8), int(r // 8) + 1):
                        a = round(math.sqrt(max(0, r * r - (k * 8) ** 2)) / 4) * 4
                        c.rect(W // 2 - a, round(mid) + k * 8 - 4, 2 * a, 8, color)
        return True

    @staticmethod
    def _frame(c, t):
        """the button's frame, around it all"""
        for box in ((0, 0, W, 11), (0, H - 11, W, 11), (0, 11, 11, H - 22), (W - 11, 11, 11, H - 22)):
            c.rect(*box, "#C8321F")
        for box in ((11, 11, W - 22, 2), (11, H - 13, W - 22, 2), (11, 13, 2, H - 26), (W - 13, 13, 2, H - 26)):
            c.rect(*box, "#FFD95A")
        for x, y, k in LIGHTS:
            bright = max(0, math.sin(t * 6 - k * .97)) ** 2
            if k % 2:
                c.image("t.gem", (min(3, int(bright * 4)) * 10, 0, 10, 6), x + (2 if 0 < x < W - 12 else 3 if x < 0 else -1), y, 10, 6)
            else:
                wide = 0 < x < W - 12
                c.rect(x if wide else x + 5 if x < 0 else x + 3, y + 2 if wide else y - 2, *((12, 3) if wide else (3, 12)),
                       "#FFF3B8" if bright > .5 else "#FF9A4D" if bright > .15 else "#7A1712")

    def _core(self, c, t, show, crash):
        beat = 1 + .12 * math.sin(self.turn * 3)
        wide = (150 + 26 * math.sin(t * 1.3)) * show * (1 - crash) ** .7
        for k in range(18):                                         # what they give off runs into the core
            u = (self.turn * .16 + k / 18) % 1
            angle, far = self.turn + k * math.pi + u * 5, wide * (1 - u) ** 1.2
            title.glow(c, W / 2 + math.cos(angle) * far, MID + math.sin(angle) * far * .42,
                       title.LIME if k % 2 else title.GOLD, .4 + .6 * u, True)
        two = sorted((math.sin(self.turn + k * math.pi), W / 2 + math.cos(self.turn + k * math.pi) * wide, name)
                     for k, name in enumerate(("em.s", "em.z")))
        for k, (near, x, name) in enumerate(two):                   # the core lies between them
            if k:
                self._heart(c, t, beat, show)
            big, y = show * (1 + .28 * near), MID + near * wide * .42
            a, b = round(88 * big), round(80 * big)
            title.glow(c, x, y, title.LIME if name == "em.s" else title.GOLD, .9)
            c.image(name, (0, 0, 22, 20), round(x - a / 2), round(y - b / 2), a, b)

    @staticmethod
    def _heart(c, t, beat, show):
        for k in range(6):
            angle = t * 2 + k * math.pi / 3
            title.glow(c, W / 2 + math.cos(angle) * 14, MID + math.sin(angle) * 14, title.WHITE if k % 2 else title.CYAN, .9)
        for a, color in ((25, "#2FB4FF"), (19, "#A5F0FF"), (12, "#FFFFFF")):
            a = round(a * beat * show)
            c.rect(W // 2 - a, MID - a, 2 * a, 2 * a, color, a // 2)

    def _say(self, c, t, show):
        half = round(24 * show)
        if half < 4:
            return
        y = 404
        c.th = BOTH
        c.rect(13, y - half - 3, W - 26, 2 * half + 6, "#FFD95A")
        c.rect(13, y - half, W - 26, 2 * half, BLACK)
        if half < 20:
            return
        ui.big(c, W // 2, y - 18, WORDS)


class Quick:
    """a turn of the tunnel, over in half a second"""
    SHUTS, OPENS = .22, .3

    def __init__(self, now):
        self.began, self.ends = now, now + self.SHUTS + .06

    def step(self, *_):
        pass

    def covers(self, now):
        return self.has_shut(now) and now < self.ends

    def has_shut(self, now):
        """whether it has covered all: from then on the page beneath may be another, however late that is noticed"""
        return now >= self.began + self.SHUTS

    def opens(self, now):
        return False

    def draw(self, c, now):
        left = (now - self.ends) / self.OPENS
        if left >= 1:
            return False
        inner = left ** 1.4 * 262 if left > 0 else 0
        outer = min(1, (now - self.began) / self.SHUTS) ** 1.3 * 262
        c.pixels(0, 0, W, H, voyage.ACROSS, voyage.DOWN, *voyage.picture("play", (now - self.began) * 2, inner, outer))
        return True


AGAIN = 1.5             # seconds the title screen shows before a game counts as started over (the credits are known by then)


class Wait:
    """from a start at the title screen until they go from the game's menu into the world"""
    LOST, SILENT = 8.0, 25.0        # seconds: somebody plays, yet no menu was seen; the game says nothing

    def __init__(self, now, loads, shown=False):
        self.began, self.loads, self.shown = now, loads, shown      # shown: the page has it (once the tunnel covers it)
        self.up, self.menu, self.over = None, False, False          # over: it goes when the next tunnel covers it

    def step(self, now, busy, running, room, loads):
        """-> None; "enter": they go into the world; "end": there is nothing to wait for"""
        if not running:
            self.up = None
            return None if busy or now - self.began < .3 else "end"
        self.up = self.up or now
        self.menu = self.menu or room.idles
        if room.entered > self.began or loads != self.loads and room.where and not room.idles:
            return "enter" if loads == self.loads else "end"        # (a slot was loaded: they are right there)
        if not self.menu and now - self.up > (self.LOST if room.where else self.SILENT):
            return "end"
        return None

    def words(self, busy, room):
        """-> (large, small), or None: the game's own menu says it all, and the line above where they may start"""
        if self.up is None:
            return "Getting Ready", busy or "One moment"
        return None

    def draw(self, c, now, y, h, words):
        """what moves on its page, in the box between y and y + h"""
        mid, up, t = W / 2, y + round(h * .37), now - self.began
        c.th = BOTH
        if not words:
            return self._alone(c, t, y, h)
        for k in range(16):                             # what the two give off runs into the middle
            u, side = (t * .3 + k / 16) % 1, 1 if k % 2 else -1
            title.glow(c, mid + side * 150 * (1 - u) ** 1.2, up + math.sin(k * 2.4 + u * 5) * 26 * (1 - u),
                       title.GOLD if side > 0 else title.LIME, .3 + .6 * u, True)
        title.glow(c, mid, up, title.CYAN, .6 + .3 * math.sin(t * 3))
        for side, name in ((-1, "em.s"), (1, "em.z")):
            x, b = mid + side * 170, up + 5 * math.sin(t * 2 + side)
            title.glow(c, x, b, title.GOLD if side > 0 else title.LIME, .6 + .2 * math.sin(t * 3 + side))
            c.image(name, (0, 0, 22, 20), round(x - 44), round(b - 40), 88, 80)
        large, small = words
        ui.big(c, W // 2, y + round(h * .64), large, "g", 3)
        c.text(W / 2, y + round(h * .88), small, 17, ui.INK, 0, "c", W - 60)

    @staticmethod
    def _alone(c, t, y, h):
        """the two by themselves, in all of the box: what they give off runs into a core between them"""
        mid, up = W / 2, y + h / 2
        for k in range(60):                             # six arms on each side, five sparks in each
            u, side = (t * .22 + k // 12 / 5 + k // 2 % 6 * .137) % 1, 1 if k % 2 else -1
            wide, turn = (1 - u) ** 1.1, k // 2 % 6 * math.pi / 3 + (u * 2 + t * .15) * side
            a = mid + side * 205 * wide + math.cos(turn) * 84 * wide
            b = up + math.sin(turn) * 118 * wide
            title.glow(c, a, b, title.GOLD if side > 0 else title.LIME, .25 + .7 * u, k % 3 > 0)
            size = 2 + round(3 * u)
            c.rect(round(a) - size // 2, round(b) - size // 2, size, size, "#FFF3B8" if side > 0 else "#D8FFB0")
        beat = 1 + .1 * math.sin(t * 3)
        for k in range(8):
            angle = t * 1.6 + k * math.pi / 4
            title.glow(c, mid + math.cos(angle) * 24, up + math.sin(angle) * 24, title.WHITE if k % 2 else title.CYAN, .9)
        for a, color in ((34, "#2FB4FF"), (26, "#A5F0FF"), (17, "#FFFFFF")):
            a = round(a * beat)
            c.rect(round(mid) - a, round(up) - a, 2 * a, 2 * a, color, a // 2)
        for side, name in ((-1, "em.s"), (1, "em.z")):
            big = 7.6 * (1 + .04 * math.sin(t * 1.7 + side))
            x, b, a, n = mid + side * 198, up + 12 * math.sin(t * 1.4 + side), round(22 * big), round(20 * big)
            for k in range(6):
                angle = k * math.pi / 3 + t * .8 * side
                title.glow(c, x + math.cos(angle) * 60, b + math.sin(angle) * 52, title.GOLD if side > 0 else title.LIME,
                           .55 + .3 * math.sin(t * 3 + k))
            c.image(name, (0, 0, 22, 20), round(x - a / 2), round(b - n / 2), a, n)
