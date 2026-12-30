"""The handheld's volume and brightness keys. Banana OS changes both by itself, also while a game runs, and writes each
press to a small file in memory for its own menu: what it was and how much there is now, in percent."""
import os

FILE = "/run/banana/osd"
LASTS = 1.6                 # seconds a change is shown


def _stamp():
    try:
        s = os.stat(FILE)
        return s.st_ino, s.st_mtime_ns
    except OSError:
        return None


class Levels:
    def __init__(self):
        self.seen = _stamp()                # (what was pressed before the app started is no news)

    def news(self):
        """-> ("volume" or "brightness", percent) once after each press, else None"""
        now = _stamp()
        if now == self.seen:
            return None
        self.seen = now
        try:
            with open(FILE) as f:
                what, percent = f.read(64).split()
            return (what, max(0, min(100, int(percent)))) if what in ("volume", "brightness") else None
        except (OSError, ValueError):
            return None
