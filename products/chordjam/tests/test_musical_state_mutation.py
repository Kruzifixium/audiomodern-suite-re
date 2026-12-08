import hashlib
import json
import os
from pathlib import Path
import re
import struct
import unittest
from products.chordjam.tools.mutate_musical_state import mutate
from products.chordjam.models.chordjam_state_model import normalize_input_velocity,verified_chord_voicing

ROOT=os.environ.get('CHORDJAM_HOST_V3_DIR')

class MutationTests(unittest.TestCase):
    def test_header_length_regeneration(self):
        xml=b'<AudiomodernChords_state><Dice chord="0" absoluteVelocity="1"/></AudiomodernChords_state>'
        b=b'VC2!'+struct.pack('<I',len(xml))+xml+b'\0trailer'
        x=mutate(b,{'chord':51})
        self.assertEqual(struct.unpack_from('<I',x,4)[0],len(xml)+1)
        self.assertEqual(x[8:],xml.replace(b'chord="0"',b'chord="51"')+b'\0trailer')
        for fields in ({'license':1},{'chord':'<invalid>'},{'root':1}):
            with self.assertRaises(ValueError):mutate(b,fields)

    @unittest.skipUnless(ROOT,'external corrected-length capture missing')
    def test_boundary_and_velocity(self):
        p=Path(ROOT);raw=(p/'matrix.json').read_bytes()
        self.assertEqual(hashlib.sha256(raw).hexdigest(),
                         '117f46f22f43debad900be79e6f69624d31517a5c88bcd1b6b6a287b281865e1')
        rows=json.loads(raw);self.assertEqual(len(rows),16)
        source=(p/'chord-0.bin').read_bytes()
        self.assertEqual([r['fields']['chord'] for r in rows[:6]],[0,51,52,53,54,55])
        for r in rows:
            with self.subTest(case=r['name']):
                chunk=(p/(r['name']+'.bin')).read_bytes()
                self.assertEqual(mutate(source,r['fields']),chunk)
                log=(p/(r['name']+'.log')).read_bytes()
                self.assertEqual(hashlib.sha256(log).hexdigest(),r['sha256'])
                ev=[list(bytes.fromhex(m)) for m in re.findall(
                    rb'MIDI_OUT delta=0 bytes=([0-9A-F]{2} [0-9A-F]{2} [0-9A-F]{2})',log) for m in [m.decode()]]
                self.assertEqual(ev,r['events'])
                if r['fields'].get('chord',0)>51:
                    self.assertEqual(r['exit'],124)
                    self.assertEqual(ev,[])
                    continue
                notes=verified_chord_voicing(r['fields'].get('chord',0))
                if 'velocities' in r['fields']:
                    vv=[40,80,120]
                    if not r['fields']['absoluteVelocity']:
                        vv=[normalize_input_velocity(r['velocity'],v) for v in vv]
                else:vv=[100]*len(notes)
                self.assertEqual([e for e in ev if e[0]==0x90],[[0x90,n,v] for n,v in zip(notes,vv)])
                self.assertEqual([e for e in ev if e[0]==0x80],[[0x80,n,0] for n in notes])
                self.assertEqual(r['exit'],0 if any(vv) else 6)
