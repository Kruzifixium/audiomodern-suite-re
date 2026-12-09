import hashlib
import json
import os
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'models'))
from chordjam_state_model import compose_voicing
from chordjam_timing import delayed_chord_events, arp_events, arp_step_frames

def matrix(key, digest):
    root = os.getenv(key)
    if not root:
        raise unittest.SkipTest(key + ' not supplied')
    data = (Path(root) / 'matrix.json').read_bytes()
    if hashlib.sha256(data).hexdigest() != digest:
        raise AssertionError('native matrix hash mismatch')
    return json.loads(data)

class NativeTiming(unittest.TestCase):
    def test_full_midi_range(self):
        rows = matrix('CHORDJAM_HOST_V6_DIR', '3f2be68f8b2e3f5c05afd0278e48ea0a878e310e605d74217933ddbae8f437c1')
        count = 0
        for row in rows[:4]:
            f = row['fields']
            for note, ev in row['notes'].items():
                with self.subTest(case=row['name'], note=note):
                    actual = tuple(e[2] for e in ev if e[1]==144 and e[3]>0)
                    self.assertEqual(actual, compose_voicing(int(note), f.get('chord',0), f.get('scale',0), f.get('root',0), bool(f.get('invertChord',0)), f.get('chordInversion',4)))
                    self.assertTrue(all(0 <= p <= 127 for p in actual))
                count += 1
        self.assertEqual(count,512)

    def test_delay_and_arp(self):
        rows = matrix('CHORDJAM_HOST_V7_DIR','c100be6e0e657f008550ef917c453671551972039f3d5d7ee32d1016ff974e71')
        p = (60,64,67,71,74)
        v = (100,)*5
        for r in rows:
            e, rate, bpm, hold = r['extra'],r['rate'],r['bpm'],r['hold']*512
            self.assertEqual(r['exit'],0)
            with self.subTest(case=r['name']):
                mode=e['chordMode']
                if mode in (1,2):
                    timing=tuple(map(int,e['timings' if mode==1 else 'syncTimings'].split(';')))
                    self.assertEqual(delayed_chord_events(p,v,mode,timing,rate,bpm,hold),r['events'])
                elif e['arpeggiatorMode'] != 0:
                    self.assertEqual(arp_events(p,v,e['arpeggiatorMode'],e['arpeggiatorNoteLength'],rate,bpm,hold),r['events'])
                else:
                    on=[x for x in r['events'] if x[1]==144]
                    off=[x for x in r['events'] if x[1]==128]
                    self.assertEqual([x[0] for x in on],arp_step_frames(e['arpeggiatorNoteLength'],rate,bpm,hold))
                    self.assertEqual([x[2] for x in on],[x[2] for x in off])
                    self.assertTrue(all(x[2] in p for x in on))
                    self.assertEqual([x[0] for x in off],[x[0] for x in on[1:]]+[hold])
        self.assertEqual(len(rows),33)

    def test_invalid_inputs(self):
        with self.assertRaises(ValueError):
            arp_step_frames(12,44100,120,100)
        with self.assertRaises(ValueError):
            arp_events((60,60),(100,100),1,7,44100,120,1000)
        self.assertEqual(delayed_chord_events((60,),(100,),1,(127,),44100,120,1),[])

    def test_swing_inversion_velocity_and_release(self):
        rows=matrix('CHORDJAM_HOST_V8_DIR','58dd8462236209d9b96f1dc1d45eb59417810a84a9008d74af274e036f129382')
        for r in rows:
            f=r['fields']
            p=compose_voicing(60,f['chord'],invert=True,inversion=f['chordInversion'])
            v=tuple(map(int,f['velocities'].split(';')))
            rate,bpm,hold=r['rate'],r['bpm'],r['hold']*512
            with self.subTest(case=r['name']):
                if f['chordMode']==0:
                    actual=arp_events(p,v,f['arpeggiatorMode'],f['arpeggiatorNoteLength'],rate,bpm,hold,swing=f['arpeggiatorSwing'])
                else:
                    mode=f['chordMode']
                    actual=delayed_chord_events(p,v,mode,tuple(map(int,f['timings' if mode==1 else 'syncTimings'].split(';'))),rate,bpm,hold)
                self.assertEqual(actual,r['events'])
        self.assertEqual(len(rows),17)
