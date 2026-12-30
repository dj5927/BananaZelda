"""The music of the screens before a game: data/menu.wav, round and round, with SDL. Banana OS has no sound server, so
whoever plays has the speaker for themselves: it is given back before the emulator starts, and taken again after it.
Without sound, or with an SDL that can't, the app is only silent."""
import ctypes as C
import os
import threading
import time

FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "menu.wav")
ROUTE = "/run/banana/asound.conf"           # where sound goes: written anew when headphones come or go
RATE, OUT, S16 = 32000, 48000, 0x8010       # the file's samples a second, the handheld's own; the format
SLICE = RATE // 100                         # samples in a hundredth of a second, the steps of a fade
AHEAD = 0.4                                 # seconds that are always waiting to be played
FADE = 0.9                                  # seconds it takes to fade out before a game
LEVELS = 0, 22, 48, 90                      # off, quiet, medium, loud; of SDL's 128


class Spec(C.Structure):
    _fields_ = [("freq", C.c_int), ("format", C.c_uint16), ("channels", C.c_uint8), ("silence", C.c_uint8),
                ("samples", C.c_uint16), ("padding", C.c_uint16), ("size", C.c_uint32), ("callback", C.c_void_p),
                ("userdata", C.c_void_p)]


def library():
    s = C.CDLL(os.environ.get("SMZ3_LIBSDL", "libSDL2-2.0.so.0"))
    u32, p, i = C.c_uint32, C.c_void_p, C.c_int
    for name, res, args in (
            ("SDL_InitSubSystem", i, [u32]), ("SDL_QuitSubSystem", None, [u32]), ("SDL_GetError", C.c_char_p, []),
            ("SDL_RWFromFile", p, [C.c_char_p, C.c_char_p]),
            ("SDL_LoadWAV_RW", p, [p, i, C.POINTER(Spec), C.POINTER(p), C.POINTER(u32)]),
            ("SDL_OpenAudioDevice", u32, [C.c_char_p, i, C.POINTER(Spec), C.POINTER(Spec), i]),
            ("SDL_PauseAudioDevice", None, [u32, i]), ("SDL_CloseAudioDevice", None, [u32]),
            ("SDL_QueueAudio", i, [u32, p, u32]), ("SDL_GetQueuedAudioSize", u32, [u32]), ("SDL_ClearQueuedAudio", None, [u32]),
            ("SDL_LockAudioDevice", None, [u32]), ("SDL_UnlockAudioDevice", None, [u32]), ("SDL_FreeWAV", None, [p]),
            ("SDL_MixAudioFormat", None, [p, p, C.c_uint16, u32, i]),
            ("SDL_NewAudioStream", p, [C.c_uint16, C.c_uint8, i, C.c_uint16, C.c_uint8, i]),
            ("SDL_AudioStreamPut", i, [p, p, i]), ("SDL_AudioStreamGet", i, [p, p, i]), ("SDL_FreeAudioStream", None, [p])):
        f = getattr(s, name)
        f.restype, f.argtypes = res, args
    return s


class Player:
    def __init__(self, path=FILE):
        self.path = path
        self.level, self.held, self.ending = 0, False, False
        self.silent = threading.Event()     # the speaker isn't ours
        self.silent.set()
        self.turn = threading.Condition()
        self.thread = None
        self.brief = False                  # it only has a tenth of a second to fade out
        self.data = None
        self.dead = False                   # there is no way to play here
        self.device, self.stream, self.at, self.volume = 0, None, 0, 0

    # -- from the app ----------------------------------------------------

    def want(self, level):
        """how loud, of LEVELS; 0: not at all"""
        if level == self.level or self.dead:
            return
        with self.turn:
            self.level = level
            if level and not self.thread:
                self.thread = threading.Thread(target=self._run, daemon=True)
                self.thread.start()
            self.turn.notify()

    def hold(self, wait=2.0):
        """fades out, then gives back the speaker and the memory; waits so long for that at most -> whether it is done"""
        with self.turn:
            self.held = True
            self.turn.notify()
        return self.silent.wait(wait)

    def free(self):
        with self.turn:
            self.held = False
            self.turn.notify()

    def close(self):
        self.brief = self.ending = True
        self.hold()

    # -- on its own thread -----------------------------------------------

    def _run(self):
        try:
            self.sdl = library()
            if self.sdl.SDL_InitSubSystem(0x10):
                raise OSError(self._error())
            self._load()
        except (OSError, AttributeError) as e:
            print("sound:", e, flush=True)
            self.dead = True
            return
        tries, route = 0, None
        while not self.ending:
            with self.turn:
                gone = self.held or not self.level and not self.device
                if gone and not self.device and not self.data:
                    self.silent.set()
                    self.turn.wait()            # (until free() or want(): nothing runs meanwhile)
                    continue
                self.silent.clear()             # (before it is taken: hold() may come at any moment)
            if gone:
                self._shut(.1 if self.brief else FADE)
                self.sdl.SDL_FreeWAV(self.data)
                self.data = None
                continue
            if self.device and self._route() != route:
                self._shut(0)                           # (headphones: SDL stays with the speaker it opened)
                self._forget()
            if not self.data:
                try:
                    self._load()
                except OSError as e:
                    print("sound:", e, flush=True)
                    self.dead = True
                    break
            if not self.device:
                route = self._route()
                if not self._open():
                    if not tries:
                        print("sound:", self._error(), flush=True)
                    tries += 1
                    with self.turn:                     # (somebody else has it still)
                        self.turn.wait(min(5, tries))
                    continue
                tries = 0
            goal = LEVELS[self.level]
            while self.sdl.SDL_GetQueuedAudioSize(self.device) < AHEAD * OUT * 4 and not self.held:
                self._push(goal, 8)
            if not goal and not self.volume:            # turned off
                self._shut(0)
                continue
            with self.turn:
                if not self.held:
                    self.turn.wait(.1)
        self._shut(.1)

    def _load(self):
        spec, data, size = Spec(), C.c_void_p(), C.c_uint32()
        f = self.sdl.SDL_RWFromFile(self.path.encode(), b"rb")
        if not f or not self.sdl.SDL_LoadWAV_RW(f, 1, C.byref(spec), C.byref(data), C.byref(size)):
            raise OSError(self._error())
        if (spec.freq, spec.format, spec.channels) != (RATE, S16, 2):
            raise OSError("another kind of sound")
        self.data = data.value
        with open(self.path, "rb") as f:            # (the file's last block is longer than the piece)
            head = f.read(128)
        k = head.find(b"fact")
        self.count = min(size.value // 4, int.from_bytes(head[k + 8:k + 12], "little") if k > 0 else size.value // 4)
        self.count -= self.count % SLICE
        if not self.count:
            raise OSError("nothing in it")

    def _error(self):
        return (self.sdl.SDL_GetError() or b"").decode(errors="replace") or "no sound"

    @staticmethod
    def _route():
        try:
            s = os.stat(ROUTE)
            return s.st_ino, s.st_mtime_ns
        except OSError:
            return None

    @staticmethod
    def _forget():
        """alsa-lib reads where sound goes once, unless it is told to forget it"""
        try:
            C.CDLL("libasound.so.2").snd_config_update_free_global()
        except (OSError, AttributeError):
            pass

    def _open(self):
        want, have = Spec(freq=OUT, format=S16, channels=2, samples=1024), Spec()
        self.device = self.sdl.SDL_OpenAudioDevice(None, 0, C.byref(want), C.byref(have), 0)
        if not self.device:
            return False
        self.stream = self.sdl.SDL_NewAudioStream(S16, 2, RATE, S16, 2, OUT)
        if not self.stream:
            self.sdl.SDL_CloseAudioDevice(self.device)
            self.device = 0
            return False
        self.volume = 0
        self.sdl.SDL_PauseAudioDevice(self.device, 0)
        return True

    def _part(self, volume):
        """the next hundredth of a second, that loud"""
        part = C.create_string_buffer(SLICE * 4)
        n = min(SLICE, self.count - self.at)            # (round the end)
        for to, at, size in ((0, self.at, n), (n, 0, SLICE - n)):
            if size:
                self.sdl.SDL_MixAudioFormat(C.byref(part, to * 4), self.data + at * 4, S16, size * 4, volume)
        self.sdl.SDL_AudioStreamPut(self.stream, part, SLICE * 4)
        self.at = (self.at + SLICE) % self.count

    def _queue(self):
        room = C.create_string_buffer(OUT * 4 // 5)
        while True:
            n = self.sdl.SDL_AudioStreamGet(self.stream, room, len(room))
            if n <= 0:
                return
            self.sdl.SDL_QueueAudio(self.device, room, n)

    def _push(self, goal, step):
        """a tenth of a second more; its volume goes to goal, by step each hundredth"""
        for _ in range(10):
            self.volume += max(-step, min(step, goal - self.volume))
            self._part(self.volume)
        self._queue()

    def _shut(self, fade):
        """fade: the seconds it takes to go"""
        if self.device:
            if fade and self.volume:
                self.sdl.SDL_LockAudioDevice(self.device)       # from where it is heard now, not from where it is queued to
                ahead = self.sdl.SDL_GetQueuedAudioSize(self.device) // 4 * RATE // OUT
                self.sdl.SDL_ClearQueuedAudio(self.device)
                self.sdl.SDL_UnlockAudioDevice(self.device)
                self.at = (self.at - ahead) % self.count
                steps = round(fade * 100)
                for n in range(steps):
                    self._part(round(self.volume * (1 - (n + 1) / steps) ** 1.5))
                    if n % 10 == 9 or n == steps - 1:
                        self._queue()
                end = time.monotonic() + fade + .4
                while self.sdl.SDL_GetQueuedAudioSize(self.device) and time.monotonic() < end:
                    time.sleep(.01)
                time.sleep(.05)                         # (what the sound chip still has)
            self.sdl.SDL_CloseAudioDevice(self.device)
            self.sdl.SDL_FreeAudioStream(self.stream)
            self.device, self.stream, self.volume = 0, None, 0
        self.silent.set()
