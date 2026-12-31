"""Regression coverage for material packing, hook identity and moving trim."""
import math
from struct import iter_unpack
import unittest
from . import textiles as tx, liao_art, liaonan_art, siege
from .scene import Patch, Mesh, PLACES
from .models import MODEL_MATERIALS
from random import Random


def panel(face,offset=(0,0,0),towns=()):
    patch=Patch.__new__(Patch)
    patch.mesh=bytearray()
    patch.towns=towns
    pts,c,mat=face
    patch.visual([tuple(x+y for x,y in zip(p,offset)) for p in pts],c,mat)
    return list(iter_unpack('<3fI',patch.mesh))


def cloth(model,kind):
    return [face for face in model.faces if face[2]==kind]


class Textiles(unittest.TestCase):
    def test_capital_bays(self):
        p=PLACES['京师']
        m=Mesh()
        for x in (13,17,21):m.flag(x,16)
        bays=cloth(m,tx.FLAG)
        self.assertEqual(len(bays),3)
        stamps=set()
        cuts=set()
        for face in bays:
            loc=(p.x,0,p.z)
            mesh=panel(face,loc,[p])
            self.assertEqual(mesh,panel(face,loc,[p]))
            tags={bits>>9 for x,y,z,bits in mesh}
            self.assertEqual(len(tags),1)
            stamp=tags.pop()&255
            stamps.add(stamp>>6)
            pins={x for x,y,z,k in mesh if (k>>5)&15==0}
            self.assertEqual(len(pins),31)
            self.assertTrue(all(abs(y-6.65)<.001 for x,y,z,k in mesh if k&480==0))
            cuts.add(tuple(round(y,3) for x,y,z,k in mesh if k&480==480))
        self.assertEqual(len(stamps),3)
        self.assertEqual(len(cuts),3)

    def test_light_wear_keeps_the_header_and_frays_the_hem(self):
        city=PLACES['京师']
        for x in (21,37,53,69):
            m=Mesh()
            m.flag(x,16)
            face,=cloth(m,tx.FLAG)
            mesh=panel(face,(city.x,0,city.z))
            self.assertEqual((mesh[0][3]>>15)&3,0)
            # Full panel, no through-holes, at least two loose threads.
            self.assertGreaterEqual(len(mesh),30*15*6+2*3)
            bottom=face[0][-1][1]
            wear=max(y-bottom for _,y,_,k in mesh if k&480==480)
            self.assertTrue(.075<wear<.23,wear)
            self.assertTrue(all(abs(y-face[0][0][1])<.001 for _,y,_,k in mesh if k&480==0))

    def test_assembly_reuse_and_siege(self):
        self.assertTrue(tx.MATERIALS<=MODEL_MATERIALS)
        self.assertEqual({m&31 for m in tx.MATERIALS},{31})
        m=Mesh()
        liao_art.standard(m,0,0)
        face,=cloth(m,tx.STANDARD)
        a,b=(panel(face,(x,0,0)) for x in (0,101))
        self.assertNotEqual(a[0][-1]>>9&255,b[0][-1]>>9&255)
        for x in range(24):
            key,calm=tx.identity((x,5,0),tx.STANDARD,0)
            other,burnt=tx.identity((x,5,0),tx.STANDARD,7)
            self.assertEqual(key,other)
            self.assertGreaterEqual(burnt>>6,max(2,calm>>6))
        siege.streamer(m,Random(25),0,0,0)
        remains,=cloth(m,tx.REMNANT)
        self.assertTrue(all((k>>15)&3==3 for x,y,z,k in panel(remains)))

    def test_reserved_materials_and_rotated_sail(self):
        m=Mesh()
        m.stall(1,1,0x78291f)
        m.lamp(3,4,5,scale=.8)
        self.assertEqual(len(cloth(m,tx.CANVAS)),6)
        self.assertEqual(len(cloth(m,tx.FRINGE)),11)
        liaonan_art.hull(m,100,0,-110,1.18,math.pi/2,'军')
        self.assertEqual(len(cloth(m,tx.SAIL)),48)
        pennant,=cloth(m,tx.RIBBON)
        self.assertEqual(pennant[1],tx.PENNANT_RED)
        self.assertEqual(len(panel(pennant)),5*15*6)
        for face in m.faces:
            if face[2] not in tx.MATERIALS:continue
            data=panel(face)
            self.assertEqual(len(data)%3,0)
            self.assertEqual({k>>24 for x,y,z,k in data},{face[2]})
            corners={k&511:(x,y,z) for x,y,z,k in data}
            for p,key in zip(face[0],(0,30,510,480)):
                self.assertLess(math.dist(p,corners[key]),.0001)

    def test_field_seam(self):
        p=PLACES['京师']
        m=Mesh()
        m.flag(13,16)
        one,=cloth(m,tx.FLAG)
        data=panel(one,(p.x,0,p.z),[p])
        # Same world-space support rebuilt under a different patch origin.
        shifted=([(x+24,y,z-24) for x,y,z in one[0]],*one[1:])
        self.assertEqual(data,panel(shifted,(p.x-24,0,p.z+24),[p]))
