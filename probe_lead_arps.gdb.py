"""GDB probe: Lead Arps generator 0x8c2fb0(track, style, mt, scale notes).

Same harness as probe_ui_config.gdb.py. Per call it records
  entry : style object (0x78 bytes), the full std::mt19937 state (624 words
          + index at +0x1380) and the scale-note vector (RCX)
  mode  : at the first pass of the phrase loop (0x8c3fa7) the arp mode
          ([rsp+0x1a0], jump table 0xa5d500) and sub-variant ([rsp+0x150])
          plus the MT index, i.e. everything 0x8d61a0 and the per-mode roll
          consumed
  stages: every pass of the rhythm stage -- the candidate cell lists
          ([rsp+0xf0], vector of 12-byte {start, len, value} vectors) and
          the picked index (0x8c43ed), rhythm A after the clip (0x8c4aeb,
          [rsp+0x2a8]) and rhythm B after the sub-variant switch (0x8c4d00,
          [rsp+0xf0]), each with the MT index
  renders: every call of the renderer 0x8d4170(events, cells, contour, pos,
          mode, sub, &steps, &pitch_ctx, style, flag, mt): the cells, the
          contour, the scalar args, the pitch context block (scale-note
          vector, 0x8cd400 vector, root/anchor) and, on return (0x8c61d7 /
          0x8c622d / 0x8c6578), the appended 0x30-byte events and MT index
  notes : after the call returns to 0x8a8410 (0x8a96da) the committed note
          list (packed notes proc+0x218 + attribute records 0x2029a58[proc+8])
          and the final MT index
"""
import gdb, json, os, struct

BINARY = "/home/kruzi/.local/opt/audiomodern/riffer4/Riffer 4"
OUT = os.environ.get("RIFFER_PROBE_OUT", "lead_arps.jsonl")
LABEL = os.environ.get("RIFFER_PROBE_LABEL", "")

gdb.execute("set pagination off")
gdb.execute("set confirm off")
gdb.execute("set disable-randomization on")
gdb.execute("starti")
base = None
for line in gdb.execute("info proc mappings", to_string=True).splitlines():
    cols = line.split()
    if BINARY in line and len(cols) >= 5 and cols[3] in ("0x0", "0000000000000000"):
        base = int(cols[0], 16)
        break
assert base is not None
inf = gdb.selected_inferior()
out = open(OUT, "w")
st = {"cur": None, "tags": {}}


def rd(addr, n):
    return bytes(inf.read_memory(addr, n)) if n > 0 else b""


def reg(r):
    return int(gdb.parse_and_eval("$" + r)) & 0xFFFFFFFFFFFFFFFF


def q(addr):
    return struct.unpack("<Q", rd(addr, 8))[0]


def label():
    return open(LABEL).read().strip() if LABEL and os.path.exists(LABEL) else ""


def cstr(p):
    if p not in st["tags"]:
        st["tags"][p] = rd(p, 32).split(b"\0")[0].decode("utf-8", "replace") if p else ""
    return st["tags"][p]


class BP(gdb.Breakpoint):
    def __init__(self, off, fn):
        super().__init__("*0x%x" % (base + off))
        self.fn = fn

    def stop(self):
        self.fn()
        return False


def entry():
    mt, sv = reg("rdx"), reg("rcx")
    b, e = q(sv), q(sv + 8)
    st["cur"] = {"bp": "lead_arps", "label": label(), "style": rd(reg("rsi"), 0x78).hex(),
                 "mt": rd(mt, 0x1388).hex(), "scale": rd(b, e - b).hex(), "mt_ptr": mt}


def mode():
    c = st["cur"]
    if c is None or "mode" in c:
        return
    sp = reg("rsp")
    c["mode"] = struct.unpack("<i", rd(sp + 0x1A0, 4))[0]
    c["sub"] = struct.unpack("<q", rd(sp + 0x150, 8))[0]
    c["mt_index_mode"] = q(c["mt_ptr"] + 0x1380)


def stage(name, vec_off, reg_idx=None):
    def f():
        c = st["cur"]
        if c is None:
            return
        sp = reg("rsp")
        rec = {"at": name, "mt_index": q(c["mt_ptr"] + 0x1380),
               "half": struct.unpack("<i", rd(sp + 0x1B4, 4))[0]}
        if name == "cands":
            b, e = q(sp + vec_off), q(sp + vec_off + 8)
            rec["cands"] = [rd(q(v), q(v + 8) - q(v)).hex() for v in range(b, e, 0x18)]
            rec["idx"] = reg("rax") & 0xFFFFFFFF
        else:
            b, e = q(sp + vec_off), q(sp + vec_off + 8)
            rec["cells"] = rd(b, e - b).hex()
        c.setdefault("stages", []).append(rec)
    return f


def render_entry():
    c = st["cur"]
    if c is None:
        return
    sp = reg("rsp")
    ev = reg("rdi")
    steps_p, ctx, style, flag = q(sp + 8), q(sp + 0x10), q(sp + 0x18), struct.unpack("<i", rd(sp + 0x20, 4))[0]

    def v(obj, size=None):
        b, e = q(obj), q(obj + 8)
        return rd(b, e - b).hex()
    c["pending_render"] = {"cells": v(reg("rsi")), "contour": v(reg("rdx")),
                           "pos": reg("rcx") & 0xFFFFFFFF, "mode": reg("r8") & 0xFFFFFFFF,
                           "sub": reg("r9") & 0xFFFFFFFF, "steps": rd(steps_p, 8).hex(),
                           "ctx": rd(ctx, 0x40).hex(), "ctx_scale": v(ctx), "ctx_vec2": v(ctx + 0x18),
                           "style_ptr_ok": style == 0 or True, "flag": flag,
                           "ev_obj": ev, "ev_before": (q(ev + 8) - q(ev)) // 0x30,
                           "mt_index_in": q(c["mt_ptr"] + 0x1380)}


def render_ret():
    c = st["cur"]
    if c is None or "pending_render" not in c:
        return
    r = c.pop("pending_render")
    ev = r.pop("ev_obj")
    b, e = q(ev), q(ev + 8)
    allev = rd(b, e - b)
    r["events"] = allev[r["ev_before"] * 0x30:].hex()
    r["mt_index_out"] = q(c["mt_ptr"] + 0x1380)
    c.setdefault("renders", []).append(r)


def done():
    c = st["cur"]
    if c is None:
        return
    st["cur"] = None
    proc = q(reg("rsp") + 0x10)
    n = rd(proc + 0x618, 1)[0]
    packed = rd(proc + 0x218, 8 * n)
    tab = 0x2029A58 + base + 24 * rd(proc + 8, 1)[0]
    attrs = rd(q(tab), q(tab + 8) - q(tab))
    notes = []
    for i in range(n):
        start, length, pitch, b5, w6 = struct.unpack_from("<HHBBH", packed, 8 * i)
        rec = [start, length, pitch]
        if 24 * (i + 1) <= len(attrs):
            vel, a4, a5, a6, a8, ac, tp = struct.unpack_from("<iBBHiiQ", attrs, 24 * i)
            rec += [vel, a4, a5, a8, ac, cstr(tp)]
        notes.append(rec)
    c["notes"] = notes
    c["mt_index_end"] = q(c.pop("mt_ptr") + 0x1380)
    out.write(json.dumps(c) + "\n")
    out.flush()


BP(0x8C2FB0, entry)
BP(0x8C3FA7, mode)
BP(0x8C43ED, stage("cands", 0xF0))
BP(0x8C4AEB, stage("rhythm_a", 0x2A8))
BP(0x8C4D00, stage("rhythm_b", 0xF0))
BP(0x8D4170, render_entry)
for ret_addr in (0x8C61D7, 0x8C622D, 0x8C6578):
    BP(ret_addr, render_ret)
BP(0x8A96DA, done)
gdb.events.exited.connect(lambda e: out.close())
gdb.execute("continue")
