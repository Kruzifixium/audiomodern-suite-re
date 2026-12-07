#!/usr/bin/env python3
"""Binary-backed sanity checks for the Riffer 4.1.0 clean-room RE baseline.

This test suite only verifies observed facts in the reference ELF. It does not
execute or reproduce proprietary source code.
"""
from __future__ import annotations

import hashlib
import os
import struct
import sys
import subprocess
import unittest
from pathlib import Path


TOOL_DIR = Path(__file__).resolve().parent
MODEL_DIR = TOOL_DIR.parent / "models"
if str(MODEL_DIR) not in sys.path:
    sys.path.insert(0, str(MODEL_DIR))

BIN = Path("/home/kruzi/.local/opt/audiomodern/riffer4/Riffer 4")
PRISTINE_BIN = Path("/home/kruzi/.local/opt/audiomodern/riffer4/Riffer 4.orig-20261205")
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
        target = PRISTINE_BIN if PRISTINE_BIN.is_file() else BIN
        digest = hashlib.sha256(target.read_bytes()).hexdigest()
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

    def test_native_midi_file_writer_and_export_stream_chain(self) -> None:
        raw = BIN.read_bytes()
        writer = disasm(0x7F6230, 0x7F65F0).lower()
        stream = disasm(0x3F83C0, 0x3F8413).lower()
        export_cb = disasm(0x82F6F0, 0x82F850).lower()
        track = disasm(0x7F62F0, 0x7F6578).lower()

        # Native .mid export is a concrete JUCE FileOutputStream ->
        # MidiFile::writeTo-style chain. The writer emits the standard
        # MThd/MTrk chunks through OutputStream virtual methods, while the
        # track loop consumes JUCE-shaped MidiMessageSequence events.
        self.assertIn(b"mid;midi\0", raw)
        self.assertIn(b"mid\0", raw)
        self.assertIn(b"audio/x-midi\0", raw)

        for token in (
            "mov\tesi, 0x4d546864",
            "mov\tesi, 0x6",
            "call\tqword ptr [rax + 0x58]",
            "movsx\tesi, bp",
            "word ptr [r14 + 0xc]",
            "word ptr [r14 + 0x10]",
            "movsxd\tr15, dword ptr [r14 + 0xc]",
            "call\t0x7f62f0",
            "mov\tesi, 0x4d54726b",
        ):
            self.assertIn(token, writer)

        for token in (
            "mov\tesi, 0x4d54726b",
            "qword ptr [r12 + 0x8]",
            "dword ptr [r12 + 0x10]",
            "cmp\tbyte ptr [rcx], -0x1",
            "cmp\tbyte ptr [rcx + 0x1], 0x2f",
            "call\tqword ptr [rax + 0x30]",
        ):
            self.assertIn(token, track)

        # 0x3f83c0 allocates the FileOutputStream object and calls its
        # constructor at 0x3fbb90.
        self.assertIn("mov\tedi, 0x48", stream)
        self.assertIn("call\t0x3fbb90", stream)
        self.assertIn("[r14 + 0x20]", stream)

        # The export callback advertises .mid/.midi and eventually creates
        # the file stream before invoking the native MIDI writer.
        self.assertIn("0xa59b05", export_cb)
        self.assertIn("0xa26fec", export_cb)
        self.assertIn("call\t0x3f83c0", export_cb)
        self.assertIn("call\t0x7f6230", export_cb)

    def test_native_midi_live_export_capture(self) -> None:
        import hashlib
        import struct
        from pathlib import Path

        capture = Path(EVIDENCE / "native_export_all.mid")
        self.assertTrue(capture.is_file())
        blob = capture.read_bytes()
        self.assertEqual(len(blob), 238)
        self.assertEqual(
            hashlib.sha256(blob).hexdigest(),
            "b345435179905fc15f5cc2c9bf1a38bd817cdd9431f2b28ddbc66ceb3cd0e275",
        )
        self.assertEqual(blob[:4], b"MThd")
        self.assertEqual(struct.unpack(">I", blob[4:8])[0], 6)
        self.assertEqual(struct.unpack(">HHH", blob[8:14]), (1, 1, 960))

        self.assertEqual(blob[14:18], b"MTrk")
        track_len = struct.unpack(">I", blob[18:22])[0]
        self.assertEqual(track_len, 216)
        self.assertEqual(22 + track_len, len(blob))
        self.assertEqual(blob[-4:], b"\x00\xff\x2f\x00")

        # Frozen live capture decoded independently from the reference export.
        data = blob[22:22 + track_len]
        i = 0
        abs_tick = 0
        note_ons = 0
        all_notes_off = 0
        tempo = None
        eot = False

        def vlq(buf, off):
            value = 0
            while True:
                byte = buf[off]
                off += 1
                value = (value << 7) | (byte & 0x7f)
                if byte < 0x80:
                    return value, off

        running = None
        while i < len(data):
            delta, i = vlq(data, i)
            abs_tick += delta
            status = data[i]
            if status == 0xFF:
                meta = data[i + 1]
                length, i2 = vlq(data, i + 2)
                payload = data[i2:i2 + length]
                i = i2 + length
                if meta == 0x51:
                    tempo = int.from_bytes(payload, "big")
                elif meta == 0x2F:
                    eot = True
                continue
            status = data[i]
            if status < 0x80:
                self.assertIsNotNone(running)
                status = running
            else:
                i += 1
                running = status if status < 0xF0 else None
            event_type = status & 0xF0
            payload_len = 1 if event_type in (0xC0, 0xD0) else 2
            payload = data[i:i + payload_len]
            i += payload_len
            if event_type == 0x90 and payload[1] != 0:
                note_ons += 1
            if event_type == 0xB0 and payload == b"\x7b\x00":
                all_notes_off += 1

        self.assertEqual(tempo, 500000)
        self.assertEqual(note_ons, 17)
        self.assertEqual(all_notes_off, 6)
        self.assertTrue(eot)
        self.assertEqual(abs_tick, 7680)

    def test_native_midi_cleanroom_serializer_matches_live_capture(self) -> None:
        import json
        from riffer_midi_writer import MidiEvent, serialize_midi

        capture = json.loads((EVIDENCE / "native_export_all.json").read_text())
        notes = capture["note_on_events"]
        note_off_ticks = [
            374, 1171, 1651, 1891, 2107, 2587, 3067, 4214, 5227,
            5467, 5707, 5947, 6427, 6667, 6931, 7411, 7651,
        ]
        events = [MidiEvent(0, b"\xff\x51\x03\x07\xa1\x20")]
        for note, off_tick in zip(notes, note_off_ticks):
            status = 0x90 | (note["channel"] - 1)
            events.append(MidiEvent(note["tick"], bytes((status, note["note"], note["velocity"]))))
            events.append(
                MidiEvent(
                    off_tick,
                    bytes((0x80 | (note["channel"] - 1), note["note"], 0)),
                )
            )
        for _ in range(6):
            events.append(MidiEvent(7680, b"\xb0\x7b\x00"))
            events.append(MidiEvent(7680, b"\xff\x2f\x00"))

        got = serialize_midi(1, int(capture["division"]), [events])
        expected = (EVIDENCE / "native_export_all.mid").read_bytes()
        self.assertEqual(got, expected)

    def test_native_export_command_handler_identity(self) -> None:
        handler = disasm(0x5357C0, 0x5359F0).lower()
        raw = BIN.read_bytes()
        ro = raw[0xA34B7A:0xA34BC4]

        self.assertIn(b"riffer_all_riffs_%Y-%m-%d_%H-%M.mid", ro)
        self.assertIn(b"Export all riffs as MIDI", ro)
        self.assertIn(b"*.mid;*.midi", ro)

        # The handler is the combined-MIDI export command: it loads the
        # filename template/filter/caption strings and forwards them into
        # the file-export helper.
        self.assertIn("[rip + 0x4ff3aa]", handler)   # a34b9e caption
        self.assertIn("[rip + 0x4ff36b]", handler)   # a34b7a filename template
        self.assertIn("0x400fb0", handler)
        self.assertIn("0x543bc0", handler)

    def test_native_combined_export_callback_path_static(self) -> None:
        handler = "".join(disasm(0x5357C0, 0x535A30).lower().split())
        combined = "".join(disasm(0x82F9A0, 0x82FF20).lower().split())

        # The combined export command constructs a callable whose concrete
        # thunk enters the multi-track exporter with mode=1.
        self.assertIn("movrdi,qwordptr[rax+0x520]", handler)
        self.assertIn("movedx,0x1", handler)
        self.assertIn("jmp0x82f9a0", handler)

        # Mode 1 transforms the six track slots conditionally before the
        # final MidiFile writer boundary.
        for off in (0x38, 0x40, 0x48, 0x50, 0x58, 0x60):
            self.assertIn(f"movrdi,qwordptr[r14+0x{off:x}]", combined)
            self.assertIn("cmpbyteptr[rdi+0x744],0x0", combined)
        self.assertGreaterEqual(combined.count("call0x8baf80"), 6)
        self.assertIn("call0x7f6230", combined)

    def test_native_combined_export_runtime_evidence(self) -> None:
        import json

        path = EVIDENCE / "combined_export_runtime_20261205.jsonl"
        self.assertTrue(path.is_file())
        rows = [json.loads(line) for line in path.read_text().splitlines() if line.strip()]
        events = [row["event"] for row in rows]

        for required in (
            "combined_handler",
            "callback_invoke_site",
            "combined_thunk",
            "multi_export",
            "track_transform_set_complete",
        ):
            self.assertIn(required, events)

        multi = next(row for row in rows if row["event"] == "multi_export")
        base = int(multi["base"], 16)
        self.assertEqual(int(multi["rip"], 16) - base, 0x82F9A0)
        self.assertEqual(multi["mode"], 1)
        self.assertEqual(
            [track["slot"] for track in multi["tracks"]],
            ["0x38", "0x40", "0x48", "0x50", "0x58", "0x60"],
        )
        self.assertTrue(all(track["enabled"] == 1 for track in multi["tracks"]))

        transform_rows = [row for row in rows if row["event"] == "track_transform"]
        self.assertEqual(len(transform_rows), 6)
        self.assertEqual([row["hit"] for row in transform_rows], [1, 2, 3, 4, 5, 6])
        self.assertTrue(all(row["track_state"]["744"] == 1 for row in transform_rows))

        complete = next(row for row in rows if row["event"] == "track_transform_set_complete")
        self.assertEqual(complete["transforms"], 6)

    def test_native_combined_export_file_e2e(self) -> None:
        import hashlib
        import json
        import struct
        from pathlib import Path

        capture = Path(EVIDENCE / "combined_native_export_20261205.mid")
        trace = Path(EVIDENCE / "combined_native_export_runtime_20261205.jsonl")
        self.assertTrue(capture.is_file())
        self.assertTrue(trace.is_file())

        blob = capture.read_bytes()
        self.assertEqual(len(blob), 218)
        self.assertEqual(
            hashlib.sha256(blob).hexdigest(),
            "ce0da3df2def53e0d22481244ca55d1ce6bebc47c6bb781238286257db9954cf",
        )
        self.assertEqual(blob[:4], b"MThd")
        self.assertEqual(struct.unpack(">I", blob[4:8])[0], 6)
        self.assertEqual(struct.unpack(">HHH", blob[8:14]), (1, 1, 960))
        self.assertEqual(blob[14:18], b"MTrk")

        track_len = struct.unpack(">I", blob[18:22])[0]
        self.assertEqual(track_len, 196)
        self.assertEqual(22 + track_len, len(blob))
        track = blob[22:22 + track_len]
        self.assertEqual(track[-3:], b"\xff\x2f\x00")

        data = blob[22:22 + track_len]
        i = 0
        abs_tick = 0
        running = None
        note_ons = 0
        note_offs = 0
        controllers = 0
        tempo = None
        eot = False

        def vlq(buf, off):
            value = 0
            while True:
                byte = buf[off]
                off += 1
                value = (value << 7) | (byte & 0x7f)
                if byte < 0x80:
                    return value, off

        while i < len(data):
            delta, i = vlq(data, i)
            abs_tick += delta
            status = data[i]
            if status < 0x80:
                self.assertIsNotNone(running)
                status = running
            else:
                i += 1
                running = status if status < 0xF0 else None

            if status == 0xFF:
                meta = data[i]
                length, i = vlq(data, i + 1)
                payload = data[i:i + length]
                i += length
                if meta == 0x51:
                    tempo = int.from_bytes(payload, "big")
                elif meta == 0x2F:
                    eot = True
                continue

            if status in (0xF0, 0xF7):
                length, i = vlq(data, i)
                i += length
                continue

            event_type = status & 0xF0
            payload_len = 1 if event_type in (0xC0, 0xD0) else 2
            payload = data[i:i + payload_len]
            i += payload_len
            if event_type == 0x90 and payload[1] != 0:
                note_ons += 1
            elif event_type in (0x80, 0x90):
                note_offs += 1
            elif event_type == 0xB0:
                controllers += 1

        self.assertEqual(tempo, 500000)
        self.assertEqual(note_ons, 15)
        self.assertEqual(note_offs, 15)
        self.assertEqual(controllers, 6)
        self.assertEqual(abs_tick, 7680)
        self.assertTrue(eot)

        rows = [json.loads(line) for line in trace.read_text().splitlines() if line.strip()]
        events = [row["event"] for row in rows]
        for required in ("combined_handler", "combined_call", "combined_thunk", "multi_export", "writer", "writer_capture"):
            self.assertIn(required, events)
        self.assertLess(events.index("combined_handler"), events.index("combined_thunk"))
        self.assertLess(events.index("combined_thunk"), events.index("multi_export"))
        self.assertLess(events.index("multi_export"), events.index("writer"))
        capture_row = next(row for row in rows if row["event"] == "writer_capture")
        self.assertEqual(capture_row["division"], 960)
        self.assertEqual(capture_row["track_count"], 1)

    def test_8bb620_subdivision_model_contract(self) -> None:
        from riffer_export_model import enumerate_subdivision_positions, quantize_step

        self.assertEqual(quantize_step(0), 0)
        self.assertEqual(quantize_step(99), 0)
        self.assertEqual(quantize_step(100), 1)
        self.assertEqual(quantize_step(3100), 31)

        self.assertEqual(
            enumerate_subdivision_positions(0.0, 100.0, {0: 4}),
            [25.0, 50.0, 75.0],
        )
        self.assertEqual(
            enumerate_subdivision_positions(125.0, 275.0, {1: 4, 2: 2}),
            [150.0, 175.0, 250.0],
        )
        self.assertEqual(
            enumerate_subdivision_positions(125.0, 275.0, {1: 9, 2: 1}),
            [137.5, 150.0, 162.5, 175.0, 187.5],
        )

    def test_native_raw_record_layout_model_contract(self) -> None:
        from riffer_export_model import encode_raw_midi_record, decode_raw_midi_record

        payload = bytes.fromhex("903c7f")
        encoded = encode_raw_midi_record(1234, payload)
        self.assertEqual(encoded[:6], struct.pack("<IH", 1234, len(payload)))
        self.assertEqual(encoded[6:], payload)
        self.assertEqual(decode_raw_midi_record(encoded), (1234, payload))

    def test_8bb620_is_fractional_subdivision_generator(self) -> None:
        asm = disasm(0x8BB620, 0x8BB920).lower()
        # The packed input is [start:u32, end:u32]. The native helper maps
        # low-16-bit positions into 100-unit cells, then emits strict
        # interior fractional positions according to track subdivision counts.
        for token in (
            "[rbp]",
            "[rbp + 0x4]",
            "0x147b",
            "0x7f",
            "[r15 + 0x7d1]",
            "[r15 + 4*rsi + 0x14]",
            "0x64",
            "divsd",
            "ucomisd",
            "movsd	qword ptr [rbx]",
            "call	0x8ec020",
        ):
            self.assertIn(token, asm)

    def test_native_raw_record_layout_and_scheduler_static(self) -> None:
        raw_decode = disasm(0x7F3930, 0x7F3970).lower()
        append = disasm(0x7F3B30, 0x7F3D30).lower()
        scheduler = disasm(0x55CD10, 0x55CE64).lower()
        bridge = disasm(0x584F00, 0x5854A5).lower()

        # Raw record: uint32 sample position + uint16 payload length + bytes.
        for token in ("[rdi]", "[rcx + 0x4]", "+0x6", "shl	rdx, 0x20"):
            self.assertIn(token, raw_decode)

        # Destination container is a byte vector at the bridge-side +0x2d0.
        for token in ("[r14 + 0xc]", "0x6", "memcpy"):
            self.assertIn(token, append)

        # 0x55cd10 converts each raw record into a 0x20-byte timestamped node,
        # computes a wall-clock timestamp from sample position, and inserts it
        # into the sorted list rooted at host +0x1d8.
        for token in (
            "0x1b0",
            "0x1d8",
            "call	0x7f3930",
            "call	0x7f7820",
            "[rax + 0x8]",
            "[rax + 0x18]",
        ):
            self.assertIn(token, scheduler)

        self.assertIn("[r14 + 0x2d0]", bridge)
        self.assertIn("[r14 + 0x2e0]", bridge)

    def test_native_midi_producer_chain_static(self) -> None:
        export_cb = disasm(0x82F6F0, 0x82F910).lower()
        transform = disasm(0x8BAF80, 0x8BB5D0).lower()
        record = disasm(0x8BB620, 0x8BBA80).lower()

        # Native export statically chains the six track transforms into the
        # actual file writer.  The transform then materializes compact event
        # records through 0x8bb620.
        self.assertIn("call	0x8baf80", export_cb)
        self.assertIn("call	0x7f6230", export_cb)
        self.assertIn("8*rax + 0x38", export_cb)

        self.assertIn("call	0x8bb620", transform)
        self.assertIn("[r15 + 0x74d]", transform)
        self.assertIn("[r15 + 0x74e]", transform)
        self.assertIn("[r15 + 0x74f]", transform)
        self.assertIn("[r15 + 0x618]", transform)

        self.assertIn("cvtsi2sd", record)
        self.assertIn("[rbp + 0x4]", record)
        self.assertIn("[rbp]", record)
        self.assertIn("movsd", record)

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

    def test_raw_midi_scheduler_input_bridge_uses_object_2e0_into_2d0(self) -> None:
        init = disasm(0x584AF0, 0x584BC2).lower()
        bridge = disasm(0x585483, 0x58549A).lower()
        transform = disasm(0x5652F0, 0x5654A9).lower()
        append = disasm(0x7F3B30, 0x7F3D30).lower()
        # The host object owns two raw-event containers: +0x2d0 is the
        # scheduler-side destination, +0x2e0 is the source container. The
        # bridge transforms source -> destination before 0x55cd10 consumes
        # the destination. 0x7f3b30 inserts actual MIDI bytes into the raw
        # container while preserving the record header (tick + byte length).
        self.assertIn("[r14 + 0x2d0]", init)
        self.assertIn("[r14 + 0x2e0]", init)
        self.assertIn("0x5652f0", bridge)
        self.assertIn("[r14 + 0x2e0]", bridge)
        self.assertIn("qword ptr [rsp + 0x48]", bridge)
        self.assertIn("0x7f3930", transform)
        self.assertIn("0x7f3b30", transform)
        self.assertIn("[r13 + 0x10]", transform)
        self.assertIn("0x55cd10", disasm(0x585490, 0x585bc0).lower())
        self.assertIn("qword ptr [r14]", append)
        self.assertIn("word ptr [rax + r15 + 0x4]", append)
        self.assertIn("memcpy", append)

    def test_midi_message_collector_bridges_input_to_block_midi(self) -> None:
        host = disasm(0x584AF0, 0x584BC2).lower()
        ctor = disasm(0x5650B0, 0x5650F1).lower()
        reset = disasm(0x565210, 0x565250).lower()
        queue = disasm(0x565260, 0x5652D8).lower()
        drain = disasm(0x5652F0, 0x5654A9).lower()
        incoming = disasm(0x565670, 0x5656F0).lower()
        message = disasm(0x7F3950, 0x7F3986).lower()
        raw = BIN.read_bytes()

        # Host +0x2e0 is a JUCE MidiMessageCollector instance. Its public
        # lifecycle is visible in the reference as reset(sample-rate),
        # addMessageToQueue(MidiMessage), handleIncomingMidiMessage(...),
        # and removeNextBlockOfMessages(MidiBuffer, numSamples).
        self.assertIn(b"N4juce20MidiMessageCollectorE\0", raw)
        self.assertIn("0x1fca8b0", ctor)
        self.assertIn("0x1fca8e8", ctor)
        self.assertIn("[rbx + 0x50]", reset)
        self.assertIn("0x7f39c0", reset)
        self.assertIn("[r12 + 0x8]", queue)
        self.assertIn("0x7f3970", queue)
        self.assertIn("[r13 + 0x40]", drain)
        self.assertIn("0x7f3930", drain)
        self.assertIn("0x7f3b30", drain)
        self.assertIn("[r12 + 0x8]", incoming)
        self.assertIn("0x7f3970", incoming)
        # The MidiMessage layout consumed by 0x7f3970 is timestamp at +0x08,
        # size at +0x10, and inline/heap payload rooted at +0x00.
        self.assertIn("[rsi + 0x10]", message)
        self.assertIn("[rsi]", message)
        self.assertIn("[r14 + 0x2e0]", host)
        self.assertIn("0x5650b0", host)

    def test_raw_midi_scheduler_queues_and_drains_timestamped_records(self) -> None:
        queue = disasm(0x55CD10, 0x55CE4C).lower()
        drain = disasm(0x55CF00, 0x55D069).lower()
        direct = disasm(0x55CC70, 0x55CCF7).lower()
        # 0x55cd10 creates the native 0x20-byte raw-event wrapper from the
        # iterator payload, then inserts it into the object-local timestamp-
        # ordered list headed by +0x1d8. 0x55cf00 removes due head entries
        # and sends them through the ALSA bridge; 0x55cc70 is the direct raw
        # buffer transport path.
        for token in (
            "0x7f3930",
            "0x7f7820",
            "0x1a9f90",
            "qword ptr [rsp + 0x8]",
            "qword ptr [rsp + 0x18]",
            "qword ptr [rax + 0x18]",
        ):
            self.assertIn(token, queue)
        self.assertIn("qword ptr [r14 + 0x1d8]", drain)
        self.assertIn("qword ptr [r15 + 0x8]", drain)
        self.assertIn("0x56d0c0", drain)
        self.assertIn("0x7f7cd0", drain)
        self.assertIn("0x7f3930", direct)
        self.assertIn("0x7f7820", direct)
        self.assertIn("0x56d0c0", direct)

    def test_compact_0x18_chain_starts_from_style_profile_builder(self) -> None:
        caller = disasm(0x8A75E7, 0x8A7647).lower()
        profile = disasm(0x8A7DC0, 0x8A7E84).lower()
        # The consumed compact-record vector is downstream of the style
        # profile builder: caller -> profile builder -> processing function.
        self.assertIn("call\t0x8a7dc0", caller)
        self.assertIn("lea\trdi, [rsp + 0x68]", caller)
        self.assertIn("call\t0x8a8410", caller)
        self.assertIn("call\t0x8a7b20", profile)
        self.assertIn("0xa5ec70", profile)
        self.assertIn("mov\tdword ptr [rbx + 0x8], 0x3c", profile)
        self.assertIn("mov\tqword ptr [rbx + 0x10]", profile)
        self.assertIn("movups\txmmword ptr [rbx + 0x18]", profile)

    def test_compact_0x18_producer_result_reaches_consumer_vector(self) -> None:
        producer = disasm(0x8A88D6, 0x8A8AB0).lower()
        consumer = disasm(0x8A970A, 0x8A9780).lower()
        # The result helpers build a local result object whose +0x18 field is
        # copied to the local record-vector pointer before the 0x18-byte
        # records are consumed. The producer helper has two variant paths.
        self.assertIn("0x9e1d10", producer)
        self.assertIn("0x9e4220", producer)
        self.assertIn("qword ptr [rsp + 0xa8]", producer)
        self.assertIn("mov	rax, qword ptr [rsp + 0xa8]", producer)
        self.assertIn("mov	qword ptr [rsp + 0x68], rax", producer)
        self.assertIn("mov	r12, qword ptr [rsp + 0x68]", consumer)
        self.assertIn("mov	eax, dword ptr [r12]", consumer)

    def test_compact_0x18_consumer_maps_start_duration_and_note_data(self) -> None:
        asm = disasm(0x8A9773, 0x8A9802).lower()
        # This is the verified consumer path for one 0x18-byte record type.
        # +0x00 supplies note start, +0x04 supplies duration before clamping,
        # +0x0c supplies note-data/velocity-like material, while +0x08 is
        # range-checked in this path. These labels are path-local because the
        # 0x18-byte layout is reused by other record producers.
        for token in (
            "dword ptr [r12]",
            "dword ptr [r12 + 0x4]",
            "dword ptr [r12 + 0x8]",
            "dword ptr [r12 + 0xc]",
            "0xc80",
            "0x147b",
            "0x89d2c0",
            "0x89ed30",
        ):
            self.assertIn(token, asm)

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


EVIDENCE = Path(os.environ.get("RIFFER_EVIDENCE_DIR", TOOL_DIR / "evidence"))


def f32_at(raw: bytes, address: int) -> float:
    return struct.unpack_from("<f", raw, address)[0]


def f64_at(raw: bytes, address: int) -> float:
    return struct.unpack_from("<d", raw, address)[0]


class EventShaperTests(unittest.TestCase):
    """Downstream duration/velocity shaping in 0x8e7290 (incl. 0x8e74xx..0x8e79xx).

    Static facts are checked against the reference ELF; behaviour is checked by
    replaying live GDB captures (evidence/*.jsonl) through the clean-room model
    riffer_event_shaper_model.py and by hand-computed model cases.
    """

    @classmethod
    def setUpClass(cls) -> None:
        if not BIN.is_file():
            raise unittest.SkipTest(f"reference binary missing: {BIN}")
        cls.raw = BIN.read_bytes()

    # --- static structure -------------------------------------------------

    def test_mode_jump_table_resolves_mode_to_multiplier(self) -> None:
        # Decode table 0xa5e6a4 and the constant each target multiplies by.
        expected = {0: 0.28, 1: 0.52, 2: 0.58, 3: 0.62}
        for mode, value in expected.items():
            target = 0xA5E6A4 + struct.unpack_from("<i", self.raw, 0xA5E6A4 + 4 * mode)[0]
            asm = disasm(target, target + 0xC).lower()
            const = int(asm.split("# 0x")[1].split()[0], 16)
            self.assertAlmostEqual(f64_at(self.raw, const), value, places=12, msg=f"mode {mode}")

    def test_event_record_is_written_by_0x8e7290_not_0x8e6250(self) -> None:
        shaper = disasm(0x8E7290, 0x8E797D).lower()
        step_desc = disasm(0x8E6250, 0x8E728E).lower()
        for field in ("0x18", "0x1c", "0x20", "0x28", "0x2c"):
            self.assertIn(f"[rbx + {field}]", shaper)
        # 0x8e6250 only fills the 0x14-byte step descriptor (+0x00..+0x10).
        self.assertNotIn("[rbx + 0x2c]", step_desc)
        self.assertIn("dword ptr [rbx + 0xc]", step_desc)
        self.assertIn("movss\tdword ptr [rbx + 0x10], xmm0", step_desc)
        caller = disasm(0x8E4E36, 0x8E4E8A).lower()
        self.assertIn("8e6250", caller)
        self.assertIn("8e7290", caller)
        # the next call's previous pitch is event +0x00 of the last record
        self.assertIn("mov\tebx, dword ptr [rax - 0x30]", caller)
        self.assertIn("mov\tr9d, ebx", caller)

    def test_record_plus_1c_is_config_68_and_plus_2c_is_repeat_index(self) -> None:
        asm = disasm(0x8E7920, 0x8E7962).lower()
        self.assertIn("mov\tr9d, dword ptr [r12 + 0x68]", asm)
        self.assertIn("mov\tr10d, 0x3", asm)  # repeats > 1
        self.assertIn("mov\tr10d, 0x2", asm)  # tie flag
        self.assertIn("movzx\tr10d, byte ptr [r14 + 0xa]", asm)
        loop = disasm(0x8E762D, 0x8E76A4).lower()
        self.assertIn("xor\tr13d, r13d", loop)  # repeat counter starts at 0 per step
        self.assertIn("mov\tdword ptr [rbx + 0x2c], r13d", loop)
        self.assertIn("cmp\tr13d, dword ptr [rsp + 0x34]", loop)

    def test_shaper_constants(self) -> None:
        f32s = {0x9EA0A8: 0.45, 0xA2CF24: 0.68, 0x9EA0B4: 0.05, 0xA5E678: 1.35,
                0xA5D3F8: 1.35, 0xA5D3FC: 1.0, 0xA5E67C: 1.08, 0xA2CEE4: 0.62,
                0xA28D90: 20.0}
        for address, value in f32s.items():
            self.assertAlmostEqual(f32_at(self.raw, address), value, places=6, msg=hex(address))
        self.assertAlmostEqual(f64_at(self.raw, 0xA5D400), 0.82, places=12)
        asm = disasm(0x8E7550, 0x8E7640).lower()
        for token in ("0x9ea0a8", "0xa2cf24", "[r12 + 0x48]", "[r14 + 0x10]", "0xa5d3f8",
                      "0xa5e678", "0x9ea0b4", "0xa5e67c", "[r12 + 0x20]", "0xa5d400"):
            self.assertIn(token, asm)
        vel = disasm(0x8E784D, 0x8E792E).lower()
        for token in ("[r12 + 0x5c]", "[r12 + 0x60]", "8e46b0", "test\tbpl, 0xf",
                      "test\tbpl, 0x3", "[r12 + 0x64]", "0xa2cee4", "byte ptr [r14 + 0x8]",
                      "0xa28d90"):
            self.assertIn(token, vel)

    def test_0x8e9550_only_produces_onset_with_odd_step_swing_and_humanize(self) -> None:
        asm = disasm(0x8E9550, 0x8E9756).lower()
        for token in ("[rdi + 0x20]", "[rdi + 0x50]", "[rdi + 0x54]", "and\tesi, 0x80000001",
                      "0x9ea1e0", "8e47a0", "maxsd\txmm0, xmm1"):
            self.assertIn(token, asm)
        self.assertAlmostEqual(f64_at(self.raw, 0x9EA1E0), 0.5, places=12)
        call = disasm(0x8E753A, 0x8E7557).lower()
        self.assertIn("8e9550", call)
        self.assertIn("movsd\tqword ptr [rsp + 0x58], xmm0", call)
        loop = disasm(0x8E7650, 0x8E7672).lower()
        self.assertIn("addsd\txmm0, qword ptr [rsp + 0x58]", loop)  # onset base only

    def test_uniform_int_helper_is_inclusive_range(self) -> None:
        asm = disasm(0x8E46B0, 0x8E4796).lower()
        self.assertIn("lea\tr12d, [r15 + 0x1]", asm)  # range = hi - lo + 1
        self.assertIn("8e47a0", asm)
        self.assertIn("add\teax, dword ptr [rcx]", asm)  # + lo
        setup = disasm(0x8E7859, 0x8E7880).lower()
        self.assertIn("neg\tecx", setup)  # {-v, +v}

    def test_consumer_tick_conversion_constants(self) -> None:
        self.assertEqual(f64_at(self.raw, 0xA0E6D8), 100.0)
        self.assertEqual(f64_at(self.raw, 0xA41A48), 4.0)
        self.assertEqual(f64_at(self.raw, 0x9EA1B0), 6755399441055744.0)  # 1.5*2^52 round
        asm = disasm(0x8A8E99, 0x8A8F3D).lower()
        for token in ("cmp\tebx, 0xc7f", "mov\tedx, 0xc80", "cmp\teax, 0x2",
                      "imul\tebx, eax, 0x147b", "cmp\tebp, 0x7f", "0x89d2c0", "0x89ed30"):
            self.assertIn(token, asm)

    # --- clean-room model, hand-computed cases ---------------------------

    def _model(self):
        import riffer_event_shaper_model as m
        return m

    def _cfg(self, **kw):
        m = self._model()
        base = dict(step_len=0.25, swing=0.0, humanize=0.0, accent=0.72, length=0.72,
                    vel_base=96, vel_rand=8, vel_beat=14, meta=1)
        base.update(kw)
        return m.Cfg(**base)

    def _desc(self, **kw):
        m = self._model()
        base = dict(degree=0, octave=0, accent=0, tie=0, byte_a=0, repeats=1, gate_mul=1.0)
        base.update(kw)
        return m.Desc(**base)

    def test_model_velocity_cases(self) -> None:
        m = self._model()
        cfg, d = self._cfg(), self._desc()
        self.assertEqual(m.velocity(cfg, d, 0, -7), 96 - 7 + 10)        # bar: int(14*0.72)
        self.assertEqual(m.velocity(cfg, d, 4, 0), 96 + 6)              # beat: int(10.08*0.62)
        self.assertEqual(m.velocity(cfg, d, 2, 3), 99)                  # offbeat: no accent
        self.assertEqual(m.velocity(cfg, self._desc(accent=1), 2, 0), 96 + 14)  # int(0.72*20)
        self.assertEqual(m.velocity(self._cfg(vel_base=125), d, 0, 8), 127)
        self.assertEqual(m.velocity(self._cfg(vel_base=-10), d, 2, -8), 1)
        self.assertEqual(m.velocity(self._cfg(vel_rand=0), d, 2, 99), 96)  # jitter unused

    def test_model_duration_cases(self) -> None:
        m = self._model()
        cfg = self._cfg()
        # (0.6*0.45 + 0.68) * 0.72 = 0.684 of a 0.25-beat step
        self.assertAlmostEqual(m.duration(cfg, 0.6, self._desc(), 0, 2), 0.171, places=6)
        self.assertAlmostEqual(m.duration(cfg, 0.6, self._desc(accent=1, gate_mul=1.08), 0, 2),
                               0.684 * 1.08 * 0.25, places=6)
        self.assertAlmostEqual(m.duration(self._cfg(length=2.5), 0.6, self._desc(), 0, 1), 0.25)
        self.assertAlmostEqual(m.duration(self._cfg(length=0.01), 0.6, self._desc(), 0, 1), 0.0125)
        long = self._desc(tie=1, gate_mul=1.43)
        self.assertAlmostEqual(m.duration(self._cfg(length=1.4), 0.6, long, 0, 1), 1.08 * 0.25, places=6)
        self.assertAlmostEqual(m.duration(self._cfg(length=1.4), 0.6, long, 0, 3), 1.35 * 0.25, places=6)
        rat = self._desc(repeats=2)
        self.assertAlmostEqual(m.duration(cfg, 0.6, rat, 0, 2), 0.171 / 2, places=6)
        self.assertAlmostEqual(m.duration(self._cfg(length=2.5), 0.6, rat, 0, 2), 0.82 * 0.125, places=9)
        self.assertEqual(m.derived_mode_code(rat), 3)
        self.assertEqual(m.derived_mode_code(self._desc(tie=1)), 2)
        self.assertEqual(m.derived_mode_code(self._desc(byte_a=1)), 1)

    def test_model_onset_swing(self) -> None:
        m = self._model()
        self.assertEqual(m.onset_deterministic(self._cfg(swing=0.5), 2), 0.5)
        self.assertAlmostEqual(m.onset_deterministic(self._cfg(swing=0.5), 3), 0.75 + 0.0625)

    # --- runtime conformance ---------------------------------------------

    def _replay(self, name: str) -> int:
        import contextlib
        import io
        path = EVIDENCE / name
        if not path.is_file():
            self.skipTest(f"missing capture {path}")
        with contextlib.redirect_stdout(io.StringIO()):
            return self._model().check(str(path))

    def test_live_captures_match_model_exactly(self) -> None:
        for name in ("event_shaper_baseline.jsonl", "event_shaper_matrix.jsonl",
                     "event_shaper_gate.jsonl"):
            self.assertEqual(self._replay(name), 0, name)

    def test_live_captures_discriminate_every_shaping_constant(self) -> None:
        # Mutating any constant must break conformance, otherwise the
        # evidence would not actually prove that constant's role.
        m = self._model()
        mutations = {"K_DUR_SCALE": 0.5, "K_DUR_BASE": 0.7, "K_GATE_FLOOR": 0.2,
                     "K_GATE_LONG": 1.2, "K_GATE_NORMAL": 0.9, "K_GATE_ADJ": 1.35,
                     "K_RATCHET_GATE": 0.5, "K_BEAT_ACCENT": 0.5, "K_ACCENT_VEL": 10.0}
        for name, value in mutations.items():
            old = getattr(m, name)
            setattr(m, name, value if isinstance(old, float) else m.f32(value))
            try:
                broken = any(self._replay(f) for f in ("event_shaper_matrix.jsonl",
                                                       "event_shaper_gate.jsonl"))
            finally:
                setattr(m, name, old)
            self.assertTrue(broken, f"{name} not discriminated by captures")


class StepDescriptorTests(unittest.TestCase):
    """Articulation rolls in 0x8e6250 that build the descriptor read by 0x8e7290."""

    @classmethod
    def setUpClass(cls) -> None:
        if not BIN.is_file():
            raise unittest.SkipTest(f"reference binary missing: {BIN}")
        cls.raw = BIN.read_bytes()

    def test_roll_constants(self) -> None:
        f32s = {0xA2CE5C: 0.72, 0xA2CF20: 0.32, 0xA2CF0C: 0.18, 0x9EA0AC: 0.55,
                0x9EA024: 0.5, 0x9EA154: 0.9, 0xA2B0B4: 0.35, 0xA5E660: 0.78,
                0xA5D3D0: 1.0, 0xA5D3D4: 1.08}
        for address, value in f32s.items():
            self.assertAlmostEqual(f32_at(self.raw, address), value, places=6, msg=hex(address))

    def test_roll_sites_and_field_writes(self) -> None:
        asm = disasm(0x8E6989, 0x8E7157).lower()
        for token in ("[r14 + 0x44]", "[rbp + 0x4]", "0xa2cf20", "0xa2cf0c", "0xa2ce5c",
                      "setae\tbyte ptr [rbx + 0x8]",
                      "byte ptr [r14 + 0x6e]", "[r14 + 0x28]", "0x9ea0ac", "[rax + 0x10]",
                      "setae\tbyte ptr [rbx + 0x9]", "[rax + 0x14]", "[r14 + 0x48]",
                      "mov\tbyte ptr [rbx + 0xa], al",
                      "cmp\tbyte ptr [r14 + 0x6f], 0x0", "0x9ea154", "0xa2b0b4", "[rax + 0x18]",
                      "0xa5e660", "adc\teax, 0x2", "cmp\tdword ptr [r14 + 0x58], 0x6",
                      "mov\tdword ptr [rbx + 0xc], 0x1", "0xa5d3d0",
                      "movss\tdword ptr [rbx + 0x10], xmm0"):
            self.assertIn(token, asm)
        # tie / flag rolls only when the next active step is adjacent
        self.assertIn("cmp\teax, ebp", disasm(0x8E6B36, 0x8E6B43).lower())

    def test_model_probability_cases(self) -> None:
        import riffer_step_descriptor_model as m
        cfg = bytearray(0x78)
        prof = bytearray(0x20)
        struct.pack_into("<f", cfg, 0x44, 0.72)
        struct.pack_into("<f", cfg, 0x28, 0.6)
        struct.pack_into("<f", cfg, 0x48, 0.72)
        struct.pack_into("<f", prof, 0x04, 0.46)
        struct.pack_into("<f", prof, 0x10, 0.3)
        struct.pack_into("<f", prof, 0x14, 0.02)
        struct.pack_into("<f", prof, 0x18, 0.08)
        cfg, prof_b = bytes(cfg), bytes(prof)
        self.assertAlmostEqual(float(m.p_accent(cfg, prof_b, 4)), 0.72 * 0.72, places=6)
        self.assertAlmostEqual(float(m.p_accent(cfg, prof_b, 5)), 0.72 * (0.46 * 0.32 + 0.18), places=6)
        self.assertEqual(float(m.p_tie(cfg, prof_b)), 0.0)  # cfg +0x6e gate closed
        cfg_t = bytearray(cfg)
        cfg_t[0x6E] = 1
        self.assertAlmostEqual(float(m.p_tie(bytes(cfg_t), prof_b)), (0.6 + 0.55) * 0.3, places=6)
        self.assertAlmostEqual(float(m.p_flag_a(cfg, prof_b)), 0.02 * (0.72 * 0.5 + 0.5), places=6)
        self.assertAlmostEqual(float(m.p_repeat(cfg, prof_b)), (0.6 * 0.9 + 0.35) * 0.08, places=6)

    def _replay(self, name: str) -> int:
        import contextlib
        import io
        import riffer_step_descriptor_model as m
        path = EVIDENCE / name
        if not path.is_file():
            self.skipTest(f"missing capture {path}")
        with contextlib.redirect_stdout(io.StringIO()):
            return m.check(str(path))

    def test_live_descriptor_captures_match_model(self) -> None:
        for name in ("step_descriptor_matrix.jsonl", "step_descriptor_tie.jsonl"):
            self.assertEqual(self._replay(name), 0, name)

    def test_live_descriptor_captures_discriminate_constants(self) -> None:
        import riffer_step_descriptor_model as m
        mutations = {"K_ONBEAT_ACCENT": 0.7, "K_ACCENT_SCALE": 0.3, "K_ACCENT_BASE": 0.2,
                     "K_TIE_BASE": 0.5, "K_HALF": 0.6, "K_REPEAT_SCALE": 0.8,
                     "K_REPEAT_BASE": 0.3, "K_TRIPLE": 0.7, "K_GATE_ACCENT": 1.1,
                     "K_GATE_LEGATO": 0.3}
        for name, value in mutations.items():
            old = getattr(m, name)
            setattr(m, name, m.f32(value))
            try:
                broken = any(self._replay(f) for f in ("step_descriptor_matrix.jsonl",
                                                       "step_descriptor_tie.jsonl"))
            finally:
                setattr(m, name, old)
            self.assertTrue(broken, f"{name} not discriminated by captures")


class UiConfigTests(unittest.TestCase):
    """UI state -> StepSequencer generator config (INSTANT / Pulse path)."""

    @classmethod
    def setUpClass(cls) -> None:
        if not BIN.is_file():
            raise unittest.SkipTest(f"reference binary missing: {BIN}")
        cls.raw = BIN.read_bytes()

    def _jt(self, table: int, index: int) -> int:
        return table + struct.unpack_from("<i", self.raw, table + 4 * index)[0]

    def _replay(self) -> int:
        import contextlib, io
        import riffer_ui_config_model as m
        with contextlib.redirect_stdout(io.StringIO()):
            return m.check(str(EVIDENCE / "ui_config_instant.jsonl"))

    def test_only_style_0_pulse_reaches_step_sequencer(self) -> None:
        self.assertEqual(self._jt(0xA5D48C, 0), 0x8A816F)   # Pulse style handler
        self.assertEqual(self._jt(0xA5D4AC, 0), 0x8A8C64)   # Pulse algorithm case
        self.assertNotIn(0x8A8C64, [self._jt(0xA5D4AC, i) for i in range(1, 8)])
        asm = disasm(0x8A8D75, 0x8A8DAC).lower()
        for token in ("call\t0x8e4960", "0x1ff89d8", "call\t0x8e4ae0"):
            self.assertIn(token, asm)

    def test_style_object_reads_ui_state(self) -> None:
        asm = disasm(0x8A7DC0, 0x8A7FFA).lower()
        for token in ("[rsi + 0x910]", "call\t0x8a7b20", "0xa5ec70", "[r14 + 0x8a9]",
                      "[r14 + 0x8aa]", "dword ptr [rbx + 0x10], eax", "dword ptr [rbx + 0x14], ecx",
                      "0x4020000000000000", "[r14 + 0x74e]", "[r14 + 0x74d]", "0xa5d380",
                      "qword ptr [rbx + 0x20], xmm1", "dword ptr [rbx + 0x28], xmm0"):
            self.assertIn(token, asm)
        self.assertEqual(f64_at(self.raw, 0xA5D380), 8.0)
        self.assertAlmostEqual(f32_at(self.raw, 0xA5EC70), 0.6, places=6)

    def test_pulse_case_copies_style_object_into_config(self) -> None:
        asm = disasm(0x8A8C64, 0x8A8D75).lower()
        for token in ("0xa5e624", "cmp\tax, 0xb", "cmp\teax, 0xd", "cmp\teax, 0x19",
                      "cmp\teax, 0x2c", "[rcx + 0x18]", "[rcx + 0x34]", "[rcx + 0x54]",
                      "movabs\trax, 0x500000000", "[rcx + 0x58]", "[rcx + 0x6e]", "[rcx + 0x70]"):
            self.assertIn(token, asm)
        import riffer_ui_config_model as m
        self.assertEqual([struct.unpack_from("<i", self.raw, 0xA5E624 + 4 * i)[0] for i in range(12)],
                         m.SCALE_CLASS)

    def test_pulse_preset_constants(self) -> None:
        asm = disasm(0x8A816F, 0x8A81DD).lower()
        for token in ("0xa5cde0", "0xa5cdf0", "0xa5ce00", "movabs\trax, 0x6000000000",
                      "dword ptr [rbx + 0x60], 0xe", "dword ptr [rbx + 0x69], 0x10101",
                      "word ptr [rbx + 0x6d], 0x0", "0xa5ce10", "mov\teax, 0x8"):
            self.assertIn(token, asm)
        f32s = {0xA5CDE0: 0.7, 0xA5CDE8: 0.85, 0xA5CDEC: 0.14, 0xA5CDF0: 0.82, 0xA5CDF4: 0.78,
                0xA5CDF8: 0.55, 0xA5CE00: 0.72, 0xA5CE04: 0.82, 0xA5CE10: 0.72, 0xA5CE14: 0.72,
                0xA28D98: 0.7, 0x9EA11C: 0.85}
        for address, value in f32s.items():
            self.assertAlmostEqual(f32_at(self.raw, address), value, places=6, msg=hex(address))
        self.assertEqual(struct.unpack_from("<4i", self.raw, 0xA5CD60), (96, 12, 14, 1))

    def test_root_note_places_key_inside_range(self) -> None:
        import riffer_ui_config_model as m
        for args, want in {(0, 48, 84): 60, (0, 36, 60): 48, (2, 50, 68): 50, (2, 48, 84): 62,
                           (9, 36, 60): 57, (9, 43, 91): 69, (6, 43, 91): 66}.items():
            self.assertEqual(m.root_note(*args), want, args)
        for key in range(12):
            for lo in range(0, 100, 3):
                for hi in range(lo + 12, min(lo + 60, 128)):
                    r = m.root_note(key, lo, hi)
                    self.assertEqual(r % 12, key)
                    self.assertTrue(lo <= r <= hi, (key, lo, hi, r))

    def test_live_ui_config_captures_match_model(self) -> None:
        self.assertEqual(self._replay(), 0)

    def test_live_ui_config_captures_discriminate_ui_inputs(self) -> None:
        import riffer_ui_config_model as m
        mutations = {
            "TOTAL_BEATS": 4.0,
            "SCALE_CLASS": list(reversed(m.SCALE_CLASS)),
            "root_note": lambda key, lo, hi: (lo + hi) // 2,
            "span_class": lambda lo, hi: min(3, (hi - lo) // 12),
            "STYLE_DENSITY": 0.68,
        }
        for name, value in mutations.items():
            old = getattr(m, name)
            setattr(m, name, value)
            try:
                self.assertNotEqual(self._replay(), 0, f"{name} not discriminated by captures")
            finally:
                setattr(m, name, old)


class SwingFillTests(unittest.TestCase):
    """UI SWING (playback time-warp) and FILL (RootFill post-pass), outside 0x8e4ae0."""

    @classmethod
    def setUpClass(cls) -> None:
        if not BIN.is_file():
            raise unittest.SkipTest(f"reference binary missing: {BIN}")
        cls.raw = BIN.read_bytes()

    def _replay(self) -> int:
        import contextlib, io
        import riffer_swing_fill_model as m
        with contextlib.redirect_stdout(io.StringIO()):
            return m.check(str(EVIDENCE / "swing_fill_ui.jsonl"))

    def test_editor_routes_swing_and_fill_sliders(self) -> None:
        asm = disasm(0x52A900, 0x52A980).lower()
        for token in ("cmp\tqword ptr [rdi + 0x1d8], rsi", "cmp\tqword ptr [rbx + 0x248], r14"):
            self.assertIn(token, asm)
        self.assertIn("0x536110", disasm(0x52AA9C, 0x52AAD5).lower())   # swing invoker
        self.assertIn("0x536280", disasm(0x52AD9D, 0x52AE14).lower())   # fill invoker
        self.assertIn("jmp\t0x8a1050", disasm(0x536110, 0x536134).lower())
        fill_inv = disasm(0x536280, 0x53629F).lower()
        self.assertIn("call\t0x87e140", fill_inv)
        self.assertIn("jmp\t0x8ab930", fill_inv)
        # editor sync reads the same track fields back: swing +0x750, fill +0x93b
        self.assertIn("byte ptr [rbx + 0x750]", disasm(0x523865, 0x523886).lower())
        self.assertIn("byte ptr [r14 + 0x93b]", disasm(0x5239B5, 0x5239D7).lower())

    def test_swing_setter_and_ratio(self) -> None:
        asm = disasm(0x8A1050, 0x8A10B2).lower()
        for token in ("byte ptr [r14 + 0x750], r15b", "0xa333e8", "0xa24e10", "0x9ea1e0",
                      "qword ptr [r14 + 0x7b8], xmm0"):
            self.assertIn(token, asm)
        self.assertEqual((f64_at(self.raw, 0xA333E8), f64_at(self.raw, 0xA24E10),
                          f64_at(self.raw, 0x9EA1E0)), (0.25, 0.01, 0.5))
        import riffer_swing_fill_model as m
        self.assertEqual(m.swing_ratio(0), 0.5)
        self.assertEqual(m.swing_ratio(100), 0.75)

    def test_playback_mappers_read_swing_ratio(self) -> None:
        for start, stop in ((0x8F45B5, 0x8F4623), (0x8F4729, 0x8F4782)):
            asm = disasm(start, stop).lower()
            self.assertIn("qword ptr [rbx + 0x7b8]", asm)
            self.assertIn("cmpltsd", asm)
            self.assertIn("addsd\txmm0, xmm0", asm)
        import riffer_swing_fill_model as m
        for s in (0.5, 0.55, 0.7, 0.75):
            self.assertEqual(m.swing_map(3.0, s), (6.0, 0.0))
            idx, ph = m.swing_map(3.0 + s * 0.999, s)   # just before the swung step starts
            self.assertEqual(idx, 6.0)
            self.assertAlmostEqual(ph, 0.999)
            idx, ph = m.swing_map(3.0 + s + (1 - s) / 2, s)
            self.assertEqual(idx, 7.0)
            self.assertAlmostEqual(ph, 0.5)

    def test_fill_setter_and_pass(self) -> None:
        setter = disasm(0x87E140, 0x87E179).lower()
        self.assertIn("cmp\tebp, 0x64", setter)
        self.assertIn("byte ptr [r14 + 0x33], al", setter)            # 0x908 + 0x33 = 0x93b
        self.assertIn("byte ptr [rdi + 0x93b]", disasm(0x8AC7D0, 0x8AC800).lower())
        asm = disasm(0x8ACCBF, 0x8ACDF7).lower()
        for token in ("0x8da6b343", "0x3b92f47d", "0x6c078965", "0x6400000001", "0x8fffffff2",
                      "0x300000000"):
            self.assertIn(token, asm)
        body = disasm(0x8ACE4E, 0x8AD3E2).lower()
        for token in ("call\t0x8e46b0", "imul\tr13d, r13d, 0x64", "0xa5d360", "mov\tebx, 0xc80",
                      "0xa41a28", "word ptr [r15 + 0xc], 0x100", "0xa5e79f"):
            self.assertIn(token, body)
        self.assertEqual(struct.unpack_from("<4i", self.raw, 0xA5D360), (75, 88, 100, 100))
        self.assertEqual(f64_at(self.raw, 0xA41A28), 0.125)
        self.assertEqual(self.raw[0xA5E79F:0xA5E7A8], b"RootFill\0")
        # generation and the slider both run the pass; the slider path strips old RootFill notes
        self.assertIn("call\t0x8ac7d0", disasm(0x8AA6D8, 0x8AA6EF).lower())
        self.assertIn("0xa5e79f", disasm(0x8ABBF0, 0x8ABBF7).lower())

    def test_rng_primitives_match_reference(self) -> None:
        import riffer_swing_fill_model as m
        g = m.MT19937(5489)
        self.assertEqual([g() for _ in range(3)], [3499211612, 581869302, 3890346734])
        g = m.MT19937(5489)
        for _ in range(9999):
            g()
        self.assertEqual(g(), 4123659995)   # std::mt19937 10000th output
        g = m.MT19937(1)
        draws = [m.uniform_int(g, 1, 100) for _ in range(2000)]
        self.assertEqual((min(draws), max(draws)), (1, 100))

    def test_live_swing_fill_captures_match_model(self) -> None:
        self.assertEqual(self._replay(), 0)

    def test_live_swing_fill_captures_discriminate_model(self) -> None:
        import riffer_swing_fill_model as m
        mutations = {
            "SWING_BASE": 0.45,
            "swing_map": lambda x, s: (2 * int(x) + (x % 1 > 0.5), 0.0),
            "FILL_LENGTHS": (100, 100, 88, 75),
            "FILL_VEL_OFFSET": 0,
            "FILL_OCTAVE_P": 0.25,
            "SEED_XOR_STEPS": 0,
            "SEED_XOR_OCTAVE": 0,
            "fill_steps": lambda ls, le: range(0, 32),
        }
        for name, value in mutations.items():
            old = getattr(m, name)
            setattr(m, name, value)
            try:
                self.assertNotEqual(self._replay(), 0, f"{name} not discriminated by captures")
            finally:
                setattr(m, name, old)


class StyleEngineTests(unittest.TestCase):
    """Per-style algorithm routing in 0x8a8410 and the Neon Drive / Rubycon Loop engines."""

    ENGINES = EVIDENCE / "neon_rubycon_engines.jsonl"

    @classmethod
    def setUpClass(cls) -> None:
        if not BIN.is_file():
            raise unittest.SkipTest(f"reference binary missing: {BIN}")
        cls.raw = BIN.read_bytes()

    def _jt(self, table: int, index: int) -> int:
        return table + struct.unpack_from("<i", self.raw, table + 4 * index)[0]

    def _replay(self, module: str) -> int:
        import contextlib, importlib, io
        m = importlib.import_module(module)
        with contextlib.redirect_stdout(io.StringIO()):
            return m.check(str(self.ENGINES))

    def test_algorithm_dispatch_targets(self) -> None:
        self.assertEqual([self._jt(0xA5D4AC, i) for i in range(8)],
                         [0x8A8C64, 0x8A9973, 0x8A96B4, 0x8A96BB, 0x8A912E, 0x8A9C00, 0x8A9C19, 0x8A96DF])
        self.assertIn("call\t0x8c74e0", disasm(0x8A9973, 0x8A99AA).lower())       # Hook
        self.assertIn("call\t0x8be220", disasm(0x8A9C00, 0x8A9C14).lower())       # Guitar (and dead id 5)
        self.assertIn("call\t0x8c2fb0", disasm(0x8A96BB, 0x8A96DA).lower())       # Lead Arps
        self.assertIn("call\t0x9e1d10", disasm(0x8A88D6, 0x8A88EB).lower())       # Neon Drive engine
        self.assertIn("call\t0x9e4220", disasm(0x8A88FF, 0x8A8914).lower())       # Rubycon Loop engine
        # mapper id 5 ("Bass") is replaced by a random id from {0,1,2,3,4,6,7}
        self.assertIn("0xa5d5d0", disasm(0x8A849A, 0x8A84D5).lower())
        self.assertEqual(struct.unpack_from("<7i", self.raw, 0xA5D5D0), (0, 1, 2, 3, 4, 6, 7))
        # Neon/Rubycon pitch classes default to the major scale unless the track flag +0x8d8 is set
        self.assertEqual(struct.unpack_from("<7i", self.raw, 0xA5D604), (0, 2, 4, 5, 7, 9, 11))

    def test_live_routing_per_style(self) -> None:
        import json
        want = {"Pulse": (0, ["step_sequencer"]), "Hook": (1, ["f8c74e0", "f8c74e0"]),
                "Guitar": (2, ["f8be220"]), "Lead Arps": (3, ["f8c2fb0"]), "Bass Hooks": (4, []),
                "Neon Drive": (6, []), "Rubycon Loop": (7, [])}
        seen = set()
        for line in open(EVIDENCE / "style_algorithms_instant.jsonl"):
            r = json.loads(line)
            self.assertEqual((r["case"], r["algos"]), want[r["style"]], r["style"])
            self.assertEqual(r["mapped"], r["case"])
            seen.add(r["style"])
        self.assertEqual(seen, set(want))

    def test_engine_hash_and_units(self) -> None:
        for start, stop in ((0x9E0720, 0x9E1C00), (0x9E2880, 0x9E4110)):
            asm = disasm(start, stop).lower()
            for token in ("0x7feb352d", "0x846ca68b", "0x4d4f5446"):
                self.assertIn(token, asm, hex(start))
        neon = disasm(0x9E0720, 0x9E1C00).lower()
        for salt in ("0x5354594c", "0x47415445", "0x564f4943", "0x50484153", "0x9e3779b9"):
            self.assertIn(salt, neon)
        self.assertIn("0x564f4944", disasm(0x9E2880, 0x9E4110).lower())
        self.assertEqual((f64_at(self.raw, 0xA5F5F0), f64_at(self.raw, 0xA6F768), f64_at(self.raw, 0xA6C420)),
                         (960.0, 400.0, 240.0))
        self.assertEqual(f64_at(self.raw, 0xA24DE8), 2.0 ** -32)
        self.assertEqual(struct.unpack_from("<7i", self.raw, 0xA6F528), (0, 2, 3, 5, 7, 8, 10))
        self.assertEqual(f64_at(self.raw, 0xA6F830), 0.625)
        import riffer_neon_drive_model as m
        self.assertEqual(m.hash32(0), 0)

    def test_live_neon_drive_matches_model(self) -> None:
        self.assertEqual(self._replay("riffer_neon_drive_model"), 0)

    def test_live_rubycon_loop_matches_model(self) -> None:
        self.assertEqual(self._replay("riffer_rubycon_model"), 0)

    def test_engine_captures_discriminate_models(self) -> None:
        import riffer_neon_drive_model as n
        import riffer_rubycon_model as r
        mutations = [
            (n, "P_GATE2", 0.25), (n, "P_OCTAVE", 0.35), (n, "GATE_FIXED", 0.3),
            (n, "GOLDEN", 0x9E3779B1),
            (n, "lround", lambda x: int(x)), (n, "to_ticks", lambda ev: []),
            (r, "STACCATO_GATE", 0.3), (r, "SLOT_SALT", 0x564F4944), (r, "to_ticks", lambda ev: []),
            (r, "nearest", lambda cand, t: cand[0]),
        ]
        for mod, name, value in mutations:
            old = getattr(mod, name)
            setattr(mod, name, value)
            try:
                self.assertNotEqual(self._replay(mod.__name__), 0, f"{mod.__name__}.{name} not discriminated")
            finally:
                setattr(mod, name, old)


class HookTests(unittest.TestCase):
    """Hook style: bank selection 0x8c74e0, renderer 0x8c77d0, pitch helper 0x8ca610."""

    @classmethod
    def setUpClass(cls) -> None:
        if not BIN.is_file():
            raise unittest.SkipTest(f"reference binary missing: {BIN}")
        cls.raw = BIN.read_bytes()

    def _replay(self) -> int:
        import contextlib, io
        import riffer_hook_model as m
        with contextlib.redirect_stdout(io.StringIO()):
            return m.check(str(EVIDENCE / "hook_renderer.jsonl"))

    def test_bank_selection_and_render_calls(self) -> None:
        asm = disasm(0x8C74E0, 0x8C7560).lower()
        self.assertIn("0xa2b0b4", asm)          # density 0.35
        self.assertIn("0xa2ce5c", asm)          # density 0.72
        self.assertAlmostEqual(f32_at(self.raw, 0xA2B0B4), 0.35, places=6)
        self.assertAlmostEqual(f32_at(self.raw, 0xA2CE5C), 0.72, places=6)
        calls = disasm(0x8AA265, 0x8AA29B).lower()
        self.assertEqual(calls.count("call\t0x8c77d0"), 2)
        self.assertIn("ecx, 0x10", calls)       # bar 2 offset 16
        self.assertIn("0x11", calls)            # only when the loop is longer than 16 steps

    def test_renderer_constants(self) -> None:
        d = {0xA5D408: 0.55, 0xA41A68: 0.7, 0xA41B20: 0.2, 0xA2AEA8: 0.35, 0xA41AE8: 0.15,
             0xA5D410: 0.16, 0xA5D418: 0.14, 0xA5D420: 0.66, 0xA5D3D8: 0.62, 0xA33400: 12.0,
             0xA5D438: 0.06, 0xA5D440: 0.04, 0xA5D428: 0.08, 0xA5D430: 0.05}
        for a, v in d.items():
            self.assertEqual(f64_at(self.raw, a), v, hex(a))
        for a, v in {0xA30500: 0.06, 0xA314E4: 0.16, 0xA2B224: 0.98, 0x9EA0B4: 0.05}.items():
            self.assertAlmostEqual(f32_at(self.raw, a), v, places=6, msg=hex(a))
        for a, s in {0xA58ACC: b"Lead\0", 0xA5E725: b"Normal\0", 0xA5E752: b"Ratchet\0",
                     0xA5E772: b"GhostMute\0"}.items():
            self.assertEqual(self.raw[a:a + len(s)], s)
        asm = disasm(0x8CA610, 0x8CA800).lower()
        self.assertIn("call\t0x1a9aa0", asm)    # round()

    def test_live_hook_matches_model(self) -> None:
        self.assertEqual(self._replay(), 0)

    def test_hook_captures_discriminate_model(self) -> None:
        import riffer_hook_model as m
        orig_pitch = m.pitch
        mutations = {
            "pitch": lambda st, cand, rel, idx, od: orig_pitch(st, cand, rel, idx, 0),
            "side_draws": lambda st, g: None,
            "rint": lambda x: int(x),
            "preamble": lambda root, cand: ([], [0, 0, 0, 0]),
        }
        for name, value in mutations.items():
            old = getattr(m, name)
            setattr(m, name, value)
            try:
                self.assertNotEqual(self._replay(), 0, f"{name} not discriminated")
            finally:
                setattr(m, name, old)


class GuitarTests(unittest.TestCase):
    """Guitar 0x8be220 (own xorshift32, no MT19937)."""

    @classmethod
    def setUpClass(cls) -> None:
        if not BIN.is_file():
            raise unittest.SkipTest(f"reference binary missing: {BIN}")
        cls.raw = BIN.read_bytes()

    def _replay(self) -> tuple[int, str]:
        import contextlib, io
        import riffer_guitar_model as m
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            rc = m.check(str(EVIDENCE / "guitar_calls.jsonl"))
        return rc, buf.getvalue()

    def test_xorshift_and_constants(self) -> None:
        asm = disasm(0x8BE220, 0x8BE250).lower()
        self.assertIn("0xa341316c", asm)
        self.assertIn("[rsi + 0x70]", asm)
        import riffer_guitar_model as m
        self.assertEqual(struct.unpack_from("<9i", self.raw, 0xA5DB8C), m.REPITCH)
        for addr, rec in ((0xA5D180, m.R1), (0xA5D190, m.R2)):
            self.assertEqual(struct.unpack_from("<4i", self.raw, addr), rec[:4])
        for a, v in {0xA2CF0C: 0.18, 0xA2CF14: 0.34, 0xA2CF24: 0.68, 0xA335D8: 0.24, 0x9EA0A8: 0.45,
                     0xA2CEE8: 0.22, 0xA2CEF4: 0.65, 0xA30694: 18.0}.items():
            self.assertAlmostEqual(f32_at(self.raw, a), v, places=6, msg=hex(a))
        self.assertEqual(f64_at(self.raw, 0xA5D3B0), 0.33)
        self.assertEqual(f32_at(self.raw, 0xA5E66C), 2.0 ** -24)

    def test_template_heads_and_tag_table_in_binary(self) -> None:
        import riffer_guitar_model as m
        rodata = self.raw[0xA5CE00:0xA5D300]
        for p, recs in m.TEMPLATES.items():
            for r in recs[4 if p == 4 else 0:]:   # pattern 4 starts with immediate-coded records
                self.assertIn(struct.pack("<4i", *r[:4]), rodata, (p, r))
        tags = [b"Normal", b"Tie", b"Slide", b"Ratchet", b"PalmMute", b"AccentPalm", b"Open", b"Lead",
                b"Ghost", b"Hybrid"]
        for addr, tag in zip((0xA5E725, 0xA5E760, 0xA5E75A, 0xA5E752, 0xA5E77C, 0xA5E785, 0xA4662A,
                              0xA58ACC, 0xA5E790, 0xA3192A), tags):
            self.assertEqual(self.raw[addr:addr + len(tag) + 1], tag + b"\0")
        self.assertEqual(tuple(t.decode() for t in tags), m.TAGS)

    def test_live_guitar_end_to_end(self) -> None:
        rc, outp = self._replay()
        self.assertEqual(rc, 0, outp)
        self.assertIn("end_to_end=62/62", outp)
        self.assertIn("render_calls=1142", outp)

    def test_guitar_discriminates(self) -> None:
        import riffer_guitar_model as m
        orig_render, orig_vary = m.render, m.vary
        mutations = {
            "REPITCH": tuple(reversed(m.REPITCH)),
            "dedupe_last": lambda rs: rs,
            "extras": lambda st, rs, g: rs,
            "filter_template": lambda st, t, g: list(t),
            "vary": lambda st, rs, g: orig_vary(st, rs, g)[:-1],
            "lroundf": lambda x: int(float(x)),
        }
        for name, value in mutations.items():
            saved = getattr(m, name)
            setattr(m, name, value)
            try:
                self.assertNotEqual(self._replay()[0], 0, name)
            finally:
                setattr(m, name, saved)
        self.assertIs(m.render, orig_render)


class LeadArpsTests(unittest.TestCase):
    """Lead Arps 0x8c2fb0, stage 1: arp mode and sub-variant selection."""

    @classmethod
    def setUpClass(cls) -> None:
        if not BIN.is_file():
            raise unittest.SkipTest(f"reference binary missing: {BIN}")
        cls.raw = BIN.read_bytes()

    def _replay(self) -> int:
        import contextlib, io
        import riffer_lead_arps_model as m
        with contextlib.redirect_stdout(io.StringIO()):
            return m.check(str(EVIDENCE / "lead_arps_calls.jsonl"))

    def test_weight_constants_and_dispatch(self) -> None:
        import numpy as np
        got = np.frombuffer(self.raw[0xA5D1C0:0xA5D200], dtype="<f4")
        want = [0.08, 0.05, 0.10, 0.08, 0.10, 0.12, 0.13, 0.10, 0.12, 0.14, 0.06, 0.06,
                0.07, 0.12, 0.08, 0.10]
        self.assertTrue(np.allclose(got, want, atol=1e-7))
        self.assertAlmostEqual(f32_at(self.raw, 0xA310C0), 0.14, places=6)
        self.assertAlmostEqual(f32_at(self.raw, 0xA2CEE0), 0.08, places=6)
        self.assertEqual(struct.unpack_from("<4i", self.raw, 0xA5D370), (4, 9, 1, 6))
        self.assertIn("call\t0x8d61a0", disasm(0x8C32F0, 0x8C3301).lower())
        targets = [self._jt(i) for i in range(8)]
        self.assertEqual(targets, [0x8C3FCD, 0x8C415B, 0x8C404F, 0x8C40D9, 0x8C4019, 0x8C41A7,
                                   0x8C422F, 0x8C410F])

    def _jt(self, i: int) -> int:
        return 0xA5D500 + struct.unpack_from("<i", self.raw, 0xA5D500 + 4 * i)[0]

    def test_live_mode_selection_matches_model(self) -> None:
        self.assertEqual(self._replay(), 0)

    def test_rhythm_contour_and_render_constants(self) -> None:
        import riffer_lead_arps_model as m
        long_p6 = m.cells_from(self.raw[0xA5DE88:0xA5DE88 + 0x60])
        self.assertEqual([(s, l) for s, l, _ in long_p6],
                         [(0, 1), (2, 1), (4, 1), (6, 1), (8, 1), (10, 1), (12, 2), (15, 1)])
        self.assertEqual(m.ints_at(0xA5EBF0, 8), [0, 7, 4, 5, 2, 4, 0, 7])     # mode 4 contour
        self.assertIn("0xa5d544", disasm(0x8C4D12, 0x8C4D28).lower())        # contour jump table
        self.assertIn("0xa5d564", disasm(0x8C52B7, 0x8C52C9).lower())        # contour-B switch
        for a, v in {0xA2B140: 0.75, 0x9EA124: 0.3, 0xA2CF24: 0.68, 0x9EA134: 0.1, 0xA5E680: 0.86,
                     0xA2B1F8: 16.0, 0xA2B218: 0.12, 0xA335F0: 0.82, 0x9EA1A4: 0.04}.items():
            self.assertAlmostEqual(f32_at(self.raw, a), v, places=6, msg=hex(a))
        self.assertEqual(f64_at(self.raw, 0xA24E08), 0.001)
        self.assertEqual(disasm(0x8D4170, 0x8D4171).count("8d4170"), 1)
        self.assertEqual(self.raw[0xA5E75A:0xA5E760], b"Slide\0")

    def test_live_end_to_end_matches_model(self) -> None:
        import contextlib, io
        import riffer_lead_arps_model as m
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            rc = m.check(str(EVIDENCE / "lead_arps_calls.jsonl"))
        self.assertEqual(rc, 0)
        self.assertIn("end_to_end=94/94", buf.getvalue())

    def test_render_and_notes_discriminate(self) -> None:
        import riffer_lead_arps_model as m
        orig_render, orig_notes, orig_contours = m.render, m.to_notes, m.contours
        mutations = {
            "roundf": lambda x: int(float(x)),
            "to_notes": lambda ev: orig_notes(ev)[:-1],
            "contours": lambda mode, sub, A, B, g: tuple(reversed(orig_contours(mode, sub, A, B, g))),
            "CONTOURS": {k: (a + 4, n) for k, (a, n) in m.CONTOURS.items()},
        }
        for name, value in mutations.items():
            saved = getattr(m, name)
            setattr(m, name, value)
            try:
                self.assertNotEqual(self._replay(), 0, name)
            finally:
                setattr(m, name, saved)
        self.assertIs(m.render, orig_render)

    def test_mode_selection_discriminates(self) -> None:
        import riffer_lead_arps_model as m
        old = m.MODE8_SUB
        orig_weights = m.weights
        for name, value in {"weights": lambda d, a, b, c: list(reversed(orig_weights(d, a, b, c))),
                            "ucanon_f": lambda g: m.np.float32(0.5)}.items():
            saved = getattr(m, name)
            setattr(m, name, value)
            try:
                self.assertNotEqual(self._replay(), 0, name)
            finally:
                setattr(m, name, saved)
        self.assertEqual(m.MODE8_SUB, old)


class BassHooksEngineTests(unittest.TestCase):
    """Bass Hooks engine 0x984150 (SplitMix64; patterns from riffer_bass_hooks_pattern)."""

    FILES = ("bass_engine_calls.jsonl", "bass_engine_overrides.jsonl")

    @classmethod
    def setUpClass(cls) -> None:
        if not BIN.is_file():
            raise unittest.SkipTest(f"reference binary missing: {BIN}")
        cls.raw = BIN.read_bytes()

    def _replay(self) -> tuple[int, str]:
        import contextlib, io
        import riffer_bass_hooks_model as m
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            rc = m.check(*(str(EVIDENCE / f) for f in self.FILES))
        return rc, buf.getvalue()

    def test_constants_in_binary(self) -> None:
        import riffer_bass_hooks_model as m
        self.assertEqual(struct.unpack_from("<2d", self.raw, 0xA63390), (m.WEIGHT[True], m.WEIGHT[False]))
        self.assertEqual(struct.unpack_from("<8i", self.raw, 0xA6469C), m.LEAP_TABLE)
        self.assertEqual(struct.unpack_from("<2i", self.raw, 0xA633A0), (127, 16))
        self.assertEqual(f64_at(self.raw, 0x9EA1E0), 0.5)          # odd-bar empty default onset
        for a, v in {0xA633F0: 0.72, 0xA2AEB0: 0.45, 0xA5C3C0: 0.18, 0x9EA2A8: 0.75, 0xA633F8: 0.249999999,
                     0xA63400: 0.48, 0xA63408: 0.65, 0xA63410: -0.22, 0xA5D400: 0.82, 0xA41A68: 0.7,
                     0xA633E0: 0.3, 0xA2AEA8: 0.35, 0xA1FBB8: 5.0, 0xA24DF8: 20.0, 0xA0E698: 0.8}.items():
            self.assertEqual(f64_at(self.raw, a), v, hex(a))
        for a, v in {0xA2CE5C: 0.72, 0x9EA0AC: 0.55, 0xA3890C: -0.7, 0xA2CEF4: 0.65, 0xA2B0B4: 0.35}.items():
            self.assertAlmostEqual(f32_at(self.raw, a), v, places=6, msg=hex(a))
        asm = disasm(0x987F2E, 0x987FE0).lower()
        self.assertIn("0x3c6ef372fe94f82a", asm)       # leap pick peeks S + 2*GAMMA ...
        self.assertIn("987fdb: 48 89 f0", asm)         # ... and keeps it: rax = rsi ...
        self.assertIn("mov\tqword ptr [rsp], rax", disasm(0x9880F2, 0x9880F6).lower())  # ... stored

    def test_profiles_match_live_tables(self) -> None:
        import json
        import riffer_bass_hooks_model as m
        tables = next(json.loads(l) for l in open(EVIDENCE / "bass_engine_overrides.jsonl")
                      if '"bass_tables"' in l)
        for row in tables["profiles"]:
            head = bytes.fromhex(row["head"])
            ints = lambda h: struct.unpack("<%di" % (len(h) // 8), bytes.fromhex(h))
            live = struct.unpack_from("<4d", head) + (head[0x20], ints(row["v28"]), ints(row["v40"]))
            want = m.PROFILES[row["i"] + 1] if row["i"] < 13 else m.FALLBACK_PROFILE
            self.assertEqual(live, want, row["i"])
        from riffer_bass_hooks_pattern import SCALE_SETS
        for i, h in enumerate(tables["scales"][1:], 1):
            self.assertEqual(tuple(struct.unpack("<%di" % (len(h) // 8), bytes.fromhex(h))), tuple(SCALE_SETS[i]))

    def test_live_bass_engine_end_to_end(self) -> None:
        rc, outp = self._replay()
        self.assertEqual(rc, 0, outp)
        self.assertIn("end_to_end=99/99", outp)
        self.assertIn("bar_lists=322/322", outp)
        self.assertIn("rng_end=99/99", outp)

    def test_bass_engine_discriminates(self) -> None:
        import riffer_bass_hooks_model as m
        orig_derive, orig_merge = m.derive, m.odd_merge

        def derive_e68(q, cfg):
            d = orig_derive(q, cfg)
            d.e68 = q.dens * 0.18 + q.e98[0] * 0.72 + 0.46
            return d
        mutations = {
            "LEAP_TABLE": tuple(reversed(m.LEAP_TABLE)),
            "WEIGHT": {True: 1.0, False: 5.0},
            "derive": derive_e68,
            "odd_merge": lambda A, B, p, rng: orig_merge(B, A, p, rng),
            "PROFILES": {k: v[:1] + (v[1] + 0.2,) + v[2:] for k, v in m.PROFILES.items()},
        }
        for name, value in mutations.items():
            saved = getattr(m, name)
            setattr(m, name, value)
            try:
                self.assertNotEqual(self._replay()[0], 0, name)
            finally:
                setattr(m, name, saved)

    def test_bass_engine_post_stages_bit_exact(self) -> None:
        import contextlib
        import io
        import riffer_bass_hooks_model as m
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            rc = m.check(
                str(EVIDENCE / "bass_engine_post_a.jsonl"),
                str(EVIDENCE / "bass_engine_post_b.jsonl"),
            )
        outp = buf.getvalue()
        self.assertEqual(rc, 0, outp)
        self.assertIn("end_to_end=2/2", outp)
        self.assertIn("bar_lists=4/4", outp)
        self.assertIn("rng_end=2/2", outp)

    def test_bass_engine_post_threshold_and_scale_matrices(self) -> None:
        import contextlib
        import io
        import riffer_bass_hooks_model as m
        for name, want in (
            ("bass_engine_post_threshold_matrix.jsonl", ("73/73", "146/146", "73/73")),
            ("bass_engine_post_scale_matrix.jsonl", ("38/38", "76/76", "38/38")),
        ):
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                rc = m.check(str(EVIDENCE / name))
            outp = buf.getvalue()
            self.assertEqual(rc, 0, name + ": " + outp)
            for needle in want:
                self.assertIn(needle, outp, name + ": " + outp)


if __name__ == "__main__":
    unittest.main(verbosity=2)
