"""Reproduce the observed 0..51 chord domain on the official VST2 trial.

Use a separately prepared Wine prefix and external state chunks; neither is
stored in this repository. No entitlement or application files are changed.
"""
from pathlib import Path
import argparse
import hashlib
import json
import os
import re
import subprocess
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "models"))
from chordjam_state_model import verified_chord_voicing


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("host", "plugin", "prefix", "chunks", "out"):
        parser.add_argument("--" + name, type=Path, required=True)
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=False)
    env = dict(os.environ, WINEPREFIX=str(args.prefix.resolve()), WINEDEBUG="-all")
    rows = []
    for chord in range(52):
        chunk = args.chunks / f"chunk_scale0_chord_{chord}.bin"
        path = args.out / f"chord_{chord}.log"
        with path.open("wb") as stream:
            proc = subprocess.run(
                ["timeout", "--kill-after=2s", "15s", str(args.host.resolve()),
                 str(args.plugin.resolve()), "60", "100", str(chunk.resolve())],
                stdout=stream, stderr=subprocess.STDOUT, env=env, check=False)
        raw = path.read_bytes()
        data = raw.decode(errors="replace")
        events = [tuple(bytes.fromhex(m)) for m in re.findall(
            r"MIDI_OUT delta=0 bytes=([0-9A-F]{2} [0-9A-F]{2} [0-9A-F]{2})", data)]
        notes = verified_chord_voicing(chord)
        expected = [(0xB0 + ch, 123, 0) for ch in range(16)]
        expected += [(0x90, note, 100) for note in notes]
        expected += [(0x80, note, 0) for note in notes]
        match = proc.returncode == 0 and events == expected and f"RESULT events={len(expected)}" in data
        rows.append(dict(chord=chord, exit=proc.returncode, match=match,
                         sha256=hashlib.sha256(raw).hexdigest(),
                         notes=[n for st,n,v in events if st == 0x90 and v]))
        print(chord, "MATCH" if match else "MISMATCH", flush=True)
        if proc.returncode:
            break
    (args.out / "matrix.json").write_text(json.dumps(rows, indent=2) + "\n")
    return int(len(rows) != 52 or not all(row["match"] for row in rows))


if __name__ == "__main__":
    raise SystemExit(main())
