#!/usr/bin/env python3
"""Clean-room model of Riffer 4.1.0's "Neon Drive" engine (core 0x9e0720,
wrapper 0x9e1d10), plus a checker for probe_neon_engine.gdb.py captures.

The engine is stateless apart from one xorshift32 used for velocity humanize:
every random decision is a 32-bit integer hash of `seed ^ salt` (the salts are
ASCII tags such as 'STYL', 'MOTF', 'GATE', 'PHAS'), scaled to [0, 1) by 2^-32.

Musical data lives in 14 pattern records at 0x2030808 (stride 0x138); their
vectors are filled in by the loader, so the checker reads them from the
capture's `patterns` record.

Pipeline (engine time is 960 PPQ, one 1/16 step = 240):
 1. Candidate notes: every MIDI note in [lo, hi] whose pitch class relative
    to the root is in the (sorted, unique) pitch-class set.
 2. Pattern: family from 'STYL' (unless given), then one record of that
    family from 'MOTF'; gate mode 2 with probability 0.2 ('GATE').
 3. Scale degrees (7 per octave) of the pattern are varied by the variation
    amount v: +-1 step with probability v/2 ('VOIC'/'G^XR'), +-octave with
    probability 0.3 v ('tmka'/'e|zp'); degrees that are octave multiples stay.
 4. A phase offset into the degree order ('PHAS'/'PHAT') unless the pattern
    contains degree 0.
 5. For each active step of each bar: degree (per-step override or ordered
    degree), mapped through the pitch-class set (or the nearest pitch class
    to natural minor when the set does not have 7 entries), snapped to the
    nearest candidate note; length = gate * steps * 240; velocity = base +
    offset (+ humanize); accent flag = offset > 0.
 6. Legato clamp to the next onset; the wrapper converts to Riffer ticks
    (x / 960 * 400), clamps to the 32-step grid and clamps legato again.
"""
from __future__ import annotations

import json
import struct
import sys

TWO_M32 = 2.3283064365386963e-10      # 0xa24de8
MINOR = (0, 2, 3, 5, 7, 8, 10)         # 0xa6f528
STEP = 240                             # 0xa6c420 (960 PPQ / 4)
BAR = 0xF00
SALT = {"STYL": 0x5354594C, "MOTF": 0x4D4F5446, "GATE": 0x47415445, "VOIC": 0x564F4943,
        "VDIR": 0x475E5852, "OCTV": 0x746D6B61, "ODIR": 0x657C7A70, "PHAS": 0x50484153,
        "PHAT": 0x50484154}
GOLDEN = 0x9E3779B9
GATE_FIXED = 0.25                      # 0xa333e8, gate mode 2
P_GATE2 = 0.2                          # 0xa41b20
P_OCTAVE = 0.3                         # 0xa633e0
M32 = 0xFFFFFFFF


def hash32(x: int) -> int:
    x &= M32
    x = ((x >> 16) ^ x) * 0x7FEB352D & M32
    x = ((x >> 15) ^ x) * 0x846CA68B & M32
    return (x >> 16) ^ x


def unit(seed: int, salt: str) -> float:
    return hash32(seed ^ SALT[salt]) * TWO_M32


def cmod(a: int, m: int) -> int:
    """C remainder normalised to [0, m)."""
    r = abs(a) % m * (1 if a >= 0 else -1)
    return r + m if r < 0 else r


def lround(x: float) -> int:
    return int(x + 0.5) if x >= 0 else -int(-x + 0.5)


class Pattern:
    def __init__(self, rec: dict):
        raw = bytes.fromhex(rec["raw"])
        ints = lambda h: list(struct.unpack(f"<{len(h) // 8}i", bytes.fromhex(h)))
        self.id, self.family = struct.unpack_from("<ii", raw, 0)
        self.tempo = struct.unpack_from("<i", raw, 0x10)[0]
        self.degrees, self.order = ints(rec["degrees"]), ints(rec["order"])
        self.steps, self.lengths = ints(rec["steps"]), ints(rec["lengths"])
        self.gates = list(struct.unpack(f"<{len(rec['gates']) // 16}d", bytes.fromhex(rec["gates"])))
        self.velocity = struct.unpack_from("<i", raw, 0x90)[0]
        self.vel_offsets = ints(rec["vel_offsets"])
        self.humanize = struct.unpack_from("<i", raw, 0xB0)[0]
        self.override = list(struct.unpack_from("<32i", raw, 0xB4))


def parse_params(hexstr: str, pcs_hex: str) -> dict:
    b = bytes.fromhex(hexstr)
    p = {"seed": struct.unpack_from("<I", b, 0)[0], "root": struct.unpack_from("<i", b, 4)[0]}
    p["lo"], p["hi"], p["bars"], p["channel"], p["family"], p["pattern"], p["gate_mode"] = \
        struct.unpack_from("<7i", b, 0x20)
    p["variation"] = struct.unpack_from("<d", b, 0x40)[0]
    p["vel_offset"] = struct.unpack_from("<i", b, 0x48)[0]
    p["pcs"] = list(struct.unpack(f"<{len(pcs_hex) // 8}i", bytes.fromhex(pcs_hex)))
    return p


def select_pattern(p: dict, patterns: list[Pattern]):
    seed = p["seed"]
    if p["pattern"]:
        hit = [r for r in patterns if r.id == p["pattern"]]
        return hit[-1] if hit else None
    fam = p["family"]
    if fam == 0:
        u = unit(seed, "STYL") * 6.0
        fam = 1 if u < 1.0 else 2 if u < 2.0 else 3 if u < 4.0 else 4 if u < 5.0 else 5
    cands = [r for r in patterns if r.family == fam]
    return cands[int(len(cands) * hash32(seed ^ SALT["MOTF"]) * TWO_M32)]


def vary_degrees(degrees: list[int], seed: int, v: float) -> list[int]:
    out = list(degrees)
    for i, d in enumerate(out):
        if cmod(d, 7) == 0:
            continue
        x = seed ^ (i * GOLDEN & M32)
        if hash32(x ^ SALT["VOIC"]) * TWO_M32 < 0.5 * v:
            d += 1 if 0.5 <= hash32(x ^ SALT["VDIR"]) * TWO_M32 else -1
            out[i] = d
        if hash32(x ^ SALT["OCTV"]) * TWO_M32 < v * P_OCTAVE:
            step = 7
            if d > 6 and hash32(x ^ SALT["ODIR"]) * TWO_M32 < 0.5:
                step = -7
            out[i] = d + step
    return out


def core(p: dict, patterns: list[Pattern]) -> dict:
    """0x9e0720: returns {status, family, gate_mode, pattern, tempo, end, events}."""
    seed, root = p["seed"], p["root"]
    pcs = sorted(set(p["pcs"]))
    cand = [n for n in range(p["lo"], p["hi"] + 1) if cmod(n - root, 12) in pcs]
    if not cand:
        return {"status": 4}
    pat = select_pattern(p, patterns)
    if pat is None:
        return {"status": 2}
    gm = p["gate_mode"] or (2 if unit(seed, "GATE") < P_GATE2 else 1)
    degs = vary_degrees(pat.degrees, seed, p["variation"])
    phase = 0
    if 0 not in pat.degrees and not p["variation"] <= unit(seed, "PHAS"):
        phase = int(len(pat.order) * unit(seed, "PHAT"))
    xs = seed
    events = []
    count = 0
    for u in range(p["bars"] * 16):
        if (u & 15) not in pat.steps:
            continue
        j = pat.steps.index(u & 15)
        deg = pat.override[u & 31]
        if deg < 0:
            deg = degs[pat.order[(phase + count) % len(pat.order)]]
        gate = GATE_FIXED if gm == 2 else pat.gates[count % len(pat.gates)]
        vo = pat.vel_offsets[count % len(pat.vel_offsets)]
        hum = 0
        if pat.humanize:
            xs ^= (xs << 13) & M32
            xs ^= xs >> 17
            xs ^= (xs << 5) & M32
            hum = int((2 * pat.humanize + 1) * xs * TWO_M32) - pat.humanize
        length = lround(gate * pat.lengths[j] * float(STEP))
        length = 1 if length < 2 else length
        d7 = cmod(deg, 7)
        octave = (deg - d7) // 7
        if len(pcs) == 7:
            pc = pcs[d7]
        else:
            pc = pcs[0]
            for c in pcs[1:]:
                if abs(c - MINOR[d7]) < abs(pc - MINOR[d7]):
                    pc = c
        target = root + pc + octave * 12
        best, best_pc, best_abs = cand[0], 13, 10000
        for n in cand:
            r = cmod(n - target, 12)
            dpc, dab = min(r, 12 - r), abs(n - target)
            if dpc < best_pc or (dpc == best_pc and dab < best_abs):
                best, best_pc, best_abs = n, dpc, dab
        vel = hum + vo + pat.velocity + p["vel_offset"]
        vel = 1 if vel < 2 else 127 if vel > 126 else vel
        events.append([u * STEP, length, best, vel, p["channel"], int(vo > 0)])
        count += 1
    end = p["bars"] * BAR
    for i, e in enumerate(events):
        nxt = events[i + 1][0] if i + 1 < len(events) else end
        e[1] = min(e[1], nxt - e[0])
    return {"status": 0, "family": pat.family, "gate_mode": gm, "pattern": pat.id,
            "tempo": pat.tempo, "end": end, "events": events}


def to_ticks(events: list[list[int]]) -> list[list[int]]:
    """0x9e1d10: engine events -> Riffer tick events (start, len, pitch, vel, accent, step)."""
    out = []
    for start, length, pitch, vel, _ch, acc in events:
        t = lround(start / 960.0 * 400.0)
        n = lround(length / 960.0 * 400.0)
        n = min(0xC80 - t, 1 if n < 2 else n)
        out.append([t, n, pitch, vel, acc, int(t / 100)])
    for i in range(len(out) - 1):
        out[i][1] = min(out[i][1], out[i + 1][0] - out[i][0])
    return out


def engine_params(req_hex: str, pcs_hex: str, bars: int = 2) -> dict:
    """0x9e1d10: Riffer request {seed, key, pitch classes, lo, hi, +0x28, +0x30}
    -> engine parameters. The root is the lowest key note at or above lo."""
    b = bytes.fromhex(req_hex)
    seed, key = struct.unpack_from("<Ii", b, 0)
    lo, hi, ch = struct.unpack_from("<3i", b, 0x20)
    var = struct.unpack_from("<d", b, 0x30)[0]
    pcs = struct.unpack(f"<{len(pcs_hex) // 8}i", bytes.fromhex(pcs_hex))
    root = cmod(key - lo % 12, 12) + lo
    root = root - 12 if root > 127 else root
    return {"seed": seed, "root": root, "lo": lo, "hi": hi, "bars": bars, "channel": ch,
            "family": 0, "pattern": 0, "gate_mode": 0, "variation": var, "vel_offset": 0,
            "pcs": [(pc - key + 12) % 12 for pc in pcs]}


def _events(hexstr: str, tick: bool) -> list[list[int]]:
    b = bytes.fromhex(hexstr)
    res = []
    for o in range(0, len(b), 24):
        a = list(struct.unpack_from("<5i", b, o))
        if tick:   # start, len, pitch, vel, accent byte @+0x10, step @+0x14
            res.append(a[:4] + [b[o + 0x10], struct.unpack_from("<i", b, o + 0x14)[0]])
        else:      # start, len, pitch, vel, channel, accent byte @+0x14
            res.append(a + [b[o + 0x14]])
    return res


def check(path: str) -> int:
    patterns: list[Pattern] = []
    fails: list[str] = []
    n = 0
    seen = {"pattern": set(), "gate_mode": set(), "var": set()}
    for i, line in enumerate(open(path)):
        r = json.loads(line)
        if r.get("bp") == "patterns":
            patterns = [Pattern(x) for x in r["records"]]
            continue
        if r.get("bp") != "neon":
            continue
        n += 1
        tag = f"#{i} [{r['label']}]"
        p = parse_params(r["params"], r["pcs"])
        if "wrapper" in r and engine_params(r["wrapper"], r["wrapper_pcs"]) != p:
            fails.append(f"{tag}: wrapper params {engine_params(r['wrapper'], r['wrapper_pcs'])} != {p}")
        got_hdr = struct.unpack("<6i", bytes.fromhex(r["header"])[:0x18])
        m = core(p, patterns)
        if m["status"] != got_hdr[0]:
            fails.append(f"{tag}: status {got_hdr[0]} model {m['status']}")
            continue
        if m["status"]:
            continue
        want_hdr = (0, m["family"], m["gate_mode"], m["pattern"], m["tempo"], m["end"])
        if tuple(got_hdr) != want_hdr:
            fails.append(f"{tag}: header {got_hdr} model {want_hdr}")
        got = _events(r["events"], tick=False)
        if got != m["events"]:
            k = next((k for k, (a, b) in enumerate(zip(got, m["events"])) if a != b), min(len(got), len(m["events"])))
            fails.append(f"{tag}: pattern {m['pattern']} events differ at {k}: "
                         f"got {got[k:k + 2]} model {m['events'][k:k + 2]} (n {len(got)}/{len(m['events'])})")
        ticks = _events(r["ticks"], tick=True)
        if ticks != to_ticks(got):
            fails.append(f"{tag}: tick conversion differs")
        seen["pattern"].add(m["pattern"])
        seen["gate_mode"].add(m["gate_mode"])
        seen["var"].add(round(p["variation"], 3))
    print(f"neon_runs={n} patterns={sorted(seen['pattern'])} gate_modes={sorted(seen['gate_mode'])} "
          f"variation={sorted(seen['var'])} failures={len(fails)}")
    for f in fails[:30]:
        print("  FAIL", f)
    return 1 if fails or not n else 0


if __name__ == "__main__":
    sys.exit(check(sys.argv[1]))
