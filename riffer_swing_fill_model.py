#!/usr/bin/env python3
"""Clean-room model of the two UI controls that act *outside* the StepSequencer
generator 0x8e4ae0 in Riffer 4.1.0, plus a checker for probe_swing_fill.gdb.py
captures.

SWING (playback-time).  The knob (editor slider +0x1d8, handler 0x52aa9c ->
lambda 0x536110 -> setter 0x8a1050) stores the percent at track +0x750 and the
pair ratio  s = 0.5 + pct * 0.25 * 0.01  at track +0x7b8.  The playback step
mapper 0x8f46b0 (and the UI twin 0x8f4550) converts a play position x, measured
in swing pairs (two steps), into a step index and an in-step phase:

    f = floor(x); r = x - f
    r <= s : step = 2f,     phase = r / s
    r >  s : step = 2f + 1, phase = (r - s) / (1 - s)

i.e. the first step of every pair is stretched to the fraction s of the pair.
Notes are not moved; the grid is time-warped while it is played back.

FILL (note-list post-pass).  The slider (editor +0x248 -> lambda 0x536280)
stores min(v, 100) at track +0x93b (setter 0x87e140) and re-runs 0x8ab930,
which strips every note tagged "RootFill" and calls 0x8ac7d0; generation calls
0x8ac7d0 as well (0x8aa6ea). For each step of the loop it rolls U(1,100) and,
when the roll is <= FILL and no unmuted note covers the step, appends a root
note tagged "RootFill".
"""
from __future__ import annotations

import json
import struct
import sys

SWING_BASE = 0.5                 # 0x9ea1e0
FILL_LENGTHS = (75, 88, 100, 100)  # 0xa5d360, ticks (100 ticks = one 1/16 step)
FILL_VEL_LO, FILL_VEL_HI = -14, 8  # 0x8acdd3: movabs 0x8fffffff2
FILL_VEL_OFFSET = -4               # 0x8ace00
FILL_OCTAVE_P = 0.125              # 0xa41a28
SEED_XOR_STEPS = 0x8DA6B343        # 0x8accd6
SEED_XOR_OCTAVE = 0x3B92F47D       # 0x8acd51
GRID_TICKS = 0xC80                 # 32 steps * 100
TICKS_PER_STEP = 100


# --------------------------------------------------------------------- swing
def swing_ratio(pct: int) -> float:
    return pct * 0.25 * 0.01 + SWING_BASE   # same operation order as 0x8a1091..0x8a10a1


def swing_map(x: float, s: float) -> tuple[float, float]:
    """0x8f4716..0x8f477e: (2*pair + half, phase in the half)."""
    import math
    f = math.floor(x)
    r = x - f
    if r > s:
        return 2 * f + 1.0, (r - s) / (1.0 - s)
    return 2 * f + 0.0, (r / s if s > 0 else 0.0)


# ---------------------------------------------------------------------- RNG
class MT19937:
    def __init__(self, seed: int):
        self.mt = [0] * 624
        self.mt[0] = seed & 0xFFFFFFFF
        for i in range(1, 624):
            p = self.mt[i - 1]
            self.mt[i] = (0x6C078965 * (p ^ (p >> 30)) + i) & 0xFFFFFFFF
        self.i = 624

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


def uniform_int(g: MT19937, a: int, b: int) -> int:
    """0x8e46b0: libstdc++ uniform_int_distribution, Lemire nearly-divisionless."""
    urange = b - a + 1
    prod = g() * urange
    low = prod & 0xFFFFFFFF
    if low < urange:
        thresh = (2**32 - urange) % urange
        while low < thresh:
            prod = g() * urange
            low = prod & 0xFFFFFFFF
    return (prod >> 32) + a


def canonical(g: MT19937) -> float:
    """generate_canonical<double, 53> on a 32-bit engine (0x8ad2c0 loop)."""
    s = g() + g() * 4294967296.0
    u = s / 18446744073709551616.0
    return u if u < 1.0 else 0.9999999999999999


# --------------------------------------------------------------------- fill
NOTE = struct.Struct("<HHBBBBiBBHiiQ")   # 0x20-byte note record


def parse_notes(hexstr: str) -> list[tuple]:
    b = bytes.fromhex(hexstr)
    return [NOTE.unpack_from(b, o) for o in range(0, len(b), 0x20)]


def choose_root(notes, key: int, scale: list[int]):
    """0x8acb7d..0x8acc8a: lowest unmuted note in the key's pitch class, else the
    lowest scale pitch in it; None means the 0x8daa60 fallback runs."""
    cands = [n[2] for n in notes if n[3] == 0 and n[2] % 12 == key]
    if cands:
        return min(cands)
    cands = [p for p in scale if (abs(p) % 12) * (1 if p >= 0 else -1) == key]
    return min(cands) if cands else None


def fill_steps(loop_start: int, loop_end: int) -> range:
    s0 = min(loop_start, 31)
    e = loop_end if s0 <= loop_end else loop_start
    return range(s0, max(min(e, 31), s0) + 1)


def fill(notes, fill_pct: int, loop: tuple[int, int], root: int, hi: int, scale: list[int],
         seed: int, vel_avg: int, tag: int) -> list[tuple]:
    """Appended RootFill notes (start, len, pitch, vel, step, tag), in insertion order."""
    g = MT19937(seed ^ SEED_XOR_STEPS)
    g_oct = MT19937(seed ^ SEED_XOR_OCTAVE)
    work = list(notes)
    added = []
    for step in fill_steps(*loop):
        if uniform_int(g, 1, 100) > fill_pct:
            continue
        tick = step * TICKS_PER_STEP
        if any(n[3] == 0 and n[0] <= GRID_TICKS - 1 and n[0] <= tick < ((n[0] + n[1]) & 0xFFFF)
               for n in work):
            continue
        length = min(GRID_TICKS - tick, FILL_LENGTHS[uniform_int(g, 0, 3)])
        vel = min(uniform_int(g, FILL_VEL_LO, FILL_VEL_HI) + vel_avg, 127)
        vel = 1 if vel < 2 else vel
        pitch = root
        if root + 12 <= hi and (root + 12) in scale and canonical(g_oct) < FILL_OCTAVE_P:
            pitch = root + 12
        length = 1 if length < 2 else length
        pitch = max(0, min(127, pitch))
        rec = (tick, length, pitch, 0, 0, 0, vel, 0, 1, None, 0, step, tag)
        work.append(rec)
        added.append(rec)
    return added


# ------------------------------------------------------------------ checker
def note_key(n):  # comparable fields (+0x0e/+0x0f are left unwritten for fill notes)
    return n[:9] + n[10:]


def check(path: str, tag_addr: int | None = None) -> int:
    fails: list[str] = []
    n_fill = n_map = n_set = added_total = 0
    pcts = set()
    for i, line in enumerate(open(path)):
        r = json.loads(line)
        tag = f"#{i} [{r['label']}]"
        if r["bp"] == "swing_set":
            n_set += 1
            if r["ratio"] != swing_ratio(r["pct"]):
                fails.append(f"{tag}: ratio {r['ratio']} != model {swing_ratio(r['pct'])}")
        elif r["bp"] == "swing_map":
            n_map += 1
            pcts.add(r["pct"])
            if r["ratio"] != swing_ratio(r["pct"]):
                fails.append(f"{tag}: map ratio {r['ratio']} != model")
            idx, ph = swing_map(r["x"], r["ratio"])
            if idx != r["idx2"] or abs(ph - r["phase"]) > 1e-12:
                fails.append(f"{tag}: x={r['x']} s={r['ratio']} got ({r['idx2']},{r['phase']}) "
                             f"model ({idx},{ph})")
        elif r["bp"] == "fill":
            n_fill += 1
            nin, nout = parse_notes(r["notes_in"]), parse_notes(r["notes_out"])
            style = bytes.fromhex(r["style"])
            seed = struct.unpack_from("<I", style, 0x70)[0]
            hi = struct.unpack_from("<i", style, 0x14)[0]
            scale = list(struct.unpack(f"<{len(r['scale']) // 8}i", bytes.fromhex(r["scale"])))
            if sum(n[6] for n in nin) != r["vel_sum"] or len(nin) != r["count"]:
                fails.append(f"{tag}: velocity sum/count differ from the note list")
            root = choose_root(nin, r["key"], scale)
            if root is None:
                root = r["root"]   # 0x8daa60 fallback, not modelled
            elif root != r["root"]:
                fails.append(f"{tag}: root {r['root']} model {root}")
            tagp = tag_addr if tag_addr is not None else next(
                (n[12] for n in nout if n not in nin), 0)
            avg = int(r["vel_sum"] / r["count"]) + FILL_VEL_OFFSET
            added = fill(nin, r["fill"], tuple(r["loop"]), root, hi, scale, seed, avg, tagp)
            added_total += len(added)
            want = sorted(map(note_key, nin + added))
            got = sorted(map(note_key, nout))
            if want != got:
                extra = [n for n in got if n not in want][:3]
                miss = [n for n in want if n not in got][:3]
                fails.append(f"{tag}: fill={r['fill']} out {len(nout)} model {len(nin) + len(added)} "
                             f"unexpected {extra} missing {miss}")
            if [n[0] for n in nout] != sorted(n[0] for n in nout):
                fails.append(f"{tag}: output not sorted by start")
    print(f"swing_set={n_set} swing_map={n_map} swing_pcts={sorted(pcts)} fill_calls={n_fill} "
          f"fill_notes_added={added_total} failures={len(fails)}")
    for f in fails[:30]:
        print("  FAIL", f)
    return 1 if fails or not (n_fill or n_map) else 0


if __name__ == "__main__":
    sys.exit(check(sys.argv[1]))
