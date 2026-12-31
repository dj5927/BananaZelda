"""Button chords, read by the companion itself: they work in the game and in the menus' way."""
BUTTONS = {305: "A", 304: "B", 307: "X", 308: "Y", 310: "L1", 311: "R1", 312: "L2", 313: "R2", 314: "Select",
           315: "Start", 316: "F", 317: "L3", 318: "R3", 544: "Up", 545: "Down", 546: "Left", 547: "Right",
           309: "Back"}
F = 316
# action, what the settings call it, its first chord
ACTIONS = [
    ("save", "Save state", (F, 311)), ("load", "Load state", (F, 310)), ("slot_up", "Next slot", (F, 547)),
    ("slot_down", "Previous slot", (F, 546)), ("rewind", "Rewind (hold)", (F, 312)),
    ("fast", "Fast forward", (F, 313)), ("shader", "LCD shader on/off", (F, 305)),
    ("shader_next", "Next shader", (F, 544)), ("pause", "Pause", (F, 304)), ("screenshot", "Screenshot", (F, 314)),
    ("fps", "FPS counter", (F, 308)), ("menu", "RetroArch menu", (F, 307)), ("panel", "Next tab", (F, 545)),
    ("reset", "Reset the game", ()), ("mute", "Mute", ()), ("slowmo", "Slow motion (hold)", ()),
    ("quit", "Close the game", (F, 315))]
# what a race leaves out: by racetime.gg's rules for SMZ3 nothing that only an emulator can do
NO_RACE = "save", "load", "slot_up", "slot_down", "rewind", "fast", "slowmo", "pause", "menu"
DEFAULTS = {a: list(c) for a, _, c in ACTIONS}
# Native Zelda uses F alone for its local menu; these legacy global
# bindings must not issue a second pause, FPS, menu or tab command.
NATIVE_DEFAULTS = {a:c for a,c in DEFAULTS.items() if a not in ("pause","fps","menu","panel")}
NAMES = {a: n for a, n, _ in ACTIONS}


def chord_name(chord):
    return " + ".join(BUTTONS.get(c, "#%d" % c) for c in chord) if chord else "Not set"


class Hotkeys:
    """feed() button events, get (action, True on press / False on release) back.

    The game uses the same buttons, so a chord with F in it only counts when F goes down before the
    others: R1 held to aim, then F + L1, is a load and not a save first. And one chord at a time: a
    finger that slips onto a neighbour while the first is held does nothing."""
    def __init__(self, bindings):
        self.bindings = bindings
        self.down = []
        self.active = {}

    def feed(self, code, pressed):
        out = []
        if pressed:
            if code not in self.down:
                self.down.append(code)
            if self.active:
                return out
            best = None
            for action, chord in self.bindings.items():
                if code == F and len(chord) > 1:
                    continue
                if chord and code in chord and all(c in self.down for c in chord) and (
                        F not in chord or self._after_f(chord)):
                    if best is None or len(chord) > len(self.bindings[best]):
                        best = action
            if best:
                self.active[best] = tuple(self.bindings[best])
                out.append((best, True))
        else:
            if code in self.down:
                self.down.remove(code)
            for action, chord in list(self.active.items()):
                if code in chord:
                    del self.active[action]
                    out.append((action, False))
        return out

    def _after_f(self, chord):
        at = self.down.index(F)
        return all(self.down.index(c) >= at for c in chord)

    def clear(self):
        out = [(a, False) for a in self.active]
        self.down, self.active = [], {}
        return out


class Capture:
    """Listens for a new chord: the buttons held when the first is let go."""
    def __init__(self):
        self.held = []
        self.chord = None

    def feed(self, code, pressed):
        if self.chord is not None or code not in BUTTONS:
            return
        if pressed:
            if code not in self.held:
                self.held.append(code)
        elif self.held:
            # F first: it is the one that keeps the others from the game
            self.chord = sorted(self.held, key=lambda c: (c != F, self.held.index(c)))
