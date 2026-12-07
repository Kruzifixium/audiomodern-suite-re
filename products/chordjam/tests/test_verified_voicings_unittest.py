import sys
import unittest
from pathlib import Path

MODEL_DIR = Path(__file__).resolve().parents[1] / "models"
sys.path.insert(0, str(MODEL_DIR))

from chordjam_state_model import VERIFIED_CHORD_VOICINGS, verified_chord_voicing


class VerifiedChordVoicingTests(unittest.TestCase):
    def test_domain_is_contiguous_0_to_51(self):
        self.assertEqual(list(VERIFIED_CHORD_VOICINGS), list(range(52)))

    def test_every_verified_tuple_has_valid_midi_notes(self):
        for enum, notes in VERIFIED_CHORD_VOICINGS.items():
            self.assertTrue(notes, enum)
            self.assertTrue(all(0 <= note <= 127 for note in notes), enum)

    def test_reference_edges(self):
        self.assertEqual(verified_chord_voicing(0), (60, 64, 67))
        self.assertEqual(verified_chord_voicing(16), (60, 64, 68, 71, 74))
        self.assertEqual(verified_chord_voicing(31), (60, 64, 67, 77))
        self.assertEqual(verified_chord_voicing(40), (60, 64, 67, 71, 77))
        self.assertEqual(verified_chord_voicing(51), (60, 65, 67, 71, 74))

    def test_unverified_boundary_raises(self):
        with self.assertRaises(ValueError):
            verified_chord_voicing(52)
        with self.assertRaises(ValueError):
            verified_chord_voicing(55)


if __name__ == "__main__":
    unittest.main()
