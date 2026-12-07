from __future__ import annotations

import os
import subprocess
import sys
import unittest
from pathlib import Path


REPO = Path(__file__).resolve().parents[1]
VERIFY = REPO / "tools" / "deep_re_verify.py"
EVIDENCE = Path("/home/kruzi/Work/Research/audiomodern-re/riffer-4.1.0/evidence")


class DeepReVerifyRunnerTests(unittest.TestCase):
    def test_verifier_runs_from_repo_root_with_clean_room_models(self) -> None:
        env = os.environ.copy()
        env["RIFFER_EVIDENCE_DIR"] = str(EVIDENCE)
        proc = subprocess.run(
            [sys.executable, str(VERIFY), "-k", "test_model_duration_cases"],
            cwd=REPO.parent.parent,
            text=True,
            capture_output=True,
            check=False,
            env=env,
        )
        self.assertEqual(
            proc.returncode,
            0,
            proc.stdout + "\n" + proc.stderr,
        )


if __name__ == "__main__":
    unittest.main()
