"""Follow both lit paper windows in screen space through the same D3D11 dolly."""
from math import cos, radians, sin, tan
import os
import struct
import subprocess
import sys
from statistics import mean
from .motion import out, folder, trace
from .jingtong import X,Z

W,H=1360,816
ANGLE=radians(30+(40-30)*20/30)
FOCAL=H*.5/tan(radians(24))
N=120


def walk():
    # Approach from the south-west, as in the reported view.
    from .scene import Patch
    p=Patch(X+166,Z-90)
    for i,frame in enumerate(trace()):
        if i==N:break
        x,z=X+152.6+i*.176,Z-81.8-i*.093
        y=p.surface(x,z)[0]
        data=bytearray(frame)
        old=struct.unpack_from('<3f',data)
        for k in range(-1,56):
            for axis,target in enumerate((x,y,z)):
                at=axis*4 if k<0 else 28+k*64+12+axis*16
                struct.pack_into('<f',data,at,struct.unpack_from('<f',data,at)[0]+target-old[axis])
        yield bytes(data)


def window(frame,side):
    a,y,b=struct.unpack_from('<3f',frame)
    dz=Z-102+3.3465-b
    def project(u,v):
        dx=X+174+side*4.452+u-a
        dy=22.08+.45+.98+.91+v-y-1.05
        depth=30.-dy*sin(ANGLE)-dz*cos(ANGLE)
        return (round(W*.5+FOCAL*dx/depth),round(H*.5-FOCAL*(dy*cos(ANGLE)-dz*sin(ANGLE))/depth))
    # Inner halves of each window, clear of the hanging lanterns and sill.
    x0,y0=project(-side*.88-.41,.53)
    x1,y1=project(-side*.88+.41,-.53)
    return x0,y0,x1,y1


def measure(frames,movie):
    stats=[[],[]]
    with movie.open('rb') as file:
        for pose in frames:
            pixels=file.read(W*H*4)
            assert len(pixels)==W*H*4
            for i,side in enumerate((-1,1)):
                x0,y0,x1,y1=window(pose,side)
                assert 0<x0<x1<W and 0<y0<y1<H
                red=b''.join(pixels[(j*W+x0)*4+2:(j*W+x1)*4:4] for j in range(y0,y1))
                stats[i].append(sum(red)/len(red))
    for side,values in zip(('left','right'),stats):
        jumps=sorted(abs(a-b) for a,b in zip(values,values[1:]))
        print(side,'mean %.2f, range %.2f..%.2f, mean step %.2f, p95 %.2f, max %.2f'%(
              mean(values),min(values),max(values),mean(jumps),jumps[int(len(jumps)*.95)],max(jumps)))
    return stats


def record(label=None):
    pose=out/'pose.bin'
    movie=out/'motion.bgra'
    assert not pose.exists() and not movie.exists()
    frames=list(walk())
    pose.write_bytes(struct.pack('<I',len(frames))+b''.join(frames))
    try:
        env=dict(os.environ,MING_CAPTURE='1',MING_START='古槐寺',MING_MOTION='1',MING_HIDE_TITLE='1')
        subprocess.run([folder.parent/'GrimDynasty.exe'],env=env,cwd=folder.parent,check=True,timeout=180)
        stats=measure(frames,movie)
        if label:
            subprocess.run(['ffmpeg','-v','error','-y','-f','rawvideo','-pixel_format','bgra',
                            '-video_size',f'{W}x{H}','-framerate','30','-i',movie,
                            '-c:v','libx264','-pix_fmt','yuv420p','-crf','14',
                            '-movflags','+faststart',out/f'temple-{label}.mp4'],check=True)
        return stats
    finally:
        movie.unlink(missing_ok=True)
        pose.unlink(missing_ok=True)


if __name__=='__main__':
    # Allow a few levels of change as thin lattice bars cross pixel centres.
    # Both windows must stay illuminated, so a black frame cannot pass.
    for values in record(sys.argv[1] if len(sys.argv)>1 else None):
        assert len(values)==N and min(values)>68, 'paper window went dark'
        assert max(abs(a-b) for a,b in zip(values,values[1:]))<13, 'window brightness jump'
