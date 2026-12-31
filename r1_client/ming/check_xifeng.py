"""喜峰口至滦州双层通道、院落、浮桥与绕行实测。"""
from . import xifeng as route, xifeng_art as art
from .check_liao import check_roads,verify
from .check_jianzhou import both_ways
from .check_wild import single_goal
from .crossings import milestones
from .wilderness import PATHS,plan,world
from .regions import locate
from .scene import Patch,TIDE
from .models import MODEL_MATERIALS

def yards(marks):
    sites=[m for group in marks.values() for m in group if m.road in route.KEYS]
    assert art.KINDS<={m.kind for m in sites}
    assert set(route.COURTS)=={t.name for k in route.KEYS for t in plan(k).trails}
    for kind in art.KINDS:
        for face,color,mat in art.site(kind).faces:
            assert isinstance(color,int) and isinstance(mat,int) and mat in MODEL_MATERIALS,(kind,mat)
            assert all(abs(x)<=7 and abs(z)<=5.25 and -.5<=y<17 for x,y,z in face),kind
    for m in sites:
        if m.camp in route.COURTS:
            place=locate(m.x,m.z)
            assert place.name==m.camp and place.control=='明军',(m,place)
    print(len(sites),'markers,',len(art.KINDS),'new meshes,',len(route.COURTS),'yards passed',flush=True)

def bridge():
    r=PATHS[route.RIVER]
    a,b,v=route.PONTOON
    def pt(s,d=0):return world(r,(s,v+d))
    cx,cz=(round(x/2)*2 for x in pt((a+b)/2))
    for delta in (-24,0,24):
        patch=Patch(cx,cz+delta)
        for s in range(a,b+1):
            for lane in (-3,0,3):
                x,z=pt(s,lane)
                assert locate(x,z).name=='石梯子渡',(s,lane)
                surface=patch.surface(x,z)
                assert surface and abs(surface[0]-1.55)<.02,(s,lane,delta,surface)
        for shift in (-11,11):
            x,z=pt((a+b)/2,shift)
            assert patch.ground(x,z)<TIDE and not patch.surface(x,z),(x,z,delta)
    both_ways([pt(a-15),pt(a),pt(b),pt(b+15)])
    print('石梯子渡 both banks and three loading centres passed',flush=True)

def detours():
    for key,(s,v),(ds,dv) in [
            (route.PASS,(140,1),(0,47)),
            (route.PASS,(1168,120),(53,0)),
            (route.PASS,(1285,146),(46,0)),
            (route.RIVER,(183,-195),(0,43)),
            (route.RIVER,(396,-92),(42,0))]:
        def point(t):return world(PATHS[key],(s+t*ds,v+t*dv))
        centre=tuple(round(x/2)*2 for x in point(0))
        single_goal(centre,point(-1),point(0),point(1),key)

if __name__=='__main__':
    verify(route.KEYS,route.LINE,art.GATES)
    marks=milestones()
    count=check_roads(route,marks)
    assert count==sum(map(len,route.COURTS.values()))
    print(count,'yard buildings passed',flush=True)
    yards(marks)
    bridge()
    detours()
