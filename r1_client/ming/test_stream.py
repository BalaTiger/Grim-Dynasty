"""Atomic exchange of the live terrain and navigation helper."""
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import struct
import unittest

from .runtime import World
from .scene import STEP
from . import jingtong as jt


class StreamTest(unittest.TestCase):
    def test_palace_and_eastern_road_fit_scene_packet(self):
        from .scene import Patch
        # The palace close-up and the two overlapping scenery sets just
        # outside the city once exceeded receiveMing's vertex budget.
        for x,z in ((20,2),(72,0),(144,0)):
            with self.subTest(x=x,z=z):
                scene=Patch(jt.X+x,jt.Z+z)
                self.assertTrue(0<len(scene.mesh)//16<=4_000_000)
                self.assertTrue(0<len(scene.pick)//36<=180_000)

    def test_publish_after_navigation_and_retire_on_shutdown(self):
        with TemporaryDirectory() as folder:
            w=World()
            w.folder=folder
            driver=SimpleNamespace()
            x,z=jt.X+256,jt.Z-18
            live=Path(folder)/'scene.bin'
            staged=Path(folder)/'scene.tmp'
            try:
                w.adopt(driver,w.build(x,z))
                original=w.patch
                nav=driver.detour
                old_bytes=live.read_bytes()
                # Trigger a rebuild near the saddle without running a renderer.
                x,z=jt.X+280,jt.Z-24
                driver.pos=x,driver.surface(x,z)[0],z
                w.stream(driver)
                ready,next_nav=w.pending.result(timeout=30)
                self.assertEqual(ready.cx,original.cx+STEP)
                self.assertIs(nav,driver.detour)
                nav.require_running()
                next_nav.require_running()
                self.assertEqual(live.read_bytes(),old_bytes)
                packet=staged.read_bytes()
                vertices,triangles=struct.unpack_from('<II',packet)
                self.assertEqual(len(packet),8+16*vertices+36*triangles)
                self.assertNotEqual(packet,old_bytes)
                self.assertEqual(ready.surface(x,z),driver.surface(x,z))
                w.stream(driver)
                self.assertIsNone(w.pending)
                self.assertIs(w.patch,ready)
                self.assertIs(driver.detour,next_nav)
                self.assertIs(driver.solids,ready.solids)
                self.assertEqual(live.read_bytes(),packet)
                self.assertFalse(staged.exists())
                # Close with an in-flight replacement. It must not be published.
                driver.pos=jt.X+256,0,jt.Z-18
                w.stream(driver)
                pending=w.pending
                self.assertIsNotNone(pending)
            finally:
                w.close()
                if hasattr(driver,'detour'):driver.detour.close()
            self.assertEqual(live.read_bytes(),packet)
            for helper in (nav,next_nav,pending.result()[1]):
                with self.assertRaises(RuntimeError):
                    helper.require_running()


if __name__=='__main__':unittest.main()
