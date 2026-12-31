"""Small fittings and accumulated wear inside the existing stone plinth."""
from math import sin,cos,pi,tau
from random import Random
from . import textiles

# Dedicated prop IDs precede terrain blend codes, which start at 41.
HORIZONTAL, POTTERY, PATINA, PAPER = 35,36,37,38


def vessel(m,x,y,z,r,col,lid,stretch=1.):
    # Make the two hoops part of the vessel profile. A separate tangent
    # beam can intersect the glaze after float32 placement in the far south.
    profile=[(0,.51),(.074,.61),(.12,.59),(.21,.7),(.42,.846),(.61,.949),(.77,1.),(.925,1.02),
             (1.09,.986),(1.10,1.014),(1.14,1.003),(1.15,.965),(1.23,.922),
             (1.253,.901),(1.263,.931),(1.303,.899),(1.313,.846),
             (1.33,.83),(1.412,.697),(1.48,.51),(1.59,.44),(1.63,.52),(1.73,.52),
             (1.76,.39),(1.52,.36)]
    def pt(j,row):
        h,w=row
        a=tau*j/28
        return (x+r*w*cos(a),y+r*h*stretch,z+r*w*sin(a))
    for j in range(28):
        for a,b in zip(profile,profile[1:]):
            hoop=1.09<=a[0]<1.15 or 1.253<=a[0]<1.313
            m.quad(pt(j,a),pt(j+1,a),pt(j+1,b),pt(j,b),
                   0x9f875f if hoop else col,PATINA if hoop else POTTERY)
    m.round(x,y+1.48*r*stretch,z,.37*r,.015,0x1b1716,.41*r,16)
    if lid:
        m.round(x,y+1.74*r*stretch,z,.61*r,.1*r,0x64432e,.48*r,15)
        m.round(x,y+1.74*r*stretch+.1*r,z,.177*r,.135*r,0x84644b,.138*r,12)
    for side in (-1,1):
        def ear(i):
            a=i*pi/7
            return (x+side*r*(.78+.312*sin(a)),y+r*stretch*(1.18+.24*cos(a)),z)
        for i in range(7):m.beam(ear(i),ear(i+1),.058*r,col,n=5,material=POTTERY)


def bowl(m,x,y,z,r):
    section=[(0,.34),(.11,.34),(.21,.63),(.38,.84),(.62,1.),(.655,.94),
             (.41,.765),(.27,.554),(.21,.32),(.21,0.)]
    def pt(i,level):
        a=tau*i/24
        height,width=section[level]
        return x+r*width*cos(a),y+r*height,z+r*width*sin(a)
    for j in range(24):
        for k in range(len(section)-1):
            color=0xb39b71 if k==4 else 0x6b7b68 if k>4 else 0x364f47
            verts=(pt(j,k),pt(j+1,k),pt(j+1,k+1),pt(j,k+1))
            m.faces.append((verts[:3] if k==len(section)-2 else verts,color,POTTERY))


def chest(m,x,y,z,side,wood,brass):
    for j in range(4):
        m.box(x,y+j*.095,z,.69,.091,.43,wood if j%2 else 0x503723,HORIZONTAL)
    m.box(x,y+.383,z,.73,.067,.471,0x62412b,HORIZONTAL)
    for sign in (-1,1):
        end=x+sign*.263
        m.box(end,y+.013,z,.046,.44,.481,0x312b24,PATINA)
        for j in (.062,.33,.413):
            m.beam((end,y+j,z+side*.24),(end,y+j,z+side*.253),.014,brass,n=6,material=PATINA)
    m.box(x,y+.205,z+side*.241,.111,.221,.014,brass,PATINA)
    m.box(x,y+.243,z+side*.257,.045,.078,.034,0x28231c,PATINA)


def porch(m,x,y,z,w,d,h,side,royal):
    rng=Random(f'porch/{x}/{z}/{w}/{side}')
    face=z+side*d*.5
    wood=0x743229 if royal else 0x4b3426
    brass=0xab8958 if royal else 0x89663c
    # A low, multi-board plank table on one side, leaving both doors open.
    hand=rng.choice((-1,1))
    a=x+hand*w*.32
    top=y+.48 if not royal else y+.639
    width=min(2.38,.211*w)
    for i in (-1,1):
        for j in (-1,1):
            m.box(a+i*width*.399,y,face+side*(-.115+j*.211),.077,top-y,.079,wood)
        m.box(a,top-.164,face+side*(-.115+i*.21),width-.171,.144,.053,wood,HORIZONTAL)
    for j in range(4):
        m.box(a+rng.uniform(-.022,.022),top-.019,face+side*(j*.166-.369),
              width+rng.uniform(-.026,.032),.068,.159,rng.choice((wood,0x573624)),HORIZONTAL)
    vessel(m,a+hand*.236*width,top+.052,face-side*.139,
           min(.255,width*.144),rng.choice((0x3c534e,0x664938,0x4a3e35)),True,1.43)
    bowl(m,a-hand*.019*width,top+.052,face-side*.047,.174)
    bowl(m,a-hand*.258*width,top+.052,face-side*.218,.136)
    # Closed woven blind over part of the other bay. Vary broken ends.
    center=x-hand*w*.32
    if royal:
        # Suspended silk panel with a gilt border and a pierced bronze boss.
        for sign in (-1,1):
            ux=center+sign*.087*w
            vy=face-side*.32
            # The heavy bronze edging holds the panel in place. Only the
            # exposed fringe below this rigid frame can swing independently.
            m.box(ux,y+1.06,vy,.32,2.398,.034,0x631f19,PAPER)
            for edge in (-1,1):m.box(ux+edge*.137,y+1.15,vy+side*.022,.017,2.28,.018,brass,PATINA)
            for j in range(2):
                cy=y+1.83+j*.882
                for i in range(24):
                    def point(k):
                        t=tau*k/24
                        r=.102+.032*sin(6*t)
                        return ux+r*cos(t),cy+r*1.81*sin(t),vy+side*.043
                    m.beam(point(i),point(i+1),.012,brass,n=4,material=PATINA)
            for i in range(7):
                tx=ux+.044*(i-3)
                textiles.fringe(m,(tx,y+1.089,vy),(tx+.018,y+.836+rng.random()*.096,vy+.031),.012,0x88271e)
    else:
        high=y+h-1.46
        depth=face-side*.424
        for j in range(rng.randrange(8,18)):
            half=width*.49
            height=high-j*.044
            m.beam((center-half,height,depth),(center+half+rng.uniform(-.046,.075),height+.062,depth),
                   .022,rng.choice((0x805940,0x5c4834,0x936d44)),.021,6,HORIZONTAL)
        for delta in (-.38,.31):
            u=center+delta*width
            m.beam((u,y+h-1.1,depth),(u+.014,height-.19,depth+side*.033),.018,0x2c211e,n=5)
        for i in range(5):
            u=center+hand*(width*.405+i*.067)
            m.beam((u,y,face-side*.077),(u-.174*hand,y+1.31+rng.random()*.67,face-side*.456),
                   .05,rng.choice((0x654c34,0x513c2c,0x886947)),.048,5)
        vessel(m,center+hand*width*.157,y,face-side*.168,.311,0x46473e,False,.89)
        chest(m,center-hand*width*.263,y,face-side*.069,side,wood,brass)
    # Broken dressed stones below the bays. A separate random stream avoids
    # shifting the layout RNG, walk polygons or collider coordinates.
    for sign in (-1,1):
        u=x+sign*w*.309
        for i in range(6):
            size=w*.052
            xx=u+(i-2.5)*size
            # The cap ends at +.3425. Project the broken blocks beyond its
            # lip and leave a mortar joint below the tread at y-.013.
            m.box(xx,y-.172,face+side*.360,size-.012,rng.uniform(.114,.139),.058,
                  rng.choice((0x6a695f,0x787669,0x545750)),32)
            if i in (1,4):
                m.box(xx,y-.213,face+side*.354,size*.77,.044,.058,0x52564a,32)
        for i in range(14):
            xx=u+rng.uniform(-.135,.135)*w
            zz=face+side*rng.uniform(.344,.683)
            m.leaf((xx,.019,zz),rng.random()*tau,rng.uniform(.073,.172),.042,.037,
                   rng.choice((0x744329,0x664625,0x915232)),False)
