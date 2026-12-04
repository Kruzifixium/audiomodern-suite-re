"""GDB probe: generator config per generation, for mapping UI controls to fields.

Same harness as probe_event_shaper.gdb.py (own Riffer under GDB on a private
Xvfb display). Before each INSTANT press the driver writes a label (the UI
action just performed) into $RIFFER_PROBE_LABEL; every generation records

  raw  : config at 0x8e4ae0 entry (RDX), 0x80 bytes (the caller 0x8a8c64 has
         already built it from the style object and run 0x8e4960 on it)
  norm : normalized config at the first 0x8e6250 call (RSI), 0x78 bytes

and every call of the style-object constructor 0x8a7dc0 records the style
name and the processor fields it reads (key +0x8a9, scale +0x8aa, note range
+0x910, loop start/end +0x74d/+0x74e), so a one-control-at-a-time diff names
the field behind each control.
"""
import gdb, json, os, struct

BINARY = "/home/kruzi/.local/opt/audiomodern/riffer4/Riffer 4"
OUT = os.environ.get("RIFFER_PROBE_OUT", "ui_config.jsonl")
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
state = {"gen": 0, "cur": None}


def rd(addr, n):
    return bytes(inf.read_memory(addr, n))


def reg(r):
    return int(gdb.parse_and_eval("$" + r)) & 0xFFFFFFFFFFFFFFFF


def flush():
    if state["cur"]:
        out.write(json.dumps(state["cur"]) + "\n")
        out.flush()
        state["cur"] = None


class Gen(gdb.Breakpoint):
    def stop(self):
        flush()
        state["gen"] += 1
        label = open(LABEL).read().strip() if LABEL and os.path.exists(LABEL) else ""
        state["cur"] = {"gen": state["gen"], "label": label,
                        "raw": rd(reg("rdx"), 0x80).hex(), "norm": None, "steps": 0}
        return False


class Desc(gdb.Breakpoint):
    def stop(self):
        c = state["cur"]
        if c is not None:
            c["steps"] += 1
            if c["norm"] is None:
                c["norm"] = rd(reg("rsi"), 0x78).hex()
        return False


class Style(gdb.Breakpoint):
    """0x8a7dc0(out, proc, style_name): style object constructor."""
    def stop(self):
        flush()
        proc, name = reg("rsi"), reg("rdx")
        ptr = struct.unpack("<Q", rd(name, 8))[0]  # juce::String: one pointer to UTF-8 text
        lo, hi = struct.unpack("<ii", rd(proc + 0x910, 8))
        rec = {"style_call": struct.unpack("<Q", rd(reg("rsp"), 8))[0] - base,
               "style": rd(ptr, 64).split(b"\0")[0].decode("utf-8", "replace"),
               "key": rd(proc + 0x8A9, 1)[0], "scale": struct.unpack("<H", rd(proc + 0x8AA, 2))[0],
               "range": [lo, hi], "loop": list(rd(proc + 0x74D, 2)),
               "label": open(LABEL).read().strip() if LABEL and os.path.exists(LABEL) else ""}
        out.write(json.dumps(rec) + "\n")
        out.flush()
        return False


Style("*0x%x" % (base + 0x8A7DC0))
Gen("*0x%x" % (base + 0x8E4AE0))
Desc("*0x%x" % (base + 0x8E6250))
gdb.events.exited.connect(lambda e: (flush(), out.close()))
gdb.execute("continue")
