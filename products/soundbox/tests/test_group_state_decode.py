from __future__ import annotations

import os
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parents[1] / "models"))
from group_state_decode import (  # noqa: E402
    CUSTOM_B64_ALPHABET,
    decode_group_state,
    encode_group_state,
    load_group_states,
    variable_offsets,
)


SPECTRA_PACK_AMX = os.environ.get("SOUNDBOX_PACK_AMX")
SOUNDBOX_GROUP_FIXTURE = os.environ.get("SOUNDBOX_GROUP_FIXTURE")
SPECTRA_VARIABLE_OFFSETS = (
    2,
    6,
    7,
    9,
    *range(11, 28),
    *range(36, 42),
    44,
)


class GroupStateCodecTests(unittest.TestCase):
    def test_roundtrip_extreme_first_and_last_bytes(self) -> None:
        for first in (0x00, 0xFF):
            for last in (0x00, 0xFF):
                raw = bytes([first]) + bytes(75) + bytes([last])
                encoded = encode_group_state(raw)
                self.assertEqual(len(encoded), 103)
                self.assertEqual(decode_group_state(encoded), raw)

    def test_rejects_bad_lengths_alphabet_and_padding(self) -> None:
        for malformed in ("", "A" * 102, "A" * 104, "!" + "A" * 102):
            with self.subTest(malformed=malformed[:8]):
                with self.assertRaises(ValueError):
                    decode_group_state(malformed)

        zero_state_tail = CUSTOM_B64_ALPHABET.index(encode_group_state(bytes(77))[-1])
        self.assertEqual(zero_state_tail & 0x03, 0)
        for bad_low_bits in (1, 2, 3):
            malformed_tail = CUSTOM_B64_ALPHABET[zero_state_tail | bad_low_bits]
            with self.subTest(bad_low_bits=bad_low_bits):
                with self.assertRaisesRegex(ValueError, "padding bits"):
                    decode_group_state("A" * 102 + malformed_tail)

    @unittest.skipUnless(SOUNDBOX_GROUP_FIXTURE, "set SOUNDBOX_GROUP_FIXTURE to an external .sbgrp fixture")
    def test_standalone_group_file_roundtrips(self) -> None:
        group_file = Path(SOUNDBOX_GROUP_FIXTURE)
        states = load_group_states(group_file)
        self.assertEqual(len(states), 1)
        self.assertEqual(states[0].group_name, "SOL_Aqua")
        self.assertIsNone(states[0].sample_index)
        self.assertEqual(len(states[0].decoded), 77)
        self.assertEqual(encode_group_state(states[0].decoded), states[0].text)

    @unittest.skipUnless(SPECTRA_PACK_AMX, "set SOUNDBOX_PACK_AMX to the external Spectra pack.amx")
    def test_spectra_58_group_corpus_roundtrips_and_matches_sparse_offsets(self) -> None:
        states = load_group_states(SPECTRA_PACK_AMX)
        self.assertEqual(len(states), 58)
        self.assertEqual(len({state.group_name for state in states}), 58)
        self.assertEqual({len(state.text) for state in states}, {103})
        self.assertEqual({len(state.decoded) for state in states}, {77})
        for state in states:
            with self.subTest(group=state.group_name):
                self.assertEqual(encode_group_state(state.decoded), state.text)
                self.assertEqual(decode_group_state(state.text), state.decoded)
        self.assertEqual(variable_offsets(states), SPECTRA_VARIABLE_OFFSETS)


if __name__ == "__main__":
    unittest.main()
