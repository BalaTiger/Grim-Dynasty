"""Local pose precision and the three camera depth paths."""
from pathlib import Path
import os
import runpy
import struct
from unittest import TestCase
from unittest.mock import patch
from .world import PLACES

HERE=Path(__file__).resolve().parent


class Depth(TestCase):
    def test_far_poses_are_translation_invariant(self):
        driver=runpy.run_path(str(HERE.parent/'drive-d3d.py'))['Driver']
        d=driver.__new__(driver)
        d._frames_cache={}
        d.world=True
        d.heading=1.37
        d.run_frames,d.idle_frames=24,100
        d.frame_float=lambda:5.28
        for d.moving in (True,False):
            d.pos=0.,0.,0.
            with patch.dict(os.environ,R1_MING_LOCAL_SKIN='1'):
                base=d._bake_placement_bytes()
                for name in ('开原','崖州','赫图阿拉','嘉峪关','夷陵州'):
                    x,z=PLACES[name].xy
                    d.pos=x+.157,22.4,z-.228
                    self.assertEqual(base,d._bake_placement_bytes(),name)
            # The legacy trace format still contains the entire placement.
            with patch.dict(os.environ,R1_MING_LOCAL_SKIN='0'):
                world=d._bake_placement_bytes()
            for a,b in zip(struct.iter_unpack('<16f',base),struct.iter_unpack('<16f',world)):
                for i,offset in zip((3,7,11),d.pos):
                    self.assertAlmostEqual(a[i]+offset,b[i],delta=.0021)

    def test_camera_depth_constants_and_entry_points(self):
        client=(HERE.parent/'d3d_terrain.c').read_text(encoding='utf8')
        shader=(HERE/'lighting.hlsli').read_text(encoding='utf8')
        for axis,plane in [('NEAR','nearPlane'),('FAR','farPlane')]:
            value=float(client.split('#define CAMERA_'+axis)[1].split()[0].rstrip('f'))
            self.assertEqual(value,float(shader.split(plane+'=')[1].split(',')[0].split(';')[0]))
        for name in ('landscape.hlsl','armor.hlsl','foliage.hlsli'):
            src=(HERE/name).read_text(encoding='utf8')
            self.assertIn('cameraClip(',src)
            self.assertIn('shadowLocal(',src)
