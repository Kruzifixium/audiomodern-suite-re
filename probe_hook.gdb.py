"""GDB probe: Hook style renderer 0x8c77d0 (called from 0x8a8410 at
0x8aa273 for bar 1 and 0x8aa296 for bar 2, offset 16).

Same harness as probe_ui_config.gdb.py. Per call it records the complete
renderer input -- the context block at RDI (loop length, style object,
second/third/fifth/seventh scale indices, candidate notes, relative pitch
classes, loop offset), the bank items [RSI, RDX) (0x14 bytes each), the
offset ECX and the full std::mt19937 state (624 64-bit words + index at
+0x1380) -- and, on return, the 0x28-byte events it appended plus the MT
index, so a model can be replayed call by call from the captured state.
"""
import gdb, json, os, struct

BINARY = "/home/kruzi/.local/opt/audiomodern/riffer4/Riffer 4"
OUT = os.environ.get("RIFFER_PROBE_OUT", "hook.jsonl")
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
st = {"cur": None}


def rd(addr, n):
    return bytes(inf.read_memory(addr, n)) if n > 0 else b""


def reg(r):
    return int(gdb.parse_and_eval("$" + r)) & 0xFFFFFFFFFFFFFFFF


def q(addr):
    return struct.unpack("<Q", rd(addr, 8))[0]


def i32(addr):
    return struct.unpack("<i", rd(addr, 4))[0]


def vec_at(obj):
    b, e = q(obj), q(obj + 8)
    return rd(b, e - b)


def label():
    return open(LABEL).read().strip() if LABEL and os.path.exists(LABEL) else ""


class BP(gdb.Breakpoint):
    def __init__(self, off, fn):
        super().__init__("*0x%x" % (base + off))
        self.fn = fn

    def stop(self):
        self.fn()
        return False


def entry():
    ctx, rsi, rdx = reg("rdi"), reg("rsi"), reg("rdx")
    mt = q(ctx + 0x10)
    outv = q(ctx + 0x50)
    st["cur"] = {
        "bp": "hook", "label": label(), "offset": reg("rcx") & 0xFFFFFFFF,
        "loop_len": i32(q(ctx)), "style": rd(q(ctx + 8), 0x78).hex(),
        "idx": [i32(q(ctx + o)) for o in (0x18, 0x20, 0x28, 0x30)],   # second, third, fifth, seventh
        "cand": vec_at(q(ctx + 0x38)).hex(), "rel": vec_at(q(ctx + 0x40)).hex(),
        "loop_start": i32(q(ctx + 0x48)), "items": rd(rsi, rdx - rsi).hex(),
        "mt": rd(mt, 0x1388).hex(), "mt_ptr": mt, "out_obj": outv,
        "out_before": (q(outv + 8) - q(outv)) // 0x28,
    }


def ret():
    c = st["cur"]
    if c is None:
        return
    st["cur"] = None
    outv, mt = c.pop("out_obj"), c.pop("mt_ptr")
    ev = vec_at(outv)
    c["events"] = ev[c["out_before"] * 0x28:].hex()
    c["mt_index_after"] = q(mt + 0x1380)
    c["mt_after_head"] = rd(mt, 0x40).hex()
    out.write(json.dumps(c) + "\n")
    out.flush()


BP(0x8C77D0, entry)
BP(0x8AA278, ret)
BP(0x8AA29B, ret)
gdb.events.exited.connect(lambda e: out.close())
gdb.execute("continue")
