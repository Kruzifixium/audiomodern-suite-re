#!/usr/bin/env python3
"""Clean-room model of Riffer 4.1.0's "Hook" renderer 0x8c77d0 (with its
pitch helper 0x8ca610 and the RNG-only side draws of 0x8caab0), plus a
checker for probe_hook.gdb.py captures.

0x8a8410 (case 1) picks two static item banks with 0x8c74e0 by style density
(style +0x28: < 0.35, < 0.72, otherwise; 6/8/10 items) and renders bank 0 at
offset 0 and, when the loop is longer than 16 steps, bank 1 at offset 16.
Items are 0x14 bytes: step, length (steps), velocity weight, keep flag, lead
flag, role (0 root, 1 second, 2 third, 3 third+1, 4 fifth, 5 seventh, other
fifth+1 -- scale indices into the relative pitch-class list).

All randomness is the generator's std::mt19937 (shared with 0x8a8410) through
generate_canonical<double> (two 32-bit draws) and uniform_int (0x8e46b0).
The checker replays every call from the captured MT state.
"""
from __future__ import annotations

import json
import struct
import sys

import numpy as np

from riffer_swing_fill_model import uniform_int

f32 = np.float32
TAGS = {0xACC: "Lead", 0x725: "Normal", 0x752: "Ratchet", 0x772: "GhostMute"}
ROUND_MAGIC = 6755399441055744.0      # 0x9ea1b0: x + 1.5*2^52 -> round half to even


class MT:
    """std::mt19937 continued from a captured state (624 words + index)."""

    def __init__(self, words: list[int], index: int):
        self.mt = [w & 0xFFFFFFFF for w in words]
        self.i = index

    def __call__(self) -> int:
        if self.i >= 624:
            mt = self.mt
            for k in range(624):
                y = (mt[k] & 0x80000000) | (mt[(k + 1) % 624] & 0x7FFFFFFF)
                mt[k] = mt[(k + 397) % 624] ^ (y >> 1) ^ (0x9908B0DF if y & 1 else 0)
            self.i = 0
        y = self.mt[self.i]
        self.i += 1
        y ^= y >> 11
        y ^= (y << 7) & 0x9D2C5680
        y ^= (y << 15) & 0xEFC60000
        return y ^ (y >> 18)

    def canon(self) -> float:
        s = float(self()) + float(self()) * 4294967296.0
        u = s / 18446744073709551616.0
        return u if u < 1.0 else 0.9999999999999999


def rint(x: float) -> int:
    """SUB84(x + 1.5*2^52): round half to even."""
    return int(np.rint(np.float64(x)))


class Style:
    def __init__(self, raw: bytes):
        self.root, = struct.unpack_from("<i", raw, 0x08)
        self.lo, self.hi = struct.unpack_from("<ii", raw, 0x10)
        self.total, = struct.unpack_from("<d", raw, 0x18)
        self.dens, self.f2c, self.f30, self.f34 = (f32(x) for x in struct.unpack_from("<4f", raw, 0x28))
        self.vel_mul, self.len_mul = (f32(x) for x in struct.unpack_from("<2f", raw, 0x48))
        self.vel_base, self.vel_rand = struct.unpack_from("<ii", raw, 0x58)
        self.b6b, self.b6c, self.b6d, self.b6e = raw[0x6B], raw[0x6C], raw[0x6D], raw[0x6E]


def pitch(st: Style, cand: list[int], rel: list[int], idx: int, octdir: int) -> int:
    """0x8ca610: scale index -> note near the range's 62% point, snapped to a candidate."""
    def nearest(pool, t):
        best = pool[0]
        for c in pool[1:]:
            dc, db = abs(c - t), abs(best - t)
            if dc < db or (dc == db and c < best):
                best = c
        return best

    if not rel:
        return nearest(cand, st.root) if cand else max(0, min(127, st.root))
    n, k = len(rel), 0
    while idx < 0:
        idx += n
        k -= 1
    note = (idx // n + k) * 12 + rel[idx % n] + st.root
    center = ((st.hi - st.lo) * 0.62 + st.lo - note) / 12.0
    c = int(np.copysign(np.floor(abs(center) + 0.5), center))     # C round()
    target = note + (c + octdir) * 12
    if not cand:
        return max(0, min(127, target))
    same = [x for x in cand if x % 12 == target % 12]
    return nearest(same or cand, target)


def side_draws(st: Style, g: MT) -> None:
    """0x8caab0: draws whose results are discarded (kept for RNG sync)."""
    if st.b6b and st.dens > f32(0.62):
        if g.canon() < float(st.f30) * 0.1 + 0.06:
            g.canon()
    if st.b6c and st.dens > f32(0.72):
        if g.canon() < float(st.f30) * 0.08 + 0.04:
            g.canon()


def render(call: dict) -> tuple[list[list], int]:
    st = Style(bytes.fromhex(call["style"]))
    mtb = bytes.fromhex(call["mt"])
    g = MT(list(struct.unpack_from("<624Q", mtb, 0)), struct.unpack_from("<Q", mtb, 0x1380)[0])
    second, third, fifth, seventh = call["idx"]
    cand = list(struct.unpack(f"<{len(call['cand']) // 8}i", bytes.fromhex(call["cand"])))
    rel = list(struct.unpack(f"<{len(call['rel']) // 8}i", bytes.fromhex(call["rel"])))
    items = bytes.fromhex(call["items"])
    off, loop_len, loop_start = call["offset"], call["loop_len"], call["loop_start"]
    dens, f30 = float(st.dens), float(st.f30)
    out = []
    for o in range(0, len(items), 0x14):
        s, length, velw = struct.unpack_from("<3i", items, o)
        keep, lead = items[o + 0xC], items[o + 0xD]
        role, = struct.unpack_from("<i", items, o + 0x10)
        t = s + off
        if t < 0 or t >= loop_len:
            continue
        offbeat = ((~s | 3) + s) & 0xFFFFFFFF < 3          # s % 4 != 0
        p = f32(st.f34 * f32(0.16) * st.dens) if offbeat else f32((f32(1.0) - st.f34) * f32(0.06))
        late = off > 15 and s > 11
        if not late and not keep:
            p = f32(f32(st.dens * f32(0.5) + f32(0.5)) * st.f2c + p)
            p = f32(0.05) if p < f32(0.05) else min(p, f32(0.98))
            if float(p) <= g.canon():
                continue
        deg = {0: 0, 1: second, 2: third, 3: third + 1, 4: fifth, 5: seventh}.get(role, fifth + 1)
        q = (dens * 0.7 + 0.2) * f30
        vary = True
        if lead or (s & ~8) == 0 or late:
            if dens * 0.55 < g.canon():
                if (s & ~8) == 0:
                    deg = fifth if off > 15 else 0
                elif late:
                    deg = fifth
            vary = g.canon() <= dens * 0.35
        if vary:
            if g.canon() < q:
                wide = st.dens > f32(0.7)
                r = uniform_int(g, -2 if wide else -1, 2 if wide else 1)
                if r == 0:
                    r = 1 if 0.5 <= g.canon() else -1
                deg += r
            if st.dens > f32(0.75) and g.canon() < f30 * 0.15:
                deg = deg + 7 if 0.5 <= g.canon() else deg - 7
        octdir = 0
        if st.dens > f32(0.65) and g.canon() < f30 * 0.16 + 0.14:
            octdir = 1 if g.canon() < 0.66 else -1
        note = pitch(st, cand, rel, deg, octdir)
        vel = rint(float(f32(f32(velw) * st.vel_mul))) + st.vel_base
        vel += uniform_int(g, -st.vel_rand, st.vel_rand) if st.vel_rand >= 0 else -st.vel_rand
        vel = 127 if vel > 126 else 1 if vel < 2 else vel
        steps = max(length, 1)
        if st.dens > f32(0.55) and g.canon() < f30 * 0.1:
            steps = 1
        dur = rint(float(st.len_mul) * steps * 0.25 * 100.0 * 4.0)
        dur = 12 if dur < 12 else min(max(dur, 1), 180)
        start = (loop_start + t) * 100
        ratchet = False
        if st.b6e and steps == 1 and st.dens > f32(0.72):
            if g.canon() < f30 * 0.14 + 0.08:
                ratchet = not (st.total < float(f32(f32(t) * f32(0.25)) + f32(0.25)))
        if ratchet:
            rl = rint(float(st.len_mul) * 0.125 * 100.0 * 4.0)
            rl = 8 if rl < 8 else min(max(rl, 1), 90)
            out.append([start, rl, note, vel, 0, 1, lead, 0, t, "Ratchet"])
            out.append([start + 50, rl, note, vel - 10, 0, 1, lead, 1, t, "Ratchet"])
            side_draws(st, g)
        else:
            out.append([start, dur, note, vel, 0, 0, lead, 0, t, "Lead" if lead else "Normal"])
        side_draws(st, g)
        if st.b6d and st.dens > f32(0.6) and s > 0 and offbeat:
            if g.canon() < float(st.f34) * 0.1 + 0.05 and t != 0:
                pn = pitch(st, cand, rel, 0, 0)
                gv = st.vel_base // 2 if st.vel_base >= 0 else -((-st.vel_base) // 2)
                gv = 127 if gv > 126 else gv
                gv = 1 if st.vel_base < 2 else gv
                out.append([(loop_start + t - 1) * 100, 40, pn, gv, 1, 0, 0, 0, t - 1, "GhostMute"])
    return out, g.i


def preamble(root: int, cand: list[int]) -> tuple[list[int], list[int]]:
    """0x8a9973..0x8aa189: relative pitch classes of the candidate notes and the
    scale indices used as second, third, fifth and seventh."""
    rel = sorted({(c - root) % 12 for c in cand})

    def pick(targets):
        for i, r in enumerate(rel):
            if r in targets:
                return i
        best, dist = 0, 0x7FFFFFFF
        for i, r in enumerate(rel):
            d = min(abs(r - t) for t in targets)
            if d < dist:
                best, dist = i, d
        return best
    return rel, [pick((1, 2)), pick((3, 4)), pick((7,)), pick((10, 11))]


def parse_events(hexstr: str) -> list[list]:
    b = bytes.fromhex(hexstr)
    res = []
    for o in range(0, len(b), 0x28):
        a = list(struct.unpack_from("<4i", b, o))
        tag = struct.unpack_from("<Q", b, o + 0x20)[0]
        res.append(a + [b[o + 0x10], b[o + 0x11], b[o + 0x12], struct.unpack_from("<i", b, o + 0x14)[0],
                        struct.unpack_from("<i", b, o + 0x18)[0], TAGS.get(tag & 0xFFF, hex(tag))])
    return res


def check(path: str) -> int:
    fails: list[str] = []
    n = events = 0
    tags: dict[str, int] = {}
    dens = set()
    for i, line in enumerate(open(path)):
        r = json.loads(line)
        if r.get("bp") != "hook":
            continue
        n += 1
        got = parse_events(r["events"])
        cand = list(struct.unpack(f"<{len(r['cand']) // 8}i", bytes.fromhex(r["cand"])))
        root = struct.unpack_from("<i", bytes.fromhex(r["style"]), 8)[0]
        rel = list(struct.unpack(f"<{len(r['rel']) // 8}i", bytes.fromhex(r["rel"])))
        if preamble(root, cand) != (rel, r["idx"]):
            fails.append(f"#{i}: preamble {preamble(root, cand)} != {(rel, r['idx'])}")
        want, mt_i = render(r)
        events += len(got)
        dens.add(round(struct.unpack_from("<f", bytes.fromhex(r["style"]), 0x28)[0], 3))
        for e in got:
            tags[e[-1]] = tags.get(e[-1], 0) + 1
        tag = f"#{i} [{r['label']}] off {r['offset']}"
        if got != want:
            k = next((k for k, (a, b) in enumerate(zip(got, want)) if a != b), min(len(got), len(want)))
            fails.append(f"{tag}: events differ at {k}: got {got[k:k + 2]} model {want[k:k + 2]} "
                         f"(n {len(got)}/{len(want)})")
        elif mt_i != r["mt_index_after"] % 624 and mt_i != r["mt_index_after"]:
            fails.append(f"{tag}: MT index {r['mt_index_after']} model {mt_i}")
    print(f"hook_calls={n} events={events} tags={tags} densities={sorted(dens)} failures={len(fails)}")
    for f in fails[:30]:
        print("  FAIL", f)
    return 1 if fails or not n else 0


if __name__ == "__main__":
    sys.exit(check(sys.argv[1]))
