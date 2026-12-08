from __future__ import annotations

import os
import subprocess
import unittest
from pathlib import Path


BIN = Path(os.environ.get("RIFFER_REFERENCE_BIN", Path.home() / ".local/opt/audiomodern/riffer4/Riffer 4.orig-20261205"))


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


class CompactEventMaterializerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        if not BIN.is_file():
            raise unittest.SkipTest(f"reference binary missing: {BIN}")

    def test_8bb620_consumes_descriptor_lane_and_selected_value(self) -> None:
        transform = disasm(0x8BAF80, 0x8BB520)
        record = disasm(0x8BB620, 0x8BBB90)

        self.assertIn("movzx edx, byte ptr [r12 + 0x4]", transform)
        self.assertIn("lea rsi, [rsp + 0x18]", transform)
        self.assertIn("call 0x8bb620", transform)

        self.assertIn("mov dword ptr [rsp + 0x38], ecx", record)
        self.assertIn("mov dword ptr [rsp + 0x3c], edx", record)
        self.assertIn("movzx eax, word ptr [rbp]", record)
        self.assertIn("mov ecx, dword ptr [rbp + 0x4]", record)

    def test_8bb620_maps_positions_through_thresholds_and_virtual_selectors(self) -> None:
        record = disasm(0x8BB980, 0x8BBB90)

        self.assertIn("mov r13, qword ptr [rax + 0x8]", record)
        self.assertIn("mov rcx, qword ptr [r13 + 0x18]", record)
        self.assertIn("call qword ptr [rax + 0x70]", record)
        self.assertIn("call qword ptr [rax + 0x78]", record)

        for offset in (
            "0x8",
            "0x10",
            "0x18",
            "0x20",
            "0x28",
            "0x30",
            "0x38",
            "0x40",
            "0x48",
            "0x50",
            "0x58",
            "0x60",
            "0x68",
            "0x70",
            "0x78",
        ):
            self.assertIn(f"qword ptr [rax + {offset}]", record)

    def test_note_on_constructor_consumes_three_midi_bytes(self) -> None:
        helper = disasm(0x7F8E60, 0x7F8EB0)
        record = disasm(0x8BBB60, 0x8BBB90)

        self.assertIn("mov esi, 0x90", helper)
        self.assertIn("mov byte ptr [rdi], sil", helper)
        self.assertIn("and dl, 0x7f", helper)
        self.assertIn("mov byte ptr [rdi + 0x1], dl", helper)
        self.assertIn("mov byte ptr [rdi + 0x2], r8b", helper)

        self.assertIn("mov edx, r15d", record)
        self.assertIn("mov ecx, dword ptr [rsp + 0x18]", record)
        self.assertIn("call 0x7f8e60", record)


if __name__ == "__main__":
    unittest.main()
