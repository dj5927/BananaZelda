"""Prepare the native JP-KR package from user-owned ROMs, entirely offline."""
import argparse
import hashlib
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import zipfile

from . import zelda_rom

USA_SHA1 = "6d4f10a8b10e10dbe624cb23cf03b88bb8252973"
USA_SHA256 = "66871d66be19ad2c34c927d6b14cd8eb6fc3181965b6e517cb361f7316009cfb"
PROFILE_SHA256 = "a37236df8f388a2fc7ba9a995124ef794363962c6a52455cb1cef149b6f4e765"
BASE = Path(__file__).resolve().parents[1]
NATIVE = BASE / "native-wide"

def classify(raw):
    if len(raw) not in zelda_rom.SIZES:
        return None
    if len(raw) % 0x8000 == 512:
        raw = raw[512:]
    digest = hashlib.sha256(raw).hexdigest()
    if digest == zelda_rom.KR_SHA256:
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

def verified_profile(path):
    try:
        if not path.is_file() or not 748 <= path.stat().st_size <= 64*1024*1024:
            return False
        if hashlib.sha256(path.read_bytes()).hexdigest() != PROFILE_SHA256:
            return False
        zelda_rom.native_identity(path)
        return True
    except (OSError, zelda_rom.RomError):
        return False

def convert(usa, jp, directory):
    """Create the byte-verified Test8 data in a temporary local workspace."""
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
        if not verified_profile(out):
            raise zelda_rom.RomError("Generated data does not match the verified Test8 profile; not launching")
        with out.open("r+b") as f:
            os.fsync(f.fileno())
        destination = directory/"zelda3_jpkr.dat"
        os.replace(out, destination)
        return destination

def prepare(content, data, rom_dirs=()):
    content, data = Path(content), Path(data)
    cached = data/"prepared"/PROFILE_SHA256/"zelda3_jpkr.dat"
    # Support the owner's prior private Test8 install and successful first-run
    # cache, but never accept a different data/profile as the tested build.
    profile = next((p for p in (content/"zelda3_jpkr.dat", cached) if verified_profile(p)), None)
    roots = (content, *rom_dirs)
    found = find_roms(roots, require_usa=profile is None)
    if "ko" not in found:
        raise zelda_rom.RomError("Missing supported Passion Pay Japan-based Korean ROM (SHA256 " +
                                 zelda_rom.KR_SHA256 + "). Put your own ROM in content/ or roms/snes/")
    if profile is None and "us" not in found:
        raise zelda_rom.RomError("First launch also requires the clean USA ROM (SHA1 "+USA_SHA1+
                                 "). Put your own ROM in content/ or roms/snes/")
    jp = found["ko"]
    if profile is None:
        cached.parent.mkdir(parents=True, exist_ok=True)
        profile = convert(found["us"], jp, cached.parent)
    path, _ = zelda_rom.materialize(jp, data)
    print("BananaZeldaNative: verified JP-KR ROM and Test8 profile", flush=True)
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
