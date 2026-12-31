"""Local JP-KR map cache for standalone Zelda. No ROM data leaves the device.
One low-priority process validates the cartridge once and reuses tilesets.
Latest visible demand wins over bounded door-based lookahead.
"""
from collections import OrderedDict
import json
import os
from pathlib import Path
import queue
import re
import struct
import subprocess
import sys
import threading
import zlib

from . import mapmaker, zelda_rom

ROOM = re.compile(r"r[0-9a-f]{3}\Z")
MAX_PREFETCH = 3
MAX_VRAM = 12
MAX_KEPT = 5


def valid(key):
    return key in ("z0", "z1") or bool(ROOM.fullmatch(key) and int(key[1:],16) < len(mapmaker.PLACES["main"]))


def read_rom(path):
    match=zelda_rom.identify(Path(path).read_bytes(), allow_jpkr=True)
    if not match:
        raise zelda_rom.RomError("Unsupported ROM in map worker")
    return match[2]


def render(data, rooms, key, target):
    if not valid(key):
        raise ValueError("Unknown map key")
    if key[0]=="z":
        result=mapmaker.world(data,int(key[1]))
    else:
        room=int(key[1:],16)
        result=384,384,rooms.draw(room,mapmaker.PLACES["main"][room],sizes=(384,))[384]
    target=Path(target)
    target.parent.mkdir(parents=True,exist_ok=True)
    mapmaker._keep(str(target),{key:result})


def create_map(rom_path,key,target):
    """Legacy one-shot entry point; existing local scripts keep working."""
    try:os.nice(12)
    except (AttributeError,OSError):pass
    data=read_rom(rom_path)
    render(data,mapmaker.Rooms(data,max_vram=MAX_VRAM),key,target)


def door_graph():
    with open(Path(mapmaker.ui.HERE)/"data"/"doors.json",encoding="utf-8") as f:
        return json.load(f)


def near_keys(graph,key,pos):
    """Use known doorway links, not adjacent room numbers (often unrelated).
    pos is in the current map's own coordinates; world markers include 4px border.
    """
    if not valid(key):return []
    if pos is None and key[0]=="z":
        # Title/start: both world maps and the initial Link house.
        return ["r104","z1"] if key=="z0" else ["z0"]
    candidates=[]
    if key[0]=="z":
        world=int(key[1]);px,py=pos[0]-4,pos[1]-4
        for room,links in graph.items():
            for link in links:
                _,_,kind,dest,x,y=link[:6]
                if kind=="out" and dest==world:
                    dist=(x-px)**2+(y-py)**2
                    if dist<=48**2:
                        candidates.append((dist,"r%03x"%int(room)))
    else:
        room=int(key[1:],16)
        px,py=(32,32) if pos is None else pos
        for link in graph.get(str(room),[]):
            x,y,kind,dest=link[:4]
            candidate=("z%d"%dest) if kind=="out" else ("r%03x"%dest)
            candidates.append(((x-px)**2+(y-py)**2,candidate))
    out=[]
    for _,candidate in sorted(candidates):
        if candidate!=key and valid(candidate) and candidate not in out:
            out.append(candidate)
    return out[:MAX_PREFETCH]


class MapCache:
    """UI side. Keep only five textures, cache compressed maps locally forever.
    Never blocks on a worker reply or Python map generation.
    """
    def __init__(self,backend,rom_path,folder):
        self.backend,self.rom_path=backend,str(rom_path)
        self.root=Path(folder)/("maps-z-"+mapmaker.VERSION)
        self.root.mkdir(parents=True,exist_ok=True)
        self.kept,self.failed=OrderedDict(),set()
        self.bad=set()
        self.job=None
        self.events=queue.SimpleQueue()
        self.last_request=None
        self.restarts=0
        self.closed=False

    @staticmethod
    def _read(proc,events):
        for line in proc.stdout:
            parts=line.strip().split(maxsplit=1)
            if len(parts)==2 and parts[0] in ("ready","failed"):
                events.put(tuple(parts))

    def _drain(self):
        while True:
            try:kind,key=self.events.get_nowait()
            except queue.Empty:break
            if kind=="failed":self.failed.add(key)
            else:
                self.failed.discard(key);self.bad.discard(key)
        if self.job is not None and self.job.poll() is not None:
            self.job.stdin.close();self.job.stdout.close()
            self.job=None;self.last_request=None
            self.restarts+=1

    def _request(self,key,force=False,pos=None):
        if self.closed:return
        # Moving a few pixels does not cause a new queue; nearest doors are
        # recalculated as the player crosses a coarse 8x8 map cell.
        hint=None if pos is None or force else tuple(int(p)//8*8+4 for p in pos)
        request=(key,bool(force),hint)
        if self.job is not None and request==self.last_request:return
        if self.job is None:
            if self.restarts>=3:
                self.failed.add(key);return
            try:
                self.job=subprocess.Popen([sys.executable,"-u","-m","smz3.zelda_mapcache","--worker",
                                           self.rom_path,str(self.root)],stdin=subprocess.PIPE,stdout=subprocess.PIPE,
                                          text=True,encoding="ascii",errors="replace",bufsize=1)
                self.events=queue.SimpleQueue()
                threading.Thread(target=self._read,args=(self.job,self.events),daemon=True).start()
            except OSError:
                self.failed.add(key);self.restarts+=1;return
        coords="- -" if hint is None else "%d %d"%hint
        try:
            self.job.stdin.write("%s %d %s\n"%(key,int(force),coords));self.job.stdin.flush()
            self.last_request=request
        except (OSError,ValueError):
            self.last_request=None

    def service(self,key,pos=None):
        if not valid(key):return False
        self._drain()
        if key in self.kept:
            self.kept.move_to_end(key)
            self._request(key,pos=pos)
            return True
        path=self.root/key
        if key in self.bad and key not in self.failed:
            self._request(key,force=True)
        elif path.is_file() and key not in self.failed:
            try:
                w,h,pixels=mapmaker.unpack(path.read_bytes())[key]
                if (w,h)!=((264,264) if key[0]=="z" else (384,384)):
                    raise ValueError("wrong map dimensions")
                self.backend.image(key,w,h,pixels,bottom=True)
                self.kept[key]=True
                while len(self.kept)>MAX_KEPT:
                    self.backend.drop(self.kept.popitem(last=False)[0])
                self._request(key,pos=pos)
                return True
            except (OSError,ValueError,KeyError,struct.error,zlib.error):
                # Regenerate the one malformed entry atomically. Keep all valid
                # pictures and never delete an entire cache version.
                self.bad.add(key)
                self._request(key,force=True)
        elif key not in self.failed:
            self._request(key,pos=pos)
        return False

    def close(self):
        self.closed=True
        if self.job is not None:
            try:self.job.stdin.close()
            except OSError:pass
            try:self.job.wait(timeout=.35)
            except subprocess.TimeoutExpired:
                # Map worker only writes atomically replaced, rebuildable
                # cache files, never game saves. Do not delay game exit.
                self.job.terminate()
                try:self.job.wait(timeout=.35)
                except subprocess.TimeoutExpired:self.job.kill();self.job.wait()
            self.job.stdout.close()
            self.job=None


class Worker:
    def __init__(self,data,root,graph):
        self.data,self.root,self.graph=data,Path(root),graph
        self.rooms=mapmaker.Rooms(data,max_vram=MAX_VRAM)
        self.condition=threading.Condition()
        self.latest=None
        self.prefetch=[]
        self.closed=False
        self.failed=set()

    def receive(self):
        for line in sys.stdin:
            try:
                key,force,x,y=line.split()
                if not valid(key) or force not in ("0","1"):continue
                pos=None if x=="-" and y=="-" else (int(x),int(y))
            except (ValueError,TypeError):continue
            with self.condition:
                self.latest=(key,force=="1",pos)
                self.prefetch=[] # stale lookahead immediately loses priority
                self.condition.notify()
        with self.condition:
            self.closed=True;self.condition.notify()

    def run(self):
        t=threading.Thread(target=self.receive,daemon=True);t.start()
        while True:
            with self.condition:
                while not self.closed and self.latest is None and not self.prefetch:
                    self.condition.wait()
                if self.closed:return
                visible=self.latest is not None
                if visible:
                    key,force,pos=self.latest;self.latest=None
                else:
                    key=self.prefetch.pop(0);force=False;pos=None
            target=self.root/key
            result="ready"
            if force or (not target.is_file() and key not in self.failed):
                try:
                    render(self.data,self.rooms,key,target)
                    self.failed.discard(key)
                except (OSError,RuntimeError,IndexError,ValueError,KeyError,struct.error,zlib.error):
                    self.failed.add(key);result="failed"
            elif not target.is_file():result="failed"
            print(result,key,flush=True)
            if visible:
                with self.condition:
                    # Do not replace requests which arrived during rendering.
                    if self.latest is None:
                        self.prefetch=[k for k in near_keys(self.graph,key,pos)
                                       if k not in self.failed and not (self.root/k).is_file()]


def main():
    if len(sys.argv)!=4 or sys.argv[1]!="--worker":
        raise SystemExit("usage: python -m smz3.zelda_mapcache --worker ROM CACHE")
    try:os.nice(12)
    except (AttributeError,OSError):pass
    Worker(read_rom(sys.argv[2]),sys.argv[3],door_graph()).run()


if __name__=="__main__":main()