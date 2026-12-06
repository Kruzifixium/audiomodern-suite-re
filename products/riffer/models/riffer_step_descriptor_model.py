#!/usr/bin/env python3
"""Clean-room model of the articulation rolls in Riffer 4.1.0's step-descriptor
builder 0x8e6250 (descriptor bytes +0x08/+0x09/+0x0a, repeats +0x0c, gate
multiplier +0x10), plus a checker for probe_step_descriptor.gdb.py captures.

Each roll is a Bernoulli trial `hit = clamp(p, 0, 1) >= u` with u drawn from
std::generate_canonical<float> on the generator's MT19937. The checker verifies
that the captured p equals the model's p bit-exactly (float32) and that every
descriptor field follows from the captured (p, u) pairs.
"""
from __future__ import annotations

import json
import struct
import sys

import numpy as np

f32 = np.float32
K_ONBEAT_ACCENT = f32(0.72)   # 0xa2ce5c
K_ACCENT_SCALE = f32(0.32)    # 0xa2cf20 (times prof +0x04)
K_ACCENT_BASE = f32(0.18)     # 0xa2cf0c
K_TIE_BASE = f32(0.55)        # 0x9ea0ac (added to cfg +0x28)
K_HALF = f32(0.5)             # 0x9ea024
K_REPEAT_SCALE = f32(0.9)     # 0x9ea154 (times cfg +0x28)
K_REPEAT_BASE = f32(0.35)     # 0xa2b0b4
K_TRIPLE = f32(0.78)          # 0xa5e660: u > 0.78 -> 3 repeats
K_GATE_ACCENT = f32(1.08)     # 0xa5d3d0[1]
K_GATE_PLAIN = f32(1.0)       # 0xa5d3d0[0]
K_GATE_LEGATO = f32(0.35)     # 0xa2b0b4


def clamp01(x) -> np.float32:
    return f32(min(f32(1.0), max(f32(0.0), f32(x))))


def p_accent(cfg: bytes, prof: bytes, step: int) -> np.float32:
    a = f32(struct.unpack_from("<f", cfg, 0x44)[0])
    if step & 3 == 0:
        k = K_ONBEAT_ACCENT
    else:
        k = f32(f32(f32(struct.unpack_from("<f", prof, 0x04)[0]) * K_ACCENT_SCALE) + K_ACCENT_BASE)
    return clamp01(f32(a * k))


def p_tie(cfg: bytes, prof: bytes) -> np.float32:
    if not cfg[0x6E]:
        return f32(0.0)
    c28 = f32(struct.unpack_from("<f", cfg, 0x28)[0])
    return clamp01(f32(f32(c28 + K_TIE_BASE) * f32(struct.unpack_from("<f", prof, 0x10)[0])))


def p_flag_a(cfg: bytes, prof: bytes) -> np.float32:
    c48 = f32(struct.unpack_from("<f", cfg, 0x48)[0])
    return clamp01(f32(f32(struct.unpack_from("<f", prof, 0x14)[0]) * f32(f32(c48 * K_HALF) + K_HALF)))


def p_repeat(cfg: bytes, prof: bytes) -> np.float32:
    c28 = f32(struct.unpack_from("<f", cfg, 0x28)[0])
    return clamp01(f32(f32(f32(c28 * K_REPEAT_SCALE) + K_REPEAT_BASE) * f32(struct.unpack_from("<f", prof, 0x18)[0])))


def expected_descriptor(cfg: bytes, prof: bytes, step: int, nxt: int, rolls: dict) -> dict:
    """Descriptor implied by the model given the captured uniforms."""
    accent = bool(p_accent(cfg, prof, step) >= f32(rolls["accent"][1]))
    tie = flag_a = False
    plain = True  # neither tie nor flag_a (r13b in the binary)
    if step + 1 == nxt:
        tie = bool(p_tie(cfg, prof) >= f32(rolls["tie"][1]))
        if not tie:
            flag_a = bool(p_flag_a(cfg, prof) >= f32(rolls["flag_a"][1]))
        plain = not tie and not flag_a
    repeats = 1
    if cfg[0x6F] and plain and p_repeat(cfg, prof) >= f32(rolls["repeat"][1]):
        repeats = 3 if K_TRIPLE < f32(rolls["repeat_count"][1]) else 2
    if struct.unpack_from("<i", cfg, 0x58)[0] == 6:
        repeats = 1
    gate = f32((K_GATE_ACCENT if accent else K_GATE_PLAIN) + (f32(0) if plain else K_GATE_LEGATO))
    return {"accent": int(accent), "tie": int(tie), "flag_a": int(flag_a), "repeats": repeats,
            "gate_mul": float(gate)}


def expected_rolls(cfg: bytes, step: int, nxt: int, tie: bool, plain: bool) -> set[str]:
    want = {"accent"}
    if step + 1 == nxt:
        want.add("tie")
        if not tie:
            want.add("flag_a")
    if cfg[0x6F] and plain:
        want.add("repeat")
    return want


def check(path: str) -> int:
    fails: list[str] = []
    n = 0
    stats = {"accent": [0, 0.0], "tie": [0, 0.0], "flag_a": [0, 0.0], "repeat": [0, 0.0]}
    with open(path) as fh:
        lines = fh.readlines()
    for line in lines:
        c = json.loads(line)
        n += 1
        cfg, prof = bytes.fromhex(c["cfg"]), bytes.fromhex(c["prof"])
        step, nxt, rolls = c["step"], c["next"], c["rolls"]
        d = bytes.fromhex(c["desc"])
        got = {"accent": d[8], "tie": d[9], "flag_a": d[10],
               "repeats": struct.unpack_from("<i", d, 0xC)[0],
               "gate_mul": struct.unpack_from("<f", d, 0x10)[0]}
        tag = f"call {c['call']} step {step} [{c['row']}]"
        # probabilities captured at each comparison must equal the model's p
        pfun = {"accent": lambda: p_accent(cfg, prof, step), "tie": lambda: p_tie(cfg, prof),
                "flag_a": lambda: p_flag_a(cfg, prof), "repeat": lambda: p_repeat(cfg, prof)}
        for name, (p, u) in rolls.items():
            if not 0.0 <= u < 1.0:
                fails.append(f"{tag}: {name} u={u} outside [0,1)")
            if name in pfun and f32(p) != pfun[name]():
                fails.append(f"{tag}: {name} p={p} model={pfun[name]()}")
            if name in stats:
                stats[name][0] += 1
                stats[name][1] += float(pfun[name]())
        if "accent" not in rolls:
            fails.append(f"{tag}: accent roll missing")
            continue
        want = expected_rolls(cfg, step, nxt, bool(got["tie"]),
                              not (step + 1 == nxt and (got["tie"] or got["flag_a"])))
        have = set(rolls) - {"repeat_count"}
        if want != have:
            fails.append(f"{tag}: rolls {sorted(have)} expected {sorted(want)}")
            continue
        if got["repeats"] in (2, 3) and "repeat_count" not in rolls:
            fails.append(f"{tag}: repeats without count roll")
            continue
        if "repeat" in rolls and "repeat_count" not in rolls:
            rolls["repeat_count"] = [None, 0.0]
        try:
            exp = expected_descriptor(cfg, prof, step, nxt, rolls)
        except KeyError as missing:
            fails.append(f"{tag}: model needs roll {missing} that the binary did not draw")
            continue
        for k, v in exp.items():
            if (abs(got[k] - v) > 1e-7) if isinstance(v, float) else got[k] != v:
                fails.append(f"{tag}: {k} got {got[k]} expected {v}")
    print(f"calls={n} rolls=" + " ".join(f"{k}:{v[0]}" for k, v in stats.items()) +
          f" failures={len(fails)}")
    for f in fails[:30]:
        print("  FAIL", f)
    return 1 if fails or not n else 0


if __name__ == "__main__":
    sys.exit(check(sys.argv[1]))
