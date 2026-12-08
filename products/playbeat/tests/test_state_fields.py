"""Verify observed state field decoding against isolated original plugin changes."""
import hashlib
import json
import os
from pathlib import Path
import struct
import unittest
from products.playbeat.models.state_fields import parse_capture, locate_fields
from common.vst3_state import decode_host_component

ROOT=os.environ.get('SUITE_VST3_EVIDENCE_DIR')

class PlaybeatTests(unittest.TestCase):
    def test_invalid_or_incomplete_capture_rejected(self):
        for raw in (b'',b'amst',b'amst'+bytes(32031)):
            with self.assertRaises(ValueError):parse_capture(raw)

    @unittest.skipUnless(ROOT,'external Playbeat captures not configured')
    def test_single_control_probes_and_stable_reload(self):
        p=Path(ROOT)/'axis-v2'/'Playbeat 4'
        def load(key):return decode_host_component((p/(key+'.chunk')).read_text())
        rows=json.loads((p/'matrix.json').read_text())
        self.assertEqual(len(rows),17)
        self.assertEqual(hashlib.sha256((p/'matrix.json').read_bytes()).hexdigest(),
                         'a496f9854ec2914aaed6be26d9093a756e867d95b10a6f0d1e9aaa97b659903a')
        original,base=load('original'),load('baseline')
        self.assertEqual(parse_capture(original).tracks[0].unknown_restore_marker,1)
        self.assertEqual([t.unknown_restore_marker for t in parse_capture(base).tracks],[2]*8)
        self.assertEqual(parse_capture(base).master_volume,struct.unpack('<f',struct.pack('<f',.9))[0])
        for j,row in enumerate(rows):
            with self.subTest(case=j):
                before,after=load(f'{j:02d}-before'),load(f'{j:02d}-after')
                self.assertEqual(before,base)
                self.assertEqual(hashlib.sha256(after).hexdigest(),row['after_sha'])
                state=parse_capture(after)
                idx=row['index']; val=row['input']
                if idx==0:self.assertAlmostEqual(state.master_volume,val)
                elif idx==83:self.assertEqual(state.complexity,25)
                elif 1<=idx<=8:self.assertAlmostEqual(state.tracks[idx-1].volume,val)
                elif 9<=idx<=16:self.assertEqual(state.tracks[idx-9].pan,-25)
                elif 17<=idx<=24:self.assertEqual(state.tracks[idx-17].quantization,3)
                elif idx==25:self.assertAlmostEqual(state.tracks[0].filter_frequency,5015)
                elif idx==33:self.assertAlmostEqual(state.tracks[0].filter_resonance,4.5)
                elif idx==41:self.assertTrue(state.tracks[0].mute)
                elif idx==49:self.assertTrue(state.tracks[0].solo)
                elif idx==75:self.assertTrue(state.tracks[0].filter_active)
                else:self.fail('unexpected capture case')
                locations=locate_fields(before)
                covered={k for offsets,width in locations.values() for pos in offsets for k in range(pos,pos+width)}
                self.assertTrue(set(row['delta'])<=covered)

    @unittest.skipUnless(ROOT,'external Playbeat grid not configured')
    def test_all_eight_tracks_each_field(self):
        p=Path(ROOT)/'axis-v3'/'Playbeat 4'
        raw=(p/'matrix.json').read_bytes()
        self.assertEqual(hashlib.sha256(raw).hexdigest(),
                         'a0cf2eabbfe25bb14da30c5b35d6783a9022a4ab835193aff915dcae95742f4c')
        rows=json.loads(raw)
        self.assertEqual([r['index'] for r in rows],list(range(1,57))+list(range(75,84)))
        def load(k):return decode_host_component((p/(k+'.chunk')).read_text())
        baseline=load('baseline')
        base=parse_capture(baseline)
        groups={1:('volume',.25),9:('pan',-25),17:('quantization',3),
                25:('filter_frequency',5015),33:('filter_resonance',4.5),
                41:('mute',True),49:('solo',True),75:('filter_active',True)}
        from dataclasses import replace
        for j,r in enumerate(rows):
            with self.subTest(case=j):
                before,after=load(f'{j:02d}-before'),load(f'{j:02d}-after')
                self.assertEqual(before,baseline)
                self.assertEqual(hashlib.sha256(after).hexdigest(),r['after_sha'])
                state=parse_capture(after);idx=r['index']
                if idx==83:expected=replace(base,complexity=25)
                else:
                    start=max(k for k in groups if k<=idx)
                    attr,v=groups[start];tracks=list(base.tracks)
                    tracks[idx-start]=replace(tracks[idx-start],**{attr:v})
                    expected=replace(base,tracks=tuple(tracks))
                self.assertEqual(state,expected)
