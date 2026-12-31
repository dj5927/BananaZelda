"""Standalone Zelda ROM identification; never patch or send the cartridge."""
import hashlib
import importlib.util
from functools import lru_cache
import os
import struct
from pathlib import Path
import tempfile
import zipfile

JP_MD5 = "03a63945398191337e896e5771f77173"
KR_SHA256 = "f29a5817980c56d64b217ad8b010b25b45093d215a8e82b68e12578a001aa311"
SIZES = (0x100000, 0x100200, 0x200000, 0x200200)
EXTENSIONS = (".sfc", ".smc", ".zip")


class RomError(Exception):
    pass


@lru_cache(maxsize=1)
def _layout_module():
    path=Path(__file__).resolve().parents[1]/"native-wide"/"prepare_jpkr_assets.py"
    if not path.is_file():return None
    spec=importlib.util.spec_from_file_location("banana_jpkr_layout",path)
    module=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module

def is_jpkr_layout(data):
    if len(data)!=0x200000:return False
    module=_layout_module()
    if module is None:return False
    try:
        return module.validate_layout(data)
    except (ValueError,IndexError,struct.error,OverflowError):
        return False

def identify(data, allow_jpkr=False):
    if len(data) not in SIZES:
        return None
    if len(data) % 0x8000 == 512:
        data = data[512:]
    sha = hashlib.sha256(data).hexdigest()
    if allow_jpkr and is_jpkr_layout(data):
        return "ko", sha, data
    if sha == KR_SHA256 and (not allow_jpkr or _layout_module() is None):
        # Exact legacy cartridge identity, not a native compatibility gate.
        return "ko", sha, data
    if len(data) == 0x100000 and hashlib.md5(data).hexdigest() == JP_MD5:
        return "ja", sha, data
    return None


def candidates(path, allow_jpkr=False):
    path = Path(path)
    if path.suffix.lower() == ".zip":
        with zipfile.ZipFile(path) as archive:
            for info in archive.infolist():
                if (not info.is_dir() and info.file_size in SIZES and
                        Path(info.filename).suffix.lower() in (".sfc", ".smc")):
                    with archive.open(info) as member:
                        match = identify(member.read(max(SIZES) + 1), allow_jpkr)
                    if match:
                        yield match
    elif path.suffix.lower() in (".sfc", ".smc") and path.stat().st_size in SIZES:
        with path.open("rb") as f:
            match = identify(f.read(max(SIZES) + 1), allow_jpkr)
        if match:
            yield match


def locate(paths, allow_jpkr=False):
    """Choose the supported Korean version ahead of JP; duplicates share content identity."""
    best = None
    for path in paths:
        try:
            for match in candidates(path, allow_jpkr):
                if match[0] == "ko":
                    return match
                best = best or match
        except (OSError, ValueError, RuntimeError, zipfile.BadZipFile, NotImplementedError):
            continue
    if best is None:
        raise RomError("No supported Zelda ROM (Japan 1.0 or verified Korean patch) found.")
    return best


def discover(roots):
    seen = set()
    paths = []
    for root in roots:
        for base, dirs, files in os.walk(root, followlinks=False):
            dirs[:] = sorted(d for d in dirs if not d.startswith("."))
            real = os.path.realpath(base)
            if real in seen:
                dirs[:] = []
                continue
            seen.add(real)
            paths.extend(Path(base, n) for n in files if Path(n).suffix.lower() in EXTENSIONS)
    def rank(p):
        name = p.name.lower()
        return (not any(x in name for x in ("zelda", "triforce", "kamigami", "alttp", "젤다")),
                p.suffix.lower() == ".zip", str(p).casefold())
    return sorted(paths, key=rank)


def materialize(match, data_root):
    """Local per-content cache, including ZIP/headered inputs, with no mutation of source."""
    lang, sha, data = match
    folder = Path(data_root) / "games" / sha
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / "zelda.sfc"
    if path.exists():
        current = path.read_bytes()
        if hashlib.sha256(current).hexdigest() != sha:
            raise RomError("Cached ROM has changed; preserve it and resolve the conflict.")
    else:
        fd, temp = tempfile.mkstemp(dir=folder, prefix="rom-", suffix=".tmp")
        try:
            with os.fdopen(fd, "wb") as f:
                f.write(data)
                f.flush()
                os.fsync(f.fileno())
            os.replace(temp, path)
        finally:
            if os.path.exists(temp):
                os.unlink(temp)
    return path, folder


def native_identity(path):
    """Accept only the locally generated JP-KR profile; reject USA-KR and malformed metadata."""
    path = Path(path)
    if not 748 <= path.stat().st_size <= 64*1024*1024:
        raise RomError("Invalid native asset size")
    b = path.read_bytes()
    def packed(raw):
        if len(raw) < 2:
            raise ValueError("short array")
        trailer = struct.unpack_from("<H", raw, len(raw)-2)[0]
        n, w = trailer % 8192 + 1, 4 if trailer >= 8192 else 2
        base = (n-1)*w
        if base > len(raw)-2:
            raise ValueError("array header")
        off = [0] + list(struct.unpack_from("<"+str(n-1)+("I" if w==4 else "H"), raw)) + [len(raw)-2-base]
        if off != sorted(off):
            raise ValueError("array offsets")
        return [raw[base+x:base+y] for x,y in zip(off,off[1:])]
    try:
        if b[:16] != b"Zelda3_v0     \n\0" or struct.unpack_from("<I", b, 80)[0] != 165:
            raise ValueError("asset signature")
        off=748+struct.unpack_from("<I",b,84)[0]
        sizes=struct.unpack_from("<165I",b,88)
        lang=None
        for i,n in enumerate(sizes):
            off=(off+3)&~3
            if off+n>len(b):raise ValueError("asset bounds")
            if i==96:lang=b[off:off+n]
            off+=n
        entries=[packed(part) for part in packed(lang)]
        if len(entries)!=2 or entries[1]!=[b"jpkr",b"\x01\x01\x0a"]:
            raise ValueError("not JP-KR profile")
    except (ValueError,struct.error,TypeError) as e:
        raise RomError("Native mode requires a valid Passion Pay JP-KR asset pack") from e
    digest=hashlib.sha256(b).hexdigest()
    # Only this byte-verified HUD-only update shares Test 4–6's profile
    # folder, preserving settings, numbered snapshots, and the SRAM alias.
    if digest == "a37236df8f388a2fc7ba9a995124ef794363962c6a52455cb1cef149b6f4e765":
        return "9848ea8663d70b896b2b9ba17263cdb1590002a256e04213825170f8fc44bd45"
    return digest

# Test 4 only adds a matching frontend UI bank. It does not change the
# underlying cartridge or SRAM layout. Keep the existing battery save root;
# save states remain isolated to the new full asset digest.
_NATIVE_UI_SAVE_ALIASES = {
    "9848ea8663d70b896b2b9ba17263cdb1590002a256e04213825170f8fc44bd45":
    "aef73f65f4fa6220aff550b293720e2978977c4272d3f3bd5dc7ee1c25d83edb",
}
def native_save_identity(profile_sha):
    return _NATIVE_UI_SAVE_ALIASES.get(profile_sha, profile_sha)
