from __future__ import annotations

import struct
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parents[1] / "models"))
from riffer_event_shaper_model import (  # noqa: E402
    Cfg,
    Desc,
    derived_mode_code,
    duration,
    f32,
    onset_deterministic,
    velocity,
)


class EventShaperModelTests(unittest.TestCase):
    def setUp(self) -> None:
        self.cfg = Cfg(
            step_len=0.25,
            swing=0.5,
            humanize=0.0,
            accent=0.5,
            length=1.0,
            vel_base=100,
            vel_rand=0,
            vel_beat=20,
            meta=1,
        )

    def test_binary32_rounding_matches_struct_encoding(self) -> None:
        expected = struct.unpack("<f", struct.pack("<f", 0.1))[0]
        self.assertEqual(f32(0.1), expected)

    def test_swing_offsets_odd_steps_only(self) -> None:
        self.assertEqual(onset_deterministic(self.cfg, 2), 0.5)
        self.assertEqual(onset_deterministic(self.cfg, 3), 0.8125)

    def test_repeat_gate_is_bounded_by_subdivision(self) -> None:
        desc = Desc(0, 0, 0, 0, 0, 2, 1.0)
        self.assertAlmostEqual(duration(self.cfg, 0.6, desc, 0, 1), 0.82 * 0.125)

    def test_velocity_is_clamped_to_midi_range(self) -> None:
        self.cfg.vel_base = 127
        self.assertEqual(velocity(self.cfg, Desc(0, 0, 1, 0, 0, 1, 1.0), 0, 0), 127)
        self.cfg.vel_base = 0
        self.assertEqual(velocity(self.cfg, Desc(0, 0, 0, 0, 0, 1, 1.0), 1, 0), 1)

    def test_derived_code_keeps_unknown_byte_neutral(self) -> None:
        self.assertEqual(derived_mode_code(Desc(0, 0, 0, 0, 1, 1, 1.0)), 1)
        self.assertEqual(derived_mode_code(Desc(0, 0, 0, 1, 1, 1, 1.0)), 2)
        self.assertEqual(derived_mode_code(Desc(0, 0, 0, 1, 1, 2, 1.0)), 3)


if __name__ == "__main__":
    unittest.main()
