"""Settings and the player's games, kept in one JSON file on the card."""
import json
import os
import threading
import time

from . import hotkeys

DEFAULTS = {
    "name": "", "link": "", "samus": "", "heart_color": "red", "heart_beep": "half", "quick_swap": False,
    "energy_beep": True, "spinjumps": False,
    "shader": "", "last_shader": "", "ff_speed": 0, "ff_hold": True, "rewind": True, "resume": True, "integer": False,
    "music": "", "music_m": None, "music_ways": {}, "top_messages": False, "fanfare": True, "voyage": True, "tools": True, "menu_music": 2, "traps": True, "bosses": True, "map_zoom": False, "map_close": 2.0, "map_show": 1,
    "last_options": {}}

BINNED = "game.json"        # in the folder of a game that was deleted from the History


class Store:
    def __init__(self, folder):
        self.folder = folder
        self.path = os.path.join(folder, "companion.json")
        self.lock = threading.RLock()
        os.makedirs(folder, exist_ok=True)
        d = {}
        for p in (self.path, self.path + ".bak"):
            try:
                with open(p, encoding="utf-8") as f:
                    d = json.load(f)
                if isinstance(d, dict):
                    break
            except (OSError, ValueError):
                d = {}
        self.settings = json.loads(json.dumps(DEFAULTS))
        self.settings.update({k: v for k, v in d.get("settings", {}).items() if k in DEFAULTS})
        self.hotkeys = {a: list(c) for a, c in hotkeys.DEFAULTS.items()}
        self.hotkeys.update({a: c for a, c in d.get("hotkeys", {}).items() if a in hotkeys.DEFAULTS})
        self.roms = {}                      # the two source games, once this run has seen them itself
        self.known = d.get("roms", {})      # and where they were last: only the first place to look
        self.binned = None                  # the recycle bin, once it was looked at
        self.games = d.get("games", {})     # seed id -> what is known of it

    def save(self):
        with self.lock:
            data = json.dumps({"settings": self.settings, "hotkeys": self.hotkeys, "roms": self.known,
                               "games": self.games})        # (with indent Python would write it by itself: ten times slower)
            tmp = self.path + ".new"
            with open(tmp, "w", encoding="utf-8") as f:
                f.write(data)
                f.flush()
                os.fsync(f.fileno())
            if os.path.exists(self.path):
                os.replace(self.path, self.path + ".bak")
            os.replace(tmp, self.path)

    def save_soon(self):
        """as it is now, but nobody waits for the card"""
        threading.Thread(target=self.save, daemon=True).start()

    # the recycle bin: what is known of a game lies in its folder, beside the saves (without it samus.link wouldn't let
    # them play on)

    def put_away(self, guid):
        """a copy into the bin, as a game without its ROM. It is there as soon as it is no longer among the games"""
        now = time.time()
        g = dict(self.games[guid], binned=now)
        g.setdefault("gone", now)
        path = os.path.join(self.game_folder(guid), BINNED)
        with open(path + ".new", "w", encoding="utf-8") as f:
            f.write(json.dumps(g))
            f.flush()
            os.fsync(f.fileno())
        os.replace(path + ".new", path)
        self.binned = None

    def bin(self):
        """-> [(seed id, what is known of it)], the one deleted last first"""
        if self.binned is None:
            found, top = {}, os.path.join(self.folder, "games")
            for guid in os.listdir(top) if os.path.isdir(top) else ():
                try:
                    with open(os.path.join(top, guid, BINNED), encoding="utf-8") as f:
                        g = json.load(f)
                except (OSError, ValueError):
                    continue
                if isinstance(g, dict) and g.get("seed"):
                    found[guid] = g
            self.binned = found
        return sorted(((k, g) for k, g in self.binned.items() if k not in self.games),
                      key=lambda b: -b[1].get("binned", 0))

    def bring_back(self, guid):
        """out of the bin, if it is there"""
        g = dict(self.bin()).get(guid)
        if g:
            self.games[guid] = {k: v for k, v in g.items() if k != "binned"}
            self.save()
            self.binned.pop(guid)
            try:
                os.unlink(os.path.join(self.folder, "games", guid, BINNED))
            except OSError:
                pass
        return bool(g)

    def game_folder(self, guid):
        p = os.path.join(self.folder, "games", guid)
        os.makedirs(p, exist_ok=True)
        return p
