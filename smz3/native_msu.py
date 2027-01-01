"""Local-only MSU-1 soundtrack setup. No ROM changes or network requests."""
import os
from pathlib import Path
import re
import tempfile
from . import ui

DIRECTORY = "roms/ports/bananazelda-native/msu/"
PREFIX = "msu1-"

def read_mode(path):
    if path is None:return None
    try:
        return {"spc": False, "msu": True}.get(Path(path).read_text(encoding="ascii").strip())
    except (OSError, UnicodeError):
        return None

def save_mode(path, enabled):
    if path is None:raise OSError("MSU preferences unavailable")
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = None
    try:
        with tempfile.NamedTemporaryFile("w", encoding="ascii", dir=path.parent, delete=False) as f:
            tmp = Path(f.name)
            f.write("msu\n" if enabled else "spc\n")
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, path)
    finally:
        if tmp is not None:
            tmp.unlink(missing_ok=True)

def pack(directory):
    """Use one standard-numbered prefix without renaming the owner's files."""
    groups = {}
    try:
        entries = list(Path(directory).iterdir())
    except OSError:
        return PREFIX, 0
    for p in entries:
        match = re.fullmatch(r"(.*?)([1-9][0-9]{0,2})\.pcm", p.name)
        if not match or int(match[2]) > 255 or (match[1] and match[1][-1].isdigit()):
            continue
        try:
            n = p.stat().st_size
            with p.open("rb") as f:
                header = f.read(8)
            if len(header) == 8 and header[:4] == b"MSU1" and n >= 12 and (n - 8) % 4 == 0 and int.from_bytes(header[4:], "little") < (n - 8) // 4:
                groups[match[1]] = groups.get(match[1], 0) + 1
        except OSError:
            pass
    if PREFIX in groups:return PREFIX,groups[PREFIX]
    if len(groups)==1:return next(iter(groups.items()))
    return PREFIX,0

def track_count(directory):
    return pack(directory)[1]

def configure(directory, enabled):
    os.environ.pop("BANANA_ZELDA_MSU_PREFIX", None)
    if enabled:
        name,count = pack(directory)
        prefix = str(Path(directory).resolve()) + os.sep + name
        os.environ["BANANA_ZELDA_MSU_PREFIX"] = prefix
        print("BananaZelda MSU-1: local PCM tracks detected:", count, "; prefix:", repr(name), "; missing tracks silent", flush=True)
    else:
        print("BananaZelda MSU-1: original SPC soundtrack", flush=True)

def choose(backend, directory):
    """First launch dialog, before acquiring the RetroArch game lease."""
    selected = 0
    confirm = False
    down = None
    count = track_count(directory)
    top = ui.Canvas()
    top.rect(0, 0, 640, 480, "#081912")
    top.text(320, 190, "젤다의 전설", 36, ui.INK, 1, "c")
    top.text(320, 251, "최초 사운드 설정", 24, ui.GOLD, 1, "c")
    backend.menu_capture(True)
    try:
        while True:
            c = ui.Canvas()
            c.rect(0, 0, 640, 480, "#17161c")
            c.text(320, 27, "MSU-1 배경음악 설정", 28, ui.GOLD, 1, "c")
            c.text(320, 86, "직접 준비한 MSU-1 PCM 음원을 사용합니다.", 19, ui.INK, 0, "c")
            c.text(320, 126, "음원 폴더 (SD 카드)", 18, ui.GOLD, 1, "c")
            c.text(320, 153, DIRECTORY, 16, ui.INK, 0, "c", room=610)
            c.text(320, 182, "msu1-1.pcm, msu1-2.pcm …", 18, ui.INK, 0, "c")
            c.text(320, 222, "MSU 선택 후 음원이 없으면 배경음악이 나오지 않습니다.", 17, "#ffcc66", 1, "c", room=610)
            c.text(320, 251, "효과음은 유지됩니다.", 18, ui.INK, 0, "c")
            if confirm:
                c.text(320, 290, f"현재 정상 PCM {count}개" if count else "현재 음원 없음 · 배경음악 없이 시작", 18, ui.GOLD, 1, "c")
            labels = ("뒤로", "MSU-1로 시작") if confirm else ("원본 음악", "MSU-1 사용")
            for i, label in enumerate(labels):
                c.button(str(i), 16+i*308, 330, 300, 65, label, None, on=selected==i, size=22)
            c.text(320, 427, "방향키 · A 선택 · 터치   /   B 뒤로", 18, ui.DIM, 0, "c")
            backend.present(top.ops, c.ops)
            for event in backend.poll(.1):
                if event[0] == "quit":return None
                accept = False
                if event[0] == "key" and event[2]:
                    if event[1] in (544,545,546,547):
                        selected = 1 - selected
                    elif event[1] in (305,315):
                        accept = True
                    elif event[1] in (304,309,316):
                        if confirm:
                            confirm = False; selected = 1
                        else:
                            return None
                if event[0] == "touch" and len(event) == 4:
                    _, phase, x, y = event
                    hit = (0 if 16 <= x < 316 else 1 if 324 <= x < 624 else None) if 330 <= y < 395 else None
                    if phase == "down":
                        down = hit
                    elif phase == "up":
                        if hit is not None and hit == down:
                            selected = hit; accept = True
                        down = None
                if accept:
                    if confirm:
                        if selected == 1:return True
                        confirm = False
                        selected = 1
                    elif selected == 0:
                        return False
                    else:
                        confirm = True
    finally:
        backend.menu_capture(False)
