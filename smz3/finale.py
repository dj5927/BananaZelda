"""The celebration on the touch screen as a beaten game is ended from its summary: a golden tunnel spreads over the
page, fireworks and confetti before it, and opens on the game's page once the game has closed."""
import math

from . import ending, title, ui, voyage
from .ui import BLACK, BOTH, GOLD, H, INK, METROID, W, ZELDA

LEAST, MOST = 5.2, 16.0         # seconds: until it may end; at most, should the game not close
WORD = "Congratulations"
_COLORS = title.GOLD, title.LIME, title.PURPLE, title.CYAN, title.WHITE
_PAPER = GOLD, ZELDA.lit, METROID.lit, "#2FB4FF", INK, "#EE4B2E"
# the rockets: when, where they burst, how far, the colour
_BURSTS = [(.75 + i * .43, 90 + i * 197 % 470, 64 + i * 83 % 120, 84 + i * 37 % 50, _COLORS[i % 5]) for i in range(24)]
_CONFETTI = [(i * 0.618034 % 1 * W, i * 0.381966 % 1, .7 + i * 5 % 7 / 10, i) for i in range(44)]      # x, start, speed
_out = lambda t: 1 - (1 - min(1, max(0, t))) ** 3


def _bounce(t):
    """0 to 1, a little too far at first"""
    t = min(1, max(0, t))
    return 1 + 2.4 * (t - 1) ** 3 + 1.4 * (t - 1) ** 2


class Finale(voyage.Voyage):
    def __init__(self, now, end, name=""):
        super().__init__("win", now)
        self.time, self.name = ending.clock(end["z.time"] + end["s.time"]), name

    def step(self, now, playing):
        """playing: the game is still closing. It may end after that"""
        if self.ends is None and (not playing and now - self.began >= LEAST or now - self.began > MOST):
            self.ends = now

    def there(self, where):
        return False

    def draw(self, c, now):
        t, left = now - self.began, 0 if self.ends is None else max(0, now - self.ends)
        if left >= voyage.ENDS:
            return False
        inner = (left / voyage.ENDS) ** 1.6 * 262 if left else 0
        outer = min(1, t / voyage.OPENS) ** 1.5 * 262
        c.pixels(0, 0, W, H, voyage.ACROSS, voyage.DOWN, *voyage.picture("win", t, inner, outer))
        if t >= voyage.OPENS and left < .2:
            self._fireworks(c, t)
            self._confetti(c, t)
            self._words(c, t, 1 - left / .2)
        return True

    @staticmethod
    def _fireworks(c, t):
        for at, x, y, reach, color in _BURSTS:
            u = (t - at) / 1.15
            if -.3 < u < 0:                                 # on its way up
                title.glow(c, x, y + (H - y) * (u / -.3) ** 1.5, title.WHITE, .8, True)
            elif 0 <= u < 1:
                far, fall, level = _out(u) * reach, 46 * u * u, 1 - u * u
                if u < .16:
                    title.glow(c, x, y, title.WHITE, 1)
                for k in range(14):
                    turn, near = k * math.tau / 14 + at, 1 if k % 2 else .62
                    title.glow(c, x + math.cos(turn) * far * near, y + math.sin(turn) * far * near + fall, color, level,
                               k % 2 == 0)

    @staticmethod
    def _confetti(c, t):
        for x, start, speed, i in _CONFETTI:
            y = (t - voyage.OPENS) * speed * 150 - start * 420 - 12
            if y < -10:
                continue
            y, sway = y % (H + 24) - 12, math.sin(t * 2.2 + i) * 14
            wide = max(2, round(9 * abs(math.cos(t * (3 + speed) + i))))    # (it turns over as it falls)
            x = round(min(W - 10, max(2, x + sway)))
            a, b = max(0, round(y)), min(H, round(y) + 7)
            if b > a:
                c.rect(x, a, wide, b - a, _PAPER[i % len(_PAPER)])

    def _words(self, c, t, show):
        half = round(78 * _out((t - .7) / .35) * show)
        y = H // 2 + 40
        if half < 4:
            return
        c.th = BOTH
        c.rect(0, y - half - 6, W, 2 * half + 12, BLACK)
        c.rect(0, y - half - 3, W, 2 * half + 6, GOLD)
        c.rect(0, y - half, W, 2 * half, BLACK)
        if half < 74:
            return
        for side, name in ((-1, "em.s"), (1, "em.z")):      # the two leap up over the words
            up = _bounce((t - 1.0 - (.12 if side > 0 else 0)) / .5)
            if up > 0:
                a, b = W / 2 + side * 84, 172 + (1 - up) * 90 + 5 * math.sin(t * 3 + side)
                n, m = 110, 100
                for k in range(6):
                    turn = k * math.pi / 3 + t * side
                    title.glow(c, a + math.cos(turn) * 58, b + math.sin(turn) * 52,
                               title.PURPLE if side < 0 else title.LIME, .5 + .3 * math.sin(t * 4 + k))
                c.image(name, (0, 0, 22, 20), round(a - n / 2), round(b - m / 2), n, m)
        ui.big(c, W // 2, y - 58, WORD)
        c.mid(W / 2, y - 12, 34, "Beaten in " + self.time, 26, INK, 1, "c")
        if self.name:
            c.mid(W / 2, y + 30, 26, self.name, 17, GOLD, 1, "c", W - 60)
