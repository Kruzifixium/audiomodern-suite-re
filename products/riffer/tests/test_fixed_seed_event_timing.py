from __future__ import annotations

import json
import os
import struct
import unittest
from collections import defaultdict, deque
from pathlib import Path

EVIDENCE = Path(os.environ.get("RIFFER_EVIDENCE_DIR", Path(__file__).with_name("evidence")))
CHAIN = EVIDENCE / "fixed_seed_remote_chain_20261205.jsonl"
MIDI = EVIDENCE / "fixed_seed_export_20261205.mid"
REQUIRES_EVIDENCE = unittest.skipUnless(
    CHAIN.is_file() and MIDI.is_file(),
    "native runtime evidence is external; set RIFFER_EVIDENCE_DIR to run parity checks",
)


def read_packed_records() -> list[tuple[int, int]]:
    rows: list[tuple[int, int]] = []
    for line in CHAIN.read_text().splitlines():
        item = json.loads(line)
        if item.get("event") != "event_record":
            continue
        raw = bytes.fromhex(item["record"])
        rows.append(struct.unpack("<II", raw[:8]))
    return rows


def read_note_timing() -> list[tuple[int, int, int, int]]:
    blob = MIDI.read_bytes()
    track_len = struct.unpack(">I", blob[18:22])[0]
    track = blob[22 : 22 + track_len]

    events: list[tuple[int, int, int, int, bool]] = []
    i = 0
    tick = 0
    running = None

    while i < len(track):
        delta = 0
        while True:
            byte = track[i]
            i += 1
            delta = (delta << 7) | (byte & 0x7F)
            if not (byte & 0x80):
                break
        tick += delta

        status = track[i]
        if status < 0x80:
            if running is None:
                raise AssertionError("running-status byte without previous status")
            status = running
        else:
            i += 1
            running = status

        if status == 0xFF:
            meta_type = track[i]
            i += 1
            length = 0
            while True:
                byte = track[i]
                i += 1
                length = (length << 7) | (byte & 0x7F)
                if not (byte & 0x80):
                    break
            i += length
            continue

        message_type = status >> 4
        data_len = 1 if message_type in (0xC, 0xD) else 2
        data = track[i : i + data_len]
        i += data_len

        if message_type in (0x9, 0x8):
            note = data[0]
            velocity = data[1]
            is_on = message_type == 0x9 and velocity != 0
            events.append((tick, status & 0x0F, note, velocity, is_on))

    open_notes: dict[tuple[int, int], deque[tuple[int, int]]] = defaultdict(deque)
    pairs: list[tuple[int, int, int, int]] = []

    for tick, channel, note, velocity, is_on in events:
        key = (channel, note)
        if is_on:
            open_notes[key].append((tick, velocity))
        elif open_notes[key]:
            start, start_velocity = open_notes[key].popleft()
            pairs.append((start, tick - start, channel, note))

    return pairs


class FixedSeedEventTimingTests(unittest.TestCase):
    @REQUIRES_EVIDENCE
    def test_packed_event_timing_matches_native_midi_by_exact_12_over_5_scale(self) -> None:
        packed = read_packed_records()
        native = read_note_timing()

        self.assertEqual(len(packed), 22)
        self.assertEqual(len(native), 22)

        expected = sorted(
            (start * 12 // 5, (end - start) * 12 // 5)
            for start, end in packed
        )
        actual = sorted((start, duration) for start, duration, _, _ in native)
        self.assertEqual(actual, expected)


if __name__ == "__main__":
    unittest.main()
