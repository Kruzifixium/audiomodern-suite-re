"""Native Gatelab stereo and dry/wet comparisons."""
import hashlib
import json
import math
import os
from pathlib import Path
import struct
import unittest

from products.gatelab.models.gate_envelope import StereoGate

ROOT=os.environ.get('GATELAB_STEREO_DIR')
HASHES=(
'cb33b31770990781f4db578657d84ed1a6d2210def27f9b952a4b3d011f7d3af',
'5466611796e5935c037d5fdca32d6e3888ce08194a342fdfbebb74585165fbf3',
'deb955ae15e35ef90a3ebf7be845ebade8347672f7938da6a0d5ee073bb8e2a5',
'791b1aa7ec892fd9664baaa30a471520fbc975e389bc1b3bb1b7778cd89aae11',
'449087ab4e28e2e9fd3252bbc56391da8d9c4d841f1993aef6b94cee53fb5cb5',
'20385957ea23d21b51a160ce655cdec753a278427d6076251eb57d14574989d2')
ANCHORS=(4912,5168,4400)

class StereoTests(unittest.TestCase):
    def test_independent_inputs(self):
        gate=StereoGate(0,(.25,.75))
        self.assertEqual(gate.process((.5,-.5),(.25,.75),1),(.125,-.375))
        self.assertEqual(gate.process((.5,-.5),(.25,.75),0),(.5,-.5))
        self.assertAlmostEqual(gate.process((.5,-.5),(.25,.75),1,stereo=False)[1],-.35)

    @unittest.skipUnless(ROOT,'external stereo capture required')
    def test_native_stereo(self):
        p=Path(ROOT)/'Gatelab 2'
        self.assertIn('CLOSE True',(p/'host.log').read_text())
        for j,digest in enumerate(HASHES):
            with self.subTest(case=j):
                raw=(p/f'{j}.f32').read_bytes()
                self.assertEqual(hashlib.sha256(raw).hexdigest(),digest)
                a=list(struct.iter_unpack('<fff',raw))
                self.assertEqual(len(a),192000)
                ack=json.loads((p/f'{j}.ack').read_text())
                req=ack['request'];rb=ack['readback'];wet=req['wet'];stereo=bool(req['stereo'])
                self.assertAlmostEqual(rb['smooth'],req['smooth'],places=6)
                self.assertEqual(rb['dryWet'],wet)
                self.assertEqual(rb['stereoSequencerActive'],stereo)
                self.assertEqual([rb[f'stepsLeftVolume{i}'] for i in range(4)],req['pattern'])
                self.assertEqual([rb[f'stepsRightVolume{64+i}'] for i in range(4)],req['right'])
                self.assertTrue(ack['transport']['playing'])
                self.assertEqual(ack['transport']['bpm'],120)
                self.assertEqual(rb['quantization'],7)
                if j<3:
                    initial=(.25,.75);start=0;idx=0
                else:
                    start=ANCHORS[j-3];idx=1
                    x,y,z=a[start-1]
                    initial=tuple(min(1,max(0,(v/x-1+wet)/wet)) for v in (y,z))
                gate=StereoGate(req['smooth'],initial)
                errors=[]
                for i,(x,y,z) in enumerate(a[start:]):
                    k=(idx+i//6000)%4
                    out=gate.process((x,x),(req['pattern'][k],req['right'][k]),wet,stereo=stereo)
                    errors.extend((out[0]-y,out[1]-z))
                self.assertLess(math.sqrt(math.fsum(e*e for e in errors)/len(errors)),1e-8)
                self.assertLess(max(map(abs,errors)),3e-8)
