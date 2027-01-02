import ctypes as C
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch, Mock
from smz3 import device, emu
from smz3.portmaster_display import WindowDisplay, Event, Rect, order_panels, canvas_point

class WaylandTests(unittest.TestCase):
    def test_panel_order(self):
        a=(0,"DSI-1",0,480,640,480);b=(1,"DSI-2",0,0,640,480)
        self.assertEqual(order_panels([a,b]),(b,a))
        self.assertEqual(order_panels([(0,"DP-1",320,1080,1280,960),(1,"DSI-1",0,0,1920,1080)])[0][1],"DSI-1")
        with self.assertRaises(device.DisplayError):order_panels([a])
        with self.assertRaises(device.DisplayError):order_panels([a,(1,"DP-1",0,0,800,480)])
        with self.assertRaises(device.DisplayError):order_panels([a,(1,"DSI-2",640,480,640,480)])
        self.assertEqual(order_panels([a,(1,"DSI-2",640,480,640,480)],"DSI-2","DSI-1")[0][1],"DSI-2")
        self.assertEqual(canvas_point(640,480,1280,960,1280,960),(320,240))


    def test_rgds_plus_wayland_geometry(self):
        top=(1,"DSI-2",0,0,1024,768)
        bottom=(0,"DSI-1",0,768,1024,768)
        self.assertEqual(order_panels([bottom,top]),(top,bottom))
        self.assertEqual(order_panels([top,bottom],"DSI-2","DSI-1"),(top,bottom))
        self.assertEqual(order_panels([(0,"DSI-1 (LCD)",0,768,1024,768),top])[0],top)
        self.assertEqual(canvas_point(512,384,1024,768,1024,768),(320,240))
        self.assertEqual(canvas_point(1024,768,1024,768,1024,768),(640,480))
        for unrelated in ((0,"HDMI-1",0,768,1024,768),
                          (0,"DSI-10",0,768,1024,768),
                          (0,"DSI-1",0,768,640,480)):
            with self.assertRaises(device.DisplayError):
                order_panels([top,unrelated])
        with self.assertRaises(device.DisplayError):
            order_panels([top])

    def test_wayland_lifecycle(self):
        self._wayland_lifecycle(640,480)

    def test_plus_wayland_lifecycle(self):
        self._wayland_lifecycle(1024,768)

    def _wayland_lifecycle(self,width,height):
        s=Mock()
        s.SDL_InitSubSystem.return_value=0
        s.SDL_GetCurrentVideoDriver.return_value=b"wayland"
        s.SDL_GetNumVideoDisplays.return_value=2
        def bounds(i,r):
            p=C.cast(r,C.POINTER(Rect)).contents
            p.x,p.y,p.w,p.h=0,height*i,width,height
            return 0
        s.SDL_GetDisplayBounds.side_effect=bounds
        s.SDL_GetDisplayName.side_effect=lambda i:[b"DSI-2",b"DSI-1"][i]
        positions={}
        def create(title,x,y,w,h,flags):
            handle=10+len(positions);positions[handle]=x&0xffff
            return handle
        s.SDL_CreateWindow.side_effect=create
        s.SDL_SetWindowFullscreen.return_value=0
        s.SDL_CreateRenderer.return_value=20
        s.SDL_CreateTexture.return_value=30
        s.SDL_GetWindowID.side_effect=lambda h:h
        s.SDL_GetWindowDisplayIndex.side_effect=lambda h:positions[h]
        s.SDL_GetWindowFlags.return_value=0x1005
        s.SDL_UpdateTexture.return_value=0
        s.SDL_RenderClear.return_value=0
        s.SDL_RenderCopy.return_value=0
        def size(win,w,h):
            C.cast(w,C.POINTER(C.c_int)).contents.value=width
            C.cast(h,C.POINTER(C.c_int)).contents.value=height
        s.SDL_GetWindowSize.side_effect=size
        event=Event();event.button.type=0x401;event.button.windowID=11;event.button.button=1;event.button.x=width//2;event.button.y=height//2
        queue=[bytes(event)]
        def poll(p):
            if not queue:return 0
            C.memmove(p,queue.pop(0),C.sizeof(Event));return 1
        s.SDL_PollEvent.side_effect=poll
        with patch("smz3.portmaster_display.C.CDLL",return_value=s):
            d=WindowDisplay()
            self.assertEqual([p.name for p in d.panels],["DSI-2","DSI-1"])
            self.assertEqual(d.events(),[("touch","down",320,240)])
            self.assertIsNone(d.lease())
            self.assertTrue(d.leased)
            s.SDL_HideWindow.assert_called_once_with(10)
            before=s.SDL_RenderPresent.call_count
            d.show(0,C.addressof(d.panels[0].scratch),width*4)
            self.assertEqual(s.SDL_RenderPresent.call_count,before)
            d.show(1,C.addressof(d.panels[1].scratch),width*4)
            self.assertEqual(s.SDL_RenderPresent.call_count,before+1)
            # A persistent output move after RetroArch starts must fail safely.
            positions[11]=0
            d.next_check=0;d.bad_since=None
            d.verify_runtime(10)
            d.verify_runtime(10.3)
            with self.assertRaises(device.DisplayError):d.verify_runtime(11)
            positions[11]=1;d.verify_runtime(12)
            self.assertIsNone(d.bad_since)
            d.close()
            self.assertEqual(s.SDL_DestroyWindow.call_count,2)
            self.assertEqual(s.SDL_QuitSubSystem.call_count,1)

    def test_initial_wrong_placement_fails(self):
        d=WindowDisplay.__new__(WindowDisplay)
        d.sdl=Mock();d.placement=Mock(return_value=False)
        ticks=iter(float(n)/10 for n in range(100))
        with patch("smz3.portmaster_display.time.monotonic",side_effect=lambda:next(ticks)), \
             patch("smz3.portmaster_display.time.sleep"):
            with self.assertRaises(device.DisplayError):d.wait_for_placement()
        self.assertGreater(d.sdl.SDL_PumpEvents.call_count,1)

    def test_wa_config_preserves_session(self):
        with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ,{"ZELDA_DISPLAY_BACKEND":"wayland",
            "HOME":"/storage","WAYLAND_DISPLAY":"wayland-1","BANANA_TOP_ROTATION":"270","BANANA_TOP":"DSI-1",
            "BANANA_BOTTOM":"DP-1"},clear=True), patch("smz3.emu.subprocess.Popen") as proc, patch("smz3.emu.threading.Thread"):
            runner=emu.Emulator(command=["fake-ra"])
            runner.start("test.dat",tmp,{"native_core":"test.so","native_view":"4:3","top_monitor":2},None)
            runner.log.close()
            cfg=(Path(tmp)/"companion.cfg").read_text()
            self.assertIn('video_context_driver = "wayland"',cfg)
            self.assertIn('video_rotation = "0"',cfg)
            self.assertIn('video_monitor_index = "2"',cfg)
            self.assertEqual(proc.call_args.kwargs["env"]["HOME"],"/storage")
            self.assertNotIn("BANANA_NATIVE_MENU_ROTATION",proc.call_args.kwargs["env"])
            self.assertEqual(proc.call_args.kwargs["pass_fds"],())

if __name__=="__main__":unittest.main()
