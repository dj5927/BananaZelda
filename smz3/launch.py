"""From the Play button to the running game on the touch screen: the button's burst becomes a tunnel in its colours, in
which the Metroid and the Triforce circle a core, faster with each step, until the page beneath knows where the player
is. Then they run into one another, and it opens on the map."""
import math

from . import title, ui, voyage
from .ui import BLACK, BOTH, H, W

OPENS, LEAST, CRASH, ENDS = 0.5, 2.2, 0.35, 1.05    # seconds: covering all; at least until it ends; both running together; ending
MENU, MAPS, MOST = 3.0, 8.0, 25.0       # seconds at the game's own menu, where there is no place to show; at most for the maps; with
# a game that says nothing
LIGHTS = [(26 + k * 42, 2, k) for k in range(15)] + [(W - 10, 24 + k * 43, 15 + k) for k in range(11)] + \
    [(W - 38 - k * 42, H - 9, 26 + k) for k in range(15)] + [(-2, H - 32 - k * 43, 41 + k) for k in range(11)]
FLASH = 70                              # how far the flash reaches, as voyage.shape() counts
MID = 212                               # the core's height


class Launch:
    def __init__(self, now):
        self.began = self.last = now
        self.up = self.ends = self.placed = None    # since when the game runs; when it ends; since when their place is known
        self.turn, self.speed, self.words = 0.0, 2.4, "Getting ready"

    def step(self, now, busy, running, room, maps):
        """busy: what is being done to start it, "" once that is over; maps: whether they are drawn"""
        if self.ends is not None:
            return
        if not running:
            if self.up is not None or not busy and now - self.began > .3:   # (closed again, or it never started)
                self.ends = now
            self.words = busy or self.words
            return
        self.up = self.up or now
        self.words = "Starting the game"
        if room.where or room.resting:
            self.placed = self.placed or now
            self.words = "Finding your place"
        if self.placed and (maps or now - self.placed > MAPS) or now - self.up > MOST or \
                not self.placed and room.menu_at is not None and now - max(room.menu_at, self.up) > MENU:
            self.ends = max(now, self.began + LEAST)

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
        words = self.words
        wide = ui.menu_width(words.upper())
        if wide is not None and wide * 2 < W - 60:
            ui.big(c, W // 2, y - 18, words)
        else:
            c.menu(W // 2, y - 9, words, "g", "c", W - 60)
