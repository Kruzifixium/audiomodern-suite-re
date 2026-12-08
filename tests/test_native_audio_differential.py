"""Recompute native input/output evidence without third-party dependencies."""
import hashlib
import json
import math
import os
from pathlib import Path
import struct
import unittest

from common.vst3_state import decode_host_component,split_vc2
from products.freezr.models.state_fields import parse_component

ROOT=os.environ.get('SUITE_AUDIO_V2_DIR')
CASES={
    'Gatelab 2': (
        ('66e558c81b0c7a672cfb55da3159a06eda4715ec15c51e304c3178baa3f9b058',
         'bec2e889eb870374e135182e69b0ee7a15434c7bb81f8c984d59e35461e27ec1',0.0),
        ('d078f31d26b3d7fa7fcfa98c4dd0c034c79171415730d74544278bf64eff81a2',
         'd48e77113f58a2f1b21abb89edc9bf88a65a2511bf3e0007475fa71802bc5033',.0698353050060233),
        ('67c900c01d9f5e6cb5ceecd09f75e9bac34bcfadd8b740ffd61add91556d71ca',
         '549cd77494166d7cbb4f0d1aebb506e269dc1f0f1ebd6c16246e8a21291ca060',.035101076096824134),
    ),
    'Freezr_Trial': (
        ('67dffb5e56e2f3fe42d889213bad68b4df361831581d9e92d8a93601e6c15205',
         'b84248225267abae2ea5ceb8be5e0231dd0bf9772ebbb9fbc3af67ae1059e6d7',0.0),
        ('c018f984ce6101d9ace6a2a441d1b23b83f524d586cea9357df14b9f0f160256',
         'e646ef18c8c60eb8d16a270d5374ff2106bda93558cc5abfec396e7107ab27d6',.0744721370482599),
        ('3af638753f9009e3636a655319ce738a8fda366989c973652781bd94b2d34bb3',
         'f9f6c548368019e9045a9d65b76723b4848f6193879ab8c476a16532bcb3f90a',.02711027407966457),
    ),
}

@unittest.skipUnless(ROOT,'external audio differential not configured')
class NativeAudioDifferential(unittest.TestCase):
    def test_native_wet_dry_and_mix(self):
        for product,cases in CASES.items():
            p=Path(ROOT)/product
            self.assertIn('CLOSE True',(p/'host.log').read_text(errors='replace'))
            errors=[]
            for j,(digest,ackhash,expected) in enumerate(cases):
                with self.subTest(product=product,wet=(0,1,.5)[j]):
                    raw=(p/f'{j}.f32').read_bytes()
                    self.assertEqual(hashlib.sha256(raw).hexdigest(),digest)
                    ack=(p/f'{j}.ack').read_bytes()
                    self.assertEqual(hashlib.sha256(ack).hexdigest(),ackhash)
                    a=json.loads(ack);v=(0,1,.5)[j]
                    self.assertEqual(a['request'],[[0,v]])
                    self.assertEqual(a['readback'][0][:2],[0,v])
                    self.assertEqual(a['native_wet'],v)
                    self.assertTrue(a['transport']['playing'])
                    self.assertEqual(a['transport']['bpm'],120)
                    native=decode_host_component((p/f'{j}.chunk').read_text())
                    if product=='Gatelab 2':
                        self.assertEqual(float(split_vc2(native)[0].find('sequencer').attrib['dryWet']),v)
                    else:self.assertEqual(parse_component(native)[0].wet,v)
                    self.assertEqual(len(raw),192000*3*4)
                    frames=list(struct.iter_unpack('<fff',raw))
                    self.assertTrue(all(math.isfinite(x) for frame in frames for x in frame))
                    lag=1024
                    n=len(frames)-lag
                    err=math.sqrt(math.fsum((frames[i][1]-frames[i-lag][0])**2 for i in range(lag,len(frames)))/n)
                    errors.append(err)
                    self.assertAlmostEqual(err,expected,places=10)
                    if j==0:
                        self.assertTrue(all(frames[i][1]==frames[i][2]==frames[i-lag][0] for i in range(lag,len(frames))))
            self.assertEqual(len(errors),3)
            self.assertEqual(errors[0],0.0)
            self.assertLess(errors[2],errors[1])
            self.assertGreater(errors[2],.01)
