"""Build the revisited site list and screen the orbit captures for large pulses."""
import json
import sys
import subprocess
from pathlib import Path
from .check_camera import EXTREME,OTHER,CONTACTS
from .check_depth import CACHE,conflicts

PREVIEW=Path(__file__).resolve().parent/'preview'


def samples():
    def rows(key):
        return [json.loads(line) for line in (CACHE/key).read_text(encoding='utf8').splitlines()]
    original=rows('depth-world.jsonl')
    scanned=rows('depth-revisit.jsonl')
    previous=json.loads((CACHE/'depth-recheck.json').read_text(encoding='utf8'))
    final=json.loads((CACHE/'depth-followup.json').read_text(encoding='utf8'))
    def key(r):return r['x'],r['z']
    selection={key(r) for r in previous}
    updates={key(r):r for r in final}
    assert set(updates)=={key(r) for r in scanned if conflicts(r) or r['parallel_close']}
    coords=''.join(f"{r['x']} {r['z']}\n" for r in original)
    math=subprocess.check_output([CACHE/'check_camera_math.exe'],input=coords,text=True).splitlines()
    result=[]
    for r,a,line in zip(original,scanned,math,strict=True):
        x,z,steps,error,ray=line.split()
        assert key(r)==key(a)==(int(x),int(z)) and a['triangles']
        last=updates.get(key(a),a)
        result.append(dict(x=r['x'],z=r['z'],sites=r['names'],previously_checked=key(r) in selection,
            original_coplanar_samples=conflicts(r).total(),revisit_coplanar_samples=conflicts(a).total(),
            revisit_near_samples=a['parallel_close'],followup=key(a) in updates,
            latest_coplanar_samples=conflicts(last).total(),latest_near_samples=last['parallel_close'],
            camera_combinations=int(steps),max_focus_error_px=float(error),max_pick_error_units=float(ray)))
    print(len(result),sum(not r['previously_checked'] for r in result),
          sum(r['latest_coplanar_samples'] for r in result),sum(r['latest_near_samples'] for r in result))
    (PREVIEW/'camera-sites.json').write_text('[\n'+',\n'.join(
        json.dumps(r,ensure_ascii=False,separators=(',',':')) for r in result)+'\n]\n',encoding='utf8')


def pulses(clip):
    # 8x6 area-filtered luma tiles. Compare a one-frame spike against both
    # neighbours, ignoring cuts between camera tests. Occlusion can also
    # produce spikes, so these are review markers, not depth-failure counts.
    data=subprocess.check_output(['ffmpeg','-v','error','-threads','2','-i',clip,
            '-vf','scale=8:6:flags=area,format=gray','-pix_fmt','gray','-f','rawvideo','-'])
    assert len(data)==137*48
    tiles=[data[i:i+48] for i in range(0,len(data),48)]
    def peak(a,b,c):return max(0,b-max(a,c),min(a,c)-b)
    def measure(lo,hi):
        signal=[sum(t)/48 for t in tiles]
        global_peak=max(peak(*signal[i-1:i+2]) for i in range(lo+1,hi-1))
        local_peak=max((peak(*v),i,k) for i in range(lo+1,hi-1)
                       for k,v in enumerate(zip(*tiles[i-1:i+2])))
        return [round(global_peak,3),*local_peak]
    return {name:measure(lo,hi) for name,lo,hi in (
        ('move',0,16),('orbit',16,80),('zoom',80,121),('micro',121,137))}


def movie(place):
    for label in sys.argv[1:] or ('lens','release','after'):
        path=CACHE/('orbit-'+label+'-'+place+'.mp4')
        if path.exists():return path
    raise FileNotFoundError(place)


if __name__=='__main__':
    samples()
    results=[]
    for place in EXTREME+OTHER+list(CONTACTS):
        clip=movie(place)
        row=json.loads(clip.with_suffix('.json').read_text(encoding='utf8'))
        row['pulses']=pulses(clip)
        row['version']=clip.name.split('-')[1]
        results.append(row)
    for key in ('move','orbit','zoom','micro'):
        print(key,sorted([(r['pulses'][key][0],r['place']) for r in results],reverse=True)[:3],
              sorted([(r['pulses'][key][1:],r['place']) for r in results],reverse=True)[:3])
    (PREVIEW/'camera-motion.json').write_text(json.dumps(results,ensure_ascii=False,indent=2),encoding='utf8')
