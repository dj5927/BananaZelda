"""MSU-1 music: the packs in the card's smz3/music, what is in them, and lending one to a game.
A pack is a folder of name-NUMBER.pcm files with SMZ3's numbers: Zelda's from 1, Metroid's from 101."""
import os
import re
import shutil
import struct
import tempfile
import zlib

FOLDER = "music"
ZELDA, METROID = range(1, 60), range(101, 141)
CREDITS = 99
CODE = b"\xad\x02\x20\xc9\x53\x2d"      # how the game looks for the sound chip; seeds before 11.3.2 don't
TABLE = 0x3F60                          # in the save RAM: which tracks there are, noted once for a save
_TRACK = re.compile(r"(.+)-(\d{1,3})\.pcm$", re.I)


class Pack:
    def __init__(self, key, name):
        self.key, self.name = key, name     # key: its folder and its files' name, as the settings keep it
        self.tracks = {}                    # number -> path
        self.bad = 0                        # files that aren't MSU-1 sound

    @property
    def zelda(self):
        return sum(n in ZELDA for n in self.tracks)

    @property
    def metroid(self):
        return sum(n in METROID for n in self.tracks)

    def says(self):
        z, s = self.zelda, self.metroid
        out = "Zelda and Metroid: %d and %d tracks" % (z, s) if z and s else "Only Zelda: %d tracks" % z if z else \
            "Only Metroid: %d tracks" % s if s else "No tracks SMZ3 plays"
        if any(n > 142 for n in self.tracks):
            out += ", other numbers than SMZ3's"
        return out + (", %d damaged" % self.bad if self.bad else "")


def label(key):
    """a pack's name: its folder's, or its files' where it has none"""
    folder, _, stem = key.rpartition("/")
    return folder.split("/")[-1] or stem


def sound(path):
    """whether the console can play it"""
    try:
        with open(path, "rb") as f:
            return f.read(4) == b"MSU1" and os.path.getsize(path) > 8
    except OSError:
        return False


def packs(folder):
    """-> (the packs by name, how many zips lie there still packed)"""
    out, zips = {}, 0
    for base, dirs, files in os.walk(folder):
        inside = os.path.relpath(base, folder)
        inside = "" if inside == "." else inside.replace(os.sep, "/")
        dirs[:] = sorted(d for d in dirs if not d.startswith((".", "__MACOSX"))) if inside.count("/") < 2 else []
        for f in sorted(files):
            if f.startswith("."):           # (a Mac's own, beside each file it copies)
                continue
            zips += f.lower().endswith((".zip", ".7z", ".rar"))
            m = _TRACK.match(f)
            if not m or not 0 < int(m.group(2)) < 256:
                continue
            key = inside + "/" + m.group(1)
            p = out.setdefault(key, Pack(key, label(key)))
            path = os.path.join(base, f)
            if sound(path):
                p.tracks[int(m.group(2))] = path
            else:
                p.bad += 1
    names = [p.name for p in out.values()]
    for p in out.values():
        if names.count(p.name) > 1:         # two in one folder, or two folders of one name
            p.name = p.key.strip("/").replace("/", ", ")
    return sorted(out.values(), key=lambda p: p.name.lower()), zips


def table(tracks):
    """the game's own note of the tracks there are: a bit each, Zelda's 1-64, then Metroid's from 101"""
    out = bytearray(32)
    for n in tracks:
        if 1 <= n <= 64:
            out[n - 1 >> 3] |= 1 << (n - 1 & 7)
        elif 101 <= n <= 142:
            out[16 + (n - 101 >> 3)] |= 1 << (n - 101 & 7)
    return bytes(out)


def spot():
    return os.path.join(tempfile.gettempdir(), "bananasmz3-music")


def clear():
    shutil.rmtree(spot(), ignore_errors=True)       # (links go, what they lead to stays)


def knows(rom):
    """whether this seed can play packs"""
    with open(rom, "rb") as f:
        return CODE in f.read()


def lend(rom, pack):
    """-> the ROM to start: a copy in memory with the pack's tracks beside it under its name. The emulator goes by names,
    and so do the saves: this way neither the card's pack nor the saves are touched."""
    clear()
    os.makedirs(spot())
    stem = os.path.join(spot(), os.path.splitext(os.path.basename(rom))[0])
    shutil.copyfile(rom, stem + ".sfc")
    with open(stem + ".msu", "wb"):
        pass
    for n, path in pack.tracks.items():
        os.symlink(os.path.abspath(path), "%s-%d.pcm" % (stem, n))
    return stem + ".sfc"


class Tuner:
    """Keeps the game's note of the tracks right. The game makes it once for a save, so after another pack was chosen, or
    a state from before was loaded, it would be silent where a track is gone and leave out what is new."""
    def __init__(self, tracks):
        self.want, self.seen = table(tracks), None

    def look(self, emu):
        now = emu.read_sram(TABLE, 32)
        if now != self.want and now == self.seen:       # (twice the same: the game isn't at it just now)
            emu.write_sram(TABLE, self.want)
            now = None
        self.seen = now


# ---- states from before the music ------------------------------------------
# The emulator won't load a state made without the sound chip once a pack gives the game one: its block is missing at the
# end. An idle one is put there; the state as it was is kept beside, in "before music".

CHIP = {14: b"MSU:000099:" + bytes.fromhex(        # by the emulator's version of its states
    "0000000a00000000000000000000000000000000000000ffffffff0000000000010000000000000000000000000000000000000000000000000000"
    "00000000000000000000000000000000000000b6db6d620000000000000000000000000000000001")}


def _unzip(d):
    """RetroArch's own packing of a file, or the file as it is"""
    if d[:6] != b"#RZIPv":
        return d
    if d[6:8] != b"\x01#":
        raise ValueError("packed another way")
    size, at, out = struct.unpack_from("<Q", d, 12)[0], 20, []
    while at + 4 <= len(d):
        n = struct.unpack_from("<I", d, at)[0]
        out.append(zlib.decompress(d[at + 4:at + 4 + n]))
        at += 4 + n
    out = b"".join(out)
    if len(out) != size:
        raise ValueError("cut short")
    return out


def _blocks(core):
    """the names of the emulator's blocks, and where they end"""
    if core[:9] != b"#!s9xsnp:" or core[13:14] != b"\n":
        raise ValueError("another emulator's")
    at, out = 14, []
    while at < len(core):
        head = core[at:at + 11]
        if len(head) < 11 or head[3:4] != b":":
            if not core[at:].strip(b"\0"):
                break
            raise ValueError("blocks")
        n = struct.unpack(">I", head[6:10])[0] if head[4:5] == b"-" else int(head[4:10])
        out.append(head[:3])
        at += 11 + n
    if at > len(core):
        raise ValueError("cut short")
    return out, at


def with_chip(d):
    """a state file -> the same with the sound chip's block, or None when it has one"""
    d = _unzip(d)
    if d[:8] != b"RASTATE\x01":
        raise ValueError("another kind of state")
    at, out, core = 8, [d[:8]], False
    while at + 8 <= len(d):
        name, n = d[at:at + 4], struct.unpack_from("<I", d, at + 4)[0]
        body = d[at + 8:at + 8 + n]
        if len(body) != n:
            raise ValueError("cut short")
        if name == b"MEM ":
            names, end = _blocks(body)
            if b"MSU" in names:
                return None
            body, core = body[:end] + CHIP[int(body[9:13])], True
        out.append(name + struct.pack("<I", len(body)) + body + bytes(-len(body) % 8))
        at += 8 + (n + 7 & ~7)
        if name == b"END ":
            break
    if not core:
        raise ValueError("no game in it")
    return b"".join(out)


def ready_states(folder, stem):
    """gives this game's states the chip's block where they lack it -> how many couldn't get it"""
    base, bad = os.path.join(folder, "states"), 0
    keep = os.path.join(base, "before music")
    for end in [".state"] + [".state%d" % n for n in range(1, 10)] + [".state.auto"]:
        path = os.path.join(base, stem + end)
        try:
            with open(path, "rb") as f:
                d = f.read()
        except OSError:
            continue
        try:
            new = with_chip(d)
        except (ValueError, KeyError, struct.error, zlib.error) as e:
            print("music:", stem + end, e)
            bad += 1
            continue
        if new is None:
            continue
        when = os.path.getmtime(path)
        os.makedirs(keep, exist_ok=True)
        shutil.copy2(path, os.path.join(keep, stem + end))
        with open(path + ".new", "wb") as f:
            f.write(new)
            f.flush()
            os.fsync(f.fileno())
        os.utime(path + ".new", (when, when))
        os.replace(path + ".new", path)
    return bad
