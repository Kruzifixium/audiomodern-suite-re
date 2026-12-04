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
from riffer_swing_fill_model import uniform_int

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


# ------------------------------------------------------------ stage 2: rhythm
_RAW = None


def _raw() -> bytes:
    global _RAW
    if _RAW is None:
        _RAW = open("/home/kruzi/.local/opt/audiomodern/riffer4/Riffer 4", "rb").read()
    return _RAW


# rhythm-cell tables {start, len, f32 value}, (short <= 8 half-steps, long otherwise): (addr, size)
CELL_TABLES = {
    "P1": ((0xA5DBDC, 0x3C), (0xA5DC18, 0x78)),   # 0x8d63b0
    "P2": ((0xA5DC90, 0x24), (0xA5DCB4, 0x54)),   # 0x8d64d0
    "P3": ((0xA5DD08, 0x30), (0xA5DD38, 0x48)),   # 0x8d65c0
    "P4": ((0xA5DD80, 0x24), (0xA5DDA4, 0x54)),   # 0x8d6b90
    "P5": ((0xA5DDF8, 0x24), (0xA5DE1C, 0x3C)),   # 0x8d6c80
    "P6": ((0xA5DE58, 0x30), (0xA5DE88, 0x60)),   # 0x8d6ee0
    "P7": ((0xA5DFA8, 0x48), (0xA5DFF0, 0x84)),   # 0x8d6fe0
    "T6": ((0xA5DEE8, 0x3C), (0xA5DF24, 0x84)),   # mode 6, inline
}


def cells_from(b: bytes) -> list[tuple]:
    return [struct.unpack_from("<iiI", b, o) for o in range(0, len(b), 12)]


def clip(cells: list[tuple], half: int) -> list[tuple]:
    """0x8d58c0: drop cells starting at or after `half`, clamp lengths, stable-sort by start."""
    out = []
    for start, length, val in cells:
        s = max(start, 0)
        if s <= half and half - s != 0:
            out.append((s, max(min(length, half - s), 1), val))
    return sorted(out, key=lambda c: c[0])


def prim(name: str, half: int) -> list[tuple]:
    addr, size = CELL_TABLES[name][0 if half < 9 else 1]
    return clip(cells_from(_raw()[addr:addr + size]), half)


def shift(cells: list[tuple], k: int, half: int) -> list[tuple]:
    """0x8d6d60."""
    return clip([(s + k, l, v) for s, l, v in cells], half)


def candidates(mode: int, half: int) -> list[list[tuple]]:
    P = lambda n: prim(n, half)
    return {0: lambda: [P("P1"), P("P2"), P("P3")],
            1: lambda: [P("P2"), P("P4"), P("P5")],
            2: lambda: [P("P5"), shift(P("P5"), 1, half), P("P2")],
            3: lambda: [P("P4"), P("P2")],
            4: lambda: [P("P6"), P("P3")],
            5: lambda: [P("P5"), shift(P("P5"), 2, half)],
            6: lambda: [P("T6"), P("P5")],
            7: lambda: [P("P1"), P("P2"), P("P5")]}.get(mode, lambda: [P("P3"), P("P6"), P("P4")])()


def rhythms(style: bytes, mode: int, sub: int, half: int, g: MT):
    """0x8c43ae..0x8c4d00: candidate pick, thinning/extension, variation, clip; rhythm B."""
    d, a, _b, c = (f32(x) for x in struct.unpack_from("<4f", style, 0x28))
    cands = candidates(mode, half)
    idx = uniform_int(g, 0, len(cands) - 1) if cands else 0
    cells = list(cands[idx]) if cands else []
    if a >= f32(0.35) or len(cells) < 5:
        if a > f32(0.8) and half > 7:
            cells += prim("P7", half)
    else:
        cells = cells[0::2]
    if c > f32(0.65):
        t = min(max(d, f32(0.0)), f32(1.0))
        if ucanon_f(g) < t:
            cells = shift(cells, 1, half)
    A = clip(cells, half)
    if sub == 1:
        B = prim("P7", half)
    elif sub == 2:
        B = shift(A, 1, half)
    elif sub == 5:
        B = prim("P2", half) if a <= f32(0.5) else prim("P7", half)
    elif sub == 6:
        B = prim("P4", half)
    elif sub == 8:
        B = prim("P6", half)
    elif sub == 9:
        B = prim("P3", half)
    else:
        B = list(A) if A else prim("P2", half)
    return cands, idx, A, B


def check(path: str) -> int:
    fails, n, seen = [], 0, {}
    n_stage = 0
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
            continue
        stages = r.get("stages", [])
        if stages:
            sa = {x["at"]: x for x in stages[:3]}
            half = sa["cands"]["half"]
            cands, idx, A, B = rhythms(bytes.fromhex(r["style"]), *got, half, g)
            n_stage += 1
            gc = [cells_from(bytes.fromhex(h)) for h in sa["cands"]["cands"]]
            if gc != cands or sa["cands"]["idx"] != idx:
                fails.append(f"#{i}: mode {got} candidates/idx differ (idx {sa['cands']['idx']} model {idx})")
            elif cells_from(bytes.fromhex(sa["rhythm_a"]["cells"])) != A:
                fails.append(f"#{i}: mode {got} rhythm A differs")
            elif "rhythm_b" in sa and cells_from(bytes.fromhex(sa["rhythm_b"]["cells"])) != B:
                fails.append(f"#{i}: mode {got} rhythm B differs")
            elif sa["rhythm_a"]["mt_index"] != g.i:
                fails.append(f"#{i}: MT index after rhythm A {sa['rhythm_a']['mt_index']} model {g.i}")
    print(f"lead_arps_calls={n} rhythm_stage_checked={n_stage} modes={dict(sorted(seen.items()))} "
          f"failures={len(fails)}")
    for f in fails[:20]:
        print("  FAIL", f)
    return 1 if fails or not n else 0


if __name__ == "__main__":
    sys.exit(check(sys.argv[1]))
