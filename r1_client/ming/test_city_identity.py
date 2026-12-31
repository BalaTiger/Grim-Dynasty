"""Protect the distinction between active street design and weather."""
import unittest
from .city_design import BRIDGES, CROSSINGS, COMMISSIONS, ROLES, plan, paved
from .crossings import city_spans
from .models import foundations, narrow_slots
from .runtime import VIEWS
from .scene import Patch, town_mesh
from .world import PLACES

class CityDesign(unittest.TestCase):
    def test_town_index(self):
        for specs,index in ((CROSSINGS,BRIDGES),(COMMISSIONS,ROLES)):
            self.assertEqual(sum(len(names.split()) for names in specs.values()),len(index))
            self.assertFalse(set(index)-PLACES.keys())
        names={p.name:plan(p) for p in PLACES.values()}
        self.assertGreaterEqual(len({q.role for q in names.values()}),40)
        for p in PLACES.values():
            q=names[p.name]
            self.assertTrue(q.land and q.role and q.side in (-1,1))
            self.assertEqual(bool(q.bridge),p.bridge)
            self.assertEqual(sum(s.kind=='bridge' for s in city_spans(p)),int(p.bridge))
            self.assertTrue(all(paved(q,0,z) for z in range(-16,45)))
        self.assertEqual(names['崖州'].bridge,'')
        self.assertEqual(names['苏州府'].bridge,'石拱')
        self.assertEqual(names['雅州'].bridge,'廊桥')
        self.assertEqual(names['通州'].bridge,'木梁')
        self.assertNotEqual(names['通州'].role,names['月港'].role)
        self.assertNotEqual(names['重庆府'].role,names['成都府'].role)
        self.assertNotEqual(names['琼州府'].role,names['崖州'].role)
        self.assertNotEqual(names['延平府'].role,names['厦门'].role)

    def test_entrances_and_water(self):
        for name in ('苏州府','崖州','通州','月港'):
            p=PLACES[name]
            scene=Patch(*p.xy)
            def at(u,v):
                return scene.surface(p.x+u,p.z+v)
            self.assertEqual(at(0,8),(0.,'ground'))
            self.assertFalse(list(narrow_slots(list(foundations(p,town_mesh(p))))))
            if name=='苏州府':
                self.assertEqual(at(0,-6),(5.,'bridge'))
                self.assertIsNone(scene.surface(p.x,p.z-6,0))
                self.assertIsNone(at(-10,4))
                self.assertIsNone(at(-10,17))
                self.assertTrue(all(at(-11,k) is None for k in range(0,55)))
                for key in ('苏州竹岸','苏州民居檐下'):
                    self.assertIsNotNone(scene.surface(*VIEWS[key]),key)
            elif name=='崖州':
                self.assertTrue(all(at(u,-5)==(0.,'ground') for u in range(-3,4)))
                self.assertIsNone(at(9,-5))
                self.assertEqual(at(0,-6),(0.,'ground'))
            else:
                self.assertIsNone(at(28*plan(p).side,8))
                self.assertEqual(at(0,-6)[1]=='bridge',name=='通州')
        town_mesh.cache_clear()

    def test_distinct_footprints(self):
        from .check_city_identity import sample
        for a,b in (('苏州府','崖州'),('通州','月港'),('嘉峪关','宁远'),
                    ('镇沅府','黎平府'),('平遥','景德镇')):
            areas=[]
            for name in (a,b):
                row=sample(PLACES[name])[1]
                self.assertFalse(row['slits'],name)
                self.assertFalse(row['overlaps'],name)
                areas.append(int(row['grid'],16))
            x,y=areas
            self.assertLess((x&y).bit_count()/(x|y).bit_count(),.75,(a,b))
