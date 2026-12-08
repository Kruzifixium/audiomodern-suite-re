import hashlib
import os
from pathlib import Path
import unittest
from common.vst3_state import decode_host_component
from products.loopmix.models.state_codec import parse_native, parse_preset

ROOT = os.environ.get('LOOPMIX_NATIVE_DIR')
PRESETS = os.environ.get('LOOPMIX_PRESET_DIR')


class LoopmixState(unittest.TestCase):
    @unittest.skipUnless(ROOT, 'native Loopmix evidence required')
    def test_native(self):
        raw = decode_host_component((Path(ROOT)/'baseline.chunk').read_text())
        state = parse_native(raw)
        self.assertEqual(len(raw), 4239)
        self.assertEqual(len(state.trailer), 31)
        self.assertEqual(len(state.sequencer), 192)
        self.assertEqual(tuple(map(len, state.tracks)), (93,)*6)
        self.assertEqual(len(state.dice), 24)
        self.assertEqual(tuple(map(len, state.track_dice)), (74,)*6)
        self.assertEqual(state.snapshot_count, 24)
        for offset in (0, 4, 16, 20, 24, 32, 172, 176, 180):
            corrupt = bytearray(raw)
            corrupt[offset] ^= 0x80
            with self.subTest(offset=offset), self.assertRaises(ValueError):
                parse_native(bytes(corrupt))

    @unittest.skipUnless(PRESETS, 'factory preset evidence required')
    def test_corpus(self):
        files = sorted(Path(PRESETS).glob('*.amp'))
        self.assertEqual(len(files), 26)
        digest = hashlib.sha256(''.join(f.name+':'+hashlib.sha256(f.read_bytes()).hexdigest()+'\n' for f in files).encode()).hexdigest()
        self.assertEqual(digest, 'b6e93f81dafed30ca48572582cdd1e9f223a660bc19352122d6e68fd28a2d05a')
        lengths = []
        for f in files:
            with self.subTest(file=f.name):
                s = parse_preset(f.read_bytes())
                self.assertEqual(len(s.sequencer), 192)
                self.assertEqual(len(s.dice), 24)
                self.assertEqual(tuple(map(len, s.track_dice)), (74,)*6)
                self.assertEqual(s.snapshot_count, 24)
                lengths.append(tuple(map(len,s.tracks)))
        self.assertEqual(lengths.count((92,)*6), 25)
        self.assertEqual(lengths.count((93,)*6), 1)
