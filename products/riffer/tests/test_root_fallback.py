from __future__ import annotations

import os
import shutil
import subprocess
import unittest
from pathlib import Path


BIN = Path(os.environ.get("RIFFER_REFERENCE_BIN", Path.home() / ".local/opt/audiomodern/riffer4/Riffer 4.orig-20261205"))
OBJDUMP = shutil.which("llvm-objdump")


@unittest.skipUnless(BIN.is_file() and OBJDUMP, "local Riffer reference binary / llvm-objdump unavailable")
class RootFallbackTests(unittest.TestCase):
    def disasm(self, start: int, stop: int) -> str:
        proc = subprocess.run(
            [
                OBJDUMP,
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

    def test_root_fallback_has_exact_two_call_sites(self) -> None:
        full = subprocess.run(
            [OBJDUMP, "-d", "--x86-asm-syntax=intel", str(BIN)],
            check=True,
            text=True,
            capture_output=True,
        ).stdout
        calls = [line for line in full.splitlines() if "call" in line and "8daa60" in line]
        self.assertEqual(len(calls), 2)
        self.assertIn("8ac38f", calls[0])
        self.assertIn("8accb2", calls[1])

    def test_fallback_scans_at_most_24_offsets(self) -> None:
        asm = self.disasm(0x8DAA60, 0x8DAB73)
        self.assertIn("cmp	r12d, 0x19", asm)
        self.assertIn("inc	r12d", asm)
        self.assertIn("dec	r15d", asm)
        self.assertIn("call	0x841590", asm)

    def test_fallback_clamps_candidate_to_three_input_bounds(self) -> None:
        asm = self.disasm(0x8DAA60, 0x8DAB73)
        self.assertIn("cmovl	r13d, ecx", asm)
        self.assertIn("cmovl	r13d, edx", asm)
        self.assertIn("cmovl	ecx, ebx", asm)
        self.assertIn("cmovl	ecx, ebp", asm)
        self.assertIn("mov	eax, ebx", asm)

    def test_fill_callsite_passes_track_and_style_bounds(self) -> None:
        asm = self.disasm(0x8ACC92, 0x8ACCB7)
        self.assertIn("lea\trdi, [rax + 0x8a8]", asm)
        self.assertIn("mov\tesi, dword ptr [rax + 0x8]", asm)
        self.assertIn("mov\tedx, dword ptr [rax + 0x10]", asm)
        self.assertIn("mov\tecx, dword ptr [rax + 0x14]", asm)
        self.assertIn("call\t0x8daa60", asm)

    def test_lookup_helper_is_tree_based_and_bounded_to_midi_range(self) -> None:
        asm = self.disasm(0x841590, 0x8417D3)
        self.assertIn("cmp	r9d, 0x7f", asm)
        self.assertIn("cmp	edx, 0x7f", asm)
        self.assertIn("[r14 + 8*r15 + 0x10]", asm)
        self.assertIn("mov	dword ptr [rax], r14d", asm)


if __name__ == "__main__":
    unittest.main()
