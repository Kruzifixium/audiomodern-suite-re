"""GDB probe: where the UI SWING knob and FILL slider act.

Same harness as probe_ui_config.gdb.py (own Riffer under GDB on a private
Xvfb display, label file written by the driver before each UI action).

SWING (track +0x750 percent -> track +0x7b8 ratio, setter 0x8a1050):
  swing_set : at 0x8a10b2, after the setter stored both fields
  swing_map : step mappers -- position x (in swing-pair units) and
              (pair*2 + half, phase): audio-thread 0x8f46b0 (x at 0x8f4716,
              result at 0x8f4782; it runs once per sample, so only every
              RIFFER_PROBE_MAP_EVERY-th call is kept) and its UI twin 0x8f4550
              (x at 0x8f45b5, result at 0x8f4623, every call)

FILL (track +0x93b percent, root-fill post-pass 0x8ac7d0):
  fill_in   : at 0x8acb31 -- working note list, fill amount, loop, key,
              style object (seed +0x70, range +0x10/+0x14), scale pitches,
              velocity sum/count
  fill_root : at 0x8accbf -- the chosen root pitch
  fill_out  : at 0x8ad630 -- the sorted note list handed to 0x8ac420
"""
import gdb, json, os, struct

BINARY = "/home/kruzi/.local/opt/audiomodern/riffer4/Riffer 4"
OUT = os.environ.get("RIFFER_PROBE_OUT", "swing_fill.jsonl")
LABEL = os.environ.get("RIFFER_PROBE_LABEL", "")
MAP_LIMIT = int(os.environ.get("RIFFER_PROBE_MAP_LIMIT", "200"))   # swing_map records per label and mapper
MAP_EVERY = int(os.environ.get("RIFFER_PROBE_MAP_EVERY", "997"))   # audio-thread sampling stride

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
st = {"label": "", "map_n": {}, "x": {}, "hits": 0, "fill": None}


def rd(addr, n):
    return bytes(inf.read_memory(addr, n))


def reg(r):
    return int(gdb.parse_and_eval("$" + r)) & 0xFFFFFFFFFFFFFFFF


def xmm_d(i):
    return float(gdb.parse_and_eval("$xmm%d.v2_double[0]" % i))


def q(addr):
    return struct.unpack("<Q", rd(addr, 8))[0]


def label():
    return open(LABEL).read().strip() if LABEL and os.path.exists(LABEL) else ""


def emit(rec):
    rec["label"] = st["label"]
    out.write(json.dumps(rec) + "\n")
    out.flush()


def vec(begin_addr, rec_size):
    b, e = q(begin_addr), q(begin_addr + 8)
    return rd(b, e - b).hex() if e > b else "", (e - b) // rec_size


class BP(gdb.Breakpoint):
    def __init__(self, off, fn):
        super().__init__("*0x%x" % (base + off))
        self.fn = fn

    def stop(self):
        self.fn()
        return False


def swing_set():
    st["label"] = label()
    st["map_n"] = {}
    t = reg("r14")
    emit({"bp": "swing_set", "track": hex(t), "pct": rd(t + 0x750, 1)[0],
          "ratio": struct.unpack("<d", rd(t + 0x7B8, 8))[0]})


def swing_x(src):
    def f():
        if src == "audio":
            st["hits"] += 1
            if st["hits"] % MAP_EVERY:
                st["x"][src] = None
                return
            st["x"][src] = xmm_d(1)
        else:
            st["x"][src] = struct.unpack("<d", rd(reg("rsp"), 8))[0]
    return f


def swing_map(src, phase_xmm):
    def f():
        x = st["x"].get(src)
        if x is None:
            return
        st["x"][src] = None
        lab = label()
        if lab != st["label"]:
            st["label"], st["map_n"] = lab, {}
        n = st["map_n"].get(src, 0)
        if n >= MAP_LIMIT:
            return
        st["map_n"][src] = n + 1
        t = reg("rbx")
        emit({"bp": "swing_map", "src": src, "track": hex(t), "x": x, "idx2": xmm_d(0),
              "phase": xmm_d(phase_xmm), "ratio": struct.unpack("<d", rd(t + 0x7B8, 8))[0],
              "pct": rd(t + 0x750, 1)[0]})
    return f


def fill_in():
    st["label"] = label()
    sp = reg("rsp")
    proc, style = q(sp + 0x58), q(sp + 0xA0)
    notes, _ = vec(sp + 0x80, 0x20)
    scale_hex, _ = vec(q(sp + 0xA8), 4)   # rdx arg: std::vector<int> of scale pitches
    st["fill"] = {"bp": "fill", "proc": hex(proc), "fill": struct.unpack("<i", rd(sp + 0x78, 4))[0],
                  "loop": list(rd(proc + 0x74D, 2)), "key": rd(proc + 0x8A9, 1)[0],
                  "style": rd(style, 0x78).hex(), "scale": scale_hex,
                  "vel_sum": struct.unpack("<i", struct.pack("<I", reg("rsi") & 0xFFFFFFFF))[0],
                  "count": reg("r11") & 0xFFFFFFFF, "notes_in": notes, "root": None}


def fill_root():
    if st["fill"] is not None:
        st["fill"]["root"] = struct.unpack("<i", rd(reg("rsp") + 0x10, 4))[0]


def fill_out():
    if st["fill"] is None:
        return
    rec = st["fill"]
    st["fill"] = None
    rec["notes_out"], _ = vec(reg("rsp") + 0x80, 0x20)
    emit(rec)


BP(0x8A10B2, swing_set)
BP(0x8F4716, swing_x("audio"))
BP(0x8F4782, swing_map("audio", 4))
BP(0x8F45B5, swing_x("ui"))
BP(0x8F4623, swing_map("ui", 4))
BP(0x8ACB31, fill_in)
BP(0x8ACCBF, fill_root)
BP(0x8AD630, fill_out)
gdb.events.exited.connect(lambda e: out.close())
gdb.execute("continue")
