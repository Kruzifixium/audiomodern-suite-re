import json
import os
import struct
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent / "models"))
from riffer_pitch_candidates import PITCH_CANDIDATES, pitch_candidates
from riffer_ui_config_model import SCALE_CLASS, SCALE_DEFAULT, scale_class


class PitchCandidateTableTests(unittest.TestCase):
    def test_all_ten_pristine_binary_tables(self):
        self.assertEqual(len(PITCH_CANDIDATES), 10)
        self.assertEqual(PITCH_CANDIDATES, (
            (0, 2, 4, 5, 7, 9, 11),
            (0, 2, 3, 5, 7, 8, 10),
            (0, 2, 3, 5, 7, 8, 11),
            (0, 2, 3, 5, 7, 9, 11),
            (0, 2, 3, 5, 7, 9, 10),
            (0, 1, 3, 5, 7, 8, 10),
            (0, 2, 4, 5, 7, 9, 10),
            (0, 3, 5, 7, 10),
            (0, 3, 5, 6, 7, 10),
            tuple(range(12)),
        ))

    def test_tables_are_ordered_unique_integer_offsets_in_one_octave(self):
        for table in PITCH_CANDIDATES:
            self.assertTrue(table)
            self.assertEqual(tuple(sorted(set(table))), table)
            self.assertTrue(all(isinstance(value, int) and 0 <= value < 12 for value in table))

    def test_ui_scale_class_mapping_resolves_to_candidate_tables(self):
        self.assertEqual([scale_class(i) for i in range(2, 14)], SCALE_CLASS)
        self.assertEqual(scale_class(1), SCALE_DEFAULT)
        for selector in set(SCALE_CLASS + [SCALE_DEFAULT]):
            self.assertEqual(pitch_candidates(selector), PITCH_CANDIDATES[selector])

    def test_out_of_range_selectors_follow_native_default_case(self):
        for selector in (-1, 10, 0xFFFFFFFF, 1000):
            self.assertEqual(pitch_candidates(selector), PITCH_CANDIDATES[1])

    def test_native_runtime_matrices_use_captured_scale_class(self):
        evidence = os.environ.get("RIFFER_EVIDENCE_DIR")
        if not evidence:
            self.skipTest("native runtime evidence is external; set RIFFER_EVIDENCE_DIR")
        root = Path(evidence)
        expected = {"event_shaper_matrix.jsonl": 192, "event_shaper_gate.jsonl": 175}
        for name, count in expected.items():
            rows = []
            with (root / name).open(encoding="utf-8") as fh:
                for line in fh:
                    if line.strip():
                        row = json.loads(line)
                        if "cfg" in row:
                            rows.append(row)
            self.assertEqual(len(rows), count, name)
            selectors = {struct.unpack_from("<i", bytes.fromhex(row["cfg"]), 4)[0] for row in rows}
            self.assertEqual(selectors, {1}, name)
            self.assertEqual(pitch_candidates(1), PITCH_CANDIDATES[1])

    def test_valid_selector_preserves_case(self):
        for selector, table in enumerate(PITCH_CANDIDATES):
            self.assertIs(pitch_candidates(selector), table)


if __name__ == "__main__":
    unittest.main()
