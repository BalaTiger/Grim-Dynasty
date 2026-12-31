"""Narrow-lane regression, subcell geometry and the blocked side of a stair."""
import math
from pathlib import Path
from random import Random
import struct
from tempfile import TemporaryDirectory
import unittest
from . import clearance as cut
from .scene import Patch,STEP
from .jingtong import X,Z
from .crossings import Span
from .audit_clearance import check_segment
from r1_detour_paths import DetourPaths

class Carving(unittest.TestCase):
    def test_masks_on_a_diagonal(self):
        # Two planes with different gradients meeting on the original diagonal.
        pts=((-2,1,-3),(-2,2,-1),(0,1.25,-1),(0,1.5,-3))
        rng=Random(2412)
        for mask in [0,cut.FULL,*[rng.getrandbits(64) for _ in range(160)]]:
            quads=[]
            cut.carve(quads.append,pts,mask)
            found=0
            for quad in quads:
                for x,y,z in quad:
                    u,v=x+2,z+3
                    self.assertAlmostEqual(y,1+.5*(min(u,v)*.25+max(0,u-v)*.5+max(0,v-u)))
                x,y,z=quad[0]
                i,j=int((x+2)*4),int((z+3)*4)
                a,h,b=quad[2]
                k,l=int((a+2)*4),int((b+3)*4)
                self.assertTrue(i>=l or j>=k or (i==j and k==l))
                for u in range(i,k):
                    for v in range(j,l):
                        bit=1<<(u+8*v)
                        self.assertFalse((mask|found)&bit)
                        found|=bit
            self.assertEqual(found,cut.FULL^mask)

    def test_rotated_foundations(self):
        for angle in (0,.23,-1.38,math.pi/4):
            s=Span(-24,18,math.cos(angle),math.sin(angle),'pass')
            masks={}
            cut.angled(masks,s,-2,-1,3,4)
            for i in range(-25,25):
                for j in range(-25,25):
                    x,z=s.x+(i+.5)/4,s.z+(j+.5)/4
                    a,b=s.local(x,z)
                    mask=masks.get((math.floor(x/2)*2,math.floor((z+1)/2)*2-1),0)
                    occupied=cut.covered(mask,x,z)
                    if -2<a<3 and -1<b<4:self.assertTrue(occupied)
                    if not (-2.36<a<3.36 and -1.36<b<4.36):self.assertFalse(occupied)

    def test_palace_lane_and_picks(self):
        for dx,dz in ((0,0),(STEP,STEP),(2*STEP,0)):
            p=Patch(X+dx,Z+dz)
            def at(x,z):return X+x,Z+z
            # The renderer uses this same pick stream for ray/ground hits.
            triangles=list(struct.iter_unpack('<9f',p.pick))
            def picked(x,z):
                x+=X
                z+=Z
                for a,h,b,c,k,d,e,l,f in triangles:
                    if h or k or l:continue
                    if not min(a,c,e)<=x<=max(a,c,e) or not min(b,d,f)<=z<=max(b,d,f):continue
                    if ((c-a)*(z-b)<=(d-b)*(x-a) and (e-c)*(z-d)<=(f-d)*(x-c)
                        and (a-e)*(z-f)<=(b-f)*(x-e)):return True
                return False
            for x,z in ((23.8,15),(24.5,14.1),(26.25,15.25)):
                self.assertEqual(p.surface(*at(x,z)),(0.,'ground'))
                self.assertTrue(picked(x,z))
            for x,z in ((24,12.7),(21,16),(25,16.8),(32,20)):
                self.assertFalse(picked(x,z))
            with TemporaryDirectory() as folder:
                nav=DetourPaths(triangles=p.nav,session_dir=folder,
                                exe_path=str(Path(__file__).resolve().parents[1]/'ming_nav.exe'))
                try:
                    nav.require_running()
                    check_segment(p,nav,at(19,15),at(30,15),0)
                    for a,b in (((28,12),(20,16)),((20,16),(28,12))):
                        path=nav.query((X+a[0],0,Z+a[1]),(X+b[0],0,Z+b[1]))
                        self.assertLess(sum(math.dist(u,v) for u,v in zip(path,path[1:])),11)
                        self.assertLess(math.dist(path[-1][::2],at(*b)),.2)
                    # Starting beside a rail still requires using the toe.
                    path=nav.query((X+30,0,Z+15),(X+30,2.25,Z+20))
                    self.assertLess(min(x-X for x,y,z in path),24)
                finally:nav.close()

if __name__=='__main__':unittest.main()
