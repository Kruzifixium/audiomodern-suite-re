from __future__ import annotations

import hashlib
import os
import struct
import unittest
from pathlib import Path

from riffer_midi_writer import MidiEvent, encode_vlq, serialize_midi


EVIDENCE = Path(
    os.environ.get(
        "RIFFER_EVIDENCE_DIR",
        "/home/kruzi/Work/Research/audiomodern-re/riffer-4.1.0/evidence",
    )
)

ARTIFACTS = (
    "native_export_all.mid",
    "combined_native_export_20261205.mid",
    "fixed_seed_export_20261205.mid",
    "fixed_seed_final_note_map_20261205.mid",
    "fixed_seed_consumer_map_20261205.mid",
)


def read_vlq(blob: bytes, index: int) -> tuple[int, int]:
    value = 0
    while True:
        byte = blob[index]
        index += 1
        value = (value << 7) | (byte & 0x7F)
        if not byte & 0x80:
            return value, index


def decode_midi(blob: bytes) -> tuple[int, int, list[list[MidiEvent]], int]:
    if blob[:4] != b"MThd":
        raise AssertionError("not a Standard MIDI File")

    fmt, track_count, division = struct.unpack(">HHH", blob[8:14])
    position = 14
    tracks: list[list[MidiEvent]] = []
    running_status_count = 0

    for _ in range(track_count):
        if blob[position : position + 4] != b"MTrk":
            raise AssertionError("missing MTrk chunk")
        length = int.from_bytes(blob[position + 4 : position + 8], "big")
        track = blob[position + 8 : position + 8 + length]
        position += 8 + length

        events: list[MidiEvent] = []
        tick = 0
        index = 0
        running_status: int | None = None

        while index < len(track):
            delta, index = read_vlq(track, index)
            tick += delta
            status = track[index]

            if status < 0x80:
                if running_status is None:
                    raise AssertionError("running status without predecessor")
                status = running_status
                running_status_count += 1
            else:
                index += 1
                if status < 0xF0:
                    running_status = status

            if status == 0xFF:
                meta_type = track[index]
                index += 1
                length, index = read_vlq(track, index)
                payload = (
                    b"\xFF"
                    + bytes((meta_type,))
                    + encode_vlq(length)
                    + track[index : index + length]
                )
                index += length
                running_status = None
            elif status in (0xF0, 0xF7):
                length, index = read_vlq(track, index)
                payload = (
                    bytes((status,))
                    + encode_vlq(length)
                    + track[index : index + length]
                )
                index += length
                running_status = None
            else:
                data_length = 1 if (status & 0xF0) in (0xC0, 0xD0) else 2
                payload = bytes((status,)) + track[index : index + data_length]
                index += data_length

            events.append(MidiEvent(tick, payload))

        tracks.append(events)

    return fmt, division, tracks, running_status_count


@unittest.skipUnless(
    EVIDENCE.is_dir(),
    "native runtime evidence is external to the clean-room suite repository",
)
class NativeMidiRoundtripMatrixTests(unittest.TestCase):
    def test_all_preserved_native_midi_artifacts_are_byte_exact_roundtrips(self) -> None:
        for name in ARTIFACTS:
            path = EVIDENCE / name
            self.assertTrue(path.is_file(), name)

            original = path.read_bytes()
            fmt, division, tracks, running_status_count = decode_midi(original)
            self.assertEqual(
                running_status_count,
                0,
                f"{name}: native file uses running status, which this clean-room writer does not emit",
            )

            rebuilt = serialize_midi(fmt, division, tracks)
            self.assertEqual(
                rebuilt,
                original,
                f"{name}: clean-room/native byte parity failed",
            )
            self.assertEqual(
                hashlib.sha256(rebuilt).hexdigest(),
                hashlib.sha256(original).hexdigest(),
                f"{name}: SHA-256 mismatch",
            )

    def test_matrix_has_five_distinct_native_receipts(self) -> None:
        digests = {
            name: hashlib.sha256((EVIDENCE / name).read_bytes()).hexdigest()
            for name in ARTIFACTS
        }
        self.assertEqual(len(set(digests.values())), len(ARTIFACTS))


if __name__ == "__main__":
    unittest.main()
