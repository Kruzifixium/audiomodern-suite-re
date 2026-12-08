from __future__ import annotations

import os
import shutil
import struct
import subprocess
import unittest
from pathlib import Path


BIN = Path(os.environ.get("RIFFER_REFERENCE_BIN", Path.home() / ".local/opt/audiomodern/riffer4/Riffer 4.orig-20261205"))
OBJDUMP = shutil.which("llvm-objdump")


@unittest.skipUnless(BIN.is_file() and OBJDUMP, "local Riffer reference binary / llvm-objdump unavailable")
class DescriptorLaneRoleTests(unittest.TestCase):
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

    def test_degree_randomizer_uses_cfg_34_and_38(self) -> None:
        asm = self.disasm(0x8E64F5, 0x8E6520)
        self.assertIn("[r14 + 0x38]", asm)
        self.assertIn("[r14 + 0x34]", asm)
        self.assertIn("0x8e8f50", asm)
        self.assertIn("[rbx]", asm)

        asm = self.disasm(0x8E64F5, 0x8E6520) + self.disasm(0x8E6200, 0x8E6330)
        self.assertIn("0x9ea004", asm.lower())
        self.assertIn("0xa5e674", asm.lower())

    def test_octave_lane_reads_cfg_3c_and_writes_descriptor_04(self) -> None:
        asm = self.disasm(0x8E6200, 0x8E6500)
        self.assertIn("[r14 + 0x3c]", asm)
        self.assertIn("[rbp + 0x8]", asm)
        self.assertIn("[rbx + 0x4]", asm)

    def test_cfg_4c_enters_log_random_degree_path(self) -> None:
        asm = self.disasm(0x8E668A, 0x8E6989)
        self.assertIn("[r14 + 0x4c]", asm)
        self.assertIn("0x8e47a0", asm)
        self.assertIn("0x9ea014", asm)
        self.assertIn("[rbx]", asm)

    def test_descriptor_model_tracks_known_roll_fields(self) -> None:
        model = Path(__file__).parents[1] / "models" / "riffer_step_descriptor_model.py"
        text = model.read_text()
        self.assertIn("descriptor", text)
        self.assertIn("0x0a", text)
        self.assertIn("0x0c", text)
        self.assertIn("0x10", text)


if __name__ == "__main__":
    unittest.main()
