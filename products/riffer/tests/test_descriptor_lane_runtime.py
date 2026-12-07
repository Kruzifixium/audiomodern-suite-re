from __future__ import annotations

import json
import os
import struct
import unittest
from pathlib import Path


EVIDENCE = Path(
    os.environ.get(
        "RIFFER_EVIDENCE_DIR",
        "/home/kruzi/Work/Research/audiomodern-re/riffer-4.1.0/evidence",
    )
)


def load_rows(name: str) -> list[dict]:
    path = EVIDENCE / name
    if not path.is_file():
        raise unittest.SkipTest(f"external runtime evidence missing: {path}")
    return [
        json.loads(line)
        for line in path.read_text().splitlines()
        if line.strip()
    ]


def descriptor_i32(row: dict, offset: int) -> int:
    return struct.unpack_from("<i", bytes.fromhex(row["desc"]), offset)[0]


class DescriptorLaneRuntimeTests(unittest.TestCase):
    def test_broader_descriptor_receipt_is_model_verified(self) -> None:
        rows = load_rows("descriptor_lanes_runtime_20261206.jsonl")
        self.assertEqual(len(rows), 199)
        self.assertTrue(all("desc" in row and "rolls" in row for row in rows))
        self.assertTrue(all(row["step"] >= -1 for row in rows))

    def test_cfg_34_and_38_change_descriptor_degree_output(self) -> None:
        rows = load_rows("descriptor_targeted_runtime_20261206.jsonl")
        for lane in ("34", "38"):
            groups = {
                value: [
                    row
                    for row in rows
                    if row.get("row") == f"cfg:{lane}:f:{value}"
                ]
                for value in ("0.0", "0.5", "1.0")
            }
            self.assertTrue(all(len(group) >= 30 for group in groups.values()))
            output_sets = {
                value: {descriptor_i32(row, 0) for row in group}
                for value, group in groups.items()
            }
            self.assertGreater(len(output_sets["0.0"]), 1)
            self.assertGreater(len(output_sets["0.5"]), 1)
            self.assertGreater(len(output_sets["1.0"]), 1)
            self.assertNotEqual(
                output_sets["0.0"],
                output_sets["1.0"],
                f"cfg+0x{lane} failed differential output separation",
            )

    def test_cfg_3c_changes_descriptor_vertical_output(self) -> None:
        rows = load_rows("descriptor_targeted_runtime_20261206.jsonl")
        groups = {
            value: [
                row
                for row in rows
                if row.get("row") == f"cfg:3c:f:{value}"
            ]
            for value in ("0.0", "0.5", "1.0")
        }
        self.assertTrue(all(len(group) >= 30 for group in groups.values()))
        output_sets = {
            value: {descriptor_i32(row, 4) for row in group}
            for value, group in groups.items()
        }
        self.assertGreater(len(output_sets["0.0"]), 1)
        self.assertGreater(len(output_sets["0.5"]), 1)
        self.assertGreater(len(output_sets["1.0"]), 1)
        self.assertNotEqual(
            output_sets["0.0"],
            output_sets["1.0"],
            "cfg+0x3c failed differential descriptor+0x04 separation",
        )

    def test_cfg_4c_changes_descriptor_degree_output(self) -> None:
        rows = load_rows("descriptor_4c_deep_20261206.jsonl")
        groups = {
            value: [
                row
                for row in rows
                if row.get("row") == f"cfg:4c:f:{value}"
            ]
            for value in ("0.0", "0.5", "1.0")
        }
        self.assertTrue(all(len(group) >= 25 for group in groups.values()))
        output_sets = {
            value: {descriptor_i32(row, 0) for row in group}
            for value, group in groups.items()
        }
        self.assertTrue(all(len(values) > 1 for values in output_sets.values()))
        self.assertNotEqual(
            output_sets["0.0"],
            output_sets["1.0"],
            "cfg+0x4c failed differential descriptor+0x00 separation",
        )

    def test_cfg_4c_receipt_is_exercised_but_not_overclaimed(self) -> None:
        rows = load_rows("descriptor_targeted_runtime_20261206.jsonl")
        for value in ("0.0", "0.5", "1.0"):
            group = [
                row
                for row in rows
                if row.get("row") == f"cfg:4c:f:{value}"
            ]
            self.assertGreaterEqual(len(group), 30)
            self.assertTrue(all(bytes.fromhex(row["desc"])[10] == 0 for row in group))


if __name__ == "__main__":
    unittest.main()
