import os,json,hashlib,unittest
from pathlib import Path
from common.vst3_state import decode_host_component,split_vc2
from common.free_effect_parameters import decode, update, FIELDS
ROOT=os.environ.get('FREE_EFFECT_AXIS_DIR')
@unittest.skipUnless(ROOT,'external native measurements required')
class NativeFreeEffects(unittest.TestCase):
 def test_differentials(self):
  for name,count,digest in [('Panflow',57,'1fdd11b17c97009040c947f8f97fd75c7290955bfb600c2a8bb887799d2d33c7'),('Filterstep_64',70,'111fd06ccd2f1a47941e0c2e4e95c92c45a79b329a0750c32961ad89d0502bd7')]:
   p=Path(ROOT)/name
   data=(p/'matrix.json').read_bytes()
   self.assertEqual(hashlib.sha256(data).hexdigest(),digest)
   rows=json.loads(data);self.assertEqual(len(rows),count)
   baseline=decode(name,decode_host_component((p/'baseline.chunk').read_text()))
   for j,r in enumerate(rows):
    with self.subTest(product=name,case=j):
     b,a=[decode_host_component((p/f'{j:03d}-{side}.chunk').read_text()) for side in ('before','after')]
     self.assertEqual(hashlib.sha256(b).hexdigest(),r['before_sha'])
     self.assertEqual(hashlib.sha256(a).hexdigest(),r['after_sha'])
     self.assertEqual(decode(name,b),baseline)
     expected=update(name,baseline,r['index'],r['input'])
     actual=decode(name,a)
     self.assertEqual(expected.keys(),actual.keys())
     for key in actual:self.assertAlmostEqual(expected[key],actual[key],places=5)
 def test_invalid(self):
  for n in FIELDS:
   with self.assertRaises(ValueError):decode(n,b'bad')
   for v in (-.1,1.1,float('nan')):
    with self.assertRaises(ValueError):update(n,{},0,v)
