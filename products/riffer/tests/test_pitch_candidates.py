import json
import os
import struct
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent / "models"))
from riffer_pitch_candidates import PITCH_CANDIDATES, generated_pitch, pitch_candidates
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
            events = 0
            for row in rows:
                cfg = bytes.fromhex(row["cfg"])
                desc = bytes.fromhex(row["desc"])
                root_note, scale_class, low, high, mode = struct.unpack_from("<5i", cfg)
                degree, octave = struct.unpack_from("<ii", desc)
                expected_pitch = generated_pitch(
                    root=root_note, scale_class=scale_class, low=low, high=high,
                    mode=mode, degree=degree, octave=octave,
                    previous_pitch=row["prev"],
                )
                for event_hex in row["events"]:
                    self.assertEqual(struct.unpack_from("<i", bytes.fromhex(event_hex))[0], expected_pitch,
                                     f"{name} call={row['call']} row={row['row']}")
                    events += 1
            self.assertEqual(events, 232 if name == "event_shaper_matrix.jsonl" else 261, name)

    def test_pitch_formula_matches_runtime_for_all_ten_scale_classes(self):
        evidence = os.environ.get("RIFFER_EVIDENCE_DIR")
        if not evidence:
            self.skipTest("native runtime evidence is external; set RIFFER_EVIDENCE_DIR")
        path = Path(evidence) / "pitch_scale_runtime_20261206.jsonl"
        rows = []
        with path.open(encoding="utf-8") as fh:
            for line in fh:
                if line.strip():
                    row = json.loads(line)
                    if "cfg" in row:
                        rows.append(row)
        self.assertEqual(len(rows), 120)
        counts = {selector: 0 for selector in range(10)}
        events = 0
        for row in rows:
            cfg = bytes.fromhex(row["cfg"])
            desc = bytes.fromhex(row["desc"])
            root_note, selector, low, high, mode = struct.unpack_from("<5i", cfg)
            degree, octave = struct.unpack_from("<ii", desc)
            self.assertIn(selector, counts)
            counts[selector] += 1
            expected_pitch = generated_pitch(
                root=root_note, scale_class=selector, low=low, high=high,
                mode=mode, degree=degree, octave=octave,
                previous_pitch=row["prev"],
            )
            for event_hex in row["events"]:
                self.assertEqual(
                    struct.unpack_from("<i", bytes.fromhex(event_hex))[0],
                    expected_pitch, f"call={row['call']} scale_class={selector}",
                )
                events += 1
        self.assertEqual(counts, {selector: 12 for selector in range(10)})
        self.assertEqual(events, 120)
    def test_negative_degree_uses_floor_division_and_positive_pitch_class(self):
        self.assertEqual(generated_pitch(
            root=60, scale_class=1, low=0, high=127, mode=0,
            degree=-1, octave=0, previous_pitch=60,
        ), 58)

    def test_out_of_range_candidate_uses_nearest_matching_class_to_mode_center(self):
        self.assertEqual(generated_pitch(
            root=60, scale_class=1, low=50, high=68, mode=1,
            degree=3, octave=1, previous_pitch=67,
        ), 53)

    def test_mode_center_ties_keep_lower_note(self):
        self.assertEqual(generated_pitch(
            root=60, scale_class=1, low=48, high=72, mode=0,
            degree=0, octave=2, previous_pitch=48,
        ), 48)

    def test_previous_pitch_jump_is_corrected_by_octaves_within_range(self):
        self.assertEqual(generated_pitch(
            root=60, scale_class=1, low=43, high=91, mode=3,
            degree=0, octave=-1, previous_pitch=77,
        ), 60)

    def test_rejects_inverted_note_range(self):
        with self.assertRaises(ValueError):
            generated_pitch(
                root=60, scale_class=1, low=70, high=50, mode=0,
                degree=0, octave=0, previous_pitch=60,
            )

    def test_valid_selector_preserves_case(self):
        for selector, table in enumerate(PITCH_CANDIDATES):
            self.assertIs(pitch_candidates(selector), table)


if __name__ == "__main__":
    unittest.main()
