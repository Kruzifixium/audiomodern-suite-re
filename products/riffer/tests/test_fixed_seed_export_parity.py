from __future__ import annotations

import hashlib
import struct
import unittest
import os
from pathlib import Path

from riffer_midi_writer import MidiEvent, serialize_midi

EVIDENCE = Path(os.environ.get("RIFFER_EVIDENCE_DIR", Path(__file__).with_name("evidence")))
CAPTURE = EVIDENCE / "fixed_seed_export_20261205.mid"
REQUIRES_EVIDENCE = unittest.skipUnless(
    CAPTURE.is_file(),
    "native runtime evidence is external; set RIFFER_EVIDENCE_DIR to run parity checks",
)


class FixedSeedExportParityTests(unittest.TestCase):
    @REQUIRES_EVIDENCE
    def test_fixed_seed_native_export_capture_and_cleanroom_parity(self) -> None:
        capture = CAPTURE
        self.assertTrue(capture.is_file())

        blob = capture.read_bytes()
        self.assertEqual(len(blob), 276)
        self.assertEqual(
            hashlib.sha256(blob).hexdigest(),
            "dbe1aaf418137d472a2f4cb9958e31a1a62cadd5341de848e24961f3678f586d",
        )
        self.assertEqual(blob[:4], b"MThd")
        self.assertEqual(struct.unpack(">I", blob[4:8])[0], 6)
        self.assertEqual(struct.unpack(">HHH", blob[8:14]), (1, 1, 960))

        track_len = struct.unpack(">I", blob[18:22])[0]
        self.assertEqual(track_len, 254)
        self.assertEqual(22 + track_len, len(blob))
        self.assertEqual(blob[-4:], b"\x00\xff\x2f\x00")

        note_events = [
            (0, 2, 48, 125, 120),
            (480, 2, 48, 110, 120),
            (720, 2, 55, 97, 120),
            (960, 5, 58, 88, 60),
            (1200, 5, 48, 88, 60),
            (1440, 5, 60, 85, 60),
            (1680, 5, 53, 89, 60),
            (1920, 1, 60, 86, 187),
            (2640, 1, 63, 86, 187),
            (2880, 2, 55, 117, 120),
            (3840, 3, 48, 109, 151),
            (4080, 3, 60, 78, 151),
            (4320, 3, 55, 82, 151),
            (4560, 3, 50, 79, 151),
            (4800, 2, 58, 96, 120),
            (5280, 2, 55, 97, 120),
            (5760, 4, 79, 87, 187),
            (6240, 4, 74, 82, 187),
            (6720, 3, 53, 85, 151),
            (6960, 3, 55, 77, 151),
            (7200, 3, 58, 83, 151),
            (7440, 3, 55, 80, 151),
        ]

        events = [MidiEvent(0, b"\xff\x51\x03\x07\xa1\x20")]
        for tick, channel, note, velocity, duration in note_events:
            status = 0x90 | (channel - 1)
            events.append(MidiEvent(tick, bytes((status, note, velocity))))
            events.append(
                MidiEvent(
                    tick + duration,
                    bytes((0x80 | (channel - 1), note, 0)),
                )
            )

        for _ in range(6):
            events.append(MidiEvent(7680, b"\xb0\x7b\x00"))
            events.append(MidiEvent(7680, b"\xff\x2f\x00"))

        self.assertEqual(serialize_midi(1, 960, [events]), blob)


if __name__ == "__main__":
    unittest.main()
