"""The tutorial: goes through the lower screen before the game starts. It shows the pages themselves with one thing at a
time in the light, so it has just what this seed has: no hints in a race, no players for one who plays alone."""

import collections

from . import ui
from .ui import GOLD, INK, H, W

Step = collections.namedtuple("Step", "title text at page view gear low")    # at: boxes, and keys, of what is in the light;
# low: where the words end, which one sees through then
PAGE = 0, 50, W, 376            # what is between a page's top and the tabs
MAP = 12, 92, 616, 264
SHADE, GLASS = 8, 6             # of the "dusk" pictures: over all else, and behind words to see through


def steps(s):
    """s: the RoomScreen -> what there is to tell of its seed"""
    r, a = s.room, s.app
    race, multi = r.race, r.multiworld
    names = [s.PAGES[i] for i in s.tabs]
    out = []

    def add(title, text, *at, page=0, view=None, gear=False, low=None):
        out.append(Step(title, text, at, page, view, gear, low))
    add("The tabs", "The lower screen has %d pages: %s and %s. Tap one to go there. Play is the one to keep open while you "
        "play." % (len(names), ", ".join(names[:-1]), names[-1]), "tab:")
    add("Where you are", "This line names the place you are in, and tells what you just found." + (
        " The dot is green while items reach your friends. Tap the line to read how the connection is." if multi else ""),
        "status", "end")
    add("Two games", "Turns from Zelda's map to Metroid's and back. The map does it by itself when you go through a warp.", "game")
    add("Places", "Tap here to pick a dungeon, a cave or an area, and see its map wherever you are.", "places")
    add("What the map shows", "Pick which spots are marked: all of them, those left, those you have, or none." + (
        "" if race else " Reachable marks what you can get with the items you have now."), "show")
    add("Follow", "Keeps the map on you as you go. If you looked somewhere else, tap it to come back.", "follow")
    add("Zoom", "Makes the map larger or smaller. Close up on Zelda's world, every door has a button that shows what is "
        "inside; there two fingers or the slider take you closer still.", "zoom")
    add("The map", "Drag it to look around, and tap a mark to read what it is. Tags on stairs and doors lead to the next "
        "map. The numbered rings are the warps between the games." + (
            " In Zelda's dark rooms it stays dark until you have a light." if race else
            " Tap an item of Metroid's, and Route shows the way there."), MAP)
    if not race:
        add("The eye", "Open, it shows which item lies at each spot. That is a spoiler, so it is shut until you tap it.", "eye")
        add("Save states", "The arrows pick a slot. The disk saves the game to it at once, and the folder goes back to what "
            "is there.", (12, 362, 310, 60))
        add("Speed", ("Hold the first to go back in time. " if a.settings["rewind"] else
                      "The first goes back in time. It is off now: Emulator, under the gear, turns it on. ") +
            ("Hold the second to go faster" if a.settings["ff_hold"] else "The second goes faster until you tap it again") +
            ", and the third pauses.", (328, 362, 204, 60))
        add("Screenshot", "The camera takes a picture of both screens.", (538, 362, 64, 60))
        add("More room", "The arrow puts these buttons away, so that the map is larger. Tap it again to have them back.", "tools")
    add("Items", "Zelda and Metroid show what you have: tap an item to read its name. Summary counts what is found, and "
        "Checks lists every spot by area." + (" Keys has the keys of each dungeon." if s.keysanity else ""),
        "view:", page=1, view=0)
    add("Activity", "Lists every item as it is found, yours and your friends'. Send a message writes to everyone." if multi else
        "Lists every item as you find it.", PAGE, "tab:2", page=2, low=420)
    if not race:
        add("Hints", "Get a hint tells %s, without saying what is there. Show the spoiler lists where every item is." % (
            "who should look where next" if multi else "you where to look next"), "hint", "show", page=3)
    if multi:
        add("Players", "Shows who is connected, and how many items went back and forth. Its button shows the code "
            "others join with.", PAGE, "tab:4", page=4, low=356)
    add("The gear", "Opens the settings: " + (
        "the shader, sprites and sound. Race seed lists what is turned off." if race else
        "the shader, hotkeys, sprites and sound.") + " Reset and Close the game are here too." + (
            " Save in the game before you close it." if not a.resumes else ""), "gear")
    add("The settings", "Tap the gear again to go back to the map. That is all: have fun!", (0, 50, W, 376), gear=True, low=232)
    return out


def light(hits, at):
    """-> the boxes around what a step is about, one for each of its keys; none if it isn't there"""
    out = []
    for k in at:
        if isinstance(k, tuple):
            out.append(k)
            continue
        boxes = [h["box"] for h in hits if (h["key"].startswith(k) if k.endswith(":") else h["key"] == k)]
        if boxes:
            out.append(around(boxes))
    return out


def around(boxes):
    x, y = min(b[0] for b in boxes), min(b[1] for b in boxes)
    return x, y, max(b[0] + b[2] for b in boxes) - x, max(b[1] + b[3] for b in boxes) - y


def shade(boxes):
    """-> the boxes that make up the rest of the screen"""
    out, edges = [], sorted({0, H} | {v for _, y, _, h in boxes for v in (y, y + h)})
    for top, end in zip(edges, edges[1:]):
        x = 0
        for a, w in sorted((b[0], b[2]) for b in boxes if b[1] <= top and end <= b[1] + b[3]) + [(W, 0)]:
            if a > x:
                out.append((x, top, a - x, end - top))
            x = max(x, a + w)
    return out


def draw(c, step, n, many, go, close):
    """over the page, which is on c already: only the tutorial's own buttons work"""
    boxes = light(c.hits, step.at)
    for z in (c.hits, c.pans, c.areas):
        del z[:]
    lines = ui.wrap(step.text, 17, 0, W - 72)
    high = 112 + 23 * len(lines)
    x, y, w, h = around(boxes) if boxes else (0, 0, 0, 0)
    top = y + h + 12 if y + h + 12 + high <= H - 6 else y - 12 - high if y - 12 - high >= 6 else H - 6 - high
    if step.low:
        top = step.low - high
    last, at = n + 1 == many, top + high - 58
    buttons = [("tour:next", 452, 160, "Done" if last else "Next", close if last else lambda: go(1), "main")]
    if n:
        buttons.append(("tour:back", 284, 160, "Back", lambda: go(-1), "plain"))
    if not last:
        buttons.append(("tour:close", 28, 160, "Close", close, "plain"))
    focus, pressed = c.focus, c.pressed

    def over(c):
        for box in shade(boxes):
            c.image("dusk", (0, 120 * SHADE, 160, 120), *box)
        for x, y, w, h in boxes:
            for a, b, k, m in ((x, y, w, 3), (x, y + h - 3, w, 3), (x, y, 3, h), (x + w - 3, y, 3, h)):
                c.rect(a, b, k, m, GOLD)
        c.th = ui.BOTH
        if step.low:
            c.image("dusk", (0, 120 * GLASS, 160, 120), 12, top, W - 24, high)
            for a, b, k, m in ((12, top, W - 24, 2), (12, top + high - 2, W - 24, 2), (12, top, 2, high), (W - 14, top, 2, high)):
                c.rect(a, b, k, m, c.th.edge)
        else:
            c.frame(12, top, W - 24, high)
        c.menu(36, top + 18, step.title, "g")
        c.mid(W - 36, top + 14, 26, "%d of %d" % (n + 1, many), 14, ui.DIM, 0, "r")
        c.para(36, top + 46, W - 72, step.text, 17, INK)
        had = c.focus, c.pressed
        c.focus, c.pressed = focus, pressed
        for key, a, k, name, fn, kind in buttons:
            c.button(key, a, at, k, 44, name, fn, kind=kind)
        c.focus, c.pressed = had
    c.on_top(over)
    for key, a, k, _, fn, _ in buttons:
        c.hit(key, a, at, k, 44, fn)
