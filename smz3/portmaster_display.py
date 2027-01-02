"""Separate compositor backend for dual-screen Linux PortMaster.
Never acquires DRM master or reconfigures the user's displays."""
import ctypes as C
import os
import time
from . import ui
from .device import DisplayError, Panel, Rect, ARGB8888

WINDOWPOS_CENTERED = 0x2FFF0000
WINDOW_FULLSCREEN_DESKTOP = 0x1001
WINDOW_HIDDEN = 0x8
WINDOW_SHOWN = 0x4
WINDOW_MINIMIZED = 0x40
INIT_VIDEO = 0x20
QUIT, WINDOWEVENT = 0x100, 0x200
MOUSE_DOWN, MOUSE_UP, MOUSE_MOVE = 0x401, 0x402, 0x400
FINGER_DOWN, FINGER_UP, FINGER_MOVE = 0x700, 0x701, 0x702

def order_panels(displays, main="", second=""):
    """(index,name,x,y,w,h) records in compositor logical coordinates."""
    if len(displays) != 2:
        raise DisplayError("PortMaster Zelda requires exactly two active panels")
    a,b=displays
    if main and second and main != second and {a[1],b[1]} == {main,second}:
        top,bottom=(a,b) if a[1]==main else (b,a)
    elif a[3]+a[5] <= b[3]:
        top,bottom=a,b
    elif b[3]+b[5] <= a[3]:
        top,bottom=b,a
    else:
        raise DisplayError("Place the top screen above the bottom in firmware display settings")
    sizes=top[4:6],bottom[4:6]
    # Stock ROCKNIX RG DS Plus exposes two 1024x768 logical panels.
    # Accept the named internal pair only; two arbitrary HDMI displays
    # with the same resolution are not a supported dual-screen handheld.
    def connector(name,expected):
        return name==expected or name.startswith((expected+" ",expected+"("))
    plus=(sizes==((1024,768),(1024,768)) and
          connector(top[1],"DSI-2") and connector(bottom[1],"DSI-1"))
    if not plus and sizes not in (((640,480),(640,480)),((1920,1080),(1280,960))):
        raise DisplayError("Unsupported dual-panel logical sizes or connector pair: %sx%s / %sx%s" %
                           (*top[4:6],*bottom[4:6]))
    return top,bottom

class WindowEvent(C.Structure):
    _fields_=[("type",C.c_uint32),("timestamp",C.c_uint32),("windowID",C.c_uint32),
              ("event",C.c_uint8),("pad",C.c_uint8*3),("data1",C.c_int),("data2",C.c_int)]
class ButtonEvent(C.Structure):
    _fields_=[("type",C.c_uint32),("timestamp",C.c_uint32),("windowID",C.c_uint32),
              ("which",C.c_uint32),("button",C.c_uint8),("state",C.c_uint8),
              ("clicks",C.c_uint8),("pad",C.c_uint8),("x",C.c_int),("y",C.c_int)]
class MotionEvent(C.Structure):
    _fields_=[("type",C.c_uint32),("timestamp",C.c_uint32),("windowID",C.c_uint32),
              ("which",C.c_uint32),("state",C.c_uint32),("x",C.c_int),("y",C.c_int),
              ("xrel",C.c_int),("yrel",C.c_int)]
class FingerEvent(C.Structure):
    _fields_=[("type",C.c_uint32),("timestamp",C.c_uint32),("touchId",C.c_int64),
              ("fingerId",C.c_int64),("x",C.c_float),("y",C.c_float),
              ("dx",C.c_float),("dy",C.c_float),("pressure",C.c_float),("windowID",C.c_uint32)]
class Event(C.Union):
    _fields_=[("type",C.c_uint32),("window",WindowEvent),("button",ButtonEvent),
              ("motion",MotionEvent),("finger",FingerEvent),("padding",C.c_uint64*7)]

def canvas_point(x,y,w,h,pw,ph):
    """Window coordinates -> the letterboxed 640x480 painter canvas."""
    k=min(pw/ui.W,ph/ui.H)
    dx=int((pw-ui.W*k)/2);dy=int((ph-ui.H*k)/2)
    return ((x*pw/max(1,w)-dx)/k,(y*ph/max(1,h)-dy)/k)

class WindowDisplay:
    """SDL2 fullscreen windows at the compositor's logical output sizes."""
    def __init__(self):
        self.sdl=s=C.CDLL(os.environ.get("SMZ3_LIBSDL","libSDL2-2.0.so.0"))
        v=C.c_void_p;i=C.c_int;u=C.c_uint32;r=C.POINTER(Rect)
        for name,res,args in (
            ("SDL_InitSubSystem",i,[u]),("SDL_QuitSubSystem",None,[u]),
            ("SDL_GetCurrentVideoDriver",C.c_char_p,[]),("SDL_GetError",C.c_char_p,[]),
            ("SDL_SetHint",i,[C.c_char_p,C.c_char_p]),
            ("SDL_GetNumVideoDisplays",i,[]),("SDL_GetDisplayBounds",i,[i,r]),
            ("SDL_GetDisplayName",C.c_char_p,[i]),
            ("SDL_CreateWindow",v,[C.c_char_p,i,i,i,i,u]),("SDL_DestroyWindow",None,[v]),
            ("SDL_ShowWindow",None,[v]),("SDL_HideWindow",None,[v]),
            ("SDL_SetWindowFullscreen",i,[v,u]),("SDL_GetWindowDisplayIndex",i,[v]),
            ("SDL_GetWindowFlags",u,[v]),
            ("SDL_GetWindowID",u,[v]),("SDL_GetWindowSize",None,[v,C.POINTER(i),C.POINTER(i)]),
            ("SDL_CreateRenderer",v,[v,i,u]),("SDL_DestroyRenderer",None,[v]),
            ("SDL_CreateTexture",v,[v,u,i,i,i]),("SDL_DestroyTexture",None,[v]),
            ("SDL_SetTextureBlendMode",i,[v,i]),("SDL_UpdateTexture",i,[v,r,v,i]),
            ("SDL_RenderClear",i,[v]),("SDL_RenderCopy",i,[v,v,r,r]),
            ("SDL_RenderPresent",None,[v]),("SDL_PumpEvents",None,[]),
            ("SDL_PollEvent",i,[C.POINTER(Event)])):
            f=getattr(s,name);f.restype=res;f.argtypes=args
        self.panels=[];self.leased=False;self.tells=False;self.waited=0
        self.finger=None;self.mouse=False
        self.bad_since=None;self.next_check=0
        s.SDL_SetHint(b"SDL_TOUCH_MOUSE_EVENTS",b"0")
        s.SDL_SetHint(b"SDL_MOUSE_TOUCH_EVENTS",b"0")
        if s.SDL_InitSubSystem(INIT_VIDEO)!=0:raise self.error("SDL video")
        try:
            if s.SDL_GetCurrentVideoDriver()!=b"wayland":
                raise DisplayError("Generic PortMaster dual mode requires an active Wayland compositor; DRM takeover is unsafe")
            ds=[]
            for n in range(s.SDL_GetNumVideoDisplays()):
                box=Rect()
                if s.SDL_GetDisplayBounds(n,C.byref(box))!=0:raise self.error("SDL display geometry")
                ds.append((n,(s.SDL_GetDisplayName(n) or b"").decode(errors="replace"),box.x,box.y,box.w,box.h))
            ordered=order_panels(ds,os.environ.get("WLR_CON",""),os.environ.get("DEVICE_SECOND_SCREEN",""))
            for n,(idx,name,_,_,w,h) in enumerate(ordered):
                p=Panel();p.name=name;p.index=idx;p.w=w;p.h=h;p.sent=p.at=0;p.every=1/60
                p.window=p.renderer=p.texture=None
                self.panels.append(p)
                title=b"BananaZelda" if n==0 else b"BananaZelda Bottom"
                pos=WINDOWPOS_CENTERED|idx
                p.window=s.SDL_CreateWindow(title,pos,pos,w,h,WINDOW_HIDDEN)
                if not p.window:raise self.error("SDL window")
                if s.SDL_SetWindowFullscreen(p.window,WINDOW_FULLSCREEN_DESKTOP)!=0:raise self.error("SDL fullscreen")
                s.SDL_ShowWindow(p.window)
                p.renderer=s.SDL_CreateRenderer(p.window,-1,2) or s.SDL_CreateRenderer(p.window,-1,1)
                if not p.renderer:raise self.error("SDL renderer")
                p.texture=s.SDL_CreateTexture(p.renderer,ARGB8888,1,w,h)
                if not p.texture:raise self.error("SDL texture")
                s.SDL_SetTextureBlendMode(p.texture,0)
                p.scratch=C.create_string_buffer(w*h*4)
                p.id=s.SDL_GetWindowID(p.window)
                print("BananaZelda Wayland: %s logical %dx%d -> %s" % (name,w,h,title.decode()),flush=True)
            # A requested CENTERED_DISPLAY is not proof of placement. Present
            # first, then let Wayland enter/configure events update SDL. Require
            # a sustained matching observation, not the first coordinate match.
            for n,p in enumerate(self.panels):self.show(n,C.addressof(p.scratch),p.w*4)
            self.wait_for_placement()
        except BaseException:
            self.close()
            raise

    def placement(self):
        """Post-configure SDL2 observation (Wayland enter updates display index).

        SDL2 can fall back to geometry if no backend output is reported; this
        cannot independently prove the compositor's wl_output assignment.
        """
        if self.sdl.SDL_GetNumVideoDisplays()!=2:
            return False
        for p in self.panels[1:] if self.leased else self.panels:
            flags=self.sdl.SDL_GetWindowFlags(p.window)
            if (self.sdl.SDL_GetWindowDisplayIndex(p.window)!=p.index or
                not flags & WINDOW_SHOWN or not flags & 1 or
                flags & (WINDOW_HIDDEN|WINDOW_MINIMIZED)):
                return False
        return True

    def wait_for_placement(self):
        start=time.monotonic();stable=None
        while time.monotonic()-start<2.0:
            self.sdl.SDL_PumpEvents()
            now=time.monotonic()
            if self.placement():
                if stable is None:stable=now
                if now-stable>=.30:
                    for p in self.panels:
                        w,h=C.c_int(),C.c_int()
                        self.sdl.SDL_GetWindowSize(p.window,C.byref(w),C.byref(h))
                        print("BananaZelda Wayland: post-configure SDL display index %d expected %d, window %dx%d" %
                              (self.sdl.SDL_GetWindowDisplayIndex(p.window),p.index,w.value,h.value),flush=True)
                    return
            else:
                stable=None
            time.sleep(.025)
        raise DisplayError("Wayland did not sustain two distinct fullscreen panel placements")

    def verify_runtime(self,now=None):
        """Stop safely if an active window stays off its panel after configure."""
        if now is None:now=time.monotonic()
        if now<self.next_check:return
        self.next_check=now+.20
        if self.placement():
            self.bad_since=None
        elif self.bad_since is None:
            self.bad_since=now
        elif now-self.bad_since>=.80:
            raise DisplayError("Wayland panel placement changed; restoring the firmware session")

    def error(self,where):
        return DisplayError("%s: %s" % (where,(self.sdl.SDL_GetError() or b"unknown").decode(errors="replace")))

    def show(self,n,pixels,pitch,finish=None):
        if n==0 and self.leased:return
        p=self.panels[n];s=self.sdl
        if finish:
            addr=C.addressof(p.scratch);row=p.w*4
            for y in range(p.h):C.memmove(addr+y*row,pixels+y*pitch,row)
            finish(addr,row);pixels,pitch=addr,row
        start=time.monotonic()
        if (s.SDL_UpdateTexture(p.texture,None,pixels,pitch)!=0 or
            s.SDL_RenderClear(p.renderer)!=0 or s.SDL_RenderCopy(p.renderer,p.texture,None,None)!=0):
            raise self.error("SDL present")
        s.SDL_RenderPresent(p.renderer)
        p.sent=p.at=time.monotonic();self.waited+=p.sent-start

    def beat(self,p):
        return p.at or time.monotonic(),p.every

    def lease(self):
        # RetroArch is another Wayland client, not a DRM lease holder.
        self.sdl.SDL_HideWindow(self.panels[0].window)
        self.leased=True
        self.bad_since=None;self.next_check=0
        return None

    def unlease(self):
        self.leased=False

    def events(self):
        out=[];e=Event();s=self.sdl;p=self.panels[1]
        def point(x,y,normalized=False):
            w,h=C.c_int(),C.c_int();s.SDL_GetWindowSize(p.window,C.byref(w),C.byref(h))
            return canvas_point(x*w.value if normalized else x,y*h.value if normalized else y,
                                w.value,h.value,p.w,p.h)
        while s.SDL_PollEvent(C.byref(e)):
            if e.type==QUIT or (e.type==WINDOWEVENT and e.window.event==14):
                out.append(("quit",))
            elif e.type in (FINGER_DOWN,FINGER_UP,FINGER_MOVE) and e.finger.windowID==p.id:
                f=e.finger
                if e.type==FINGER_DOWN and self.finger is None:self.finger=f.fingerId
                if self.finger==f.fingerId:
                    phase={FINGER_DOWN:"down",FINGER_MOVE:"move",FINGER_UP:"up"}[e.type]
                    out.append(("touch",phase,*point(f.x,f.y,True)))
                    if e.type==FINGER_UP:self.finger=None
            elif e.type in (MOUSE_DOWN,MOUSE_UP) and e.button.windowID==p.id and e.button.button==1 and e.button.which!=0xffffffff:
                self.mouse=e.type==MOUSE_DOWN
                out.append(("touch","down" if self.mouse else "up",*point(e.button.x,e.button.y)))
            elif e.type==MOUSE_MOVE and e.motion.windowID==p.id and self.mouse and e.motion.which!=0xffffffff:
                out.append(("touch","move",*point(e.motion.x,e.motion.y)))
        if ("quit",) not in out:
            self.verify_runtime()
        return out

    def close(self):
        if not hasattr(self,"panels"):return
        for p in reversed(self.panels):
            if p.texture:self.sdl.SDL_DestroyTexture(p.texture)
            if p.renderer:self.sdl.SDL_DestroyRenderer(p.renderer)
            if p.window:self.sdl.SDL_DestroyWindow(p.window)
        self.panels.clear()
        self.sdl.SDL_QuitSubSystem(INIT_VIDEO)
