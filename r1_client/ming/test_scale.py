"""Regression tests for the exported head and boot proportions, doors and walkways."""
from pathlib import Path
import struct
import unittest

from .models import Mesh, bridge_height
from .scale import HEADS, METRES_PER_UNIT, PLINTH, RAIL_TOP, SOLE, CROWN, facade


class HumanScale(unittest.TestCase):
    def test_exported_dimensions(self):
        raw=Path(__file__).with_name('armor.bin').read_bytes()
        magic,nv,_=struct.unpack_from('<4sII',raw)
        self.assertEqual(magic,b'GD14')
        starts=[180+b*52 for _,_,b in struct.iter_unpack('<III',raw[12:180])]+[180+nv*52]
        def vertices(i):
            return struct.iter_unpack('<8f4B4f',raw[starts[i]:starts[i+1]])
        self.assertAlmostEqual(HEADS,7.8,delta=.05)
        # Measure only skin (excluding the hat, veil and rear hair). Allow the
        # relaxed head pitch to lower the front of the jaw by about 1 cm.
        tops=[]
        for i in range(3):
            # Family is stable across complexion paint and graded eyelids.
            face=[p for p in vertices(i) if (round(p[7]*256)>>5)&7==5]
            chin,top=min(p[1] for p in face if p[2]>.045),max(p[1] for p in face)
            self.assertAlmostEqual((top-SOLE)*METRES_PER_UNIT,1.78,delta=.012)
            self.assertAlmostEqual((top-SOLE)/(top-chin),HEADS,delta=.3)
            temple=max(p[0] for p in face if p[1]>2.40)
            self.assertAlmostEqual(temple*2*METRES_PER_UNIT,.153,delta=.009)
            tops.append(max(p[1] for p in vertices(i)))
        self.assertLess(max(tops)-SOLE,facade('town',10)[1])
        for i in (12,13):
            foot=[p for p in vertices(i) if p[0]>0 and p[1]<.08]
            self.assertAlmostEqual(min(p[1] for p in foot),SOLE,places=5)
            for axis,target in [(0,.132),(2,.296)]:
                col=[p[axis] for p in foot]
                self.assertAlmostEqual((max(col)-min(col))*METRES_PER_UNIT,target,delta=.012)

    def test_shoulder_and_thigh_fit(self):
        raw=Path(__file__).with_name('armor.bin').read_bytes()
        _,nv,_=struct.unpack_from('<4sII',raw)
        table=list(struct.iter_unpack('<III',raw[12:180]))
        data=memoryview(raw)[180:180+52*nv]
        triangles=memoryview(raw)[180+52*nv:]
        # Both shoulder pivots lie in this plane to within 0.3 mm.
        # Intersect actual edges. The hat and the wider elbow span should
        # have no effect on this measurement.
        y=2.0138
        def section(part):
            start,count,base=table[part]
            positions=list(struct.iter_unpack('<2f44x',data[base*52:table[part+1][2]*52]))
            xs=[]
            for a,b,c in struct.iter_unpack('<3H',triangles[2*start:2*(start+count)]):
                for i,j in ((a,b),(b,c),(c,a)):
                    x0,y0=positions[i]
                    x1,y1=positions[j]
                    if min(y0,y1)<=y<max(y0,y1):
                        xs.append(x0+(x1-x0)*(y-y0)/(y1-y0))
            return xs
        for chest,pads in ((3,6),(4,7),(5,6)):
            xs=section(chest)+section(pads)
            width=(max(xs)-min(xs))*METRES_PER_UNIT
            self.assertTrue(.54<width<.60,width)
        # Both guards must follow their own thigh, including the rolled
        # bottom edge. A pelvis-only guard clips through a high stride.
        guards={18:0,19:0}
        for p in struct.iter_unpack('<8f4B4f',data[table[4][2]*52:table[5][2]*52]):
            x,y,z=p[:3]
            if .95<y<1.21 and z>.10 and (int(p[7])&255)>200:
                thigh=18 if x>0 else 19
                self.assertEqual(p[8],thigh)
                self.assertGreater(p[12],.90)
                guards[thigh]+=1
        self.assertGreater(min(guards.values()),50)

    def test_halls(self):
        for style,width in [('town',6),('town',10),('capital',13),('fort',7)]:
            roof,clear,door=facade(style,width)
            self.assertGreater(roof-.62,PLINTH+clear)
            self.assertGreater(clear,CROWN-SOLE+.43)
            m=Mesh()
            m.hall(0,0,width,6,style)
            self.assertEqual(m.blocks,[(-(width+.65)/2,-3.325,(width+.65)/2,3.325)])
            # Measure both entry stairs and the underside of each lintel.
            for s in (-1,1):
                heights=set()
                for pts,_,_ in m.faces:
                    xs,ys,zs=zip(*pts)
                    if min(s*z for z in zs)<2 or min(xs)>=0 or max(xs)<=0:continue
                    if max(ys)-min(ys)<1e-5:heights.add(round(ys[0],4))
                self.assertTrue({PLINTH/2,PLINTH,round(PLINTH+clear+.09,4)}<=heights)

    def test_bridge(self):
        self.assertAlmostEqual(RAIL_TOP*METRES_PER_UNIT,.95,delta=.01)
        m=Mesh()
        m.bridge(0,0,True)
        self.assertEqual(len(m.deck),44)
        for quad in m.deck:
            for x,y,z in quad:
                self.assertEqual(abs(z),3)
                self.assertEqual(y,bridge_height(x))
        passage=[y for pts,_,_ in m.faces for x,y,z in pts if abs(x)<6 and abs(z)<=3.1]
        self.assertGreater(min(passage),CROWN-SOLE+.6)
