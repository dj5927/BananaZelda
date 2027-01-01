import unittest
from unittest.mock import patch
from smz3 import device

class ModalInputTests(unittest.TestCase):
    def test_right_stick_axis_pairs_and_hysteresis(self):
        self.assertEqual(device.right_stick_x_axis([0,1,3,4,2,5]),3)
        self.assertEqual(device.right_stick_x_axis([0,1,2,5]),2)
        self.assertIsNone(device.right_stick_x_axis([0,1]))
        stick=device.TabStick(-32768,32767,0)
        for v in (99,-250,4000,-5000,14000,20000):self.assertEqual(stick.feed(v),0)
        self.assertEqual(stick.feed(25000),1)
        self.assertEqual(stick.feed(32767),0)
        self.assertEqual(stick.feed(-25000),0)
        self.assertEqual(stick.feed(0),0)
        self.assertEqual(stick.feed(-25000),-1)
        stick.reset(-30000);self.assertEqual(stick.feed(-32000),0)
        self.assertEqual(stick.feed(0),0);self.assertEqual(stick.feed(25000),1)
        unsigned=device.TabStick(0,255,127);self.assertEqual(unsigned.feed(250),1)
        unsigned.feed(128);self.assertEqual(unsigned.feed(5),-1)

    def test_plus_board_detection(self):
        from types import SimpleNamespace
        from unittest.mock import mock_open
        for board,expected in ((b'rgds-plus',True),(b'rgds',False),(b'duolite-plus',False)):
            with patch("smz3.device.subprocess.run",return_value=SimpleNamespace(stdout=board)):
                self.assertEqual(device.rgds_plus_single_stick(),expected)
        for model,expected in ((b"Anbernic RG DS Plus\\0",True),(b"Anbernic RG DS\\0",False),(b"Retroid Pocket Duo Lite Plus\\0",False)):
            with patch("smz3.device.subprocess.run",side_effect=OSError),patch("builtins.open",mock_open(read_data=model)),patch.dict(device.os.environ,{},clear=True):
                self.assertEqual(device.rgds_plus_single_stick(),expected)

    def test_plus_phantom_axes_ignore_without_grab(self):
        inp=device.Input.__new__(device.Input);inp.single_stick=True;inp.tab_stick_enabled=True
        inp.modal_capture=False;inp.modal_release=False
        inp.devices={10:{"touch":None,"axes":[0,1,3,4],"down":set(),"tab_axis":3,
                         "tab_stick":device.TabStick(-32768,32767,0)}}
        inp.share=lambda fd:[]
        # The Plus advertises RX/RY although only the physical left stick exists.
        with patch("smz3.device.fcntl.ioctl") as ioctl:
            inp.setup_tab_stick(10)
            ioctl.assert_not_called()
        self.assertNotIn("tab_axis",inp.devices[10])
        self.assertIsNone(device.right_stick_x_axis([0,1,3,4],True))
        raw=b"".join(device.EVENT.pack(0,0,device.EV_ABS,a,v) for a,v in
                     ((0,30000),(1,-30000),(3,30000),(4,-30000),(3,-30000)))
        with patch("smz3.device.os.read",return_value=raw):
            self.assertEqual(inp.read(10),[])
        # The real pad axes stay present and the underlying movement remains untouched.
        self.assertEqual(inp.devices[10]["axes"],[0,1,3,4])
        self.assertEqual(device.right_stick_x_axis([0,1,3,4],False),3)

    def test_real_event_decoder_only_right_horizontal(self):
        inp=device.Input.__new__(device.Input);inp.tab_stick_enabled=True;inp.modal_capture=False
        inp.devices={10:{'touch':None,'tab_axis':3,'tab_stick':device.TabStick(-32768,32767,0),'down':set()}}
        inp.share=lambda fd:[]
        def feed(seq):
            data=b''.join(device.EVENT.pack(0,0,device.EV_ABS,a,v) for a,v in seq)
            with patch('smz3.device.os.read',return_value=data):return inp.read(10)
        self.assertEqual(feed([(0,30000),(1,-30000),(4,30000),(3,2000),(3,30000),(3,32000)]),[('rightstick',1)])
        self.assertEqual(feed([(3,0),(3,-30000)]),[('rightstick',-1)])
        inp.modal_capture=True;self.assertEqual(feed([(3,0),(3,30000)]),[])
        inp.modal_capture=False;inp.devices[10]['down'].add(316)
        self.assertEqual(feed([(3,0),(3,-30000)]),[])
        inp.devices[10]['down'].clear();inp.modal_release=True
        self.assertEqual(feed([(3,0),(3,30000)]),[])
        inp.modal_release=False
        self.assertEqual(feed([(3,0),(3,-30000)]),[('rightstick',-1)])

    def test_modal_grab_and_deferred_release(self):
        inp=device.Input.__new__(device.Input);inp.playing=True;inp.modal_capture=False;inp.modal_release=False
        inp.devices={10:{'path':'pad','touch':None,'down':set(),'known':None,'axes':[0,1,3],'tab_axis':3},
                     11:{'path':'f','touch':None,'down':set(),'known':None,'axes':[]},
                     12:{'path':'lcd','touch':object()}}
        grabs=[];injected=[];inp.grab=lambda fd,on:grabs.append((fd,on));inp.held=lambda fd:set(inp.devices[fd]['down'])
        inp.resync=lambda fd:[];inp.inject=lambda fd,events:injected.append((fd,events));inp.stick_events=lambda fd,axes:[(device.EV_ABS,a,0) for a in axes]
        inp.capture_menu(True);self.assertEqual(grabs,[(10,True),(11,True)])
        # Navigation stays grabbed after F is released. The virtual gamepad
        # never sees the menu's A press, even when A closes the screen.
        inp.devices[10]['down'].add(305);inp.share(10)
        self.assertEqual(grabs,[(10,True),(11,True)])
        inp.capture_menu(False);self.assertEqual(grabs,[(10,True),(11,True),(11,False)])
        self.assertTrue(inp.modal_release)
        inp.devices[10]['down'].clear();inp.share(10);inp.finish_menu_release()
        self.assertEqual(grabs[-1],(10,False));self.assertFalse(inp.modal_release)
        self.assertIn((10,[(device.EV_ABS,0,0),(device.EV_ABS,1,0)]),injected)
        self.assertIsNone(inp.devices[10]['known'])
        inp.capture_menu(True);inp.give_back();self.assertFalse(inp.modal_capture);self.assertIsNone(inp.devices[11]['known'])

if __name__=='__main__':unittest.main()