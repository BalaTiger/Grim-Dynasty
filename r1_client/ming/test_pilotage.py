"""Run with python -m unittest ming.test_pilotage from r1_client."""
from types import SimpleNamespace
from unittest import TestCase
from math import pi,sin,cos
from . import pilotage as route
from .check_pilotage import (Chart,PLACES,TIDE,precinct,envelope,measure,
                              rect,project,sweep,intersect)

class Basin(Chart):
    def __init__(self):
        super().__init__(SimpleNamespace(name=None))

    def bed(self,x,z):
        return TIDE-3.,None

class Pilotage(TestCase):
    def setUp(self):
        self.boat=route.fleet(PLACES['苏州府'])[0]
        self.box=envelope(self.boat)
        self.basin=Basin()
        self.leg=route.line((0,0),(0,22))

    def test_clearance_over_the_canopy(self):
        self.basin.add(rect(-8,10,8,12),TIDE+self.box.top+.04,8,'低桥')
        with self.assertRaisesRegex(ValueError,'低桥'):
            sweep(self.basin,[self.leg],self.box,self.leg.at(1))

    def test_gate_needs_space_for_oars(self):
        self.basin.add(rect(1.73,11,3,12),-2,6,'门墩')
        sweep(self.basin,[self.leg],self.box,self.leg.at(1))
        rowing=measure(self.boat.rig,self.boat.size,self.boat.lift,False)
        with self.assertRaisesRegex(ValueError,'门墩'):
            sweep(self.basin,[self.leg],rowing,self.leg.at(1))

    def test_outside_corner_sweeps_across_pile(self):
        leg=route.arc((0,0),0,pi/2,8.25)
        # A post at the outside corner of the bow partway through a turn.
        x,z,a=leg.at(.4)
        u=x+self.box.bow*cos(a)+self.box.half*sin(a)
        v=z+self.box.bow*sin(a)-self.box.half*cos(a)
        pile=rect(u-.03,v-.03,u+.03,v+.03)
        for k in (0,1):
            self.assertFalse(intersect(pile,project(self.box,*leg.at(k))))
        self.basin.add(pile,-2,3,'弯道外桩')
        with self.assertRaisesRegex(ValueError,'弯道外桩'):
            sweep(self.basin,[leg],self.box,leg.at(1))

    def test_short_radius_or_instant_pivot(self):
        leg=route.arc((0,0),0,pi/2,7.)
        with self.assertRaises(AssertionError):
            sweep(self.basin,[leg],self.box,leg.at(1))
        end=route.line((0,22),(18,22))
        with self.assertRaises(AssertionError):
            sweep(self.basin,[self.leg,end],self.box,end.at(1))

    def test_neighbour_in_the_lane(self):
        other=project(self.box,1.3,12,pi/2,extra=0.)
        with self.assertRaisesRegex(ValueError,'邻泊船'):
            sweep(self.basin,[self.leg],self.box,self.leg.at(1),[other])

    def test_keel_clearance(self):
        self.basin.bed=lambda x,z:(TIDE+self.box.keel-.04 if z==11 else -3.,None)
        with self.assertRaisesRegex(ValueError,'河床'):
            sweep(self.basin,[self.leg],self.box,self.leg.at(1))

    def test_suzhou_four_arrivals(self):
        rows,errors=precinct('苏州府')
        self.assertEqual(errors,[])
        self.assertEqual({(r['slot'],r['source']) for r in rows},
                         {(i,n) for i in (1,2) for n in ('南水门','北水门')})
        for row in rows:
            self.assertGreater(row['gate'],3.)
            self.assertGreater(row['bottom'],1.)
            self.assertEqual(row['astern'],row['source']=='南水门')
            if not row['astern']:
                self.assertGreater(row['bend_margin'],.22)
                self.assertGreater(row['bridge'],2.)
