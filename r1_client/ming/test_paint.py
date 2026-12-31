"""World-space coverage and identical terrain seams on live patch rebuilds."""
import struct
import unittest
from . import jingtong as jt
from .scene import Patch,STEP,paint_bits
from .world import PLACES

VERTEX=struct.Struct('<3fI')

def vertices(patch):
    # Height-field material IDs span 9..29. At each
    # shared vertex both triangles (and all four cells) must agree.
    seen={}
    for x,y,z,bits in VERTEX.iter_unpack(patch.mesh):
        if not 9 <= ((bits>>24)&31) <= 29:continue
        key=x,z,y
        if seen.setdefault(key,bits)!=bits:
            raise AssertionError(('split vertex',key,seen[key],bits))
    return seen

class GroundPaint(unittest.TestCase):
    def test_mask_selector(self):
        for first in range(9,30):
            for second in [0,*range(9,26)]:
                for alpha in range(1,8):
                    x=paint_bits(first,second,alpha,217,121,203)
                    self.assertEqual((x>>24)&31,first)
                    self.assertEqual(x>>29,alpha)
                    self.assertEqual((x&1)|((x>>7)&6)|((x>>13)&24),second)
                    self.assertEqual(x&0xfcfcfe,0xcb79d9&0xfcfcfe)
            self.assertEqual(paint_bits(first,0,0,217,121,203),first<<24|0xcb79d9)

    def test_overlap(self):
        for name,offset in [('京师',(52,32)),('南京',(26,30)),('宁远',(0,44)),
                            ('沈阳',(0,44)),('苏州府',(44,0)),('喜峰口',(124,150)),
                            ('滦州',(144,-144)),('牛庄',(-200,42))]:
            p=PLACES[name]
            x,z=p.x+offset[0],p.z+offset[1]
            a=vertices(Patch(x,z))
            b=vertices(Patch(x+STEP,z-STEP))
            left={(u,v):(y,c) for (u,v,y),c in a.items() if abs(x-u)<=48 and abs(z-v)<=48}
            right={(u,v):(y,c) for (u,v,y),c in b.items() if abs(x-u)<=48 and abs(z-v)<=48}
            self.assertGreater(len(left),1600,name)
            mismatch=[(k,c,right.get(k)) for k,c in left.items() if c!=right.get(k)]
            self.assertFalse(mismatch[:3],(name,len(mismatch),mismatch[:3]))

    def test_city_to_countryside(self):
        p=Patch(jt.X+52,jt.Z+32)
        points=vertices(p)
        def material(dx,dz):
            x,z=jt.X+dx,jt.Z+dz
            y,=struct.unpack('<f',struct.pack('<f',p.heights[x,z]))
            return points[x,z,y]>>24
        self.assertEqual(material(14,13)&31,26)
        # City lawn and grassy verge no longer change shader at x=46.
        self.assertEqual(material(40,31)&31,material(48,31)&31)
        # The special Jing-Tong valley blends over a band, not one grid cell.
        levels={material(u,31)>>5 for u in range(50,74,2)}
        self.assertGreaterEqual(len(levels),6)
        self.assertEqual(material(78,31)&31,9)

if __name__=='__main__':unittest.main()
