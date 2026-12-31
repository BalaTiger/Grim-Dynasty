"""Record identical poses in the shipping renderer. Run from r1_client."""
import os, struct, subprocess, sys
from .motion import trace, folder, out
from .jingtong import X,Z


def record(label, case, suit=0, frames=150):
    env=dict(os.environ,MING_CAPTURE='1',MING_START='京师',MING_MOTION='1',
             MING_HIDE_TITLE='1',MING_ARMOR=('000000','111111','220000')[suit])
    poses=list(trace(suit==2, stationary=case=='flags'))
    if case=='flags':
        env.update(MING_DETAIL='0',MING_STREET='1')
        # Face the three standards in front of the eastern hall.
        for i in range(len(poses)):
            b=bytearray(poses[i])
            x,_,z=struct.unpack_from('<3f',b)
            for k in range(-1,56):
                for axis,shift in ((0,X+18-x),(2,Z+21.5-z)):
                    at=4*axis if k<0 else 28+k*64+12+16*axis
                    struct.pack_into('<f',b,at,struct.unpack_from('<f',b,at)[0]+shift)
            poses[i]=b
    else:
        env['MING_DETAIL']='0.48'
    poses=poses[:frames]
    movie=out/'motion.bgra'
    pose=out/'pose.bin'
    assert not movie.exists() and not pose.exists()
    pose.write_bytes(struct.pack('<I',len(poses))+b''.join(poses))
    dest=out/f'drape-{case}-{label}'
    try:
        subprocess.run([folder.parent/os.getenv('MING_CLIENT','GrimDynasty.exe')],env=env,
                       cwd=folder.parent,check=True,timeout=200)
        assert movie.stat().st_size==len(poses)*1360*816*4
        args=['ffmpeg','-v','error','-y','-f','rawvideo','-pixel_format','bgra',
              '-video_size','1360x816','-framerate','30','-i',movie]
        subprocess.run([*args,'-vf',f'select=eq(n\\,{min(frames-1,46)})','-frames:v','1',dest.with_suffix('.png')],check=True)
        subprocess.run([*args,'-c:v','libx264','-pix_fmt','yuv420p','-crf','16',
                        '-movflags','+faststart',dest.with_suffix('.mp4')],check=True)
        print(dest,flush=True)
    finally:
        movie.unlink(missing_ok=True)
        pose.unlink(missing_ok=True)


if __name__=='__main__':
    for n,case in enumerate(('flags','courier','guard','robe')):
        if len(sys.argv)<3 or sys.argv[2]==case:
            record(sys.argv[1],case,max(0,n-1),int(sys.argv[3]) if len(sys.argv)>3 else 150)
