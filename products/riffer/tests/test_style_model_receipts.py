from __future__ import annotations

import os
import subprocess
import sys
import unittest
from pathlib import Path


SUITE_ROOT = Path(__file__).parents[3]
EVIDENCE_ROOT = Path(
    os.environ.get(
        "RIFFER_EVIDENCE_DIR",
        "/home/kruzi/Work/Research/audiomodern-re/riffer-4.1.0/evidence",
    )
)
MODEL_ROOT = SUITE_ROOT / "products" / "riffer" / "models"

CASES = (
    ("guitar", "riffer_guitar_model.py", "guitar_calls.jsonl"),
    ("hook", "riffer_hook_model.py", "hook_renderer.jsonl"),
    ("lead_arps", "riffer_lead_arps_model.py", "lead_arps_calls.jsonl"),
    ("neon_drive", "riffer_neon_drive_model.py", "neon_rubycon_engines.jsonl"),
    ("rubycon", "riffer_rubycon_model.py", "neon_rubycon_engines.jsonl"),
)


@unittest.skipUnless(
    all(
        (MODEL_ROOT / model).is_file()
        and (EVIDENCE_ROOT / evidence).is_file()
        for _, model, evidence in CASES
    ),
    "native multi-style evidence/model set unavailable",
)
class StyleModelReceiptTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.outputs: dict[str, str] = {}
        for name, model, evidence in CASES:
            proc = subprocess.run(
                [sys.executable, str(MODEL_ROOT / model), str(EVIDENCE_ROOT / evidence)],
                cwd=str(EVIDENCE_ROOT),
                check=False,
                text=True,
                capture_output=True,
                timeout=30,
            )
            cls.outputs[name] = proc.stdout + proc.stderr
            if proc.returncode != 0:
                raise RuntimeError(
                    f"{model} failed with {proc.returncode}:\n{cls.outputs[name]}"
                )

    def test_native_style_clean_room_receipts(self) -> None:
        for name, output in self.outputs.items():
            self.assertIn("failures=0", output, name)
            self.assertNotIn("FAIL ", output, name)

    def test_receipt_breadth_is_nontrivial(self) -> None:
        expected = {
            "guitar": "guitar_calls=62",
            "hook": "hook_calls=44",
            "lead_arps": "lead_arps_calls=94",
            "neon_drive": "neon_runs=114",
            "rubycon": "rubycon_runs=74",
        }
        for name, marker in expected.items():
            self.assertIn(marker, self.outputs[name])


if __name__ == "__main__":
    unittest.main()
