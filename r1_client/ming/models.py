"""Original modular scenery. Coordinates are Y-up, lengths in R1 world units.
The Blender authoring file and the renderer consume these same coloured faces.
"""
from math import sin, cos, pi, tau, sqrt, ceil, floor
from random import Random
from .veranda import porch, HORIZONTAL, POTTERY, PATINA, PAPER
from .scale import PLINTH, POST_TOP, RAIL_TOP, facade
from . import textiles

VERMILION = 0x78291f
WOOD = 0x4c3024
GOLD = 0xb3864e
STONE = 0x85847c
DARK = 0x293837
JADE = 0x30524a
WHITE = 0xb6ae9c
BRICK = 0x73736c
TILE = 0x283337
WATER = 0x418786
# Unused packed codes below the first blended terrain material (9 | 32).
ROCK, BARK, LEAF = 32, 33, 34
BLADE, HALF_BLADE = 39, 40
# The low five bits of all textile variants are 31, never a terrain ID.
MODEL_MATERIALS = frozenset((*range(9),30,31,ROCK,BARK,LEAF,HORIZONTAL,
                             POTTERY,PATINA,PAPER,BLADE,HALF_BLADE)) | textiles.MATERIALS

class Mesh:
    def __init__(self):
        self.faces = []
        self.blocks = []
        self.deck = []

    def quad(self,a,b,c,d,color,material=0):
        self.faces.append(((a,b,c,d),color,material))

    def block(self,x,z,w,d):
        self.blocks.append((x-w/2,z-d/2,x+w/2,z+d/2))

    def box(self,x,y,z,w,h,d,color,material=0,*,joined_x=None):
        a,b,c,e = x-w/2,x+w/2,z-d/2,z+d/2
        corners = [(a,y,c),(a,y,e),(b,y,e),(b,y,c)]
        top = [(u,y+h,v) for u,_,v in corners]
        self.quad(*top,color,material)
        for i in range(4):
            p,q=corners[i-1],corners[i]
            if joined_x and i in (1,3):
                # End faces of adjoining masonry only exist above the lower block.
                low=max(y,joined_x[i//2])
                if low>=y+h-1e-6:continue
                p,q=(p[0],low,p[2]),(q[0],low,q[2])
            self.quad(p,q,top[i],top[i-1],color,material)
        if y>0.2:
            self.quad(*reversed(corners),color,material)

    def round(self,x,y,z,r,h,color,top=0,n=8,depth=1,*,tilt=None,phase=0):
        def ring(t,r):
            return [(x+cos(i*2*pi/n+phase)*r,t,z+sin(i*2*pi/n+phase)*r*depth) for i in range(n)]
        base,cap=ring(y,r),ring(y+h,top)
        if tilt:
            cap=[(u,t+(u-x)*tilt[0]+(v-z)*tilt[1],v) for u,t,v in cap]
        for i in range(n):
            self.quad(base[i-1],base[i],cap[i],cap[i-1],color)
        if top: self.faces.append((tuple(cap),color,0))

    def beam(self,a,b,r,shade=WOOD,tip=None,n=5,material=0):
        # Tapered oblique timber with a stable perpendicular frame.
        dx,dy,dz=(q-p for p,q in zip(a,b))
        length=sqrt(dx*dx+dy*dy+dz*dz)
        if length<1e-5:return
        side=sqrt(dx*dx+dz*dz)
        u=(dz/side,0,-dx/side) if side else (1,0,0)
        v=(dy*u[2]/length,(dz*u[0]-dx*u[2])/length,-dy*u[0]/length)
        def rim(p,r,i):
            c=r*cos(2*pi*i/n)
            s=r*sin(2*pi*i/n)
            return tuple(k+c*x+s*y for k,x,y in zip(p,u,v))
        if shade in (0x382b27,0x312523,0x372c28,0x443329):material=BARK
        t=r if tip is None else tip
        low=[rim(a,r,i) for i in range(n)]
        high=[rim(b,t,i) for i in range(n)]
        for i in range(n):
            self.quad(low[i-1],low[i],high[i],high[i-1],shade,material)

    def lamp(self,x,y,z,paper=0xf5722e,scale=1,cage=False):
        first=len(self.faces)
        # Flexible paper hoops on a turned lacquer body, with silk tassels.
        n=20
        def rib(j,h,r):
            return x+r*cos(j*2*pi/n),y+h,z+r*sin(j*2*pi/n)
        profile=[(0,.185),(.048,.247),(.132,.312),(.225,.349),(.335,.361),
                 (.447,.346),(.547,.31),(.614,.242),(.65,.174)]
        for i in range(n):
            for (h,r),(t,s) in zip(profile,profile[1:]):
                self.quad(rib(i,h,r),rib(i+1,h,r),rib(i+1,t,s),rib(i,t,s),paper,30)
                if not i%4:
                    self.beam(rib(i,h,r+.002),rib(i,t,s+.002),.006,VERMILION,n=3)
        for h,r,top,col in [(-.12,.115,.18,DARK),(-.074,.162,.176,GOLD),
                            (-.028,.214,.204,DARK),(.621,.204,.215,DARK),
                            (.667,.192,.153,GOLD),(.713,.161,.102,DARK)]:
            self.round(x,y+h,z,r,.048,col,top,16)
        self.round(x,y+.74,z,.023,.51,WOOD,.02,6)
        self.round(x,y-.246,z,.036,.139,VERMILION,.022)
        self.round(x,y-.305,z,.069,.096,GOLD,.043,10)
        for j in range(11):
            textiles.fringe(self,rib(2*j,-.295,.034),rib(2*j,-.614+.077*sin(4*j),.065),
                            .015,VERMILION if j%3 else 0xb24823)
        if cage:
            # Interlacing splints hug the paper instead of a solid orange shell.
            def lattice(k,i,hand):
                h,r=profile[k]
                angle=tau*i/11+hand*k*.327
                R=r+.017+hand*.004
                return x+R*cos(angle),y+h,z+R*sin(angle)
            for hand in (-1,1):
                for i in range(11):
                    for k in range(8):
                        self.beam(lattice(k,i,hand),lattice(k+1,i,hand),.012,0x5c3724,n=4)
        # One internal triangle, first vertex at the bulb centre (see render.h).
        self.faces.append((((x,y+.32,z),(x+.04,y+.32,z),(x,y+.36,z)),0xff8039,30))

        if scale!=1:
            for j in range(first,len(self.faces)):
                corners,rgb,mat=self.faces[j]
                self.faces[j]=(tuple((x+(a-x)*scale,y+(b-y)*scale,z+(c-z)*scale)
                                     for a,b,c in corners),rgb,mat)

    def votive_tree(self,x,z):
        # The gate pier and the roots share a footprint. Cords tie at 5.8.
        rng=Random('courtyard-sophora')
        def pt(u,h,v):
            return x+u,h,z+v
        bark=(0x312523,0x372c28,0x443329)
        for i in range(6):
            a=i*2.4
            self.fern(x+.56*cos(a),.012,z+.56*sin(a),.62+.173*sin(i),i)
        trunk=[pt(0,-.22,0),pt(.07,1.22,.08),pt(-.18,2.9,.06),
               pt(-.7,4.35,.16),pt(0,5.83,0),pt(.16,7.23,-.47),
               pt(-.52,8.14,-.32),pt(-.22,9.39,-.62)]
        sizes=(.65,.46,.42,.41,.33,.24,.15,.05)
        for i in range(7):
            self.beam(trunk[i],trunk[i+1],sizes[i],bark[i%3],sizes[i+1]+.04,9)
            for j in range(6):
                def vein(k):
                    u,h,v=trunk[k]
                    a=j*1.047+k*.48
                    r=sizes[k]*.89
                    return u+r*cos(a),h,v+r*sin(a)
                self.beam(vein(i),vein(i+1),sizes[i]*.26,bark[(j+1)%3],sizes[i+1]*.32,4)
        for i in range(9):
            a=i*2.4
            self.beam(trunk[1],pt(1.29*cos(a),-.19,1.29*sin(a)),.24,bark[i%3],.06)
        for i in range(11):
            a=2.4*i+.61
            base=trunk[3+i//3]
            length=rng.uniform(3.1,5.1)-i*.14
            for j in range(4):
                a+=rng.uniform(-.64,.64)
                f=length*(.32 if j<2 else .21)
                b=(base[0]+f*cos(a),base[1]+rng.uniform(-.14,1.14),base[2]+f*sin(a))
                r=(.28-.014*i)*(.69**j)
                self.beam(base,b,r,bark[i%3],r*.74)
                for side in (-1,1):
                    angle=a+side*rng.uniform(.37,1.28)
                    tip=(b[0]+.85*cos(angle),b[1]+rng.uniform(.1,1.46),b[2]+.85*sin(angle))
                    self.beam(b,tip,.53*r,bark[1],r*.18,4)
                    for k in (-1,1):
                        end=(tip[0]+.68*cos(angle+.42*k),tip[1]+rng.uniform(.16,.91),
                             tip[2]+.68*sin(angle+.42*k))
                        self.beam(tip,end,.19*r,bark[0],.007,3)
                        # Only the outer buds of the old lantern tree still
                        # carry autumn foliage. Keep the hanging cords clear.
                        for shoot in range(4):
                            angle2=angle+.8*k+.96*(shoot-1.5)
                            self.shoot(end,angle2,.52+.26*cos(i+shoot),.37*sin(k+j+shoot),
                                       (0x8d682a,0xb6822e,0x786126,0xc99334)[(i+j+shoot)%4])
                if j==2 and i in (1,2,4,7):
                    u,h,v=b
                    low=max(2.94,h-rng.uniform(2.3,4.5))
                    self.beam(b,(u,low+1.12,v),.029,DARK,n=4)
                    self.lamp(u,low,v,0xe3c087)
                elif j>0 and rng.random()<.39:
                    u,h,v=b
                    y=h-rng.uniform(.88,2.9)
                    self.beam(b,(u,y,v),.02,DARK,n=3)
                    self.quad((u-.071,y,v),(u+.071,y,v),(u+.18,y-.79,v+.15),
                              (u+.046,y-.64,v+.17),rng.choice((VERMILION,WHITE)),textiles.RIBBON)
                base=b

    def cord(self,a,b,count):
        def point(t):
            x,y,z=(v+(w-v)*t for v,w in zip(a,b))
            return x,y-4*t*(1-t),z
        for i in range(12):
            self.beam(point(i/12),point((i+1)/12),.032,DARK,n=4)
        for i in range(count):
            u,h,v=point((i+.5)/count)
            self.lamp(u,h-1.14,v)

    def roof(self,x,y,z,w,d,h,shade=TILE,trim=STONE,detail=False):
        # Four flared corners, concave tile slopes and a raised central ridge.
        ridge=max(.06,(w-d*.84)*.5)
        age=Random(f'tiles/{x}/{y}/{z}')
        worn=detail and shade==TILE
        def edge(u,v,t):
            k = (1-t)*w*.5+t*ridge
            up = h*(.63*t*t+.37*t)+abs(u*v)**4*.66*(1-t)
            return x+u*k,y+up,z+v*d*.5*(1-t)
        for s in (-1,1):
            for side in (False,True):
                def f(u,t):
                    return edge(s,u,t) if side else edge(u,s,t)
                n=(12 if side else 24) if detail else (6 if side else 12)
                rows=7 if detail else 3
                for i in range(n):
                    a,b = 2*i/n-1,2*(i+1)/n-1
                    for j in range(rows):
                        self.quad(f(a,j/rows),f(b,j/rows),f(b,(j+1)/rows),f(a,(j+1)/rows),shade,2)
                    p,q = f(a,0),f(b,0)
                    self.quad(p,q,(q[0],q[1]-.18,q[2]),(p[0],p[1]-.18,p[2]),trim)
                if side:
                    for j in range(rows):
                        for a in (1,-1):
                            p,q=f(a,j/rows),f(a,(j+1)/rows)
                            if detail:
                                for rise,r,col in ((.14,.139,DARK),(.266,.061,trim)):
                                    self.beam((p[0],p[1]+rise,p[2]),(q[0],q[1]+rise,q[2]),r,col,n=8,material=2)
                            self.quad(p,q,(q[0],q[1]+.16,q[2]),(p[0],p[1]+.16,p[2]),trim)
            self.round(x+s*ridge,y+h,z,.23,.64,trim,.09)
            # Upturned end ornaments and stepped ridge saddles.
            for j in range(3):
                u=x+s*(ridge-.13+.185*j)
                self.box(u,y+h+.13+j*.18,z,.41,.235,.39-j*.056,trim)
            for side in (-1,1):
                tip=edge(s,side,0)
                self.beam(tip,(tip[0]+s*.41,tip[1]+.62,tip[2]+side*.36),.136,trim,.025)
                for k in range(3):
                    p=edge(s,side,.11*(k+1))
                    self.round(p[0],p[1]+.12,p[2],.114,.206,trim,.072,5)
        self.box(x,y+h-.06,z,2*ridge+.24,.25,.25,trim)
        # Tiled eave ends and the dark fascia beneath.
        for side in (-1,1):
            n=max(4,round(w/.266))
            for i in range(n):
                u=2*(i+.5)/n-1
                a,b,c=edge(u,side,0.)
                # Barrel-tile noses and exposed rafter tails. Follow the eave
                # profile rather than running a straight beam through the hips.
                if i%2==0:
                    split=age.uniform(.02,.184) if worn else 0
                    self.box(a,b-.213,c-side*(.17-.5*split),.122,.127,.401+split,WOOD)
                    if worn:
                        for j in range(age.randrange(1,4)):
                            tx=a+age.uniform(-.053,.053)
                            self.beam((tx,b-.174,c+side*split),(tx+.019,b-.179-age.random()*.083,
                                      c+side*(split+.117*age.random())),.017,0x795339,.002,4)
                if worn and age.random()<.068:
                    # Missing tile reveals a dark trough and a splintered tail.
                    self.box(a,b-.004,c-side*.121,.172,.014,.208,0x3f3734,HORIZONTAL)
                    continue
                self.beam((a,b+.018,c+side*.047),(a,b+.044,c-side*.24),.085,
                          shade if i%3 else DARK,.084,10 if detail else 6,2)
                self.beam((a,b+.018,c+side*.048),(a,b+.018,c+side*.07),.084,
                          DARK,.006,10 if detail else 6,2)
                if detail:
                    # Round-end tiles and true convex cover tiles on the
                    # lower courses. Straight runs terminate at the hip.
                    self.beam((a,b+.018,c+side*.063),(a,b+.018,c+side*.084),
                              .052,trim,.024,8,2)
                    stop=min(.64,(w*.5-abs(a-x))/(w*.5-ridge))
                    def course(t,k):
                        u=(a-x)/(w*.5*(1-t)+ridge*t)
                        px,py,pz=edge(u,side,t)
                        return px+.082*cos(k*pi/4),py+.027+.071*sin(k*pi/4),pz
                    rim=[course(0,k) for k in range(5)]
                    for j in range(ceil(stop*8)):
                        cap=[course(min(stop,(j+1)/8),k) for k in range(5)]
                        for k in range(4):
                            self.quad(rim[k],rim[k+1],cap[k+1],cap[k],shade if (j+i)%5 else DARK,2)
                        rim=cap
            self.box(x,y-.48,z+side*(d*.5-.36),w-1.34,.21,.17,0x413129,HORIZONTAL)
            if worn:
                for i in range(9):
                    tx=x+age.uniform(-.376,.376)*w
                    tz=z+side*(d*.5-.227)
                    self.beam((tx,y-.35,tz),(tx+age.uniform(.066,.4),y-.387,tz),
                              .014,0x1d1916,.003,3,HORIZONTAL)
                    if i%3:continue
                    for k in range(7):
                        xx=tx+age.uniform(-.093,.093)
                        self.beam((xx,y-.27,tz),(xx+.048,y-age.uniform(.43,.82),tz+side*.123),
                                  .012,age.choice((0x807253,0x52452c)),.002,3,31)
        self.box(x,y-.42,z,w-1,.42,d-1,WOOD)
        self.box(x,y-.34,z,w-.7,.13,d-.7,trim)

    def hall(self,x,z,w,d,style='town',y=0,levels=1,*,finish=None):
        royal = style=='capital'
        open_air = style=='pavilion'
        hill = style=='hill'
        wood = VERMILION if royal or open_air else WOOD
        tile = 0x624832 if royal else (JADE if open_air else TILE)
        trim = GOLD if royal or open_air else 0x575959
        plaster=0x947157 if hill else 0xa7a193
        if finish:
            plaster,tile,wood,trim=finish
        through=open_air and y==0
        dressed=y==0 and w>=8
        # Upper halls on a wall use the wall's actual base below them.
        if not through and y<2.6:self.block(x,z,w+.65,d+.65)
        if hill:
            for u in range(4):
                for v in (-1,1):
                    self.box(x+w*(u/3-.5),y,z+v*d*.5,.27,1.4,.27,WOOD)
            y+=1.1
        if open_air and not through:self.box(x,y,z,w+.65,.45,d+.65,STONE,1)
        # Store jars, boards and weeds on the existing stone plinth.
        if not through and y==0 and w>=6 and d>=5:
            local=Random(f'eaves/{x}/{z}')
            for s in (-1,1):
                u=x+s*(w/2-.06)
                v=z+local.uniform(-.17,.17)*d
                for i,r in enumerate((.27,.36,.22)):
                    l=v+(i-1)*.65
                    c=(0x663f29,0x394544,0x5b4335)[i]
                    for y0,y1,r0,r1 in ((0,1,.64,1),(1,1.63,1,.91),(1.63,2,.91,.56),(2,2.14,.62,.68)):
                        self.round(u,.45+y0*r,l,r*r0,(y1-y0)*r,c,r*r1,9)
                    self.round(u,.45+2.14*r,l,.54*r,.012,0x1b1b19,.53*r,9)
                for j in range(3):
                    l=v+(1.11+j*.18)*s
                    self.beam((u,.45,l),(u-.31*s,1.74+local.random(),l+.16),
                              .105,WOOD,.1,4)
                for j in range(6):
                    l=z+local.uniform(-.46,.46)*d
                    for i in range(11):
                        a=i*2.4
                        blade=.18+local.random()*.48
                        root=u+.31*s
                        tip=(root+.37*cos(a),.43+blade,l+.46*sin(a))
                        self.faces.append((((root-.061,.426,l),(root+.061,.43,l+.075),tip),
                                           local.choice((0x49502b,0x636036,0x576137)),31))
        for k in range(levels):
            h,clear,door=facade(style,w)
            if not open_air:
                # Entering the veranda takes two stone risers. Cut the recess
                # inside the existing blocked plinth, leaving the street clear.
                deck=WHITE if royal else STONE
                steps=door+.45
                if k==0:
                    self.box(x,y,z,w+.65,PLINTH,d-1.14,deck,1)
                    for sign in (-1,1):
                        zz=z+sign*(d*.5-.1225)
                        side=(w+.65-steps)/2
                        for hand in (-1,1):
                            xx=x+hand*(side+steps)*.5
                            self.box(xx,y,zz,side,PLINTH,.895,deck,1)
                            self.box(xx,y+.35,zz,side-.037,.087,.93,0x696868,1)
                        for j in (0,1):
                            self.box(x,y,z+sign*(d*.5+.1-.445*j),steps,
                                     (j+1)*PLINTH*.5,.447,deck,1)
                else:
                    self.box(x,y,z,w+.39,PLINTH,d+.37,deck,1)
                self.box(x,y+PLINTH,z,w-.81,h-PLINTH-.2,d-1.6,plaster)
                self.box(x,y+PLINTH,z,w-.76,.44,d-1.55,0x666660,1)
                for s in (-1,1):
                    # Every moulding sits in front of the last. Use separate
                    # depths for the paper, muntins, stiles and raised panels.
                    def block(u,v,offset,width,height,depth,col,mat=0):
                        self.box(x+u,y+PLINTH+v,z+s*(d/2-.8+offset),width,height,depth,col,mat)
                    block(0,0,.056,door+.34,.105,.37,DARK,3)
                    block(0,.105,.07,door,clear,.13,0x201b1a)
                    block(0,clear+.09,.16,door+.58,.169,.31,wood,3)
                    block(0,clear+.254,.18,door+.78,.071,.39,trim,3)
                    if dressed and k==0:
                        porch(self,x,y+PLINTH,z,w,d,h,s,royal)
                        # Hanging screen and inset beam, inside the veranda.
                        block(0,clear+.025,.39,door+.26,.061,.094,DARK,3)
                        for j in range(-4,5):
                            block(j*door*.1,clear+.1,.36,.052,.109,.085,trim,3)
                        for end in (-1,1):
                            self.fern(x+end*w*.414,y+PLINTH,z+s*(d/2-.23),.74,22+end+s)
                            self.fern(x+end*w*.452,y+.006,z+s*(d/2+.38),.58,39+end-s)
                    for side in (-1,1):
                        block(side*(door*.5+.058),.08,.164,.124,clear+.085,.205,wood,3)
                        # Paired doors with inset panels, nail heads, ring pulls.
                        u=side*door*.25
                        leaf=door*.5-.026
                        block(u,.12,.132,leaf,clear-.03,.081,wood,3)
                        for dx in (-1,1):
                            block(u+dx*(leaf*.5-.048),.12,.189,.086,clear-.03,.058,wood)
                        for base in (.13,.84,clear-.09):
                            block(u,base,.194,leaf-.032,.139,.06,wood)
                        if dressed and k==0:
                            # Raised lower panel, chamfered moulding and hinges.
                            block(u,.331,.188,leaf-.302,.417,.043,0x63271d if royal else 0x593627,3)
                            for sign in (-1,1):
                                block(u+sign*(leaf*.5-.15),.298,.211,.039,.48,.033,wood)
                                block(u,.526+.222*sign,.211,leaf-.29,.045,.035,wood)
                                block(u+side*(leaf*.5-.092),clear*.49+sign*.93,.234,.185,.084,.029,DARK)
                        if royal:
                            for i in range(4):
                                for j in range(7):
                                    block(u+leaf*(i-1.5)*.208,.425+j*.489,.20,.05,.05,.07,GOLD)
                        else:
                            block(u,1.09,.18,leaf-.19,clear-1.327,.024,0x795f40)
                            for dx in (-1,0,1):
                                block(u+dx*(leaf-.17)*.25,1.09,.202,.028,clear-1.32,.036,wood)
                            for j in range(7):
                                block(u,1.13+j*(clear-1.44)/6,.207,leaf-.163,.033,.042,wood)
                        pull=side*.178
                        # Keep the brass plate edges clear of the door stiles.
                        block(pull,1.394,.234,.118,.216,.07,0x896135)
                        def ring(j):
                            a=j*pi/6
                            return x+pull+.073*cos(a),y+PLINTH+1.387+.092*sin(a),z+s*(d/2-.496)
                        for j in range(12):
                            self.beam(ring(j),ring(j+1),.014,GOLD,.014,4)
                        # Side bays have a low masonry sill and a tall paper lattice.
                        u=side*.318*w
                        width=.219*w
                        sill=1.06 if royal else .98
                        wh=clear-sill-.25
                        block(u,sill-.14,.057,width+.23,.147,.269,0x52423a,3)
                        block(u,sill,.068,width,wh,.106,0x4e372b)
                        block(u,sill+.12,.124,width-.161,wh-.24,.045,
                              0xbf8953 if royal else 0x897257,PAPER)
                        for j in range(9):
                            off=(width-.119)*(j/8-.5)
                            block(u+off,sill+.04,.159,.033 if j%4 else .073,wh-.08,.049,wood)
                        for j in (0,.117,.32,.666,.883,1):
                            block(u,sill+.063+j*(wh-.16),.163,width-.063,.049,.058,wood)
                        block(u,sill+wh,.146,width+.19,.097,.25,wood)
                        if dressed and k==0:
                            for j in range(4):
                                mid=x+u+(width-.119)*(j/4-.375)
                                half=(width-.119)*.12
                                for h0 in (.216,.777):
                                    cy=y+PLINTH+sill+.063+h0*(wh-.16)
                                    r=min(.147,.095*(wh-.16))
                                    cz=z+s*(d*.5-.614)
                                    for sign in (-1,1):
                                        for up in (-1,1):
                                            self.beam((mid+sign*half,cy,cz),(mid,cy+up*r,cz),
                                                      .018,wood,n=4,material=3)
                            block(u,sill-.185,.162,width+.31,.052,.202,wood,3)
                        for j in range(4):
                            off=side*(door*.5-.11-j*.149)
                            block(off,clear+.125,.329,.057,.083,.034,GOLD if royal else DARK)
                    self.box(x,y+h-.51,z+s*d/2,w,.206,.312,JADE if royal else wood,HORIZONTAL)
                    self.box(x,y+h-.62,z+s*d/2,w,.096,.345,0x695239 if royal else wood,HORIZONTAL)
            for s in (-1,1):
                for u in (-.48,-.18,.18,.48):
                    xx,zz=x+w*u,z+s*d/2
                    if through and k==0:
                        self.box(xx,-.25,zz,.61,.65,.61,STONE,1)
                        self.block(xx,zz,.61,.61)
                    r=.201 if royal else .147
                    self.round(xx,y+.45,zz,r,h-.68,wood,r*.89,20 if dressed else 12)
                    self.round(xx,y+.437,zz,r+.093,.14,STONE,r+.083,12)
                    self.round(xx,y+.575,zz,r+.075,.135,0x706f66,r+.029,12)
                    self.round(xx,y+.709,zz,r+.04,.044,STONE,r+.02,12)
                    for i in range(3):
                        self.box(xx,y+h-.84+i*.147,zz+s*i*.093,
                                 .438+i*.22,.151,.421+i*.236,wood if i!=1 else trim,3)
                    for dx in (-.52,.52):
                        self.beam((xx,y+h-1.02,zz),(xx+dx,y+h-.52,zz+s*.59),.074,wood,.098,4)
                        self.box(xx+dx,y+h-.544,zz+s*.427,.26,.158,.49,wood)
                    self.round(xx,y+h-.9,zz,r,.05,trim,r,12)
                    if dressed and k==0:
                        for j in range(3):
                            lift=y+h-.916+.122*j
                            for hand in (-1,1):
                                key=xx+hand*(.152+.086*j)
                                self.box(key,lift,zz+s*(.141+.117*j),.16,.126,.31,wood,3)
                                self.box(key,lift+.072,zz+s*(.287+.117*j),.188,.053,.108,
                                         JADE if royal else 0x664431,3)
                        for j in range(2):
                            self.round(xx,y+.711+j*.059,zz,r+.021,.025,trim,r+.022,16)
                if k==0:
                    for side in (-1,1):
                        xx=x+s*w*.36
                        zz=z+side*(d/2+.53)
                        self.beam((xx,y+h-.47,zz),(xx,y+h-.92,zz),.019,WOOD,n=4)
                        self.lamp(xx,y+h-1.7,zz,paper=0xe3c087 if not royal else 0xf5722e,
                                  scale=.79 if royal else .746,cage=dressed)
            self.roof(x,y+h,z,w+2.5,d+2.5,min(w*.208,2.86),tile,trim,detail=k==0 and y<1 and w>=8)
            y+=h+1.25
            w,d=w*.83,d*.84

    def wall(self,x,z,n,along_x=True):
        def masonry(u,y,w,h,t,color):
            if along_x: self.box(x+u,y,z,w,h,t,color,1)
            else: self.box(x,y,z+u,t,h,w,color,1)
        self.block(x,z,n if along_x else 2,2 if along_x else n)
        masonry(0,0,n,3.65,2,BRICK)
        masonry(0,3.65,n,.24,2.2,STONE)
        for i in range(int(n/2)): masonry(i*2-n/2+1,3.89,1.1,.81,1.8,BRICK)

    def flag(self,x,z,khan=False,y=0):
        self.round(x,y,z,.115,7.1,WOOD,.072)
        self.round(x,y+6.86,z,.19,.56,GOLD,.015,6)
        self.box(x+.93,y+6.65,z,2.36,.11,.11,WOOD,3)
        # Emblem, trim, wrinkles and cuts all share a locally anchored sheet.
        dye=0xb79463 if khan else 0x99221e
        textiles.hanging(self,x+.12,y+6.65,z+.04,1.83,3.54,dye)
        for dx in (.22,1.64):
            self.round(x+dx,y+6.49,z,.048,.35,GOLD,.049,4)

    def shoot(self,p,a,length,rise,col,pine=False):
        # A slender triangular spine carries the attachment axis for an
        # instanced spray. A quad is still an ordinary standalone leaf.
        u,v=length*cos(a),length*sin(a)
        edge=(p[0]+.45*u-.036*v,p[1]+.48*rise+.025*length,p[2]+.45*v+.036*u)
        end=(p[0]+u,p[1]+rise,p[2]+v)
        self.faces.append(((p,edge,end),(col&~1)|int(pine),BLADE))

    def bough(self,p,a,r,col):
        # Swept lateral fans along a single woody leader, shorter at its end.
        dx,dz=cos(a)*r,sin(a)*r
        q=(p[0]+dx,p[1]+.23*r,p[2]+dz)
        self.beam(p,q,.038*r,0x49332a,.009*r,3,BARK)
        for j in range(9):
            t=(j+1)/10
            bud=(p[0]+t*dx,p[1]+.23*r*t,p[2]+t*dz)
            yaw=a+(-1 if j%2 else 1)*(1.35-.71*t+.19*sin(a+j))
            self.shoot(bud,yaw,r*(.82-.38*t),r*(.13+.24*sin(3.8*j+a)),col,True)
        self.shoot(q,a,.41*r,.32*r,col,True)

    def leaf(self,p,a,length,width,rise,col,fold=True):
        # The ridge and the drooping tip are separate from the leaf margins.
        co,si=cos(a),sin(a)
        def at(u,v,h):
            return (p[0]+length*u*co-width*v*si,p[1]+rise*u+length*h,
                    p[2]+length*u*si+width*v*co)
        tip=at(1,0,-.21)
        if fold:
            spine=at(.52,0,.126)
            # Each half has its own curved edge and interpolated local
            # coordinates for translucency, midrib, and wind at the tip.
            for sign in (-1,1):
                notch=.034*sin(p[0]*13+sign*1.6+p[2]*23)
                left=at(.32,sign,.071+notch)
                right=at(.743,.59*sign,.019-notch)
                self.quad(p,left,right,spine,col,HALF_BLADE)
                self.faces.append(((right,tip,spine),col,HALF_BLADE))
        else:
            self.quad(p,at(.48,.91,.11),tip,at(.43,-1,.021),col,BLADE)

    def fern(self,x,y,z,s,seed):
        local=Random(seed)
        for i in range(7):
            a=i*2.4+local.uniform(-.23,.23)
            size=s*local.uniform(.48,.93)
            height=s*local.uniform(.47,1.03)
            def frond(t):
                return (x+size*t*cos(a),y+height*t*(1.84-1.55*t),z+size*t*sin(a))
            for j in range(7):
                p=frond(j/7)
                self.beam(p,frond((j+1)/7),.011*s,0x585733,.007*s,3,LEAF)
                if not j:continue
                r=size*(.11+.168*sin(pi*j/7))
                for side in (-1,1):
                    self.leaf(p,a+side*(1.21-.093*j),r,.19*r,.4*r,
                              local.choice((0x485a32,0x68723c,0x46532d,0x84834a)),False)
            self.leaf(frond(1),a,.136*s,.031*s,-.093*s,0x60692e)

    def bamboo(self,x,y,z,seed):
        local=Random(seed)
        for i in range(8):
            a=2.4*i+local.uniform(-.36,.36)
            h=local.uniform(3.6,7.62)
            lean=local.uniform(.32,1.98)
            def node(t):
                d=.448+lean*t*t+.056*sin(5*t+i)
                return x+d*cos(a),y+h*t,z+d*sin(a)
            for j in range(13):
                p=node(j/13)
                radius=.061-.00364*j
                self.beam(p,node((j+1)/13),radius,0x52572f,radius-.002,8,BARK)
                self.beam(p,node((j+.094)/13),radius+.01,0x878156,radius+.005,8,BARK)
                if j==12:
                    tip=node(1.)
                    for k in range(7):
                        self.leaf(tip,a+2.4*k,.18+.07*sin(k),.024,.37+.176*cos(k),0x5b7136)
                if j<3 or (j%2 and local.random()>.47):continue
                b=j*2.4+a
                for k in range(3):
                    c=b+.24*sin(k)+local.uniform(-.25,.25)
                    span=local.uniform(.21,.46)
                    q=p[0]+span*cos(c),p[1]+local.uniform(.18,.34)-.173*k,p[2]+span*sin(c)
                    self.beam(p,q,.022-.006*k,0x46482a,.014-.005*k,4,BARK)
                    for hand in (-1,1):
                        for v in range(2):
                            self.leaf(q,c+hand*(.33+.8*v)+local.uniform(-.22,.22),local.uniform(.28,.69),local.uniform(.027,.055),
                                      local.uniform(-.24,.19),local.choice((0x505932,0x73773f,0x364d28)))
                    p=q

    def tree(self,x,y,z,s,kind,rng,*,woodland=False):
        # Keep the layout RNG identical to the original town generator.
        maple=kind=='maple'
        if kind!='pine':
            for _ in range(6):
                rng.random()
                rng.choice(range(3 if maple else 4))
        rand=Random(f'{x:.3f}/{z:.3f}/{kind}')
        def p(u,h,v):
            return x+s*u,y+s*h,z+s*v
        bark=0x382b27
        spine=[p(0,-.32,0),p(.05,1.8,.04),p(-.21,3.23,.16),p(.07,4.61,.31),p(-.23,6.22,.37)]
        for i in range(4):
            self.beam(spine[i],spine[i+1],(.27-i*.057)*s,bark,(.216-i*.057)*s,10)
        for i in range(5):
            a=i*2.4
            self.beam(p(0,.57,0),p(.93*cos(a),-.08,.93*sin(a)),.154*s,bark,.02*s,4)
        pine=kind=='pine'
        for i in range(11):
            a=i*2.4+rand.random()*.58
            h=2.25+i*.322
            l=rand.uniform(1.68,2.86)*(1.-.059*i if pine else .95)
            u,v=l*cos(a),l*sin(a)
            fork=p(u*.53,h+.51,v*.53+.14)
            j=1 if h<3.23 else 2 if h<4.61 else 3
            self.beam(spine[j],fork,.124*s,bark,.069*s,4)
            for sign in (-1,1):
                b=a+.39*sign
                end=p(l*cos(b),h+rand.uniform(.66,1.28),l*sin(b))
                self.beam(fork,end,.074*s,bark,.019*s,4)
                twig=(end[0]+s*.32*cos(b+.44),end[1]+s*rand.uniform(.29,.95),end[2]+s*.32*sin(b+.44))
                self.beam(end,twig,.023*s,bark,.004*s,3)
                if not (maple or pine) and rand.random()<.23:continue
                col=rand.choice((0x984128,0xb85827,0x7f2619) if maple else
                                (0x243932,0x344639,0x485439) if pine else (0x645332,0x5c6539,0x86733d))
                # The moving forest patch streams axes only. Keep individually
                # sculpted leaves on the handful of landmark trees in town.
                if woodland:
                    for k in range(8):
                        point=twig if k%3==0 else end
                        self.shoot(point,b+k*2.4+rand.uniform(-.33,.33),
                                   s*rand.uniform(.52,1.29),s*rand.uniform(-.34,.68),col,pine)
                    continue
                for k in range(6 if pine else 7):
                    t=k*2.4+rand.uniform(-.25,.25)
                    r=s*rand.uniform(.43,1.08)
                    def tip(f):
                        return (end[0]+r*f*cos(t),end[1]+r*(.32*f-.29*f*f+.13*sin(k)*f),
                                end[2]+r*f*sin(t))
                    self.beam(end,tip(1),.023*s,bark,.006*s,3)
                    self.shoot(tip(.27),t+.39*sin(k),r,.26*r,col,pine)
                    self.shoot(tip(.63),t-.76,r*.8,r*(.12+.26*cos(k)),col,pine)
                    for j in range(7 if maple or pine else 4):
                        angle=t+(1 if j%2 else -1)*rand.uniform(.29,1.31)
                        node=tip(.14+.132*j)
                        size=s*rand.uniform(.191,.427)
                        if pine:
                            for b0 in (-.31,0,.31):
                                self.leaf(node,angle+b0,size*(1-abs(b0)),.104*size,
                                          size*(.34+.22*sin(j)),col,False)
                        elif maple:
                            # The long central point and two shorter lobes
                            # meet at the petiole. Keep actual gaps at the tips.
                            size*=.73
                            rise=size*(.22+.48*sin(j))
                            self.leaf(node,angle,size,.241*size,rise,col,j%3==0)
                            for hand in (-1,1):
                                self.leaf(node,angle+hand*.541,.724*size,.226*size,
                                          rise*.73+.061*size*hand,col,False)
                        else:
                            self.leaf(node,angle,size,.353*size,size*(.39+.42*sin(j)),col,False)
        self.block(x,z,.72*s,.72*s)

    def bridge(self,cx,cz,royal=False,timber=False):
        slab = WOOD if timber else (WHITE if royal else STONE)
        for side in (-1,1):
            for end in (-1,1):
                self.box(cx+end*14,0,cz+side*4,16,.82,1.6,slab,1)
                self.box(cx+end*14,.82,cz+side*4,16,.24,1.85,slab)
        for i in range(-22,22):
            h,k=bridge_height(i),bridge_height(i+1)
            def p(u,v): return cx+u,bridge_height(u),cz+v
            top=(p(i,-3),p(i,3),p(i+1,3),p(i+1,-3))
            self.deck.append(top)
            self.quad(*top,slab,3 if timber else 1)
            for s in (-1,1):
                a,b=p(i,s*3),p(i+1,s*3)
                def low(pt):
                    return pt[0],0 if abs(pt[0]-cx)>=8 else 4.3,pt[2]
                self.quad(a,b,low(b),low(a),slab,3 if timber else 1)
                for dy,r in ((.205,.075),(.67,.056),(RAIL_TOP-.074,.078)):
                    self.beam((a[0],h+dy,a[2]),(b[0],k+dy,b[2]),r,slab,n=8)
                if i%2==0:
                    self.box(a[0],h-.05,a[2],.224,POST_TOP,.224,slab)
                    self.box(a[0],h+.036,a[2],.337,.24,.337,slab)
                    self.box(a[0],h+POST_TOP-.12,a[2],.295,.087,.295,slab)
                    if not timber:
                        for height,r0,r1 in ((.251,.204,.139),(.321,.137,.123),
                                             (1.177,.117,.157),(1.247,.157,.124)):
                            self.round(a[0],h+height,a[2],r0,.071,slab,r1,12)
                        self.round(a[0],h+POST_TOP+.017,a[2],.109,.116,slab,.136,12)
                        self.round(a[0],h+POST_TOP+.133,a[2],.136,.123,slab,.026,12)
                        for sign in (-1,1):
                            self.box(a[0],h+.397,a[2]+sign*.115,.138,.718,.012,0x716e64,ROCK)
                    self.round(a[0],h+POST_TOP-.04,a[2],.129,.15,slab,.072,8)
                elif not timber:
                    for sign in (-1,1):
                        # Carved railing. Leave the deck and approach intact.
                        for dx in (.26,.73):
                            t=i+sign*dx
                            mid=bridge_height(t)
                            for hand in (-1,1):
                                u=t+.221*hand
                                for dy in (.721,1.224):
                                    self.beam((cx+t,mid+.965,a[2]),(cx+u,bridge_height(u)+dy,a[2]),
                                              .033,slab,n=6,material=ROCK)
                        tx=i+sign*.269
                        ty=bridge_height(tx)
                        self.box(cx+tx,ty+.224,a[2],.068,RAIL_TOP-.26,.096,slab)
        for s in (-1,1):
            self.box(cx+7.5*s,0,cz,1,4.7,5.91,slab,3 if timber else 1)
        if timber:
            self.box(cx,4.42,cz,15,.55,6,slab,3)
        else:
            # The lowest springing remains above the heaviest helmet. Stagger
            # the voussoirs and keep the walkable deck exactly at its old height.
            for i in range(-14,14):
                def voussoir(j,s,offset=0):
                    return cx+j*.5,4.369-1.245*(j/14)**2-offset,cz+s*3.028
                self.quad(voussoir(i,1),voussoir(i+1,1),voussoir(i+1,-1),voussoir(i,-1),BRICK,1)
                for side in (-1,1):
                    for rise in (.021,.331):
                        self.beam(voussoir(i,side*1.017,-rise),voussoir(i+1,side*1.017,-rise),
                                  .047,STONE,n=7,material=ROCK)
                    a,b=voussoir(i,side*1.013),voussoir(i+1,side*1.013)
                    def lip(pt,dx):
                        return pt[0]+dx,pt[1]+.29,pt[2]+.061*side
                    self.quad(a,b,lip(b,-.019),lip(a,.019),
                              0x8b8779 if i%3 else 0x79786f,ROCK)
                for s in (-1,1):
                    a,b=voussoir(i,s),voussoir(i+1,s)
                    self.quad(a,b,(b[0],4.97,b[2]),(a[0],4.97,a[2]),BRICK,1)
                    self.quad(voussoir(i,s*1.01),voussoir(i+1,s*1.01),
                              voussoir(i+1,s*1.01,-.339),voussoir(i,s*1.01,-.339),
                              slab if i%2 else STONE,1)

    def water_vat(self,x,z):
        # Cast bronze fire reservoir. Leave the water below a hollow rolled
        # rim and hang two iron rings from bosses at waist height.
        bronze=0x513929
        lip=0x85603b
        self.round(x,0,z,1.142,.143,STONE,1.06,12)
        self.round(x,.143,z,.994,.152,BRICK,.966,12)
        profile=[(.616,.287),(.646,.392),(.824,.536),(.946,.878),(.952,1.221),
                 (.931,1.379),(.862,1.498),(.878,1.548),(.994,1.562),(.996,1.609),
                 (.796,1.606),(.778,1.548),(.801,1.34)]
        for i in range(28):
            def point(j,r,h):
                a=j*pi/14
                return x+r*sin(a),h,z+r*cos(a)
            for j,((r,y),(t,b)) in enumerate(zip(profile,profile[1:])):
                self.quad(point(i,r,y),point(i+1,r,y),point(i+1,t,b),point(i,t,b),
                          lip if j in (0,7,8,9) else bronze if j<9 else DARK)
            for h in (.844,1.256,1.302):
                self.beam(point(i,.956,h),point(i+1,.956,h),.014,lip,n=4)
        self.round(x,1.333,z,.806,.024,0x202e2d,.806,28)
        for s in (-1,1):
            self.beam((x,1.234,z+s*.91),(x,1.234,z+s*1.04),.156,lip,.093,10)
            def ring(j):
                return x+.163*sin(j*pi/10),1.077+.177*cos(j*pi/10),z+s*1.041
            for j in range(20):
                self.beam(ring(j),ring(j+1),.029,bronze,n=6)
        self.block(x,z,3,3)

    def field(self,x,z,rng):
        self.block(x,z,12,10)
        self.box(x,0,z,12,.13,10,0x90804a)
        self.box(x,.12,z,11.35,.07,9.35,0x67958a,4)
        self.boundary(x,.14,z,12,10,reed=True)
        crop=Random(f'paddy/{x}/{z}')
        for i in range(13):
            for j in range(9):
                u=x+i*.82-4.92+crop.uniform(-.29,.29)
                v=z+j-4+crop.uniform(-.33,.33)
                for s in (-1,1):
                    h=rng.uniform(.42,.8)
                    c=rng.choice([0x909735,0xbc9239,0x717d37])
                    if crop.random()<.19:continue
                    for k in range(3):
                        a=crop.uniform(-1.5,1.5)
                        bend=s*crop.uniform(.16,.39)
                        tip=(u+bend*cos(a)+.12,h*crop.uniform(.81,1.31),v+bend*sin(a))
                        self.faces.append((((u-.048,.18,v),(u+.062,.18,v+.075),tip),c,31))

    def stone(self,x,y,z,r,h,shade,tip=None,n=10):
        # Eroded strata and an offset crown. Use a separate random stream so
        # a new ridge cannot move the next obstruction in the walking map.
        local=Random(f'rock/{x:.3f}/{z:.3f}')
        drift=local.uniform(-.34,.34)
        angle=local.uniform(0,6.28)
        radii=[local.uniform(.67,1.17) for _ in range(n)]
        cap=min(.77,(tip or .46*r)/r)
        last=[]
        for t,width in ((0,.94),(.26,1),(.64,.83),(.87,.62),(.99,cap)):
            ring=[]
            for i in range(n):
                a=i*2*pi/n+angle+.23*t
                k=r*width*radii[i]*local.uniform(.89,1.08)
                ring.append((x+cos(a)*k+r*t*drift,y+h*(t+.077*t*sin(2*a+t)),z+.86*sin(a)*k))
                if last and i:
                    self.quad(last[i-1],ring[i-1],ring[i],last[i],shade,ROCK)
            if last:self.quad(last[-1],ring[-1],ring[0],last[0],shade,ROCK)
            last=ring
        for i in range(n):
            self.faces.append(((ring[i-1],ring[i],(x+r*drift,y+h*1.046,z)),shade,ROCK))

    def tuft(self,x,y,z,r,h,shade):
        for i in range(8):
            a=x+2.4*i+.41*z
            u,v=r*cos(a),r*sin(a)
            apex=h*(.72+.25*sin(4*i+a))
            w=.11*r
            self.quad((x-.1*u-w*sin(a),y,z-.1*v+w*cos(a)),
                      (x-.1*u+w*sin(a),y,z-.1*v-w*cos(a)),
                      (x+.56*u,y+apex,z+.56*v),(x+.14*u-w*sin(a),y+apex*.57,z+.14*v+w*cos(a)),
                      shade,LEAF)
            self.leaf((x+.44*u,y+apex*.85,z+.44*v),a,.94*r,.16*r,.11*h,shade,False)

    def lotus(self,x,z,i):
        radius=.38+.136*sin(i*2.4)
        def rim(j):
            a=j*5.97/18+2.4*i
            r=radius*(.96+.04*cos(5*a))
            return x+r*cos(a),.265+.044*sin(3*a)+.018*cos(5*a),z+r*sin(a)
        for j in range(18):
            self.faces.append((((x,.216,z),rim(j),rim(j+1)),0x526634 if i%3 else 0x73713c,LEAF))
        if i%4:return
        self.beam((x,.177,z),(x,.496,z),.018,0x576330,n=6,material=LEAF)
        self.round(x,.45,z,.05,.093,0xc69744,.063,10)
        for j in range(16):
            a=j*2.4
            length=.199-.006*j
            def petal(t,w):
                r=.026+length*t**1.53
                return (x+r*cos(a)-w*sin(a),.456+t*(.092+.009*j)-.32*w,
                        z+r*sin(a)+w*cos(a))
            color=0xc28c80 if j<8 else 0xecd2bc
            self.quad(petal(0,0),petal(.52,-.064),petal(1,0),petal(.51,.064),color,31)

    def understory(self,x,y,z,scale,seed):
        # Woody primary shoots, young terminal leaves, a few dead stalks.
        rng=Random(seed)
        for i in range(7):
            a=2.4*i+rng.uniform(-.32,.32)
            span=scale*rng.uniform(.29,.83)
            height=scale*rng.uniform(.38,1.41)
            p=x,y,z
            for j in range(5):
                t=(j+1)*.2
                c=a+.31*sin(3*t+i)
                q=(x+span*t*cos(c),y+height*t*(1.24-.31*t),z+span*t*sin(c))
                self.beam(p,q,.018*scale,0x50452e,.012*scale,4,BARK)
                for hand in (-1,1):
                    if rng.random()<.16:continue
                    r=scale*rng.uniform(.132,.281)
                    hue=rng.choice((0x4e5b29,0x353f21,0x7a7a39) if j<3 else
                                   (0x797937,0x6d853f,0x9b8538,0x92a055))
                    self.leaf(q,c+hand*rng.uniform(.44,1.51),r,.296*r,
                              r*(.32+.61*rng.random()),hue,j>2)
                p=q

    def pond(self,x,z,rng):
        self.block(x,z,15,10)
        self.box(x,0,z,15,.16,10,STONE,1)
        self.box(x,.14,z,14.25,.06,9.3,WATER,4)
        self.bamboo(x+5.76,.18,z-3.76,173)
        self.bamboo(x-.84,.18,z+4.15,22)
        bank=Random(f'bank/{x}/{z}')
        for j in range(11):
            # Clusters collect in seams. Leave part of the rim bare.
            zz=z+(-3.24 if j<6 else 2.68)+bank.uniform(-1.17,1.12)
            xx=x+bank.uniform(6.49,7.19)
            self.understory(xx,.173,zz,bank.uniform(.48,1.21),j)
            for k in range(4):
                r=bank.uniform(.093,.36)
                self.stone(xx+bank.uniform(-.58,.19),.126,zz+bank.uniform(-.31,.39),
                           r,r*bank.uniform(.64,1.18),0x605f53,n=7)
        for j in range(7):
            u=x+bank.uniform(1.68,5.96)
            self.understory(u,.18,z-4.12,bank.uniform(.6,1.16),j+21)
        for j in range(12):
            self.fern(x+7.21,.164,z+4.41*sin(2.4*j),.71+.14*cos(j),j+23)
            self.fern(x+6.73*cos(j*2.41),.164,z+4.75,.89,j*16)
        for i in range(27):
            u,v=x+rng.uniform(-6,6),z+rng.uniform(-4,4)
            self.lotus(u,v,i)
        for i in range(7):
            self.stone(x-5+rng.random()*2,.18,z-3+rng.random()*2,rng.uniform(.6,1.4),
                       rng.uniform(1,3),rng.choice([BRICK,STONE,DARK]),.32,n=17)
        for i in range(21):
            a=i*2.4
            self.stone(x+6.91*cos(a),.122,z+4.36*sin(a),.27+.103*sin(i),.32+.17*cos(i),0x65685a)
            self.tuft(x+6.85*cos(a),.16,z+4.44*sin(a),.33,.84+.39*cos(i),0x697032)

    def pagoda(self,x,z,levels):
        self.block(x,z,7,7)
        for i in range(levels):
            y=3.2*i
            r=3.3-i*.32
            self.round(x,y,z,r,2.65,WHITE,r-.2)
            for k in range(8):
                a=k*pi/4
                self.round(x+cos(a)*r,y,z+sin(a)*r,.14,2.7,VERMILION,.14)
            self.round(x,y+2.3,z,r+1.2,.28,GOLD,r+1.2)
            self.round(x,y+2.58,z,r+1.2,1.23,JADE,r-.8)
        self.round(x,3.2*levels,z,1,2.8,GOLD,.07)

    def moon_gate(self,z):
        # A circular passage through a whitewashed wall, open down to the paving.
        for s in (-1,1):
            self.box(10*s,0,z,14,5.9,.65,WHITE)
            # The opening narrows at the bottom of the circular reveal.
            self.block(9.375*s,z,15.25,.7)
            self.box(10*s,5.7,z,14.2,.42,1.085,TILE,2)
            for i in range(20):
                a,b=i*.26,(i+1)*.26
                def edge(y): return s*sqrt(max(.0,2.83**2-(y-2.24)**2))
                for face in (-.34,.34):
                    self.quad((s*3,a,z+face),(s*3,b,z+face),
                              (edge(b),b,z+face),(edge(a),a,z+face),WHITE)
                self.quad((edge(a),a,z-.35),(edge(b),b,z-.35),
                          (edge(b),b,z+.35),(edge(a),a,z+.35),BRICK)
            for j in range(3):
                x=s*(6+j*4)
                self.box(x,1.73,z,2.3,2,.79,DARK)
                for k in range(-2,3):self.box(x+k*.4,1.75,z,.08,1.94,.86,WHITE)
        self.box(0,5.2,z,6,.7,.65,WHITE)
        self.roof(0,6,z,8,2,1.3,TILE)

    def willow(self,x,z,rng):
        self.block(x,z,1.2,1.2)
        bark=0x382b27
        path=[(x,-.12,z),(x+.14,1.14,z-.32),(x-.11,2.5,z-.18),(x,3.21,z),(x+.59,4.32,z+.31)]
        for j in range(4):
            self.beam(path[j],path[j+1],.521-.082*j,bark,.469-.082*j,13)
        for i in range(8):
            a=i*2.4
            self.beam(path[1],(x+1.13*cos(a),-.21,z+1.19*sin(a)),.219,bark,.066,7)
        for j in range(8):
            a=j*pi/4+.28*cos(j*4.64)
            u,v=x+(1.49+.37*sin(3*j))*cos(a),z+(1.58+.28*cos(j))*sin(a)
            fork=(u,4.9+.39*sin(a*3),v)
            self.beam(path[3],fork,.217,bark,.104,8)
            for i in range(10):
                b=a+rng.uniform(-1,1)
                k,l=u+1.4*cos(b),v+1.4*sin(b)
                end=rng.uniform(.6,2.6)
                shade=rng.choice([0x475a31,0x788044,0x44522b])
                crown=(k,4.93+.52*cos(b*4+i)+.41*sin(j*2.4+i*1.29),l)
                for branch in range(5):
                    theta=b+branch*2.4
                    shoot=(k+.44*cos(theta),crown[1]+.46+.37*sin(branch+j),l+.49*sin(theta))
                    self.beam(crown,shoot,.024,bark,.005,3)
                    for f in range(5):
                        t=.234+.18*f
                        bud=tuple((1-t)*v0+t*v1 for v0,v1 in zip(crown,shoot))
                        self.leaf(bud,theta+.87*(-1)**f,.23+.091*cos(i+branch),.052,
                                  .13*sin(j+f),shade,False)
                self.beam(fork,crown,.057,bark,.016,5)
                for q in (-1,1):
                    def switch(t):
                        r=.43*sin(t*2.88)+.38*t*t+.091*sin(7*t+i)*t
                        return (k+q*t*.32+r*cos(b),crown[1]*(1-t)+(end+q*.27)*t,
                                l+r*sin(b)+.08*sin(t*5)*q)
                    for step in range(12):
                        t=step/12
                        p=switch(t)
                        self.beam(p,switch(t+1/12),.013,0x49432b,.009,3,LEAF)
                        for sign in (-1,1):
                            self.leaf(p,b+sign*(1.54+.62*sin(step+j)),.18+.081*sin(step+i),.032,
                                      -.253-.098*sin(step-j),shade,False)

    def cannon(self,x,z):
        self.block(x,z,2.7,4)
        self.box(x,.5,z,2,.6,3.4,WOOD)
        for s in (-1,1):
            self.box(x+s,0,z,.37,1.43,1.57,0x392c21)
        for j in range(12):
            a,b=j*pi/6,(j+1)*pi/6
            def end(t,f,r):return x+cos(t)*r,1.64+f*.13+sin(t)*r,z+f
            self.quad(end(a,-2,.66),end(b,-2,.66),end(b,2,.45),end(a,2,.45),DARK)
            self.quad(end(a,1.7,.52),end(b,1.7,.52),end(b,2.2,.52),end(a,2.2,.52),0x997248)
            self.quad(end(a,2.2,.52),end(b,2.2,.52),end(b,2.2,.32),end(a,2.2,.32),0x694f36)
            self.faces.append(((end(a,2.2,.32),end(b,2.2,.32),end(a,2.2,0)),0x121619,0))

    def stall(self,x,z,color):
        self.block(x,z,5,3)
        self.box(x,0,z,5,1.17,2.1,WOOD,3)
        self.box(x,1.15,z,5.06,.104,2.17,0x806047,3)
        for s in (-1,1):self.box(x+s*2.3,0,z,.18,3.8,.18,WOOD)
        for i in range(6):
            a=x-2.7+i*.9
            self.quad((a,3.8,z-1),(a+.9,3.8,z-1),(a+.9,3.2,z+2),(a,3.2,z+2),
                      color if i%2 else WHITE,textiles.CANVAS)
            for j,r in enumerate((.15,.18,.12)):
                u,v=a+.29+j*.17,z-.41+j*.45
                col=JADE if (i+j)%2 else 0x814528
                self.round(u,1.255,v,r*.68,r*1.3,col,r)
                self.round(u,1.255+r*1.3,v,r,r*.68,col,r*.52)
                self.round(u,1.255+r*1.98,v,r*.58,.037,WOOD,r*.61)

    def palisade(self,x,z,n,across=True):
        self.block(x,z,n if across else 1,1 if across else n)
        for i in range(n*2):
            v=i*.5-n*.5
            a,b=(x+v,z) if across else (x,z+v)
            self.round(a,0,b,.27,3.1,WOOD,.26,5)
            self.round(a,3.1,b,.26,.62,0xaf8757,0,5)
        for y in (.85,2.4):
            self.box(x,y,z,n if across else .74,.25,.74 if across else n,0x402f21)

    def boundary(self,x,y,z,w,d,*,reed=False,stone=False):
        """A visible edge inside the collision line of a closed work yard."""
        color,trim=(BRICK,STONE) if stone else (0x725036,0xb58e56) if reed else (WOOD,0x91613a)
        post=.21 if reed else .31
        h=.83 if reed else 1.22
        for along in (True,False):
            # Leave a reveal where each embedded post meets the edge of the
            # work-yard plinth. Only the visible rail moves, not the blocker.
            length,width=(w-.09,d-.09) if along else (d-.09,w-.09)
            n=max(2,round(length/3.3))
            for s in (-1,1):
                v=s*(width-post)*.5
                def beam(u,base,a,b,c,col):
                    if along:self.box(x+u,y+base,z+v,a,b,c,col,1 if stone else 3)
                    else:self.box(x+v,y+base,z+u,c,b,a,col,1 if stone else 3)
                for i in range(0 if along else 1,n+1 if along else n):
                    u=(i/n-.5)*(length-post)
                    beam(u,-.25,post,h+.25,post,color)
                    if stone:beam(u,h,post,.14,post,trim)
                for level in (.38,.78):
                    beam(0,h*level,length-post,.12 if reed else .16,post*.64,trim)

    def enclosure(self,x,z,w,d):
        self.block(x,z,w,d)
        self.boundary(x,0,z,w,d)

    def camp(self,x,z):
        self.block(x,z,7,6)
        self.round(x,0,z,3.6,3.09,0xb6a387,3.4,16,.85)
        self.round(x,3.09,z,3.7,1.8,0xc0ae91,.75,16,.85)
        self.round(x,3.09,z,3.74,.17,0x3b5864,3.51,16,.85)
        self.box(x,.08,z+2.936,1.53,2.92,.26,WOOD,3)
        self.box(x,2.92,z+2.941,1.79,.126,.294,DARK)
        for s in (-1,1):
            self.box(x+s*.735,.06,z+3.015,.108,2.92,.234,0x754635,3)
            self.beam((x+s*.066,1.27,z+3.107),(x+s*.066,1.49,z+3.107),.025,GOLD,n=6)
        self.flag(x+3,z+1,True)

def bridge_height(u):
    return max(0,min(5,(22-abs(u))*5/14))

def foundations(place,m):
    """Town-space footprints, including the parts provided by layered meshes."""
    from .crossings import city_spans
    from .city_wall import CityWall,X0,X1,Z0,Z1
    yield from m.blocks
    for span in city_spans(place):
        if isinstance(span,CityWall):
            _,_,outer_x,outer_z=span.edges
            for sign in (-1,1):
                a,b=sorted((X0*sign,outer_x*sign))
                c,d=sorted((Z0*sign,outer_z*sign))
                if span.gate(a,0):
                    yield a,-Z0,b,-5
                    yield a,5,b,Z0
                else:yield a,-Z0,b,Z0
                if span.gate(0,c):
                    half=6 if sign>0 else 5
                    yield -outer_x,c,-half,d
                    yield half,c,outer_x,d
                else:yield -outer_x,c,outer_x,d
            for stair in span.stairs:
                yield (*stair.point(0,-3),*stair.point(stair.run+4,3))
                yield from stair.rail_bases()
        else:
            for a,b,c,d in span.ground_boxes():
                yield a,b-6,c,d-6

def narrow_slots(bounds):
    """Long parallel slits that disappear after the two 0.5-unit margins."""
    for swap in (False,True):
        if swap:bounds=[(b,a,d,c) for a,b,c,d in bounds]
        for _,b,c,d in bounds:
            for e,f,_,h in bounds:
                gap=e-c
                if not .25<gap<1.5 or floor(4*e)-ceil(4*c)>4:continue
                lo,hi=max(b,f),min(d,h)
                if hi-lo<1.5:continue
                # Avoid adding a second closure inside an existing structure.
                if any(x<e and u>c and z<hi and v>lo for x,z,u,v in bounds):continue
                strip=((c+e)/2,(lo+hi)/2,gap,hi-lo)
                yield (strip[1],strip[0],strip[3],strip[2]) if swap else strip

def settlement(place,*,boats=True):
    from . import siege
    m=precinct_mesh(place)
    from . import waterways as ww
    if ww.cuts(place)[0]:
        ww.quay_walls(m,place)
        ww.moor(m,place,boats=boats)
    if ww.dry_underpass(place):
        for z in (-9,-3):
            for x in (-5,0,5):m.round(x,5,z,.185,3.85,WOOD,.149,8)
            m.box(0,8.73,z,12.83,.34,.38,WOOD,3)
        m.roof(0,9,-6,14,8.55,2.62,TILE,STONE,True)
    siege.scatter(m,place.name)
    from .defences import surround
    surround(m,place)
    # Capped masonry against the rear of a building, or stacked timbers
    # beside a stockade, make the remaining unwalkable slots explicit.
    wood=place.kind=='jin'
    for x,z,w,d in sorted(set(narrow_slots(list(foundations(place,m))))):
        m.box(x,0,z,w,1.26,d,WOOD if wood else BRICK,3 if wood else 1)
        m.box(x,1.26,z,w,.18,d,0xa07749 if wood else STONE)
        m.block(x,z,w,d)
    # Scattered burnt offerings collect around existing steps and posts.
    # Purely visual debris never changes the picking or navigation meshes.
    debris=Random('ash/'+place.name)
    for _ in range(42):
        a=debris.uniform(-27,27)
        b=debris.uniform(-18,23)
        if (place.x+2*(a//2),place.z+2*((b+1)//2)-1) in ww.basin_cells(place):continue
        for j in range(debris.randint(4,15)):
            x=a+debris.gauss(0,.97)
            z=b+debris.gauss(0,.52)
            if (place.x+2*(x//2),place.z+2*((z+1)//2)-1) in ww.basin_cells(place):continue
            angle=debris.random()*pi
            u,v=.14*cos(angle),.14*sin(angle)
            h=.013+debris.random()*.018
            m.quad((x-u,h,z-v),(x+v*.5,h+.023,z-u*.5),(x+u,h,z+v),
                   (x-v*.51,h+.009+.008*sin(2.4*j),z+u*.51),debris.choice((0x41332a,0x833a21,0x684828,0xab8d58)))
    return m

def precinct_mesh(place):
    m=Mesh()
    from . import liao, liao_art
    if place.name in liao.qianshan.TOWNS:
        from .qianshan_art import precinct
        return precinct(place)
    if place.name in liao.youtun.TOWNS:
        from .youtun_art import precinct
        return precinct(place)
    if place.name in liao.yizhou.TOWNS:
        from .yizhou_art import precinct
        return precinct(place)
    if place.name in liao.yalu.TOWNS:
        from .yalu_art import precinct
        return precinct(place)
    if place.name in liao.south.TOWNS:
        from .liaonan_art import precinct
        return precinct(place)
    if place.name in liao.north.TOWNS:
        from .liaobei_art import precinct
        return precinct(place)
    if place.name in liao.east.TOWNS:
        from .jianzhou_art import precinct
        return precinct(place)
    from .city_design import plan
    from .city_blocks import civilian, garrison
    style=place.kind
    if style not in ('capital','fort','jin'):
        return civilian(place,plan(place))
    rng=Random(place.name)
    capital=style=='capital'
    jin=style=='jin'
    if place.bridge:
        m.bridge(0,-6,capital,jin)
    if style=='fort' and place.name not in liao.ALL_TOWNS:
        return garrison(m,place,plan(place))
    if style in ('fort','jin'):
        for s in (-1,1):
            fence=m.palisade if jin else m.wall
            fence(20*s,-18,24)
            fence(32*s,0,36,False)
            # The old inner compound sits behind the southern gate.
            m.hall(11*s,-19,7,6,'fort',3.55 if jin else 3.85)
            m.flag(7*s,-17,jin)
            m.flag(6*s,5,jin)
            if jin:
                if place.name in liao.TOWNS:
                    if place.name=='牛庄':
                        liao_art.cabin(m,16*s,6,8,5)
                        m.block(16*s,6,9,6)
                        liao_art.horse(m,25*s,9,0x874a29,s)
                        m.block(25*s,9,4,1.35)
                    else:
                        m.camp(14*s,7)
                        if place.name=='广宁':
                            m.wall(25*s,8,9)
                            m.flag(25*s,8,True,3.91)
                        elif place.name=='辽阳':
                            # Fragments of the former capital stand outside
                            # the two occupied courts, opposite the flag tents.
                            m.hall(25*s,4,7,8,'fort')
                            m.wall(23*s,13,12)
                        else:m.camp(24*s,8)
                    liao_art.standard(m,s*8,14,0,liao_art.BLUE if s<0 else 0xc08021)
                    m.block(s*8,14,.5,.5)
                else:
                    m.camp(13*s,7)
                    m.camp(24*s,8)
                if not place.bridge:
                    for i in range(3):m.flag((8+i*4)*s,-5,True)
                    m.tree(26*s,0,-8,1.6,'pine',rng)
            else:
                if place.name in ('小凌河','大凌河'):
                    model=liao_art.outpost('筑城架' if place.name=='大凌河' else '车垒')
                    m.faces.extend(([(a+18*s,h,b+6) for a,h,b in pts],c,t) for pts,c,t in model.faces)
                    m.enclosure(18*s,6,14,10)
                else:m.hall(16*s,7,11,6)
                m.cannon(8*s,12)
                m.cannon(13*s,16 if place.name in ('小凌河','大凌河') else 14)
                if not place.bridge:
                    m.cannon(9*s,-6)
                    m.cannon(16*s,-6)
                    m.box(24*s,0,-6,6,6,6,BRICK,1)
                    m.block(24*s,-6,6,6)
                    m.roof(24*s,6.4,-6,8,8,2.6)
                m.box(24*s,0,5,4,2,4,WOOD,3)
                m.block(24*s,5,4,4)
                m.round(24*s,2,5,2.6,2.3,0xd8a14d)
        if place.name=='沈阳':
            m.round(0,0,-30,10,.86,STONE,10)
            m.round(0,.86,-30,7.1,6.1,VERMILION,7.1)
            for i in range(8):
                a=i*pi/4
                xx,zz=8.4*cos(a),-30+8.4*sin(a)
                m.round(xx,.86,zz,.58,.45,WHITE,.58)
                m.round(xx,1.31,zz,.34,4.74,VERMILION,.34)
                m.round(xx,5.78,zz,.59,.62,JADE,1.08)
                m.round(xx,6.25,zz,1.03,.23,GOLD,1.09)
            for i in (-1,1):
                m.box(i*2.2,1.1,-23.05,3.2,4.3,.48,WOOD)
                for j in range(5):m.box(i*(.9+j*.61),1.5,-22.8,.11,3.55,.13,GOLD)
                m.lamp(i*4.1,4.65,-22.8)
            m.round(0,6.38,-30,10.32,.42,JADE,10.8)
            m.round(0,6.8,-30,10.95,.27,GOLD,11)
            m.round(0,7.07,-30,11,2.14,0xb67b25,5.2)
            m.round(0,9.2,-30,5.32,1.5,VERMILION,5.32)
            m.round(0,10.64,-30,7.1,.4,JADE,7.48)
            m.round(0,11.04,-30,7.55,3.48,0xc48b32,.36)
            m.round(0,14,-30,.6,2.4,GOLD)
            m.block(0,-30,19,19)
        elif place.name in ('辽阳','广宁'):
            showcase=liao_art.outpost('八角台' if place.name=='辽阳' else '旧鼓楼')
            m.faces.extend(([(a*1.4,h*1.18,b*1.36-30) for a,h,b in pts],c,t) for pts,c,t in showcase.faces)
            m.block(0,-30,19,14)
        else:
            m.hall(0,-31,17,9,'hill' if jin else 'town',0,2)
    elif capital:
        for s in (-1,1):
            m.wall(23*s,-25,28)
            m.hall(20*s,-23,10,6,'capital',3.85)
            m.hall(19*s,9,13,8,'capital')
            m.hall(33*s,-6,10,7,'pavilion')
            m.flag(7*s,4)
            m.cord((s*7,5.8,12),(s*13,5.7,16),3)
            m.cord((s*7,6.54,4),(s*7,5.82,12),3)
            m.block(s*7,12,1.3,1.3)
            if s==1 and place.name=='京师':
                m.votive_tree(7,12)
                continue
            m.round(s*7,0,12,.64,.52,BRICK,.62)
            m.round(s*7,.52,12,.49,5.51,WOOD,.36)
            for h in (.64,1.,4.7,5.57,5.82):
                m.round(s*7,h,12,.54,.14,GOLD,.5)
            m.round(s*7,6,12,.85,.27,DARK,.8)
            m.round(s*7,6.25,12,.72,.83,BRICK,.18)
            m.round(s*7,7.08,12,.16,.27,GOLD,.052)
        m.hall(0,-25,19,10,'capital',0,2)
        if place.name=='南京':
            m.pagoda(-17,-6,6)
            from .city_art import bolt_rack
            bolt_rack(m,13,0,True)
            m.willow(-10,-1,rng)
            m.willow(-23,16,rng)
            m.stall(14,-6,VERMILION)
            m.stall(22,-6,JADE)
            m.pond(23,30,rng)
            m.willow(31,30,rng)
        else:
            for side in (-1,1):
                for i in range(3):
                    pole=side*(13+4*i)
                    m.flag(pole,16)
                    m.block(pole,16,.3,.3)
                m.water_vat(10*side,17)
    # Distinct streets beyond the ceremonial forecourt.
    for s in (-1,1):
        row=(-38,-27,-16,16,27,38) if s<0 else (-36,-19,19,36)
        for x in row:
            if rng.random()<.4: m.tree(x,0,s*39,rng.uniform(.9,1.45),'pine',rng)
            elif jin: m.camp(x,s*39)
            else: m.hall(x,s*39,rng.randint(6,9),6,'town')
    for s in (-1,1):
        if place.name!='京师' or s>0:m.tree(s*7,0,-14,1.14,'pine',rng)
        m.tree(s*33,0,28,1.3,'pine',rng)
    return m
