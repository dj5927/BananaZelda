#!/usr/bin/env python3
"""What Banana OS's Store needs, in store/: the release's zip, the catalog's entry with its pictures, and the texts.
python3 tools/store.py [--github OWNER/REPO] [--name "PUBLIC NAME"]      (nothing is sent anywhere)"""
import argparse
import datetime
import hashlib
import json
import os
import re
import zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "store")
ID = "bananasmz3"
p = argparse.ArgumentParser()
p.add_argument("--github", default="studleylemon/BananaSMZ3")
p.add_argument("--name", default="studleylemon")
a = p.parse_args()
read = lambda *n: open(os.path.join(ROOT, *n), encoding="utf-8").read()
version, today = read("VERSION").strip(), datetime.date.today()
assert re.fullmatch(r"\d+\.\d+\.\d+", version), version

MIT = read("THIRD_PARTY.md")
MIT = "MIT License\n\nCopyright (c) %d %s\n\n%s" % (today.year, a.name, MIT[MIT.index("Permission is hereby"):].strip() + "\n")
files = {"LICENSE": MIT.encode()}
for name in ("VERSION", "launch.sh", "README.md", "THIRD_PARTY.md", "icon.png"):
    files[name] = open(os.path.join(ROOT, name), "rb").read()
for folder, dirs, names in os.walk(os.path.join(ROOT, "smz3")):
    dirs[:] = sorted(d for d in dirs if d != "__pycache__")
    for name in sorted(names):
        path = os.path.join(folder, name)
        if not name.startswith("."):
            files[os.path.relpath(path, ROOT)] = open(path, "rb").read()

os.makedirs(OUT, exist_ok=True)
asset = "BananaSMZ3-%s.zip" % version
with zipfile.ZipFile(os.path.join(OUT, asset), "w", zipfile.ZIP_DEFLATED) as z:
    for name, data in files.items():
        i = zipfile.ZipInfo("%s/%s" % (ID, name), (today.year, today.month, today.day, 0, 0, 0))
        i.create_system, i.compress_type = 3, zipfile.ZIP_DEFLATED
        i.external_attr = (0o100755 if name.endswith(".sh") else 0o100644) << 16
        z.writestr(i, data)

entry = {
    "id": ID, "name": "BananaSMZ3", "tile": "BananaSMZ3", "kind": "app", "developer": a.name, "genre": "Randomizer",
    "players": "1+", "releasedate": today.strftime("%Y%m%dT000000"), "accent": "#7a4bd0",
    "summary": "[Community] SMZ3 multiworld through samus.link: the game on top, tracker, maps and controls below.",
    "description": (
        "[Community] Play SMZ3, the Super Metroid and A Link to the Past combo randomizer, alone or in a multiworld with "
        "others, with no computer. Make a seed with samus.link's options or join one with a code; the app builds the game "
        "from your own two ROMs and starts it on the top screen. The touch screen has live maps that follow you, what you "
        "can reach with your items, pins, an item tracker, activity and messages, the spoiler log, save states, rewind, "
        "fast forward, shaders and hotkeys you can change. No games are included: put your own Super Metroid (Japan, USA) "
        "and Zelda no Densetsu: Kamigami no Triforce (Japan, 1.0) in roms/snes on the card. Games, saves and settings are "
        "in the card's smz3 folder and stay there when the app is removed. Needs Wi-Fi to make, join and share seeds. An "
        "unofficial client: not made by samus.link or Nintendo. Made by %s for the RG DS (free software, MIT); the Store "
        "follows its releases." % a.name),
    "icon": "apps/%s/icon.png" % ID,
    "screenshots": ["apps/%s/screen-%s.png" % (ID, n) for n in ("top", "bottom", "activity")],
    "devices": ["rgds"], "requires": {"bananaos": "0.8.1"},
    "release": {"github": a.github, "tag_prefix": "v", "asset": "BananaSMZ3-{version}.zip"},
    "package": {"root": ID, "dest": "/storage/.config/rocknixds/" + ID, "check": "smz3/__main__.py",
                "executable": ["launch.sh"], "version_file": "VERSION", "version_match": "([0-9]+\\.[0-9]+\\.[0-9]+)"},
    "menu": {"system": ID, "folder": "/storage/.config/rocknixds/apps/" + ID, "entry": "BananaSMZ3.sh",
             "launch": "launch.sh", "ports": False, "media": {"image": "icon.png"}}}
with open(os.path.join(OUT, "catalog-entry.json"), "w", encoding="utf-8") as f:
    f.write(json.dumps(entry, indent=1, ensure_ascii=False) + "\n")
print(asset, len(files), "files", hashlib.sha256(open(os.path.join(OUT, asset), "rb").read()).hexdigest())
