"""Cold bake and read paths must publish the same draw, click and walk data."""
import hashlib
from pathlib import Path
import struct
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from . import spawn
from .models import Mesh
from .scene import Patch
from .world import PLACES


class StartPlate(unittest.TestCase):
    def test_cold_hit_and_invalid_packet(self):
        with TemporaryDirectory() as a, TemporaryDirectory() as b:
            src, dst = Path(a), Path(b)
            archive = src/'start.zip'
            x, z = PLACES['京师'].xy
            cold = spawn.initial(src, x, z, archive)
            with patch.object(spawn, 'stage', side_effect=AssertionError('miss')):
                hot = spawn.initial(dst, x, z, archive)
            for name in spawn.FILES:
                self.assertEqual(hashlib.sha256((src/name).read_bytes()).digest(),
                                 hashlib.sha256((dst/name).read_bytes()).digest())
            for name in ('heights', 'blocked', 'water', 'steep', 'fields', 'sights'):
                self.assertEqual(getattr(cold,name), getattr(hot,name), name)
            self.assertEqual([s.hull for s in cold.solids], [s.hull for s in hot.solids])
            for u in range(-56, 57):
                for v in range(-56, 57):
                    for y in (0., 6.):
                        self.assertEqual(cold.surface(x+u,z+v,y), hot.surface(x+u,z+v,y))
            self.assertIsNone(spawn.restore(archive, dst, x, z, 'obsolete'))
            self.assertIsNone(spawn.restore(archive, dst, x+24, z, spawn.fingerprint()))
            # A truncated cache should take the regular bake path, even when
            # a second window has already received its own intact copy.
            archive.write_bytes(b'PK')
            with patch.object(spawn, 'stage', return_value=cold) as build:
                spawn.initial(src, x, z, archive)
                build.assert_called_once_with(src, x, z)
            self.assertIsNotNone(spawn.restore(archive, dst, x, z, spawn.fingerprint()))

    def test_shoot_tags_are_not_ordinary_leaves(self):
        m=Mesh()
        for pine in (False, True):
            m.shoot((0,0,0),0,1,.5,0x553327,pine)
        m.leaf((0,0,0),0,1,.18,.5,0x553327,False)
        packet=Patch.__new__(Patch)
        packet.mesh=bytearray()
        for face in m.faces:
            packet.visual(*face)
        data=list(struct.iter_unpack('<3fI',packet.mesh))
        self.assertEqual([(c>>8)&7 for _,_,_,c in data[::3]], [1,2,0,0])
        self.assertEqual(data[2][:3], (1.,.5,0.))
        self.assertFalse(m.blocks)
