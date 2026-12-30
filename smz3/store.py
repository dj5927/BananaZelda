"""Settings and the player's games, kept in one JSON file on the card."""
import json
import os
import threading

from . import hotkeys

DEFAULTS = {
    "name": "", "link": "", "samus": "", "heart_color": "red", "heart_beep": "half", "quick_swap": False,
    "energy_beep": True, "spinjumps": False,
    "shader": "", "last_shader": "", "ff_speed": 0, "ff_hold": True, "rewind": True, "resume": True, "integer": False,
    "music": "", "music_m": None, "music_ways": {}, "top_messages": False, "fanfare": True, "voyage": True, "tools": True, "menu_music": 2, "traps": True, "bosses": True, "map_zoom": False, "map_close": 2.0, "map_show": 1,
    "last_options": {}}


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

    def game_folder(self, guid):
        p = os.path.join(self.folder, "games", guid)
        os.makedirs(p, exist_ok=True)
        return p
