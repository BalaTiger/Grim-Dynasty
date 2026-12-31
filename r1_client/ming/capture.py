"""Run the D3D11 client in hidden single-frame mode. Save the unmodified RGB buffer."""
import os, sys, subprocess, struct
from pathlib import Path
from PIL import Image
from .world import PLACES
from .runtime import VIEWS, viewpoints
VIEWS.update(viewpoints())
folder=Path(__file__).resolve().parent
out=folder/'preview'
out.mkdir(exist_ok=True)


def capture(place, **settings):
    env=dict(os.environ,MING_CAPTURE='1',MING_START=place)
    for key,value in settings.items():
        if value is None:
            env.pop(key,None)
        else:
            env[key]=str(value)
    assert place in PLACES or place in VIEWS
    raw=out/'capture.bin'
    start=raw.stat().st_mtime_ns if raw.exists() else None
    subprocess.run([str(folder.parent/'GrimDynasty.exe')],cwd=folder.parent,
        env=env,timeout=70,check=True,stdout=sys.stdout,stderr=sys.stderr)
    assert raw.stat().st_mtime_ns != start
    data=raw.read_bytes()
    image=Image.frombytes('RGB',struct.unpack_from('<II',data),data[8:])
    raw.unlink()
    return image


if __name__=='__main__':
    for place in sys.argv[1:] or ['京师','苏州府','宁远','沈阳']:
        capture(place).save(out/(place+'.png'))
        print(place,flush=True)
