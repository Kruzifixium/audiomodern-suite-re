#!/usr/bin/env python3
"""Clean-room model of Riffer 4.1.0's "Rubycon Loop" engine (core 0x9e2880,
wrapper 0x9e4220), plus a checker for probe_neon_engine.gdb.py captures.

It shares the Neon Drive design (riffer_neon_drive_model.py): the same
hash32(seed ^ salt) decisions, candidate-note set and nearest-candidate snap.
The musical data are 10 pattern records at 0x2031938 (stride 0x80):

  +0x00 id   +0x08 family   +0x18 tempo   +0x20/+0x24 cycle lengths
  +0x28 staccato flag (gate mode 2)       +0x30 (slot, duration) pairs
  +0x48 base velocity  +0x50 velocity offsets (indexed by step)
  +0x68 gate A  +0x70 cycle threshold  +0x78 gate B (cycles >= threshold)

The pair list is a loop of slots (scale degrees 0..13, -1 = rest) with
durations in 1/16 steps, repeated until the bars are full. Variation can swap
up to two used slots to their octave partner (slot +-7, salts 'VOID'..'VOIP').
"""
from __future__ import annotations

import json
import struct
import sys

from riffer_neon_drive_model import STEP, BAR, TWO_M32, MINOR, cmod, hash32, lround

SLOT_SALT = 0x564F4943       # 'VOIC' + slot ('VOID' for slot 1 ... 'VOIP' for slot 13)
STACCATO_GATE = 0.25         # 0xa333e8
FLAG_GATE = 0.625            # 0xa6f830 (staccato-flag pattern with gate mode forced to 1)


class Pattern:
    def __init__(self, rec: dict):
        raw = bytes.fromhex(rec["raw"])
        self.id = struct.unpack_from("<i", raw, 0)[0]
        self.family = struct.unpack_from("<i", raw, 8)[0]
        self.tempo = struct.unpack_from("<i", raw, 0x18)[0]
        self.cycle_a, self.cycle_b = struct.unpack_from("<ii", raw, 0x20)
        self.staccato = raw[0x28]
        p = bytes.fromhex(rec["pairs"])
        self.pairs = [struct.unpack_from("<ii", p, o) for o in range(0, len(p), 8)]
        self.velocity = struct.unpack_from("<i", raw, 0x48)[0]
        v = bytes.fromhex(rec["vel_offsets"])
        self.vel_offsets = list(struct.unpack(f"<{len(v) // 4}i", v))
        self.gate_a = struct.unpack_from("<d", raw, 0x68)[0]
        self.threshold = struct.unpack_from("<i", raw, 0x70)[0]
        self.gate_b = struct.unpack_from("<d", raw, 0x78)[0]


def nearest(cand: list[int], target: int) -> int:
    best, best_pc, best_abs = cand[0], 13, 10000
    for n in cand:
        r = cmod(n - target, 12)
        dpc, dab = min(r, 12 - r), abs(n - target)
        if dpc < best_pc or (dpc == best_pc and dab < best_abs):
            best, best_pc, best_abs = n, dpc, dab
    return best


def slot_map(pat: Pattern, seed: int, v: float) -> list[int]:
    used = {s for s, _ in pat.pairs if s >= 0}
    m = list(range(15))
    swaps = 0
    for k in range(1, 14):
        if k == 7 or k not in used or swaps == 2:
            continue
        if hash32(seed ^ (SLOT_SALT + k)) * TWO_M32 < v * 0.5:
            m[k] = k + 7 if k < 7 else k - 7
            swaps += 1
    return m


def core(p: dict, patterns: list[Pattern]) -> dict:
    """0x9e2880."""
    seed, root = p["seed"], p["root"]
    pcs = sorted(set(p["pcs"]))
    if pcs[0] != 0:
        return {"status": 4}
    cand = [n for n in range(p["lo"], p["hi"] + 1) if cmod(n - root, 12) in pcs]
    if not cand:
        return {"status": 5}
    if not any(cmod(n - root, 12) == 0 for n in cand):
        return {"status": 6}
    if p["pattern"]:
        hit = [r for r in patterns if r.id == p["pattern"]]
        if not hit:
            return {"status": 2}
        pat = hit[-1]
        if p["family"] and p["family"] != pat.family:
            return {"status": 3}
    else:
        pool = [r for r in patterns if not p["family"] or r.family == p["family"]]
        pat = pool[int(len(pool) * hash32(seed ^ 0x4D4F5446) * TWO_M32)]   # 'MOTF'
    if p["gate_mode"] == 0:
        fixed, gm = bool(pat.staccato), pat.staccato + 1
    else:
        fixed, gm = p["gate_mode"] == 2, p["gate_mode"]
    bars16 = p["bars"] * 16
    end = p["bars"] * BAR
    smap = slot_map(pat, seed, p["variation"])
    events, u, cycle, reached = [], 0, 0, 0
    while True:
        if fixed:
            gate = STACCATO_GATE
        else:
            alt = 0 < pat.threshold <= cycle
            reached |= alt
            gate = FLAG_GATE if pat.staccato else (pat.gate_b if alt else pat.gate_a)
        for idx, (slot, dur) in enumerate(pat.pairs):
            if u >= bars16:
                break
            if slot >= 0:
                base = float(STEP) if fixed else float(dur * STEP)
                length = min(lround(base * gate), end - u * STEP - 1)
                vo = pat.vel_offsets[u % len(pat.vel_offsets)]
                deg = smap[slot]
                d7 = deg % 7
                if len(pcs) == 7:
                    pc = pcs[d7]
                else:
                    pc = pcs[0]
                    for c in pcs[1:]:
                        if abs(c - MINOR[d7]) < abs(pc - MINOR[d7]):
                            pc = c
                note = nearest(cand, root + pc + deg // 7 * 12)
                vel = pat.velocity + vo + p["vel_offset"]
                vel = 1 if vel < 2 else 127 if vel > 126 else vel
                events.append([u * STEP, length, note, vel, p["channel"], int(vo > 0), idx, cycle])
            u += dur
        cycle += 1
        if u >= bars16:
            break
    return {"status": 0, "family": pat.family, "gate_mode": gm, "pattern": pat.id, "tempo": pat.tempo,
            "end": end, "anchor": nearest(cand, root), "cycle_a": pat.cycle_a, "cycle_b": pat.cycle_b,
            "fits_a": int(bars16 % pat.cycle_a == 0), "fits_b": int(bars16 % pat.cycle_b == 0),
            "reached": int(reached), "events": events}


def to_ticks(events: list[list[int]]) -> list[list[int]]:
    """0x9e4639..0x9e48b4: integer 960 PPQ -> Riffer ticks, no legato pass."""
    out = []
    for start, length, note, vel, _ch, acc, _idx, _cyc in events:
        n = int((length * 5 + 6) / 12)
        n = 1 if n < 2 else n
        t = int(start * 5 / 12)
        out.append([t, min(0xC7F - t, n), note, vel, acc, int(start / 240)])
    return out


def check(path: str) -> int:
    from riffer_neon_drive_model import parse_params, engine_params, _events
    patterns: list[Pattern] = []
    fails: list[str] = []
    n = 0
    seen = {"pattern": set(), "gate_mode": set(), "var": set(), "swapped": 0}
    for i, line in enumerate(open(path)):
        r = json.loads(line)
        if r.get("bp") == "ruby_patterns":
            patterns = [Pattern(x) for x in r["records"]]
            continue
        if r.get("bp") != "rubycon" or not patterns:
            continue
        n += 1
        tag = f"#{i} [{r['label']}]"
        p = parse_params(r["params"], r["pcs"])
        want_p = engine_params(r["wrapper"][:0x38 * 2], r["wrapper_pcs"], bars=p["bars"])
        if {k: v for k, v in want_p.items() if k not in ("family", "pattern", "gate_mode")} != \
                {k: v for k, v in p.items() if k not in ("family", "pattern", "gate_mode")}:
            fails.append(f"{tag}: wrapper params {want_p} != {p}")
        h = bytes.fromhex(r["header"])
        got_hdr = struct.unpack_from("<9i", h, 0) + tuple(h[0x24:0x27])
        m = core(p, patterns)
        if m["status"] != got_hdr[0]:
            fails.append(f"{tag}: status {got_hdr[0]} model {m['status']}")
            continue
        if m["status"]:
            continue
        want_hdr = (0, m["family"], m["gate_mode"], m["pattern"], m["tempo"], m["end"], m["anchor"],
                    m["cycle_a"], m["cycle_b"], m["fits_a"], m["fits_b"], m["reached"])
        if tuple(got_hdr) != want_hdr:
            fails.append(f"{tag}: header {got_hdr} model {want_hdr}")
        b = bytes.fromhex(r["events"])
        got = [list(struct.unpack_from("<5i", b, o)) + [b[o + 0x14]] + list(struct.unpack_from("<ii", b, o + 0x18))
               for o in range(0, len(b), 32)]
        if got != m["events"]:
            k = next((k for k, (a, c) in enumerate(zip(got, m["events"])) if a != c),
                     min(len(got), len(m["events"])))
            fails.append(f"{tag}: pattern {m['pattern']} events differ at {k}: got {got[k:k + 2]} "
                         f"model {m['events'][k:k + 2]} (n {len(got)}/{len(m['events'])})")
        if _events(r["ticks"], tick=True) != to_ticks(got):
            fails.append(f"{tag}: tick conversion differs")
        seen["pattern"].add(m["pattern"])
        seen["gate_mode"].add(m["gate_mode"])
        seen["var"].add(round(p["variation"], 3))
        seen["swapped"] += slot_map(patterns[[x.id for x in patterns].index(m["pattern"])], p["seed"],
                                    p["variation"]) != list(range(15))
    print(f"rubycon_runs={n} patterns={sorted(seen['pattern'])} gate_modes={sorted(seen['gate_mode'])} "
          f"variation={sorted(seen['var'])} runs_with_slot_swaps={seen['swapped']} failures={len(fails)}")
    for f in fails[:30]:
        print("  FAIL", f)
    return 1 if fails or not n else 0


if __name__ == "__main__":
    sys.exit(check(sys.argv[1]))
