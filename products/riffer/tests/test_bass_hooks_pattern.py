import json
import os
import struct
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent / "models"))
from riffer_bass_hooks_pattern import (
    GAMMA,
    DELTA,
    PATTERN_BANK,
    PatternEvent,
    density_profile,
    parse_pattern,
    select_pattern,
    splitmix64,
    snap_grid,
)

ROOT = Path(__file__).parent
EVIDENCE = Path(os.environ.get("RIFFER_EVIDENCE_DIR", ROOT / "evidence"))
CAPTURE = EVIDENCE / "bass_hooks_calls.jsonl"
REQUIRES_EVIDENCE = unittest.skipUnless(
    CAPTURE.is_file(),
    "native runtime evidence is external; set RIFFER_EVIDENCE_DIR to run parity checks",
)


class BassHooksPatternTests(unittest.TestCase):
    def test_splitmix64_known_vectors(self):
        self.assertEqual(splitmix64(0), 0x0000000000000000)
        self.assertEqual(splitmix64(GAMMA), 0xE220A8397B1DCDAF)
        self.assertEqual(splitmix64(0x45E6B6AB + 2 * GAMMA), 0xB3ADA3420E6D8900)

    def test_density_profile_uses_style_0x20(self):
        # These values are frozen from real Bass Hooks captures. The binary
        # reads style+0x20 for the 1/5/10/... profile bucket; +0x28 is a
        # different later parameter and must not affect this selection.
        expected = [11, 8, 2, 3, 3, 2]
        seeds = [0x45E6B6AB, 0x5C56AC29, 0xF203D87D,
                 0xE5BD5CFC, 0x2DB92803, 0xEB9AE45F]
        for seed, want in zip(seeds, expected):
            self.assertEqual(density_profile(0.68, seed), want)

    def test_pattern_selection_uses_density_state_plus_gamma(self):
        expected = [(11, 2), (8, 3), (2, 1), (3, 2), (3, 0), (2, 0)]
        seeds = [0x45E6B6AB, 0x5C56AC29, 0xF203D87D,
                 0xE5BD5CFC, 0x2DB92803, 0xEB9AE45F]
        for seed, pair in zip(seeds, expected):
            self.assertEqual(select_pattern(seed, 0.68, -1), pair)

    def test_selected_pattern_strings_match_frozen_bank(self):
        expected = [
            (11, 2, ("X-x--x---Xx--x-x", "X--x-x-xX---x--x")),
            (8, 3, ("Xx-x-x-xx-Xx-x-x", "X-x-xxx-Xx-x-xx-")),
            (2, 1, ("X---x-x--x--Xx--", "X-x--x---Xx-x---")),
            (3, 2, ("X-xx-x-xx-Xx-x-x", "X-x-xxx-X-x-xx-x")),
            (3, 0, ("X-x-xx-xX-x-x-xx", "X-xx-x-xX-xx-x-x")),
            (2, 0, ("X--x--x-X---x-x-", "X-x---x-X--x--xx")),
        ]
        seeds = [0x45E6B6AB, 0x5C56AC29, 0xF203D87D,
                 0xE5BD5CFC, 0x2DB92803, 0xEB9AE45F]
        for seed, want in zip(seeds, expected):
            pid, idx = select_pattern(seed, 0.68, -1)
            self.assertEqual((pid, idx, PATTERN_BANK[pid][idx]), want)

    def test_explicit_profile_selector_is_modulo_matching_records(self):
        # request+0x10 >= 0 selects index directly in the four matching
        # records; the engine does not consume another random draw here.
        self.assertEqual(select_pattern(0x45E6B6AB, 0.68, 0), (11, 0))
        self.assertEqual(select_pattern(0x45E6B6AB, 0.68, 1), (11, 1))
        self.assertEqual(select_pattern(0x45E6B6AB, 0.68, 4), (11, 0))

    def test_density_boundaries(self):
        self.assertEqual(density_profile(0.349999, 0), 1)
        self.assertIn(density_profile(0.35, 0), (2, 3, 7, 8, 11, 12))
        self.assertIn(density_profile(0.72, 0), (2, 3, 7, 8, 11, 12))
        self.assertIn(density_profile(0.720001, 0), (3, 4, 6, 7, 11))

    def test_timing_grid_snap(self):
        self.assertEqual(snap_grid(0.50), 0.50)
        self.assertEqual(snap_grid(1.00), 1.00)
        self.assertEqual(snap_grid(0.25), 0.25)
        self.assertEqual(snap_grid(0.125), 0.125)
        self.assertEqual(snap_grid(0.24), 0.25)
        self.assertEqual(snap_grid(0.13), 0.125)
        self.assertEqual(snap_grid(3.0), 1.0)

    def test_pattern_parser_flags_and_positions(self):
        events = parse_pattern("O-Y--Xo---------", 0.25)
        self.assertEqual([round(x.onset, 6) for x in events], [0.0, 0.5, 1.25, 1.5])
        self.assertEqual(events[0], PatternEvent(0.0, 0, True, True))
        self.assertEqual(events[1], PatternEvent(0.5, 2, False, False))
        self.assertTrue(events[2].strong)
        self.assertFalse(events[2].accent)
        self.assertFalse(events[3].strong)
        self.assertTrue(events[3].accent)

    def test_pattern_parser_accepts_y_without_strong_or_accent_flags(self):
        events = parse_pattern("Y---------------", 0.25)
        self.assertEqual(len(events), 1)
        self.assertEqual(events[0], PatternEvent(0.0, 0, False, False))

    @REQUIRES_EVIDENCE
    def test_capture_metadata_is_consistent_with_model_inputs(self):
        rows = [json.loads(x) for x in CAPTURE.read_text().splitlines()]
        self.assertGreaterEqual(len(rows), 6)
        for row in rows[:6]:
            style = bytes.fromhex(row["style_raw"])
            seed = struct.unpack_from("<I", style, 0x4C)[0]
            density = struct.unpack_from("<f", style, 0x20)[0]
            pid, idx = select_pattern(seed, density, -1)
            self.assertIn(pid, PATTERN_BANK)
            self.assertEqual(len(PATTERN_BANK[pid]), 4)
            self.assertGreaterEqual(idx, 0)
            self.assertLess(idx, 4)

    def test_scale_table_has_67_live_sets_and_unused_zero_slot(self):
        from riffer_bass_hooks_pattern import SCALE_SETS
        self.assertEqual(len(SCALE_SETS), 67)
        self.assertEqual(SCALE_SETS[1], tuple(range(12)))
        self.assertEqual(SCALE_SETS[4], (0, 2, 3, 5, 7, 8, 10))
        self.assertEqual(SCALE_SETS[67], (0, 3, 5, 7, 8, 9, 10))
        for vals in SCALE_SETS.values():
            self.assertEqual(tuple(sorted(set(vals))), vals)
            self.assertTrue(all(0 <= x <= 11 for x in vals))

    def test_scale_index_normalization(self):
        from riffer_bass_hooks_pattern import normalize_scale_index
        self.assertEqual(normalize_scale_index(1), 1)
        self.assertEqual(normalize_scale_index(67), 67)
        self.assertEqual(normalize_scale_index(0), 1)
        self.assertEqual(normalize_scale_index(-5), 1)
        self.assertEqual(normalize_scale_index(68), 1)
        self.assertEqual(normalize_scale_index(999), 1)

    def test_pitch_pool_is_range_bounded_and_relative_to_high(self):
        from riffer_bass_hooks_pattern import SCALE_SETS, pitch_pool
        got = pitch_pool(27, 59, 4)
        expected = [n for n in range(27, 60) if ((n - 59) % 12) in SCALE_SETS[4]]
        self.assertEqual(got, expected)
        self.assertEqual(got[0], 28)
        self.assertEqual(got[-1], 59)

    def test_base_note_uses_zero_degree_nearest_to_30_percent_target(self):
        from riffer_bass_hooks_pattern import choose_base_note, pitch_pool
        pool = pitch_pool(27, 59, 4)
        root_candidates = [n for n in pool if (n - 59) % 12 == 0]
        target = 27 + (59 - 27) * 0.3
        expected = min(root_candidates, key=lambda n: (abs(n - target), root_candidates.index(n)))
        self.assertEqual(choose_base_note(pool, 27, 59), expected)


if __name__ == "__main__":
    unittest.main(verbosity=2)
