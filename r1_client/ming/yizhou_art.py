"""Yizhou border market, forest and mobile camps. Y up, south facing."""
from math import cos,sin,pi
from .models import Mesh,BRICK,STONE,TILE,WOOD,GOLD,WHITE,DARK,VERMILION
from .liao_art import brace,standard,roof,horse,CREAM,BLUE,ROPE,CHAR,OAK,PINE,REED
from . import jianzhou_art as ja, liaobei_art as nb, yizhou as y, siege
from . import textiles

JADE=0x126652
WINE=0x8a2141
LAPIS=0x294c83
FELT=0xebdfbb
ASH=0xa28460
FURS=0x927053
IRON=0x343933
CLAY=0x9c653b
TENTS={'碧檐毡庐':(JADE,3.62),'绛边大帐':(WINE,4.05),'靛饰毡帐':(LAPIS,3.35)}
FORTS=set('红夷炮垛 锁口敌台 倾颓马面 木栅角楼 黄旗寨 石垒烽烟'.split())
FARMS={'山梨园','羊圈','乳食架'}
KINDS=FORTS|FARMS|set(TENTS)|set('火药棚 卸鞍棚 青砖密檐塔 钟楼 经幢 护林小祠 套马架 备用马群 汲水槽 骆驼队 毡货驮垛 勒勒车阵 尾纛 边市秤棚 布匹铺 弓作棚 箭靶架'.split())
TOWN_GATES={'义州':'义州卫南门'}
GATES=set(y.STYLES.values())|set(TOWN_GATES.values())
TIMBER={'半边山飞梁','松崖悬径','泥河市廊','牵马岭栈'}

def tuft(m,x,z,color,height):
    # Hair standard: collars, iron finial, and individual horsehair bundles.
    m.round(x,0,z,.129,height,PINE,.093)
    m.round(x,height,z,.18,.86,GOLD,.02)
    for i in range(2):
        h=height-.28-i*1.12
        m.round(x,h,z,.56,.23,color,.44,12)
        m.round(x,h+.21,z,.44,.13,GOLD,.31)
        for j in range(12):
            a=j*pi/6
            u,v=cos(a),sin(a)
            brace(m,(x+u*.42,h,z+v*.42),(x+.76*u,h-1.44+.37*(j%2),z+.76*v),
                  .19,CREAM if j%3 else color)

def ger(m,x,z,r,color):
    # Circular felt walls, patterned valance and roof poles converging
    # on the raised smoke ring. The door faces out of the camp.
    h=r*.72
    def pt(i,t,f=1):
        a=i*pi/12
        return (x+cos(a)*r*f,t,z+sin(a)*r*f)
    def band(a,b,y,v,c,mat=0):
        for i in range(24):
            m.quad(pt(i,y,a),pt(i+1,y,a),pt(i+1,v,b),pt(i,v,b),c,mat)
    band(1.02,.996,0,h,FELT,7)
    band(1.04,1.03,.06,.36,ASH)
    for v in (.49,h*.61):band(1.027,1.027,v,v+.078,ROPE)
    band(1.036,1.03,h-.48,h+.03,color)
    band(1.045,1.046,h-.55,h-.49,GOLD)
    for i in range(24):
        m.quad(pt(i,h-.26,1.047),pt(i+.48,h-.07,1.047),
               pt(i+.93,h-.26,1.047),pt(i+.48,h-.42,1.047),CREAM)
    top=h+r*.53
    band(1.08,.246,h,top,FELT,7)
    band(1.083,1,h,h+r*.057,color)
    band(.37,.235,top-r*.067,top+.08,color)
    for j in range(12):
        brace(m,pt(j*2,h+.03,1.079),pt(j*2,top+.05,.24),.068,ROPE)
    m.round(x,top,z,r*.259,.18,PINE,r*.249,16)
    m.round(x,top+.18,z,r*.2,.04,CHAR,r*.2,16)
    for j in range(4):brace(m,pt(j*3,top+.27,.23),pt(j*3+12,top+.27,.23),.074,OAK)
    m.box(x,.03,z+r,1.73,2.08,.42,PINE)
    m.box(x,.15,z+r+.23,1.38,1.82,.13,color,3)
    for s in (-1,1):
        m.box(x+s*.74,.14,z+r+.32,.086,1.91,.09,GOLD)
        for v in (.44,1.58):m.box(x+s*.5,v,z+r+.32,.5,.12,.08,ROPE)
    m.box(x,2.02,z+r+.17,2.21,.19,.66,OAK)
    m.box(x,.03,z+r+.59,1.94,.17,.75,WOOD)

def wagon(m,x,z):
    # High spoked wheels and long shafts, distinct from the boxy garrison cart.
    m.box(x,1.52,z,5.8,.34,2.93,OAK,3)
    for s in (-1,1):
        a=z+s*1.68
        def rim(i):return x+1.64*cos(i*pi/9),1.71+1.64*sin(i*pi/9),a
        for i in range(18):
            brace(m,rim(i),rim(i+1),.17,PINE)
            brace(m,(x,1.71,a),rim(i),.08,CLAY)
        m.box(x,1.51,a,.41,.38,.53,IRON)
        brace(m,(x+2,1.64,z+s*1.18),(x+6.52,.79,z+s*.77),.21,OAK)
    for j in range(3):
        m.box(x,1.87+j*.5,z,5.31-j*.48,.5,2.52-j*.22,ASH if j%2 else CREAM,7)
    for u in (-1.6,1.6):m.box(x+u,1.85,z,.13,1.57,2.57,WINE)

def camel(m,x,z,c):
    for t in (-1,1):
        for s in (-1,1):
            u,v=x+t*1.1,z+s*.39
            brace(m,(u,.11,v),(u+.23*t,.96,v),.19,c)
            brace(m,(u+.23*t,.96,v),(u,2.03,v),.29,c)
            m.box(u,.04,v,.39,.19,.27,CHAR)
    m.round(x,1.4,z,1.27,.77,c,1.69,10,.428)
    m.round(x,2.17,z,1.69,.54,c,1.23,10,.43)
    for s in (-1,1):
        m.round(x+.76*s,2.47,z,.63,1.01,c,.28,8,.83)
        m.box(x,1.73,z+s*.68,1.16,1.14,.74,ASH,7)
        m.box(x,1.7,z+s*.71,.16,1.19,.78,JADE)
    brace(m,(x+1.21,2.25,z),(x+1.99,2.07,z),.69,c)
    brace(m,(x+1.96,2,z),(x+2.46,3.94,z),.58,c)
    brace(m,(x+2.38,3.83,z),(x+3.22,3.69,z),.49,c)
    brace(m,(x+3.13,3.65,z+.22),(x+.26,2.74,z+.41),.058,ROPE)
    for t in (-1,1):
        m.round(x+2.61,3.98,z+.18*t,.075,.22,CHAR,.023,5)
        m.round(x+2.74,3.84,z+.254*t,.063,.083,CHAR,.061)
    brace(m,(x-1.53,2.26,z),(x-1.78,.72,z),.154,PINE)

def hearth(m,x,z):
    for j in range(9):
        a=j*2*pi/9
        m.round(x+.84*cos(a),0,z+.84*sin(a),.32,.29,STONE,.22,5)
        if j%3==0:
            brace(m,(x+cos(a),0,z+sin(a)),(x,2.52,z),.12,PINE)
    m.round(x,.07,z,.57,.19,CHAR,.63)
    for t in (-1,1):brace(m,(x-.4,.3,z+.21*t),(x+.4,.33,z-.21*t),.14,0xb74924)
    m.round(x,.67,z,.35,.44,IRON,.61,10)
    m.round(x,1.11,z,.63,.09,CHAR,.63,10)
    for t in (-1,1):brace(m,(x+.57*t,1.14,z),(x,1.68,z),.063,IRON)
    m.round(x,1.65,z,.05,.79,IRON)

def sheep(m,x,z,c,side,grazing):
    for i in (-.38,.38):
        for j in (-.2,.2):m.box(x+i,0,z+j,.145,.64,.14,PINE)
    m.round(x,.38,z,.64,.4,c,.84,7,.62)
    m.round(x,.78,z,.84,.49,c,.56,7,.62)
    y=.18 if grazing else .87
    u=x+side*(.92 if grazing else .72)
    brace(m,(x+.45*side,.94,z),(u,y+.31,z),.37,c)
    m.round(u,y,z,.24,.57,0x4a3728,.33,6)
    m.box(u,y+.48,z,.19,.127,.92,PINE)
    m.box(x-.76*side,.67,z,.2,.38,.22,c)

def tether(m):
    for x in (-5.2,5.2):
        m.round(x,0,-1.7,.19,3.3,OAK,.14)
        m.box(x,2.93,-1.7,.57,.21,.53,JADE)
        brace(m,(x,.19,-3.67),(x,1.98,-1.7),.17,PINE)
        brace(m,(x,2.41,-1.7),(0,1.91,-1.7),.11,ROPE)
    horse(m,-2.71,.53,0x7b4835)
    horse(m,2.82,1.53,0xc4a27a,-1)
    for s in (-1,1):brace(m,(s*1.05,2.29,1+s*.5),(s*2.2,2.15,-1.7),.063,ROPE)
    for i in range(2):
        x=-5.32+i
        brace(m,(x+1.34,.02,2.55),(x,4.32,1.74),.09,OAK)
        def hoop(t):return x+.57*cos(t*pi/8),4.86+.68*sin(t*pi/8),1.74
        for j in range(16):brace(m,hoop(j),hoop(j+1),.064,ROPE)

def pine(m,x,h,z,size,seed):
    # Flattened, layered crowns on exposed sandstone. The longer
    # branches extend from alternate sides of a crooked trunk.
    def at(u,y,v):return x+size*u,h+size*y,z+size*v
    m.round(x,h-1.1,z,.46*size,4.47*size+1.1,0x69402c,.32*size,7)
    brace(m,at(0,4.12,0),at(.74,6.74,.19),.61*size,CLAY)
    brace(m,at(.74,6.28,.19),at(.15,9.14,.52),.43*size,PINE)
    for i in range(7):
        a=seed+2.51*i
        y=4.36+i*.72
        r=(3.22-i*.31)
        u,v=r*cos(a),r*sin(a)
        brace(m,at(.46,y-.71,.2),at(u,y+.67,v),.257*size,0x65412d)
        for j in (-2,-1,0,1,2):
            m.bough(at(u,y+.67,v),a+.91*j,size*(1.49-i*.055+.24*cos(j+a)),
                    (0x234638,0x31563c,0x46623e)[(i+j)%3])
    for j in range(7):
        m.bough(at(.15,9.14,.52),seed+2.4*j,size*(1.21+.19*sin(j)),0x48683a)
    m.block(x,z,1.02*size,1.02*size)

def pear(m,x,z):
    m.round(x,0,z,.28,2.16,0x674934,.18)
    for j in range(4):
        a=j*pi*.5+.54
        u,v=x+1.04*cos(a),z+1.04*sin(a)
        brace(m,(x,1.29,z),(u,2.76,v),.19,OAK)
        # Overlapping crowns must not have a common flat underside or cap.
        m.round(u,2.42+(.03,-.08,.12,-.16)[j],v,1.46,1.78,0x777e36 if j%2 else 0x58692f,.83,7)
        for i in range(6):
            m.round(u+1.34*cos(i),2.65+.84*(i%2),v+1.34*sin(i),.18,.45,0xf6c154,.09,5)
    m.round(x,3.66,z,1.29,1.14,0x85913c,.63,7)

def watch(m,masonry):
    if masonry:
        for i in range(6):
            m.box(0,i*1.05,0,10.4-i*.59,1.06,8.61-i*.38,BRICK if i%2 else 0x655c53,1)
        for t in (-1,1):
            for i in range(-2,3):
                m.box(i*1.52,6.48,t*3.53,1,1.1,.68,BRICK,1)
        m.box(0,1.78,3.91,1.14,1.02,.47,CHAR)
        m.box(0,2.8,3.91,1.66,.28,.48,STONE)
    else:
        for s in (-1,1):
            for t in (-1,1):
                m.round(s*3.22,-.41,t*2.7,.39,6.92,PINE,.29)
                brace(m,(s*3.22,.17,t*2.7),(-s*3.22,5.88,t*2.7),.35,OAK)
                brace(m,(s*3.22,.17,t*2.7),(s*3.22,5.88,-t*2.7),.35,OAK)
            nb.stakes(m,0,s*3.4,16,1.11,6.62)
    m.box(0,6.18,0,8.06,.47,7.51,STONE if masonry else PINE)
    for x in (-2.5,2.5):
        for z in (-2.15,2.15):m.round(x,6.65,z,.25,3.06,WOOD,.24)
    if masonry:m.roof(0,9.78,0,9.83,8.64,2.27,TILE)
    else:roof(m,0,0,9.71,8.53,7.68,1.74,REED)
    standard(m,5.17,2.09,0,VERMILION if masonry else BLUE)

def site(kind):
    m=Mesh()
    if kind in TENTS:
        color,r=TENTS[kind]
        ger(m,-.84,-.32,r,color)
        hearth(m,-5.56,2.87)
        tuft(m,4.64,1.56,color,6.94 if kind=='绛边大帐' else 5.78)
        if kind=='绛边大帐':
            m.box(-.83,.03,4.54,2.4,.057,1.25,WINE,7)
            for x in (-1.67,.03):m.box(x,.09,4.54,.15,.03,1.25,GOLD)
        elif kind=='靛饰毡帐':nb.rack(m,3.66,-2.87)
        else:
            for i in range(3):m.round(3.48+i*1.16,0,-2,.53,1.32,ASH,.51,8)
    elif kind=='勒勒车阵':
        wagon(m,-1.26,-2.69)
        wagon(m,-2.76,1.96)
    elif kind=='套马架':tether(m)
    elif kind=='备用马群':
        for i,c in enumerate((0xa55e32,0xb9a68c,0x55362b,0x935633)):
            horse(m,(-3 if i%2 else 2.5),(-2.35 if i<2 else 1.37),c,-1 if i%2 else 1)
        ja.fence(m,0,3.8,12)
    elif kind=='骆驼队':
        for i,c in enumerate((0xb5844e,0x885632,0xd6a567)):
            camel(m,-2.8+i*2.45,-2.91+2.76*i,c)
    elif kind=='尾纛':
        for i in range(4):m.round(0,i*.46,0,3.52-i*.67,.52,0x72644c,3.2-i*.67,8)
        tuft(m,0,0,WINE,10.03)
        for t in (-1,1):tuft(m,t*3.92,1.31,WINE,4.56)
    elif kind=='羊圈':
        for z in (-3.65,3.65):ja.fence(m,0,z,12)
        for t in (-1,1):
            for h in (.42,1.02):m.box(t*6,h,0,.2,.16,7.4,OAK)
        flock=[(-4.6,-1.1,1),(-2.5,-2.2,1),(.3,-1.75,-1),(2.6,-.72,1),(4.43,-2.35,-1),
               (-4.3,1.36,-1),(-2.1,.44,-1),(-.7,2.1,1),(2.26,1.3,-1),(4.44,.62,1)]
        for i,(x,z,side) in enumerate(flock):
            sheep(m,x,z,FELT if i%4 else FURS,side,i in (1,3,5,8))
    elif kind=='乳食架':
        for z in (-2.6,.21):
            m.box(0,.78,z,10.7,.25,2.32,OAK,3)
            for t in (-1,1):m.box(t*4.2,0,z,.41,.83,1.88,PINE)
            for i in range(9):
                m.round(-4.43+i*1.08,1.04,z,.44,.34,CREAM,.41,10)
                m.round(-4.43+i*1.08,1.39,z,.44,.31,0xf9dfa1,.41,10)
        for i in range(4):
            m.round(-2.37+1.61*i,0,3.26,.67,1.67,ASH,.58)
            m.round(-2.37+1.61*i,1.63,3.26,.59,.48,FELT,.19)
    elif kind=='毡货驮垛':
        for i in (-1,0,1):
            for j in range(4):
                m.box(i*3.71,.61*j,0,3.61,.6,5.5,(CREAM,ASH,FURS,FELT)[(i+j)%4],7)
            for t in (-1,1):m.box(i*3.71+t*.97,0,0,.17,2.51,5.61,PINE)
    elif kind=='汲水槽':
        ja.well(m,-3.78,-.78)
        m.box(2,.19,1.07,7.5,.89,2.47,PINE,3)
        m.box(2,1.09,1.07,7,.05,1.88,0x568880)
        for t in (-1,1):m.box(2,1.08,1.07+t*1.12,7.46,.23,.26,OAK)
        horse(m,2.78,-1.81,0x754020,-1)
    elif kind=='边市秤棚':
        ja.shed(m,-1.29,-1.43,9.13,5.51,REED)
        m.box(-1.8,.04,1.61,7.71,1.37,1.82,WOOD,3)
        for i in range(5):m.round(-4.77+i*1.39,1.41,1.61,.64,.66,FURS,.53,7)
        m.round(4.3,0,1.3,.17,5.81,PINE,.14)
        m.box(4.3,4.7,1.3,4.6,.19,.21,PINE)
        for t in (-1,1):
            for j in (-1,1):
                brace(m,(4.3+1.68*t,4.66,1.3),(4.3+1.68*t,2.16,1.3+j*.84),.061,ROPE)
            m.round(4.3+1.68*t,1.61,1.3,.53,.55,IRON,.95,10)
    elif kind=='布匹铺':
        ja.shed(m,0,-1.58,11,5.32,JADE,canvas=True)
        m.box(0,0,2,10.82,1.33,2.46,OAK,3)
        for i,c in enumerate((WINE,GOLD,LAPIS,FELT,JADE,CLAY)):
            x=-4.46+i*1.79
            m.box(x,1.33,1.8,1.65,.12,3,c,7)
            textiles.hanging(m,x-.825,1.42,3.3,1.65,1.04,c,textiles.RIBBON)
            m.round(x,1.41,1.08,.61,1.22,c,.61,10)
    elif kind=='卸鞍棚':
        ja.shed(m,0,-1.26,10.52,5.46)
        for x in (-3.84,-1.38,1.08,3.54):
            m.box(x,.42,.85,1.45,.79,2.61,PINE,3)
            m.box(x,.95,.85,1.65,.37,2.76,ASH,7)
            m.box(x,1.32,.86,1.07,.31,1.72,0x53301e)
            for t in (-1,1):m.box(x,1.43,.86+t*.81,1.03,.57,.22,OAK)
        horse(m,-2.83,3.69,0x875135)
    elif kind in ('红夷炮垛','倾颓马面'):
        if kind=='红夷炮垛':
            for x in (-2.73,2.73):m.cannon(x,-.42)
            for i in (-2,-1,0,1,2):
                m.box(i*2.68,.01,3.28,2.72,.84,2.02,BRICK,1)
                if i%2==0:m.box(i*2.68,.85,3.28,2.06,1.39,1.79,STONE,1)
            standard(m,-5.22,-2.97,0,VERMILION)
        else:
            nb.damaged(m,0,-1.36,[4,4,3.3,2.71,.35,1.14,2.28,3.32,3.91])
            brace(m,(-1,.27,3.17),(4.12,3.72,.44),.43,CHAR)
            for i in range(8):m.box(-5+i*.81,.01,2.66+cos(i),.97,.45+.41*sin(i),1,BRICK,1)
    elif kind in ('锁口敌台','木栅角楼'):watch(m,kind=='锁口敌台')
    elif kind=='石垒烽烟':
        for i in range(8):
            m.round(0,i*.82,0,5.08-.29*i,.83,BRICK if i%2 else 0x665f52,4.87-.29*i,9)
        for i in range(10):
            u,v=cos(i*pi/5),sin(i*pi/5)
            brace(m,(u*2.27,6.58,v*2.27),(u*.37,9.55,v*.37),.4,CHAR)
        m.round(0,6.44,0,1.82,1.34,0xa83014,.72,7)
        m.round(0,7.78,0,1.13,2.16,0xffaf43,.14,6)
    elif kind=='火药棚':
        ja.shed(m,0,-1.01,11.25,6.88,0x754733)
        for i in range(6):
            for z in (-1.66,.41):
                x=-4.32+1.71*i
                m.round(x,0,z,.74,1.86,FURS,.73,10)
                for v in (.26,1.53):m.round(x,v,z,.773,.18,IRON,.77,10)
        for x in (-4,-2,0,2,4):m.round(x,0,3.33,.86,.72,CHAR,.54)
    elif kind=='黄旗寨':
        nb.tent(m,-.45,-.75)
        nb.stakes(m,0,-3.76,24,2.84)
        standard(m,-4.69,2.32,0,0xd49615)
        nb.rack(m,3.76,3.21)
    elif kind=='山梨园':
        for x in (-3.68,3.68):
            for z in (-2.22,2.22):pear(m,x,z)
        m.box(0,.05,.13,1.39,.84,2.79,ROPE,3)
    elif kind=='青砖密檐塔':
        for i in range(3):m.round(0,.71*i,0,5-i*.41,.73,STONE,4.77-i*.41,8)
        m.round(0,2.13,0,3.38,5.43,0x76766e,3.26,8)
        for i in range(8):
            x,z=cos((i+.5)*pi/4)*3.08,sin((i+.5)*pi/4)*3.08
            m.round(x,2.96,z,.63,2.82,CHAR,.55,8)
            m.round(x,5.78,z,.71,.88,STONE,.07,7)
        for i in range(9):
            h,r=7.56+i*1.17,4.98-.31*i
            m.round(0,h,0,r,.58,TILE,r-.91,8)
            m.round(0,h+.58,0,r-.89,.59,BRICK,r-.92,8)
        for i in range(6):m.round(0,18.08+i*.38,0,1.41-i*.19,.38,GOLD if i%2 else IRON,.42,8)
        m.round(0,20.31,0,.32,1.12,GOLD,.06)
    elif kind=='经幢':
        for x,z,k in [(-3,1,1),(2,-1,.77)]:
            for a,r,h,c,t in [(0,2.37,.79,BRICK,2.37),(.79,1.93,.93,STONE,1.48),
                               (1.72,.97,4.17,WHITE,.92),(5.89,1.66,.82,STONE,.77),
                               (6.71,.94,.74,BRICK,.46),(7.45,.45,1.29,STONE,.08)]:
                m.round(x,a*k,z,r*k,h*k,c,t*k,8)
    elif kind=='钟楼':
        m.box(0,0,0,9.1,.71,7.39,BRICK,1)
        for t in (-1,1):
            for s in (-1,1):m.round(t*3.44,.71,s*2.56,.33,5.7,VERMILION,.27)
            m.box(0,5.6,t*2.56,8,.64,.36,WOOD,3)
        m.box(0,5.63,0,.63,.46,6.29,PINE)
        m.round(0,2.31,0,1.93,2.78,0x745b35,1.25,12)
        m.round(0,2.18,0,2.04,.32,GOLD,2,12)
        m.round(0,5.09,0,.45,.63,IRON,.27,8)
        m.roof(0,6.53,0,11,9.31,2.81,TILE)
        m.roof(0,8.29,0,7.21,6,2.74,TILE)
    elif kind=='护林小祠':
        m.hall(0,-.68,8.4,5.4,'fort')
        for x in (-3,3):
            m.round(x,.04,3,.43,2.22,STONE,.37)
            m.lamp(x,2.26,3)
    elif kind=='弓作棚':
        ja.shed(m,0,-1.61,10.87,5.97,BLUE)
        for i in range(7):
            x=-4.5+1.46*i
            def pt(j):return x+sin(j*pi/10)*.68,.16+j*.27,.36
            for j in range(10):brace(m,pt(j),pt(j+1),.086,0xd3984a)
            brace(m,pt(0),pt(10),.038,WHITE)
        nb.rack(m,2.78,3.02)
    elif kind=='箭靶架':
        for x in (-4.03,0,4.03):
            for s in (-1,1):brace(m,(x,.05,s*1.87),(x,3.76,0),.21,PINE)
            for i,c in enumerate((OAK,CREAM,WINE,FELT,IRON)):
                r,z=1.61-.32*i,.33+i*.02
                m.faces.append(([(x+r*cos(j*pi/10),2.54+r*sin(j*pi/10),z) for j in range(20)],c,0))
    else:raise ValueError(kind)
    return m

def inset(m,kind,x,z,child=None):
    child=child or site(kind)
    for pts,c,t in child.faces:
        m.faces.append(([(x+a,h,z+b) for a,h,b in pts],c,t))
    m.enclosure(x,z,13.7,10.36)

def gate(m,style,h):
    # A clear span over the lower lane. Trim, signboards and awnings
    # stay outside the deck or above head height.
    market=style=='泥河市廊'
    if market:
        inset(m,'边市秤棚',-17,13)
        inset(m,'布匹铺',17,-13)
        inset(m,'勒勒车阵',-17,-13)
        inset(m,'汲水槽',17,13)
    for s in (-1,1):
        x=s*10
        if style in TIMBER:
            for t in (-1,1):
                for j in range(3):
                    a,b=(7+4*j)*s,(11+4*j)*s
                    brace(m,(a,.22,t*2.7),(b,h-.86-j*1.12,t*2.7),.28,PINE)
                    if not market:brace(m,(b,.22,t*2.7),(a,h-1-j*.78,t*2.7),.24,OAK)
            if market:
                roof(m,x*.71,0,h+4.14,14.14,8.61,1.65,JADE if s<0 else WINE)
                for i in range(6):
                    m.box(s*(i*2.23+1.27),h+3.37,4.23,1.78,.78,.12,CREAM if i%2 else GOLD)
            elif style=='牵马岭栈':
                for j in range(2):
                    u=s*(4.4+j*6.31)
                    m.box(u,h+3.83,0,.4,.52,8.19,OAK)
                    for t in (-1,1):
                        m.round(u,h,t*3.21,.24,4.26,PINE,.2,7)
                        m.lamp(u,h+2.53,t*3.52)
                if s<0:roof(m,0,0,h+4.35,25,8,1.75,0x685343)
            elif style=='松崖悬径':
                for t in (-1,1):
                    m.round(x,h,t*3.2,.22,3.76,PINE,.19)
                m.box(x,h+3.66,0,.32,.47,7.52,OAK)
                m.roof(x,h+4.04,0,4.77,8.92,1.64,TILE)
                m.lamp(x,h+2.47,3.62)
            else:
                for t in (-1,1):
                    m.round(x,h,t*3.11,.16,2.8,OAK,.14)
                    brace(m,(x,h+2.73,t*3.11),(0,h+1.62,t*3.11),.15,ROPE)
                m.box(x,h-.74,0,.59,.61,8.67,PINE)
            continue
        if style=='义州卫南门' and s<0:
            for j in range(5):
                m.box(-7-1.43*j,h,3.18,1.48,2.87-.56*j,.93,BRICK,1)
            brace(m,(-7,h+3.25,3.39),(-13,h+.32,3.21),.31,CHAR)
            continue
        ming=style=='流水堡门'
        for t in (-1,1):
            if style=='盘岭边门':nb.stakes(m,x,t*3.21,13,3.04,h)
            else:
                m.box(x,h,t*3.21,6.44,1.26,.64,BRICK,1)
                for j in (-2.56,0,2.56):
                    m.round(x+j,h+1.23,3.15*t,.24,2.77,VERMILION if ming else PINE,.22)
            m.box(x,h+3.69,t*3.21,6.77,.37,.62,WOOD,3)
            m.lamp(x-1.33,h+2.43,t*3.63)
        if style=='盘岭边门':
            roof(m,x,0,h+4.02,7.73,8.43,2.26,REED)
            standard(m,x,3.63,h,BLUE if s==1 else 0xd19312)
        else:
            m.roof(x,h+4.12,0,8.75,8.81,2.97,TILE)
            if ming:standard(m,6.62*s,3.42,h,VERMILION)
            else:m.box(x,h+2.71,3.29,1.51,1.11,.29,PINE)
    if style=='流水堡门':
        m.box(0,h+4.43,0,13.6,.54,.44,VERMILION)
        for i in range(-2,3):m.lamp(i*2.72,h+3.42,.05)

def precinct(place):
    m=Mesh()
    # A low, wide temple court behind the old curtain, open along
    # the south-north street. Shops face the court, wagons wait outside.
    for s in (-1,1):
        m.wall(s*34,-1,40,False)
        nb.damaged(m,s*18,-20,[3.9,3.9,2.61,.55,1.8,2.59,4,4,4])
        m.block(s*18,-20,13.56,4.43)
    m.box(0,-.16,-34,25.3,1.11,12.3,BRICK,1)
    m.block(0,-34,25.3,12.3)
    m.box(0,.94,-35,22,5.94,8.2,0x954729,3)
    for j in range(-4,5):
        x=j*2.36
        m.box(x,1,-30.78,2.23,4.34,.41,PINE,3)
        for k in range(5):
            m.box(x+(k-2)*.36,2.51,-30.53,.071,2.31,.096,ROPE)
        m.round(x+1.17,.9,-29,.24,5.87,VERMILION,.22)
        m.box(x+1.17,6.41,-29,1.91,.65,2.1,WOOD)
    m.roof(0,7.26,-34,27.9,14.7,5.32,TILE,STONE)
    for i in range(4):m.box(0,.23*i,-25.67-.64*i,8.7,.25,.69,STONE,1)
    m.block(0,-26.63,8.68,2.63)
    for kind,x,z in [('钟楼',-23,-35),('经幢',22,-35),('边市秤棚',-21,7),
                     ('布匹铺',20,7),('勒勒车阵',-31,36),('卸鞍棚',31,36)]:
        inset(m,kind,x,z,siege.wreck(place.name,kind,x,z))
    return m

def pasture(m,x,h,z,rng,wet):
    for j in range(15):
        u,v=x+rng.uniform(-3.4,3.4),z+rng.uniform(-3,3)
        y=h-.29
        length=rng.uniform(1.39,2.76) if wet else rng.uniform(.59,1.28)
        m.round(u,y,v,.13 if wet else .21,length,0x7e863a if wet else 0xb99b48,.04,4)
        if j%3:brace(m,(u,y+length-.18,v),(u+.39,y+length+.25,v),.11,0xddc37e)
