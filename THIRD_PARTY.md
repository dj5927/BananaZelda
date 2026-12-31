# Native release resource extractor
- `native-wide/asset_tools/`: pinned snesrev/zelda3 MIT resource-extraction code at commit 45a149d8b4bb8098f53d1009f76e76e7d8b79bbf. License and provenance included. The headless adapter extracts only from user-owned local cartridges.

# Made by others
- BananaZelda is a derivative of studleylemon/BananaSMZ3 (MIT). Original copyright/attribution is retained.
- NanumGothic Regular/Bold from Google Fonts (source commit 1c96438dec81b2b5078557d91315e31fb29b9462), SIL OFL 1.1; see smz3/fonts/NanumGothic-OFL.txt.

- `smz3/data/zsm.ips.gz`, `smz3/data/zsm.v11.2.ips.gz` (the randomizer's base patches), `smz3/data/sprites.json` and
  `smz3/data/game.json` (item and location names) come from https://github.com/tewtal/SMZ3Randomizer, and
  `smz3/rom.py` is a port of its patcher, `smz3/logic.py` of its rules. MIT, below.
- The base patches include https://github.com/tewtal/alttp_sm_combo_randomizer_rom (MIT, Thomas Backmark) and code from
  the A Link to the Past randomizer (MIT, Copyright 2016, 2017 Equilateral IT).
- `smz3/data/icons.png`: the item pictures of the same base patch, with crystals, pendants and bosses drawn for this
  app. Ammo and energy tanks are not in it: they are read from your own Super Metroid on the device.
- Inter (`smz3/fonts`), SIL Open Font License 1.1: `smz3/fonts/Inter-LICENSE.txt`.
- Sprites are fetched from samus.link when chosen and belong to their authors, whose names show in the game.
- `store/catalog.json` is a copy of the catalog of https://github.com/Bananalinux/BananaLinux (MIT) with this app added.

MIT License

Copyright (c) 2020 Thomas Backmark

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
