#!/usr/bin/env python3
"""Offline STDLib-only adapter for the pinned Zelda3 source resource extractor.

Run in a private temporary directory. No packages, network, PNG files or
downloaded game assets are necessary. Base extraction uses only the supplied
verified USA cartridge.
"""
import argparse
import ast
import os
from pathlib import Path
import sys
from types import ModuleType, SimpleNamespace

ROOT = Path(__file__).resolve().parent
UPSTREAM = ROOT / "asset_tools"

def literal_dump(value, **kwargs):
    # The extractor's intermediate YAML represents ordinary Python values.
    # A private literal round trip retains numeric dictionary keys unlike JSON.
    return repr(value)

def literal_load(stream):
    return ast.literal_eval(stream.read())

def install_adapters():
    yaml = ModuleType("yaml")
    yaml.dump = literal_dump
    yaml.safe_load = literal_load
    sys.modules["yaml"] = yaml
    # Upstream imports PIL for its optional PNG workflow. The headless path
    # directly reads the two graphics streams that its verified PNG roundtrip
    # would otherwise decode and re-encode. Unexpected use fails loudly.
    pil = ModuleType("PIL")
    pil.Image = SimpleNamespace()
    sys.modules["PIL"] = pil
    sys.path.insert(0, str(UPSTREAM))

def extract(rom, workspace):
    rom = Path(rom).resolve(strict=True)
    workspace = Path(workspace).resolve(strict=True)
    os.chdir(workspace)
    install_adapters()
    import util
    util.load_rom(str(rom))
    import extract_resources
    import extract_music
    import sprite_sheets
    import compile_resources
    # Original decode_link_sprites/print_link_graphics are a lossless 4bpp
    # roundtrip of 0x7000 bytes. For clean USA, decode_font asserts that its
    # PNG encoding roundtrip is byte-identical to these 256 tiles and widths.
    def link_graphics():
        compile_resources.add_asset_uint8(
            "kLinkGraphics", util.ROM.get_bytes(0x108000, 0x7000))
    def font_graphics(lang):
        if lang != "us":
            raise ValueError("headless base requires verified USA ROM")
        return (util.ROM.get_bytes(0x8e8000, 256*16),
                util.ROM.get_bytes(0x8ecadf, 99))
    compile_resources.print_link_graphics = link_graphics
    sprite_sheets.encode_font_from_png = font_graphics
    extract_resources.make_directories()
    extract_resources.print_all_text_stuff()
    extract_music.extract_sound_data(util.ROM)
    compile_resources.main(SimpleNamespace(
        sprites_from_png=False, languages=None, print_assets_header=False))
    out = workspace.parent / "zelda3_assets.dat"
    if not out.is_file():
        raise RuntimeError("base asset pack was not generated")
    return out

if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--rom", type=Path, required=True)
    p.add_argument("--workspace", type=Path, required=True)
    a = p.parse_args()
    print("Local base asset pack:", extract(a.rom, a.workspace).stat().st_size, "bytes")
