import base64
import hashlib
import json
import os
from pathlib import Path
import struct
import sys
import unittest

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'models'))
from gatelab_state_codec import (decode_memory_block, encode_memory_block,
    parse_vc2, split_vc2, decode_host_chunk, parameter_name,
    sequence_length_at_grid_index, quantization_at_grid_index)

EVIDENCE=os.environ.get('GATELAB_EVIDENCE_DIR')


class CodecTests(unittest.TestCase):
    def test_memory_block_bit_order_and_padding(self):
        for raw, text in [(b'', '0.'),(b'\x01','1.A.'),(b'\xff','1.+C')]:
            self.assertEqual(encode_memory_block(raw), text)
            self.assertEqual(decode_memory_block(text), raw)
        for length in range(1,40):
            raw=bytes((i*73+19)%256 for i in range(length))
            self.assertEqual(decode_memory_block(encode_memory_block(raw)),raw)
        for text in ['1.','1.A','1.+D','1.!C','2.A.','-1.','1.A.A']:
            with self.subTest(text=text),self.assertRaises(ValueError):
                decode_memory_block(text)

    def test_vc2_bounds_and_synthetic_nested_state(self):
        def wrap(text):
            return b'VC2!'+struct.pack('<I',len(text))+text+b'\0'
        native=wrap(b'<audiomodern.gatelab2_State><sequencer numSteps="16"/></audiomodern.gatelab2_State>')
        outer=wrap(('<VST3PluginState><IComponent>'+encode_memory_block(native)+'</IComponent></VST3PluginState>').encode())
        self.assertEqual(decode_host_chunk(base64.b64encode(outer).decode()).find('sequencer').get('numSteps'),'16')
        for raw in [b'',b'bad!',b'VC2!'+struct.pack('<I',99)+b'<x/>',wrap(b'<x/>')+b'x']:
            with self.assertRaises(ValueError):parse_vc2(raw)

    def test_parameter_slot_formula(self):
        self.assertEqual(parameter_name(0),'Dry Wet')
        self.assertEqual(parameter_name(30),'Bypass')
        self.assertEqual(parameter_name(31),'MIDI CC 0|0')
        self.assertEqual(parameter_name(160),'MIDI CC 0|129')
        self.assertEqual(parameter_name(161),'MIDI CC 1|0')
        self.assertEqual(parameter_name(2110),'MIDI CC 15|129')
        for index in (-1,2111):
            with self.assertRaises(ValueError):parameter_name(index)

    @unittest.skipUnless(EVIDENCE,'external Gatelab host evidence not configured')
    def test_native_state_roundtrip_and_parameter_differential(self):
        p=Path(EVIDENCE)
        states={k:(p/f'{k}.chunk').read_text() for k in ('baseline','changed','restored')}
        self.assertEqual(states['baseline'],states['restored'])
        native_payloads=[]
        for text in states.values():
            outer=parse_vc2(base64.b64decode(text))
            native=decode_memory_block(outer.findtext('IComponent'))
            self.assertEqual(encode_memory_block(native),outer.findtext('IComponent'))
            _,trailer=split_vc2(native)
            native_payloads.append(trailer)
        self.assertEqual(len(native_payloads[0]),60)
        self.assertEqual(native_payloads[0],native_payloads[1])
        self.assertEqual(native_payloads[0],native_payloads[2])
        self.assertNotEqual(states['baseline'],states['changed'])
        for k,digest in [('baseline','552228e6322d08290ddf98e32147c90ba7d0df6bd7a28de85599220e56f105af'),('changed','501d916f1ad9a6d5089cfb03fe13fde2906ac1fbe18aa2db542dea42cb4fd2f0')]:
            self.assertEqual(hashlib.sha256(base64.b64decode(states[k])).hexdigest(),digest)
        before=decode_host_chunk(states['baseline']).find('sequencer').attrib
        after=decode_host_chunk(states['changed']).find('sequencer').attrib
        self.assertEqual({k:(before[k],after[k]) for k in before if before[k]!=after[k]},{
            'sequenceEnd':('15','23'),'quantization':('7','2'),
            'smooth':('0.5','0.6000000238418579'),'numSteps':('16','24'),
            'shuffle':('0.0','0.25'),'dryWet':('1.0','0.75')})

    @unittest.skipUnless(EVIDENCE,'external Gatelab host evidence not configured')
    def test_full_parameter_census(self):
        raw=(Path(EVIDENCE)/'parameter-census.json').read_bytes()
        self.assertEqual(hashlib.sha256(raw).hexdigest(),'136d3eb269f8e9e59bdc511e53044c330627378e6aaeced0f61fdbec074a3d1a')
        rows=json.loads(raw)
        self.assertEqual(len(rows),2111)
        for i,row in enumerate(rows):
            self.assertEqual(row['index'],i)
            self.assertEqual(row['data']['rindex'],i)
            self.assertEqual(row['info']['name'],parameter_name(i))
            self.assertEqual((row['range']['min'],row['range']['max']),(0,1))


    def test_grid_domain_bounds(self):
        self.assertEqual(sequence_length_at_grid_index(0),2)
        self.assertEqual(sequence_length_at_grid_index(31),64)
        self.assertEqual(quantization_at_grid_index(7),'1/16')
        for fn, invalid in ((sequence_length_at_grid_index,32),(quantization_at_grid_index,12)):
            for idx in (-1,invalid):
                with self.assertRaises(ValueError):fn(idx)

    @unittest.skipUnless(EVIDENCE,'external Gatelab host evidence not configured')
    def test_native_sequence_length_and_quantization_grid(self):
        raw=(Path(EVIDENCE)/'axis-matrix.json').read_bytes()
        self.assertEqual(hashlib.sha256(raw).hexdigest(),
                         'a9663444f5568dcd06c49569f79dca3635c8c41f27120cb9276285d4002fa00c')
        rows=json.loads(raw)
        self.assertEqual(len(rows),44)
        length=[r for r in rows if r['axis']==4]
        quant=[r for r in rows if r['axis']==5]
        self.assertEqual(len(length),32)
        self.assertEqual(len(quant),12)
        for i,row in enumerate(length):
            self.assertAlmostEqual(row['input'],i/31)
            self.assertAlmostEqual(row['readback'],i/31,places=6)
            steps=sequence_length_at_grid_index(i)
            self.assertEqual(row['text'],str(steps))
            self.assertEqual(row['state'],{'numSteps':str(steps),'sequenceEnd':str(steps-1)})
        for i,row in enumerate(quant):
            self.assertAlmostEqual(row['input'],i/11)
            self.assertAlmostEqual(row['readback'],i/11,places=6)
            self.assertEqual(row['text'],quantization_at_grid_index(i))
            self.assertEqual(row['state'],{'quantization':str(i)})
