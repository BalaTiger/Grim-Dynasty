"""Cliff geometry follows the navigation masks without editing them."""
import struct
import unittest
from unittest.mock import patch

from . import escarpment
from .crossings import Span
from .jingtong import X,Z
from .scene import Patch, STEP


class Escarpment(unittest.TestCase):
    def test_walk_and_pick_preserved(self):
        x,z = X+204,Z-120
        with patch.object(escarpment,'outcrops'):
            old = Patch(x,z)
        new = Patch(x,z)
        for name in ('nav','pick','steep','water','heights','blocked'):
            self.assertEqual(getattr(old,name),getattr(new,name),name)
        self.assertTrue(new.mesh.startswith(old.mesh))
        self.assertLess(len(new.mesh)//16,4_000_000)
        self.assertIsNone(new.surface(X+204,Z-130))
        for u,v in ((203.815,-118.518),(204.409,-120.893),(205.806,-153.162)):
            self.assertIsNotNone(new.surface(X+u,Z+v))
        bare = escarpment.exposed(new)
        self.assertIn((X+204,Z-123),bare)
        self.assertTrue(new.steep.issuperset(bare))
        self.assertTrue(new.water.isdisjoint(bare))
        self.assertTrue(new.blocked.keys().isdisjoint(bare))
        extra = memoryview(new.mesh)[len(old.mesh):]
        self.assertEqual(len(extra),len(bare)*24*16)
        self.assertTrue(all(m==escarpment.SCARP for m, in struct.iter_unpack('15xB',extra)))

    def test_crest_streaming_and_deck_clearance(self):
        x,z = X+204,Z-120
        def shared(p):
            triangles = []
            def record(points,color,material):
                if all(abs(u-x)<32 and abs(v-z)<32 for u,_,v in points):
                    triangles.append(points)
            p.visual = record
            escarpment.outcrops(p)
            return triangles

        a,b = Patch(x,z),Patch(x+STEP,z-STEP)
        faces = shared(a)
        self.assertTrue(faces)
        self.assertEqual(faces,shared(b))
        # A crossing may be walkable above otherwise excluded terrain.
        deck = Span(x,z-10,.8,.6,'bridge')
        a.spans.append((deck,0))
        for i,j in escarpment.exposed(a):
            u,v = deck.local(i+1,j+1)
            self.assertTrue(abs(u)>=deck.length+1.5 or abs(v)>=4.5)

if __name__=='__main__':
    unittest.main()
