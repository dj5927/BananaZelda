"""Map latency regressions. No game assets required for the normal unit tests."""
import hashlib
import os
from pathlib import Path
import tempfile
import time
import unittest
from unittest.mock import patch, Mock

from smz3 import mapmaker
from smz3.zelda_mapcache import MapCache, door_graph, near_keys, valid, read_rom

class Backend:
    def __init__(self):self.images={}
    def image(self,key,w,h,pixels,bottom):self.images[key]=(w,h,pixels)
    def drop(self,key):self.images.pop(key)


class MapCacheTests(unittest.TestCase):
    def test_lookahead_uses_door_links(self):
        graph=door_graph()
        self.assertEqual(near_keys(graph,'z0',None),['r104','z1'])
        self.assertEqual(near_keys(graph,'r061',(32,6)),['r051','z0'])
        self.assertEqual(near_keys(graph,'r104',(48,62)),['z0'])
        self.assertIn('r104',near_keys(graph,'z0',(144,180)))
        self.assertTrue(all(len(near_keys(graph,'r%03x'%r,(32,32)))<=3
                            for r in range(len(mapmaker.PLACES['main']))))
        self.assertFalse(valid('../saves'))
        self.assertFalse(valid('rfff'))

    def test_size_subset_preserves_existing_pixels(self):
        pixels=[((i*7)%256,(i*29)%256,(i*13)%256) for i in range(64)]
        all_sizes=mapmaker._small(pixels)
        self.assertEqual(mapmaker._small(pixels,(6,)),all_sizes[:1])
        self.assertEqual(mapmaker._small(pixels,(2,1)),all_sizes[2:])
        self.assertEqual(mapmaker._small(pixels,(1,6)),[all_sizes[3],all_sizes[0]])

    def test_world_pixel_independent_reference(self):
        # Synthetic bytes: check arbitrary map pixels against an independent
        # index computation, including Dark World's replacement region.
        import struct
        rom=bytes(range(256))*8192
        for dark in (0,1):
            w,h,pixels=mapmaker.world(rom,dark)
            self.assertEqual((w,h),(264,264))
            for x,y in ((0,0),(131,131),(263,263),(27,53),(130,145),(49,13)):
                sx,sy=x+124,y+124; tx,ty=sx//8,sy//8
                if dark and 16<=tx<48 and 16<=ty<48:
                    tile=rom[0x55739+(ty-16)*32+(tx-16)]
                else:
                    q=(ty//32)*2+tx//32
                    tile=rom[0x54739+q*1024+(ty%32)*32+(tx%32)]
                n=rom[0xC4000+tile*64+(sy%8)*8+(sx%8)]&127
                color=struct.unpack_from('<H',rom,0x55B39+dark*256+n*2)[0]
                expected=bytes(((color>>s&31)<<3|(color>>s&31)>>2) for s in (0,5,10))+b'\xff'
                self.assertEqual(pixels[(y*w+x)*4:(y*w+x)*4+4],expected)

    def test_cache_keeps_old_files_and_bounds_textures(self):
        with tempfile.TemporaryDirectory() as tmp:
            b=Backend(); c=MapCache(b,'unopened.sfc',tmp)
            with patch.object(c,'_request') as request:
                for r in range(6):
                    key='r%03x'%r; image=bytes(384*384*4)
                    mapmaker._keep(str(c.root/key),{key:(384,384,image)})
                    self.assertTrue(c.service(key))
                self.assertEqual(len(b.images),5)
                self.assertNotIn('r000',b.images)
                self.assertTrue((c.root/'r000').is_file())
                self.assertTrue(c.service('r000'))
                self.assertEqual(len(b.images),5)
                (c.root/'z1').write_bytes(b'bad')
                self.assertFalse(c.service('z1'))
                request.assert_called_with('z1',force=True)
                # A later revisit must request the repair even if the original
                # force request was displaced by a newer visible room.
                self.assertFalse(c.service('z1'))
                request.assert_called_with('z1',force=True)
            c.close()

    @unittest.skipUnless(os.getenv('ZELDA_QA_ROM'),'owner-local ROM optional')
    def test_real_worker_prefetch_and_repair(self):
        path=Path(os.environ['ZELDA_QA_ROM']); read_rom(path)
        with tempfile.TemporaryDirectory() as tmp:
            b=Backend(); c=MapCache(b,path,tmp)
            def wait(key,pos=None):
                until=time.monotonic()+25
                while not c.service(key,pos):
                    self.assertLess(time.monotonic(),until,(key,c.failed)); time.sleep(.02)
            def prefetch(key):
                until=time.monotonic()+25
                while not (c.root/key).is_file():
                    self.assertLess(time.monotonic(),until,key);time.sleep(.02)
            try:
                wait('z0'); pid=c.job.pid
                prefetch('r104');wait('r104',(32,32));self.assertEqual(c.job.pid,pid)
                wait('r061',(32,8));prefetch('r051');wait('r051')
                self.assertEqual(c.job.pid,pid)
                self.assertEqual(hashlib.sha256(b.images['r104'][2]).hexdigest(),
                                 hashlib.sha256(mapmaker.Rooms(read_rom(path)).draw(0x104,mapmaker.PLACES['main'][0x104],sizes=(384,))[384]).hexdigest())
                (c.root/'r040').write_bytes(b'bad');wait('r040')
                self.assertTrue((c.root/'z0').is_file())
            finally:
                child=c.job;c.close()
                if child:self.assertIsNotNone(child.poll())

if __name__=='__main__':unittest.main()