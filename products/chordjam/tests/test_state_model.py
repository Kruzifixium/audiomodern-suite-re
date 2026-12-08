import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parents[1] / 'models'))
from chordjam_state_model import ChordjamState, normalize_input_velocity, verified_chord_voicing


class ChordjamStateTests(unittest.TestCase):
    def test_verified_default_state_validates(self):
        ChordjamState().validate()

    def test_verified_scale_domain_is_closed_at_41(self):
        ChordjamState(scale=41).validate()
        with self.assertRaises(ValueError):
            ChordjamState(scale=42).validate()

    def test_verified_absolute_velocity_scaling(self):
        self.assertEqual(normalize_input_velocity(40, 100), 31)
        self.assertEqual(normalize_input_velocity(100, 100), 78)
        self.assertEqual(normalize_input_velocity(127, 100), 100)
        self.assertEqual(normalize_input_velocity(40, 50), 15)

    def test_verified_chord_voicing_domain(self):
        expected = {0: (60, 64, 67), 16: (60, 64, 68, 71, 74), 24: (60, 64, 66, 70), 31: (60, 64, 67, 77), 40: (60, 64, 67, 71, 77), 51: (60, 65, 67, 71, 74)}
        for chord, notes in expected.items():
            with self.subTest(chord=chord):
                self.assertEqual(verified_chord_voicing(chord), notes)
        with self.assertRaises(ValueError):
            verified_chord_voicing(52)

    def test_state_validation_rejects_unverified_chord_domain(self):
        for chord in range(52):
            ChordjamState(chord=chord).validate()
        for chord in (-1, 52, 55, 56, 999):
            with self.subTest(chord=chord), self.assertRaisesRegex(ValueError, 'verified chord domain'):
                ChordjamState(chord=chord).validate()


if __name__ == '__main__':
    unittest.main()
