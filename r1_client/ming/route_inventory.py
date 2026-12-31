"""List authored and regional land routes using the same data as the game."""
import csv
from collections import Counter
from pathlib import Path
from . import jingtong as jt
from .regions import PATHS
from .world import PLACES, island
from .wilderness import PLANS,plan

def export(out):
    out.mkdir(exist_ok=True)
    counts=Counter()
    with (out/'全国陆路清单.csv').open('w',encoding='utf-8-sig',newline='') as fp:
        rows=csv.writer(fp)
        rows.writerow(['起点地区','起点','终点地区','终点','道路类型','关卡设计','直线距离（世界单位）','主路分区数','支路数','折返支路数','主路分区（从起点起）'])
        for k,r in PATHS.items():
            style='手工' if k==jt.KEY or k in PLANS else '分区生成'
            counts[style,r.mode]+=1
            if k==jt.KEY:
                # The Beijing valley has its own overlapping name layers.
                branches=dead='独立统计'
            else:
                paths=plan(k).trails
                branches,dead=len(paths),sum(p.dead for p in paths)
            rows.writerow([PLACES[r.a].region,r.a,PLACES[r.b].region,r.b,r.mode,style,
                           round(r.length,1),len(r.zones),branches,dead,'、'.join(x[0] for x in r.zones)])
    print(counts)
    print('无陆路接点',sorted(set(PLACES)-{n for k in PATHS for n in k}))
    print('岛内陆路', [k for k in PATHS if island(PLACES[k[0]].xy)!=0])

if __name__=='__main__':export(Path(__file__).parent/'preview')
