from __future__ import annotations

import json
import os
import subprocess
import unittest
from pathlib import Path


BIN = Path(os.environ.get("RIFFER_REFERENCE_BIN", Path.home() / ".local/opt/audiomodern/riffer4/Riffer 4.orig-20261205"))
EVIDENCE = Path(
    os.environ.get(
        "RIFFER_EVIDENCE_DIR",
        "/home/kruzi/Work/Research/audiomodern-re/riffer-4.1.0/evidence",
    )
) / "virtual_slot_runtime_20261206.jsonl"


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
    return " ".join(proc.stdout.lower().split())


class AMSequencerVirtualSlotTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        if not BIN.is_file():
            raise unittest.SkipTest(f"reference binary missing: {BIN}")

    def test_amsequencer_rtti_and_vtable_identity(self) -> None:
        raw = BIN.read_bytes()
        self.assertIn(b"11AMSequencer\x00", raw)

        ctor = disasm(0x8991C0, 0x8991F0)
        self.assertIn("lea rax, [rip + 0x175f146]", ctor)
        self.assertIn("mov qword ptr [rbx], rax", ctor)

    def test_slot_70_is_exact_pitch_mapper(self) -> None:
        fn = disasm(0x8BAA70, 0x8BAAC4)

        self.assertIn("mov ebx, esi", fn)
        self.assertIn("mov r14, rdi", fn)
        self.assertIn("mov edi, 0x678", fn)
        self.assertIn("add rdi, qword ptr [r14 + 0x898]", fn)
        self.assertIn("call 0x860670", fn)
        self.assertIn("add eax, ebx", fn)
        self.assertIn("add eax, dword ptr [r14 + 0x1b20]", fn)
        self.assertIn("lea ecx, [rcx + 2*rcx]", fn)
        self.assertIn("lea eax, [rax + 4*rcx]", fn)
        self.assertIn("add eax, -0x18", fn)
        self.assertIn("cmp eax, 0x7f", fn)
        self.assertIn("cmovl ecx, eax", fn)
        self.assertIn("test ecx, ecx", fn)

    def test_slot_78_is_exact_channel_lookup(self) -> None:
        fn = disasm(0x8BDD40, 0x8BDD57)

        self.assertIn("mov rax, qword ptr [rdi + 0x8a0]", fn)
        self.assertIn("movzx ecx, byte ptr [rdi + 0x8]", fn)
        self.assertIn("shl ecx, 0x5", fn)
        self.assertIn("movzx eax, byte ptr [rax + rcx + 0xd8]", fn)
        self.assertIn("ret", fn)

    def test_compact_materializer_dispatches_both_slots(self) -> None:
        fn = disasm(0x8BBA30, 0x8BBB80)

        self.assertIn("mov esi, dword ptr [rsp + 0x3c]", fn)
        self.assertIn("call qword ptr [rax + 0x70]", fn)
        self.assertIn("mov r15d, eax", fn)
        self.assertIn("call qword ptr [rax + 0x78]", fn)
        self.assertIn("mov ebx, eax", fn)
        self.assertIn("mov esi, eax", fn)
        self.assertIn("mov edx, r15d", fn)
        self.assertIn("call 0x7f8e60", fn)

    def test_runtime_evidence_matches_closed_slot_targets_and_pitch_formula(self) -> None:
        if not EVIDENCE.is_file():
            raise unittest.SkipTest(f"runtime evidence missing: {EVIDENCE}")

        rows = [json.loads(line) for line in EVIDENCE.read_text().splitlines() if line.strip()]
        slots = [row for row in rows if row.get("event") == "virtual_slot"]

        self.assertTrue(slots)
        self.assertEqual(
            {"0x1ff8330"},
            {row["vptr_offset"] for row in slots},
        )

        slot70_calls = [row for row in slots if row["phase"] == "slot70_call"]
        slot70_returns = [row for row in slots if row["phase"] == "slot70_return"]
        slot78_calls = [row for row in slots if row["phase"] == "slot78_call"]
        slot78_returns = [row for row in slots if row["phase"] == "slot78_return"]

        self.assertEqual(len(slot70_calls), len(slot70_returns))
        self.assertEqual(len(slot78_calls), len(slot78_returns))
        self.assertGreaterEqual(len(slot70_calls), 1)
        self.assertGreaterEqual(len(slot78_calls), 1)

        self.assertEqual({"0x8baa70"}, {row["target_offset"] for row in slot70_calls})
        self.assertEqual({"0x8baa70"}, {row["target_offset"] for row in slot70_returns})
        self.assertEqual({"0x8bdd40"}, {row["target_offset"] for row in slot78_calls})
        self.assertEqual({"0x8bdd40"}, {row["target_offset"] for row in slot78_returns})

        for row in slot70_returns:
            pitch_in = int(row["rsi"], 16)
            expected = max(
                0,
                min(127, pitch_in + row["pitch_adjust"] + 12 * row["scale_byte"] - 24),
            )
            self.assertEqual(expected, row["eax"])

        for row in slot78_returns:
            self.assertEqual(row["channel_value"], row["eax"])

        self.assertTrue(
            any(row.get("event") == "combined_handler" for row in rows)
        )
        self.assertTrue(
            any(row.get("event") == "multi_export" for row in rows)
        )


if __name__ == "__main__":
    unittest.main()
