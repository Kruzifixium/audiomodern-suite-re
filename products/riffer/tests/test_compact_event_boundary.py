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


class CompactEventBoundaryTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        if not BIN.is_file():
            raise unittest.SkipTest(f"reference binary missing: {BIN}")

    def test_export_transform_zeroes_compact_threshold_scratch(self) -> None:
        transform = disasm(0x8BAF80, 0x8BB080)
        materializer = disasm(0x8BBA30, 0x8BBB50)

        self.assertIn("lea r12, [rsp + 0xd8]", transform)
        self.assertIn("mov edx, 0x4000", transform)
        self.assertIn("call 0x1a9390", transform)
        self.assertIn("mov qword ptr [rsp + 0xc0], r12", transform)

        self.assertIn("mov rcx, qword ptr [r13 + 0x18]", materializer)
        self.assertIn("ucomisd xmm0, qword ptr [rcx + rdx]", materializer)
        self.assertIn("mov ecx, 0x1", materializer)
        self.assertIn("mov ecx, 0xf", materializer)

    def test_upstream_compact_record_is_packed_directly_into_start_end(self) -> None:
        transform = disasm(0x8BB280, 0x8BB460)

        self.assertIn("movzx eax, word ptr [r12]", transform)
        self.assertIn("imul r13d, ecx, 0x64", transform)
        self.assertIn("shl r13, 0x20", transform)
        self.assertIn("mov eax, r14d", transform)
        self.assertIn("or rax, r13", transform)
        self.assertIn("mov qword ptr [rsp + 0x18], rax", transform)
        self.assertIn("call 0x8bb620", transform)

        # The exact +0x00/+0x02 source-field relationship is closed from
        # runtime pre-pack/post-pack evidence, not from a single direct load.

    def test_runtime_threshold_scratch_is_zero_and_compact_record_maps_exactly(self) -> None:
        threshold_evidence = EVIDENCE / "virtual_slot_runtime_deep2_20261206.jsonl"
        pack_evidence = EVIDENCE / "virtual_slot_runtime_pack2_20261206.jsonl"
        if not threshold_evidence.is_file() or not pack_evidence.is_file():
            raise unittest.SkipTest(
                "external runtime evidence missing; set RIFFER_EVIDENCE_DIR"
            )

        threshold_rows = [
            json.loads(line)
            for line in threshold_evidence.read_text().splitlines()
            if line.strip()
        ]
        slot70 = [
            row
            for row in threshold_rows
            if row.get("event") == "virtual_slot"
            and row.get("phase") == "slot70_call"
        ]
        self.assertGreaterEqual(len(slot70), 1)
        self.assertTrue(all(row["thresholds"] == [0.0] * 16 for row in slot70))
        self.assertTrue(all(row["normalized_value"] >= 0.0 for row in slot70))

        pack_rows = [
            json.loads(line)
            for line in pack_evidence.read_text().splitlines()
            if line.strip()
        ]
        pre = {
            row["record"]: row
            for row in pack_rows
            if row.get("event") == "pre_pack"
        }
        post = {
            row["record"]: row
            for row in pack_rows
            if row.get("event") == "post_pack"
        }

        common = set(pre) & set(post)
        self.assertGreaterEqual(len(common), 10)

        for record in common:
            before = pre[record]
            after = post[record]
            self.assertEqual(
                after["packed_start_u32"],
                before["record_start_u16"],
                record,
            )
            self.assertEqual(
                after["packed_end_u32"] - after["packed_start_u32"],
                before["record_span_u16"],
                record,
            )


if __name__ == "__main__":
    unittest.main()
