"""Base-campaign armor audit and appearance-only loadout for the Ming client."""
from pathlib import Path
from collections import Counter
import csv
import os
import subprocess
import sys

HERE = Path(__file__).resolve().parent
TABLE = HERE / 'armor.csv'
SLOTS = ('Head', 'Chest', 'Shoulders', 'Hands', 'Legs', 'Feet')
TYPES = ('Light', 'Heavy', 'Caster')


def audit():
    sys.path.insert(0, str(HERE.parents[1] / 'tools/resource_reader'))
    from gd_resources import ARZ, GAME_ROOT

    rows = []
    shapes = {slot: set() for slot in SLOTS}
    looks = {slot: set() for slot in SLOTS}
    counts = Counter()
    with ARZ.open(GAME_ROOT / 'database/database.arz') as db:
        for path, metadata in sorted(db.records.items()):
            if not path.startswith('records/items/') or path.split('/')[2] in ('crafting', 'enemygear'):
                continue
            if not metadata['class'].startswith('ArmorProtective_'):
                continue
            slot = metadata['class'].split('_')[1]
            d = db.record(path)['fields']
            kind = d.get('armorClassification', '')
            mesh = d.get('armorMaleMesh')
            if not mesh:
                counts[slot, 'no wearable mesh'] += 1
                continue
            # Four unclassified head records carry two hood and two caster meshes.
            visual = kind or ('Caster' if '_caster_' in path else 'Light')
            if not kind and slot != 'Head':
                raise ValueError(path)
            assert visual in TYPES[:3 if slot in SLOTS[:2] else 2]
            shapes[slot].add(mesh)
            looks[slot].add((mesh, d.get('baseTexture')))
            counts[slot, kind or 'unclassified'] += 1
            rows.append((path, slot, kind, visual))
    for slot in (*SLOTS, 'Waist'):
        print(slot, len(shapes.get(slot, ())), len(looks.get(slot, ())),
              {k: n for (s, k), n in counts.items() if s == slot})
    with TABLE.open('w', newline='', encoding='utf8') as out:
        writer = csv.writer(out, lineterminator='\n')
        writer.writerow(('record', 'slot', 'armorClassification', 'appearance'))
        writer.writerows(rows)


def foot_vertices():
    """Both boot styles have identical soles. Include the union for a fixed ground offset."""
    import struct
    with (HERE / 'armor.bin').open('rb') as src:
        magic, count, _ = struct.unpack('<4sII', src.read(12))
        if magic != b'GD14':
            raise ValueError('Ming armor format')
        parts = list(struct.iter_unpack('<III', src.read(14*12)))
        first = parts[12][2]
        src.seek(first*52, 1)
        data = src.read((count-first)*52)
    for v in struct.iter_unpack('<8f4B4f', data):
        if v[1] < .26:
            yield v[:3], v[8:12], v[12:]


def loadout(records):
    with TABLE.open(encoding='utf8') as src:
        by_path = {r['record']: r for r in csv.DictReader(src)}
    code = ['0'] * len(SLOTS)
    for path in records:
        item = by_path[path.replace('\\', '/').lower()]
        code[SLOTS.index(item['slot'])] = str(TYPES.index(item['appearance']))
    return ''.join(code)


if __name__ == '__main__':
    if sys.argv[1:] == ['--audit']:
        audit()
    else:
        subprocess.run([HERE.parent / 'GrimDynasty.exe'], cwd=HERE.parent, check=True,
                       env=dict(os.environ, MING_ARMOR=loadout(sys.argv[1:])))
