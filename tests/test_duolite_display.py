import array
import ctypes as C
import os
import unittest
from unittest.mock import patch, MagicMock
from smz3 import device

class FakeDRM:
    def __init__(self, order, duo=True):
        self.duo=duo
        self.keep=[]
        self.res=device.Res()
        self.res.count_crtcs=2
        self.res.crtcs=self.mem(device.u32*2, 71,85)
        self.res.count_connectors=len(order)
        self.res.connectors=self.mem(device.u32*len(order), *order)
    def mem(self, typ, *v):
        a=typ(*v); self.keep.append(a);return a
    def ptr(self,a):
        self.keep.append(a);return C.pointer(a)
    def drmModeGetResources(self,fd):return self.ptr(self.res)
    def drmModeFreeResources(self,*_):pass
    def drmModeFreeConnector(self,*_):pass
    def drmModeFreeEncoder(self,*_):pass
    def drmModeGetConnector(self,fd,i):
        c=device.Connector();c.id=i;c.encoder_id=100+i
        if self.duo:
            c.type,c.type_id=(device.DSI,1) if i==1 else (device.DP,1)
            w,h=(1080,1920) if i==1 else (1280,960)
        else:
            c.type,c.type_id=device.DSI,i
            w,h=640,480
        c.connection=device.CONNECTED;c.count_modes=1
        m=device.ModeInfo();m.hdisplay=w;m.vdisplay=h;m.type=device.PREFERRED
        c.modes=self.mem(device.ModeInfo*1,m)
        c.count_encoders=1;c.encoders=self.mem(device.u32*1,100+i)
        return self.ptr(c)
    def drmModeGetEncoder(self,fd,i):
        e=device.Encoder();e.id=i
        e.possible_crtcs=3 if i==101 else 1
        e.crtc_id=0
        return self.ptr(e)

class DuoDisplayTests(unittest.TestCase):
    def panels(self,order,duo):
        d=device.Display.__new__(device.Display);d.drm=FakeDRM(order,duo)
        return d._panels(0)
    def test_duo_dp_and_crtc_pair_both_orders(self):
        with patch.dict(os.environ,dict(BANANA_TOP='DSI-1',BANANA_BOTTOM='DP-1',BANANA_TOP_ROTATION='270'),clear=True):
            for order in ((1,2),(2,1)):
                a,b=self.panels(order,True)
                self.assertEqual((a.name,b.name),('DSI-1','DP-1'))
                self.assertEqual((a.crtc,b.crtc),(85,71))
                self.assertEqual((a.physical_w,a.physical_h,a.w,a.h,a.rotation),(1080,1920,1920,1080,270))
                self.assertEqual((b.w,b.h,b.rotation),(1280,960,0))
    def test_rgds_both_orders(self):
        with patch.dict(os.environ,{},clear=True):
            for order in ((1,2),(2,1)):
                a,b=self.panels(order,False)
                self.assertEqual((a.name,b.name),('DSI-2','DSI-1'))
                self.assertEqual((a.w,a.h,a.rotation),(640,480,0))
                self.assertNotEqual(a.crtc,b.crtc)
    def test_pair_prefer_active(self):
        a,b=device.choose_crtc_pair([(0,71,True),(1,85,False)],[(0,71,False),(1,85,True)])
        self.assertEqual((a[1],b[1]),(71,85))
        self.assertIsNone(device.choose_crtc_pair([(0,71,False)],[(0,71,False)]))
    def test_inherited_lease_never_attempts_master(self):
        drm=MagicMock()
        with patch.dict(os.environ,{"BANANA_DRM_LEASE_FD":"12"},clear=True), \
             patch("smz3.device.C.CDLL",return_value=drm), \
             patch("smz3.device.glob.glob",return_value=["/fake/card0"]), \
             patch("smz3.device.os.open",return_value=17), \
             patch("smz3.device.os.close") as closed, \
             patch.object(device.Display,"_panels",return_value=[device.Panel(),device.Panel()]):
            with self.assertRaisesRegex(device.DisplayError,"Top-only port lease"):
                device.Display()
            drm.drmSetMaster.assert_not_called()
            closed.assert_called_once_with(17)

    def test_master_timeout_closes_fd_without_dropping_another_owner(self):
        drm=MagicMock();drm.drmSetMaster.return_value=-1
        with patch.dict(os.environ,{},clear=True), \
             patch("smz3.device.C.CDLL",return_value=drm), \
             patch("smz3.device.glob.glob",return_value=["/fake/card0"]), \
             patch("smz3.device.os.open",return_value=17), \
             patch("smz3.device.os.close") as closed, \
             patch("smz3.device.time.sleep"), \
             patch.object(device.Display,"_panels",return_value=[device.Panel(),device.Panel()]):
            with self.assertRaisesRegex(device.DisplayError,"Cannot acquire both DRM panels"):
                device.Display()
            self.assertEqual(drm.drmSetMaster.call_count,200)
            drm.drmDropMaster.assert_not_called()
            closed.assert_called_once_with(17)

    def test_rotation_corner_mapping(self):
        a=array.array("I",[1,2,3,4,5,6])
        out=array.array("I");out.frombytes(device.rotate270_words(a.tobytes(),3,2))
        self.assertEqual(list(out),[3,6,2,5,1,4])
        w,h=1920,1080
        a=array.array("I",[0])*(w*h)
        a[0],a[w-1],a[w*(h-1)],a[w*h-1]=1,2,3,4
        out=array.array("I");out.frombytes(device.rotate270_words(a.tobytes(),w,h))
        self.assertEqual((out[0],out[h-1],out[h*(w-1)],out[-1]),(2,4,1,3))

if __name__=='__main__':unittest.main()
