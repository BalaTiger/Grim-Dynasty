"""Replay a moving actor, orbit, zoom and subpixel motion on gameplay terrain."""
import json
import math
import os
import struct
import subprocess
import sys
from statistics import mean
from .motion import trace,out,folder
from .check_depth import CACHE,Patch,PLACES,VIEWS,viewpoints

EXTREME='开原 旧市南棚 清河北牧场 屯东铁作 三万卫旧屯 清河浅渡 河曲盐道 边墙缺口 @铁岭关口 松山旧驿 清河壁门近景 驿北旱沟 山背鹰窝 龙首山栈 柳湾废舟 龙首山道 柴河西滩 崖州 @万州驿路 万州'.split()
OTHER='古槐寺 京师 嘉峪关 赫图阿拉 夷陵州 江南廊桥 剑门栈道 苏州府'.split()
CONTACTS={'@松南浅滩':(23036,-29272),'@鹰嘴岩坡':(16556,-27028),
          '@崖底岩坡':(29269,-32286),'@上石西州岩坡':(-11045,23712)}
W,H=1360,816


def track():
    # Short walk, one orbit in Q/E-sized increments, full zoom range,
    # then test tiny camera changes at the near end of the zoom.
    for i in range(16):yield 0.,30.
    for i in range(64):yield i*.1,30.
    for i in range(41):yield 0.,30.-20.*math.sin(math.pi*i/20.)
    for i in range(16):yield .61+(i%2)*.00001,10.25+(i%2)*.0002


def setup(place):
    if place in VIEWS:x,z=VIEWS[place]
    else:
        x,z=PLACES[place].xy
        z+=8
    p=Patch(int(x//2)*2,int(z//2)*2-(0 if place in VIEWS else 8))
    if not p.surface(x,z):
        _,x,z=min((i*i+j*j,x+i,z+j) for i in range(-18,19) for j in range(-18,19)
                  if p.surface(x+i,z+j))
    for step in (.08,-.08):
        points=[(x+step*(i-15),z) for i in range(16)]
        if all(p.surface(u,v) for u,v in points):break
    else:points=[(x,z)]*16
    data=[(u,p.surface(u,v)[0],v) for u,v in points]
    return data


def metrics(log,movie):
    states=[[float(x) for x in line.split()[2:]] for line in log.splitlines() if line.startswith('camera ')]
    assert len(states)==len(list(track())),len(states)
    err=[]
    for yaw,d,pitch,ex,ey,ez in states:
        theta=math.radians(pitch)
        along=ex*math.sin(yaw)+ez*math.cos(yaw)
        lateral=ex*math.cos(yaw)-ez*math.sin(yaw)
        vertical=ey*math.cos(theta)-along*math.sin(theta)
        err.append(math.hypot(lateral,vertical)*H*.5/math.tan(math.radians(24))/d)
    diffs=[]
    with movie.open('rb') as f:
        f.seek((len(states)-16)*W*H*4)
        prev=None
        for i in range(16):
            pixels=f.read(W*H*4)
            area=b''.join(pixels[(y*W+200)*4+1:(y*W+1160)*4+1:16] for y in range(120,696,4))
            if prev:
                diffs.append(mean(abs(a-b) for a,b in zip(area,prev)))
            prev=area
    return dict(frames=len(states),max_orbit_error_px=max(err[16:80]),max_zoom_error_px=max(err[80:121]),
                micro_mean=mean(diffs),micro_peak=max(diffs),pitch_range=[min(row[2] for row in states),max(row[2] for row in states)])


def record(place,label):
    movie,pose,keys=out/'motion.bgra',out/'pose.bin',out/'camera.bin'
    assert not any(p.exists() for p in (movie,pose,keys))
    points=setup(place)
    camera=list(track())
    frames=[]
    base=next(trace(stationary=True))
    for i,frame in zip(range(len(camera)),trace()):
        data=bytearray(frame if i<15 else base)
        struct.pack_into('<3f',data,0,*points[min(15,i)])
        frames.append(data)
    assert len(frames)==len(camera)
    dest=CACHE/('orbit-'+label+'-'+place)
    env=dict(os.environ,MING_START=place,MING_CAPTURE='1',MING_MOTION='1',MING_MOTION_LOCAL='1',
             MING_HIDE_TITLE='1',MING_CAMERA_TRACK='1',MING_ARMOR='111111')
    if place.startswith('@'):env['MING_CAMERA_SITE']='%d,%d'%VIEWS[place]
    try:
        pose.write_bytes(struct.pack('<I',len(frames))+b''.join(frames))
        keys.write_bytes(b''.join(struct.pack('<2f',*item) for item in camera))
        subprocess.run([folder.parent/os.getenv('MING_CLIENT','GrimDynasty.exe')],cwd=folder.parent,env=env,check=True,timeout=210)
        assert movie.stat().st_size==len(camera)*W*H*4
        log=(out/'capture.log').read_text(encoding='utf8',errors='replace')
        result=metrics(log,movie)
        result.update(place=place,position=points[-1],travel=math.dist(points[0],points[-1]))
        dest.with_suffix('.json').write_text(json.dumps(result,ensure_ascii=False),encoding='utf8')
        print(place,json.dumps(result,ensure_ascii=False),flush=True)
        subprocess.run(['ffmpeg','-v','error','-y','-f','rawvideo','-pixel_format','bgra',
            '-video_size','1360x816','-framerate','30','-i',movie,'-c:v','libx264','-threads','3',
            '-preset','veryfast','-crf','16','-pix_fmt','yuv420p',dest.with_suffix('.mp4')],check=True)
    finally:
        for f in (movie,pose,keys):f.unlink(missing_ok=True)


if __name__=='__main__':
    os.environ['R1_MING_LOCAL_SKIN']='1'
    VIEWS.update(viewpoints())
    VIEWS.update({'@铁岭关口':(29588,-33076),'@万州驿路':(-4082,33644)})
    VIEWS.update(CONTACTS)
    for name in sys.argv[2:] or EXTREME+OTHER+list(CONTACTS):record(name,sys.argv[1])
