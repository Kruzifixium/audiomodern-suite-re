import hashlib
import json
import unittest
from pathlib import Path

from riffer_midi_writer import MidiEvent, encode_vlq, serialize_midi, timestamp_to_tick


ROOT = Path(__file__).parent
EVIDENCE = ROOT / "evidence"


class RifferMidiWriterTests(unittest.TestCase):
    def test_vlq_boundaries_match_midi_encoding(self):
        cases = {
            0: b"\x00",
            127: b"\x7f",
            128: b"\x81\x00",
            255: b"\x81\x7f",
            256: b"\x82\x00",
            16383: b"\xff\x7f",
            16384: b"\x81\x80\x00",
        }
        for value, expected in cases.items():
            self.assertEqual(encode_vlq(value), expected, value)

    def test_native_timestamp_rounding_uses_reference_plus_2pow52_trick(self):
        self.assertEqual(timestamp_to_tick(0.0), 0)
        self.assertEqual(timestamp_to_tick(374.0), 374)
        self.assertEqual(timestamp_to_tick(374.5), 374)
        self.assertEqual(timestamp_to_tick(375.5), 376)

    def test_writer_parity_against_live_native_export_capture(self):
        decoded = json.loads((EVIDENCE / "native_export_all.json").read_text())
        notes = decoded["note_on_events"]
        note_off_ticks = [
            374, 1171, 1651, 1891, 2107, 2587, 3067, 4214, 5227,
            5467, 5707, 5947, 6427, 6667, 6931, 7411, 7651,
        ]

        events = [MidiEvent(0, b"\xff\x51\x03\x07\xa1\x20")]
        for note, off_tick in zip(notes, note_off_ticks):
            status = 0x90 | (note["channel"] - 1)
            events.append(MidiEvent(note["tick"], bytes((status, note["note"], note["velocity"]))))
            events.append(MidiEvent(off_tick, bytes((0x80 | (note["channel"] - 1), note["note"], 0))))

        for _ in range(6):
            events.append(MidiEvent(7680, b"\xb0\x7b\x00"))
            events.append(MidiEvent(7680, b"\xff\x2f\x00"))

        got = serialize_midi(1, 960, [events])
        expected = (EVIDENCE / "native_export_all.mid").read_bytes()
        self.assertEqual(got, expected)
        self.assertEqual(
            hashlib.sha256(got).hexdigest(),
            decoded["sha256"],
        )

    def test_native_capture_preserves_six_cleanup_blocks(self):
        blob = (EVIDENCE / "native_export_all.mid").read_bytes()
        track_length = int.from_bytes(blob[18:22], "big")
        track = blob[22:22 + track_length]
        self.assertEqual(track.count(b"\xb0\x7b\x00"), 6)
        self.assertEqual(track.count(b"\xff\x2f\x00"), 6)

    def test_writer_appends_eot_when_track_has_none(self):
        blob = serialize_midi(0, 480, [[MidiEvent(0, b"\x90\x3c\x64")]])
        self.assertEqual(blob[-4:], b"\x00\xff\x2f\x00")

    def test_writer_keeps_multiple_existing_eot_messages(self):
        events = [
            MidiEvent(0, b"\xff\x2f\x00"),
            MidiEvent(0, b"\xb0\x7b\x00"),
            MidiEvent(0, b"\xff\x2f\x00"),
        ]
        blob = serialize_midi(1, 960, [events])
        track = blob[22:]
        self.assertEqual(track.count(b"\xff\x2f\x00"), 2)
        self.assertEqual(blob[18:22], len(track).to_bytes(4, "big"))


if __name__ == "__main__":
    unittest.main(verbosity=2)
