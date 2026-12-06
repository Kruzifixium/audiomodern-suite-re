import gdb, json, os, struct, time

BINARY = "/home/kruzi/.local/opt/audiomodern/riffer4/Riffer 4"
OUT = os.environ.get("RIFFER_BASS_OUT", "evidence/bass_hooks_calls.jsonl")
MAX_CALLS = int(os.environ.get("RIFFER_BASS_MAX_CALLS", "12"))

gdb.execute("set pagination off")
gdb.execute("set confirm off")
gdb.execute("set disable-randomization on")
gdb.execute("set print pretty off")
gdb.execute("starti")

base = None
for line in gdb.execute("info proc mappings", to_string=True).splitlines():
    cols = line.split()
    if BINARY in line and len(cols) >= 5 and cols[3] in ("0x0", "0000000000000000"):
        base = int(cols[0], 16)
        break
assert base is not None, "no main mapping"

inf = gdb.selected_inferior()
os.makedirs(os.path.dirname(OUT) or ".", exist_ok=True)
out = open(OUT, "w")
pending = None
seq = 0

def reg(name):
    return int(gdb.parse_and_eval("$" + name)) & 0xFFFFFFFFFFFFFFFF

def rd(addr, n):
    return bytes(inf.read_memory(addr, n))

def u32(addr):
    return struct.unpack("<I", rd(addr, 4))[0]

def i32(addr):
    return struct.unpack("<i", rd(addr, 4))[0]

def f32(addr):
    return struct.unpack("<f", rd(addr, 4))[0]

def u64(addr):
    return struct.unpack("<Q", rd(addr, 8))[0]

def f64(addr):
    return struct.unpack("<d", rd(addr, 8))[0]

def hexblock(addr, n):
    return rd(addr, n).hex()

def global_dump():
    out = {}
    for off in (0x202e960, 0x202e980, 0x202e9a0, 0x202eec0):
        a = base + off
        b = u64(a)
        e = u64(a + 8)
        c = u64(a + 16)
        n = e - b if e >= b and b and e-b < 65536 else 0
        raw = rd(b, n).hex() if n else None
        out[hex(off)] = {"begin": b, "end": e, "cap": c, "bytes": n, "raw": raw}
    for off in (0x202e978, 0x202e998, 0x202e9b8, 0x202ea18, 0x202ea78, 0x202ead8, 0x202eb38, 0x202eb98, 0x202ec58, 0x202ecb8, 0x202ed18, 0x202ed78, 0x202edd8, 0x202ee38, 0x202ee98):
        out[hex(off)] = rd(base + off, 1).hex()
    out["pitch_sets"] = []
    outer = out["0x202eec0"]
    raw_outer = bytes.fromhex(outer["raw"]) if outer["raw"] else b""
    for i in range(min(68, len(raw_outer)//24)):
        rec = raw_outer[i*24:(i+1)*24]
        b, e, c = struct.unpack("<QQQ", rec)
        vals = []
        if b and e >= b and e-b <= 4096 and (e-b)%4 == 0:
            vals = list(struct.unpack("<%di" % ((e-b)//4), rd(b, e-b)))
        out["pitch_sets"].append({"i": i, "begin": b, "end": e, "cap": c, "values": vals})
    out["profile_globals_raw"] = rd(base + 0x202ea20, 0x1c0).hex()
    return out

def vec_events(vec_ptr):
    b = u64(vec_ptr)
    e = u64(vec_ptr + 8)
    c = u64(vec_ptr + 16)
    events = []
    if not b or e < b or e - b > 1024 * 1024 or (e - b) % 56:
        return {"begin":b, "end":e, "cap":c, "bytes":None, "events":[]}
    raw = rd(b, e-b)
    for off in range(0, len(raw), 56):
        x = raw[off:off+56]
        events.append({
            "off": off,
            "hex": x.hex(),
            "f64_0": struct.unpack_from("<d", x, 0)[0],
            "f64_1": struct.unpack_from("<d", x, 8)[0],
            "i32_16": struct.unpack_from("<i", x, 16)[0],
            "i32_20": struct.unpack_from("<i", x, 20)[0],
            "i32_24": struct.unpack_from("<i", x, 24)[0],
            "i32_28": struct.unpack_from("<i", x, 28)[0],
            "f64_32": struct.unpack_from("<d", x, 32)[0],
            "f64_40": struct.unpack_from("<d", x, 40)[0],
            "f64_48": struct.unpack_from("<d", x, 48)[0],
        })
    return {"begin":b, "end":e, "cap":c, "bytes":len(raw), "events":events}

class Engine(gdb.Breakpoint):
    def __init__(self):
        super().__init__("*0x%x" % (base + 0x984150))
    def stop(self):
        global pending, seq
        seq += 1
        style = reg("rdx")
        req = reg("rcx")
        outvec = reg("rdi")
        roots = reg("rsi")
        pending = {
            "seq": seq,
            "entry": {
                "rdi_outvec": outvec,
                "rsi_root_ptr": roots,
                "rdx_style": style,
                "rcx_request": req,
            },
            "style_raw": hexblock(style, 0x80),
            "style": {
                "u16_0": struct.unpack("<H", rd(style,2))[0],
                "u8_2": rd(style+2,1)[0],
                "u32_4": u32(style+4),
                "u32_8": u32(style+8),
                "u32_c": u32(style+0xc),
                "u64_10": u64(style+0x10),
                "f64_10": f64(style+0x10),
                "f32_20": f32(style+0x20),
                "f32_24": f32(style+0x24),
                "f32_28": f32(style+0x28),
                "f32_2c": f32(style+0x2c),
                "f32_30": f32(style+0x30),
                "f32_34": f32(style+0x34),
                "u32_38": u32(style+0x38),
                "u32_3c": u32(style+0x3c),
                "u32_40": u32(style+0x40),
                "u8_44": rd(style+0x44,1)[0],
                "u8_45": rd(style+0x45,1)[0],
                "u8_46": rd(style+0x46,1)[0],
                "u8_47": rd(style+0x47,1)[0],
                "u8_48": rd(style+0x48,1)[0],
                "u32_4c": u32(style+0x4c),
                "u32_58": u32(style+0x58),
                "u32_5c": u32(style+0x5c),
                "u32_60": u32(style+0x60),
                "u32_64": u32(style+0x64),
                "u8_68": rd(style+0x68,1)[0],
                "u8_6b": rd(style+0x6b,1)[0],
                "u8_6c": rd(style+0x6c,1)[0],
                "u8_6d": rd(style+0x6d,1)[0],
                "u32_70": u32(style+0x70),
            },
            "request_raw": hexblock(req, 0x30),
            "request": {
                "u32_0": u32(req),
                "f32_4": f32(req+4),
                "f32_8": f32(req+8),
                "f32_c": f32(req+0xc),
                "u32_10": u32(req+0x10),
                "u8_14": rd(req+0x14,1)[0],
                "f32_18": f32(req+0x18),
                "u64_20": u64(req+0x20),
                "u64_28": u64(req+0x28),
            },
            "seed_from_style_4c": u32(style+0x4c),
            "seed_state_after_gamma": ((u32(style+0x4c) & 0xffffffff) + 0x9e3779b97f4a7c15) & 0xffffffffffffffff,
            "roots_raw": hexblock(roots, 0x20),
        }
        print("BASS_ENTRY #%d seed4c=0x%x density=%g request+4c?=0x%x" %
              (seq, pending["seed_from_style_4c"], pending["style"]["f32_28"], pending["request"].get("u32_10",0)))
        return False

class Return(gdb.Breakpoint):
    def __init__(self):
        super().__init__("*0x%x" % (base + 0x8a9265))
    def stop(self):
        global pending
        if pending is None:
            return False
        outvec = pending["entry"]["rdi_outvec"]
        pending["after"] = {
            "events": vec_events(outvec + 0x68),
            "out_object_raw": hexblock(outvec, 0x90),
            "timestamp": time.time(),
            "globals": global_dump(),
        }
        out.write(json.dumps(pending, separators=(",", ":")) + "\n")
        out.flush()
        print("BASS_RETURN #%d events=%d bytes=%s" %
              (pending["seq"], len(pending["after"]["events"]["events"]), pending["after"]["events"]["bytes"]))
        pending = None
        if seq >= MAX_CALLS:
            gdb.execute("detach")
            gdb.execute("quit")
            return True
        return False

Engine()
Return()
gdb.execute("continue")
