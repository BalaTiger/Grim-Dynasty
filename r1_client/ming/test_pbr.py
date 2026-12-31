"""Round-trip Blender's GD14 finish payload and inspect the live game assets."""
import struct
from pathlib import Path
import unittest

from .material_profile import Finish,linear,srgb8,packed_blue


class PbrData(unittest.TestCase):
    def test_paving_array(self):
        data=Path(__file__).with_name('paving.bin').read_bytes()
        self.assertEqual(struct.unpack_from('<4sIII',data),(b'PAV1',256,128,64))
        stride=256*128*4
        self.assertEqual(len(data),16+64*stride)
        slabs=[data[i:i+stride] for i in range(16,len(data),stride)]
        self.assertEqual(len(set(slabs)),64)
        # The four banks progress from worn stone to deep, dusty breaks.
        # Recesses have both a separate substrate and measurable occlusion.
        previous=None
        for a,b in ((0,8),(8,24),(24,48),(48,64)):
            bank=b''.join(slabs[a:b])
            depth,soil,visibility,tint=(bank[k::4] for k in range(4))
            means=[sum(q)/len(q) for q in (depth,soil,visibility)]
            if previous:
                self.assertGreater(means[0],previous[0])
                self.assertGreater(means[1],previous[1])
                self.assertLess(means[2],previous[2])
            else:
                self.assertEqual(max(soil),0)
                self.assertLess(max(depth),60)
            self.assertGreater(max(tint)-min(tint),20)
            previous=means
        self.assertGreater(max(depth),185)
        self.assertLess(min(visibility),80)

    def test_color_round_trip(self):
        for byte in range(256):
            self.assertEqual(srgb8(linear(byte/255)),byte)
        self.assertAlmostEqual(linear(.5),.21404114,places=6)

    def test_shader_decode(self):
        # At the largest integer the float spacing reaches 1/256. A rounding
        # error here would corrupt both the roughness and the adjacent byte.
        for family in Finish:
            for rough in range(1,32):
                for blue,metal in ((0,0),(255,255),(58,227)):
                    encoded=packed_blue(blue,metal/255,family,rough/31)
                    v,=struct.unpack('<f',struct.pack('<f',encoded))
                    self.assertEqual((int(v)>>8,int(v)&255),(blue,metal))
                    tag=round((v-int(v))*256)
                    self.assertEqual((tag>>5,tag&31),(family,rough))

    def test_equipped_surfaces(self):
        raw=Path(__file__).with_name('armor.bin').read_bytes()
        tag,nv,ni=struct.unpack_from('<4sII',raw)
        self.assertEqual(tag,b'GD14')
        end=180+52*nv
        self.assertEqual(len(raw),end+2*ni)
        slots=list(struct.iter_unpack('<III',raw[12:180]))
        profiles=[]
        for value, in struct.iter_unpack('<28xf20x',raw[180:end]):
            payload=round(value*256)
            finish=Finish((payload>>5)&7)
            metal=(payload>>8)&255
            self.assertGreater(payload&31,0)
            if finish in (Finish.COPPER,Finish.STEEL):
                self.assertGreater(metal,200)
            else:
                self.assertEqual(metal,0)
            profiles.append(payload&65535)
        self.assertEqual(set(Finish),{Finish((p>>5)&7) for p in profiles})
        # Family and metalness are invariant. The exposed face alone has a
        # continuous roughness field, decoded before raster interpolation.
        graded=0
        for part,(start,count,base) in enumerate(slots):
            data=raw[end+start*2:end+(start+count)*2]
            for i,j,k in struct.iter_unpack('<3H',data):
                a,b,c=profiles[base+i],profiles[base+j],profiles[base+k]
                if a==b==c:continue
                self.assertEqual(part,0)
                self.assertTrue(a>>5==b>>5==c>>5==Finish.SKIN)
                graded+=1
        self.assertGreater(graded,0)
