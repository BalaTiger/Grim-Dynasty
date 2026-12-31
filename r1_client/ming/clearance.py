"""Carve only the occupied part of a ground tile, at Recast's 0.25 pitch.

The rendered height field has a 2-unit pitch. Its southwest corners are
even in X, odd in Z. A tile is 8 rows of 8 bits, one per navigation voxel.
Bit 0 is the lower (x,z) corner. Only touched tiles need an entry.
"""
from functools import lru_cache
from math import floor,ceil

FULL=(1<<64)-1
ROWS=0x0101010101010101

def box(masks,x0,z0,x1,z1):
    """Snap the footprint outwards, using half-open intervals at exact edges."""
    a,b,c,d=floor(4*x0),floor(4*z0)+4,ceil(4*x1),ceil(4*z1)+4
    for j in range(b//8,(d+7)//8):
        lo,hi=max(0,b-8*j),min(8,d-8*j)
        rows=(ROWS<<8*lo)&((1<<8*hi)-1)
        for i in range(a//8,(c+7)//8):
            left,right=max(0,a-8*i),min(8,c-8*i)
            key=2*i,2*j-1
            masks[key]=masks.get(key,0)|rows*((1<<right)-(1<<left))

def angled(masks,span,a,b,c,d):
    """Scan a rotated base in narrow rows, not its world bounding box."""
    pts=[span.point(u,v) for u,v in ((a,b),(a,d),(c,d),(c,b))]
    if not span.s or not span.c:
        xs,zs=zip(*pts)
        box(masks,min(xs),min(zs),max(xs),max(zs))
        return
    edges=[]
    for (x,z),(xx,zz) in zip(pts,pts[1:]+pts[:1]):
        if zz!=z:
            edges.append((x,z,(xx-x)/(zz-z),min(z,zz),max(z,zz)))
    for k in range(floor(4*min(p[1] for p in pts)),ceil(4*max(p[1] for p in pts))):
        low,high=k/4,(k+1)/4
        ends=[]
        for x,z,slope,lo,hi in edges:
            if high<=lo or low>=hi:continue
            ends.extend((x+(max(lo,low)-z)*slope,x+(min(hi,high)-z)*slope))
        if ends:box(masks,min(ends),low,max(ends),high)

def covered(mask,x,z):
    return (mask>>((floor(z*4)+4)%8*8+floor(x*4)%8))&1

@lru_cache(8192)
def openings(mask):
    """Coalesce free voxels into rectangles. Retain the original diagonal.

    When a rectangle straddles the terrain diagonal, isolate the square on
    that diagonal. The wings then lie entirely on their respective planes.
    This keeps the walk height and both picking triangles exact on slopes.
    """
    free=FULL^mask
    result=[]
    def add(a,b,c,d):
        if a<c and b<d:result.append((a/4,b/4,c/4,d/4))
    while free:
        bit=(free&-free).bit_length()-1
        b,a=divmod(bit,8)
        line=(free>>bit)&((1<<(8-a))-1)
        width=(line^(line+1)).bit_length()-1
        strip=((1<<width)-1)<<bit
        d=b
        while free&strip==strip:
            free^=strip
            strip<<=8
            d+=1
        c=a+width
        lo,hi=max(a,b),min(c,d)
        if lo>=hi:
            add(a,b,c,d)
        else:
            add(a,b,c,lo)
            add(a,hi,c,d)
            add(a,lo,lo,hi)
            add(hi,lo,c,hi)
            add(lo,lo,hi,hi)
    return tuple(result)

def carve(walk,pts,mask):
    if not mask:
        walk(pts)
        return
    if mask==FULL:return
    x,y,z=pts[0]
    up,diag,right=(p[1]-y for p in pts[1:])
    def corner(u,v):
        h=y+.5*(min(u,v)*diag+max(0,u-v)*right+max(0,v-u)*up)
        return x+u,h,z+v
    for a,b,c,d in openings(mask):
        walk((corner(a,b),corner(a,d),corner(c,d),corner(c,b)))
