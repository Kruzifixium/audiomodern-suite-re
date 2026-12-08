"""Replays native state captures from the isolated Windows-VST3 Linux host."""
import hashlib
import json
import os
from pathlib import Path
import unittest

from common.juce_memoryblock import decode_memory_block
from common.vst3_state import decode_host_component, split_vc2

ROOT = os.environ.get('SUITE_VST3_EVIDENCE_DIR')

CASES = (
    ('Playbeat 4-mutation-evidence', 85, (0, 18), (1, 1),
     'f261c8ee704ef0c76b0ca472d665b7822ee9c8bb4ad0ad223e8da557bbcfeb02',
     'b5527b2670f01e465a5310913e9502c7aa30838fe03ce69ff0c1013eaad284eb'),
    ('Freezr_Trial-mutation-evidence', 18, (2, 2), (1, 0),
     'a661bf2d0a8ed75769ff64fc0a88af0cce5b40c2db6ca5766b9dac9450f29bf6',
     '9149835b6ad95130560fca0be5f5fc77ee61bd3df9a0e1b61b74a1755127e0cc'),
    ('Loopmix_Trial-evidence', 1, (0, 14), (1, 0),
     'bc3cc0e3befa11c51f7f683c3ecb902c1f24c0971ad070caa9cac931ebb7efd4',
     'f92a952ea981b0e3cc0a615eb35d18dcbc6afb8260348117399a867cd517802f'),
)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def differences(a,b):
    if len(a)!=len(b):
        raise ValueError('unequal record lengths')
    return [i for i,(x,y) in enumerate(zip(a,b)) if x!=y]


@unittest.skipUnless(ROOT,'external VST3 receipts not configured')
class NativeVst3Receipts(unittest.TestCase):
    def load(self, name):
        p=Path(ROOT)/name
        summary=json.loads((p/'summary.json').read_text())
        chunks={}
        for key in ('baseline','changed','restored'):
            if summary[key] is not None:
                raw=(p/(key+'.chunk')).read_bytes()
                self.assertEqual(sha(raw),summary[key]['sha256'])
                self.assertEqual(len(raw),summary[key]['bytes'])
                self.assertTrue(summary[key]['saved'])
                chunks[key]=decode_host_component(raw.decode())
        self.assertTrue(summary['loaded'])
        return summary,chunks

    def test_native_host_parameter_census(self):
        for name,controls,audio,midi,sd,pd in CASES:
            with self.subTest(product=name):
                p=Path(ROOT)/name
                self.assertEqual(sha((p/'summary.json').read_bytes()),sd)
                raw=(p/'parameters.json').read_bytes()
                self.assertEqual(sha(raw),pd)
                rows=json.loads(raw)
                s=json.loads((p/'summary.json').read_text())
                self.assertEqual(s['parameters'],controls+2080)
                self.assertEqual(len(rows),controls+2080)
                self.assertEqual((s['audio']['ins'],s['audio']['outs']),audio)
                self.assertEqual((s['midi']['ins'],s['midi']['outs']),midi)
                for i,row in enumerate(rows):
                    self.assertEqual(row['index'],i)
                    if i>=controls:
                        ch,slot=divmod(i-controls,130)
                        self.assertEqual(row['info']['name'],f'MIDI CC {ch}|{slot}')

    def test_playbeat_native_delta_and_repeatable_restore(self):
        s,c=self.load(CASES[0][0])
        b,d,r=(c[k] for k in ('baseline','changed','restored'))
        self.assertEqual(len(b),32035)
        self.assertEqual(b[:4],b'amst')
        self.assertEqual(differences(b,d),[75,104,105,106,115,31705])
        self.assertEqual(differences(b,r),[322,4143,7961,11784,15607,19423,23246,27077])
        self.assertFalse(s['equal'])
        self.assertEqual([(m['index'],m['text']) for m in s['mutations']],
                         [(0,'0.65'),(1,'0.55'),(9,'-25.00'),(17,'1/4')])
        _,repeat=self.load('Playbeat 4-evidence')
        self.assertEqual(repeat['baseline'],b)
        self.assertEqual(repeat['restored'],r)

    def test_freezr_native_xml_and_exact_restore(self):
        s,c=self.load(CASES[1][0])
        self.assertTrue(s['equal'])
        self.assertEqual(c['baseline'],c['restored'])
        b,t1=split_vc2(c['baseline'])
        d,t2=split_vc2(c['changed'])
        self.assertEqual(b.tag,'audiomodern.freezr_State')
        self.assertEqual(d.tag,b.tag)
        self.assertEqual(len(t1),60)
        self.assertEqual(t1,t2)
        sb=b.find('sequencer').attrib
        sd=d.find('sequencer').attrib
        self.assertEqual({k for k in sb if sb[k]!=sd[k]},{'state','allStepsData'})
        for k,size1,size2 in [('state',61,61),('allStepsData',896,928)]:
            x,y=decode_memory_block(sb[k]),decode_memory_block(sd[k])
            self.assertEqual((len(x),len(y)),(size1,size2))
            self.assertNotEqual(x,y)
        self.assertEqual([m['index'] for m in s['mutations']],[0,2,4,5])
        self.assertEqual([m['text'] for m in s['mutations']][-2:],['4','1/2T'])

    def test_loopmix_native_container_exact_restore(self):
        s,c=self.load(CASES[2][0])
        self.assertTrue(s['equal'])
        self.assertEqual(c['baseline'],c['restored'])
        self.assertEqual(len(c['baseline']),4239)
        self.assertEqual(c['baseline'][:4],b'VstW')
        self.assertEqual(sha(c['baseline']),
            '722f833f4448b44cd7a715dd5d760398e088adf0a73b1a0a3119bfe8cf7b1e0c')
