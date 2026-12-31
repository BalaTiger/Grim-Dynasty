"""Fractured rock skin on connected steep ground, independent of patch origins."""
from math import sin
from .city_wall import CityWall

# Coverage value 2 with base material 0 cannot encode terrain.
# Reserve this combination for the mineral projection in landscape.hlsl.
SCARP = 64


def exposed(patch):
    """Leave shallow banks, water, structures and elevated routes alone."""
    h = patch.heights
    bare = {}
    for i,j in patch.steep.difference(patch.water,patch.blocked):
        if abs(i+1-patch.cx)>98 or abs(j+1-patch.cz)>98:
            continue
        corners = h[i-2,j-2],h[i+4,j-2],h[i+4,j+4],h[i-2,j+4]
        rise = max(corners)-min(corners)
        if rise>3.35:
            bare[i,j] = min(1.,(rise-3.35)/2.95)
    # Ignore isolated cells on the verges of roads and ramps.
    bare = {(i,j):rise for (i,j),rise in bare.items() if
            (i+2,j) in bare or (i-2,j) in bare or (i,j+2) in bare or (i,j-2) in bare}
    for span,_ in patch.spans:
        if isinstance(span,CityWall):
            for i,j in tuple(bare):
                if max(abs(i+1-span.cx),abs(j+1-span.cz))<48:
                    del bare[i,j]
        else:
            # Include the entire diagonal of a terrain square at a skew deck.
            for i,j in tuple(bare):
                u,v = span.local(i+1,j+1)
                if abs(u)<span.length+1.5 and abs(v)<4.5:
                    del bare[i,j]
    for door in getattr(patch,'sights',()):
        if not door.door:continue
        for i,j in tuple(bare):
            u,v=door.local(i+1,j+1)
            if abs(u)<=4 and -6<=v<0:del bare[i,j]
    return bare


def outcrops(patch):
    bare = exposed(patch)
    if not bare:
        return
    # Four quads per cell, six packed vertices per quad. Preserve the
    # renderer's packet limit even on unusually dense settlement plates.
    budget = (4_000_000-len(patch.mesh)//16)//24
    if len(bare)>budget:
        def radius(key):
            i,j = key
            return max(abs(i+1-patch.cx),abs(j+1-patch.cz))
        limit = sorted(map(radius,bare))[max(0,budget)]
        bare = {k:v for k,v in bare.items() if radius(k)<limit}
    h = patch.heights
    samples = {}

    def stone(x,y,z):
        if (x,z) in samples:
            return samples[x,z]
        # Pin every outside edge below the existing terrain triangles. All
        # four cells meeting at a corner must be rock before it can rise.
        x0,x1 = (x-1)//2*2,x//2*2
        z0,z1 = z//2*2-1,(z+1)//2*2-1
        strength = min(bare.get((x0,z0),0),bare.get((x1,z0),0),
                       bare.get((x0,z1),0),bare.get((x1,z1),0))
        if not strength:
            pt = x,y-.27,z
        else:
            # Inclined bedding separated by irregular near-vertical joints.
            fault = .61*sin(.57*x+.36*z+.12*y)+.39*sin(.4*z-.22*x)
            fold = sin(.32*x-.49*z)+.3*sin(1.27*x+.73*z)
            bed = (.254*y+.032*x+.06*fold)%1
            lift = (.64+.73*fault+.39*fold+1.17*(1-bed))*strength
            # Less than a quarter sample of jitter keeps the horizontal
            # projection of the triangles from folding back on itself.
            pt = (x+.235*sin(x*2.31+z*.91), y+lift-.11,
                  z+.235*sin(z*1.85-x*1.31))
        samples[x,z] = pt
        return pt

    for i,j in sorted(bare):
        a,b,c,d = h[i,j],h[i,j+2],h[i+2,j+2],h[i+2,j]
        grid = (stone(i,a,j),stone(i,(a+b)*.5,j+1),stone(i,b,j+2),
                stone(i+1,(a+d)*.5,j),stone(i+1,(a+c)*.5,j+1),stone(i+1,(b+c)*.5,j+2),
                stone(i+2,d,j),stone(i+2,(c+d)*.5,j+1),stone(i+2,c,j+2))
        for k in (0,1,3,4):
            pts = grid[k],grid[k+1],grid[k+4],grid[k+3]
            if (i*13+j*11+k*7)%5<2:
                pts = pts[1:]+pts[:1]
            patch.visual(pts,0x88745e,SCARP)
