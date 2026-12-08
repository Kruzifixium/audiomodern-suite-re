"""Freezr native 61-byte sequencer header observations."""
import hashlib
import json
import os
from pathlib import Path
import unittest
from products.freezr.models.state_fields import parse_state, parse_component, quantization_label
from common.vst3_state import decode_host_component

ROOT=os.environ.get('SUITE_VST3_EVIDENCE_DIR')

class FreezrTests(unittest.TestCase):
    def test_invalid_state_rejected(self):
        for raw in (b'',bytes(60),bytes(62)):
            with self.assertRaises(ValueError):parse_state(raw)
        for i in (-1,1,16):
            with self.assertRaises(ValueError):quantization_label(i)

    @unittest.skipUnless(ROOT,'external Freezr captures not configured')
    def test_control_differentials(self):
        p=Path(ROOT)/'axis-v2'/'Freezr_Trial'
        def load(k):return decode_host_component((p/(k+'.chunk')).read_text())
        rows=json.loads((p/'matrix.json').read_text())
        self.assertEqual(len(rows),25)
        self.assertEqual(hashlib.sha256((p/'matrix.json').read_bytes()).hexdigest(),
                         '7b515cce2645367525ab3069d2b1d61878a2cbebf698ec7e09cb1e4e96d84ed7')
        base=load('baseline')
        for j,row in enumerate(rows):
            with self.subTest(case=j):
                before,after=load(f'{j:02d}-before'),load(f'{j:02d}-after')
                self.assertEqual(before,base)
                self.assertEqual(hashlib.sha256(after).hexdigest(),row['after_sha'])
                state,steps=parse_component(after)
                idx=row['index'];v=row['input']
                if idx in (0,1,2,3):
                    self.assertAlmostEqual(getattr(state,{0:'wet',1:'gate',2:'smooth',3:'complexity'}[idx]),v)
                elif idx==4:
                    self.assertEqual(state.length_code,{.2:1,.6:3}[v])
                    self.assertEqual(len(steps),{.2:928,.6:1024}[v])
                elif idx==5:
                    self.assertEqual(state.quantization_code,2*round(v*7))
                    self.assertEqual(quantization_label(state.quantization_code),row['text'])
                elif idx==6:self.assertEqual(state.motion_code,1)
                elif idx==7:self.assertEqual(state.infinity_steps,32)
                elif idx==8:self.assertFalse(state.infinity_active)
                elif idx==9:self.assertFalse(state.stereo)
                elif idx==10:self.assertTrue(state.link_stereo)
                elif idx==11:self.assertTrue(state.lock_steps)
                elif idx==13:self.assertAlmostEqual(state.filter_frequency,10010)
                elif idx==14:self.assertAlmostEqual(state.resonance,8)
                elif idx==15:self.assertTrue(state.filter_active)
                elif idx==16:self.assertEqual(state.filter_type,2)
                else:self.fail('unexpected capture case')

    @unittest.skipUnless(ROOT,'external Freezr grid not configured')
    def test_length_motion_filter_grids(self):
        p=Path(ROOT)/'axis-v3'/'Freezr_Trial'
        raw=(p/'matrix.json').read_bytes()
        self.assertEqual(hashlib.sha256(raw).hexdigest(),
                         '60ff94d389b3ea0611dbc3adcb65b9519c037855945b3f519612541ca652e2e1')
        rows=json.loads(raw);self.assertEqual(len(rows),29)
        def load(k):return decode_host_component((p/(k+'.chunk')).read_text())
        baseline=load('baseline')
        from products.freezr.models.state_fields import length_label, motion_label, filter_label
        for j,r in enumerate(rows):
            with self.subTest(case=j):
                before,after=load(f'{j:02d}-before'),load(f'{j:02d}-after')
                self.assertEqual(before,baseline)
                self.assertEqual(hashlib.sha256(after).hexdigest(),r['after_sha'])
                state,steps=parse_component(after);idx=r['index'];v=r['input']
                if idx==4:
                    self.assertEqual(state.length_code,round(v*5))
                    self.assertEqual(str(length_label(state.length_code)),r['text'])
                    self.assertEqual(len(steps),896 if state.length_code==2 else 896+8*length_label(state.length_code))
                elif idx==6:self.assertEqual(motion_label(state.motion_code),r['text'])
                elif idx==7:self.assertEqual(state.infinity_steps,max(1,round(v*64)))
                elif idx==13:self.assertAlmostEqual(state.filter_frequency,20+19980*v)
                elif idx==14:self.assertAlmostEqual(state.resonance,1+14*v)
                elif idx==16:self.assertEqual(filter_label(state.filter_type),r['text'])
                else:self.fail('unexpected grid case')
