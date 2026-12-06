#!/usr/bin/env python3
"""Clean-room behavioural model of Riffer 4.1.0 event shaper 0x8e7290
(duration / velocity / onset expansion) plus a checker for GDB captures.

The model is written from the observed data flow only; float32 steps are
evaluated in float32 to match SSE single-precision semantics.
"""
from __future__ import annotations

import json
import struct
import sys
from dataclasses import dataclass

def f32(value: float | int) -> float:
    """Round to IEEE-754 binary32 without a third-party numeric dependency."""
    try:
        return struct.unpack("<f", struct.pack("<f", value))[0]
    except OverflowError:
        return float("inf") if value >= 0 else float("-inf")


K_DUR_SCALE = f32(0.45)   # 0x9ea0a8
K_DUR_BASE = f32(0.68)    # 0xa2cf24
K_GATE_FLOOR = f32(0.05)  # 0x9ea0b4
K_GATE_LONG = f32(1.35)   # 0xa5e678 / 0xa5d3f8[0]
K_GATE_NORMAL = f32(1.0)  # 0xa5d3f8[1]
K_GATE_ADJ = f32(1.08)    # 0xa5e67c
K_RATCHET_GATE = 0.82     # 0xa5d400 (double)
K_BEAT_ACCENT = f32(0.62) # 0xa2cee4
K_ACCENT_VEL = f32(20.0)  # 0xa28d90


@dataclass
class Cfg:
    step_len: float   # +0x20 double
    swing: float      # +0x50 float
    humanize: float   # +0x54 float
    accent: float     # +0x44 float
    length: float     # +0x48 float
    vel_base: int     # +0x5c int
    vel_rand: int     # +0x60 int
    vel_beat: int     # +0x64 int
    meta: int         # +0x68 int

    @classmethod
    def parse(cls, raw: bytes) -> "Cfg":
        u = lambda fmt, off: struct.unpack_from(fmt, raw, off)[0]
        return cls(u("<d", 0x20), u("<f", 0x50), u("<f", 0x54), u("<f", 0x44),
                   u("<f", 0x48), u("<i", 0x5C), u("<i", 0x60), u("<i", 0x64), u("<i", 0x68))


@dataclass
class Desc:
    degree: int
    octave: int
    accent: int   # +8
    tie: int      # +9
    byte_a: int   # +0xa (behavior observed; semantic name unknown)
    repeats: int  # +0xc
    gate_mul: float  # +0x10

    @classmethod
    def parse(cls, raw: bytes) -> "Desc":
        return cls(*struct.unpack_from("<iiBBB", raw, 0), struct.unpack_from("<i", raw, 0xC)[0],
                   struct.unpack_from("<f", raw, 0x10)[0])


def gate_fraction(cfg: Cfg, prof_0c: float, d: Desc, step: int, nxt: int) -> float:
    x = f32(f32(f32(prof_0c) * K_DUR_SCALE) + K_DUR_BASE)
    x = f32(x * f32(cfg.length))
    x = f32(x * f32(d.gate_mul))
    cap = K_GATE_LONG if d.tie else (K_GATE_LONG if d.byte_a else K_GATE_NORMAL)
    g = min(cap, max(K_GATE_FLOOR, x))
    g_adj = min(g, K_GATE_ADJ) if step + 1 == nxt else g
    return g_adj if (d.tie or d.byte_a) else g


def duration(cfg: Cfg, prof_0c: float, d: Desc, step: int, nxt: int) -> float:
    dur = float(gate_fraction(cfg, prof_0c, d, step, nxt)) * cfg.step_len
    count = d.repeats if d.repeats >= 2 else 1
    sub = cfg.step_len / count
    if d.repeats >= 2:
        dur = min(K_RATCHET_GATE * sub, dur / count)
    return dur


def velocity(cfg: Cfg, d: Desc, step: int, jitter: int) -> int:
    v = cfg.vel_base + (jitter if cfg.vel_rand > 0 else 0)
    if step & 0xF == 0:
        v += int(f32(f32(cfg.vel_beat) * f32(cfg.accent)))
    elif step & 0x3 == 0:
        v += int(f32(f32(f32(cfg.vel_beat) * f32(cfg.accent)) * K_BEAT_ACCENT))
    v += int(f32(f32(cfg.accent) * K_ACCENT_VEL)) if d.accent else 0
    if v < 2:
        v = 1
    if v >= 127:
        v = 127
    return v


def onset_deterministic(cfg: Cfg, step: int) -> float:
    t = step * cfg.step_len
    if cfg.swing > 0 and step % 2 == 1:
        t = cfg.step_len * float(f32(cfg.swing)) * 0.5 + t
    return max(t, 0.0)


def derived_mode_code(d: Desc) -> int:
    if d.repeats > 1:
        return 3
    return 2 if d.tie else d.byte_a


def check(path: str) -> int:
    calls = events = 0
    fails: list[str] = []
    cons = {"note": 0, "velocity": 0}
    with open(path) as fh:
        lines = fh.readlines()
    for line in lines:
        c = json.loads(line)
        if "consumer" in c:
            e = bytes.fromhex(c["event"])
            pitch, t, dur = struct.unpack_from("<i4xdd", e, 0)
            vel = struct.unpack_from("<i", e, 0x18)[0]
            start = round(t * 100.0 * 4.0)
            cons[c["consumer"]] += 1
            if c["consumer"] == "note":
                length = round(dur * 100.0 * 4.0)
                length = 1 if length < 2 else length
                length = min(3200 - start, length) & 0xFFFF
                exp = (start, length, min(max(pitch, 0), 127))
                got = (c["esi"], c["edx"], c["ecx"])
            else:
                exp = (start // 100, min(max(vel, 1), 127))
                got = (c["esi"], c["edx"])
            if got != exp:
                fails.append(f"consumer {c['consumer']}: got {got} exp {exp}")
            continue
        cfg = Cfg.parse(bytes.fromhex(c["cfg"]))
        prof = bytes.fromhex(c["prof"])
        d = Desc.parse(bytes.fromhex(c["desc"]))
        prof_0c = struct.unpack_from("<f", prof, 0xC)[0]
        step, nxt = c["step"], c["next"]
        evs = [bytes.fromhex(e) for e in c["events"]]
        calls += 1
        count = d.repeats if d.repeats >= 2 else 1
        exp_dur = duration(cfg, prof_0c, d, step, nxt)
        jit = c["jitter"] if cfg.vel_rand > 0 else [0] * count
        if len(evs) != count:
            fails.append(f"call {c['call']}: {len(evs)} events, expected {count}")
            continue
        det = onset_deterministic(cfg, step)
        if cfg.humanize <= 0 and abs(c["onset"] - det) > 1e-12:
            fails.append(f"call {c['call']}: onset {c['onset']} != {det}")
        if cfg.humanize > 0 and abs(c["onset"] - det) > cfg.humanize + 1e-9 and det > cfg.humanize:
            fails.append(f"call {c['call']}: onset outside humanize band")
        sub = cfg.step_len / count
        for k, e in enumerate(evs):
            events += 1
            pitch, t, dur = struct.unpack_from("<i4xdd", e, 0)
            vel, meta, art = struct.unpack_from("<iii", e, 0x18)
            b24, b25 = e[0x24], e[0x25]
            stp, idx = struct.unpack_from("<ii", e, 0x28)
            if cfg.vel_rand > 0 and not (-cfg.vel_rand <= jit[k] <= cfg.vel_rand):
                fails.append(f"call {c['call']}.{k}: jitter {jit[k]} out of range")
            checks = {
                "duration": (dur, exp_dur),
                "onset": (t, k * sub + c["onset"]),
                "velocity": (vel, velocity(cfg, d, step, jit[k])),
                "+0x1c": (meta, cfg.meta),
                "+0x20": (art, derived_mode_code(d)),
                "+0x24": (b24, d.accent),
                "+0x25": (b25, d.tie),
                "+0x28": (stp, step),
                "+0x2c": (idx, k),
            }
            for name, (got, exp) in checks.items():
                if (abs(got - exp) > 1e-12) if isinstance(exp, float) else got != exp:
                    fails.append(f"call {c['call']}.{k} step {step}: {name} got {got} exp {exp}")
    print(f"calls={calls} events={events} consumer_note={cons['note']} consumer_vel={cons['velocity']} failures={len(fails)}")
    for f in fails[:30]:
        print("  FAIL", f)
    return 1 if fails or not events else 0


if __name__ == "__main__":
    sys.exit(check(sys.argv[1]))
