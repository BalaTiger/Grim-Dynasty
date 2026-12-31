"""Exercise the shipping client at map extremes, with repeatable relative poses."""
import struct
import subprocess
import os
import sys
from statistics import mean
from .motion import trace,folder,out
from .world import PLACES
from .runtime import VIEWS,viewpoints
from .scene import Patch
from .check_depth import CACHE

CASES={
    # Rigid body and armour in close view. Keep the bone pose fixed and move
    # the entire actor through a short level stretch including the camera.
    'north':('开原',0,8,True),
    'south':('崖州',0,8,True),
    'central':('夷陵州',0,8,True),
    'east':('赫图阿拉',0,8,True),
    'west':('嘉峪关',0,8,True),
    'gate':('开原',0,56,False),
    'wall':('嘉峪关',43,57,False),
    'bridge':('苏州府',0,8,False),
    'ruins':('镇江堡',-20,22,False),
    'forest':('桦沟深林',0,0,False),
    'pass':('东海堡',0,0,False),
    'cliff':('剑门栈道',0,0,False),
    'gallery':('江南廊桥',0,0,False),
    'court':('京师',0,8,False),
    'flags':('赫图阿拉',10,4,False),
    'ridge':('古槐坡北崖',0,0,False),
    'scarp':('凌南仓门近景',52,48.2,False),
}
W,H=1360,816


def frames(place,u,v,close):
    x,z=PLACES[place].xy if place in PLACES else VIEWS[place]
    p=Patch(int(x//2)*2,int(z//2)*2)
    x+=u
    z+=v
    # Noninteractive camera only. Stay clear of colliders at the chosen start.
    if not p.surface(x,z):
        _,x,z=min((a*a+b*b,x+a,z+b) for a in range(-9,10) for b in range(-9,10) if p.surface(x+a,z+b))
    y=p.surface(x,z)[0]
    for i,frame in enumerate(trace(stationary=True)):
        if i==0:first=frame
        if i==(36 if close else 48):break
        src=first if close else frame
        data=bytearray(src)
        old=struct.unpack_from('<3f',src)
        target=(x+.028*i,y,z-.031*i) if close else (x+.068*i,y,z-.065*i)
        if place=='凌南仓门近景':
            a,_,b=target
            target=(a,p.surface(a,b)[0],b)
        for k in range(-1,0 if os.getenv('R1_MING_LOCAL_SKIN')=='1' else 56):
            for axis in range(3):
                at=axis*4 if k<0 else 28+k*64+12+axis*16
                struct.pack_into('<f',data,at,struct.unpack_from('<f',data,at)[0]+target[axis]-old[axis])
        yield bytes(data)


def record(label,case):
    place,u,v,close=CASES[case]
    samples=list(frames(place,u,v,close))
    movie,pose=out/'motion.bgra',out/'pose.bin'
    assert not movie.exists() and not pose.exists()
    env=dict(os.environ,MING_MOTION='1',MING_START=place,MING_CAPTURE='1',MING_HIDE_TITLE='1',
             MING_ARMOR='111111')
    if close:env['MING_DETAIL']='0.17'
    if os.getenv('R1_MING_LOCAL_SKIN')=='1':env['MING_MOTION_LOCAL']='1'
    pose.write_bytes(struct.pack('<I',len(samples))+b''.join(samples))
    dest=CACHE/('depth-'+case+'-'+label)
    try:
        subprocess.run([folder.parent/os.getenv('MING_CLIENT','GrimDynasty.exe')],cwd=folder.parent,env=env,check=True,timeout=160)
        assert movie.stat().st_size==len(samples)*W*H*4
        if close:
            deltas=[]
            previous=None
            # Rear of helmet, shoulder harness and upper back, including
            # fabric. Weather and actual cloth motion are not frozen.
            with movie.open('rb') as f:
                for _ in samples:
                    frame=f.read(W*H*4)
                    area=b''.join(frame[(j*W+622)*4+1:(j*W+738)*4+1:4] for j in range(142,370))
                    if previous:
                        deltas.append(mean(abs(a-b) for a,b in zip(area,previous)))
                    previous=area
            print(case,'mean %.3f, peak %.3f'%(mean(deltas),max(deltas)),flush=True)
        elif case=='scarp':
            # Centre a 12 px patch on the near contact between rock and soil.
            from math import sin,cos
            from .check_temple import ANGLE,FOCAL
            values=[]
            with movie.open('rb') as f:
                for packet in samples:
                    frame=f.read(W*H*4)
                    x,y,z=struct.unpack_from('<3f',packet)
                    dx,dy,dz=23590.37-x,2.28-y-1.05,-29310.92-z
                    scale=FOCAL/(30.-dy*sin(ANGLE)-dz*cos(ANGLE))
                    u=round(W*.5+scale*dx)
                    v=round(H*.5-scale*(dy*cos(ANGLE)-dz*sin(ANGLE)))
                    assert 6<=u<W-6 and 6<=v<H-6
                    area=b''.join(frame[(j*W+u-6)*4+1:(j*W+u+6)*4+1:4] for j in range(v-6,v+6))
                    values.append(mean(area))
            print(case,len(values),'min %.2f max %.2f peak step %.2f'%(
                    min(values),max(values),max(abs(a-b) for a,b in zip(values,values[1:]))),flush=True)
        else:print(case,place,len(samples),flush=True)
        args=['ffmpeg','-v','error','-y','-f','rawvideo','-pixel_format','bgra',
              '-video_size','1360x816','-framerate','30','-i',movie]
        subprocess.run([*args,'-c:v','libx264','-threads','3','-preset','veryfast','-crf','15',
                        '-pix_fmt','yuv420p',dest.with_suffix('.mp4')],check=True)
        subprocess.run([*args,'-frames:v','1',dest.with_suffix('.png')],check=True)
    finally:
        movie.unlink(missing_ok=True)
        pose.unlink(missing_ok=True)


if __name__=='__main__':
    os.environ.setdefault('R1_MING_LOCAL_SKIN','1')
    VIEWS.update(viewpoints())
    for case in sys.argv[2:] or CASES:record(sys.argv[1],case)
