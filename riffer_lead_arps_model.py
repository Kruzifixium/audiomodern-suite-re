#!/usr/bin/env python3
"""Clean-room model of Riffer 4.1.0's "Lead Arps" generator 0x8c2fb0
(work in progress: stage 1 = arp mode and sub-variant selection), plus a
checker for probe_lead_arps.gdb.py captures.

0x8c2fb0 builds nine float32 weights from the style knobs (style +0x28 d,
+0x2c a, +0x30 b, +0x34 c; constants 0xa5d1c0..0xa5d1fc, 0xa310c0/0xa2cee0),
picks a mode with 0x8d61a0 (one generate_canonical<float> = one 32-bit MT
draw, first index whose running sum reaches u * sum) and rolls the mode's
sub-variant with a second float canonical. The per-mode phrase code behind
the jump table 0xa5d500 is not modelled yet.
"""
from __future__ import annotations

import json
import struct
import sys

import numpy as np

from riffer_hook_model import MT

f32 = np.float32
TWO32 = f32(4294967296.0)


def ucanon_f(g: MT) -> np.float32:
    """generate_canonical<float, 24> on a 32-bit engine: one draw."""
    u = f32(f32(g()) / TWO32)
    return u if u < f32(1.0) else np.nextafter(f32(1.0), f32(0.0))


def weights(d, a, b, c) -> list:
    one = f32(1.0)
    return [a * f32(0.08) + f32(0.10), c * f32(0.05) + f32(0.12), (one - a) * f32(0.10) + f32(0.13),
            c * f32(0.08) + f32(0.10), d * f32(0.12) + f32(0.07), (one - d) * f32(0.14) + f32(0.12),
            b * f32(0.06) + f32(0.08), d * f32(0.06) + f32(0.10), f32(0.14) * d + f32(0.08)]


def pick(ws: list, g: MT) -> int:
    """0x8d61a0: weighted index (negative weights count as 0)."""
    ws = [w if w > 0 else f32(0.0) for w in ws]
    total = f32(0.0)
    for w in ws:
        total = f32(total + w)
    u = ucanon_f(g)
    acc = f32(0.0)
    for i, w in enumerate(ws):
        acc = f32(acc + w)
        if f32(f32(u * total) + f32(0.0)) <= acc:
            return i
    return len(ws) - 1


MODE8_SUB = (4, 9, 1, 6)     # 0xa5d370
MODE8_W = (f32(0.25), f32(0.25), f32(0.13), f32(0.12), f32(0.25))   # 0xa5dbc8


def select_mode(style: bytes, g: MT) -> tuple[int, int]:
    d, a, b, c = (f32(x) for x in struct.unpack_from("<4f", style, 0x28))
    mode = pick(weights(d, a, b, c), g)
    if mode == 8:
        k = pick(list(MODE8_W), g)
        return 8, MODE8_SUB[k] if k < 4 else 8
    u = ucanon_f(g)
    half, f55 = f32(0.5), f32(0.55)
    sub = {0: 4 if half <= u else 0,
           1: 2 if u < half else 0,
           2: 2 if f55 <= u else 1,
           3: 6 if u < f55 else 3,
           4: 8 if u < f32(d * f32(0.2) + f55) else 4,
           5: 7 if u < half else 2,
           6: 3 if f55 <= u else 1,
           7: 5 if f55 <= u else 3}[mode]
    return mode, sub


def check(path: str) -> int:
    fails, n, seen = [], 0, {}
    for i, line in enumerate(open(path)):
        r = json.loads(line)
        if r.get("bp") != "lead_arps" or "mode" not in r:
            continue
        n += 1
        m = bytes.fromhex(r["mt"])
        g = MT(list(struct.unpack_from("<624Q", m, 0)), struct.unpack_from("<Q", m, 0x1380)[0])
        got = (r["mode"], r["sub"])
        want = select_mode(bytes.fromhex(r["style"]), g)
        seen[got] = seen.get(got, 0) + 1
        if got != want or g.i != r["mt_index_mode"]:
            fails.append(f"#{i}: (mode, sub) {got} model {want}; MT index {r['mt_index_mode']} model {g.i}")
    print(f"lead_arps_calls={n} modes={dict(sorted(seen.items()))} failures={len(fails)}")
    for f in fails[:20]:
        print("  FAIL", f)
    return 1 if fails or not n else 0


if __name__ == "__main__":
    sys.exit(check(sys.argv[1]))
