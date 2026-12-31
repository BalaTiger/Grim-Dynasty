"""Read the CC0 adult HM08 surface and joint markers in MakeHuman coordinates."""
from functools import lru_cache
from math import exp
from pathlib import Path

ROOT=Path(__file__).parent/'source'


@lru_cache(maxsize=1)
def adult_surface():
    points=[]
    joints={}
    faces=[]
    part=''
    for line in (ROOT/'hm08.obj').read_text(encoding='utf8').splitlines():
        if line.startswith('v '):
            points.append(list(map(float,line.split()[1:])))
        elif line.startswith('g '):
            part=line.split()[1]
        elif line.startswith('f '):
            if part=='body' or part.startswith('joint-'):
                face=tuple(int(q.split('/')[0])-1 for q in line.split()[1:])
                if part=='body':
                    faces.append(face)
                else:
                    joints.setdefault(part[6:],set()).update(face)
    for line in (ROOT/'adult.target').read_text(encoding='utf8').splitlines():
        if not line.strip() or line.startswith('#'):continue
        i,*d=line.split()
        points[int(i)]=[x+float(q) for x,q in zip(points[int(i)],d)]
    assert len(points)==19158 and len(faces)==13378
    centers={k:tuple(sum(points[i][j] for i in indices)/len(indices) for j in range(3))
             for k,indices in joints.items()}
    # The first block is the contiguous body group. Exclude the joint boxes
    # and clothing helpers from both the fitting surface and the final export.
    assert {i for f in faces for i in f}==set(range(13380))
    return points[:13380],faces,centers


def head_point(p):
    x,y,z=p
    x,y,z=x*.147,2.369+(y-7.02)*(.157 if y>7.02 else .135),(z-1.183)*.139+.066
    # Carve below the zygoma on the common fitting surface. Leave the
    # mouth, eye sockets, ears and underside of the jaw on their landmarks.
    def fade(t):
        t=max(0.,min(1.,t))
        return t*t*(3.-2.*t)
    cheek=exp(-((abs(x)-.076)/.041)**2-((y-2.291)/.047)**2)
    cheek*=fade((z+.052)/.067)*fade((abs(x)-.026)/.034)
    cheek*=fade((2.355-y)/.032)*fade((y-2.215)/.035)
    return x*(1.-.106*cheek),y,z-.0046*cheek


@lru_cache(maxsize=1)
def head_surface():
    points,faces,_=adult_surface()
    faces=[f for f in faces if min(points[i][1] for i in f)>5.84]
    used=sorted(set(i for f in faces for i in f))
    remap={i:j for j,i in enumerate(used)}
    result=[head_point(points[i]) for i in used]
    return result,[tuple(remap[i] for i in f) for f in faces]
