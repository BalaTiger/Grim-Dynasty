"""Discovery, relief, occupation and actual click paths on the Niuzhuang road."""
from . import haizhou as n,haizhou_art as art
from .check_liao import check_roads,verify
from .check_wild import single_goal
from .crossings import milestones
from .regions import PATHS,locate
from .scene import Patch
from .wilderness import world,plan,features

def placements(marks):
    sites=[m for group in marks.values() for m in group if m.road==n.ROAD]
    assert art.KINDS<={m.kind for m in sites}
    for kind in art.KINDS:
        for face,_,_ in art.site(kind).faces:
            assert all(abs(x)<=7 and abs(z)<=5.25 and -.5<=y<17 for x,y,z in face),kind
    for trail in plan(n.ROAD).trails:
        assert any(m.camp==trail.name and m.kind==trail.model for m in sites),trail.name
    for m in sites:
        area=locate(m.x,m.z)
        assert area.control=='后金',m
        if m.camp in n.COURTS:assert area.name==m.camp,(area.name,m)
    print(len(sites),'markers,',len(art.KINDS),'mesh types,',len(n.COURTS),'yards passed')

def snap(pt):return tuple(round(t/2)*2 for t in pt)

def relief():
    def elevation(pt):
        x,z=world(PATHS[n.ROAD],pt)
        return Patch(*snap((x,z)),survey=True).ground(x,z)
    village,fields,fort=[elevation(pt) for pt in [(168,96),(248,165),(428,76)]]
    assert village+2<fields<fort-10,(village,fields,fort)
    low,high=elevation((168,0)),elevation((428,0))
    assert low+11<high and elevation((525,13))<high-9
    print('River, old fields, fort',*(round(h,2) for h in (village,fields,fort)),flush=True)

def detours():
    road=PATHS[n.ROAD]
    for centre,mid,step in [((111,198),(123,198),(0,36)),
                            ((216,-8),(216,8),(34,0)),
                            ((289,27),(289,15),(34,0)),
                            ((176,260),(192,260),(0,29))]:
        s,v=mid
        dx,dz=step
        assert features(*world(road,mid))[1]<1
        single_goal(snap(world(road,centre)),world(road,(s-dx,v-dz)),
                    world(road,mid),world(road,(s+dx,v+dz)),(n.ROAD,mid))

if __name__=='__main__':
    verify(n.KEYS,n.LINE,n.STYLES.values())
    marks=milestones()
    count=check_roads(n,marks)
    assert count==sum(map(len,n.COURTS.values()))
    print(count,'placements passed')
    placements(marks)
    relief()
    detours()
