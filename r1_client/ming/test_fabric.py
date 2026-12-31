"""Offline contracts between Blender, GD14, CL01 and the D3D material arrays."""
from collections import Counter
import math
from pathlib import Path
import re
import struct
import unittest
from PIL import Image
from .anatomy import adult_surface, head_surface
from .models import Mesh, ROCK, BARK, LEAF, BLADE, HALF_BLADE
from .scale import CHIN, CROWN
from random import Random

HERE=Path(__file__).resolve().parent


class ArtAssets(unittest.TestCase):
    def test_held_weapon(self):
        # Both kinds of gloves must include exactly the same Weapon_R mesh.
        # All six-slot combinations select one of these two hand records.
        mesh=(HERE/'armor.bin').read_bytes()
        base=[row[2] for row in struct.iter_unpack('<III',mesh[12:180])]
        weapon={}
        for part in range(3,10):
            piece=memoryview(mesh)[180+52*base[part]:180+52*base[part+1]]
            points=[(x,y,z,w) for x,y,z,b,w in struct.iter_unpack('<3f20xB3xf12x',piece)
                    if b==55]
            if part<8:
                self.assertFalse(points)
            else:
                self.assertTrue(points)
                self.assertTrue(all(w==1 for x,y,z,w in points))
                self.assertGreater(max(z for x,y,z,w in points),1.)
                weapon[part]=points
        self.assertEqual(weapon[8],weapon[9])
        # The R1 skin transforms of the hand and its weapon socket should
        # coincide throughout both clips, including their wrap samples.
        with (HERE.parent/'assets/derived/char_anim.bin').open('rb') as f:
            bones,_,clips=struct.unpack('<3I',f.read(12))
            self.assertEqual(bones,56)
            self.assertGreaterEqual(clips,2)
            for _ in range(2):
                _,frames=struct.unpack('<2I',f.read(8))
                self.assertGreater(frames,0)
                for _ in range(frames):
                    frame=f.read(64*bones)
                    hand=struct.unpack_from('<16f',frame,64*45)
                    grip=struct.unpack_from('<16f',frame,64*55)
                    self.assertLess(max(abs(x-y) for x,y in zip(hand,grip)),1e-5)

    def test_drapes(self):
        mesh=(HERE/'armor.bin').read_bytes()
        total=struct.unpack_from('<I',mesh,4)[0]
        base=[row[2] for row in struct.iter_unpack('<III',mesh[12:180])]
        panels=Counter()
        streamers=Counter()
        seals={}
        seen=set()
        with (HERE/'cloth.bin').open('rb') as f:
            tag,vertices,count=struct.unpack('<4sII',f.read(12))
            self.assertEqual((tag,vertices),(b'CL01',total))
            self.assertTrue(0<count<=64)
            for _ in range(count):
                part,kind,h,w,n=struct.unpack('<5I',f.read(20))
                self.assertTrue(2<=h<=128 and 2<=w<=128)
                panels[part,kind]+=1
                ids=struct.unpack(f'<{w*h}I',f.read(4*w*h))
                if kind==2 and w==5:
                    streamers[part]+=1
                    self.assertIn(h,(14,18))
                    centres=[struct.unpack_from('<3f',mesh,180+52*i) for i in ids[2::w]]
                    # Account for the extra mantle depth in the shared mesh.
                    seals[part,h]=[(x,y,z+(.15 if part!=3 else 0.)) for x,y,z in centres]
                    # Reject the old straight segments and hard elbows.
                    segments=[tuple(y-x for x,y in zip(a,b)) for a,b in zip(centres,centres[1:])]
                    length=sum(math.hypot(*d) for d in segments)
                    self.assertTrue(.23<length<.36)
                    self.assertTrue(all(.016<math.hypot(*d)<.024 for d in segments))
                    for a,b in zip(segments,segments[1:]):
                        cosine=sum(x*y for x,y in zip(a,b))/(math.hypot(*a)*math.hypot(*b))
                        self.assertGreater(cosine,.95)
                self.assertEqual(len(set(ids)),w*h)
                self.assertTrue(set(ids).isdisjoint(seen))
                seen.update(ids)
                height=lambda i:struct.unpack_from('<f',mesh,184+i*52)[0]
                # Top row is fixed. Last row must hang below the anchor.
                self.assertGreater(sum(map(height,ids[:w])),sum(map(height,ids[-w:])))
                for dst,src in struct.iter_unpack('<II',f.read(n*8)):
                    self.assertIn(src,ids)
                    self.assertNotIn(dst,seen)
                    self.assertTrue(base[part]<=dst<base[part+1])
                    seen.add(dst)
                self.assertTrue(all(base[part]<=i<base[part+1] for i in ids))
            self.assertFalse(f.read())
        self.assertEqual(set(panels),{(3,1),(5,1),(3,2),(4,2),(5,2)})
        for part in (3,4,5):
            self.assertEqual(streamers[part],2)
            for h in (14,18):
                self.assertLess(max(map(math.dist,seals[3,h],seals[part,h])),1e-6)
            # The single flag tail replaces the courier's split mantle.
            self.assertEqual(panels[part,2]-streamers[part],1 if part==3 else 2)

    def test_worn_palette(self):
        # Surface wear should survive a command-line re-export of 行装.blend.
        raw=(HERE/'armor.bin').read_bytes()
        offsets=[180+52*base for _,_,base in struct.iter_unpack('<III',raw[12:180])]
        for start,end in zip(offsets[3:6],offsets[4:7]):
            colours={(int(rg)<<8)+(int(bm)>>8)
                     for rg,bm in struct.iter_unpack('<24x2f20x',raw[start:end])
                     if ((round(bm*256)>>5)&7)<=4}
            self.assertGreater(len(colours),512)
            self.assertLess((end-start)//52,65536)

    def test_full_dress_form(self):
        points,faces,markers=adult_surface()
        self.assertEqual((len(points),len(faces)),(13380,13378))
        self.assertEqual({v for face in faces for v in face},set(range(len(points))))
        for name in ('shoulder','elbow','hand','upper-leg','knee','ankle','finger-3-1'):
            left,right=markers['l-'+name],markers['r-'+name]
            self.assertGreater(left[0],0)
            self.assertAlmostEqual(left[0],-right[0],delta=.001)
            self.assertAlmostEqual(left[1],right[1],delta=.001)
        self.assertLess(min(y for _,y,_ in points),markers['l-ankle'][1])

    def test_head(self):
        points,faces=head_surface()
        self.assertGreater(len(faces),4000)
        self.assertAlmostEqual(min(y for x,y,z in points if z>.045),CHIN,delta=.004)
        self.assertAlmostEqual(max(y for x,y,z in points),CROWN,delta=.004)
        self.assertEqual({i for face in faces for i in face},set(range(len(points))))

    def test_head_finishes(self):
        # GD14 stores tint per vertex. A per-material fallback would flatten
        # the eye sockets and cheeks even when the Blender preview is correct.
        raw=(HERE/'armor.bin').read_bytes()
        offsets=[180+52*base for _,_,base in struct.iter_unpack('<III',raw[12:180])]
        palettes=[]
        for start,end in zip(offsets[:3],offsets[1:4]):
            colors={5:[],7:[]}
            for rg,bm in struct.iter_unpack('<24x2f20x',raw[start:end]):
                family=(round(bm*256)>>5)&7
                if family in colors:
                    colors[family].append((int(rg)<<8)+(int(bm)>>8))
            self.assertGreater(len(set(colors[5])),128)
            self.assertGreaterEqual(len(set(colors[7])),4)
            self.assertLess((end-start)//52,65536)
            palettes.append(Counter(colors[5]))
        # Only the exposed face is locally subdivided and repainted.
        self.assertEqual(palettes[1],palettes[2])
        self.assertGreater(palettes[0].total(),2*palettes[1].total())

    def test_head_wrap(self):
        # Mirror the close-woven linen selector in armor.hlsl. Trace through
        # the middle of the strip, away from the returned edges and knot.
        raw=(HERE/'armor.bin').read_bytes()
        count=struct.unpack_from('<I',raw,4)[0]
        slots=list(struct.iter_unpack('<III',raw[12:180]))
        for part in range(3):
            first,length,base=slots[part]
            end=slots[part+1][2]
            points={}
            rows=struct.iter_unpack('<3f16xfB19x',raw[180+52*base:180+52*end])
            for i,(x,y,z,bm,bone) in enumerate(rows):
                tag=round(bm*256)&255
                if bone==29 and tag>>5==0 and (tag&31)/31>.84:
                    h=2.29+(y-2.29)*math.cos(.078)+(z+.064)*math.sin(.078)
                    d=-.020+(z+.064)*math.cos(.078)-(y-2.29)*math.sin(.078)
                    points[i]=(x,h,d)
            self.assertEqual(bool(points),part==0)
            if not points:continue
            start=180+52*count+2*first
            # Intersect the headpiece with a horizontal plane above the ears.
            segments=[]
            for tri in struct.iter_unpack('<3H',raw[start:start+2*length]):
                if tri[0] not in points:continue
                a,b,c=[points[i] for i in tri]
                line=[]
                for p,q in ((a,b),(b,c),(c,a)):
                    if (p[1]>2.437)==(q[1]>2.437):continue
                    t=(2.437-p[1])/(q[1]-p[1])
                    line.append((p[0]+t*(q[0]-p[0]),p[2]+t*(q[2]-p[2])))
                if line:segments.append(line)
            for deg in range(-104,105,4):
                x,z=math.sin(math.radians(deg)),math.cos(math.radians(deg))
                crossings=sum((a*z>b*x)!=(c*z>d*x) and (a+c)*x+(b+d)*z>0
                              for (a,b),(c,d) in segments)
                self.assertEqual(crossings,1,deg)

    def test_unmasked_profile(self):
        raw=(HERE/'armor.bin').read_bytes()
        end=180+52*struct.unpack_from('<I',raw,32)[0]
        lips=[]
        tip=[]
        for x,y,z,_,_,_,rg,bm in struct.iter_unpack('<8f20x',raw[180:end]):
            if ((round(bm*256)>>5)&7)!=5:continue
            # Undo the small pitch from the bind pose, as the painter does.
            h=2.29+(y-2.29)*math.cos(.078)+(z+.064)*math.sin(.078)
            d=-.064+(z+.064)*math.cos(.078)-(y-2.29)*math.sin(.078)
            if abs(x)<.012 and 2.309<h<2.34:tip.append(d)
            if abs(x)<.03 and 2.256<h<2.284 and d>.09:
                lips.append((int(rg)&255,round(bm*256)&31))
        self.assertTrue(.124<max(tip)<.135)
        self.assertGreater(len(lips),1000)
        green,roughness=zip(*lips)
        self.assertGreater(max(green)-min(green),45)
        self.assertGreaterEqual(len(set(roughness)),3)

    def test_materials(self):
        names=re.findall(r'L"([a-z0-9_]+)"',(HERE/'surfaces.h').read_text('utf8').split('};',1)[0])
        self.assertEqual(len(set(names)),13)
        for name in names:
            for kind in ('diff','rough','nor_gl'):
                with Image.open(HERE/'source'/'polyhaven'/f'{name}_{kind}_1k.jpg') as image:
                    self.assertGreaterEqual(min(image.size),1024)
                    image.verify()

    def test_leaf_payload(self):
        from .scene import Patch
        m=Mesh()
        for fold in (True,False):
            m.leaf((0,0,0),0,1,.29,.25,0x686537,fold)
        patch=Patch.__new__(Patch)
        patch.mesh=bytearray()
        for pts,color,kind in m.faces:
            patch.visual(pts,color,kind)
        # Shared points must receive identical wind weights on both sides
        # of the ridge, including the triangle attached at the tip.
        seen={}
        for x,y,z,c in struct.iter_unpack('<3fI',patch.mesh):
            kind=c>>24
            self.assertIn(kind,(BLADE,HALF_BLADE))
            self.assertEqual(c&0xfff8f8,0x376068)
            uv=(c&7,(c>>8)&7)
            self.assertEqual(uv,seen.setdefault((kind,x,y,z),uv))
            if x==0:self.assertEqual(uv,(0,0))
            if x==1:self.assertEqual(uv,(7,0))
        self.assertEqual({p[0] for p in seen},{BLADE,HALF_BLADE})

    def test_garden(self):
        m=Mesh()
        m.pond(0,0,Random(81))
        self.assertEqual(m.blocks,[(-7.5,-5,7.5,5)])
        self.assertTrue({ROCK,BARK,LEAF}.issubset({i for _,_,i in m.faces}))
        self.assertTrue(31<ROCK<BARK<LEAF<41)
        self.assertLess(sum(3*(len(pts)-2) for pts,_,_ in m.faces),140000)
