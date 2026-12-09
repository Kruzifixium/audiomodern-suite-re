"""Replay 42 scales, 12 roots, 9 inversions and held-out combined controls."""
from collections import Counter
import hashlib
import json
import os
from pathlib import Path
import sys
import unittest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'models'))
from chordjam_state_model import compose_voicing

AXIS=os.environ.get('CHORDJAM_HOST_V4_DIR')
COMBINED=os.environ.get('CHORDJAM_HOST_V5_DIR')

@unittest.skipUnless(AXIS and COMBINED,'external composed native matrix required')
class NativeComposedVoicing(unittest.TestCase):
    def test_scale_root_inversion_and_cross_product(self):
        for directory,count,digest in ((AXIS,80,'a615979c67dd92ce75462b88c78bf03404400030f806f68b016bcf8ec4715f0a'),(COMBINED,94,'a430b42ae0a50813ed2018133d5ae7b06469595f02359279410cb333d34eea91')):
            p=Path(directory)
            raw=(p/'matrix.json').read_bytes()
            self.assertEqual(hashlib.sha256(raw).hexdigest(),digest)
            rows=json.loads(raw)
            self.assertEqual(len(rows),count)
            for row in rows:
                self.assertEqual(row['exit'],0)
                self.assertEqual(hashlib.sha256((p/(row['name']+'.log')).read_bytes()).hexdigest(),row['sha256'])
                self.assertEqual(set(row['notes']),{str(n) for n in range(60,72)})
                fields=row['fields']
                for note,events in row['notes'].items():
                    with self.subTest(case=row['name'],note=note):
                        expected=compose_voicing(int(note),chord=fields.get('chord',0),
                            scale=fields.get('scale',0),root=fields.get('root',0),
                            invert=bool(fields.get('invertChord',0)),inversion=fields.get('chordInversion',4))
                        on=[(e[0]&15,e[1],e[2]) for e in events if e[0]&240==144 and e[2]>0]
                        off=[(e[0]&15,e[1]) for e in events if e[0]&240==128 or (e[0]&240==144 and e[2]==0)]
                        self.assertEqual(on,[(0,n,100) for n in expected])
                        # Duplicate quantized pitches can change release order.
                        self.assertEqual(Counter(off),Counter((0,n) for n in expected))

class ComposeUnit(unittest.TestCase):
    def test_validation(self):
        for args in ({'scale':42},{'root':12},{'chord':52},{'inversion':9},{'note':128}):
            with self.assertRaises(ValueError):
                compose_voicing(**{'note':60,**args})
