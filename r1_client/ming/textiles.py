"""One support quad per textile. Subdivide *after* placement so copies of
the same gate, vessel or hall have independent cuts, grain and wind phases.
The low five bits of the packed material stay 31, outside ground masks.
"""
from math import atan2, cos, floor, hypot, pi, sin, tau
from random import Random
from struct import Struct

FLAG, STANDARD, REMNANT, RIBBON, FRINGE, CANVAS, SAIL = range(63,256,32)
MATERIALS = frozenset(range(63,256,32))
# Keep in sync with clothDye in textiles.hlsli. Preserve the faction colours.
PALETTE=(0x99221e,0xb79463,0x234c69,0x78291f,0xc48c25,0x9f502e,0xe2cba1,0x30524a,
         0xb6ae9c,0xb24823,0x631f19,0x903423,0x92714c,0xdfb27a,0xb26538,0xeadabd)
PENNANT_RED=PALETTE[0]
PACK=Struct('<3fI').pack

def swatch(rgb):
    if rgb in PALETTE:return PALETTE.index(rgb)
    return min(range(len(PALETTE)),key=lambda i:sum((((rgb>>s)&255)-((PALETTE[i]>>s)&255))**2
                                                   for s in (0,8,16)))

def hanging(m,x,y,z,width,length,color,kind=FLAG):
    m.quad((x,y,z),(x+width,y,z),(x+width,y-length,z),(x,y-length,z),color,kind)

def fringe(m,a,b,width,color):
    m.quad((a[0]-width,*a[1:]),(a[0]+width,*a[1:]),
           (b[0]+.42*width,*b[1:]),(b[0]-.42*width,*b[1:]),color,FRINGE)

def identity(a,kind,battle):
    x,y,z=a
    seed=(round(x*64)*73856093 ^ round(z*64)*19349663 ^ round(y*64)*83492791 ^ kind*9161)&0xffffffff
    seed=(seed^(seed>>16))*0x45d9f3b
    # Stagger the wear of adjacent four-unit standard bays. Never consume
    # the district RNG. The same hook gets the same age in every patch.
    wear=(floor(x/4)+floor(z/4)+round(y*3))%4 if kind==FLAG else (seed>>18)&3
    if battle:wear=min(3,wear+1+(battle>=6))
    if kind==REMNANT:wear=3
    return seed,wear*64+((seed^(seed>>13))&63)

def emit(mesh,points,color,kind,battle=0):
    a,b,c,d=points
    if kind==REMNANT and a[1]<d[1]:a,b,c,d=d,c,b,a  # mirrored wreck
    key,stamp=identity(a,kind,battle)
    dx,dz=b[0]-a[0],b[2]-a[2]
    pennant=kind==RIBBON and color==PENNANT_RED
    if pennant:dx,dz=d[0]-a[0],d[2]-a[2]
    length=hypot(dx,dz)
    axis=round(atan2(dz,dx)*8/tau)&7
    # u:5, v:4, instance:8 (incl. 2 bits of wear), dye:4, heading:3
    bits=kind<<24 | axis<<21 | swatch(color)<<17 | stamp<<9
    banner=kind in (FLAG,STANDARD,REMNANT)
    if banner:cols,rows=30,15
    elif pennant:cols,rows=5,15
    elif kind==RIBBON:cols,rows=(10 if length>.8 else 3),5
    elif kind==FRINGE:cols,rows=1,3
    else:cols,rows=6,5
    cuts={}
    holes=set()
    if banner:
        rng=Random(key)
        age=stamp>>6
        scrap=kind==REMNANT
        # Grade zero still has a worn selvage. Use an independent stream
        # so repairs to the hem cannot change pleat spacing or wind timing.
        if age==0:
            edge=Random(key^0x7219)
            nick=edge.randrange(3,cols-2)
            depth=edge.uniform(.031,.053)
            cuts.update({nick-1:depth*.43,nick:depth,nick+1:depth*.23})
            cuts[cols-2 if nick<cols//2 else 2]=.018
        # V-shaped tears and a few missing threads in the torn selvage.
        for _ in range(8 if scrap else age):
            x=rng.randrange(1,cols)
            depth=rng.uniform(.085,.33 if scrap else .086+age*.05)
            for i in range(max(0,x-3),min(cols+1,x+4)):
                cuts[i]=max(cuts.get(i,0),depth*max(0,1-abs(i-x)*rng.uniform(.33,.81)))
        if scrap or age==3:
            for _ in range(5 if scrap else 1):
                x=rng.randrange(1,cols-1)
                j=rng.randrange(7,13)
                holes.add((x,j))
                if scrap:holes.add((x,j+1))
        phase=rng.random()*tau
        hem=[]
        for i in range(cols+1):
            u=i/cols
            uneven=.006*sin(u*17+phase)+(.002+.006*age)*rng.uniform(-1,1)
            loss=.018*age+cuts.get(i,0)
            if scrap:loss+=.15+.22*(.5+.5*sin(9*u+phase))
            if kind==STANDARD and 4<=i<=cols-4:loss+=.112
            hem.append(min(.67,loss+uneven))
    prev=[]
    for j in range(rows+1):
        row=[]
        t=j/rows
        for i in range(cols+1):
            u=i/cols
            v=t
            if banner:
                v-=hem[i]*t**2 if hem[i]<.44 else hem[i]*t**1.4
            x,y,z=((a[k]+(b[k]-a[k])*u)*(1-v)+(d[k]+(c[k]-d[k])*u)*v for k in range(3))
            if banner:
                # A little gathered slack, including different pleat spacing
                # on the two sides. The top edge stays on the crossbar.
                fold=.062*sin(13*u+phase+t*2.2)+.029*cos(24*u+phase*2.12-t*3.4)
                x+=dx/length*(.5-u)*.12*t
                z+=dz/length*(.5-u)*.12*t
                x-=dz/length*fold*t
                z+=dx/length*fold*t
                if holes and 0<i<cols and 0<j<rows and any(
                    (i-r,j-s) in holes for r in (0,1) for s in (0,1)):
                    slit=rng.uniform(-.012,.012)
                    x+=dx*slit
                    z+=dz*slit
                    y+=rng.uniform(-.067,.067)
            elif pennant:y-=.10*sin(pi*t)
            elif kind in (CANVAS,SAIL):
                bow=sin(pi*u)*sin(pi*t)
                if kind==CANVAS:y-=.083*bow
                else:
                    x-=.054*dz/length*bow
                    z+=.054*dx/length*bow
            row.append(PACK(x,y,z,bits|(i*30//cols)|(j*15//rows)<<5))
            if j and i and (i-1,j-1) not in holes:
                mesh.extend(prev[i-1]+prev[i]+row[i]+prev[i-1]+row[i]+row[i-1])
            if banner and j==rows and i and (rng.random()<.045+.096*age or
                                             (age==0 and i in (nick-1,nick+1))):
                # Tapered loose warp threads follow the same displaced
                # attachment vertex in both the visible and the depth pass.
                tag=bits|(i*30//cols)|(15<<5)
                width=.003+rng.random()*.004
                lean=rng.uniform(-.012,.012)
                tip=PACK(x+dx*lean,y-rng.uniform(.04,.13),z+dz*lean+.012,tag)
                mesh.extend(row[i]+PACK(x-dx*width,y+.006,z-dz*width,tag)+tip)
        prev=row
