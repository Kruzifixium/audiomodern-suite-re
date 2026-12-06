#!/usr/bin/env python3
"""Clean-room model of how Riffer 4.1.0 builds the StepSequencer generator
config (RDX of 0x8e4ae0) from the processor's UI state, plus a checker for
probe_ui_config.gdb.py captures.

Chain (static): INSTANT ("Instant Random") picks a style name per track ->
0x8a7dc0 builds a style object from the processor (key +0x8a9, scale +0x8aa,
note range +0x910, loop start/end +0x74d/+0x74e) and a per-style handler
(jump table 0xa5d48c) -> 0x8a8410 dispatches on the style id (jump table
0xa5d4ac); only id 0 "Pulse" reaches 0x8a8c64, which copies the style object
into the generator config, runs 0x8e4960 and calls 0x8e4ae0 with profile 5.

Only key, scale, note range and loop length come from the UI; every shaping
float/int consumed by 0x8e6250/0x8e7290 is a Pulse preset constant.
"""
from __future__ import annotations

import json
import struct
import sys

STYLE_SEED_PROFILE = 5           # 0x8a8d1f: movabs 0x500000000 -> cfg +0x54=0, +0x58=5
TOTAL_BEATS = 8.0                # 0x8a7faa (style +0x18) and numerator 0xa5d380
SCALE_CLASS = [8, 0, 1, 4, 6, 5, 9, 9, 2, 3, 9, 7]  # 0xa5e624, index = UI scale id - 2
SCALE_DEFAULT = 9                # out-of-table ids (e.g. Chromatic = 1)
STYLE_DENSITY = 0.6              # 0xa5ec70[0] (Pulse) -> style +0x28 -> cfg +0x28

# Pulse handler 0x8a816f (+ common tail 0x8a82a6 clamps), as cfg offsets
PULSE_F32 = {
    0x2C: 0.7,    # style +0x2c  (0xa5cde0[0] / 0xa28d98, clamp 0..1)
    0x30: 0.85,   # style +0x34  (0xa5cde0[2] / 0x9ea11c, clamp 0..1)
    0x34: 0.14,   # style +0x38  (0xa5cde0[3])
    0x38: 0.82,   # style +0x3c  (0xa5cdf0[0])
    0x3C: 0.78,   # style +0x40
    0x40: 0.55,   # style +0x44
    0x44: 0.72,   # style +0x48  (0xa5ce10[0], clamp 0..1)
    0x48: 0.72,   # style +0x4c  (0xa5ce10[1], clamp 0.05..1.5)
    0x4C: 0.82,   # style +0x50  (0xa5ce00[1])
    0x50: 0.0,    # style +0x54  (swing/onset input; the UI SWING knob is NOT copied)
}
PULSE_I32 = {0x54: 0, 0x58: STYLE_SEED_PROFILE, 0x5C: 96, 0x60: 8, 0x64: 14, 0x68: 1}
PULSE_BYTES = {0x6C: 1, 0x6D: 1, 0x6E: 1, 0x6F: 0}   # style +0x69/+0x6a/+0x6b/+0x6e


def _i32(x: int) -> int:
    return (x + 2**31) % 2**32 - 2**31


def _div12(x: int) -> int:
    """unsigned 32-bit x / 12 via the 0xaaaaaaab >> 35 multiply."""
    return ((x & 0xFFFFFFFF) * 0xAAAAAAAB) >> 35


def root_note(key: int, lo: int, hi: int) -> int:
    """Transliteration of 0x8a7ea3..0x8a7f77 (style +0x08 -> cfg +0x00):
    the key's pitch class placed inside [lo, hi], near the range midpoint."""
    s = _i32(lo + hi)
    mid = 0 if s < -1 else min(int(s / 2), 127)
    q = int(mid / 12)
    pcm = mid - 12 * q
    edi = mid + key
    r9 = max(edi - pcm, lo)
    r10 = r9 - 12 * q - key
    c = int(r10 != 0)
    k = _div12(r10 - c) + c
    cand = _i32(edi + 12 * k)
    edi2 = cand - pcm
    r9 = min(hi, edi2) + pcm
    r8 = _i32(cand - r9 + 11)
    r9 = -12 * _div12(r8)
    out = r9 + edi2 if r9 + edi2 >= 0 else r9 + edi2 + 12
    return max(0, min(127, out))


def span_class(lo: int, hi: int) -> int:
    """0x8a8ca7..0x8a8ccf: cfg +0x10 from the note-range width."""
    w = hi - lo
    if w < 13:
        return 0
    if w < 25:
        return 1
    return 2 if w < 44 else 3


def scale_class(scale_id: int) -> int:
    i = scale_id - 2
    return SCALE_CLASS[i] if 0 <= i < len(SCALE_CLASS) else SCALE_DEFAULT


def expected_cfg(key: int, scale_id: int, lo: int, hi: int, loop_start: int, loop_end: int) -> bytes:
    """cfg bytes +0x00..+0x6f for the Pulse path (+0x70 is the per-call seed)."""
    b = bytearray(0x70)
    length = max(1, (loop_end - loop_start + 1) & 0xFF)
    struct.pack_into("<6i", b, 0, root_note(key, lo, hi), scale_class(scale_id),
                     max(0, min(127, lo)), max(0, min(127, hi)), span_class(lo, hi), 0)
    struct.pack_into("<dd", b, 0x18, TOTAL_BEATS, TOTAL_BEATS / length)
    struct.pack_into("<f", b, 0x28, STYLE_DENSITY)
    for off, v in PULSE_F32.items():
        struct.pack_into("<f", b, off, v)
    for off, v in PULSE_I32.items():
        struct.pack_into("<i", b, off, v)
    for off, v in PULSE_BYTES.items():
        b[off] = v
    return bytes(b)


def check(path: str) -> int:
    recs = [json.loads(line) for line in open(path)]
    fails: list[str] = []
    n = 0
    covered = {"key": set(), "scale": set(), "len": set(), "span": set()}
    for prev, cur in zip(recs, recs[1:]):
        if "gen" not in cur:
            continue
        if prev.get("style") != "Pulse":
            fails.append(f"gen {cur['gen']}: preceded by style {prev.get('style')!r}, expected Pulse")
            continue
        n += 1
        raw = bytes.fromhex(cur["raw"])
        if cur.get("norm") and bytes.fromhex(cur["norm"]) != raw[:0x78]:
            fails.append(f"gen {cur['gen']}: config changed between 0x8e4ae0 and 0x8e6250")
        lo, hi = prev["range"]
        ls, le = prev["loop"]
        exp = expected_cfg(prev["key"], prev["scale"], lo, hi, ls, le)
        for off in range(0, 0x70, 4):
            if raw[off:off + 4] != exp[off:off + 4]:
                fails.append(f"gen {cur['gen']} [{cur['label']}]: +{off:#x} got {raw[off:off+4].hex()} "
                             f"expected {exp[off:off+4].hex()}")
        covered["key"].add(prev["key"])
        covered["scale"].add(prev["scale"])
        covered["len"].add(le - ls + 1)
        covered["span"].add(span_class(lo, hi))
    print(f"pulse_generations={n} " + " ".join(f"{k}={sorted(v)}" for k, v in covered.items()) +
          f" failures={len(fails)}")
    for f in fails[:30]:
        print("  FAIL", f)
    return 1 if fails or not n else 0


if __name__ == "__main__":
    sys.exit(check(sys.argv[1]))
