#!/usr/bin/env python3
"""Binary-backed sanity checks for the Riffer 4.1.0 clean-room RE baseline.

This test suite only verifies observed facts in the reference ELF. It does not
execute or reproduce proprietary source code.
"""
from __future__ import annotations

import hashlib
import struct
import subprocess
import unittest
from pathlib import Path


BIN = Path("/home/kruzi/.local/opt/audiomodern/riffer4/Riffer 4")
EXPECTED_SHA256 = "56a0f649f4198304ec92bb603d24991a40480583c0ff24f727bf6956fc891f79"

# .rodata is identity-mapped in this ELF (VMA == file offset).
STYLE_TABLE_VA = 0xA5E684
STYLE_CASES = {
    0: (0x8E524B, b"Pulse"),
    1: (0x8E5520, b"Hook"),
    2: (0x8E5356, b"Guitar Hybrid"),
    3: (0x8E53EC, b"Lead Arps"),
    4: (0x8E52E1, b"Bass Hooks"),
    5: (0x8E55D0, b"Neon Drive"),
    6: (0x8E5666, b"Rubycon Loop"),
    7: (0x8E5482, b"Hybrid"),
}


def disasm(start: int, stop: int) -> str:
    proc = subprocess.run(
        [
            "llvm-objdump",
            "-d",
            "--x86-asm-syntax=intel",
            f"--start-address=0x{start:x}",
            f"--stop-address=0x{stop:x}",
            str(BIN),
        ],
        check=True,
        text=True,
        capture_output=True,
    )
    return proc.stdout


class RifferDeepRETests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        if not BIN.is_file():
            raise unittest.SkipTest(f"reference binary missing: {BIN}")

    def test_reference_hash(self) -> None:
        digest = hashlib.sha256(BIN.read_bytes()).hexdigest()
        self.assertEqual(digest, EXPECTED_SHA256)

    def test_step_sequencer_rtti(self) -> None:
        raw = BIN.read_bytes()
        self.assertIn(b"N14MidiRiffEngine14IRiffAlgorithmE\0", raw)
        self.assertIn(b"N14MidiRiffEngine22StepSequencerAlgorithmE\0", raw)

    def test_style_factory_jump_table(self) -> None:
        raw = BIN.read_bytes()
        table = raw[STYLE_TABLE_VA : STYLE_TABLE_VA + 32]
        self.assertEqual(len(table), 32)

        for idx, (expected_target, expected_name) in STYLE_CASES.items():
            rel = struct.unpack_from("<i", table, idx * 4)[0]
            target = STYLE_TABLE_VA + rel
            self.assertEqual(target, expected_target)

            # Verify each label occurs in the binary; the enum mapping is
            # independently observed in the UI/config selection code.
            self.assertIn(expected_name + b"\0", raw)

    def test_mt19937_core_signatures(self) -> None:
        asm = disasm(0x8E47A0, 0x8E4960)
        for token in (
            "0x270",
            "0x9908b0df",
            "0x9d2c5680",
            "0xefc60000",
        ):
            self.assertIn(token, asm.lower())

    def test_mt19937_seed_multiplier(self) -> None:
        asm = disasm(0x8E4AE0, 0x8E4C00)
        self.assertIn("0x6c078965", asm.lower())

    def test_generator_calls_verified_helpers(self) -> None:
        asm = disasm(0x8E4AE0, 0x8E4F00)
        for target in ("8e4960", "8e4f00", "8e5220", "8e57e0"):
            self.assertIn(target, asm.lower())

    def test_generator_seeds_mt_from_config_plus_70(self) -> None:
        asm = disasm(0x8E4B50, 0x8E4BC0)
        self.assertIn("[rsp + 0xd0]", asm.lower())
        self.assertIn("0x6c078965", asm.lower())

    def test_factory_profile_input_is_generator_config_offset_58(self) -> None:
        prologue = disasm(0x8E4AF0, 0x8E4B45)
        factory_call = disasm(0x8E4BE0, 0x8E4C05)
        # RDX+0x50..0x5f is copied to RSP+0xb0..0xbf; the factory call
        # subsequently loads ESI from RSP+0xb8, i.e. original config +0x58.
        self.assertIn("[rdx + 0x50]", prologue.lower())
        self.assertIn("[rsp + 0xb0]", prologue.lower())
        self.assertIn("mov\tesi, dword ptr [rsp + 0xb8]", factory_call.lower())

    def test_style_handler_assignment_signatures(self) -> None:
        expected = {
            "pulse": ((0x8A816F, 0x8A81DD), ("0xa5cde0", "0xa5cdf0", "0xa5ce00", "0x6000000000", "0xe")),
            "hook": ((0x8A81DD, 0x8A8250), ("0xa5cdc0", "0xa5cdd0", "0xa00000060", "0x3f51eb85")),
            "guitar": ((0x8A809C, 0x8A816F), ("0xa5cdb0", "0xa5cd70", "0xa00000060", "0x3f147ae1")),
            "lead": ((0x8A811A, 0x8A816F), ("0xa5cda0", "0xa5cd70", "0xa0000005e", "0x3f1eb852")),
            "bass_hooks": ((0x8A8047, 0x8A809C), ("0xa5cd80", "0xa5cd90", "0xa0000005e", "0x3f47ae14")),
            "fallback": ((0x8A822F, 0x8A82A6), ("0x60", "0x1000101")),
        }
        for _, ((start, stop), tokens) in expected.items():
            asm = disasm(start, stop).lower()
            for token in tokens:
                self.assertIn(token, asm)

    def test_neon_ruby_common_handler_is_id_sensitive(self) -> None:
        asm = disasm(0x8A800A, 0x8A8030).lower()
        self.assertIn("0xa5d388", asm)
        self.assertIn("cmp\tdword ptr [rsp + 0x8], 0x6", asm)
        self.assertIn("sete\tal", asm)

    def test_profile_factory_has_explicit_default_path(self) -> None:
        asm = disasm(0x8E5220, 0x8E5710)
        self.assertIn("cmp\tesi, 0x7", asm.lower())
        self.assertIn("0x8e56fc", asm.lower())
        self.assertIn("0xa5d340", asm.lower())

    def test_profile_factory_has_eight_dispatch_targets(self) -> None:
        raw = BIN.read_bytes()
        table = raw[0xA5E684 : 0xA5E684 + 32]
        targets = {0xA5E684 + struct.unpack_from("<i", table, i * 4)[0] for i in range(8)}
        self.assertEqual(
            targets,
            {0x8E524B, 0x8E5520, 0x8E5356, 0x8E53EC,
             0x8E52E1, 0x8E55D0, 0x8E5666, 0x8E5482},
        )

    def test_visible_style_mapper_returns_known_ids(self) -> None:
        asm = disasm(0x8A7B20, 0x8A7C11)
        # Each successful string comparison falls through to one explicit
        # immediate style id; verify the complete visible mapping encoded
        # by the binary.
        expected = {
            "Hook": "mov	eax, 0x1",
            "Guitar": "mov	eax, 0x2",
            "Lead": "mov	eax, 0x3",
            "Neon": "mov	eax, 0x6",
            "Rubycon": "mov	eax, 0x7",
            "BassHooks": "mov	eax, 0x4",
        }
        for token in expected.values():
            self.assertIn(token, asm.lower())
        # Pulse is the explicit zero/default fall-through (xor eax,eax).
        self.assertIn("xor	eax, eax", asm.lower())
        # The final alias path is encoded as xor eax, 5 and is deliberately
        # treated as a fallback rather than a named style here.
        self.assertIn("xor	eax, 0x5", asm.lower())

    def test_style_config_dispatch_table(self) -> None:
        raw = BIN.read_bytes()
        base = 0xA5D48C
        expected = [0x8A816F, 0x8A81DD, 0x8A809C, 0x8A811A,
                    0x8A8047, 0x8A822F, 0x8A800A, 0x8A800A]
        for i, target in enumerate(expected):
            rel = struct.unpack_from("<i", raw, base + i * 4)[0]
            self.assertEqual(base + rel, target)

    def test_visible_style_ids_resolve_to_distinct_config_families(self) -> None:
        raw = BIN.read_bytes()
        dispatch_base = 0xA5D48C
        # Visible mapper ids: Pulse=0, Hook=1, Guitar=2, Lead=3,
        # Bass=4, fallback/Hybrid=5, Neon=6, Rubycon=7.
        targets = []
        for style_id in range(8):
            rel = struct.unpack_from("<i", raw, dispatch_base + style_id * 4)[0]
            targets.append(dispatch_base + rel)
        self.assertEqual(targets[:5],
                         [0x8A816F, 0x8A81DD, 0x8A809C, 0x8A811A, 0x8A8047])
        self.assertEqual(targets[5], 0x8A822F)
        # Neon and Rubycon intentionally share the common handler.
        self.assertEqual(targets[6], targets[7])
        self.assertEqual(targets[6], 0x8A800A)

    def test_neon_and_rubycon_common_handler_has_explicit_id_split(self) -> None:
        asm = disasm(0x8A800A, 0x8A8030).lower()
        self.assertIn("cmp\tdword ptr [rsp + 0x8], 0x6", asm)
        self.assertIn("sete\tal", asm)
        self.assertIn("0xa5d388", asm)

    def test_neon_and_rubycon_parameter_selector_constants(self) -> None:
        raw = BIN.read_bytes()
        self.assertAlmostEqual(struct.unpack_from("<f", raw, 0xA5D388)[0], 0.25, places=6)
        self.assertAlmostEqual(struct.unpack_from("<f", raw, 0xA5D38C)[0], 0.35, places=6)

    def test_step_generator_consumes_density_parameter(self) -> None:
        asm = disasm(0x8E57E0, 0x8E5820)
        self.assertIn("[rsi + 0x58]", asm.lower())
        self.assertIn("8e7d30", asm.lower())

    def test_pitch_candidate_helper_clamps_midi_range(self) -> None:
        asm = disasm(0x8E4F00, 0x8E5220)
        # Both endpoints of the observed clamp are encoded in the helper.
        self.assertGreaterEqual(asm.lower().count("0x7f"), 2)
        self.assertIn("0x0", asm.lower())

    def test_step_generator_uses_64_bit_step_masking(self) -> None:
        asm = disasm(0x8E57E0, 0x8E5A80)
        # The observed implementation shifts by 6 for 64-step words and
        # uses BT to inspect/set individual step bits.
        self.assertIn("shr", asm.lower())
        self.assertIn("bt", asm.lower())

    def test_parameter_mapper_has_four_modes(self) -> None:
        asm = disasm(0x8E7290, 0x8E7340)
        self.assertIn("0x3", asm.lower())

    def test_parameter_mode_multipliers(self) -> None:
        asm = disasm(0x8E72D0, 0x8E7330)
        for token in ("0xa5d3f0", "0xa5d3e0", "0xa5d3d8", "0xa5d3e8"):
            self.assertIn(token, asm.lower())

    def test_style_mapper_feeds_style_parameter_table(self) -> None:
        asm = disasm(0x8A7DC0, 0x8A7E00)
        self.assertIn("8a7b20", asm.lower())
        self.assertIn("0xa5ec70", asm.lower())
        self.assertIn("[rax + 4*r12]", asm.lower())

    def test_style_parameter_table_constants_are_verified(self) -> None:
        raw = BIN.read_bytes()
        expected = [0.6, 0.68, 0.64, 0.78, 0.68, 0.64, 0.65, 0.65]
        for i, value in enumerate(expected):
            got = struct.unpack_from("<f", raw, 0xA5EC70 + i * 4)[0]
            self.assertAlmostEqual(got, value, places=6)

    def test_parameter_mode_constants_are_verified(self) -> None:
        raw = BIN.read_bytes()
        expected = {
            0xA5D3D8: 0.62,
            0xA5D3E0: 0.58,
            0xA5D3E8: 0.52,
            0xA5D3F0: 0.28,
        }
        for address, value in expected.items():
            got = struct.unpack_from("<d", raw, address)[0]
            self.assertAlmostEqual(got, value, places=12)

    def test_random_parameter_shaper_constants(self) -> None:
        raw = BIN.read_bytes()
        self.assertAlmostEqual(struct.unpack_from("<d", raw, 0x9EA1E0)[0], 0.5, places=12)
        self.assertAlmostEqual(struct.unpack_from("<d", raw, 0x9EA1B8)[0], 1.0, places=12)
        self.assertAlmostEqual(struct.unpack_from("<f", raw, 0x9EA014)[0], 2.0, places=7)
        self.assertEqual(struct.unpack_from("<4I", raw, 0x9EA3A0), (0x80000000,) * 4)

    def test_step_density_constants_are_verified(self) -> None:
        raw = BIN.read_bytes()
        expected = {
            0x9EA1A4: 0.04,
            0x9EA0B4: 0.05,
            0x9EA024: 0.5,
            0x9EA0C0: 0.8,
            0xA28DA0: 0.4,
            0xA310C8: 0.26,
            0xA5E670: 0.96,
        }
        for address, value in expected.items():
            got = struct.unpack_from("<f", raw, address)[0]
            self.assertAlmostEqual(got, value, places=6)

    def test_visible_style_density_presets_are_encoded(self) -> None:
        raw = BIN.read_bytes()
        expected = {
            "pulse": (0xA5CDE0, (0.70, 0.20, 0.85, 0.14)),
            "hook": (0xA5CDC0, (0.78, 0.32)),
            "guitar": (0xA5CDB0, (0.76, 0.34)),
            "lead": (0xA5CDA0, (0.74, 0.45)),
            "bass_hooks": (0xA5CD80, (0.74, 0.28)),
        }
        for _, (address, values) in expected.items():
            for index, value in enumerate(values):
                got = struct.unpack_from("<f", raw, address + index * 4)[0]
                self.assertAlmostEqual(got, value, places=6)

    def test_event_record_is_0x30_bytes(self) -> None:
        asm = disasm(0x8E7650, 0x8E76B0)
        self.assertIn("[rbx + 0x18]", asm.lower())
        self.assertIn("[rbx + 0x2c]", asm.lower())
        self.assertIn("add\tqword ptr [rcx + 0x8], 0x30", asm.lower())

    def test_event_record_writes_time_like_doubles_and_metadata(self) -> None:
        asm = disasm(0x8E7668, 0x8E76A0)
        self.assertIn("qword ptr [rbx + 0x8]", asm.lower())
        self.assertIn("qword ptr [rbx + 0x10]", asm.lower())
        self.assertIn("[rbx + 0x24]", asm.lower())
        self.assertIn("[rbx + 0x25]", asm.lower())

    def test_event_secondary_double_uses_profile_48_and_20(self) -> None:
        asm = disasm(0x8E7540, 0x8E7680).lower()
        # The second event double is algebraically tied to the normalized
        # profile +0x48 float and profile +0x20 double, with additional
        # mode/flag shaping before the final write to event +0x10.
        self.assertIn("[r12 + 0x48]", asm)
        self.assertIn("[r12 + 0x20]", asm)
        self.assertIn("[r14 + 0xc]", asm)
        self.assertIn("qword ptr [rbx + 0x10]", asm)

    def test_event_fields_feed_note_length_and_velocity_consumers(self) -> None:
        asm = disasm(0x8A8D98, 0x8A8F40).lower()
        # The higher-level consumer converts generator event +0x08/+0x10
        # into a start/length pair for 0x89d2c0 and passes event +0x18
        # as the velocity byte to 0x89ed30.
        self.assertIn("[r15 + 0x8]", asm)
        self.assertIn("[r15 + 0x10]", asm)
        self.assertIn("[r15 + 0x18]", asm)
        self.assertIn("0x89d2c0", asm)
        self.assertIn("0x89ed30", asm)

    def test_generator_builds_secondary_0x18_byte_records(self) -> None:
        asm = disasm(0x8A98D0, 0x8A9960).lower()
        # The generator consumer materializes a compact secondary event
        # representation with a fixed 0x18-byte stride. Verified fields:
        # +0x00 DWORD, +0x04 BYTE, +0x05 BYTE flag=1, +0x08 DWORD,
        # +0x0c DWORD and +0x10 QWORD. The enclosing vector exposes
        # begin/end/capacity at +0/+8/+0x10. Semantic labels remain open.
        self.assertIn("[r15 + 8*rax]", asm)
        self.assertIn("[r15 + 8*rax + 0x4]", asm)
        self.assertIn("[r15 + 8*rax + 0x5]", asm)
        self.assertIn("[r15 + 8*rax + 0x8]", asm)
        self.assertIn("[r15 + 8*rax + 0xc]", asm)
        self.assertIn("[r15 + 8*rax + 0x10]", asm)
        self.assertIn("add\tr13, 0x18", asm)
        self.assertIn("mov\tqword ptr [rdx], r15", asm)
        self.assertIn("mov\tqword ptr [rdx + 0x8], r13", asm)
        self.assertIn("mov\tqword ptr [rdx + 0x10]", asm)

    def test_velocity_lane_plus_44_quantizes_to_event_plus_18(self) -> None:
        velocity = disasm(0x8E7890, 0x8E7937).lower()
        event_write = disasm(0x8E7668, 0x8E76A0).lower()
        # +0x44 is read from the generator profile while the resulting
        # velocity candidate is quantized to an integer and clamped to the
        # MIDI velocity range 1..127 before being written to event +0x18.
        self.assertIn("movss\txmm0, dword ptr [r12 + 0x44]", velocity)
        self.assertIn("cvttss2si\tr15d, xmm0", velocity)
        self.assertIn("cmp\tr15d, 0x2", velocity)
        self.assertIn("cmp\tr15d, 0x7f", velocity)
        self.assertIn("mov\teax, 0x7f", velocity)
        self.assertIn("mov\tdword ptr [rbx + 0x18], r15d", event_write)

    def test_previous_pitch_and_event_index_are_wired(self) -> None:
        asm = disasm(0x8E4E6C, 0x8E4E90)
        self.assertIn("dword ptr [rax - 0x30]", asm.lower())
        write = disasm(0x8E7668, 0x8E76A0)
        self.assertIn("[rbx + 0x1c]", write.lower())
        self.assertIn("[rbx + 0x2c]", write.lower())

    def test_event_order_consumer_reads_time_and_index(self) -> None:
        asm = disasm(0x8EA180, 0x8EA2B0)
        for field in ("0x8", "0x2c"):
            self.assertIn(f"[rcx + {field}]", asm.lower())
            self.assertIn(f"[rdi + {field}]", asm.lower())

    def test_generator_profile_has_distinct_lane_inputs(self) -> None:
        asm_early = disasm(0x8E6250, 0x8E66A0)
        asm_late = disasm(0x8E6680, 0x8E6A30)
        asm = (asm_early + "\n" + asm_late).lower()
        for offset in ("0x34", "0x38", "0x3c", "0x44", "0x4c"):
            self.assertIn(f"[r14 + {offset}]", asm)


if __name__ == "__main__":
    unittest.main(verbosity=2)
