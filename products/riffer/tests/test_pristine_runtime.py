"""Replay observed, unmodified Riffer VST3 native transport receipts."""
import csv
import hashlib
import json
import os
from pathlib import Path
import unittest
from common.vst3_state import decode_host_component

ROOT = os.environ.get('RIFFER_NATIVE_RUNTIME_DIR')


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


@unittest.skipUnless(ROOT, 'native Riffer runtime evidence required')
class RifferPristine(unittest.TestCase):
    def setUp(self):
        self.root=Path(ROOT)

    def test_artifacts(self):
        manifest=json.loads((self.root/'payload.json').read_text())
        self.assertEqual(manifest['version'],'4.1.0')
        expected={
            'payload/Riffer 4':'56a0f649f4198304ec92bb603d24991a40480583c0ff24f727bf6956fc891f79',
            'payload/Riffer 4.clap':'fdeb7b99cd671a137a124ae221528f2a6365e019f3a15814e381cda4afbe39f2',
            'payload/Riffer 4.vst3/Contents/x86_64-linux/Riffer 4.so':'d2d4b059f29288b9a26a34f1265ab8d6ee8ef7fc79a6d1e071169324e6d2d188',
        }
        for f,digest in expected.items():
            self.assertEqual(manifest['files'][f],digest)
            self.assertEqual(sha(self.root/f),digest)

    def test_roundtrip(self):
        host=self.root/'host-evidence'
        a=host/'baseline.chunk'
        self.assertEqual(sha(a),'529ed4df01cee63c0897cfd06029dfae534d55032bed0bbc1e2c1d2b386ccf36')
        self.assertEqual(a.read_bytes(),(host/'restored.chunk').read_bytes())
        raw=decode_host_component(a.read_text())
        self.assertEqual(len(raw),55359)
        self.assertTrue(raw.startswith(b'amst'))
        s=json.loads((host/'summary.json').read_text())
        self.assertEqual(s['parameters'],2204)
        self.assertEqual(s['midi'],{'ins':1,'outs':1})
        self.assertTrue(s['loaded'] and s['equal'])

    def test_playback_transport(self):
        p=self.root/'midi-probe'
        notes=[]
        digests=['be86040f63c569e393ec360516d6161c17e3bc18624f5b7dbd0266c564e4f793','fd71e8239255ff6f1598cd9b166cf994ba3342620b3fc30b635dd58ed54a5693','5622997fd21fce66a0ee9ac66c7d1701ae7a90bd2b2f593975cc7573b8802fae']
        for i,count in enumerate((0,253,252)):
            f=p/f'{i}.csv'
            self.assertEqual(sha(f),digests[i])
            with f.open() as stream:
                rows=list(csv.DictReader(stream))
            self.assertEqual(len(rows),count)
            a=json.loads((p/f'{i}.ack').read_text())
            self.assertEqual(a['transport']['playing'],bool(i))
            self.assertEqual(a['transport']['bpm'],120)
            self.assertEqual(a['trigger'],i==2)
            self.assertEqual(a['params'][1][-1],'Playback')
            self.assertIn(f'FRAMES 288768 EVENTS {count} DROPPED 0',(p/f'{i}.log').read_text())
            self.assertIn('READY 48000',(p/f'{i}.log').read_text())
            out=[(int(r['frame']),int(r['status'],16)&15,int(r['data1'],16),int(r['data2'],16)) for r in rows if int(r['status'],16)&240==144 and int(r['data2'],16)>0]
            self.assertEqual(len(out),24 if i else 0)
            if out:
                start=out[0][0]
                self.assertTrue(all(abs((n[0]-start)-round((n[0]-start)/6000)*6000)<=1 for n in out))
            notes.append(out)
        self.assertEqual([(n[0]+2048,*n[1:]) for n in notes[1]],notes[2])
        self.assertIn('CLOSE True',(p/'host.log').read_text())
