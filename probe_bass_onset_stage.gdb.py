#!/usr/bin/env python3
"""Runtime probe for Bass Hooks onset mutation.

Captures the same 16-byte event vector at:
  0x986b80 : entry to the mutation stage
  0x987510 : post-mutation vector entering the sort/commit stage

Addresses are verified runtime VAs for the shipped Riffer 4.1.0 binary.
"""
from __future__ import annotations

import gdb
import json
import os
import struct
import time

BINARY = "/home/kruzi/.local/opt/audiomodern/riffer4/Riffer 4"
PRE = 0x986B80
POST = 0x987510
OUT = os.environ.get("RIFFER_ONSET_OUT", "evidence/bass_onset_stage.jsonl")
MAX_ROWS = int(os.environ.get("RIFFER_ONSET_MAX", "10"))

gdb.execute("set pagination off")
gdb.execute("set confirm off")
gdb.execute("starti")

base = None
for line in gdb.execute("info proc mappings", to_string=True).splitlines():
    cols = line.split()
    if BINARY in line and len(cols) >= 5 and cols[3] in ("0x0", "0000000000000000"):
        base = int(cols[0], 16)
        break
if base is None:
    raise RuntimeError("could not determine PIE base")

rows: list[dict] = []
pending: dict | None = None

def rd(inf: gdb.Inferior, addr: int, n: int) -> bytes:
    return bytes(inf.read_memory(addr, n))

def u64(inf: gdb.Inferior, addr: int) -> int:
    return struct.unpack("<Q", rd(inf, addr, 8))[0]

def u32(inf: gdb.Inferior, addr: int) -> int:
    return struct.unpack("<I", rd(inf, addr, 4))[0]

def f64(inf: gdb.Inferior, addr: int) -> float:
    return struct.unpack("<d", rd(inf, addr, 8))[0]

def f32(inf: gdb.Inferior, addr: int) -> float:
    return struct.unpack("<f", rd(inf, addr, 4))[0]

def vec16(inf: gdb.Inferior, start_addr: int, end_addr: int) -> dict:
    begin = start_addr
    end = end_addr
    events = []
    if begin and end >= begin and end - begin <= 8192 and (end - begin) % 16 == 0:
        raw = rd(inf, begin, end - begin)
        for off in range(0, len(raw), 16):
            x = raw[off:off + 16]
            events.append({
                "offset": off,
                "onset": struct.unpack_from("<d", x, 0)[0],
                "u32_8": struct.unpack_from("<I", x, 8)[0],
                "u8_c": x[12],
                "u8_d": x[13],
                "raw": x.hex(),
            })
    return {
        "begin": begin,
        "end": end,
        "count": len(events),
        "bytes": end - begin if end >= begin else None,
        "events": events,
    }

def capture_vec(inf: gdb.Inferior, rsp: int) -> dict:
    begin = u64(inf, rsp + 0x10)
    end = u64(inf, rsp + 0x40)
    return vec16(inf, begin, end)

class PreBP(gdb.Breakpoint):
    def __init__(self) -> None:
        super().__init__(f"*0x{base + PRE:x}")
        self.silent = True

    def stop(self) -> bool:
        global pending
        inf = gdb.selected_inferior()
        rsp = int(gdb.parse_and_eval("$rsp"))
        pending = {
            "time": time.time(),
            "rsp": rsp,
            "seed32": u32(inf, rsp + 0x4c),
            "density": f64(inf, rsp + 0x378),
            "pre": capture_vec(inf, rsp),
        }
        print("BASS_ONSET_PRE seed=0x%08x density=%.6f n=%d" % (
            pending["seed32"], pending["density"], pending["pre"]["count"]))
        return False

class PostBP(gdb.Breakpoint):
    def __init__(self) -> None:
        super().__init__(f"*0x{base + POST:x}")
        self.silent = True

    def stop(self) -> bool:
        global pending
        if pending is None:
            return False
        inf = gdb.selected_inferior()
        rsp = int(gdb.parse_and_eval("$rsp"))
        pending["post"] = capture_vec(inf, rsp)
        rows.append(pending)
        print("BASS_ONSET_POST seed=0x%08x pre=%d post=%d" % (
            pending["seed32"], pending["pre"]["count"], pending["post"]["count"]))
        pending = None
        if len(rows) >= MAX_ROWS:
            os.makedirs(os.path.dirname(OUT) or ".", exist_ok=True)
            with open(OUT, "w", encoding="utf-8") as fh:
                for row in rows:
                    fh.write(json.dumps(row, separators=(",", ":")) + "\n")
            gdb.execute("detach")
            gdb.execute("quit")
            return True
        return False

PreBP()
PostBP()
gdb.execute("continue")
