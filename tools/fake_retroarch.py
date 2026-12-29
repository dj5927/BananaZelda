#!/usr/bin/env python3
"""Stands in for RetroArch on a computer: the same stdin commands, and behind them a toy game that
keeps SMZ3's multiworld mailbox, finds an item now and then, and can be saved, loaded and rewound.
    fake_retroarch.py [--find SECONDS] [--script FILE] ROM CONFIG
--script: a file read as it grows, one command a line: find LOCATION ITEM WORLD | game z3|sm |
poke ADDRESS BYTES | outdoors AREA X Y | room ROOM X Y | samus AREA CELLX CELLY"""
import argparse
import os
import re
import select
import struct
import sys
import time
import zlib

p = argparse.ArgumentParser()
p.add_argument("--find", type=float, default=0)
p.add_argument("--script")
p.add_argument("rom")
p.add_argument("cfg")
a = p.parse_args()
rom = open(a.rom, "rb").read()
cfg = dict(re.findall(r'^(\w+) = "(.*)"$', open(a.cfg).read(), re.M))
srm = os.path.join(cfg["savefile_directory"], os.path.splitext(os.path.basename(a.rom))[0] + ".srm")
state = os.path.join(cfg["savestate_directory"], os.path.splitext(os.path.basename(a.rom))[0] + ".state")
wram, sram = bytearray(0x20000), bytearray(0x8000)
if os.path.exists(srm):
    sram[:] = open(srm, "rb").read()
ids = re.search(rb"([0-9a-f]{32})([0-9a-f]{32})", rom)
W = lambda m, at: struct.unpack_from("<H", m, at)[0]
P = lambda m, at, v: struct.pack_into("<H", m, at, v & 0xFFFF)
history, slot, paused, held, fast = [], 0, False, 0.0, False


def boot():
    if ids and bytes(sram[0x46B0:0x46F0]) != ids.group(0):
        sram[0x4000:0x5400] = bytes(0x1400)
        sram[0x46B0:0x46F0] = ids.group(0)
        at = ids.start() - 0x10
        P(sram, 0x46A0, W(rom, at))
    P(sram, 0x33FE, 0)
    P(sram, 0x03E1, 0x55AA)         # (the save is made)
    P(wram, 0xF36C - 0, 0)
    wram[0xF36C] = 24
    P(wram, 0x09C4, 99)
    P(sram, 0x3922, 99)


SIMPLE = {0x0A: 0x42, 0x07: 0x45, 0x08: 0x46, 0x0F: 0x47, 0x10: 0x48, 0x11: 0x49, 0x12: 0x4A, 0x09: 0x4B, 0x21: 0x4D,
          0x1D: 0x4E, 0x15: 0x50, 0x18: 0x51, 0x19: 0x52, 0x4B: 0x55, 0x1E: 0x56, 0x1F: 0x57}
SM = {0xB2: 1, 0xB3: 2, 0xB4: 4, 0xB5: 8, 0xB6: 0x20, 0xB7: 0x100, 0xB8: 0x200, 0xB9: 0x1000, 0xBA: 0x2000,
      0xB0: 0x4000, 0xB1: 0x8000}
BEAM = {0xBD: 1, 0xBC: 2, 0xBE: 4, 0xBF: 8, 0xBB: 0x1000}
COUNT = {0xC0: (0x3922, 100), 0xC2: (0x3926, 5), 0xC3: (0x392A, 5), 0xC4: (0x392E, 5), 0xC1: (0x3932, 100)}


def give(item):
    if item in SIMPLE:
        wram[0xF300 + SIMPLE[item]] = 1
    elif item == 0x0B:
        wram[0xF340], wram[0xF38E] = 2, wram[0xF38E] | 0x80
    elif item == 0x58:
        wram[0xF38E] |= 0x40
    elif item in (0x5E, 0x5F, 0x60, 0x61):
        wram[{0x5E: 0xF359, 0x5F: 0xF35A, 0x60: 0xF35B, 0x61: 0xF354}[item]] += 1
    elif item in SM:
        P(sram, 0x3902, W(sram, 0x3902) | SM[item])
    elif item in BEAM:
        P(sram, 0x3906, W(sram, 0x3906) | BEAM[item])
    elif item in COUNT:
        at, n = COUNT[item]
        P(sram, at, W(sram, at) + n)


def find(loc, item, world):
    if loc >= 256:
        index = (loc - 256) * 8 + 0x8000
    else:
        index = loc * 8
        sram[0x20C0 + (loc >> 3)] |= 1 << (loc & 7)
    if world == W(sram, 0x46A0):
        give(item)
        return
    n = W(sram, 0x4682)
    struct.pack_into("<HHH", sram, 0x4700 + n * 8, world, item, index)
    P(sram, 0x4682, n + 1)


def stand(how, where, x, y):
    P(sram, 0x33FE, 0xFFFF if how == "samus" else 0)
    if how == "samus":
        P(wram, 0x0998, 8)
        wram[0x079F], wram[0x07A1], wram[0x07A3] = where, x, y - 1
        P(wram, 0x0AF6, 128), P(wram, 0x0AFA, 128)
        return
    wram[0x10], wram[0x11], wram[0x1B] = 7 if how == "room" else 9, 0, how == "room"
    wram[0xA0 if how == "room" else 0x8A] = where & 255
    if how == "room":
        wram[0xA1] = where >> 8
        x, y = x + (where & 15) * 512, y + (where >> 4) * 512
    P(wram, 0x22, x), P(wram, 0x20, y)


def cell(addr):
    if 0x7E0000 <= addr < 0x800000:
        return wram, addr - 0x7E0000
    if 0x1000000 <= addr < 0x1008000:
        return sram, addr - 0x1000000
    return None, 0


def command(line):
    global slot, paused, held, fast
    w = line.split()
    if not w:
        return True
    if w[0] == "READ_CORE_MEMORY":
        m, at = cell(int(w[1], 16))
        data = " ".join("%02X" % b for b in m[at:at + int(w[2])]) if m is not None else "-1 no descriptor"
        print("READ_CORE_MEMORY %x %s" % (int(w[1], 16), data), flush=True)
    elif w[0] == "WRITE_CORE_MEMORY":
        m, at = cell(int(w[1], 16))
        data = bytes(int(x, 16) for x in w[2:])
        if m is not None:
            m[at:at + len(data)] = data
        print("WRITE_CORE_MEMORY %x %s" % (int(w[1], 16), len(data) if m is not None else -1), flush=True)
    elif w[0] == "SAVE_STATE":
        open(state + (str(slot) if slot else ""), "wb").write(zlib.compress(bytes(wram + sram), 1))
    elif w[0] == "LOAD_STATE_SLOT":
        try:
            d = zlib.decompress(open(state + (w[1] if w[1] != "0" else ""), "rb").read())
            wram[:], sram[:] = d[:0x20000], d[0x20000:]
        except OSError:
            print("no state " + w[1], file=sys.stderr)
    elif w[0] in ("STATE_SLOT_PLUS", "STATE_SLOT_MINUS"):
        slot += 1 if w[0].endswith("PLUS") else -1
    elif w[0] == "PAUSE_TOGGLE":
        paused = not paused
    elif w[0] == "REWIND":
        held = time.monotonic() + 0.05
    elif w[0] == "RESET":
        boot()
    elif w[0] == "QUIT":
        return False
    if w[0] not in ("READ_CORE_MEMORY", "WRITE_CORE_MEMORY", "REWIND"):
        print(line, file=sys.stderr, flush=True)
    return True


time.sleep(0.5)
boot()
script = None
last_find = last_take = last_snap = time.monotonic()
finds = 0
buf = b""
os.set_blocking(0, False)
go = True
while go:
    if select.select([0], [], [], 0.02)[0]:
        d = os.read(0, 65536)
        if not d:
            break
        buf += d
        *lines, buf = buf.split(b"\n")
        for l in lines:
            go = command(l.decode()) and go
    now = time.monotonic()
    if paused:
        continue
    if held > now:
        if history:
            w, s = history.pop()
            wram[:], sram[:] = w, s
        continue
    if now - last_snap > 0.1:
        last_snap = now
        history.append((bytes(wram), bytes(sram)))
        del history[:-600]
    if now - last_take > 0.15 and W(sram, 0x4600) != W(sram, 0x4602):
        last_take = now
        n = W(sram, 0x4600)
        give(W(sram, 0x4000 + n * 4 + 2))
        P(sram, 0x4600, n + 1)
    if a.script:
        if script is None and os.path.exists(a.script):
            script = open(a.script)
        for l in iter(script.readline, "") if script else ():
            c = l.split()
            if c and c[0] == "find":
                find(*(int(x, 0) for x in c[1:4]))
            elif c and c[0] == "game":
                P(sram, 0x33FE, 0 if c[1] == "z3" else 0xFFFF)
                P(wram, 0x0998, 0 if c[1] == "z3" else 8)
            elif c and c[0] == "poke":
                m, at = cell(int(c[1], 16))
                m[at:at + len(c) - 2] = bytes(int(x, 16) for x in c[2:])
            elif c and c[0] in ("outdoors", "room", "samus"):
                stand(c[0], *(int(x, 0) for x in c[1:4]))
    if a.find and now - last_find > a.find:
        last_find = now
        finds += 1
        find((finds * 7) % 90, (0xB4, 0x0A, 0xB9, 0x12, 0xC0, 0x5E, 0xC2, 0x4B, 0xB2, 0x0B)[finds % 10],
             (finds + 1) % 2 if finds % 3 else W(sram, 0x46A0))
open(srm, "wb").write(sram)
