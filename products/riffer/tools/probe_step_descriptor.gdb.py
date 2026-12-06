"""GDB probe for Riffer 4.1.0 step-descriptor builder 0x8e6250 (articulation rolls).

Same harness as probe_event_shaper.gdb.py (own Riffer instance under GDB on a
private Xvfb display; press INSTANT to generate):

    DISPLAY=:141 RIFFER_PROBE_OUT=out.jsonl \
      RIFFER_PROBE_MATRIX="$(cat evidence/step_descriptor_matrix.rows)" \
      gdb -q -batch -x probe_step_descriptor.gdb.py --args "<Riffer 4 binary>"
    python3 riffer_step_descriptor_model.py out.jsonl

Per call it records cfg (RSI) +0x00..+0x77, factory profile (RDX) +0x00..+0x1f,
step (ECX), next active step (stack arg 1), every Bernoulli roll as (p, u)
at its comparison instruction, and the finished 0x14-byte descriptor (RDI).
Matrix rows (';'-separated, obj:hexoff:type:value with obj cfg|prof) are applied
at entry and restored at exit.
"""
import gdb, json, os, struct

BINARY = "/home/kruzi/.local/opt/audiomodern/riffer4/Riffer 4"
OUT = os.environ.get("RIFFER_PROBE_OUT", "descriptor.jsonl")
_m = os.environ.get("RIFFER_PROBE_MATRIX", "")
MATRIX = [[x.split(":") for x in row.split(",") if x] for row in _m.split(";")] if _m else [[]]
FMT = {"f": "<f", "i": "<i", "b": "<B", "d": "<d"}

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
state = {"calls": 0, "cur": None}


def rd(addr, n):
    return bytes(inf.read_memory(addr, n))


def reg(r):
    return int(gdb.parse_and_eval("$" + r)) & 0xFFFFFFFFFFFFFFFF


def xf(r):
    return float(gdb.parse_and_eval("$%s.v4_float[0]" % r))


class Entry(gdb.Breakpoint):
    def stop(self):
        state["calls"] += 1
        cfg, prof, desc = reg("rsi"), reg("rdx"), reg("rdi")
        rsp = reg("rsp")
        row = MATRIX[(state["calls"] - 1) % len(MATRIX)]
        state["saved"] = [(cfg, rd(cfg, 0x78)), (prof, rd(prof, 0x20))]
        objs = {"cfg": cfg, "prof": prof}
        for o, off, t, v in row:
            val = float(v) if t in "fd" else int(v, 0)
            inf.write_memory(objs[o] + int(off, 16), struct.pack(FMT[t], val))
        state["cur"] = {
            "call": state["calls"], "row": "|".join(":".join(x) for x in row),
            "step": reg("rcx") & 0xFFFFFFFF,
            "next": struct.unpack("<i", rd(rsp + 8, 4))[0],
            "cfg": rd(cfg, 0x78).hex(), "prof": rd(prof, 0x20).hex(),
            "desc_ptr": desc, "rolls": {},
        }
        return False


class Roll(gdb.Breakpoint):
    def __init__(self, addr, name, preg, ureg):
        super().__init__("*0x%x" % (base + addr))
        self.name, self.preg, self.ureg = name, preg, ureg

    def stop(self):
        p = xf(self.preg) if self.preg else None
        state["cur"]["rolls"][self.name] = [p, xf(self.ureg)]
        return False


class Exit(gdb.Breakpoint):
    def stop(self):
        c = state["cur"]
        c["desc"] = rd(c.pop("desc_ptr"), 0x14).hex()
        for a, raw in state["saved"]:
            inf.write_memory(a, raw)
        out.write(json.dumps(c) + "\n")
        out.flush()
        return False


Entry("*0x%x" % (base + 0x8E6250))
Roll(0x8E6B2F, "accent", "xmm2", "xmm1")
Roll(0x8E6CC8, "tie", "xmm3", "xmm0")
Roll(0x8E6E40, "flag_a", "xmm1", "xmm0")
Roll(0x8E6FD8, "repeat", "xmm1", "xmm0")
Roll(0x8E710E, "repeat_count", None, "xmm2")
Exit("*0x%x" % (base + 0x8E7157))
gdb.execute("continue")
