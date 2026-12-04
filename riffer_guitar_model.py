#!/usr/bin/env python3
"""Clean-room model of Riffer 4.1.0's "Guitar" generator 0x8be220(track,
style, flag), plus a checker for probe_guitar.gdb.py captures.

Guitar does not touch the generator's MT19937. It uses its own xorshift32
(x ^= x<<13; x ^= x>>17; x ^= x<<5; 0 -> 0xa341316c) seeded with style
+0x70 (0 -> 0xa341316c); a uniform u is (x & 0xffffff) * 2^-24 (float32).

Note records are 0x1c bytes: step, length (steps), degree, kind, bytes
b0 b1 b2 b3, x5, x6.
"""
from __future__ import annotations

import json
import struct
import sys

import numpy as np

f32 = np.float32
SEED_DEFAULT = 0xA341316C
U24 = f32(5.960464477539063e-08)       # 0xa5e66c


class XS:
    def __init__(self, seed: int):
        self.x = seed & 0xFFFFFFFF or SEED_DEFAULT

    def next(self) -> int:
        x = self.x
        x ^= (x << 13) & 0xFFFFFFFF
        x ^= x >> 17
        x ^= (x << 5) & 0xFFFFFFFF
        self.x = x or SEED_DEFAULT
        return self.x

    def u(self) -> np.float32:
        return f32(f32(self.next() & 0xFFFFFF) * U24)


REC = struct.Struct("<iiiiBBBBii")


def recs(b: bytes) -> list[tuple]:
    return [REC.unpack_from(b, o) for o in range(0, len(b), 0x1C)]


TEMPLATES: dict[int, list[tuple]] = {   # note templates of switch 0x8be6ac (runtime dump, heads in .rodata)
    0: [
        (0, 1, 0, 5, 1, 0, 0, 0, 0, 0),   # head 0xa5cfd0
        (1, 1, 0, 4, 0, 1, 1, 0, 0, 0),   # head 0xa5cfe0
        (2, 1, 0, 4, 0, 1, 1, 0, 0, 0),   # head 0xa5cf50
        (4, 1, 3, 6, 0, 0, 1, 0, 0, 0),   # head 0xa5d000
        (6, 1, 5, 6, 0, 1, 1, 0, 0, 0),   # head 0xa5d0a0
        (8, 1, 0, 5, 1, 0, 0, 0, 0, 0),   # head 0xa5d030
        (10, 2, 7, 6, 1, 0, 1, 0, 0, 0),   # head 0xa5d0f0
        (13, 1, 0, 4, 0, 1, 1, 0, 0, 0),   # head 0xa5cfb0
        (14, 1, 3, 6, 0, 1, 1, 0, 0, 0),   # head 0xa5d100
    ],
    1: [
        (0, 2, 0, 5, 1, 0, 0, 0, 0, 0),   # head 0xa5d070
        (3, 1, 0, 4, 0, 1, 1, 0, 0, 0),   # head 0xa5d080
        (5, 1, 3, 6, 0, 0, 1, 0, 0, 0),   # head 0xa5d090
        (6, 1, 5, 6, 0, 1, 1, 0, 0, 0),   # head 0xa5d0a0
        (8, 1, 0, 4, 1, 0, 0, 0, 0, 0),   # head 0xa5d0b0
        (10, 1, 6, 7, 1, 1, 1, 0, 0, 0),   # head 0xa5d0c0
        (12, 2, 7, 6, 1, 0, 1, 0, 0, 0),   # head 0xa5d0d0
        (15, 1, 0, 4, 0, 1, 1, 0, 0, 0),   # head 0xa5d0e0
    ],
    3: [
        (0, 1, 0, 9, 1, 0, 0, 0, 0, 0),   # head 0xa5cf40
        (2, 1, 0, 4, 0, 1, 1, 0, 0, 0),   # head 0xa5cf50
        (3, 1, 12, 6, 1, 0, 1, 0, 0, 0),   # head 0xa5cf60
        (5, 1, 10, 6, 0, 0, 1, 0, 0, 0),   # head 0xa5cf70
        (6, 1, 7, 4, 0, 1, 1, 0, 0, 0),   # head 0xa5cf80
        (8, 1, 0, 9, 1, 0, 0, 0, 0, 0),   # head 0xa5cf90
        (11, 1, 3, 6, 0, 1, 1, 0, 0, 0),   # head 0xa5cfa0
        (13, 1, 0, 4, 0, 1, 1, 0, 0, 0),   # head 0xa5cfb0
        (14, 1, 6, 9, 1, 0, 1, 0, 0, 0),   # head 0xa5cfc0
    ],
    4: [
        (0, 1, 0, 4, 0, 0, 0, 0, 0, 0),   # head IMM
        (2, 2, 3, 7, 0, 0, 1, 1, 1, 0),   # head IMM
        (5, 1, 5, 7, 0, 1, 1, 0, 0, 0),   # head IMM
        (6, 2, 7, 7, 1, 0, 1, 0, 0, 0),   # head IMM
        (10, 1, 0, 4, 0, 1, 1, 0, 0, 0),   # head 0xa5cf00
        (11, 1, 0, 4, 0, 1, 1, 0, 0, 0),   # head 0xa5cf10
        (13, 1, 7, 6, 0, 0, 1, 0, 0, 0),   # head 0xa5cf20
        (14, 2, 10, 7, 1, 0, 1, 0, 0, 80),   # head 0xa5cf30
    ],
    5: [
        (0, 1, 0, 5, 1, 0, 0, 0, 0, 0),   # head 0xa5cfd0
        (2, 1, 7, 6, 0, 0, 1, 0, 0, 0),   # head 0xa5d110
        (4, 1, 10, 7, 0, 0, 1, 0, 0, 0),   # head 0xa5d120
        (6, 2, 12, 7, 1, 0, 1, 0, 0, 0),   # head 0xa5d130
        (9, 1, 0, 4, 0, 1, 1, 0, 0, 0),   # head 0xa5d140
        (10, 1, 7, 4, 0, 1, 1, 0, 0, 0),   # head 0xa5d150
        (12, 1, 5, 6, 0, 0, 1, 0, 0, 0),   # head 0xa5d160
        (14, 2, 3, 7, 1, 0, 1, 0, 0, 0),   # head 0xa5d170
    ],
}
# Pattern 2 (only reachable with style +0x6d set) was never selected at the Guitar preset.


def pool_notes(style: bytes, pcs: list[int]) -> list[int]:
    """0x8be2d1..: notes in [lo, hi] whose pitch class relative to the root is in the scale set."""
    root, _sid, lo, hi = struct.unpack_from("<iiii", style, 0x08)
    pool = [n for n in range(lo, hi + 1) if (n - root) % 12 in pcs]
    return pool if pool else [max(lo, min(root, hi)) if lo <= hi else lo]


def pick_pattern(style: bytes, g: XS) -> int:
    b6d = style[0x6D]
    n = 6 - (0 if b6d else 1)
    idx = g.next() % n
    if not b6d and idx > 1:
        idx += 1
    return idx


def clamp01(x):
    x = f32(x)
    return f32(0.0) if x < f32(0.0) else min(x, f32(1.0))


def filter_template(style: bytes, tmpl: list[tuple], g: XS) -> list[tuple]:
    """0x8bf0a9..0x8bf76c."""
    d, a = (f32(x) for x in struct.unpack_from("<2f", style, 0x28))
    keep = clamp01(f32(f32(0.18) * d) + f32(f32(a * f32(0.68)) + f32(0.18)))
    out = []
    for s, ln, deg, kind, b0, b1, b2, b3, x5, x6 in tmpl:
        if d <= f32(0.34):
            nd = deg
            if deg == 6:
                nd = 5
            if abs(deg) > 7:
                nd = 7 if deg > 0 else -5
            deg = nd
            kind = (6 if b0 else 4) if kind == 9 else 4
            b3, x6 = 0, 0
        elif kind == 8 and not style[0x6D]:
            continue
        if b1 and (s & ~8) != 0:
            if keep <= g.u():
                continue
        out.append((s, ln, deg, kind, b0, b1, b2, b3, x5, x6))
    return out


R1 = (7, 1, 0, 4, 0, 1, 1, 0, 0, 0)       # 0xa5d180, flags 0x100 + b2
R2 = (15, 1, 7, 6, 1, 1, 1, 0, 0, 0)      # 0xa5d190, flags 0x101 + b2


def extras(style: bytes, rs: list[tuple], g: XS) -> list[tuple]:
    """0x8bf805..0x8bf912: density-dependent extra records."""
    d = f32(struct.unpack_from("<f", style, 0x28)[0])
    c = f32(struct.unpack_from("<f", style, 0x34)[0])
    rs = list(rs)
    if d > f32(0.62):
        if g.u() < clamp01(f32(c * f32(0.35)) + f32(0.25)):
            rs.append(R1)
    if d > f32(0.72):
        rs.append(R2)
    return rs


def dedupe(rs: list[tuple]) -> list[tuple]:
    """0x8bfa3c..: one record per step; a later record wins unless only the earlier has b0."""
    out: list[tuple] = []
    for r in rs:
        if not out or out[-1][0] != r[0]:
            out.append(r)
        elif r[4] or not out[-1][4]:
            out[-1] = r
    return out


REPITCH = (0, 3, 5, 7, 10, 12, 7, 5, 0)          # 0xa5db8c
TAIL_LOW = [(12, 1, 5, 6, 0, 0, 1, 0, 0, 0), (14, 1, 3, 6, 0, 0, 1, 0, 0, 0), (15, 1, 0, 5, 1, 0, 0, 0, 0, 0)]


def vary(style: bytes, rs: list[tuple], g: XS) -> list[tuple]:
    """0x8bff31..0x8c0c38+: drop late steps, re-pitch / re-kind, step-10 fifth, bar-end tail."""
    d, _a, b = (f32(x) for x in struct.unpack_from("<3f", style, 0x28))
    p_rep = clamp01(f32(b * f32(0.7)) + f32(d * f32(0.35)))
    out = []
    for s, ln, deg, kind, b0, b1, b2, b3, x5, x6 in rs:
        if s >= 12 and d > f32(0.24):
            continue
        if b2 and g.u() < p_rep:
            if s > 7 or g.u() < f32(0.45):
                deg = REPITCH[g.next() % 9]
            if d > f32(0.55) and g.u() < f32(0.35):
                kind = 6 if kind == 4 else 7
        if d > f32(0.5) and s == 10:
            deg = 5
        out.append((s, ln, deg, kind, b0, b1, b2, b3, x5, x6))
    if d < f32(0.35):
        out += TAIL_LOW
    else:
        out += [(11, 1, 7, 6, 1, 0, 1, 0, 0, 0),
                (12, 1, 12 if d > f32(0.72) else 5, 7, 1, 0, 1, 0, 0, 0),
                (*struct.unpack_from("<4i", _raw(), 0xA5D1A0), 0, 0, 1, 0, 0, 0),
                (15, 1, 0, 5, 1, 0, 0, 0, 0, 0)]
    if not style[0x6D]:
        out = [r if r[3] != 8 else r[:3] + (4,) + r[4:] for r in out]
    return out


_RAW = None


def _raw() -> bytes:
    global _RAW
    if _RAW is None:
        _RAW = open("/home/kruzi/.local/opt/audiomodern/riffer4/Riffer 4", "rb").read()
    return _RAW


def lroundf(x: np.float32) -> int:
    x = float(x)
    return int(np.copysign(np.floor(abs(x) + 0.5), x))


def fold(note: int, lo: int, hi: int) -> int:
    """raise by octaves to >= lo, lower by octaves to <= hi, then max(lo)."""
    if note < lo:
        note += 12 * ((lo - note + 11) // 12)
    if note > hi:
        note -= 12 * ((note - hi + 11) // 12)
    return max(note, lo)


def nearest(pool: list[int], t: int) -> int:
    if not pool:
        return t
    best, bd = pool[0], 0x7FFFFFFF
    for x in pool:
        dd = abs(x - t)
        if dd < bd or (dd == bd and x < best):
            best, bd = x, dd
    return best


def render(rec: tuple, t: int, style: bytes, pool: list[int], base: int, g: XS):
    """0x8ccdf0 -> event (start, dur, note, vel, t, 0, b0, not8, slide, note2, x6, kind') or None."""
    s, ln, deg, kind, b0, b1, b2, b3, x5, x6 = rec
    lo, hi = struct.unpack_from("<ii", style, 0x10)
    total, step = struct.unpack_from("<dd", style, 0x18)
    vel_mul, len_mul = (f32(x) for x in struct.unpack_from("<2f", style, 0x48))
    vel_base, vel_rand = struct.unpack_from("<ii", style, 0x58)
    st = float(t) * step
    if st < 0.0 or total <= st:
        return None
    note = nearest(pool, fold(deg + base, lo, hi))
    rem = max(total - st, 0.0)
    gl = clamp01(len_mul)
    gl = f32(0.05) if gl <= f32(0.05) else gl
    L = max(1, ln)
    if vel_rand == 0:
        vr = 0
    elif vel_rand < 0:
        vr = -vel_rand
    else:
        vr = g.next() % (vel_rand * 2 + 1) - vel_rand
    if s & 0xF == 0:
        w = f32(1.0)
    elif s & 3 == 0:
        w = f32(0.55)
    elif s & 1 == 0:
        w = f32(0.22)
    else:
        w = f32(0.0)
    dur = float(gl) * step * float(L)
    if b0:
        w = f32(w + f32(0.65))
    dur = max(dur, step * 0.1)
    vel = vr + lroundf(f32(f32(clamp01(vel_mul) * w) * f32(18.0))) + vel_base
    if kind == 8:
        vel = min(vel, 48)
    vel = max(1, min(127, vel))
    note2, slide, kout = 60, 0, kind
    if b3 and style[0x6B] and kind != 8:
        note2 = nearest(pool, fold(base + x5, lo, hi))
        slide, kout = 1, 2
    xo = x6 if (kind != 8 and style[0x6C] and x6) else 0
    dur = min(dur, rem)
    return [st, dur, note, vel, t, 0, b0, int(kind != 8), slide, note2, xo, kout]


def parse_event(b: bytes, o: int = 0) -> list:
    st, dur = struct.unpack_from("<dd", b, o)
    note, vel, t, z = struct.unpack_from("<4i", b, o + 0x10)
    n2, xo, k = struct.unpack_from("<3i", b, o + 0x24)
    return [st, dur, note, vel, t, z, b[o + 0x20], b[o + 0x21], b[o + 0x22], n2, xo, k]


def stable(rs: list[tuple]) -> list[tuple]:
    return sorted(rs, key=lambda r: r[0])


TAGS = ("Normal", "Tie", "Slide", "Ratchet", "PalmMute", "AccentPalm", "Open", "Lead", "Ghost", "Hybrid")
TAG_DEFAULT = "PalmMute"                       # 0x1ff88f8 (RELATIVE relocs), default 0xa5e77c
DEFAULT_REC = (0, 1, 0, 5, 1, 0, 0, 0, 0, 0)   # 0xa5cfd0 + b0=1, rendered when nothing else was
EPS = 1e-9                                     # 0xa5d3c0


def base_note(style: bytes, pool: list[int]) -> int:
    """0x8be5c4..0x8be64b: the root-pitch-class note nearest 33 % of the range."""
    root, _sid, lo, hi = struct.unpack_from("<iiii", style, 0x08)
    center = lroundf_d((hi - lo) * 0.33 + lo)
    best = nearest(pool, center) if pool else center
    bd = 0x7FFFFFFF
    for n in range(lo, hi + 1):
        if n % 12 == root % 12:
            dd = abs(n - center)
            if dd < bd or (dd == bd and n < best):
                best, bd = n, dd
    return max(lo, min(best, hi))


def lroundf_d(x: float) -> int:
    return int(np.copysign(np.floor(abs(x) + 0.5), x))


def dedupe_last(rs: list[tuple]) -> list[tuple]:
    """0x8c07be..: one record per step, the later one wins."""
    out: list[tuple] = []
    for r in rs:
        if out and out[-1][0] == r[0]:
            out[-1] = r
        else:
            out.append(r)
    return out


def _cmp(a, b):
    if abs(a[0] - b[0]) > EPS:
        return -1 if a[0] < b[0] else (1 if a[0] > b[0] else 0)
    return -1 if a[5] < b[5] else (1 if a[5] > b[5] else 0)


def generate(style: bytes, pcs: list[int]) -> list[list]:
    """0x8be220 end to end -> committed notes [tick, len, pitch, vel, b0, 1, 0, t, tag]."""
    import functools
    seed = struct.unpack_from("<I", style, 0x70)[0]
    g = XS(seed)
    root, _sid, lo, hi = struct.unpack_from("<iiii", style, 0x08)
    total, step = struct.unpack_from("<dd", style, 0x18)
    d = f32(struct.unpack_from("<f", style, 0x28)[0])
    pool = pool_notes(style, pcs)
    base = base_note(style, pool)
    p = pick_pattern(style, g)
    if p not in TEMPLATES:
        raise KeyError(f"pattern {p} template not dumped")
    f1 = filter_template(style, TEMPLATES[p], g)
    even = dedupe(stable(extras(style, stable(f1), g)))
    odd = dedupe_last(stable(vary(style, even, g)))
    N = max(1, int(np.ceil(total / step)))
    B = max(1, lroundf_d(4.0 / step))
    events = []
    pos = 0
    while pos < N:
        for r in (even if (pos // B) % 2 == 0 else odd):
            t = r[0] + pos
            if t >= N:
                continue
            if style[0x6E] and d > f32(0.68) and r[3] not in (2, 8) and (r[0] & ~8) != 0:
                if g.u() < clamp01(f32(d * f32(0.08)) + f32(0.055)):
                    raise NotImplementedError("inline ratchet path 0x8c0efc (density > 0.68) not modelled")
            ev = render(r, t, style, pool, base, g)
            if ev is not None:
                events.append(ev)
        pos += B
    if not events:
        ev = render(DEFAULT_REC, 0, style, pool, base, g)
        if ev is not None:
            events.append(ev)
    T = total if total > 0.25 else 0.25
    events = [e for e in events if 0.0 <= e[0] < T and e[1] > 0.0]
    events = sorted(events, key=functools.cmp_to_key(_cmp))
    merged: list[list] = []
    for e in events:
        if not merged or abs(merged[-1][0] - e[0]) >= EPS:
            merged.append(list(e))
        elif e[6] or not merged[-1][6]:
            merged[-1] = list(e)
    if not style[0x68]:
        for e in merged:
            e[2] = max(lo, min(e[2], hi)) if e[2] >= lo else lo
            e[3] = 127 if e[3] > 126 else 1 if e[3] < 2 else e[3]
            if e[8]:
                e[9] = max(lo, min(e[9], hi)) if e[9] >= lo else lo
            e[1] = min(max(e[1], 0.0001), max(T - e[0], 0.0))
    else:
        for k, e in enumerate(merged):
            nxt = merged[k + 1][0] if k + 1 < len(merged) else T
            e[1] = min(e[1], max(nxt - e[0], 0.0001))
    merged = [e for e in merged if e[1] > 0.0]
    notes = []
    for st, dur, note, vel, t, z, b0, not8, slide, n2, xo, kind in merged:
        if not not8:
            continue
        tick = int(np.rint(st * 100.0 * 4.0)) & 0xFFFFFFFF
        if tick > 0xC7F:
            continue
        ln = int(np.rint(dur * 100.0 * 4.0))
        ln = min(1 if ln < 2 else ln, 0xC80 - tick)
        pitch = 127 if note > 126 else 0 if note < 1 else note
        notes.append([tick, ln, pitch, vel, b0, not8, z, t, TAGS[kind] if 0 <= kind < 10 else TAG_DEFAULT])
    return notes


def check(path: str) -> int:
    fails, n = [], 0
    rows = [json.loads(l) for l in open(path)]
    for i, r in enumerate(rows):
        n += 1
        st = bytes.fromhex(r["style"])
        g = XS(struct.unpack_from("<I", st, 0x70)[0])
        p = pick_pattern(st, g)
        tm = recs(bytes.fromhex(r["template"]))
        if TEMPLATES.get(p) != tm:
            fails.append(f"#{i}: pattern {p} template differs from the frozen table")
            continue
        stages = {s["at"].rstrip("0123456789").replace("inplace", "s").replace("merge", "s") + s["at"][-1]: s
                  for s in r["stages"]}
        f1 = filter_template(st, tm, g)
        if recs(bytes.fromhex(stages["s1"]["data"])) != f1:
            fails.append(f"#{i}: stage-1 input differs: got {recs(bytes.fromhex(stages['s1']['data']))} model {f1}")
            continue
        e2 = extras(st, stable(f1), g)
        if recs(bytes.fromhex(stages["s2"]["data"])) != e2:
            fails.append(f"#{i}: stage-2 input differs: got {recs(bytes.fromhex(stages['s2']['data']))} model {e2}")
            continue
        v3 = vary(st, dedupe(stable(e2)), g)
        if recs(bytes.fromhex(stages["s3"]["data"])) != v3:
            fails.append(f"#{i}: stage-3 input differs:\n    got   {recs(bytes.fromhex(stages['s3']['data']))}\n    model {v3}")
            continue
    n_ev = 0
    for i, r in enumerate(rows):
        st = bytes.fromhex(r["style"])
        pool = pool_notes(st, [int(x) for x in struct.unpack(f"<{len(r['pcs']) // 8}i", bytes.fromhex(r["pcs"]))])
        for k, e in enumerate(r["events"]):
            g = XS(e["rng_in"])
            g.x = e["rng_in"]
            want = render(recs(bytes.fromhex(e["rec"]))[0], e["t"], st, pool, e["off"], g)
            got = parse_event(bytes.fromhex(e["event"])) if e["event"] else None
            n_ev += 1
            if got != want or g.x != e["rng_out"]:
                fails.append(f"#{i} ev{k}: got {got} model {want} rng {e['rng_out']:#x}/{g.x:#x}")
                break
    print(f"render_calls={n_ev}")
    e2e = 0
    for i, r in enumerate(rows):
        st = bytes.fromhex(r["style"])
        pcs = [int(x) for x in struct.unpack(f"<{len(r['pcs']) // 8}i", bytes.fromhex(r["pcs"]))]
        want = generate(st, pcs)
        got = [[n[0], n[1], n[2], n[3], n[4], n[5], n[7], n[8], n[9]] for n in r["notes"]]
        if got == want:
            e2e += 1
        else:
            k = next((q for q, (a, b) in enumerate(zip(got, want)) if a != b), min(len(got), len(want)))
            fails.append(f"#{i}: notes differ at {k}: got {got[k:k + 2]} model {want[k:k + 2]} (n {len(got)}/{len(want)})")
    print(f"end_to_end={e2e}/{len(rows)}")
    print(f"guitar_calls={n} patterns={sorted(TEMPLATES)} failures={len(fails)}")
    for f in fails[:20]:
        print("  FAIL", f)
    return 1 if fails or not n else 0


if __name__ == "__main__":
    sys.exit(check(sys.argv[1]))
