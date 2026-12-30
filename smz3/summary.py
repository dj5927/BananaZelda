"""What the bottom screen shows while the credits roll."""
import time

from . import ending, ui
from .ui import BLACK, BOTH, DIM, GOLD, H, INK, METROID, W, ZELDA

NAMES = ("Summary", "Zelda", "Metroid", "Players")
AREAS = (("Crateria", "crateria"), ("Brinstar", "brinstar"), ("Norfair", "norfair"), ("Wrecked Ship", "ship"),
         ("Maridia", "maridia"), ("Tourian", "tourian"))
SWORDS = ("No sword", "Fighter Sword", "Master Sword", "Tempered Sword", "Golden Sword")
FULL = (10, 10, 620, 415)
SCALE = 2.5                 # the panel's pixels to one of the scene's


def when(frames):
    return ending.clock(frames) if frames else "-"


def row(c, x, y, w, label, value, size=17):
    value = str(value)
    c.mid(x, y, 24, label, size, DIM, 0, "l", w - ui.width(value, size, 1) - 8)
    c.mid(x + w, y, 24, value, size, INK, 1, "r")


def rows(c, x, y, step, w, lines, size=17):
    for i, (label, value) in enumerate(lines):
        row(c, x, y + i * step, w, label, value, size)


def bar(c, x, y, w, h, n, most):
    c.rect(x, y, w, h, BLACK)
    if n:
        c.rect(x, y, max(2, w * n / most), h, c.th.lit)


class Pages:
    """the four of them, for one room; end: its g["end"]"""
    def __init__(self, app, room, end):
        self.app, self.room, self.end, self.page = app, room, end, 0

    @property
    def names(self):
        return NAMES if self.room.multiworld else NAMES[:3]

    def scene(self, c, boxes):
        """the Triforce's room, darker in the boxes [(x, y, w, h, theme)]"""
        a = self.app
        if a.atlas.ending:
            c.image("end.room", (0, 0, ending.WIDE, ending.HIGH), 0, 0, W, H)
            if a.players:
                x, y, w, h = ending.LINK
                c.image("me.end", (0, self.end["mail"] * h, w, h), *[int(v * SCALE) for v in ending.LINK])
            x, y, w, h = ending.TRIFORCE
            c.image("end.triforce", (0, 0, w, h), *[int(v * SCALE) for v in ending.TRIFORCE])
        for x, y, w, h, th in boxes:
            c.rect(x - 2, y - 2, w + 4, h + 4, th.edge)
            if a.atlas.ending:
                c.image("end.dark", [int(v / SCALE) for v in (x, y, w, h)], x, y, w, h)
            else:
                c.rect(x, y, w, h, BLACK)

    def draw(self, c, done, leave=None):
        """leave: ends the game that has just been beaten, where it still runs"""
        n = self.names[self.page]
        c.th = METROID if n == "Metroid" else BOTH if n == "Players" else ZELDA
        {"Summary": self.summary, "Zelda": self.zelda, "Metroid": self.metroid, "Players": self.players}[n](c)
        each = (400 if leave else 500) // len(self.names)
        for i, name in enumerate(self.names):
            c.th = METROID if name == "Metroid" else ZELDA
            c.chip("end:%d" % i, 12 + i * each, 434, each - 6, 38, name, i == self.page)
            c.hit("end:%d" % i, 12 + i * each, 434, each - 6, 38, lambda i=i: self.go(i))
            c.ring("end:%d" % i, 12 + i * each, 434, each - 6, 38)
        c.th = ZELDA
        if leave:
            c.button("done", 412, 434, 76, 38, "Done", done, size=16)
            c.button("leave", 494, 434, 134, 38, "End game", leave, kind="main", size=16)
        else:
            c.button("done", 512, 434, 116, 38, "Done", done, kind="main", size=16)

    def go(self, i):
        self.page, self.app.dirty = i % len(self.names), True

    def summary(self, c):
        e, r = self.end, self.room
        z, s = e["z.time"], e["s.time"]
        self.scene(c, ((10, 10, 620, 90, ZELDA), (10, 175, 190, 250, ZELDA), (440, 175, 190, 250, METROID)))
        c.mid(28, 14, 28, "Game complete", 22, GOLD, 1)
        c.mid(28, 41, 20, r.seed.get("hash", ""), 14, INK, 1, "l", 330)
        c.mid(28, 60, 20, ", ".join(w["name"] for w in r.worlds), 14, DIM, 0, "l", 330)
        c.mid(28, 78, 18, time.strftime("%B %d, %Y", time.localtime(e["at"])).replace(" 0", " "), 12, DIM)
        c.mid(612, 14, 42, ending.clock(z + s), 36, INK, 1, "r")
        c.mid(612, 56, 20, "total time in both games", 14, DIM, 0, "r")
        c.rect(372, 82, 240, 8, METROID.lit)
        c.rect(372, 82, 240 * z / max(1, z + s), 8, ZELDA.lit)
        for x, c.th, name, lines in (
                (22, ZELDA, "Zelda", (
                    ("Time", ending.clock(z)), ("Places", e["places"][0]), ("Deaths", e["deaths"]),
                    ("Fairies", e["fairies"]), ("Bonks", e["bonks"]), ("Save & quit", e["quits"]),
                    ("In menus", ending.clock(e["z.menus"])))),
                (452, METROID, "Metroid", (
                    ("Time", ending.clock(s)), ("Places", e["places"][1]), ("Missiles", e["missiles"]),
                    ("Supers", e["supers"]), ("Power bombs", e["pbs"]), ("Bombs", e["bombs"]), ("Doors", e["doors"])))):
            c.mid(x, 182, 28, name, 19, c.th.lit, 1)
            rows(c, x, 215, 29, 166, lines, 16)

    def title(self, c, name, right, size=22, color=INK):
        self.scene(c, (FULL + (c.th,),))
        c.mid(28, 17, 30, name, 22, c.th.lit, 1)
        c.mid(612, 17, 30, right, size, color, int(size > 16), "r")

    def zelda(self, c):
        e = self.end
        self.title(c, "Zelda", ending.clock(e["z.time"]))
        rows(c, 28, 62, 44, 280, (
            ("First sword at", when(e["sword"])), ("Boots at", when(e["boots"])), ("Flute at", when(e["flute"])),
            ("Mirror at", when(e["mirror"])), ("Time in menus", ending.clock(e["z.menus"])),
            ("Places checked", e["places"][0]), ("Switches to Metroid", e["to_sm"]),
            ("Chests to GT big key", e["gtkey"] or "-")))
        rows(c, 340, 62, 30, 272, (("Deaths", e["deaths"]), ("Fairy revivals", e["fairies"]), ("Bonks", e["bonks"]),
                                   ("Save and quits", e["quits"])))
        c.mid(340, 200, 24, "Bosses beaten with", 15, c.th.lit, 1)
        beaten = [e["boss%d" % i] for i in range(5)]
        for i, name in enumerate(SWORDS):
            row(c, 340, 228 + i * 37, 272, name, beaten[i], 16)
            bar(c, 340, 253 + i * 37, 272, 5, beaten[i], max(beaten))

    def metroid(self, c):
        e = self.end
        self.title(c, "Metroid", ending.clock(e["s.time"]))
        c.mid(28, 52, 24, "Time in each area", 15, c.th.lit, 1)
        most = max(e[k] for _, k in AREAS)
        for i, (name, k) in enumerate(AREAS):
            row(c, 28, 80 + i * 42, 280, name, ending.clock(e[k]))
            bar(c, 28, 107 + i * 42, 280, 6, e[k], most)
        rows(c, 28, 346, 32, 280, (("Places checked", e["places"][1]), ("Switches to Zelda", e["to_z3"])))
        c.mid(340, 52, 24, "Shots fired", 15, c.th.lit, 1)
        rows(c, 340, 80, 30, 272, (("Charged shots", e["charged"]), ("Special beam attacks", e["sbas"]),
                                   ("Missiles", e["missiles"]), ("Super Missiles", e["supers"]),
                                   ("Power Bombs", e["pbs"]), ("Bombs", e["bombs"])))
        c.mid(340, 274, 24, "Doors", 15, c.th.lit, 1)
        rows(c, 340, 302, 30, 272, (("Doors taken", e["doors"]), ("Time in doors", ending.clock(e["indoors"])),
                                    ("Lining up doors", ending.clock(e["aligning"]))))

    def players(self, c):
        from .app import STATES
        from .net import ITEM_FOUND
        r, a = self.room, self.app
        found = [(e["from"], e["to"]) for e in list(r.events.values())
                 if e["type"] == ITEM_FOUND and e["from"] != e["to"]]
        got, sent = sum(t == r.world for _, t in found), sum(f == r.world for f, _ in found)
        self.title(c, "Players", "%d items exchanged" % (got + sent), 15, DIM)
        order = sorted(r.worlds, key=lambda w: w["world"] != r.world)

        def draw(i, x, y, w):
            p = order[i]
            me = p["world"] == r.world
            word, color = ("Finished in " + ending.clock(self.end["z.time"] + self.end["s.time"]), GOLD) if me else \
                STATES.get(p["state"], ("", DIM))
            c.th = ZELDA
            c.plate(x, y, w, 74, c.th.panel)
            c.mid(x + 16, y + 8, 28, p["name"] + (" (you)" if me else ""), 19, INK, 1, "l", w - 260)
            c.mid(x + 16, y + 40, 24, word, 15, color)
            c.mid(x + w - 16, y + 8, 28, "sent %d, received %d" % (sent, got) if me else
                  "found %d of yours" % found.count((p["world"], r.world)), 16, INK, 1, "r")
            if not me:
                c.mid(x + w - 16, y + 40, 24, "you found %d of theirs" % found.count((r.world, p["world"])), 15, DIM, 0,
                      "r")
        few = len(order) < 4
        a.screen.list(c, "end", 58, 246 if few else 360, len(order), 82, draw, 28, 584)
        if few:
            c.para(28, 334, 584, "The others can go on playing. What you found for them has been sent, and this page "
                   "follows them until you close it.", 15, DIM)
