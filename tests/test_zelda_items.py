import threading
import unittest
from smz3 import zelda_items

class MockEmu:
    def __init__(self,status=1):
        self.running=True;self.paused=False;self.lock=threading.RLock()
        self.box=bytearray(16);self.box[:5]=zelda_items.MAGIC
        self.writes=[];self.status=status
    def read(self,addr,n):
        assert addr==zelda_items.ADDRESS and n==16
        return bytes(self.box)
    def write(self,addr,data):
        assert addr==zelda_items.ADDRESS+5 and len(data)==4
        self.writes.append((addr,data))
        self.box[5:9]=data
        self.box[8]=0;self.box[9]=data[0];self.box[10]=self.status
        if self.status==1:self.box[11]=data[1]

class ItemTests(unittest.TestCase):
    def snapshot(self):
        return {'playing':True,'equip_ready':True,'inventory_raw':bytes((1,2,1,3,2,1,1,1,1,1,1,1,3,1,1,0,1,1,1,2)), 'selected_item':0}
    def test_available_and_shared_slots(self):
        s=self.snapshot()
        for key in zelda_items.SLOTS:
            self.assertEqual(zelda_items.selectable(key,s),key not in ('mushroom','shovel'))
        for gear in ('sword','shield','mail','glove','boots','flippers','pearl','bottle','missing'):
            self.assertFalse(zelda_items.selectable(gear,s))
        s['selected_item']=5
        self.assertTrue(zelda_items.is_selected('powder',s));self.assertFalse(zelda_items.is_selected('mushroom',s))
        s['selected_item']=13
        self.assertTrue(zelda_items.is_selected('flute',s));self.assertFalse(zelda_items.is_selected('shovel',s))
    def test_write_is_only_isolated_mailbox(self):
        s=self.snapshot();e=MockEmu();before=s['inventory_raw']
        ok,_=zelda_items.equip(e,'bombs',s);self.assertTrue(ok)
        self.assertEqual(e.writes,[(zelda_items.ADDRESS+5,b'\x01\x04\x03\xa5')]);self.assertEqual(s['selected_item'],4)
        self.assertEqual(s['inventory_raw'],before)
    def test_core_denial_preserves_selected(self):
        s=self.snapshot();s['selected_item']=1;e=MockEmu(4)
        ok,_=zelda_items.equip(e,'powder',s);self.assertFalse(ok);self.assertEqual(s['selected_item'],1)
    def test_no_command_while_busy_or_unowned(self):
        s=self.snapshot();e=MockEmu();e.paused=True
        self.assertFalse(zelda_items.equip(e,'bombs',s)[0]);e.paused=False
        self.assertFalse(zelda_items.equip(e,'mushroom',s)[0])
        self.assertFalse(zelda_items.equip(e,'sword',s)[0]);s['equip_ready']=False
        self.assertFalse(zelda_items.equip(e,'bombs',s)[0]);self.assertFalse(e.writes)

if __name__=='__main__':unittest.main()