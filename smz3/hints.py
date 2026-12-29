"""Who should look where next: the places a player can get to now, with something in them that opens more for them or
for another. By the spoiler log and what samus.link and the running game tell of what is taken."""
import collections
import json

from . import game, logic, net

Hint = collections.namedtuple("Hint", "world place owner sure")     # a player, a location's id, whose item lies there;
#                                                                     sure: it is known that it is still there
_KINDS = {"CrystalBlue": "Crystal", "PendantNonGreen": "Pendant"}
_KEYS = {"Missile": 5, "Super": 5, "PowerBomb": 5}


def held(count):
    """items, counted by game.ITEM_KEYS' names -> what logic.State asks for"""
    c = count
    out = dict(c, Energy=c["ETank"] + c["ReserveTank"], Glove=c["ProgressiveGlove"], Mitt=c["ProgressiveGlove"] > 1,
               Sword=c["ProgressiveSword"], MasterSword=c["ProgressiveSword"] > 1, Shield=c["ProgressiveShield"],
               TwoPowerBombs=c["PowerBomb"] > 1)
    return out


def more(have, name):
    """an inventory() with one more item in it"""
    to = {"ETank": "Energy", "ReserveTank": "Energy", "ProgressiveGlove": "Glove", "ProgressiveSword": "Sword",
          "ProgressiveShield": "Shield"}.get(name, name)
    out = dict(have)
    out[to] = out.get(to, 0) + _KEYS.get(to, 1)
    out.update(Mitt=out.get("Glove", 0) > 1, MasterSword=out.get("Sword", 0) > 1,
               TwoPowerBombs=out.get("PowerBomb", 0) > 5)
    return out


def seed_of(world, state, settings):
    """a player's logic.Seed, from samus.link's worldState and settings"""
    s = logic.Seed()
    try:
        options = json.loads(settings or "{}")
    except ValueError:
        options = {}
    s.hard, s.keysanity = options.get("smlogic") == "hard", options.get("keyshuffle") == "keysanity"
    s.medallions, s.tower = tuple(state["medallions"]), state["towerCrystals"]
    s.tourian = state["tourianBossTokens"]
    s.prizes = {r: "Token" if p.startswith("Boss") else _KINDS.get(p, p)
                for r, p in zip(logic.BOSSES, state["rewards"])}
    return s


class _World:
    """a player as far as one can tell"""
    def __init__(self, seed, own, got):
        """own: location -> the item's name, for what lies there for themselves; got: what others sent them"""
        self.seed, self.own, self.got = seed, own, got
        self.can, self.have = self.reach()          # with all of their own that they can get to
        self.sure = self.can                        # and with what they have without a doubt
        self.has = set()                            # their own that is

    def prove(self, sent, ids):
        """which of these of their own they must have: they were where one only gets with it"""
        sent = {i for i in sent if i in self.can}
        self.has = {i for i in ids if sent - self.reach(lambda n: n != i)[0]} if sent else set()
        self.sure = self.reach(self.has.__contains__)[0]

    def reach(self, takes=lambda i: True):
        """takes: whether they take what lies there for them -> (locations, inventory)"""
        have, seen = collections.Counter(self.got), set()
        while True:
            can = logic.State(self.seed, held(have)).all()
            new = [i for i in can - seen if i in self.own and takes(i)]
            seen |= can
            if not new:
                return can, held(have)
            have.update(self.own[i] for i in new)

    def gain(self, name):
        return len(logic.State(self.seed, more(self.have, name)).all() - self.can)


def find(locations, spheres, states, worlds, events, me, inv=None, can=None, done=()):
    """-> the Hints, the best first. locations, spheres, states: the spoiler log's; worlds: a Room's; events: all the
    ITEM_FOUND ones; me: this player's world, with their inventory(), what they can get now and what they have"""
    items = {(l["worldId"], l["locationId"]): (l["itemWorldId"], game.ITEM_KEYS.get(l["itemId"], ""))
             for l in locations}
    names = {w["world"]: w["name"] for w in worlds}
    step = {}                                       # when samus.link's own playthrough takes it
    for n, sphere in enumerate(spheres):
        for k in sphere:
            step.setdefault(k, n)
    when = {(l["worldId"], l["locationId"]): step.get("%s (%s)" % (l["locationName"], names.get(l["worldId"])))
            for l in locations}
    taken = {(me, i) for i in done}
    got = {w: collections.Counter() for w in names}
    for e in events:
        if e["type"] != net.ITEM_FOUND or e["location"] < 0 or e["from"] not in names:
            continue                                # (-1: one sent a second time)
        i = e["location"]
        at = e["from"], (i - 0x8000) // 8 + 256 if i >= 0x8000 else i // 8
        if at in items and at not in taken or at[0] == me:
            taken.add(at)
        if e["to"] in got and e["to"] != e["from"]:
            got[e["to"]][game.ITEM_KEYS.get(e["item"], "")] += 1
    players = {}
    for w in names:
        if w not in states:
            continue
        seed = seed_of(w, states[w], next(q["settings"] for q in worlds if q["world"] == w))
        own = {i: k for (v, i), (o, k) in items.items() if v == o == w}
        seed.keys = {i: k for i, k in own.items() if "Key" in k}
        p = players[w] = _World(seed, own, got[w])
        if w == me and inv is not None:             # (of this one the game tells)
            p.have = dict(inv)
            p.can = p.sure = logic.State(seed, p.have).all() | set(can or ())
        else:
            p.prove({i for v, i in taken if v == w}, [i for i in own if when[w, i] is not None])
    gains, out = {}, []
    for (w, i), (owner, name) in items.items():
        p, q = players.get(w), players.get(owner)
        if (w, i) in taken or not name or not p or not q or i not in p.can:
            continue
        known, at = w != owner or w == me, when[w, i]
        if known:                                   # (what they found for themselves nobody is told)
            if (owner, name) not in gains:
                gains[owner, name] = q.gain(name)
            gain = gains[owner, name]
        elif at is None or i in p.has:
            continue
        else:
            gain = len(p.can - p.reach(lambda n: n != i)[0])
        if gain or at is not None:
            # first what is there and in reach for certain, then what is if they have all of their own, then that
            out.append(((not known, not gain, i not in p.sure, owner != me, 99 if at is None else at,
                         -gain, w, i), Hint(w, i, owner, known)))
    return [h for _, h in sorted(out)]
