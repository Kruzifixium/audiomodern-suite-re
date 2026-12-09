"""Replay DC gain measurements from the original Gatelab 2.0.5."""
import hashlib
import json
import math
import os
from pathlib import Path
import struct
import unittest

from products.gatelab.models.gate_envelope import GateEnvelope

ROOT=os.environ.get('GATELAB_STEP_DIR')
HASHES=(
'e0b3b962e937231a790fcf92ad823c34e9e1ce108dd076c99e1ff3ea2977162f',
'af7eb7885a647c07fae16763c8daa9ab395ed7f2c7c75038a91fdc3ccc41a8e3',
'd0ea49744a65ca55e1476a3a407451144dedd03843a3b30c53ab66d72bd75afe',
'cb33b31770990781f4db578657d84ed1a6d2210def27f9b952a4b3d011f7d3af',
'a1a4292c150b8a02d436b4b96e6727030c0af8999392d578da8297a05a4b57b9',
'200176cad8ef7a8b330de49d578c2452924151ddc413df466139d2c7d1e92541',
'1fbd32df756a50d26238ad07a230580ad3af84656268ef606738fa14bc935457',
'6a56127a02d99fc1c05031222a9347c70a8c20f05a6c6a567dc10f780eaf75ca')
# Phase alignment observed from the original output, not host transport latency.
ANCHORS=((9712,1),(8944,1),(9200,1),(8288,2))

class GateUnit(unittest.TestCase):
    def test_smoothing_endpoints(self):
        for smooth,expected in [(0,.1),(.25,.07525),(.5,.0505),(1,.001)]:
            self.assertAlmostEqual(GateEnvelope(smooth,0).advance(1),expected)
        for smooth in (-.1,1.1,float('nan')):
            with self.assertRaises(ValueError):GateEnvelope(smooth)

    def test_linear_gain_mix(self):
        f=GateEnvelope(0,.5)
        self.assertAlmostEqual(f.process(.4,1,.5),.31)
        self.assertAlmostEqual(f.process(.4,1,0),.4)

@unittest.skipUnless(ROOT,'external native Gatelab step captures required')
class NativeGate(unittest.TestCase):
    def test_gain_and_smoothing(self):
        p=Path(ROOT)/'Gatelab 2'
        self.assertIn('CLOSE True',(p/'host.log').read_text())
        for j,digest in enumerate(HASHES):
            with self.subTest(case=j):
                raw=(p/f'{j}.f32').read_bytes()
                self.assertEqual(hashlib.sha256(raw).hexdigest(),digest)
                a=list(struct.iter_unpack('<fff',raw))
                self.assertEqual(len(a),192000)
                ack=json.loads((p/f'{j}.ack').read_text())
                pattern=ack['request']['pattern'];smooth=ack['request']['smooth']
                self.assertEqual(ack['readback']['smooth'],smooth)
                self.assertTrue(ack['transport']['playing'])
                self.assertEqual(ack['transport']['bpm'],120)
                self.assertEqual(ack['readback']['quantization'],7)
                self.assertEqual(ack['readback']['numSteps'],4)
                self.assertEqual([ack['readback'][f'stepsLeftVolume{i}'] for i in range(4)],pattern)
                self.assertEqual(ack['readback']['stereoSequencerActive'],0)
                if j<4:
                    self.assertTrue(all(y==x*pattern[0] and z==y for x,y,z in a))
                    continue
                start,index=ANCHORS[j-4]
                x,y,_=a[start-1]
                f=GateEnvelope(smooth,y/x)
                errors=[]
                for i,(x,y,z) in enumerate(a[start:]):
                    target=pattern[(index+i//6000)%4]
                    prediction=f.process(x,target)
                    errors.extend((prediction-y,prediction-z))
                self.assertLess(math.sqrt(math.fsum(e*e for e in errors)/len(errors)),1e-8)
                self.assertLess(max(map(abs,errors)),3e-8)
