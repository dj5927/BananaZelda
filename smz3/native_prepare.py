"""Prepare the native JP-KR package from user-owned ROMs, entirely offline."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import struct
import tempfile
import zipfile

from . import zelda_rom, native_title

USA_SHA1 = "6d4f10a8b10e10dbe624cb23cf03b88bb8252973"
USA_SHA256 = "66871d66be19ad2c34c927d6b14cd8eb6fc3181965b6e517cb361f7316009cfb"
LEGACY_PROFILE_SHA256 = "a37236df8f388a2fc7ba9a995124ef794363962c6a52455cb1cef149b6f4e765"
BASE = Path(__file__).resolve().parents[1]
NATIVE = BASE / "native-wide"

def classify(raw):
    if len(raw) not in zelda_rom.SIZES:
        return None
    if len(raw) % 0x8000 == 512:
        raw = raw[512:]
    digest = hashlib.sha256(raw).hexdigest()
    if zelda_rom.is_jpkr_layout(raw):
        return "ko", digest, raw
    if digest == USA_SHA256 and hashlib.sha1(raw).hexdigest() == USA_SHA1:
        return "us", digest, raw
    return None

def read_candidates(path):
    if path.suffix.lower() == ".zip":
        with zipfile.ZipFile(path) as archive:
            for info in archive.infolist():
                if (info.is_dir() or info.file_size not in zelda_rom.SIZES or
                        Path(info.filename).suffix.lower() not in (".sfc", ".smc")):
                    continue
                with archive.open(info) as f:
                    result = classify(f.read(max(zelda_rom.SIZES)+1))
                if result:
                    yield result
    elif path.stat().st_size in zelda_rom.SIZES:
        with path.open("rb") as f:
            result = classify(f.read(max(zelda_rom.SIZES)+1))
        if result:
            yield result

def find_roms(roots, require_usa=True):
    found = {}
    for root in roots:
        for path in zelda_rom.discover([root]):
            try:
                for match in read_candidates(path):
                    found.setdefault(match[0], match)
                    if "ko" in found and (not require_usa or "us" in found):
                        return found
            except (OSError, ValueError, RuntimeError, zipfile.BadZipFile, NotImplementedError):
                continue
    return found

def profile_digest(path):
    """Check the generated native JP-KR format; return its actual content ID."""
    try:
        if not path.is_file() or not 748 <= path.stat().st_size <= 64*1024*1024:
            return None
        zelda_rom.native_identity(path)
        return hashlib.sha256(path.read_bytes()).hexdigest()
    except (OSError, zelda_rom.RomError):
        return None

def cache_manifest(jp_sha, asset_sha):
    return {"version": 2, "rom_sha256": jp_sha,
            "usa_sha256": USA_SHA256, "asset_sha256": asset_sha}

def cached_profile(folder, jp_sha):
    path = folder/"zelda3_jpkr.dat"
    manifest = folder/"profile.json"
    try:
        if not manifest.is_file() or manifest.stat().st_size>4096:return None
        record = json.loads(manifest.read_text(encoding="utf-8"))
        digest = profile_digest(path)
        if digest and record == cache_manifest(jp_sha, digest):
            return path
    except (OSError, ValueError, TypeError):
        pass
    return None

def convert(usa, jp, directory):
    """Build and validate the selected ROM's own isolated native profile."""
    with tempfile.TemporaryDirectory(prefix="prepare-", dir=directory) as tmp:
        temp = Path(tmp)
        assets = temp / "assets"
        assets.mkdir()
        usa_path, jp_path = temp/"usa.sfc", temp/"jpkr.sfc"
        usa_path.write_bytes(usa[2])
        jp_path.write_bytes(jp[2])
        print("BananaZeldaNative: preparing base resources locally (first launch only)", flush=True)
        subprocess.run([sys.executable, "-B", str(NATIVE/"headless_extract.py"),
                        "--rom", str(usa_path), "--workspace", str(assets)], check=True)
        out = temp/"zelda3_jpkr.dat"
        subprocess.run([sys.executable, "-B", str(NATIVE/"prepare_jpkr_assets.py"),
                        "--base", str(temp/"zelda3_assets.dat"), "--jp-rom", str(jp_path),
                        "--output", str(out)], check=True)
        digest=profile_digest(out)
        if not digest:
            raise zelda_rom.RomError("Generated JP-KR profile failed structural validation")
        with out.open("r+b") as f:
            os.fsync(f.fileno())
        record=temp/"profile.json"
        with record.open("w",encoding="utf-8") as f:
            json.dump(cache_manifest(jp[1],digest),f)
            f.flush()
            os.fsync(f.fileno())
        destination = directory/"zelda3_jpkr.dat"
        # Manifest is published last; a crash cannot make incomplete data
        # valid for a different ROM. Only generated cache is replaced.
        os.replace(out, destination)
        os.replace(record, directory/"profile.json")
        return destination

def prepare(content, data, rom_dirs=()):
    content, data = Path(content), Path(data)
    roots = (content, *rom_dirs)
    found = find_roms(roots, require_usa=False)
    if "ko" not in found:
        raise zelda_rom.RomError("Missing compatible Passion Pay Japan-based Korean ROM; "
                                 "put your own 2 MiB ROM in content/ or roms/snes/")
    jp = found["ko"]
    folder = data/"prepared-v2"/jp[1]
    profile = cached_profile(folder, jp[1])
    # Backward-compatible reuse only: the known owner's previous Test8 pack
    # belongs to that particular ROM. This identity is never an admission
    # requirement, and variants are always prepared from their own bytes.
    if profile is None and jp[1] == zelda_rom.KR_SHA256:
        legacy = data/"prepared"/LEGACY_PROFILE_SHA256/"zelda3_jpkr.dat"
        profile = next((p for p in (content/"zelda3_jpkr.dat",legacy)
                        if profile_digest(p)==LEGACY_PROFILE_SHA256),None)
    if profile is None:
        found = find_roms(roots, require_usa=True)
        if "us" not in found:
            raise zelda_rom.RomError("First launch also requires the clean USA ROM (SHA1 "+USA_SHA1+
                                     "). Put your own ROM in content/ or roms/snes/")
        folder.mkdir(parents=True, exist_ok=True)
        profile = convert(found["us"], jp, folder)
    path, _ = zelda_rom.materialize(jp, data)
    print("BananaZeldaNative: verified Passion Pay layout and local native profile", flush=True)
    return path, profile

def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--content", type=Path, required=True)
    p.add_argument("--data", type=Path, required=True)
    p.add_argument("--core", type=Path, required=True)
    p.add_argument("--rom-dir", action="append", type=Path, default=[])
    p.add_argument("--view", default="auto")
    p.add_argument("--prepare-only", action="store_true")
    p.add_argument("game_args", nargs=argparse.REMAINDER)
    a = p.parse_args(argv)
    try:
        if not a.core.is_file():
            raise zelda_rom.RomError("Native ARM64 core missing")
        rom, assets = prepare(a.content, a.data, a.rom_dir)
        # A separate visual cache avoids changing the gameplay DAT digest,
        # including old Test8 profiles and arbitrary graphics variants.
        os.environ.pop("BANANA_ZELDA_TITLE_FILE", None)
        try:
            title = native_title.prepare(rom, a.data)
            os.environ["BANANA_ZELDA_TITLE_FILE"] = str(title.resolve())
            print("BananaZeldaNative: verified local Korean title visual", flush=True)
        except (OSError, ValueError, struct.error, IndexError) as e:
            print("BananaZeldaNative: Korean title unavailable; using native title: "+str(e),
                  file=sys.stderr, flush=True)

        args = a.game_args[1:] if a.game_args[:1] == ["--"] else a.game_args
        if a.prepare_only or args == ["--prepare-only"]:
            print("BananaZeldaNative: preparation complete")
            return 0
        # Replace the preparing process with the same Test8 companion entry
        # point so the launcher signal handling and exit codes remain intact.
        os.execv(sys.executable, [sys.executable, "-u", "-m", "smz3.zelda",
                 "--rom", str(rom), "--native-assets", str(assets),
                 "--native-core", str(a.core), "--native-view", a.view,
                 "--data", str(a.data), *args])
    except (OSError, zelda_rom.RomError, subprocess.CalledProcessError) as e:
        print("BananaZeldaNative: "+str(e), file=sys.stderr, flush=True)
        return 1

if __name__ == "__main__":
    sys.exit(main())
