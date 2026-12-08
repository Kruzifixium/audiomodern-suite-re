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
)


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


class CompactRecordFieldTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        if not BIN.is_file():
            raise unittest.SkipTest(f"reference binary missing: {BIN}")

    def test_record_04_is_forwarded_as_midi_pitch_input(self) -> None:
        asm = disasm(0x8BB390, 0x8BB4E8)
        self.assertIn("movzx edx, byte ptr [r12 + 0x4]", asm)
        self.assertIn("call 0x8bb620", asm)

    def test_record_05_is_an_export_eligibility_gate(self) -> None:
        asm = disasm(0x8BAFF0, 0x8BB120)
        self.assertIn("cmp byte ptr [r12 + 0x5], 0x0", asm)
        self.assertIn("jne 0x8bb0f0", asm)

    def test_runtime_record_04_matches_amsequencer_pitch_input(self) -> None:
        path = EVIDENCE / "virtual_slot_runtime_pack2_20261206.jsonl"
        if not path.is_file():
            raise unittest.SkipTest(f"external runtime evidence missing: {path}")

        rows = [
            json.loads(line)
            for line in path.read_text().splitlines()
            if line.strip()
        ]
        compact = [row for row in rows if row.get("event") == "compact_entry"]
        slot70 = [
            row
            for row in rows
            if row.get("event") == "virtual_slot"
            and row.get("phase") == "slot70_call"
        ]
        self.assertGreaterEqual(len(compact), 10)
        self.assertGreaterEqual(len(slot70), 10)

        paired = min(len(compact), len(slot70))
        mismatches = [
            index
            for index in range(paired)
            if compact[index]["descriptor_arg_edx"] != int(
                slot70[index]["rsi"], 16
            )
        ]
        self.assertEqual(mismatches, [])

    def test_runtime_record_05_is_zero_for_all_exported_records(self) -> None:
        path = EVIDENCE / "virtual_slot_runtime_pack2_20261206.jsonl"
        if not path.is_file():
            raise unittest.SkipTest(f"external runtime evidence missing: {path}")

        rows = [
            json.loads(line)
            for line in path.read_text().splitlines()
            if line.strip()
        ]
        records = [row for row in rows if "record_active_05" in row]
        self.assertGreaterEqual(len(records), 100)
        self.assertEqual(
            {row["record_active_05"] for row in records},
            {0},
        )


if __name__ == "__main__":
    unittest.main()
