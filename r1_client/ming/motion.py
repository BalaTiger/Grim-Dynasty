"""Reproducible run, turn, stop. The client renders each pose and solves cloth at 120 Hz."""
import math
import os
import runpy
import struct
import argparse
import subprocess
from .capture import folder, out
from . import jingtong as jt


def smooth(f):
    t=max(0,min(1,f))
    return t*t*(3-2*t)


def trace(reverse=False,opposite=False,stationary=False):
    driver=runpy.run_path(str(folder.parent/'drive-d3d.py'))['Driver']
    d=driver.__new__(driver)
    d._frames_cache={}
    d.world=True
    d.run_frames,d.idle_frames=24,100
    x,z=jt.X-2.4,jt.Z+13.4
    for frame in range(150):
        turn=math.pi*smooth((frame-69)/15) if reverse else 1.48*smooth((frame-69)/31)
        heading=math.pi-.04+(0 if stationary else turn if opposite else -turn)
        blend=0 if stationary else smooth((frame-15)/7)*smooth((113-frame)/7)
        distance=.183*blend
        x+=math.sin(heading)*distance
        z+=math.cos(heading)*distance
        d.heading=heading
        d.pos=x,0,z
        def pose(moving):
            d.moving=moving
            d.frame_float=lambda: (frame-15)%24 if moving else frame%100
            return struct.unpack('<896f',d._bake_placement_bytes())
        idle=pose(False)
        stride=pose(True)
        bones=[a+(b-a)*blend for a,b in zip(idle,stride)]
        yield struct.pack('<4f3i896f',*d.pos,d.heading,int(not blend),frame,int(bool(blend)),*bones)


def record(reverse=False,gameplay=False):
    data=list(trace(reverse))
    pose=out/'pose.bin'
    movie=out/'motion.bgra'
    path=out/'late_ming'/('关宁驿卒-游玩.mp4' if gameplay else
                          '披风急转.mp4' if reverse else '披风与衣摆.mp4')
    path.parent.mkdir(exist_ok=True)
    pose.write_bytes(struct.pack('<I',len(data))+b''.join(data))
    try:
        env=dict(os.environ,MING_CAPTURE='1',MING_START='京师',MING_ARMOR='220000' if reverse else '000000',
                 MING_DETAIL='0.28',MING_MOTION='1')
        if gameplay:
            del env['MING_DETAIL']  # Preserve the default gameplay zoom, pitch and yaw.
        subprocess.run([folder.parent/'GrimDynasty.exe'],env=env,cwd=folder.parent,check=True,timeout=160)
        assert movie.stat().st_size==len(data)*1360*816*4
        lines=(out/'capture.log').read_bytes().splitlines()
        samples=[tuple(map(float,row.split()[1:])) for row in lines if row.startswith(b'Cloth ')]
        assert len(samples)==len(data)
        pin,hem,cape=zip(*samples)
        assert max(pin)==0 and max(hem)-min(hem)>.002 and max(cape)-min(cape)>.01
        print('Peak displacement (metres) at anchor, hem and cape',
              [round(.70*max(values),4) for values in (pin,hem,cape)])
        subprocess.run(['ffmpeg','-v','error','-y','-f','rawvideo','-pixel_format','bgra',
                        '-video_size','1360x816','-framerate','30','-i',movie,'-c:v','libx264',
                        '-pix_fmt','yuv420p','-crf','16','-movflags','+faststart',path],check=True)
        print(path)
    finally:
        movie.unlink(missing_ok=True)
        pose.unlink(missing_ok=True)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    view=parser.add_mutually_exclusive_group()
    view.add_argument('--reverse',action='store_true',help='Replay the 180-degree turn with the long robe.')
    view.add_argument('--gameplay',action='store_true',help='Replay the courier at the normal gameplay distance.')
    args=parser.parse_args()
    record(args.reverse,args.gameplay)
