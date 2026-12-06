"""GDB probe: Bass Hooks engine 0x984150(out, roots, request, config), called
from 0x8a8410 at 0x8a9260 (returns to 0x8a9265).

Same harness as probe_ui_config.gdb.py, but on its own display. Per call:
  entry   : request block (RDX, 0x50 bytes), config block (RCX, 0x30 bytes)
            and its 0x18-byte record vector (+0x20/+0x28), roots block (RSI)
  draws   : every write to the dedicated SplitMix64 state ([rsp] of the
            engine frame) via a hardware write watchpoint: (pc, new state)
  parses  : every pattern-string parse 0x98e620 called at 0x985478 (A) and
            0x9854a0 (B): the resulting 16-byte entries
  sorts   : every std::sort/stable-sort helper entered from the engine
            (0x98f210, 0x98f6a0, 0x98fb30, 0x990c00): [first, last) bytes
  events  : the exported 0x38-byte events on return (out struct +0x68/+0x70)
  profiles: once, at the first parse (after the guarded statics are built):
            the 13 profile structs behind the pointer table VA 0x2016c08 plus
            the fallback 0x202ea80 (4 doubles, flag byte, int vectors +0x28
            and +0x40) and the 68 scale pitch-class vectors at VA 0x202eec0

RIFFER_BASS_OVERRIDE (optional) names a JSON list of patches; engine call k
applies patches[k % len] to the request/config blocks *before* they are
recorded, e.g. {"req": [[16, "d", 16.0], [32, "f", 0.9]], "cfg": []}.
A patch may also carry "vec": [[start, length, cap], ...]: the records are
written 8 KiB above the low end of the stack mapping that holds RSP
and the config range vector (+0x20/+0x28/+0x30) is pointed at them; the
original pointers are restored when the call returns (0x8a9265). The engine
copies the vector at entry, so the scratch area only has to live that long.
This exercises branches the UI defaults never reach; the recorded request is
the patched one, so a capture is still a plain input -> output pair.
"""
import gdb, json, os, struct

BINARY = "/home/kruzi/.local/opt/audiomodern/riffer4/Riffer 4"
OUT = os.environ.get("RIFFER_PROBE_OUT", "bass_engine.jsonl")
LABEL = os.environ.get("RIFFER_PROBE_LABEL", "")
ENGINE, ENGINE_END = 0x984150, 0x98B010
SORTS = {0x98F210: 16, 0x98F6A0: 16, 0x98FB30: 0x48, 0x990C00: 0x48}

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
st = {"cur": None, "wp": None, "parse_out": None, "calls": 0, "profiles": False}
OVR = os.environ.get("RIFFER_BASS_OVERRIDE", "")
PATCHES = json.load(open(OVR)) if OVR else []


def rd(addr, n):
    return bytes(inf.read_memory(addr, n)) if n > 0 else b""


def reg(r):
    return int(gdb.parse_and_eval("$" + r)) & 0xFFFFFFFFFFFFFFFF


def q(addr):
    return struct.unpack("<Q", rd(addr, 8))[0]


def label():
    return open(LABEL).read().strip() if LABEL and os.path.exists(LABEL) else ""


class BP(gdb.Breakpoint):
    def __init__(self, off, fn):
        super().__init__("*0x%x" % (base + off), internal=True)
        self.fn = fn

    def stop(self):
        try:
            self.fn()
        except Exception as exc:      # never halt the inferior on a probe error
            c = st["cur"]
            if c is not None:
                c.setdefault("probe_errors", []).append(f"{self.location}: {exc}")
            else:
                out.write(json.dumps({"bp": "probe_error", "where": self.location, "err": str(exc)}) + "\n")
                out.flush()
        return False


class RngWatch(gdb.Breakpoint):
    def __init__(self, addr):
        super().__init__("*(unsigned long *)0x%x" % addr, gdb.BP_WATCHPOINT, gdb.WP_WRITE, internal=True)
        self.addr = addr

    def stop(self):
        c = st["cur"]
        if c is not None:
            c["draws"].append([reg("pc") - base, q(self.addr)])
        return False


def stack_mapping(addr):
    for line in gdb.execute("info proc mappings", to_string=True).splitlines():
        cols = line.split()
        if len(cols) >= 2 and cols[0].startswith("0x"):
            lo, hi = int(cols[0], 16), int(cols[1], 16)
            if lo <= addr < hi:
                return lo, hi
    return None


def apply_patch(req, cfg):
    if not PATCHES:
        return None
    patch = PATCHES[st["calls"] % len(PATCHES)]
    st["calls"] += 1                     # advance even if this patch fails
    for key, blk in (("req", req), ("cfg", cfg)):
        for off, fmt, val in patch.get(key, []):
            inf.write_memory(blk + off, struct.pack("<" + fmt, val))
    if patch.get("vec"):
        rsp = reg("rsp")
        m = stack_mapping(rsp)
        area = m[0] + 0x2000 if m else 0
        data = b"".join(struct.pack("<ddi4x", a, b, c) for a, b, c in patch["vec"])
        if m is None or not area + len(data) < rsp - 0x10000:
            raise RuntimeError("no room for the injected range vector: rsp=%#x map=%s" % (rsp, m and (hex(m[0]), hex(m[1]))))
        st["restore"] = (cfg + 0x20, rd(cfg + 0x20, 0x18))
        inf.write_memory(area, data)
        inf.write_memory(cfg + 0x20, struct.pack("<3Q", area, area + len(data), area + len(data)))
    return patch


def entry():
    rsp = reg("rsp")
    req, cfg = reg("rdx"), reg("rcx")
    patch = apply_patch(req, cfg)
    vb, ve = q(cfg + 0x20), q(cfg + 0x28)
    vec = rd(vb, ve - vb).hex() if vb and 0 <= ve - vb < 0x10000 else ""
    st["cur"] = {"bp": "bass_engine", "label": label(), "request": rd(req, 0x50).hex(),
                 "config": rd(cfg, 0x30).hex(), "config_vec": vec,
                 "roots": rd(reg("rsi"), 0x20).hex(), "out_obj": reg("rdi"),
                 "draws": [], "parses": [], "sorts": []}
    if patch is not None:
        st["cur"]["patch"] = patch
    frame = rsp - 0x30 - 0x1178          # rsp after the 0x984150 prologue
    st["wp"] = RngWatch(frame)


def vec(addr):
    b, e = q(addr), q(addr + 8)
    return rd(b, e - b).hex() if b and 0 <= e - b < 0x10000 else ""


def dump_profiles():
    st["profiles"] = True
    rows = []
    for i in range(14):
        p = q(base + 0x2016C08 + 8 * i) if i < 13 else base + 0x202EA80
        rows.append({"i": i, "off": p - base, "head": rd(p, 0x28).hex(),
                     "v28": vec(p + 0x28), "v40": vec(p + 0x40)})
    sb, se = q(base + 0x202EEC0), q(base + 0x202EEC8)
    scales = [vec(a) for a in range(sb, se, 0x18)]
    out.write(json.dumps({"bp": "bass_tables", "profiles": rows, "scales": scales}) + "\n")
    out.flush()


def parse_call(tag):
    def f():
        if not st["profiles"]:
            dump_profiles()
        if st["cur"] is not None:
            st["parse_out"] = (tag, reg("rdi"))
    return f


def parse_ret():
    c = st["cur"]
    if c is None or st["parse_out"] is None:
        return
    tag, obj = st["parse_out"]
    st["parse_out"] = None
    c["parses"].append([tag, rd(q(obj), q(obj + 8) - q(obj)).hex()])


def sort_entry(off):
    size = SORTS[off]

    def f():
        c = st["cur"]
        if c is None:
            return
        ret = q(reg("rsp")) - base
        if not ENGINE <= ret < ENGINE_END:
            return
        a, b = reg("rdi"), reg("rsi")
        c["sorts"].append([hex(off), hex(ret), rd(a, b - a).hex(), q(c["frame_rng"]) if "frame_rng" in c else None])
    return f


def done():
    c = st["cur"]
    if c is None:
        return
    st["cur"] = None
    if st.get("restore"):
        addr, blob = st.pop("restore")
        inf.write_memory(addr, blob)
    if st["wp"] is not None:
        st["wp"].delete()
        st["wp"] = None
    o = c.pop("out_obj")
    c["out_head"] = rd(o, 0x80).hex()
    b, e = q(o + 0x68), q(o + 0x70)          # exported 0x38-byte events (dispatcher reads +0x68/+0x70)
    c["events"] = rd(b, e - b).hex() if b and 0 <= e - b < 0x100000 else ""
    out.write(json.dumps(c) + "\n")
    out.flush()


BP(ENGINE, entry)
BP(0x985478, parse_call("A"))
BP(0x98547D, parse_ret)
BP(0x9854A0, parse_call("B"))
BP(0x9854A5, parse_ret)
for off in SORTS:
    BP(off, sort_entry(off))
BP(0x8A9265, done)
gdb.events.exited.connect(lambda e: out.close())
gdb.execute("continue")
