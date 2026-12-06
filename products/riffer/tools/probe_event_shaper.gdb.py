"""GDB probe for Riffer 4.1.0 event shaper 0x8e7290 (duration/velocity/onset).

Reproduction (private Xvfb display, own Riffer instance; never attaches to a
running process):

    Xvfb :141 -screen 0 1600x1000x24 &
    DISPLAY=:141 RIFFER_PROBE_OUT=out.jsonl \
      RIFFER_PROBE_MATRIX="$(tr -d '\\n' < evidence/event_shaper_matrix.rows)" \
      gdb -q -batch -x probe_event_shaper.gdb.py --args "<Riffer 4 binary>"
    # close the unlock popup (x at 1078,480), then press INSTANT (884,232)
    # repeatedly; each press runs one generation.
    python3 riffer_event_shaper_model.py out.jsonl

Records, per call of 0x8e7290: config (RDI) +0x00..+0x77, factory profile (RSI)
+0x00..+0x1f, step descriptor (RDX, from 0x8e6250) +0x00..+0x13, step/next/prev
arguments, the 0x8e9550 onset return, every 0x8e46b0 uniform-int return and the
event records appended to the output vector. It also records the downstream
consumer arguments at 0x8a8f0e (note start/length/pitch) and 0x8a8f38
(step slot/velocity).

Overrides (one-variable differential matrices) are written into memory at
function entry; matrix rows are separated by ';' and cycled per call, and the
config/profile bytes are restored at return so rows do not leak.
Row syntax: obj:hexoff:type:value  (obj cfg|prof|desc, type f|i|b|d).
"""
import gdb, json, os, struct

BINARY = "/home/kruzi/.local/opt/audiomodern/riffer4/Riffer 4"
OUT = os.environ.get("RIFFER_PROBE_OUT", "shaping.jsonl")
MAX_CALLS = int(os.environ.get("RIFFER_PROBE_MAX", "200"))
# override spec: "obj:off:type:value[,...]"  obj in cfg|prof|desc, type f|i|b|d
OVR = [s.split(":") for s in os.environ.get("RIFFER_PROBE_OVERRIDE", "").split(",") if s]
# matrix: rows separated by ';' -> call i uses row (i-1) % len(rows); cfg/prof restored at return
MATRIX = [[x.split(":") for x in row.split(",") if x] for row in os.environ.get("RIFFER_PROBE_MATRIX", "").split(";")] if os.environ.get("RIFFER_PROBE_MATRIX") else None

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


def rd(addr, n):
    return bytes(inf.read_memory(addr, n))


def reg(r):
    return int(gdb.parse_and_eval("$" + r)) & 0xFFFFFFFFFFFFFFFF


def xmm0_d():
    return float(gdb.parse_and_eval("$xmm0.v2_double[0]"))


state = {"calls": 0, "cur": None}
FMT = {"f": "<f", "i": "<i", "b": "<B", "d": "<d"}


class Entry(gdb.Breakpoint):
    def stop(self):
        state["calls"] += 1
        rsp = reg("rsp")
        cfg, prof, desc = reg("rdi"), reg("rsi"), reg("rdx")
        vec = struct.unpack("<Q", rd(rsp + 8, 8))[0]  # 7th arg (ret addr at rsp)
        objs = {"cfg": cfg, "prof": prof, "desc": desc}
        row = MATRIX[(state["calls"] - 1) % len(MATRIX)] if MATRIX else []
        state["saved"] = [(cfg, rd(cfg, 0x78)), (prof, rd(prof, 0x20))]
        for o, off, t, v in OVR + row:
            val = float(v) if t in "fd" else int(v, 0)
            inf.write_memory(objs[o] + int(off, 16), struct.pack(FMT[t], val))
        state["cur"] = {
            "call": state["calls"], "row": ";".join(":".join(x) for x in row),
            "step": reg("rcx") & 0xFFFFFFFF, "next": struct.unpack("<i", struct.pack("<I", reg("r8") & 0xFFFFFFFF))[0],
            "prev": reg("r9") & 0xFFFFFFFF,
            "cfg": rd(cfg, 0x78).hex(), "prof": rd(prof, 0x20).hex(), "desc": rd(desc, 0x14).hex(),
            "vec": vec, "n0": (lambda be: (be[1]-be[0])//0x30)(struct.unpack("<QQ", rd(vec, 16))),
            "jitter": [], "onset": None,
        }
        return False


class Onset(gdb.Breakpoint):
    def stop(self):
        state["cur"]["onset"] = xmm0_d()
        return False


class Jitter(gdb.Breakpoint):
    def stop(self):
        state["cur"]["jitter"].append(struct.unpack("<i", struct.pack("<I", reg("rax") & 0xFFFFFFFF))[0])
        return False


class Ret(gdb.Breakpoint):
    def stop(self):
        c = state["cur"]
        b, e = struct.unpack("<QQ", rd(c["vec"], 16))
        # vector may have been reallocated: new records are the last k entries
        recs = []
        total = (e - b) // 0x30
        for i in range(c["n0"], total):
            recs.append(rd(b + i * 0x30, 0x30).hex())
        c["events"] = recs
        if MATRIX:
            for a, raw in state["saved"]:
                inf.write_memory(a, raw)
        out.write(json.dumps(c) + "\n")
        out.flush()
        if state["calls"] >= MAX_CALLS:
            out.close()
            gdb.execute("kill")
            gdb.execute("quit")
        return False


class Consumer(gdb.Breakpoint):
    def __init__(self, addr, kind):
        super().__init__("*0x%x" % (base + addr)); self.kind = kind
    def stop(self):
        r15 = reg("r15")
        rec = {"consumer": self.kind, "event": rd(r15, 0x30).hex(),
               "esi": reg("rsi") & 0xFFFFFFFF, "edx": reg("rdx") & 0xFFFFFFFF, "ecx": reg("rcx") & 0xFFFFFFFF}
        out.write(json.dumps(rec) + "\n"); out.flush()
        return False


Consumer(0x8A8F0E, "note")
Consumer(0x8A8F38, "velocity")
Entry("*0x%x" % (base + 0x8E7290))
Onset("*0x%x" % (base + 0x8E7551))
Jitter("*0x%x" % (base + 0x8E787C))
Ret("*0x%x" % (base + 0x8E7962))
gdb.execute("continue")
