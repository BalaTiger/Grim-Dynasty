"""Replay the same bone stream twice. Test actual Blender-exported triangles
using Blender's BVH, independently of the capsule constraints in the game.
From r1_client, first compile ming/cloth_probe.c into ming/preview/cloth_probe.exe.
python -m ming.check_contact runs both turns in each direction for all torsos.
"""
from pathlib import Path
import struct
import sys

ROOT=Path(__file__).resolve().parent
OUT=ROOT/'preview'


def check(path,part):
    from mathutils.bvhtree import BVHTree
    from collections import Counter
    mesh=(ROOT/'armor.bin').read_bytes()
    count=struct.unpack_from('<I',mesh,4)[0]
    first,length,base=struct.unpack_from('<III',mesh,12+part*12)
    nodes={}
    groups=[]
    expected=0
    def rest(v):
        return mesh[180+52*v:192+52*v]
    with (ROOT/'cloth.bin').open('rb') as src:
        _,_,panels=struct.unpack('<4sII',src.read(12))
        for j in range(panels):
            garment,kind,h,w,n=struct.unpack('<5I',src.read(20))
            ids=struct.unpack(f'<{w*h}I',src.read(4*w*h))
            stitches=src.read(n*8)
            if garment==part:
                expected+=2*(h-1)*(w-1)
                for v in ids:
                    nodes[v-base]=len(groups)
                    groups.append((kind,j))
                # Adjacent faces with different materials get their own GD14
                # vertex at the same position. Both follow one CL01 node.
                for dst,source in struct.iter_unpack('<II',stitches):
                    if rest(dst)==rest(source):
                        nodes[dst-base]=nodes[source-base]
    start=180+count*52+first*2
    faces=[tuple(nodes[i] for i in tri) for tri in struct.iter_unpack('<3H',mesh[start:start+length*2])
           if all(i in nodes for i in tri)]
    raw=path.read_bytes()
    stride=len(groups)*12
    assert len(raw)%stride==0 and len(faces)==expected>0, (len(faces),expected)
    hits=[]
    types=Counter()
    for pos in range(0,len(raw),stride):
        verts=list(struct.iter_unpack('<3f',raw[pos:pos+stride]))
        bvh=BVHTree.FromPolygons(verts,faces,all_triangles=True)
        cuts=0
        for a,b in bvh.overlap(bvh):
            if a>=b or not set(faces[a]).isdisjoint(faces[b]):continue
            ca,ia=groups[faces[a][0]]
            cb,ib=groups[faces[b][0]]
            types['same' if ia==ib else 'mixed' if ca!=cb else ('hem' if ca==1 else 'cape')]+=1
            if not cuts and not any(hits) and path.stem.endswith('_0'):
                print('First crossing at frame',len(hits),'panels',ia,ib,
                      'nodes',faces[a],faces[b],flush=True)
            cuts+=1
        hits.append(cuts)
    print('CHECK',part,path.stem,len(hits),'frames, cuts',sum(hits),'peak',max(hits),
          'during run',sum(hits[22:69]),'turn',sum(hits[69:100]),dict(types),flush=True)
    return hits


def run(reverse,opposite):
    from .motion import trace
    import subprocess,os,tempfile
    OUT.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=OUT) as tmp:
        folder=Path(tmp).resolve()
        poses=folder/'motion.bin'
        print('Turn',180 if reverse else 85,'degrees, opposite',opposite,flush=True)
        poses.write_bytes(b''.join(trace(reverse,opposite)))
        for suit in ('0','1','2'):
            for mode in ((2,1,0) if os.getenv("MING_RAW_POSE") else (1,0)):
                subprocess.run([OUT/'cloth_probe.exe',suit,str(mode),poses,
                                folder/f'{suit}_{mode}.raw'],check=True)
        subprocess.run([os.environ.get('BLENDER','D:/Blender/blender.exe'),'--background',
                        '--factory-startup','--python-exit-code','1','--python',__file__,
                        '--',folder],check=True)


if __name__=='__main__':
    if '--' in sys.argv:
        samples=sorted(Path(sys.argv[-1]).glob('*_1.raw'))
        assert len(samples)==3
        for path in samples:
            raw=path.with_name(path.name.replace('_1.raw','_2.raw'))
            if raw.exists():check(raw,int(raw.name[0])+3)
            before=check(path,int(path.name[0])+3)
            after=check(path.with_name(path.name.replace('_1.raw','_0.raw')),int(path.name[0])+3)
            assert len(before)==len(after)==150
            assert not any(after), (path.name, 'intersecting triangles', sum(after))
    else:
        for opposite in (False,True):
            for reverse in (False,True):
                run(reverse,opposite)
