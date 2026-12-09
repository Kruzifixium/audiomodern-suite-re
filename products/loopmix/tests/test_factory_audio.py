"""Factory corpus interoperability and independent PCM reader tests."""
import hashlib
from itertools import islice
import os
from collections import Counter
from pathlib import Path
import tempfile
import unittest
import wave

from products.loopmix.models.factory_audio import factory_references, open_pcm, PCMInfo

PRESETS = os.environ.get('LOOPMIX_PRESET_DIR')
SAMPLES = os.environ.get('LOOPMIX_SAMPLE_DIR')

class PCMTests(unittest.TestCase):
    def test_signed_24_bit(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'signed.wav'
            values=[-8388608,-1,0,1,8388607,-4194304]
            with wave.open(str(p),'wb') as w:
                w.setnchannels(2);w.setsampwidth(3);w.setframerate(48000)
                w.writeframes(b''.join(v.to_bytes(3,'little',signed=True) for v in values))
            info,frames=open_pcm(p)
            self.assertEqual(info,PCMInfo(48000,2,3,3))
            self.assertEqual(list(frames),[tuple(v/8388608 for v in values[i:i+2]) for i in range(0,6,2)])

    def test_reject_unsafe_reference(self):
        for v in ('../bad.wav','/bad.wav','Factory Samples/../bad.wav','Factory Samples/sub/bad.wav','Factory Samples/bad.mp3','C:/bad.wav'):
            raw=f'<Audiomodern.Loopmix_Preset s0="{v}"/>'.encode()
            with self.subTest(v=v), self.assertRaises(ValueError):factory_references(raw)

    def test_order_and_empty_slots(self):
        raw=b'<Audiomodern.Loopmix_Preset s3="Factory Samples/a.wav" s1="Factory Samples/b.wav" s2=""/>'
        self.assertEqual(factory_references(raw),(None,'Factory Samples/b.wav',None,'Factory Samples/a.wav',None,None))

    @unittest.skipUnless(PRESETS and SAMPLES,'external factory corpus required')
    def test_factory_corpus(self):
        root=Path(SAMPLES)
        refs={v for p in Path(PRESETS).glob('*.amp') for v in factory_references(p.read_bytes()) if v}
        self.assertEqual(len(refs),122)
        self.assertEqual(refs,{f'Factory Samples/{f.name}' for f in (root/'Factory Samples').glob('*.wav')})
        digest=hashlib.sha256();formats=Counter()
        for v in sorted(refs):
            p=root/v
            info,frames=open_pcm(p)
            formats[info.rate,info.channels,info.width]+=1
            # Identity covers every PCM byte; inspect a bounded decoded window
            # to keep strict replays inexpensive on the studio laptop.
            try:
                head=list(islice(frames,4096))
            finally:
                frames.close()
            self.assertEqual(len(head),min(4096,info.frames))
            self.assertTrue(all(-1<=v<=1 for frame in head for v in frame))
            with wave.open(str(p),'rb') as w:
                remaining=info.frames
                while remaining:
                    n=min(65536,remaining)
                    self.assertEqual(len(w.readframes(n)),n*info.channels*info.width)
                    remaining-=n
            digest.update((p.name+':'+hashlib.sha256(p.read_bytes()).hexdigest()+'\n').encode())
        self.assertEqual(formats,{(44100,2,3):87,(48000,2,3):35})
        self.assertEqual(digest.hexdigest(),'166a6b80e35ca45ac026cf2d9928066dfd2d426cd7d767b569537f27c8ad70c7')
