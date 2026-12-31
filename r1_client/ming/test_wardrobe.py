"""Run with python -m unittest ming.test_wardrobe. Does not require Blender or Steam."""
import csv
import math
import struct
import unittest
from collections import Counter
from itertools import product

from .wardrobe import HERE, TABLE, SLOTS, TYPES, foot_vertices, loadout


class Wardrobe(unittest.TestCase):
    def test_catalog(self):
        with TABLE.open(encoding='utf8') as src:
            rows=list(csv.DictReader(src))
        self.assertEqual(len(rows),882)
        self.assertEqual(len(set(r['record'] for r in rows)),len(rows))
        grouped=Counter((r['slot'],r['appearance']) for r in rows)
        self.assertEqual([[grouped[s,k] for k in TYPES] for s in SLOTS],
                         [[81,69,67],[100,46,61],[142,77,0],[61,27,0],[56,22,0],[45,28,0]])
        for r in rows:
            if r['armorClassification']:
                self.assertEqual(r['armorClassification'],r['appearance'])
            else:
                self.assertEqual(r['slot'],'Head')
                self.assertIn('_caster_' if r['appearance']=='Caster' else '_hood_',r['record'])

    def test_mixed_loadout(self):
        with TABLE.open(encoding='utf8') as src:
            records={(r['slot'],r['appearance']):r['record'] for r in csv.DictReader(src)}
        seen=set()
        for keys in product(TYPES,TYPES,*([TYPES[:2]]*4)):
            paths=[records[pair] for pair in zip(SLOTS,keys)]
            code=loadout(reversed(paths))
            self.assertEqual(code,''.join(str(TYPES.index(k)) for k in keys))
            seen.add(code)
        self.assertEqual(len(seen),144)
        self.assertEqual(loadout([r'RECORDS\ITEMS\FACTION\FEET\F002A_FEET.DBR']),'000001')
        with self.assertRaises(KeyError):
            loadout(['missing.dbr'])

    def test_mesh(self):
        raw=(HERE/'armor.bin').read_bytes()
        tag,nv,ni=struct.unpack_from('<4sII',raw)
        self.assertEqual(tag,b'GD14')
        parts=list(struct.iter_unpack('<III',raw[12:180]))
        self.assertEqual(len(raw),180+52*nv+2*ni)
        vertices=raw[180:180+52*nv]
        indices=struct.unpack_from(f'<{ni}H',raw,180+52*nv)
        cursor=0
        for i,(start,count,base) in enumerate(parts):
            limit=parts[i+1][2] if i<13 else nv
            self.assertEqual(start,cursor)
            self.assertEqual(count%3,0)
            self.assertGreater(count,0)
            self.assertLess(max(indices[start:start+count]),limit-base)
            self.assertGreater(limit,base)
            cursor+=count
        self.assertEqual(cursor,ni)
        for v in struct.iter_unpack('<8f4B4f',vertices):
            self.assertTrue(all(map(math.isfinite,v)))
            self.assertAlmostEqual(math.hypot(*v[3:6]),1.,places=5)
            self.assertLess(max(v[8:12]),56)
            self.assertGreaterEqual(min(v[12:]),0.)
            self.assertAlmostEqual(sum(v[12:]),1.,places=5)
            self.assertGreaterEqual(v[6]%1,.31)
        soles=list(foot_vertices())
        self.assertTrue(soles)
        self.assertAlmostEqual(min(p[1] for p,_,_ in soles),-.009,places=5)
