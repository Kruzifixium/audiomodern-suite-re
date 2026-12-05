"""Bass Hooks engine 0x984150(out, roots, request, config) of Riffer 4.1.0.

Builds on riffer_bass_hooks_pattern.py (pattern bank, scale sets, the
0x98e620 pattern parser).  `engine(request, config)` reproduces the whole
default path from the raw request/config blocks to the exported 0x38-byte
events (out +0x68/+0x70):

  prep      ranges, scale pool, base note, density/profile/variant draws
  per bar   A/B patterns (odd bars: probabilistic A->B merge), thinning,
            grid fill, onset shifts (bar >= 2), pick-ups, config-range
            drops, then per event: interval degree, pitch, velocity, slide,
            bend -> one 0x48-byte record
  post      sort by (onset, +0x24), duplicate drop, note lengths, range
            filter, export with clamps

RNG: one SplitMix64 state S (engine frame [rsp]).  "draw" = S += GAMMA and
use mix(S); a unit draw is (mix >> 11) * 2^-53.  Several sites peek at
S + 2*GAMMA / S + 3*GAMMA without storing; they are modelled explicitly.

Post-loop extras: request +0x47 adds ghost notes (kind 8), request +0x48
splits notes into 1/8 ratchets (kind 3).

Line references are to the Ghidra decompile of 0x984150 (scratch).
"""
from __future__ import annotations

import math
import struct
from dataclasses import dataclass, field

import numpy as np

from riffer_bass_hooks_pattern import PATTERN_BANK, SCALE_SETS, parse_pattern

MASK = (1 << 64) - 1
GAMMA = 0x9E3779B97F4A7C15
F32 = np.float32

# Live dump of the 13 profile structs (pointer table VA 0x2016c08, id 1..13)
# and the fallback VA 0x202ea80: (d0, d1, d2, d3, flag, v28, v40).
#   d0  note-length scale      d1 slide prob.      d3 bend prob.
#   flag +0x20 (record +0x39)  v28 / v40 interval sequences (even / odd bars)
PROFILES = {
    1: (0.78, 0.02, 0.02, 0.01, 0, (0, 0, 7, 0, 12, 7, 0, 3), (0, 12, 7, 10, 0, 15, 12, 7)),
    2: (0.67, 0.04, 0.04, 0.01, 0, (0, 0, 7, 3, 0, 10, 7, 0), (0, 12, 10, 7, 15, 12, 7, 0)),
    3: (0.6, 0.04, 0.08, 0.02, 0, (0, 0, 7, 0, 0, 12, 7, 0), (0, 7, 12, 7, 0, 15, 12, 0)),
    4: (0.5, 0.34, 0.18, 0.12, 0, (0, 12, 7, 3, 0, 2, 3, 7, 10, 12, 7, 2),
        (0, 15, 19, 12, 10, 7, 3, 2, 12, 10, 7, 0)),
    5: (0.72, 0.04, 0.03, 0.02, 0, (0, 0, 7, 0, 12, 7, 0, 0), (0, 12, 7, 12, 15, 12, 7, 0)),
    6: (0.48, 0.02, 0.08, 0.01, 0, (0, 0, 7, 0, 0, 12, 7, 0, 0, 7, 3, 0),
        (0, 7, 12, 7, 0, 15, 12, 7, 3, 7, 0, 0)),
    7: (0.58, 0.08, 0.08, 0.05, 0, (0, 12, 7, 3, 0, 10, 7, 0), (0, 19, 15, 12, 10, 7, 3, 0)),
    8: (0.62, 0.03, 0.05, 0.02, 0, (0, 12, 7, 12, 3, 15, 7, 12), (0, 12, 19, 12, 15, 12, 7, 0)),
    9: (0.54, 0.05, 0.06, 0.03, 0, (0, 0, 10, 7, 0, 12, 10, 7), (0, 12, 10, 15, 7, 12, 3, 0)),
    10: (0.88, 0.14, 0.02, 0.04, 1, (0, 7, 10, 7, 3, 5, 7, 0), (0, 12, 15, 12, 10, 7, 3, 0)),
    11: (0.57, 0.18, 0.14, 0.08, 0, (0, 7, 12, 3, 10, 15, 7, 2), (0, 12, 19, 15, 10, 7, 14, 0)),
    12: (0.93, 0.16, 0.03, 0.16, 1, (0, 0, 7, 12, 3, 0), (0, 12, 19, 10, 7, 0)),
    13: (0.95, 0.38, 0.01, 0.28, 1, (0, 0, 12, 7, 0, -5), (0, 12, 19, 15, 7, 0)),
}
FALLBACK_PROFILE = PROFILES[3]          # VA 0x202ea80 is the id-3 struct
DENSITY_BANKS = ((1, 5, 10, 9, 13), (2, 3, 7, 8, 11, 12), (3, 4, 6, 7, 11))
WEIGHT = {True: 5.0, False: 1.0}        # VA 0xa63390 indexed by (strong == 0)
LEAP_TABLE = (0, 2, 3, 5, 7, 10, 12, 19)  # VA 0xa6469c


def mix(z: int) -> int:
    z &= MASK
    z = ((z ^ (z >> 30)) * 0xBF58476D1CE4E5B9) & MASK
    z = ((z ^ (z >> 27)) * 0x94D049BB133111EB) & MASK
    return z ^ (z >> 31)


def unit_of(z: int) -> float:
    return (mix(z) >> 11) * 2.0 ** -53


class Rng:
    def __init__(self, state: int):
        self.s = state & MASK

    def peek(self, k: int) -> int:
        return (self.s + k * GAMMA) & MASK

    def u64(self) -> int:
        self.s = self.peek(1)
        return mix(self.s)

    def unit(self) -> float:
        self.s = self.peek(1)
        return unit_of(self.s)


def clamp01(x: float) -> float:
    return min(max(x, 0.0), 1.0)


def f32(x) -> float:
    return float(F32(x))


def c_round(x: float) -> float:       # round(): half away from zero
    return math.copysign(math.floor(abs(x) + 0.5), x)


def lround(x: float) -> int:
    return int(c_round(x))


def fmod(x: float, y: float) -> float:
    return math.fmod(x, y)


def isnormal_pos(x: float) -> bool:
    return math.isfinite(x) and x >= 2.2250738585072014e-308


def snap_grid(g: float) -> float:
    if not isnormal_pos(g):
        return 0.25
    d05, d10, d025, d0125 = abs(g - 0.5), abs(g - 1.0), abs(g - 0.25), abs(g - 0.125)
    m = d10 if d10 <= d05 else d05
    m2 = m if m <= d025 else d025
    if d0125 < m2:
        return 0.125
    if d025 < m:
        return 0.25
    return 0.5 if d05 < d10 else 1.0


def present(lst, x) -> bool:
    return any(abs(e.on - x) < 1e-9 for e in lst)


@dataclass
class Ev:                     # 16-byte onset record {double, int, bool strong, bool accent}
    on: float
    idx: int
    strong: bool
    accent: bool


@dataclass
class Req:
    root: int
    root_raw: int
    scale: int
    lo: int
    hi: int
    total: float
    grid: float
    dens: float               # float32 values kept as python floats
    e98: tuple
    e90: tuple
    f78: float
    vel: int
    vrand: int
    ch: int
    legato: int
    slide: int
    bend: int
    post_a: int
    post_b: int
    seed: int


def parse_request(raw: bytes) -> Req:
    i = struct.unpack_from("<4i", raw, 0)
    length, grid = struct.unpack_from("<2d", raw, 0x10)
    fl = struct.unpack_from("<5f", raw, 0x20)
    vel, vrand, ch = struct.unpack_from("<3i", raw, 0x38)
    lo, hi = (min(i[2], i[3]), max(i[2], i[3]))
    lo = 0 if lo < 1 else min(lo, 127)
    hi = 0 if hi < 1 else min(hi, 127)
    if hi < lo:
        lo, hi = hi, lo
    root_raw = max(i[0], 0)
    ticks = length * 16.0 if (isnormal_pos(length)) else 128.0
    total = max(c_round(ticks) * 0.0625, 0.0625)
    c = [f32(clamp01(x)) for x in fl]
    return Req(root=min(root_raw, 127), root_raw=root_raw, scale=i[1], lo=lo, hi=hi,
               total=total, grid=snap_grid(grid), dens=c[0], e98=(c[1], c[2]),
               e90=(c[3], c[4]), f78=f32(clamp01(struct.unpack_from("<f", raw, 0x34)[0])),
               vel=1 if vel < 2 else min(vel, 127), vrand=min(max(vrand, 0), 126),
               ch=min(max(ch, 1), 16), legato=raw[0x44], slide=raw[0x45], bend=raw[0x46],
               post_a=raw[0x47], post_b=raw[0x48], seed=struct.unpack_from("<I", raw, 0x4C)[0])


@dataclass
class Cfg:
    profile: int
    merge_p: float
    c2: float
    c3: float
    variant: int
    pickup: int
    f74: float
    ranges: list = field(default_factory=list)   # [(start, length, cap)]


def parse_config(raw: bytes, vec: bytes = b"") -> Cfg:
    prof, = struct.unpack_from("<i", raw, 0)
    a, b, c = struct.unpack_from("<3f", raw, 4)
    variant, = struct.unpack_from("<i", raw, 0x10)
    f74, = struct.unpack_from("<f", raw, 0x18)
    ranges = [struct.unpack_from("<ddi", vec, k) for k in range(0, len(vec), 0x18)]
    return Cfg(profile=prof, merge_p=f32(clamp01(a)), c2=f32(clamp01(b)), c3=f32(clamp01(c)),
               variant=variant, pickup=raw[0x14], f74=f32(clamp01(f74)), ranges=ranges)


def range_ok(start: float, length: float) -> bool:
    return math.isfinite(start) and math.isfinite(length) and length > 0.0


def pick_profile(q: Req, cfg: Cfg, rng: Rng) -> int:
    if cfg.profile != 0:
        return cfg.profile
    d = F32(q.dens)
    bank = DENSITY_BANKS[0] if d < F32(0.35) else (DENSITY_BANKS[2] if d > F32(0.72) else DENSITY_BANKS[1])
    if len(bank) < 2:
        return bank[0]
    rng.s = (q.seed + 2 * GAMMA) & MASK          # seed + 0x3c6ef372fe94f82a
    return bank[mix(rng.s) % len(bank)]


def pick_variant(pid: int, cfg: Cfg, rng: Rng):
    recs = PATTERN_BANK.get(pid, ())
    if not recs:
        return PATTERN_BANK[3][0]
    n = len(recs)
    if cfg.variant < 0:
        k = rng.u64() % n if n > 1 else 0
    else:
        k = cfg.variant % n
    return recs[k]


def scale_pool(q: Req) -> list[int]:
    idx = q.scale if 1 <= q.scale < 68 else 1
    pcs = SCALE_SETS[idx]
    pool = [n for n in range(q.lo, q.hi + 1) if ((n - q.root) % 12) in pcs]
    if not pool:
        r = q.root
        if q.root_raw < q.lo:
            r = q.lo
        if q.hi < max(q.lo, q.root):
            r = q.hi
        pool = [r]
    return pool


def base_note(pool, q: Req) -> int:
    roots = [n for n in pool if (n - q.root) % 12 == 0] or pool
    target = (q.hi - q.lo) * 0.3 + q.lo
    best, bd = roots[0], 1.79769313486232e308
    for n in roots:
        d = abs(n - target)
        if d < bd:
            best, bd = n, d
    return best


def nearest(pool, target: int, prefer_high: bool) -> int:
    cur, bd = pool[0], 0x7FFFFFFF
    for n in pool:
        d = abs(n - target)
        if d < bd:
            cur, bd = n, d
        elif d == bd:
            keep = (n <= cur) if prefer_high else (cur <= n)
            if not keep:
                cur = n
    return cur


def first_nearest(pcs, x: float) -> int:
    best, bd = pcs[0], 1.79769313486232e308
    for p in pcs:
        d = abs(p - x)
        if d < bd:
            best, bd = p, d
    return best


@dataclass
class Rec:                    # 0x48-byte record; the first 0x38 bytes are exported
    on: float
    length: float
    pitch: int
    vel: int
    ch: int
    kind: int                 # +0x1c accent byte, 2 = slide
    b20: int
    acc: int                  # +0x21 velocity accent
    i24: int
    tick: int
    bend: int
    slide: int
    slide_from: int
    accent: int               # +0x38 (not exported)
    flag: int                 # +0x39 profile flag
    d0: float                 # +0x40 profile length scale

    def pack38(self) -> bytes:
        return (struct.pack("<ddiiiiBB", self.on, self.length, self.pitch, self.vel, self.ch, self.kind,
                            self.b20, self.acc) + b"\0\0" +
                struct.pack("<iiiB", self.i24, self.tick, self.bend, self.slide) + b"\0\0\0" +
                struct.pack("<i", self.slide_from))


# Mask for the uninitialised padding bytes of the exported 0x38 record.
PAD_BYTES = (0x22, 0x23, 0x31, 0x32, 0x33)


def odd_merge(A, B, p: float, rng: Rng):
    """L1936-2160: start from A, drop A-only onsets, then per B onset either
    copy its flags onto the matching entry or append it."""
    work = [Ev(e.on, e.idx, e.strong, e.accent) for e in A]
    i = 0
    while i < len(work):
        if present(B, work[i].on):
            i += 1
            continue
        if rng.unit() < p:
            del work[i]
        else:
            i += 1
    for b in B:
        hit = next((w for w in work if abs(w.on - b.on) < 1e-9), None)
        u = rng.unit()
        if hit is not None:
            if u < p:
                hit.idx, hit.strong, hit.accent = b.idx, b.strong, b.accent
        elif u < p:
            work.append(Ev(b.on, b.idx, b.strong, b.accent))
    work.sort(key=lambda e: e.on)
    return work


@dataclass
class Derived:
    e68: float
    e40: float
    f70: int
    dd8: float
    e88: float
    e58: float
    e28: float
    e30: float
    ed0: float
    e38: float
    e70: float
    de0: float
    dd0: float
    e18_even: float
    e18_odd: float
    e48: float
    e10: float
    df0: float


def derive(q: Req, cfg: Cfg) -> Derived:
    d = q.dens
    e40 = d * 0.75 + 0.25
    x = e40 * q.e98[1]
    ed0 = (d * 0.7 + 0.3) * cfg.c2
    return Derived(
        e68=d * 0.18 + (q.e98[0] * 0.72 + 0.45), e40=e40, f70=math.floor(x + x), dd8=clamp01(x),
        e88=clamp01(float((F32(q.dens) + F32(-0.7)) * F32(0.65))), e58=clamp01(cfg.f74 * 0.48),
        e28=clamp01((d * 0.65 + 0.2) * q.e98[1]), e30=clamp01((d * -0.22 + 0.82) * cfg.c3),
        ed0=ed0, e38=clamp01(ed0 * 0.45 + 0.45), e70=clamp01(ed0 * 0.5 + 0.3),
        de0=clamp01(cfg.f74 * 0.82), dd0=clamp01(q.e90[1] * 0.65 + 0.35),
        e18_even=clamp01(0.0 + ed0), e18_odd=clamp01(0.18 + ed0),
        e48=q.e90[0] * 5.0, e10=q.e90[1] * 20.0, df0=d * 0.8 + 0.2)


class _Tap(Rng):
    """Rng that remembers every state it takes (the post stages keep S in registers)."""

    def __init__(self, state: int):
        self.history: list[int] = []
        super().__init__(state)

    def __setattr__(self, key, value):
        object.__setattr__(self, key, value)
        if key == "s" and hasattr(self, "history"):
            self.history.append(value)


def ghost_stage(recs, q: Req, total: float, bars: int, base: int, rng: Rng) -> None:
    """LAB_00a892b3 (request +0x47): per bar, with probability clamp(0.28d+0.12),
    one ghost note (kind 8, base pitch, half velocity, 1/16) on a free 1/16 slot."""
    if F32(q.dens) < F32(0.55):
        return
    p = clamp01(q.dens * 0.28 + 0.12)
    gvel = max(1, q.vel >> 1)
    for bar in range(bars):
        s0 = rng.s
        rng.s = (s0 + GAMMA) & MASK
        if not unit_of(rng.s) < p:
            continue
        end = min(bar * 4.0 + 4.0, total) + -1e-09
        t = bar * 4.0 + 0.25
        cands = []
        while t < end:
            if not any(abs(r.on - t) < 1e-9 for r in recs):
                cands.append(t)
            t = t + 0.25
        if not cands:
            continue
        if len(cands) >= 2:
            rng.s = (s0 + 2 * GAMMA) & MASK
            k = mix(rng.s) % len(cands)
        else:
            k = 0
        on = cands[k]
        recs.append(Rec(on=on, length=0.0625, pitch=base, vel=gvel, ch=q.ch, kind=8, b20=0, acc=0, i24=0,
                        tick=lround(on * 4.0), bend=0, slide=0, slide_from=60, accent=0, flag=0, d0=0.5))


def ratchet_stage(recs, q: Req, total: float, bars: int, prof, rng: Rng) -> None:
    """LAB_00a89b20 (request +0x48): per bar, with probability clamp(d2*(0.65d+0.35)),
    one note of the bar becomes kind 3 and gets a copy 1/8 later at velocity-7."""
    d2 = prof[2]
    if F32(q.dens) < F32(0.68) or not d2 > 0.0:
        return
    recs.sort(key=lambda r: r.on)
    p = clamp01(d2 * (q.dens * 0.65 + 0.35))
    limit_total = total + -1e-09
    for bar in range(bars):
        s0 = rng.s
        rng.s = (s0 + GAMMA) & MASK
        if not unit_of(rng.s) < p or not recs:
            continue
        n = len(recs)
        cands = []
        for j, r in enumerate(recs):
            if r.b20 and r.kind != 8 and math.floor(r.on * 0.25) == bar:
                lim = recs[j + 1].on + -1e-09 if j + 1 < n else limit_total
                t = r.on + 0.125
                if t < lim and t < limit_total:
                    cands.append(j)
        if not cands:
            continue
        if len(cands) >= 2:
            rng.s = (s0 + 2 * GAMMA) & MASK
            k = mix(rng.s) % len(cands)
        else:
            k = 0
        r = recs[cands[k]]
        r.kind, r.i24, r.accent = 3, 0, 0
        new = Rec(**r.__dict__)
        new.on = c_round((r.on + 0.125) * 16.0) * 0.0625
        new.vel = min(max(r.vel, 8), 134) - 7
        new.i24 = 1
        recs.append(new)
        recs.sort(key=lambda x: (x.on, x.i24))


def engine(request: bytes, config: bytes, config_vec: bytes = b"", trace: dict | None = None):
    """Return the exported 0x38-byte events (as Rec list) for one engine call."""
    q = parse_request(request)
    cfg = parse_config(config, config_vec)
    tr = trace if trace is not None else {}
    rng = Rng(q.seed + GAMMA)
    pid = pick_profile(q, cfg, rng)
    prof = PROFILES.get(pid, FALLBACK_PROFILE) if 1 <= pid <= 13 else FALLBACK_PROFILE
    d0, d1, _d2, d3, pflag, v28, v40 = prof
    patt_a, patt_b = pick_variant(pid, cfg, rng)
    tr["pid"], tr["patterns"] = pid, (patt_a, patt_b)
    pool = scale_pool(q)
    base = base_note(pool, q)
    idx = q.scale if 1 <= q.scale < 68 else 1
    pcs = list(SCALE_SETS[idx])
    grid, total = q.grid, q.total
    nb = int(math.ceil(total * 0.25))
    bars = nb if nb >= 2 else 1
    efc = math.floor(4.0 / grid)
    f00 = max(1, efc)
    D = derive(q, cfg)
    no_pickup = (F32(q.dens) <= F32(0.72)) or grid < 0.249999999 or cfg.pickup == 0 or \
        (F32(q.e98[0]) <= F32(0.55))
    ranges = [(s, l, c) for s, l, c in cfg.ranges]
    use_ranges = bool(ranges) and cfg.f74 > 0.0

    recs: list[Rec] = []
    mem = {0: [], 1: []}
    prev_pitch = base
    have_prev = False
    tr["bars"] = []
    bar = 0
    while True:
        boff = bar * 4.0
        if total + -1e-9 <= boff:
            break
        odd = bar & 1
        A = list(parse_pattern(patt_a, grid))
        B = list(parse_pattern(patt_b, grid))
        A = [Ev(e.onset, e.source_index, e.strong, e.accent) for e in A]
        B = [Ev(e.onset, e.source_index, e.strong, e.accent) for e in B]
        if odd:
            work = odd_merge(A, B, cfg.merge_p, rng)
            if not work:
                work = [Ev(0.5, 2, True, False)]
        else:
            work = A if A else [Ev(0.0, 0, True, False)]
        btr = {"merged": [(e.on, e.idx, e.strong, e.accent) for e in work]}

        # thinning (L2380)
        n = len(work)
        target = lround(n * D.e68)
        if f00 < target:
            target = efc
        if target < 2:
            target = 1
        if n > 1 and target < n:
            while True:
                kill = 1
                s0 = rng.s
                if len(work) > 1:
                    if len(work) > 2:
                        best = None
                        for j in range(1, len(work)):
                            e = work[j]
                            t = WEIGHT[e.strong]
                            frac = fmod(e.on + 1e-9, 1.0)
                            sc = (t + 1.5) if frac < 2e-9 else (q.e90[0] * 1.25 + t)
                            if e.accent:
                                sc += 0.5
                            sc = unit_of(s0 + j * GAMMA) * 0.35 + sc
                            if best is None or sc < best:
                                if best is None and sc >= 1.79769313486232e308:
                                    sc = 1.79769313486232e308
                                kill, best = j, sc
                        rng.s = (s0 + (len(work) - 1) * GAMMA) & MASK
                    else:
                        rng.s = (s0 + GAMMA) & MASK
                del work[kill]
                if not (len(work) > 1 and target < len(work)):
                    break

        # grid fill (L2468)
        while len(work) < target:
            cands = []
            g = 0.0
            while True:
                pos = c_round(g / grid) * grid
                if not present(work, pos):
                    cands.append(pos)
                g = g + grid
                if not g < 3.999999999:
                    break
            if not cands:
                break
            c = len(cands)
            k = rng.u64() % c if c > 1 else 0
            if F32(q.e90[0]) > F32(0.55):
                sub = [i for i in range(c) if 0.2 < fmod(cands[i] + 1e-9, 1.0) < 0.95]
                if sub:
                    k = sub[rng.u64() % len(sub)] if len(sub) >= 2 else sub[0]
            on = cands[k]
            work.append(Ev(on, lround(on * 4.0), fmod(on + 1e-9, 2.0) < 1e-9, False))

        # onset shifts (L2727), bars >= 2 only
        if bar > 1 and len(work) > 1 and D.f70 >= 0:
            m = len(work) - 1
            for _ in range(D.f70 + 1):
                s0 = rng.s
                s = (s0 + GAMMA) & MASK
                if unit_of(s) < D.dd8:
                    if m < 2:
                        j = 0
                    else:
                        s = (s0 + 2 * GAMMA) & MASK
                        j = mix(s) % m
                    i = j + 1
                    s = (s + GAMMA) & MASK
                    delta = grid if unit_of(s) < 0.5 else -grid
                    new = c_round((delta + work[i].on) / grid) * grid
                    if 0.0 <= new < 4.0 and not present(work, new):
                        work[i].on = new
                        work[i].idx = lround(new * 4.0)
                rng.s = s

        # pick-up (L2834)
        if not no_pickup:
            s0 = rng.s
            if rng.unit() < D.e88:
                cands = [Ev(e.on - 0.125, e.idx, False, False) for e in work
                         if e.on - 0.125 >= 0.0 and not present(work, e.on - 0.125)]
                if cands:
                    if len(cands) < 2:
                        k = 0
                    else:
                        rng.s = (s0 + 2 * GAMMA) & MASK
                        k = mix(rng.s) % len(cands)
                    work.append(cands[k])
        work.sort(key=lambda e: e.on)
        btr["sorted"] = [(e.on, e.idx, e.strong, e.accent) for e in work]

        # config-range drops (L3138)
        if ranges and cfg.f74 > 0.0 and len(work) >= 2:
            i = 1
            while i < len(work):
                t = work[i].on + boff
                cov = any(range_ok(s, l) and s <= t + 1e-9 and t < s + l - 1e-9 for s, l, _ in ranges)
                if cov and not work[i].strong and rng.unit() < D.e58:
                    del work[i]
                else:
                    i += 1

        # per-event degree / pitch / velocity (L3175-3860)
        degs = []
        n = len(work)
        seq = v40 if odd else v28
        mem_sel = mem[odd]
        e18 = D.e18_odd if odd else D.e18_even
        for i, ev in enumerate(work):
            t = c_round((boff + ev.on) * 16.0) * 0.0625
            if not (0.0 <= t < total + -1e-9):
                continue
            cap_found, cap = False, 127
            for s, l, cp in ranges:
                if range_ok(s, l) and s <= t + 1e-9 and t < s + l - 1e-9:
                    cp = 0 if cp < 1 else cp
                    cap = min(cap, cp)
                    cap = 127 if cap > 126 else cap
                    cap_found = True
            pos2 = fmod(c_round(ev.on * 16.0) * 0.0625 + 1e-9, 2.0)
            deg = 0
            if bar != bars - 1 or i != n - 1:
                deg = seq[i % len(seq)] if seq else 0
                if odd and mem[0]:
                    if cfg.merge_p < rng.unit():
                        deg = mem[0][i % len(mem[0])]
                s_after = rng.s
                if bar > 1:
                    if mem_sel:
                        deg = mem_sel[i % len(mem_sel)]
                    s_after = rng.peek(1)
                    if unit_of(s_after) < D.e28:          # 0x987f92: the leap pick is kept
                        s_after = rng.peek(2)
                        deg = LEAP_TABLE[mix(s_after) & 7]
                low_dens = F32(q.dens) < F32(0.3)
                state = "final"
                if i == 0 or abs(pos2) >= 1e-9:
                    if i == 0:
                        deg = 0
                    rng.s = s_after
                else:
                    rng.s = (s_after + GAMMA) & MASK
                    if unit_of(rng.s) < D.e30:
                        rng.s = (s_after + 2 * GAMMA) & MASK
                        deg = 0 if unit_of(rng.s) < 0.76 else 7
                go = "810a" if low_dens else "8121"
                while True:
                    if go == "810a":
                        if 0 <= deg < 13 and deg in (0, 7, 12):
                            go = "8121"
                            continue
                        deg = 0 if rng.unit() < 0.75 else 7
                        go = "812f" if odd else "8271"
                        continue
                    if go == "8121":
                        go = "8271" if not odd else "812f"
                        continue
                    if go == "812f":
                        if i != 1 or D.ed0 <= 0.26 or D.e38 <= rng.unit():
                            go = "8271"
                            continue
                        deg = 12
                        if len(v40) >= 3:
                            deg = v40[2] if v40[2] >= 13 else 12
                        state = "final"
                        break
                    if go == "8271":
                        if deg < 12:
                            if deg < 0:
                                deg = deg if rng.unit() < D.e70 else deg + 12
                            state = "done"
                        else:
                            state = "final"
                        break
                if state == "final":
                    if e18 <= rng.unit():
                        deg = (deg & 0xFFFFFFFF) % 12
            if cap_found:
                s = rng.peek(1)
                rng.s = s
                if unit_of(s) < D.de0:
                    dd = fmod(c_round(ev.on * 16.0) * 0.0625 + 1e-9, 2.0)
                    deg = 0
                    if abs(dd) >= 1e-9:
                        rng.s = (s + GAMMA) & MASK
                        deg = 0 if unit_of(rng.s) < 0.78 else 7
            degs.append(deg)

            # pitch
            third = first_nearest(pcs, 3.5) if pcs else 0
            seventh = first_nearest(pcs, 10.5) if pcs else 0
            second = first_nearest(pcs, 2.0) if pcs else 0
            octv = (deg // 12) * 12 if deg >= 0 else -12
            r = deg % 12
            tgt = deg
            if r in (3, 4):
                tgt = octv + third
            elif r in (10, 11):
                tgt = octv + seventh
            elif r in (1, 2):
                tgt = octv + second
            pitch = nearest(pool, tgt + base, prefer_high=bool(odd))
            pitch = min(max(pitch, q.lo), q.hi)
            if cap_found and cfg.f74 > 0.0:
                lim = cap - 5
                if lim < pitch:
                    while pitch - 12 >= q.lo:
                        cand = nearest(pool, pitch - 12, prefer_high=False)
                        if cand >= pitch:
                            break
                        pitch = cand
                        if cand <= lim:
                            break
                pitch = min(max(pitch, q.lo), q.hi)

            # velocity
            acc = 0
            strong_path = ev.strong or i == 0 or abs(fmod(c_round(ev.on * 16.0) * 0.0625 + 1e-9, 2.0)) < 1e-9
            if strong_path:
                acc = 1 if rng.unit() < D.dd0 else 0
            if q.vrand >= 1:
                vel = (rng.u64() % (2 * q.vrand + 1)) - q.vrand + q.vel
            else:
                vel = q.vel
            if acc:
                vel += lround(D.e10)
            elif fmod(ev.on + 1e-9, 1.0) > 0.2:
                vel -= lround(D.e48)
            vel = 1 if vel < 2 else min(vel, 127)

            kind, slide, slide_from = int(ev.accent), 0, 60
            if have_prev:
                if q.slide and abs(pitch - prev_pitch) > 1:
                    if rng.unit() < clamp01(d1 * D.e40):
                        kind, slide, slide_from = 2, 1, prev_pitch
            bend = 0
            if q.bend:
                s0 = rng.s
                if rng.unit() < clamp01(d3 * D.df0):
                    a = unit_of(s0 + 2 * GAMMA)
                    b = unit_of(s0 + 3 * GAMMA)
                    rng.s = (s0 + 3 * GAMMA) & MASK
                    mag = 50 if b < 0.7 else 100
                    bend = mag if a < 0.5 else -mag
            recs.append(Rec(on=t, length=grid, pitch=pitch, vel=vel, ch=q.ch, kind=kind, b20=1,
                            acc=acc, i24=0, tick=lround(t * 4.0), bend=bend, slide=slide,
                            slide_from=slide_from, accent=int(ev.accent), flag=pflag, d0=d0))
            have_prev = True
            prev_pitch = pitch
        if not mem[odd]:
            mem[odd] = degs
        btr["degs"] = degs
        tr["bars"].append(btr)
        bar += 1
        if bar == bars:
            break

    if not recs:
        recs = [Rec(on=0.0, length=min(grid, total), pitch=base, vel=q.vel, ch=q.ch, kind=0, b20=1,
                    acc=0, i24=0, tick=0, bend=0, slide=0, slide_from=60, accent=0, flag=pflag, d0=d0)]
    tr["rng_loop_end"] = rng.s
    post = _Tap(rng.s)
    if q.post_a:
        ghost_stage(recs, q, total, bars, base, post)
    if q.post_b:
        ratchet_stage(recs, q, total, bars, prof, post)
    rng.s = post.s
    tr["post_states"] = post.history
    tr["records"] = [Rec(**r.__dict__) for r in recs]
    recs.sort(key=lambda r: (r.on, r.i24))
    k = 1
    while k < len(recs):
        if abs(recs[k - 1].on - recs[k].on) < 1e-9:
            a, b = recs[k - 1], recs[k]
            if a.b20 == 0:
                if b.b20 == 0:
                    drop_prev = a.acc == 0 and b.acc != 0
                else:
                    drop_prev = a.acc == 0
            else:
                drop_prev = False
            del recs[k - 1 if drop_prev else k]
            continue
        k += 1

    n = len(recs)
    for k, r in enumerate(recs):
        nxt = recs[k + 1].on if k + 1 < n else total
        nxt = min(nxt, total)
        gap = nxt - r.on
        if gap <= 0.0625:
            gap = 0.0625
        if r.kind == 3:
            capl = 0.125
        elif r.accent == 0:
            capl = grid if r.flag == 0 else (gap if gap <= grid * 1.5 else grid * 1.5)
        else:
            capl = gap if r.flag != 0 else (gap if gap <= grid + grid else grid + grid)
        fac = r.d0 * q.f78 * 0.82 + 0.18
        fac = min(max(fac, 0.1), 1.0)
        if gap <= capl:
            capl = gap
        L = c_round(capl * fac * 16.0) * 0.0625
        if L <= 0.0625:
            L = 0.0625
        if L <= gap:
            gap = L
        rem = total - r.on
        L2 = gap if gap <= rem else rem
        L2 = c_round(L2 * 16.0) * 0.0625
        if L2 <= 0.0625:
            L2 = 0.0625
        if total < r.on + L2:
            L2 = c_round(rem * 16.0) * 0.0625
            if L2 <= 0.0625:
                L2 = 0.0625
        r.length = L2
        if q.legato and k + 1 < n and recs[k + 1].on - r.on < L2:
            L3 = c_round((recs[k + 1].on - r.on) * 16.0) * 0.0625
            r.length = 0.0625 if L3 <= 0.0625 else L3
    recs = [r for r in recs if 0.0 <= r.on < total and r.length > 0.0]

    for r in recs:
        r.pitch = min(max(r.pitch, q.lo), q.hi)
        r.vel = min(max(r.vel, 1), 127)
        r.ch = min(max(r.ch, 1), 16)
        on = max(c_round(r.on * 16.0) * 0.0625, 0.0)
        ln = max(c_round(r.length * 16.0) * 0.0625, 0.0625)
        if total < on + ln:
            ln = c_round((total - on) * 16.0) * 0.0625
            if ln <= 0.0625:
                ln = 0.0625
        r.on, r.length = on, ln
    tr["rng_end"] = rng.s
    return recs


# --------------------------------------------------------------------------- replay

PAD_MASK = bytes(0 if (k % 0x38) in PAD_BYTES else 0xFF for k in range(0x38))


def masked(blob: bytes) -> bytes:
    return bytes(b & PAD_MASK[k % 0x38] for k, b in enumerate(blob))


POST_PC = 0x989290     # first instruction after the per-bar loop's stores (ghost stage 0x9892b3)


def check(*paths: str) -> int:
    """Replay captures of probe_bass_engine.gdb.py; print counters, return 0 iff all match."""
    import json
    total = ok = bars_total = bars_ok = rng_ok = 0
    for path in paths:
        for line in open(path):
            c = json.loads(line)
            if c.get("bp") != "bass_engine":
                continue
            total += 1
            tr: dict = {}
            recs = engine(bytes.fromhex(c["request"]), bytes.fromhex(c["config"]),
                          bytes.fromhex(c.get("config_vec", "")), tr)
            got = b"".join(r.pack38() for r in recs)
            if masked(got) == masked(bytes.fromhex(c["events"])):
                ok += 1
            elif ok == total - 1:
                print("first mismatch:", path, c.get("label"), c.get("patch"))
            bar_lists = [s[2] for s in c["sorts"] if s[0] == "0x98f6a0"]
            for blob, b in zip(bar_lists, tr["bars"]):
                raw = bytes.fromhex(blob)
                cap = [struct.unpack_from("<dibb", raw, k) for k in range(0, len(raw), 16)]
                bars_total += 1
                bars_ok += sorted((round(o, 9), i, s, a) for o, i, s, a in cap) == \
                    sorted((round(o, 9), i, int(s), int(a)) for o, i, s, a in b["sorted"])
            seed = struct.unpack_from("<I", bytes.fromhex(c["request"]), 0x4C)[0]
            states = [(pc, s) for pc, s in c["draws"]
                      if ((s - seed) * pow(GAMMA, -1, 1 << 64)) % (1 << 64) < 1 << 20]
            loop = [s for pc, s in states if pc < POST_PC]
            post = [s for pc, s in states if pc >= POST_PC]
            rng_ok += bool(loop) and loop[-1] == tr["rng_loop_end"] and all(s in tr["post_states"] for s in post)
    print(f"end_to_end={ok}/{total} bar_lists={bars_ok}/{bars_total} rng_end={rng_ok}/{total}")
    return 0 if total and ok == total and bars_ok == bars_total and rng_ok == total else 1


if __name__ == "__main__":
    import sys
    raise SystemExit(check(*sys.argv[1:]))
