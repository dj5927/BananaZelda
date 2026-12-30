"""Builds the SMZ3 ROM from the player's own two games and samus.link's patches.

A port of the site's own patcher (tewtal/SMZ3Randomizer, WebRandomizer/ClientApp/
src/game/*.js, MIT, (c) 2020 Thomas Backmark), step for step."""
import gzip
import hashlib
import os
import re
import struct
import zipfile
import zlib

SM_MD5 = "21f3e98df4780ee1c667b84e57d88675"
Z3_MD5 = "03a63945398191337e896e5771f77173"
SM_SIZE, Z3_SIZE = 0x300000, 0x100000
EXTS = (".sfc", ".smc", ".zip")

HEART_COLORS = {"red": (0x24, (0x18, 0x00)), "yellow": (0x28, (0xBC, 0x02)),
                "blue": (0x2C, (0xC9, 0x69)), "green": (0x3C, (0x04, 0x17))}
HEART_BEEPS = {"off": 0x00, "double": 0x10, "normal": 0x20, "half": 0x40, "quarter": 0x80}


class RomError(Exception):
    pass


# ---- finding the two games -------------------------------------------------

def _identify(data):
    if len(data) % 0x8000 == 512:
        data = data[512:]
    want = {SM_SIZE: ("sm", SM_MD5), Z3_SIZE: ("z3", Z3_MD5)}.get(len(data))
    if want and hashlib.md5(data).hexdigest() == want[1]:
        return want[0], data
    return None, None


def _plausible(size):
    return size in (SM_SIZE, SM_SIZE + 512, Z3_SIZE, Z3_SIZE + 512)


def read_game(path, member=None):
    """-> ('sm' | 'z3' | None, the ROM without a copier header)"""
    if member:
        with zipfile.ZipFile(path) as z:
            return _identify(z.read(member))
    with open(path, "rb") as f:
        return _identify(f.read())


def find_games(folders, known=None, progress=None, tell=None):
    """Looks through folders (and theirs) for the two games by checksum.
    -> {'sm': [path, member or None], 'z3': [...]}. known: a previous answer, tried first; tell: called with
    what is found so far, each time, also when
    the long look begins"""
    found = {}
    for which, where in (known or {}).items():
        try:
            if read_game(*where)[0] == which:
                found[which] = list(where)
        except (OSError, KeyError, zipfile.BadZipFile, zlib.error, RuntimeError, TypeError):
            pass
    if len(found) == 2:
        return found
    if tell:
        tell(dict(found))
    names = []
    seen = set()
    for folder in folders:
        for base, dirs, files in os.walk(folder):
            dirs[:] = sorted(d for d in dirs if not d.startswith("."))
            real = os.path.realpath(base)
            if real in seen:
                dirs[:] = []
                continue
            seen.add(real)
            names += [os.path.join(base, f) for f in files
                      if f.lower().endswith(EXTS) and not f.startswith(".")]
    # the likely names first: a big collection of zips isn't read end to end
    likely = re.compile(r"metroid|zelda|link|kamigami|triforce|alttp|lttp|\bsm\b|z3", re.I)
    names.sort(key=lambda p: (not likely.search(os.path.basename(p)), p.lower()))
    for i, path in enumerate(names):
        if progress:
            progress(i, len(names))
        try:
            if path.lower().endswith(".zip"):
                with zipfile.ZipFile(path) as z:
                    for info in z.infolist():
                        if _plausible(info.file_size):
                            which, _ = _identify(z.read(info))
                            if which and which not in found:
                                found[which] = [path, info.filename]
                                if tell:
                                    tell(dict(found))
            elif _plausible(os.path.getsize(path)):
                which, _ = read_game(path)
                if which and which not in found:
                    found[which] = [path, None]
                    if tell:
                        tell(dict(found))
        except (OSError, zipfile.BadZipFile, zlib.error, RuntimeError, NotImplementedError):
            continue
        if len(found) == 2:
            break
    return found


# ---- patching --------------------------------------------------------------

def pc(addr):
    """SNES address -> offset in the combo ROM (ExHiROM)"""
    return (0x400000 if addr < 0x800000 else 0) | (addr & 0x3FFFFF)


def _put(rom, at, data):
    if at < 0 or at + len(data) > len(rom):
        raise RomError("A patch writes outside the ROM")
    rom[at:at + len(data)] = data


def merge(sm, z3):
    rom = bytearray(0x600000)
    for i in range(0x40):
        at = i * 0x10000
        lo = sm[(i + 0x40) * 0x8000:(i + 0x41) * 0x8000]
        hi = sm[i * 0x8000:(i + 1) * 0x8000]
        rom[at:at + len(lo)] = lo
        rom[at + 0x8000:at + 0x8000 + len(hi)] = hi
    for i in range(0x20):
        at = 0x400000 + i * 0x10000 + 0x8000
        rom[at:at + 0x8000] = z3[i * 0x8000:(i + 1) * 0x8000]
    return rom


def gunzip(data):
    return gzip.decompress(data) if data[:2] == b"\x1f\x8b" else data


def apply_ips(rom, patch):
    if patch[:5] != b"PATCH":
        raise RomError("The base patch is damaged")
    at = 5
    while at + 3 < len(patch):
        dest = int.from_bytes(patch[at:at + 3], "big")
        size = int.from_bytes(patch[at + 3:at + 5], "big")
        at += 5
        if size:
            _put(rom, dest, patch[at:at + size])
            at += size
        else:
            _put(rom, dest, patch[at + 2:at + 3] * int.from_bytes(patch[at:at + 2], "big"))
            at += 3


def apply_seed(rom, patch):
    at = 0
    while at < len(patch):
        if at + 6 > len(patch):
            raise RomError("The seed's patch is damaged")
        dest, size = struct.unpack_from("<IH", patch, at)
        at += 6
        if at + size > len(patch):
            raise RomError("The seed's patch is damaged")
        _put(rom, dest, patch[at:at + size])
        at += size


# RDC sprites: (addresses, length, entries, spacing between entries)
_LINK = [((0x108000,), 0x7000), ((0x1BD308,), 4 * 30), ((0x1BEDF5,), 4)]
_LOADER = (0x0, 0x24, 0x4F, 0x73, 0x9E, 0xC2, 0xED, 0x111, 0x139)
_SAMUS = [((a,), 0x8000) for a in (0x440000, 0x450000, 0x460000, 0x470000, 0x480000, 0x490000, 0x4A0000,
                                   0x4B0000, 0x540000, 0x550000, 0x560000, 0x570000, 0x580000)]
_SAMUS += [((0x590000,), 0x7880), ((0x5A0000,), 0x3F60), ((0x5A4000,), 0x3F60), ((0x9A9A00,), 0x3C0),
           ((0xB6DA00,), 0x600), ((0xB6D900,), 0x20), ((0xB6D980,), 0x20), ((0x9B9402,), 30),
           ((0x9B9522,), 30), ((0x9B9802,), 30)]
_SAMUS += [((a,), 30, 9, _LOADER) for a in (0x8DDB6D, 0x8DDCD3, 0x8DDE39)]
_SAMUS += [((a,), 30, 16, 0x22) for a in (0x8DE468, 0x8DE694, 0x8DE8C0)]
_SAMUS += [((a,), 30, 8, 0x20) for a in (0x9B9822, 0x9B9922, 0x9B9A22)]
_SAMUS += [((a,), 30, 4, 0x20) for a in (0x9B9B22, 0x9B9D22, 0x9B9F22, 0x9B9BA2, 0x9B9DA2, 0x9B9FA2,
                                         0x9B9C22, 0x9B9E22, 0x9BA022, 0x9B9CA2, 0x9B9EA2, 0x9BA0A2)]
_SAMUS += [((0x9B96C2,), 30, 6, 0x20), ((0x9BA122,), 30, 9, 0x20), ((0x9BA242,), 30, 10, 0x20),
           ((0x9BA3A2, 0x8CE56B), 30), ((0x9BA382,), 30), ((0x9BA3C0, 0x9BA3C6), 6), ((0x82E52C,), 2),
           ((0x8EE5E2,), 30), ((0x8CE68B,), 30), ((0x8DD6C2,), 30, 16, 0x24), ((0xA2A5A0,), 28),
           ((0x8DCA54,), 2, 14, 0x6)]
_BLOCKS = {1: ("link", _LINK), 4: ("samus", _SAMUS)}


def parse_rdc(data):
    """-> ({'link' or 'samus': block bytes}, author)"""
    data = gunzip(data)
    if data[:18] != b"RETRODATACONTAINER" or data[18] != 1:
        raise RomError("That sprite file isn't one this app reads")
    n, = struct.unpack_from("<I", data, 19)
    at = 23
    blocks = {}
    for _ in range(n):
        kind, offset = struct.unpack_from("<II", data, at)
        at += 8
        if kind in _BLOCKS:
            blocks[_BLOCKS[kind][0]] = data[offset:]
    end = data.index(b"\0", at)
    return blocks, data[at:end].decode("utf-8", "replace")


def _big_text(ch):
    if ch == " ":
        return 0x7F, 0x7F
    if ch.isdigit():
        return 0x60 + int(ch), 0x70 + int(ch)
    i = ord(ch) - 65
    return (0x20 + i, 0x30 + i) if i < 16 else (0x40 + i - 16, 0x50 + i - 16)


def apply_sprite(rom, which, data):
    blocks, author = parse_rdc(data)
    if which in blocks:
        block, at = blocks[which], 0
        for entry in {"link": _LINK, "samus": _SAMUS}[which]:
            addrs, size = entry[:2]
            count, spacing = entry[2:] if len(entry) > 2 else (1, 0)
            for a in addrs:
                for i in range(count):
                    step = spacing[i] if isinstance(spacing, tuple) else spacing * i
                    _put(rom, pc(a + step), block[at + i * size:at + (i + 1) * size])
            at += size * count
    author = author.upper()
    if not re.search("[A-Z0-9]", author):
        return
    author = re.sub(" +", " ", re.sub("[^A-Z0-9]", " ", author)).lstrip()[:30].rstrip()
    enable, tilemap = {"link": (0xF47002, 0xFD1480), "samus": (0xF47004, 0xFD1600)}[which]
    rom[pc(enable)] = 1
    pad = (32 - len(author)) >> 1
    for i, ch in enumerate(author):
        top, low = _big_text(ch)
        rom[pc(tilemap + 2 * (pad + i))] = top
        rom[pc(tilemap + 2 * (pad + i + 32))] = low


def build(sm, z3, base_ips, seed_patch, options, link=None, samus=None):
    """options: spinjumps, energy_beep, quick_swap (bools), heart_color, heart_beep;
    link, samus: sprite files' bytes, or None for the originals"""
    rom = merge(sm, z3)
    apply_ips(rom, gunzip(base_ips))
    if link:
        apply_sprite(rom, "link", link)
    if samus:
        apply_sprite(rom, "samus", samus)
    if options.get("spinjumps"):
        rom[pc(0x9B93FE)] = 1
    hud, file_select = HEART_COLORS.get(options.get("heart_color"), HEART_COLORS["red"])
    for i in range(0, 20, 2):
        rom[pc(0xDFA1E + i)] = hud
    _put(rom, pc(0x1BD6AA), bytes(file_select))
    rom[0x400033] = HEART_BEEPS.get(options.get("heart_beep"), 0x40)
    rom[0x40004B] = 1 if options.get("quick_swap") else 0
    if not options.get("energy_beep", True):
        for a in (0x90EA9B, 0x90F337, 0x91E6D5):
            rom[pc(a)] = 0x80
    apply_seed(rom, seed_patch)
    return bytes(rom)
