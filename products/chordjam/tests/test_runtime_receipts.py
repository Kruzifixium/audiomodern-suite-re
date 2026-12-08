"""Replay external native captures; do not distribute raw plugin state."""
import csv
import hashlib
import json
import os
import re
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "models"))
from chordjam_state_model import verified_chord_voicing

AUDIT = os.environ.get("CHORDJAM_AUDIT_DIR")
MATRIX = os.environ.get("CHORDJAM_MATRIX_TSV")
HOST_V2 = os.environ.get("CHORDJAM_HOST_V2_DIR")


class NativeReceiptTests(unittest.TestCase):
    @unittest.skipUnless(AUDIT, "external fresh audit captures not configured")
    def test_native_voicings_and_lifecycle(self):
        digests = {
            0: "1f4abe5d3bd211634468409bb9ade17465f4eeaa59ce5e7f2f5c38fcaa52fe13",
            4: "2981ea473e4fe6331391eabb3d129978d8db394bcaa6daff92a17b8fbb6a1269",
            51: "d5dfbcbc21132c3ede1e8f010f89c9048739883b5eee278bf402b122367df2bb",
        }
        for chord, digest in digests.items():
            with self.subTest(chord=chord):
                raw = (Path(AUDIT) / f"chord_{chord}.log").read_bytes()
                self.assertEqual(hashlib.sha256(raw).hexdigest(), digest)
                data = raw.decode()
                self.assertIn("INPUT note=60 velocity=100", data)
                events = [tuple(bytes.fromhex(m)) for m in re.findall(
                    r"MIDI_OUT delta=0 bytes=([0-9A-F]{2} [0-9A-F]{2} [0-9A-F]{2})", data)]
                notes = verified_chord_voicing(chord)
                expected = [(0xB0 + ch, 123, 0) for ch in range(16)]
                expected += [(0x90, note, 100) for note in notes]
                expected += [(0x80, note, 0) for note in notes]
                self.assertEqual(events, expected)
                self.assertIn(f"RESULT events={len(expected)}", data)

    @unittest.skipUnless(HOST_V2, "external corrected-host matrix not configured")
    def test_corrected_host_complete_voicing_domain(self):
        base = Path(HOST_V2)
        raw_matrix = (base / "matrix.json").read_bytes()
        self.assertEqual(hashlib.sha256(raw_matrix).hexdigest(),
                         "b8586fdfaf6120478cd292daac0a212551b0235446953bc8ce946ce323b55aad")
        rows = json.loads(raw_matrix)
        self.assertEqual([row["chord"] for row in rows], list(range(52)))
        for row in rows:
            chord = row["chord"]
            with self.subTest(chord=chord):
                self.assertEqual(row["exit"], 0)
                self.assertTrue(row["match"])
                raw = (base / f"chord_{chord}.log").read_bytes()
                self.assertEqual(hashlib.sha256(raw).hexdigest(), row["sha256"])
                data = raw.decode()
                events = [tuple(bytes.fromhex(m)) for m in re.findall(
                    r"MIDI_OUT delta=0 bytes=([0-9A-F]{2} [0-9A-F]{2} [0-9A-F]{2})", data)]
                notes = verified_chord_voicing(chord)
                self.assertEqual(row["notes"], list(notes))
                expected = [(0xB0 + ch, 123, 0) for ch in range(16)]
                expected += [(0x90, note, 100) for note in notes]
                expected += [(0x80, note, 0) for note in notes]
                self.assertEqual(events, expected)
                self.assertIn(f"RESULT events={len(expected)}", data)

    @unittest.skipUnless(MATRIX, "external baseline matrix not configured")
    def test_default_velocity_and_note_lifecycle_matrix(self):
        with Path(MATRIX).open(newline="") as stream:
            rows = list(csv.DictReader(stream, delimiter="\t"))
        self.assertEqual(len(rows), 36)
        self.assertEqual({(int(r["note"]), int(r["velocity"])) for r in rows},
                         {(n, v) for n in range(60, 72) for v in (40, 100, 127)})
        by_note = {}
        for row in rows:
            self.assertEqual(row["note_on_notes"], row["note_off_notes"])
            self.assertEqual(len(row["note_on_notes"].split(",")), 3)
            self.assertEqual(row["note_on_vels"], "100,100,100")
            self.assertEqual(int(row["events"]), 22)
            self.assertEqual(by_note.setdefault(row["note"], row["note_on_notes"]),
                             row["note_on_notes"])
