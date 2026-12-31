"""Scenario damage must be stable and must not displace a walkable surface."""
import unittest
from unittest.mock import patch

from . import liao, siege
from .models import Mesh, MODEL_MATERIALS, settlement
from .scene import Patch, STEP
from .test_paint import vertices
from .world import PLACES


class Siege(unittest.TestCase):
    def test_scenario(self):
        contested={k for k,v in liao.ALL_TOWNS.items() if v[0].startswith(liao.MARCH)}
        self.assertEqual(set(siege.YARDS),contested)
        self.assertEqual({k for k in PLACES if siege.strikes(k)},contested)
        for name in contested:
            self.assertGreaterEqual(len(siege.YARDS[name]),2)
            self.assertEqual(siege.intensity(name,42,43),2)
            for u,v,_ in siege.strikes(name):
                self.assertEqual(siege.intensity(name,u,v),7)
        self.assertEqual(siege.intensity('京师',0,0),0)
        self.assertIsNone(siege.wreck('右屯','覆瓦廒房',-21,-13))

    def test_ruins_and_clearance(self):
        for name,yards in siege.YARDS.items():
            with self.subTest(name=name):
                p=PLACES[name]
                town=settlement(p)
                with patch.object(siege,'strikes',return_value=()):
                    intact=settlement(p)
                self.assertEqual(town.blocks,intact.blocks)
                self.assertEqual(town.deck,intact.deck)
                for (x,z),kind in yards.items():
                    ruined=siege.wreck(name,kind,x,z)
                    self.assertEqual(ruined.faces,siege.wreck(name,kind,x,z).faces)
                    self.assertTrue(set(t for _,_,t in ruined.faces)<=MODEL_MATERIALS)
                    bounds=[box for box in town.blocks if box[0]<x<box[2] and box[1]<z<box[3]]
                    a,b,c,d=min(bounds,key=lambda q:(q[2]-q[0])*(q[3]-q[1]))
                    self.assertTrue(all(a<=x+u<=c and b<=z+v<=d
                                        for face,_,_ in ruined.faces for u,_,v in face))
                    # Ensure the replacement was actually used by the district.
                    face,color,mat=ruined.faces[0]
                    self.assertIn(([(x+u,h,z+v) for u,h,v in face],color,mat),town.faces)
                debris=Mesh()
                siege.scatter(debris,name)
                self.assertFalse(debris.blocks)
                self.assertLess(max(y for face,_,_ in debris.faces for _,y,_ in face),.16)

    def test_street_bits_and_patch_overlap(self):
        p=PLACES['右屯']
        a=vertices(Patch(*p.xy))
        b=vertices(Patch(p.x+STEP,p.z-STEP))
        levels=set()
        for key,bits in a.items():
            x,z,_=key
            u,v=x-p.x,z-p.z
            if max(abs(u),abs(v))>40:continue
            self.assertEqual(bits,b.get(key))
            self.assertIn((bits>>24)&31,(27,28))
            self.assertEqual(bits>>29,siege.intensity(p.name,u,v))
            # No terrain layer selector should steal bits from the road gap
            # or from a flat courtyard's exact up-normal.
            self.assertEqual((bits>>8)&65535,0x8080)
            levels.add(bits>>29)
        self.assertEqual(levels,set(range(2,8)))
