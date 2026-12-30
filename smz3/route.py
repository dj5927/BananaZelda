"""The way to a treasure of Super Metroid's, room by room, and how far along it the player gets with what they have."""
import ast
import heapq
import json
import os

from . import game, logic, ways

with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "rooms.json"), encoding="utf-8") as _f:
    ROOMS = {int(k, 16): v for k, v in json.load(_f).items()}
LATER = 5000                    # squares: a way with something in it one can't do is this much longer for each
RIDE, WARP = 4, 40              # and what an elevator and a warp count for
CAPS = {"red": "RedDoors", "green": "Super", "yellow": "UsePB"}
OPEN = {0x05, 0x10, 0x32, 0x4C}  # the doors a new game has open already
ZELDA = "zelda"                 # the one place all that lies between the warps is here
_rules, _wants = {}, {}
_links, _parts, _homes = {}, {}, {}


def _index():
    for room, r in ROOMS.items():
        here = ["%d" % n for n in range(len(r["d"]))] + ["i" + k for k in r["i"]]
        names_, rules = ways.WAYS.get(room, (" ".join(here), {}))
        for part, points in enumerate(names_.split("|")):
            for p in points.split():
                _parts[room, p] = part
        _links[room] = {(int(k[0]), int(k[1])): v for k, v in rules.items() if v != "False"}
        for k in r["i"]:
            _homes[int(k)] = room, "i" + k


def home(i):
    """a treasure's point, or None for one of Zelda's"""
    if not _links:
        _index()
    return _homes.get(i)


def spot(room, point):
    """a door's or a treasure's square in its room; None for a door that is only a way in"""
    r = ROOMS[room]
    at = r["i"][point[1:]] if point[0] == "i" else r["d"][int(point)][1:3]
    return tuple(at) if at[0] >= 0 else None


def squares(room, a, b):
    """from one square of a room to another, by the squares a body can pass between; where something is in between (an
    elevator's platform, blocks to break), through it, but never out of the room"""
    r = ROOMS[room]
    w, h, links = r["w"], r["h"], r["l"]
    a, b = ((min(max(x, 0), w - 1), min(max(y, 0), h - 1)) for x, y in (a, b))
    right = lambda x, y: links[y] >> x & 1
    down = lambda x, y: links[h + y] >> x & 1
    used = lambda x, y: right(x, y) or down(x, y) or x and right(x - 1, y) or y and down(x, y - 1)
    back, best, todo, n = {}, {a: 0}, [(0, 0, a, None)], 0
    while b not in back:
        cost, _, at, last = heapq.heappop(todo)
        if at in back:
            continue
        back[at], (x, y) = last, at
        for q, on in (((x + 1, y), right(x, y)), ((x - 1, y), x and right(x - 1, y)),
                      ((x, y + 1), down(x, y)), ((x, y - 1), y and down(x, y - 1))):
            if 0 <= q[0] < w and 0 <= q[1] < h and q not in back:
                far = cost + (1 if on else 50 if used(*q) else 200)
                if far < best.get(q, 1e9):
                    best[q], n = far, n + 1         # (n: of two as good the first, as they were found)
                    heapq.heappush(todo, (far, n, q, at))
    out = [b]
    while back[out[-1]]:
        out.append(back[out[-1]])
    return out[::-1]


class Route:
    """what holds for one player just now. state: logic.State with what they have; flags: the bytes at where.FLAGS,
    or nothing"""
    def __init__(self, state, flags=b""):
        if not _links:
            _index()
        self.state, self.flags, self.known = state, flags, {}

    def ok(self, rule):
        if rule == "True":
            return True
        if rule not in self.known:
            if rule not in _rules:
                _rules[rule] = logic._code(rule)
            self.known[rule] = bool(self.state.ask(_rules[rule]))
        return self.known[rule]

    def _door(self, room, n):
        """what it takes to open a door from inside this room: rules"""
        _, _, _, _, _, cap, bit, kind, card = ROOMS[room]["d"][n]
        if (room, n) in ways.SHUT:
            return None
        if card and self.state["Keysanity"]:
            return [card]
        at = 0x88 + (bit >> 3)
        if not cap or bit in OPEN or at < len(self.flags) and self.flags[at] >> (bit & 7) & 1:
            return []
        if cap in CAPS:
            return [CAPS[cap]]
        if room in ways.AFTER and kind == 0:
            rule, (area, flag), _ = ways.AFTER[room]
            return [] if len(self.flags) > area and self.flags[area] & flag else [rule]
        return []

    def _air(self, room):
        """what being in the room takes"""
        return ways.WARM.get(room, ways.HOT) if ROOMS[room]["hot"] else ways.WET.get(room, "True")

    def out(self, at):
        """from a point of a room, or ZELDA, on: (the next, squares, the rules it takes)"""
        if at == ZELDA:
            return [((room, "0"), WARP, [rule]) for room, rule in ways.ENDS.items()]
        room, point = at
        found, here, part = [], spot(room, point), _parts.get(at)
        links, air = _links[room], self._air(room)
        r = ROOMS[room]
        for other in ["%d" % n for n in range(len(r["d"]))] + ["i" + k for k in r["i"]]:
            there = _parts.get((room, other))
            if other == point or there is None or part is None:
                continue
            rule = "True" if there == part else links.get((part, there))
            if rule and rule != ("False", "False"):
                a, b = here or spot(room, other) or (0, 0), spot(room, other) or here or (0, 0)
                far = abs(a[0] - b[0]) + abs(a[1] - b[1]) + 0.3
                found.append(((room, other), far, [x for x in (rule, air) if x != "True"]))
        if point[0] != "i":
            n = int(point)
            to = r["d"][n][0]
            if to:
                rules = self._door(room, n)
                if rules is not None:
                    lift = r["a"] != ROOMS[to]["a"]
                    found.append(((to, self._other(room, n)), RIDE if lift else 0.7, rules))
            if room in ways.ENDS:
                found.append((ZELDA, WARP, [ways.ENDS[room]]))
        return found

    def _other(self, room, n):
        """the door one comes out of"""
        to, _, _, x, y = ROOMS[room]["d"][n][:5]
        doors = [(k, d) for k, d in enumerate(ROOMS[to]["d"]) if d[0] == room]
        if not doors:                   # a drop: by the door that is nearest
            doors = list(enumerate(ROOMS[to]["d"]))
        return "%d" % min(doors, key=lambda kd: abs(kd[1][1] - x) + abs(kd[1][2] - y))[0]

    def reach(self, starts):
        """all the points one gets to from these"""
        seen, todo = set(starts), list(starts)
        while todo:
            for to, _, rules in self.out(todo.pop()):
                if to not in seen and all(map(self.ok, rules)):
                    seen.add(to)
                    todo.append(to)
        return seen

    def missing(self, rules):
        """what one lacks for these, in words: the least of it"""
        need = []
        for rule in rules:
            if not self.ok(rule):
                need += [n for n in self._need(ast.parse(rule[self.state.n] if isinstance(rule, tuple) else rule,
                                                         mode="eval").body) or () if n not in need]
        return need

    def _need(self, t):
        """the least that makes this part of a rule hold, as names; None: nothing does"""
        if isinstance(t, ast.BoolOp):
            each = [self._need(v) for v in t.values]
            if isinstance(t.op, ast.And):
                return None if None in each else list(dict.fromkeys(n for e in each for n in e))
            return min((e for e in each if e is not None), key=lambda e: (sum(map(_weight, e)), len(e)), default=None)
        if isinstance(t, ast.IfExp):
            return self._need(t.body if self._need(t.test) == [] else t.orelse)
        if isinstance(t, ast.Compare):
            left, right = t.left, t.comparators[0]
            have, want = self.state[left.id], right.value if isinstance(right, ast.Constant) else self.state[right.id]
            return [] if have >= want else ["%s %d" % (left.id, want)]
        if isinstance(t, ast.Call):
            what, k = t.func.id, t.args[0].value
            if self.state[what](k):
                return []
            if what == "Get":
                a, b = logic.REGIONS[logic.HOME[k]][1], logic.REGIONS[logic.HOME[k]][2][k]
            elif what == "Enter":
                a, b = logic.REGIONS[k][1], "True"
            else:
                return [k]
            out = [self._need(ast.parse(x[self.state.n] if isinstance(x, tuple) else x, mode="eval").body)
                   for x in (a, b)]
            return None if None in out else list(dict.fromkeys(out[0] + out[1]))
        if isinstance(t, ast.Constant):
            return [] if t.value else None
        if t.id in logic.WORDS:
            word = logic.WORDS[t.id]
            return self._need(ast.parse(word[self.state.n] if isinstance(word, tuple) else word, mode="eval").body)
        return [] if self.state[t.id] else [t.id]

    def find(self, starts, target):
        """the way to a treasure's point, with as little in it as can be that one can't do yet, then the shortest:
        [(point, the rules to get on to the next)], or None. starts: {point: how far off it is}"""
        best, back, todo = {}, {}, []
        for at, far in starts.items():
            best[at] = far
            heapq.heappush(todo, (far, at if at == ZELDA else "%d %s" % at, at))
        done = set()
        while todo:
            cost, _, at = heapq.heappop(todo)
            if at in done:
                continue
            done.add(at)
            if at == target:
                break
            for to, far, rules in self.out(at):
                lack = [x for x in rules if not self.ok(x)]
                far += cost + (LATER * self._price(tuple(lack)) if lack else 0)
                if to not in done and far < best.get(to, 1e9):
                    best[to], back[to] = far, (at, rules)
                    heapq.heappush(todo, (far, to if to == ZELDA else "%d %s" % to, to))
        if target not in done:
            return None
        out = [(target, [])]
        while out[-1][0] in back:
            out.append(back[out[-1][0]])
        return out[::-1]

    def _price(self, rules):
        if rules not in self.known:
            self.known[rules] = max(1, sum(map(_weight, self.missing(rules))))
        return self.known[rules]

    def start(self, room, square):
        """for find(): the points nearest to a square of a room, and those one can walk to from there"""
        found = {}
        for (r, point), part in _parts.items():
            if r == room:
                at = spot(room, point)
                if at:
                    found[r, point] = abs(at[0] - square[0]) + abs(at[1] - square[1])
        near = _parts[min(found, key=lambda k: (found[k], k[1]))] if found else None
        return {k: far for k, far in found.items() if _parts[k] == near}


class Leg:
    """what of a way lies on one map. area: None in Zelda's worlds; cells: the squares of the area's map one goes
    through; stop: which of them one gets no further than, or None, and mark, about where what is in the way lies;
    free: whether one gets here at all; room, to: where it leaves the map, and the room it comes to (0: Zelda's
    worlds), or None, None at its end"""
    def __init__(self, area, free):
        self.area, self.free, self.cells = area, free, []
        self.stop = self.mark = self.room = self.to = None


def legs(route, way, room=0, square=None):
    """-> (the Legs of a way that find() found, what is missing where it stops, in words, or None).
    room, square: where the player is, in Super Metroid"""
    out, lack = [], None
    here = room and tuple(square)
    if here and way[1:] and way[0][0][0] == way[1][0][0] == room and not \
            [x for x in way[0][1] if not route.ok(x)]:
        way = way[1:]                               # (straight to the first way out)
    for k, (at, rules) in enumerate(way):
        last = way[k - 1][0] if k else None
        area = None if at == ZELDA else ROOMS[at[0]]["a"]
        if not out or area != out[-1].area:
            if out:
                out[-1].room, out[-1].to = (None if last == ZELDA else last[0]), (0 if at == ZELDA else at[0])
            out.append(Leg(area, lack is None))
        leg = out[-1]
        if at != ZELDA:
            r = ROOMS[at[0]]
            to = spot(*at)
            path = [to] if to else []
            if last not in (None, ZELDA) and last[0] != at[0]:      # through a door, to where it lets one out
                x, y = ROOMS[last[0]]["d"][int(last[1])][3:5]
                here, room = (min(max(x, 0), r["w"] - 1), min(max(y, 0), r["h"] - 1)), at[0]
            if here and at[0] == room:              # from where they stand, or the last point in this room
                path = squares(room, here, to) if to else [here]
            here, room = path[-1] if path else None, at[0]
            if leg.stop is not None and leg.mark is None:       # (what is in the way there is somewhere between)
                leg.mark = leg.stop + (len(path) if last != ZELDA and last[0] == at[0] else 0) // 2
            leg.cells += [q for q in ((r["x"] + x, r["y"] + y) for x, y in path) if q != (leg.cells or [None])[-1]]
        if lack is None:
            bad = [x for x in rules if not route.ok(x)]
            if bad:
                lack, leg.stop = words(route.missing(bad)), max(0, len(leg.cells) - 1)
                if at != ZELDA and route._air(at[0]) in bad:
                    leg.mark = leg.stop             # (not a step into the heat)
    for leg in out:
        if leg.stop is not None:
            leg.mark = min(len(leg.cells) - 1, leg.stop if leg.mark is None else leg.mark)
    return out, lack


def _weight(name):
    """how much one would rather look for something else: many tanks, and what is not Metroid's, are far"""
    word, _, n = name.partition(" ")
    return int(n or 1) if word in ("Energy", "Tokens") else 1 if word in WORDS else 3


# what the rules' names are called on the panel
WORDS = {"PowerBomb": "Power Bombs", "Missile": "Missiles", "Super": "Super Missiles", "Morph": "Morph Ball",
         "Bombs": "Bombs", "SpeedBooster": "Speed Booster", "HiJump": "Hi-Jump Boots", "SpaceJump": "Space Jump",
         "ScrewAttack": "Screw Attack", "SpringBall": "Spring Ball", "Varia": "Varia Suit", "Gravity": "Gravity Suit",
         "Grapple": "Grappling Beam", "Ice": "Ice Beam", "Wave": "Wave Beam", "Plasma": "Plasma Beam",
         "Charge": "Charge Beam", "TwoPowerBombs": "10 Power Bombs"}


def words(need):
    """what one lacks, as a list in a sentence"""
    out = []
    for name in need:
        word, _, n = name.partition(" ")
        if word == "Energy":
            out.append("%s Energy Tank%s" % (n, "s" * (n != "1")))
        elif word == "Tokens":
            out.append("%s bosses beaten" % n)
        elif word.startswith("Card"):
            out.append(game.ITEMS[0xD0 + logic.CARDS.index(word)])
        else:
            out.append(WORDS.get(word, word))
    return ", ".join(out[:-1]) + (" and " if out[1:] else "") + out[-1] if out else ""
