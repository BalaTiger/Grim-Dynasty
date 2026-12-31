"""Wall-clock cadence on the Jingtong pass, or a separate D3D upload probe."""
import argparse
from collections import defaultdict
from importlib.util import spec_from_file_location, module_from_spec
from math import dist
import os
import struct
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter as clock, sleep

from . import jingtong as jt, stream_build
from .runtime import World
from .scene import Patch, publish
from r1_detour_paths import DetourPaths


class RoadTest(World):
    baseline=False

    def attach(self,driver,folder):
        self.folder=folder
        if not self.baseline:
            self.terrain.submit(stream_build.warm)
        x,z=jt.world(jt.LOW)[0]
        self.adopt(driver,self.build(x,z))
        driver.pos=x,self.patch.surface(x,z)[0],z
        self.display(driver)


class LegacyRoadTest(RoadTest):
    """Original threaded build and synchronous adoption, using today's geometry."""
    baseline=True

    def build(self,x,z,*,streamed=False):
        patch=Patch(x,z)
        nav=DetourPaths(triangles=patch.nav,session_dir=self.folder,
                        exe_path=str(Path(__file__).resolve().parents[1]/'ming_nav.exe'))
        nav.require_running()
        return patch,nav

    def adopt(self,driver,pair):
        if hasattr(driver,'detour'):
            driver.detour.close()
        self.patch,driver.detour=pair
        driver.solids=self.patch.solids
        driver.surface=self.patch.surface
        header=struct.pack('<II',len(self.patch.mesh)//16,len(self.patch.pick)//36)
        publish(self.folder,'scene',header+self.patch.mesh+self.patch.pick)


def report(name,values):
    a=sorted(t*1000 for t in values)
    print('%-17s n=%4d median=%5.2f p95=%5.2f p99=%5.2f max=%5.2f ms >25ms=%d' %
          (name,len(a),*(a[round((len(a)-1)*q)] for q in (.50,.95,.99,1)),sum(t>25 for t in a)))


def run(baseline=False):
    spec=spec_from_file_location("driver",Path(__file__).resolve().parents[1]/'drive-d3d.py')
    driver=module_from_spec(spec)
    spec.loader.exec_module(driver)
    os.environ['R1_STREAM_SCENE']='1'
    timing=defaultdict(list)
    with TemporaryDirectory() as folder:
        w=LegacyRoadTest() if baseline else RoadTest()
        d=driver.Driver(session_id=os.getpid(),work_dir=folder,world=w)
        try:
            phase='turn'
            points=iter(jt.world(jt.LOW)[1:])
            start=last=pose=deadline=clock()
            while True:
                now=clock()
                dt=now-last
                last=now
                d.poll_input()
                if now-start<2:
                    d.target_heading=(now-start)*4
                elif not d.route:
                    if phase!='turn':
                        assert dist(goal,d.pos[::2])<.35,(goal,d.pos)
                    goal=next(points,None)
                    if goal is None:
                        break
                    assert d.set_goal(*goal,False),(goal,d.pos)
                    phase='walk'
                old=w.patch
                position=d.pos
                s=clock()
                w.stream(d)
                t=clock()
                if old is not w.patch:
                    stage='swapping'
                    surface=d.surface(*position[::2],position[1])
                    assert surface and abs(surface[0]-position[1])<.05,(position,surface)
                elif w.pending:
                    stage='building'
                else:
                    stage=phase
                d.tick(min(dt,.1))
                assert dist(position,d.pos)<1.1
                stamp=clock()
                timing[stage+' cadence'].append(stamp-pose)
                timing[stage+' stream'].append(t-s)
                if phase=='walk':timing['all moving'].append(stamp-pose)
                pose=stamp
                assert stamp-start<50
                if baseline:
                    sleep(1/60)
                else:
                    deadline=driver.next_pose(deadline)
            assert len(timing['swapping stream'])>=5
            for name,values in timing.items():report(name,values)
        finally:
            w.close()
            d.detour.close()
            d._shm.close()


def uploads(exe):
    with TemporaryDirectory() as folder:
        for i,(x,z) in enumerate([(jt.X,jt.Z),(jt.X+136,jt.Z+48),(16344,-27366),(17564,-25505)]):
            patch=Patch(x,z)
            patch.stage(folder).replace(Path(folder)/f'patch{i}.bin')
        subprocess.run([str(Path(exe).resolve())],cwd=folder,check=True)


if __name__=='__main__':
    cli=argparse.ArgumentParser(description=__doc__)
    mode=cli.add_mutually_exclusive_group()
    mode.add_argument('--baseline',action='store_true',help='measure old thread and fixed sleep')
    mode.add_argument('--uploads',metavar='EXE',help='run the compiled check_upload.c probe')
    args=cli.parse_args()
    if args.uploads:uploads(args.uploads)
    else:run(args.baseline)
