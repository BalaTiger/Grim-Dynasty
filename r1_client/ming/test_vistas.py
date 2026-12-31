"""Test the negative space as well as the reveal and both sides of a door."""
import os
import unittest
from importlib.util import module_from_spec, spec_from_file_location
from math import dist
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import patch
from . import vistas as v, grotto
from .check_vistas import HERE,DetourPaths
from .runtime import World
from .scene import Patch, STEP


class Vistas(unittest.TestCase):
    def test_water_gorge_and_land_bridge(self):
        grid={(i,j):0. for i in range(-44,45,2) for j in range(-45,46,2)}
        p=SimpleNamespace(heights=grid,water=set(),steep=set(),surface=lambda *_:(0.,'ground'))
        def look():
            return v.witness(p,(0,-1),(-16,-1),1,0,p.water|p.steep)
        self.assertIsNone(look()) # plain
        p.water={(i,j) for i in range(-4,6,2) for j in range(-41,40,2)}
        self.assertIsNone(look()) # opposite bank looks dry, no crossing
        p.water={q for q in p.water if q[1]<35}
        a,b=look()
        self.assertGreater(a,4)
        self.assertNotIn((a-1,b-1),p.water)
        p.water.add((-16,-1))
        self.assertIsNone(look()) # don't target the river itself
        p.steep={(i,j) for i in range(-4,6,2) for j in range(-41,40,2)}
        p.water.clear()
        for i,j in grid:
            if i>=2:grid[i,j]=7
        self.assertIsNone(look()) # isolated cliff
        p.steep={q for q in p.steep if q[1]<27}
        self.assertIsNotNone(look())

    def test_streaming_and_discovery(self):
        a=Patch(11932,-26028)
        b=Patch(11932-STEP,-26028-STEP)
        door=next(s for s in a.sights if s.kind=='藏兵硐')
        self.assertIn(door,b.sights)
        self.assertTrue(door.approached(a,(door.x-5,door.y,door.z)))
        a.water.add((door.x-3,door.z-1))
        self.assertFalse(door.approached(a,(door.x-5,door.y,door.z)))

    def test_all_gallery_routes(self):
        for k in v.CAVES:
            for mirror in (0,1):
                with self.subTest(cave=k,mirror=mirror), TemporaryDirectory() as folder:
                    terrain=grotto.Grotto(v.Sight(1,0,2,0,1,k,mirror,()))
                    nav=DetourPaths(triangles=terrain.nav,session_dir=folder,exe_path=str(HERE.parent/'ming_nav.exe'))
                    try:
                        nav.require_running()
                        for a,b in zip([grotto.ENTRY,*terrain.rooms],[*terrain.rooms,(1,16)]):
                            start,end=(a[0],grotto.BED,a[1]),(b[0],grotto.BED,b[1])
                            path=nav.query(start,end)
                            self.assertTrue(path,(a,b))
                            self.assertLess(dist(path[0],start),.65)
                            self.assertLess(dist(path[-1],end),.65)
                    finally:
                        nav.close()

    def test_enter_read_map_and_return(self):
        spec=spec_from_file_location('driver',HERE.parent/'drive-d3d.py')
        mod=module_from_spec(spec)
        spec.loader.exec_module(mod)
        for name in ('古槐坡崖脚','八里庄藏兵硐'):
            with self.subTest(start=name),TemporaryDirectory() as folder,patch.dict(os.environ,
                    R1_STREAM_SCENE='1',MING_CAPTURE='1',MING_START=name,MING_HIDE_TITLE='1',MING_GROTTO=''):
                w=World()
                d=mod.Driver(session_id=os.getpid(),work_dir=folder,world=w)
                def advance():
                    for _ in range(1800):
                        d.tick(1/60)
                        w.stream(d)
                        if not d.route and not w.intent:return
                    self.fail('movement did not stop')
                try:
                    s=min((q for q in w.patch.sights if q.door),key=lambda q:dist(d.pos[::2],(q.x,q.z)))
                    self.assertEqual(w.atlas.discovered[s.x,s.z],s.kind)
                    self.assertFalse(w.event(d,2,s.x,s.z))
                    self.assertTrue(w.event(d,1,s.x,s.z))
                    w.event(d,3,0,0)
                    w.event(d,3,0,0)
                    self.assertIsNone(w.intent)
                    self.assertTrue(w.event(d,1,s.x,s.z))
                    advance()
                    self.assertEqual(w.inside,s)
                    self.assertTrue(d.set_goal(*w.patch.goal,False))
                    advance()
                    self.assertLess(dist(d.pos[::2],w.patch.goal),.65)
                    self.assertIn(s,w.found)
                    self.assertIn(grotto.ENTRY,w.patch.trail)
                    self.assertIn(w.patch.goal,w.patch.trail)
                    for state in (True,False):
                        self.assertTrue(w.event(d,3,0,0))
                        self.assertEqual(w.visible,state)
                    self.assertTrue(w.event(d,1,grotto.EXIT.x,grotto.EXIT.z))
                    advance()
                    self.assertIsNone(w.inside)
                    self.assertIn(s,w.patch.sights)
                    self.assertLess(dist(d.pos,(s.x,s.y,s.z)),.1)
                finally:
                    w.close()
                    d.detour.close()
                    d._shm.close()


if __name__=='__main__':
    unittest.main()
