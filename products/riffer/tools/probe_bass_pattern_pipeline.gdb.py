#!/usr/bin/env python3
"""Capture the Bass Hooks onset/pattern mutation stage (0x98547d -> 0x9854a5).

This probe is reconstructed from the previously committed CPython bytecode
under __pycache__. It records the actual runtime vector state before and after
the mutation/filter stage; it does not modify the reference engine.
"""
from __future__ import annotations

import gdb
import json
import os
import struct
import time

BINARY = "/home/kruzi/.local/opt/audiomodern/riffer4/Riffer 4"
H1 = 0x98547D
H2 = 0x9854A5
OUT = os.environ.get("RIFFER_PIPE_OUT", "evidence/bass_pattern_pipeline.jsonl")
MAX_ROWS = int(os.environ.get("RIFFER_PIPE_MAX", "8"))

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
if base is None:
    raise RuntimeError("no main mapping")

inf = gdb.selected_inferior()
rows = []
pending = None


def rd(addr: int, n: int) -> bytes:
    return bytes(inf.read_memory(addr, n))


def u64(addr: int) -> int:
    return struct.unpack("<Q", rd(addr, 8))[0]


def f64(addr: int) -> float:
    return struct.unpack("<d", rd(addr, 8))[0]


def u32(addr: int) -> int:
    return struct.unpack("<I", rd(addr, 4))[0]


def cstr(addr: int, n: int = 256) -> str | None:
    if not addr:
        return None
    try:
        return rd(addr, n).split(b"\\x00", 1)[0].decode("ascii", "replace")
    except Exception as exc:
        return f"<ERR:{exc}>"


def vec16(addr: int) -> dict:
    begin = u64(addr)
    end = u64(addr + 8)
    cap = u64(addr + 16)
    events = []
    if begin and end >= begin and end - begin <= 4096 and (end - begin) % 16 == 0:
        raw = rd(begin, end - begin)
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
        "cap": cap,
        "bytes": end - begin if end >= begin else None,
        "events": events,
    }


class Before(gdb.Breakpoint):
    def __init__(self) -> None:
        super().__init__(f"*0x{base + H1:x}")
        self.silent = True

    def stop(self) -> bool:
        global pending
        rsp = int(gdb.parse_and_eval("$rsp"))
        rec = u64(rsp + 0x348)
        pattern1 = cstr(u64(rec + 0x10))
        pattern2 = cstr(u64(rec + 0x18))
        grid_raw = rd(rsp + 0x150, 16)
        grid_f64 = struct.unpack("<dd", grid_raw)
        pending = {
            "capture_time": time.time(),
            "rsp": rsp,
            "profile": rec,
            "pattern1": pattern1,
            "pattern2": pattern2,
            "grid_raw": grid_raw.hex(),
            "grid_f64": grid_f64,
            "style_seed": u32(rsp + 0x4c),
            "vec1_pre": vec16(rsp + 0x5d0),
        }
        print("BASS_PIPE_PRE pattern1=%r pattern2=%r grid=%r v1=%d" % (
            pattern1,
            pattern2,
            grid_f64,
            len(pending["vec1_pre"]["events"]),
        ))
        return False


class After(gdb.Breakpoint):
    def __init__(self) -> None:
        super().__init__(f"*0x{base + H2:x}")
        self.silent = True

    def stop(self) -> bool:
        global pending
        if pending is None:
            return False

        rsp = int(gdb.parse_and_eval("$rsp"))
        pending["vec1_post"] = vec16(rsp + 0x5d0)
        pending["vec2_post"] = vec16(rsp + 0xe0)

        p1 = pending["pattern1"] or ""
        if not p1 or not any(ch in p1[0] for ch in "XOx"):
            pending = None
            return False

        os.makedirs(os.path.dirname(OUT) or ".", exist_ok=True)
        rows.append(pending)
        print("BASS_PIPE_POST pattern1=%r v1=%d v2=%d" % (
            p1,
            len(pending["vec1_post"]["events"]),
            len(pending["vec2_post"]["events"]),
        ))

        pending = None
        if len(rows) >= MAX_ROWS:
            with open(OUT, "w", encoding="utf-8") as fh:
                for row in rows:
                    fh.write(json.dumps(row, separators=(",", ":")) + "\n")
            gdb.execute("detach")
            gdb.execute("quit")
            return True
        return False


Before()
After()
gdb.execute("continue")
