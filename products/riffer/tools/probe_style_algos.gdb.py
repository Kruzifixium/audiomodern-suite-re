"""GDB probe: which algorithm each visible style runs, and what it produces.

Same harness as probe_ui_config.gdb.py. Per generated track it records

  style    : style name at the style-object constructor 0x8a7dc0
  mapped   : mapper id returned by 0x8a7b20 (at 0x8a849a)
  case     : id used for the algorithm jump table 0xa5d4ac (at 0x8a8c57;
             differs from `mapped` only for the random "Bass" remap)
  algos    : algorithm entry points hit between the dispatch and the commit
             (0x8e4ae0 StepSequencer, 0x8c74e0, 0x8be220, 0x8c2fb0)
  notes    : the committed note list before the RootFill pass (at 0x8aa6ea):
             packed 8-byte notes proc+0x218 (count proc+0x618) merged with the
             per-track 24-byte attribute records of table 0x2029a58[proc+8],
             exactly as 0x8ac7d0 builds them; tags decoded to strings
"""
import gdb, json, os, struct

BINARY = "/home/kruzi/.local/opt/audiomodern/riffer4/Riffer 4"
OUT = os.environ.get("RIFFER_PROBE_OUT", "style_algos.jsonl")
LABEL = os.environ.get("RIFFER_PROBE_LABEL", "")
ALGOS = {0x8E4AE0: "step_sequencer", 0x8C74E0: "f8c74e0", 0x8BE220: "f8be220", 0x8C2FB0: "f8c2fb0"}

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
cur = {}
tags = {}


def rd(addr, n):
    return bytes(inf.read_memory(addr, n))


def reg(r):
    return int(gdb.parse_and_eval("$" + r)) & 0xFFFFFFFFFFFFFFFF


def q(addr):
    return struct.unpack("<Q", rd(addr, 8))[0]


def cstr(ptr):
    if ptr not in tags:
        tags[ptr] = rd(ptr, 32).split(b"\0")[0].decode("utf-8", "replace") if ptr else ""
    return tags[ptr]


def label():
    return open(LABEL).read().strip() if LABEL and os.path.exists(LABEL) else ""


class BP(gdb.Breakpoint):
    def __init__(self, off, fn):
        super().__init__("*0x%x" % (base + off))
        self.fn = fn

    def stop(self):
        self.fn()
        return False


def on_style():
    proc, name = reg("rsi"), reg("rdx")
    cur.clear()
    cur.update({"label": label(), "proc": hex(proc),
                "style": rd(q(name), 64).split(b"\0")[0].decode("utf-8", "replace"),
                "range": list(struct.unpack("<ii", rd(proc + 0x910, 8))),
                "key": rd(proc + 0x8A9, 1)[0], "scale": struct.unpack("<H", rd(proc + 0x8AA, 2))[0],
                "loop": list(rd(proc + 0x74D, 2)), "algos": []})


def on_mapped():
    cur["mapped"] = reg("rax") & 0xFFFFFFFF


def on_case():
    cur["case"] = reg("rax") & 0xFFFFFFFF


def on_algo(off):
    def f():
        if "case" in cur:
            cur["algos"].append(ALGOS[off])
    return f


def on_commit():
    if "case" not in cur:
        return
    proc = reg("rdi")   # 0x8aa6e0 loaded the track processor

    n = rd(proc + 0x618, 1)[0]
    packed = rd(proc + 0x218, 8 * n)
    tab = 0x2029A58 + base + 24 * rd(proc + 8, 1)[0]
    b, e = q(tab), q(tab + 8)
    attrs = rd(b, e - b) if e > b else b""
    notes = []
    for i in range(n):
        start, length, pitch, b5, w6 = struct.unpack_from("<HHBBH", packed, 8 * i)
        rec = {"start": start, "len": length, "pitch": pitch}
        if 24 * (i + 1) <= len(attrs):
            vel, a4, a5, a6, a8, ac, tp = struct.unpack_from("<iBBHiiQ", attrs, 24 * i)
            rec.update({"vel": vel, "a4": a4, "a5": a5, "a6": a6, "a8": a8, "ac": ac, "tag": cstr(tp)})
        else:
            rec.update({"vel": None, "tag": "Normal*"})   # default path (no attribute record)
        notes.append(rec)
    cur["notes"] = notes
    out.write(json.dumps(cur) + "\n")
    out.flush()
    cur.clear()


BP(0x8A7DC0, on_style)
BP(0x8A849A, on_mapped)
BP(0x8A8C57, on_case)
for off in ALGOS:
    BP(off, on_algo(off))
BP(0x8AA6EA, on_commit)
gdb.events.exited.connect(lambda e: out.close())
gdb.execute("continue")
