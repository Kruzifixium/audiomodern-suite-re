"""GDB probe: Guitar style generator 0x8be220(track, style, flag) (called from
0x8a8410 at 0x8a9c0f; returns to 0x8a9c14).

Same harness as probe_ui_config.gdb.py. Guitar does not use the generator's
MT19937: it runs its own xorshift32 seeded from style +0x70. Per call:
  entry  : style object (0x78 bytes), flag (EDX), the frame address of the
           xorshift state ([rsp+0x24] after the prologue)
  template: the note-template vector chosen by the pattern switch 0x8be6ac
           (memcpy source at 0x8bf06c)
  pcs    : the first 0x8cd400 result (pitch-class set of style +0x0c)
  stages : every stable-sort call made while inside the call -- 0x8cda60 /
           0x8cdbe0 / 0x8cf500 / 0x8cf680 / 0x8d0b30 / 0x8d0cb0 (0x1c-byte
           note records) and 0x8d2160 / 0x8d23e0 (0x30-byte events): the
           unsorted [first, last) range and the in-memory xorshift state
  events : every 0x8ccdf0 render call: record, t, offset, xorshift before,
           and the appended 0x30-byte event with xorshift after
  notes  : the committed note list after the call returns (0x8a9c14)
"""
import gdb, json, os, struct

BINARY = "/home/kruzi/.local/opt/audiomodern/riffer4/Riffer 4"
OUT = os.environ.get("RIFFER_PROBE_OUT", "guitar.jsonl")
LABEL = os.environ.get("RIFFER_PROBE_LABEL", "")
SORTS = {0x8CDA60: ("rec", "inplace1"), 0x8CDBE0: ("rec", "merge1"), 0x8CF500: ("rec", "inplace2"),
         0x8CF680: ("rec", "merge2"), 0x8D0B30: ("rec", "inplace3"), 0x8D0CB0: ("rec", "merge3"),
         0x8D2160: ("ev", "inplace4"), 0x8D23E0: ("ev", "merge4")}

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
st = {"cur": None, "tags": {}, "depth": 0}


def rd(addr, n):
    return bytes(inf.read_memory(addr, n)) if n > 0 else b""


def reg(r):
    return int(gdb.parse_and_eval("$" + r)) & 0xFFFFFFFFFFFFFFFF


def q(addr):
    return struct.unpack("<Q", rd(addr, 8))[0]


def u32(addr):
    return struct.unpack("<I", rd(addr, 4))[0]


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
    rsp = reg("rsp")
    st["cur"] = {"bp": "guitar", "label": label(), "style": rd(reg("rsi"), 0x78).hex(),
                 "flag": reg("rdx") & 0xFF, "rng_addr": rsp - 0x30 - 0x128 + 0x24,
                 "stages": [], "events": [], "pcs": None}


def pcs_ret():
    c = st["cur"]
    if c is None or c["pcs"] is not None or "pcs_obj" not in c:
        return
    o = c.pop("pcs_obj")
    c["pcs"] = rd(q(o), q(o + 8) - q(o)).hex()


def pcs_entry():
    c = st["cur"]
    if c is not None and c["pcs"] is None:
        c["pcs_obj"] = reg("rdi")


def sort_entry(off):
    kind, name = SORTS[off]

    def f():
        c = st["cur"]
        if c is None:
            return
        a, b = reg("rdi"), reg("rsi")
        c["stages"].append({"at": name, "kind": kind, "data": rd(a, b - a).hex(),
                            "rng_mem": u32(c["rng_addr"])})
    return f


def ev_entry():
    c = st["cur"]
    if c is None:
        return
    ev, rec, rng = reg("rdi"), reg("rsi"), q(reg("rsp") + 8)
    c["pending_ev"] = {"rec": rd(rec, 0x1C).hex(), "t": reg("rdx") & 0xFFFFFFFF,
                       "off": reg("r9") & 0xFFFFFFFF, "rng_in": u32(rng), "rng_ptr": rng,
                       "ev_obj": ev, "n_before": (q(ev + 8) - q(ev)) // 0x30}


def ev_ret():
    c = st["cur"]
    if c is None or "pending_ev" not in c:
        return
    p = c.pop("pending_ev")
    ev = p.pop("ev_obj")
    b, e = q(ev), q(ev + 8)
    p["event"] = rd(b, e - b)[p.pop("n_before") * 0x30:].hex()
    p["rng_out"] = u32(p.pop("rng_ptr"))
    c["events"].append(p)


def template():
    c = st["cur"]
    if c is not None and "template" not in c:
        c["template"] = rd(reg("rsi"), reg("rdx")).hex()
        c["rng_template"] = u32(c["rng_addr"])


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
            rec += [vel, a4, a5, a6, a8, ac, cstr(tp)]
        notes.append(rec)
    c["notes"] = notes
    c.pop("rng_addr")
    out.write(json.dumps(c) + "\n")
    out.flush()


BP(0x8BE220, entry)
BP(0x8CD400, pcs_entry)
BP(0x8BE348, pcs_ret)        # instruction after the first `call 0x8cd400` in 0x8be220
for off in SORTS:
    BP(off, sort_entry(off))
BP(0x8BF06C, template)
BP(0x8CCDF0, ev_entry)
BP(0x8C0E2E, ev_ret)         # after `call 0x8ccdf0` at 0x8c0e29
BP(0x8C188B, ev_ret)         # after `call 0x8ccdf0` at 0x8c1886
BP(0x8A9C14, done)
gdb.events.exited.connect(lambda e: out.close())
gdb.execute("continue")
