"""Recompute captured native Gatelab DSP evidence in the isolated audio graph."""
import hashlib
import math
import os
from pathlib import Path
import struct
import unittest

EVIDENCE=os.environ.get('GATELAB_AUDIO_EVIDENCE_DIR')


@unittest.skipUnless(EVIDENCE,'external native Gatelab PCM not configured')
class NativeGateAudioReceipt(unittest.TestCase):
    def test_native_periodic_modulation(self):
        for suffix,digest,expected in [
            (0,'44519762a1d7a4e2745576ff88ea89cda792688533131c456c5a6ddfacc90be6',0.07950197692806579),
            (1,'c91872027e1d1eed7a03c19aa554bfca76f0908b38bc997cd71cdf53742f4086',0.07946940914386233)]:
            with self.subTest(capture=suffix):
                root=Path(EVIDENCE)
                raw=(root/f'gate-{suffix}.f32').read_bytes()
                self.assertEqual(hashlib.sha256(raw).hexdigest(),digest)
                self.assertIn('READY 48000',(root/f'gate-{suffix}-signal.log').read_text())
                self.assertEqual(len(raw),288000*2*4)
                samples=[x[0] for x in struct.iter_unpack('<f',raw)]
                self.assertTrue(all(map(math.isfinite,samples)))
                self.assertAlmostEqual(math.sqrt(math.fsum(x*x for x in samples)/len(samples)),expected,places=10)
                self.assertAlmostEqual(max(map(abs,samples)),.15,places=6)
                rms=[math.sqrt(math.fsum(x*x for x in samples[i:i+12000])/12000) for i in range(0,len(samples),12000)]
                self.assertGreater(max(rms)-min(rms),.05)
                self.assertAlmostEqual(max(rms),.15/math.sqrt(2),places=4)
                # Repeated four-beat window at 120 BPM (16 × 125 ms).
                for i in range(32):
                    self.assertAlmostEqual(rms[i],rms[i+16],places=5)
