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


# ----------------------------------------------------------- stage 3: contours
CONTOURS = {0: (0xA5E074, 10), 1: (0xA5E09C, 9), 2: (0xA5E0C0, 7), 3: (0xA5EBD0, 8), 4: (0xA5EBF0, 8),
            5: (0xA5E0DC, 6), 6: (0xA5EC10, 8), 7: (0xA5EC30, 8)}            # jump table 0xa5d544
CONTOUR_DEFAULT = (0xA5EC50, 8)                                              # mode 8
CONTOUR_B_STATIC = {1: (0xA5ECE0, 13), 3: (0xA5ED14, 7), 6: (0xA5E0F4, 7), 8: (0xA5E110, 7)}
CONTOUR_B_DEFAULT = (0xA5ED30, 8)                                            # sub >= 9


def ints_at(addr: int, n: int) -> list[int]:
    return list(struct.unpack_from(f"<{n}i", _raw(), addr))


def cycle(lst: list[int], n: int) -> list[int]:
    """0x8d5f50."""
    return [lst[i % len(lst)] for i in range(n)] if lst else []


def contours(mode: int, sub: int, A: list, B: list, g: MT) -> tuple[list[int], list[int]]:
    base = ints_at(*CONTOURS.get(mode, CONTOUR_DEFAULT))
    if len(base) > 4 and f32(ucanon_f(g) + f32(0.0)) < f32(0.25):
        k = uniform_int(g, 0, 2)
        base = base[k:] + base[:k]
    ca = cycle(base, len(A))
    nb, na = len(B), len(ca)
    at = lambda i: ca[((i % na) + na) % na] if na else 0
    if sub in CONTOUR_B_STATIC or sub >= 9:
        cb = cycle(ints_at(*CONTOUR_B_STATIC.get(sub, CONTOUR_B_DEFAULT)), nb)
    elif sub == 0:
        cb = [at(i) + (i % 3 == 0) for i in range(nb)]
    elif sub == 2:
        cb = [at(i) + (-1 if i > nb >> 1 else 1) for i in range(nb)]
    elif sub == 4:
        cb = [at(i) + 7 for i in range(nb)]
    elif sub == 5:
        cb = [max(0, 4 - at(na - 1 - i)) for i in range(nb)]
    else:   # 7
        cb = [max(0, 4 - at(i)) for i in range(nb)]
    if cb:
        cb[-1] = 0
    return ca, cb


# ------------------------------------------------------------ stage 4: render
TAG_LEAD, TAG_RATCHET, TAG_SLIDE = "Lead", "Ratchet", "Slide"


def roundf(x: np.float32) -> int:
    return int(np.copysign(np.floor(abs(float(x)) + 0.5), float(x)))


def clamp01(x: np.float32) -> np.float32:
    return f32(0.0) if x < f32(0.0) else min(x, f32(1.0))


def render(style: bytes, cells: list, contour: list, pos: int, mode: int, sub: int, steps: tuple,
           scale: list[int], rel: list[int], anchor: int, flag: int, g: MT) -> list[list]:
    """0x8d4170 -> events [start beat, dur beat, note, vel, step, sub-index, accent, tag]."""
    N, half, step_b, total = steps
    d, _a, b, _c = (f32(x) for x in struct.unpack_from("<4f", style, 0x28))
    root, = struct.unpack_from("<i", style, 0x08)
    vel_mul, len_mul = (f32(x) for x in struct.unpack_from("<2f", style, 0x48))
    vel_base, vel_rand = struct.unpack_from("<ii", style, 0x58)
    b6b, b6c, b6e = style[0x6B], style[0x6C], style[0x6E]
    out = []
    for i, (s, length, vbits) in enumerate(cells):
        t = s + pos
        rem = N - t
        if rem == 0 or t > N:
            continue
        L = max(1, min(length, rem))
        deg = contour[i % len(contour)] if contour else 0
        octv = 1 if flag and (mode == 8 or sub in (9, 4)) else 0
        if d > f32(0.75):
            u = ucanon_f(g)
            octv += int(f32(u + f32(0.0)) < clamp01(f32(b * f32(0.3))))
        if not scale:
            note = anchor if anchor is not None else root
        else:
            n = len(rel)
            while deg < 0:
                deg += n
                octv -= 1
            while deg >= n:
                deg -= n
                octv += 1
            target = root + rel[deg] + octv * 12
            note, best = scale[0], 0x7FFFFFFF
            for x in scale:
                dd = abs(x - target)
                if dd < best or (dd == best and x < note):
                    note, best = x, dd
        count, ratchet = 1, False
        if b6e and L >= 2 and d > f32(0.68):
            u = f32(ucanon_f(g) + f32(0.0))
            thr = clamp01(f32(f32(d * f32(0.25)) * b + f32(0.1)))
            if b6b and flag and u < thr:
                if t < half * 2 - 4:
                    count, ratchet = 2, True
            elif u < thr:
                count, ratchet = 2, True
        start = float(t) * step_b
        unit = (float(L) * step_b) / float(count)
        gate = max(float(len_mul) * unit, 0.001)
        v = np.frombuffer(struct.pack("<I", vbits), dtype="<f4")[0]
        for j in range(count):
            accent = int(v >= f32(0.86))
            vf = roundf(f32(f32(v * vel_mul) * f32(16.0)))
            r = 0 if vel_rand == 0 else (uniform_int(g, -vel_rand, vel_rand) if vel_rand > 0 else -vel_rand)
            vel = vf + r + vel_base
            vel = 127 if vel > 126 else 1 if vel < 2 else vel
            tag = TAG_RATCHET if ratchet else TAG_LEAD
            if b6b and not ratchet and flag and d > f32(0.7):
                if f32(ucanon_f(g) + f32(0.0)) < clamp01(f32(b * f32(0.12) + f32(0.05))):
                    tag = TAG_SLIDE
            if b6c and d > f32(0.82):
                if f32(ucanon_f(g) + f32(0.0)) < clamp01(f32(b * f32(0.04))):
                    ucanon_f(g)
            st = float(j) * unit + start
            dur = min(gate, total - st)
            if dur > 0.0 and st >= 0.0 and st < total:
                out.append([st, dur, note, vel, t, j, accent, tag])
    return out


def parse_render_events(h: str, tags: dict) -> list[list]:
    b = bytes.fromhex(h)
    res = []
    for o in range(0, len(b), 0x30):
        st, dur = struct.unpack_from("<dd", b, o)
        note, vel, t, j = struct.unpack_from("<4i", b, o + 0x10)
        tagp, = struct.unpack_from("<Q", b, o + 0x28)
        res.append([st, dur, note, vel, t, j, b[o + 0x20], tags.get(tagp & 0xFFF, hex(tagp))])
    return res


def to_notes(events: list[list]) -> list[list]:
    """0x8c6400..: stable sort by start, merge (cut overlaps, same start -> louder wins),
    beats -> ticks (x * 100 * 4, round half even), clamp to the 3200-tick grid."""
    out: list[list] = []
    for e in sorted(events, key=lambda e: e[0]):
        if out and abs(out[-1][0] - e[0]) < 1e-9:
            if out[-1][3] < e[3]:
                out[-1] = list(e)
            continue
        if out and e[0] < out[-1][1] + out[-1][0]:
            out[-1][1] = max(e[0] - out[-1][0], 0.001)
        out.append(list(e))
    notes = []
    for st, dur, note, vel, t, j, acc, tag in out:
        if not dur > 0.0:
            continue
        tick = int(np.rint(st * 100.0 * 4.0)) & 0xFFFFFFFF
        if tick >= 0xC80:
            continue
        ln = int(np.rint(dur * 100.0 * 4.0))
        ln = min(max(ln, 1) if ln >= 2 else 1, 0xC80 - tick)
        pitch = max(0, min(127, note))
        v = 127 if vel > 126 else 1 if vel < 2 else vel
        notes.append([tick, ln, pitch, vel, acc, 1, j, t, tag])
    return notes


TAIL_CELLS = (0xA5DBB0, 0x18)     # 0x8c64a6: tail rhythm after the last full section
SCALE_PCS = {4: [0, 2, 3, 5, 7, 8, 10]}   # 0x8cd400 set for style +0x0c (only Minor observed)


def generate(style: bytes, g: MT, scale: list[int], rel: list[int] | None = None) -> tuple[list, list]:
    """0x8c2fb0 end to end: (events, committed notes)."""
    root, scale_id, lo, hi = struct.unpack_from("<iiii", style, 0x08)
    total, step_b = struct.unpack_from("<dd", style, 0x18)
    total = total if total > 0 else 8.0
    step_b = step_b if step_b > 0 else 0.25
    N = max(int(np.rint(total / step_b)), 1)
    if abs(total - 8.0) < 1e-9 and abs(step_b - 0.25) < 1e-9:
        N = 32
    half = max(1, N >> 1)
    rel = rel if rel is not None else SCALE_PCS[scale_id & 0xFFFF]
    mode, sub = select_mode(style, g)
    events: list[list] = []
    pos = sec = 0
    nsec = N // (2 * half)
    while True:
        _cands, _idx, A, B = rhythms(style, mode, sub, half, g)
        ca, cb = contours(mode, sub, A, B, g)
        if sec != 0:
            b = f32(struct.unpack_from("<f", style, 0x30)[0])
            if f32(ucanon_f(g) + f32(0.0)) < clamp01(b):
                ca = [x + 1 for x in ca]
                cb = [x + 1 for x in cb]
        steps = (N, half, step_b, total)
        events += render(style, A, ca, pos, mode, sub, steps, scale, rel, None, 0, g)
        events += render(style, B, cb, pos + half, mode, sub, steps, scale, rel, None, 1, g)
        pos += 2 * half
        sec += 1
        if sec >= nsec or N <= pos:
            break
    if pos < N:
        cells = clip(cells_from(_raw()[TAIL_CELLS[0]:TAIL_CELLS[0] + TAIL_CELLS[1]]), N - pos)
        events += render(style, cells, cycle([4, 0], len(cells)), pos, mode, sub,
                         (N, half, step_b, total), scale, rel, None, 1, g)
    return events, to_notes(events)


RENDER_TAGS = {0xACC: TAG_LEAD, 0x752: TAG_RATCHET, 0x75A: TAG_SLIDE}


def check(path: str) -> int:
    fails, n, seen = [], 0, {}
    n_stage = n_render = n_events = n_notes = 0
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
            elif r.get("renders"):
                rd_ = r["renders"]
                ca, cb = contours(got[0], got[1], A, B, g)
                ints = lambda h: list(struct.unpack(f"<{len(h) // 8}i", bytes.fromhex(h)))
                if ints(rd_[0]["contour"]) != ca or (len(rd_) > 1 and ints(rd_[1]["contour"]) != cb):
                    fails.append(f"#{i}: contours {ints(rd_[0]['contour'])} / "
                                 f"{ints(rd_[1]['contour']) if len(rd_) > 1 else None} model {ca} / {cb}")
                    continue
                if rd_[0]["mt_index_in"] != g.i:
                    fails.append(f"#{i}: MT index before render {rd_[0]['mt_index_in']} model {g.i}")
                    continue
                n_render += 1
                for k, x in enumerate(rd_):
                    ctx = bytes.fromhex(x["ctx"])
                    steps_i = ints(x["steps"])
                    steps = (steps_i[0], steps_i[1], 0.25, 8.0)
                    want = render(bytes.fromhex(r["style"]), cells_from(bytes.fromhex(x["cells"])),
                                  ints(x["contour"]), x["pos"], x["mode"], x["sub"], steps,
                                  ints(x["ctx_scale"]), ints(x["ctx_vec2"]),
                                  struct.unpack_from("<i", ctx, 0x34)[0], x["flag"], g)
                    gotev = parse_render_events(x["events"], RENDER_TAGS)
                    if gotev != want:
                        kk = next((q for q, (a2, b2) in enumerate(zip(gotev, want)) if a2 != b2),
                                  min(len(gotev), len(want)))
                        fails.append(f"#{i}: render {k} differs at {kk}: got {gotev[kk:kk + 2]} "
                                     f"model {want[kk:kk + 2]} (n {len(gotev)}/{len(want)})")
                        break
                    if x["mt_index_out"] != g.i:
                        fails.append(f"#{i}: render {k} MT index {x['mt_index_out']} model {g.i}")
                        break
                    n_events += len(gotev)
                    all_ev = all_ev + gotev if k else gotev
                else:
                    gn = [n[:3] + [n[3], n[4], n[5], n[6], n[7], n[8]] for n in r["notes"]]
                    if gn != to_notes(all_ev):
                        mn = to_notes(all_ev)
                        kk = next((q for q, (a2, b2) in enumerate(zip(gn, mn)) if a2 != b2), min(len(gn), len(mn)))
                        fails.append(f"#{i}: notes differ at {kk}: got {gn[kk:kk + 2]} model {mn[kk:kk + 2]} "
                                     f"(n {len(gn)}/{len(mn)})")
                    else:
                        n_notes += len(gn)
    full_ok = full_n = 0
    for i, line in enumerate(open(path)):
        r = json.loads(line)
        if r.get("bp") != "lead_arps" or "notes" not in r:
            continue
        full_n += 1
        m = bytes.fromhex(r["mt"])
        g = MT(list(struct.unpack_from("<624Q", m, 0)), struct.unpack_from("<Q", m, 0x1380)[0])
        scale = list(struct.unpack(f"<{len(r['scale']) // 8}i", bytes.fromhex(r["scale"])))
        _ev, notes = generate(bytes.fromhex(r["style"]), g, scale)
        gn = [x[:9] for x in r["notes"]]
        if gn == notes and g.i == r["mt_index_end"]:
            full_ok += 1
        else:
            kk = next((q for q, (a2, b2) in enumerate(zip(gn, notes)) if a2 != b2), min(len(gn), len(notes)))
            fails.append(f"#{i}: end-to-end notes differ at {kk}: got {gn[kk:kk + 2]} model {notes[kk:kk + 2]} "
                         f"(n {len(gn)}/{len(notes)}), MT end {r['mt_index_end']} model {g.i}")
    print(f"end_to_end={full_ok}/{full_n}")
    print(f"lead_arps_calls={n} rhythm_stage_checked={n_stage} modes={dict(sorted(seen.items()))} "
          f"renders_checked={n_render} render_events={n_events} notes={n_notes} failures={len(fails)}")
    for f in fails[:20]:
        print("  FAIL", f)
    return 1 if fails or not n else 0


if __name__ == "__main__":
    sys.exit(check(sys.argv[1]))
