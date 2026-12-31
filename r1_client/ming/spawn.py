"""Bake the fixed starting plate. Only static world data belongs in this file."""
import hashlib
import json
from pathlib import Path
import shutil
import struct
from tempfile import NamedTemporaryFile, TemporaryDirectory
from zipfile import BadZipFile, ZipFile, ZIP_STORED

from .scene import Patch, MeshFootprint, milestones
from .vistas import Sight
from .stream_build import stage
from .world import PLACES

HERE = Path(__file__).resolve().parent
CACHE = HERE / 'cache' / 'capital.zip'
FILES = ('scene.tmp', 'r1_detour_cells.txt')


def fingerprint():
    # Content keys also invalidate after an older checkout or a timestamp-preserving copy.
    key = hashlib.sha256()
    sources = sorted(p for p in HERE.glob('*.py') if not p.name.startswith(('check_', 'test_')))
    for path in [*sources, HERE/'places.txt', HERE.parent/'r1_collider.py',
                 HERE.parent/'r1_detour_paths.py']:
        key.update(path.name.encode())
        key.update(path.read_bytes())
    return key.hexdigest()


def save(path, folder, patch, key):
    state = dict(centre=[patch.cx, patch.cz], water=list(patch.water), steep=list(patch.steep),
                 decks=list(patch.deck_samples.items()),trestles=list(patch.trestles),
                 heights=list(patch.heights.items()), blocked=list(patch.blocked.items()),
                 hulls=[s.hull for s in patch.solids],sights=patch.sights)
    path.parent.mkdir(exist_ok=True)
    # Racing clients may each produce a valid bake. Never expose a partial one.
    with NamedTemporaryFile(dir=path.parent, delete=False) as tmp:
        name = Path(tmp.name)
    try:
        with ZipFile(name, 'w', compression=ZIP_STORED) as archive:
            archive.writestr('version', key)
            archive.writestr('collision.json', json.dumps(state, separators=(',', ':')))
            for file in FILES:
                archive.write(folder/file, file)
        name.replace(path)
    finally:
        name.unlink(missing_ok=True)


def restore(path, folder, x, z, key):
    with ZipFile(path) as archive:
        for file, limit in zip(('version', 'collision.json', *FILES), (64, 4<<20, 72<<20, 16<<20)):
            info = archive.getinfo(file)
            if info.compress_type != ZIP_STORED or info.file_size > limit:
                raise ValueError('unexpected spawn payload')
        if archive.read('version').decode() != key:
            return None
        state = json.loads(archive.read('collision.json'))
        if state['centre'] != [x, z]:
            return None
        # Stream through ZipFile so CRC errors fall back before navigation starts.
        for file in FILES:
            with archive.open(file) as src, (folder/file).open('wb') as dst:
                shutil.copyfileobj(src, dst, 1<<20)
    with (folder/FILES[0]).open('rb') as f:
        nv, nt = struct.unpack('<II', f.read(8))
        if not (0 < nv <= 4_000_000 and 0 < nt <= 180_000 and
                8 + 16*nv + 36*nt == f.seek(0, 2)):
            raise ValueError('bad spawn geometry')
    # Recreate live crossing objects and route indexes, never deserialize Python objects.
    patch = Patch(x, z, survey=True)
    milestones()
    patch.heights = {tuple(p): h for p,h in state['heights']}
    patch.blocked = {tuple(p): mask for p,mask in state['blocked']}
    patch.deck_samples = {tuple(p): h for p,h in state["decks"]}
    patch.trestles = set(map(tuple, state["trestles"]))
    patch.water = set(map(tuple, state['water']))
    patch.steep = set(map(tuple, state['steep']))
    patch.sights = tuple(Sight(*s[:-1],tuple(s[-1])) for s in state['sights'])
    patch.solids = [MeshFootprint(list(map(tuple, hull))) for hull in state['hulls']]
    del patch.nav, patch.pick, patch.mesh
    return patch


def initial(folder, x, z, path=CACHE):
    folder = Path(folder)
    if (x, z) != PLACES['京师'].xy:
        return stage(folder, x, z)
    try:
        key = fingerprint()
    except OSError:
        return stage(folder, x, z)
    try:
        patch = restore(path, folder, x, z, key)
        if patch is not None:
            print('capital cache hit')
            return patch
    except (OSError, BadZipFile, KeyError, ValueError, TypeError, struct.error, EOFError):
        pass
    patch = stage(folder, x, z)
    try:
        save(path, folder, patch, key)
        print('capital cache rebuilt')
    except OSError as error:
        print('capital cache unavailable:', error)
    return patch


if __name__ == '__main__':
    with TemporaryDirectory() as directory:
        initial(directory, *PLACES['京师'].xy)
