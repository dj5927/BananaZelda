"""Maridia's Glass Tunnel: while Samus is in it and it is whole, its glass lies over the touch screen too. It comes in and
goes with the door, cracks when the tunnel does, and bursts with it."""
import json
import math
import os
import struct

from . import ui
from .ui import H, W

ROOM = 0xCEFB
INTO = {0xA360: 1, 0xA378: -1}              # the doors at its two ends: 1 where the next room comes in from the right
OUT = {0xA33C: -1, 0xA348: 1}
BROKEN = (0x7ED821, 1)                      # the game's own word for it: bit 3
TUBE = 18.75, 19.2                          # the tunnel itself, not the room over it or under it: where.read()'s y
# what the room does by itself, 40 of them: which one it is, how far in its list of steps, the pictures until the next
STEPS = (0x7E1C37, 80), (0x7E1D27, 80), (0x7EDE1C, 80)
TUNNEL, CRACKS, BURSTS, OVER = 0xD70C, 0xD4F2, 0xD505, 0xD517
LONG = 48, 96                               # pictures: from the first crack until it bursts, and until that is over
SLIDES, FALLS, HOLDS = .5, 1.5, .9          # seconds
A, B = 320, 240                             # the pane's own pixels
SHARDS = []                                 # [x, y, w, h in the picture, x, y in the pane]


def stage(emu):
    """"pane" while it is whole, "crack" or "burst", and the seconds since that began; "" once that is over: what the room
    does goes then, which can be seen a moment before the game's word for it"""
    got = emu.read_all(STEPS)
    which, step, left = (struct.unpack("<40H", got[p]) for p in STEPS)
    if TUNNEL in which:
        n = which.index(TUNNEL)
        if CRACKS <= step[n] < BURSTS:
            return "crack", max(0, LONG[0] - left[n]) / 60 if step[n] > CRACKS else 0
        if BURSTS <= step[n] < OVER:
            return "burst", max(0, LONG[1] - left[n]) / 60
        if step[n] < CRACKS:
            return "pane", 0
    return "", 0


def look(emu, state, room, door, y, broken):
    """-> (what of the glass there is: "pane", "crack", "burst" or "", which way it goes: 1 to the left, -1 to the right, 0 at
    once, the seconds since it began)"""
    if 9 <= state <= 11:
        return ("", OUT.get(door, 0), 0) if broken or door not in INTO else ("pane", INTO[door], 0)
    if broken or room != ROOM or state != 8 and not 0x0C <= state <= 0x12 or not TUBE[0] < y < TUBE[1]:
        return "", 0, 0
    what, since = stage(emu)
    return what, 0, since


def picture():
    """-> (w, h, RGBA); takes a moment"""
    with open(os.path.join(ui.HERE, "data", "glass.json")) as f:
        SHARDS[:] = json.load(f)
    with open(os.path.join(ui.HERE, "data", "glass.png"), "rb") as f:
        return ui.read_png(f.read())


class Glass:
    def __init__(self, now, way):
        self.began, self.way = now if way else now - SLIDES, way
        self.what, self.at = "pane", now

    def turns(self, what, way, at, now):
        """it cracks or bursts, since then; or it goes, with "" """
        if self.what == "burst" and not what or what == self.what:
            return                          # (the shards fall to the end)
        if not what:
            self.way, at = way, now if way else now - SLIDES
        self.what, self.at = what, at

    def moves(self, now):
        """whether the page waits: it slides or bursts"""
        return now - self.began < SLIDES or not self.what or self.what == "burst" and now - self.at < HOLDS

    def draw(self, c, now):
        """-> the seconds until it is to be drawn again; None: as it is, it stays; False: it is gone"""
        t = now - self.at
        if self.what == "burst":
            return self._burst(c, t) if t < FALLS else False
        x, y, more = 0, 0, None
        if not self.what:
            if t >= SLIDES:
                return False
            x, more = -self.way * (t / SLIDES) ** 2 * W, 0
        elif now - self.began < SLIDES:
            x, more = self.way * (1 - (now - self.began) / SLIDES) ** 3 * W, 0
        elif self.what == "crack":
            x, y = ((0, 0), (3, 2), (-3, 0), (2, -2))[int(t * 30) % 4]
            more = 0 if t < 3 else None
        x = round(x)
        c.image("glass", (0, 0, A, B), x, y, W, H)
        if self.what == "crack":
            c.image("glass", (0, B * (1 + max(0, min(2, int(t / LONG[0] * 180)))), A, B), x, y, W, H)
        return more

    @staticmethod
    def _burst(c, t):
        """each shard flies from where it was, away from the middle and down, and turns as it goes"""
        t = max(0, t)
        for n, (sx, sy, w, h, x, y) in enumerate(SHARDS):
            own = n * .618 % 1                              # (no two alike)
            x, y = 2 * (x + w / 2), 2 * (y + h / 2)         # its middle on the screen
            away = 1.1 + own
            x += (x - W / 2) * away * t
            y += (y - H / 2) * away * .7 * t - (60 + 120 * own) * t + 620 * t * t
            size = 2 * (1 + (.2 + .7 * (n * .382 % 1)) * t)
            turn = abs(math.cos((3 + 5 * own) * t))
            wide, high = (turn, 1) if n % 2 else (1, turn)
            wide, high = max(2, round(w * size * wide)), max(2, round(h * size * high))
            x, y = round(x - wide / 2), round(y - high / 2)
            if x < W and y < H and x + wide > 0 and y + high > 0:
                c.image("glass", (sx, sy, w, h), x, y, wide, high)
        return 0
