"""GDB probe: Neon Drive and Rubycon Loop engines, input and output.

Same harness as probe_ui_config.gdb.py (own Riffer under GDB on a private
Xvfb display, label file written by the driver).

Neon Drive  : wrapper 0x9e1d10, core 0x9e0720 (called at 0x9e1ffa)
Rubycon Loop: wrapper 0x9e4220, core 0x9e2880 (called at 0x9e45df)

Per run it records
  wrapper : the Riffer-side request (RSI at wrapper entry) and its pitch
            classes
  params  : the engine parameter block handed to the core (RSI) and its
            pitch-class vector
  header / events : the core result (960 PPQ events, 24 bytes each)
  result / ticks  : what the wrapper returns to 0x8a8410 (Riffer ticks)
The first run of each engine also dumps its pattern records (Neon: 14 at
0x2030808, stride 0x138; Rubycon: 10 at 0x2031938, stride 0x80) with every
vector they point to, because those pointers are only filled in by the
loader.
"""
import gdb, json, os, struct

BINARY = "/home/kruzi/.local/opt/audiomodern/riffer4/Riffer 4"
OUT = os.environ.get("RIFFER_PROBE_OUT", "neon_engine.jsonl")
LABEL = os.environ.get("RIFFER_PROBE_LABEL", "")
TABLE, STRIDE, COUNT = 0x2030808, 0x138, 14
VECTORS = {"degrees": (0x18, 4), "order": (0x30, 4), "steps": (0x48, 4), "gates": (0x78, 8),
           "vel_offsets": (0x98, 4)}
RUBY_TABLE, RUBY_STRIDE, RUBY_COUNT = 0x2031938, 0x80, 10   # Rubycon Loop pattern records
RUBY_VECTORS = {"pairs": 0x30, "vel_offsets": 0x50}
ENGINES = {  # name: (wrapper, core call, after core, return in 0x8a8410, request size, core
             #        header size, core event vector offset, caller result tick-vector offset)
    "neon": (0x9E1D10, 0x9E1FFA, 0x9E1FFF, 0x8A88EB, 0x38, 0x20, 0x20, 0xA0),
    "rubycon": (0x9E4220, 0x9E45DF, 0x9E45E4, 0x8A8914, 0x48, 0x28, 0x28, 0xA8),
}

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
st = {"tables": set(), "cur": None}


def rd(addr, n):
    return bytes(inf.read_memory(addr, n)) if n > 0 else b""


def reg(r):
    return int(gdb.parse_and_eval("$" + r)) & 0xFFFFFFFFFFFFFFFF


def q(addr):
    return struct.unpack("<Q", rd(addr, 8))[0]


def vec(addr):
    b, e = q(addr), q(addr + 8)
    return rd(b, e - b).hex()


def label():
    return open(LABEL).read().strip() if LABEL and os.path.exists(LABEL) else ""


def emit(rec):
    out.write(json.dumps(rec) + "\n")
    out.flush()


class BP(gdb.Breakpoint):
    def __init__(self, off, fn):
        super().__init__("*0x%x" % (base + off))
        self.fn = fn

    def stop(self):
        self.fn()
        return False


def dump_tables():
    recs = []
    for i in range(COUNT):
        a = base + TABLE + i * STRIDE
        r = {"raw": rd(a, STRIDE).hex()}
        for name, (off, _) in VECTORS.items():
            r[name] = vec(a + off)
        r["lengths"] = rd(q(a + 0x60), q(a + 0x50) - q(a + 0x48)).hex()   # parallel to steps
        recs.append(r)
    emit({"bp": "patterns", "records": recs})


def dump_ruby_tables():
    recs = []
    for i in range(RUBY_COUNT):
        a = base + RUBY_TABLE + i * RUBY_STRIDE
        r = {"raw": rd(a, RUBY_STRIDE).hex()}
        for name, off in RUBY_VECTORS.items():
            r[name] = vec(a + off)
        recs.append(r)
    emit({"bp": "ruby_patterns", "records": recs})


def make(name, req_size, hdr_size, ev_off, tick_off):
    def wrapper():
        if name not in st["tables"]:
            st["tables"].add(name)
            (dump_tables if name == "neon" else dump_ruby_tables)()
        p = reg("rsi")
        st["cur"] = {"bp": name, "label": label(), "wrapper": rd(p, req_size).hex(), "wrapper_pcs": vec(p + 8)}

    def before_core():
        c = st["cur"]
        if c is None or c["bp"] != name:
            return
        p = reg("rsi")
        c.update({"params": rd(p, 0x50).hex(), "pcs": vec(p + 8), "out_ptr": reg("rdi")})

    def after_core():
        c = st["cur"]
        if c is None or "out_ptr" not in c:
            return
        o = c.pop("out_ptr")
        c["header"] = rd(o, hdr_size).hex()
        c["events"] = vec(o + ev_off)

    def after_wrapper():
        c = st["cur"]
        if c is None or c["bp"] != name:
            return
        st["cur"] = None
        sp = reg("rsp")
        c["result"] = rd(sp + 0x90, 0x10).hex()
        c["ticks"] = vec(sp + tick_off)
        emit(c)
    return wrapper, before_core, after_core, after_wrapper


for name, (w, call, after, ret, req, hdr, ev, tick) in ENGINES.items():
    fw, fb, fa, fr = make(name, req, hdr, ev, tick)
    BP(w, fw)
    BP(call, fb)
    BP(after, fa)
    BP(ret, fr)
gdb.events.exited.connect(lambda e: out.close())
gdb.execute("continue")
