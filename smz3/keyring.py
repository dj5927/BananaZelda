"""The page of keys, for a seed with keysanity: a ring of them for each of Hyrule's dungeons, and Zebes' keycards in the
colours of the areas they open."""
from . import game, icons, logic, ui
from .ui import BLACK, DARK, DIM, FAINT, GOLD, INK, METROID, W
from .voyage import AREAS

# the dungeons of each world: (what the rules call it, its name, how many small keys it has)
LIGHT = (("HC", "Hyrule Castle", 1), ("CT", "Castle Tower", 2), ("EP", "Eastern Palace", 0), ("DP", "Desert Palace", 1),
         ("TH", "Tower of Hera", 1))
DARKER = (("PD", "Palace of Darkness", 6), ("SP", "Swamp Palace", 1), ("SW", "Skull Woods", 3), ("TT", "Thieves' Town", 1),
          ("IP", "Ice Palace", 2), ("MM", "Misery Mire", 3), ("TR", "Turtle Rock", 4), ("GT", "Ganon's Tower", 4))
BIG = {d for d, _ in game.DUNGEONS}
SMALL = sum(n for _, _, n in LIGHT + DARKER)
ZONES = ("Crateria", "Brinstar", "Norfair", "Lower Norfair", "Wrecked Ship", "Maridia")
LEVELS = "Level 1", "Level 2", "Boss"
WIDE, HIGH, STEP = 72, 72, 75.5         # a dungeon's cell, and from one to the next
SKULL = ".#####.", "#######", "#..#..#", "#..#..#", "###.###", ".#####.", ".#.#.#."
EVERY, LASTS = 1.4, .45                 # seconds from one glint to the next, and how long it takes


def small(room):
    """{dungeon: how many of its small keys they have found so far, used ones too}"""
    if not room.rules or not room.counted:
        return {}
    got = logic.inventory(room.rules, *room.counted)
    return {d: min(n, got.get("Key" + d, 0)) for d, _, n in LIGHT + DARKER}


def draw(c, room, hyrule, tell, told, now, animate):
    """tell(key, text): one was tapped; told: what is told now, (key, text)"""
    have = (room.items or {}).get("have", {})
    big, few, cards = have.get("bigkeys", ()), small(room), have.get("cards", 0)
    shiny = []                          # what they have: (kind, x, y)
    c.th = hyrule
    c.frame(6, 48, W - 12, 184, "Dungeon keys", "%d of %d big, %d of %d small" % (
        len(big), len(BIG), sum(few.values()), SMALL), True)
    for y, row, th in ((78, LIGHT, ui.ZELDA), (153, DARKER, DARK)):
        c.th = th
        for i, (d, name, n) in enumerate(row):
            x, key = round(18 + i * STEP), "key:" + d
            _dungeon(c, x, y, d, n, few.get(d, 0), d in big, c.pressed == key or told[1] and told[0] == key)
            if d in big or d not in BIG and few.get(d):
                shiny.append(("key", x + 20, y + 5))
            words = [("big key" if d in big else "no big key yet")] if d in BIG else []
            words += ["%d of %d small key%s" % (few.get(d, 0), n, "s" * (n > 1))] if n else []
            c.hit(key, x, y, WIDE, HIGH, lambda k=key, t=name + "\n" + ", ".join(words): tell(k, t))
            c.ring(key, x, y, WIDE, HIGH)
    # beside the light world's five: what was tapped, else which signs mean what
    c.th = hyrule
    x = round(18 + 5 * STEP)
    c.rect(x, 78, 620 - x, HIGH, c.th.edge, 6)
    c.rect(x + 2, 80, 616 - x, HIGH - 4, BLACK, 5)
    text = told[1] if told[1] and told[0][:4] in ("key:", "card") else ""
    lines = [l for part in text.split("\n") for l in ui.wrap(part, 14, 0, 596 - x)][:3] if text else ()
    if lines:
        for i, line in enumerate(lines):
            c.mid(x + (620 - x) / 2, 114 - 10 * len(lines) + i * 20, 20, line, 15 if not i else 14, GOLD if not i else INK,
                  int(not i), "c")
    else:
        c.menu(x + (620 - x) / 2, 105, "Tap a key", "d", "c")
    c.th = METROID
    c.frame(6, 236, W - 12, 188, "Keycards", "%d of %d" % (bin(cards).count("1"), len(game.CARDS)), True)
    for i, zone in enumerate(ZONES):
        x, (wall, lamp) = 18 + i * 101, AREAS[zone]
        there = [(k, game.CARDS.index("%s %s" % (zone, l))) for k, l in enumerate(LEVELS) if "%s %s" % (zone, l) in game.CARDS]
        every = all(cards >> n & 1 for _, n in there)
        c.mid(x + 48, 264, 18, {"Lower Norfair": "L. Norfair", "Wrecked Ship": "Wr. Ship"}.get(zone, zone), 14,
              lamp if any(cards >> n & 1 for _, n in there) else DIM, 1, "c")
        c.rect(x, 283, 97, 3, lamp if every else wall, 1)
        for k, n in there:
            y, on, key = 290 + k * 43, cards >> n & 1, "card:%d" % n
            _card(c, x, y, k, on, wall, lamp, c.pressed == key or told[1] and told[0] == key)
            if on:
                shiny.append(("card", x, y))
            c.hit(key, x, y, 97, 40, lambda k=key, t="%s\n%s, %s" % (
                zone, "boss keycard" if k == 2 else "keycard level %d" % (k + 1), "found" if on else "not found"): tell(k, t))
            c.ring(key, x, y, 97, 40)
    if shiny:
        c.on_top(lambda c: _glint(c, shiny, now(), animate))


def _dungeon(c, x, y, d, n, got, big, lit):
    """a cell: its big key, or a small one where it has none, its letters, and its small keys"""
    has, all_ = big or d not in BIG and got, (big or d not in BIG) and got == n
    edge = INK if lit else GOLD if all_ else c.th.lit if has or got else c.th.line
    c.rect(x, y, WIDE, HIGH, edge, 6)
    c.rect(x + 2, y + 2, WIDE - 4, HIGH - 4, ("#6B4A10", "#2A1C06") if has else (c.th.back_low, BLACK), 5)
    icon = "bigkey" if d in BIG else "key"
    c.image("icons", icons.source(icon, bool(has)), x + 20, y + 5, 32, 32)
    c.mid(x + WIDE / 2, y + 38, 18, d, 16, INK if has else c.th.lit if got else FAINT, 1, "c")
    step = min(12, 62 // max(1, n))
    for i in range(n):                          # each a little key of its own
        a, b, ink = round(x + WIDE / 2 - n * step / 2 + i * step + (step - 7) / 2), y + 57, GOLD if i < got else "#46505A"
        c.rect(a, b, 7, 6, ink, 1)
        c.rect(a + 2, b + 2, 3, 2, BLACK)
        c.rect(a + 3, b + 6, 2, 5, ink)
        c.rect(a + 5, b + 8, 2, 1, ink)


def _card(c, x, y, k, on, wall, lamp, lit):
    """a keycard with its stripe and chip, in its area's colour; the slot for it while it isn't there"""
    boss = k == 2
    c.rect(x, y, 97, 40, INK if lit else lamp if on else METROID.line, 5)
    if on:
        c.rect(x + 2, y + 2, 93, 36, (lamp, wall), 4)
        c.rect(x + 2, y + 7, 93, 7, BLACK)
        c.rect(x + 10, y + 20, 15, 12, BLACK, 2)
        c.rect(x + 11, y + 21, 13, 10, "#FFD95A", 2)
        c.rect(x + 11, y + 25, 13, 1, "#8A6210")
        c.rect(x + 17, y + 21, 1, 10, "#8A6210")
    else:
        c.rect(x + 2, y + 2, 93, 36, (BLACK, METROID.back_low), 4)
        c.rect(x + 10, y + 26, 15, 2, METROID.line)
    ink = BLACK if on else FAINT
    if boss:
        for j, line in enumerate(SKULL):
            for i, v in enumerate(line):
                if v == "#":
                    c.rect(x + 40 + i * 2, y + 19 + j * 2, 2, 2, "#FFFFFF" if on else ink)
        c.mid(x + 88, y + 17, 20, "Boss", 13, "#FFFFFF" if on else ink, 1, "r")
    else:
        c.mid(x + 88, y + 16, 21, str(k + 1), 20, "#FFFFFF" if on else ink, 1, "r")
        for i in range(k + 1):
            c.rect(x + 60 - i * 9, y + 23, 6, 8, "#FFFFFF" if on else ink, 1)


def _glint(c, shiny, now, animate):
    """one after the other catches the light"""
    n, t = divmod(now, EVERY)
    if t >= LASTS:
        return animate(EVERY - t)
    kind, x, y = shiny[int(n) * 7 % len(shiny) if len(shiny) % 7 else int(n) % len(shiny)]
    k = t / LASTS
    if kind == "card":
        at = round(x + 3 + 82 * k)
        c.rect(at, y + 2, 3, 36, "#FFFFFF")
        c.rect(at + 6, y + 2, 2, 36, "#FFFFFF")
    else:
        r = round(9 * (1 - abs(2 * k - 1)))
        c.rect(x + 24 - r, y + 4, 2 * r + 1, 1, "#FFFFFF")
        c.rect(x + 24, y + 4 - r, 1, 2 * r + 1, "#FFFFFF")
        c.rect(x + 23, y + 3, 3, 3, "#FFFFFF")
    animate()
