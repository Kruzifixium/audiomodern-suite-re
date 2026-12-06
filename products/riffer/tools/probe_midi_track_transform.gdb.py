"""GDB probe for the native MIDI producer chain.

Tracks the verified export path:
    0x82f6f0 -> 0x8baf80 -> 0x8bb620 -> 0x7f6230

Per 0x8baf80 call, records the track object fields that feed timing/pitch/
velocity conversion. Per 0x8bb620 call, records the packed event input
and its call arguments. On 0x7f6230, records the MidiFile header fields.
No runtime behavior is modified; the optional RIFFER_MIDI_PROBE_QUIT_ON_WRITER
environment variable makes the probe stop after the first real native export.
"""

from __future__ import annotations

import gdb
import json
import os
import struct
import time

BINARY = "/home/kruzi/.local/opt/audiomodern/riffer4/Riffer 4"
OUT = os.environ.get("RIFFER_MIDI_PROBE_OUT", "midi_track_transform.jsonl")
QUIT_ON_WRITER = bool(os.environ.get("RIFFER_MIDI_PROBE_QUIT_ON_WRITER"))

gdb.execute("set pagination off")
gdb.execute("set confirm off")
gdb.execute("set disable-randomization on")
gdb.execute("starti")

base = None
for line in gdb.execute("info proc mappings", to_string=True).splitlines():
    cols = line.split()
    if BINARY in line and len(cols) >= 5 and cols[3] in ("0x0", "00000000000000000000"):
        base = int(cols[0], 16)
        break
assert base is not None

inf = gdb.selected_inferior()
out = open(OUT, "w")


def rv(name: str) -> int:
    return int(gdb.parse_and_eval("$" + name)) & 0xFFFFFFFFFFFFFFFF


def rd(addr: int, n: int) -> bytes:
    return bytes(inf.read_memory(addr, n))


def q(addr: int) -> int:
    return struct.unpack("<Q", rd(addr, 8))[0]


def u32(addr: int) -> int:
    return struct.unpack("<I", rd(addr, 4))[0]


def u16(addr: int) -> int:
    return struct.unpack("<H", rd(addr, 2))[0]


def u8(addr: int) -> int:
    return rd(addr, 1)[0]


def event_word(addr: int) -> dict:
    raw = rd(addr, 8)
    lo, hi = struct.unpack("<II", raw)
    return {"addr": hex(addr), "lo": lo, "hi": hi, "raw": raw.hex()}


def emit(row: dict) -> None:
    row["time"] = time.time()
    out.write(json.dumps(row, sort_keys=True) + "\n")
    out.flush()


class ChainBP(gdb.Breakpoint):
    def __init__(self, name: str, off: int):
        self.name = name
        self.off = off
        super().__init__("*0x%x" % (base + off), internal=True)
        self.silent = True

    def stop(self):
        row = {
            "event": self.name,
            "off": hex(self.off),
            "rdi": hex(rv("rdi")),
            "rsi": hex(rv("rsi")),
            "rdx": rv("rdx"),
            "rcx": rv("rcx"),
            "r8": rv("r8"),
            "r9": rv("r9"),
        }

        if self.name == "track_transform":
            track = rv("rdi")
            ctx = rv("rsi")
            row["track"] = hex(track)
            row["ctx"] = hex(ctx)
            row["track_fields"] = {
                "0x218": rd(track + 0x218, 0x40).hex(),
                "0x618": q(track + 0x618),
                "0x638": q(track + 0x638),
                "0x678": rd(track + 0x678, 0x40).hex(),
                "0x6b8": rd(track + 0x6b8, 0x20).hex(),
                "0x74d": u8(track + 0x74d),
                "0x74e": u8(track + 0x74e),
                "0x74f": u8(track + 0x74f),
                "0x7c8": rd(track + 0x7c8, 0x0a).hex(),
                "0x86e": u8(track + 0x86e),
                "0x898": q(track + 0x898),
            }

        elif self.name == "event_record":
            record = rv("rsi")
            row["record"] = event_word(record)
            row["record_plus_8"] = rd(record + 8, 8).hex()
            row["record_plus_10"] = rd(record + 0x10, 8).hex()

        elif self.name == "writer":
            midi = rv("rdi")
            row["midi"] = hex(midi)
            row["format"] = rv("rdx")
            row["track_count"] = u16(midi + 0x0c)
            row["division"] = u16(midi + 0x10)
            row["midi_head"] = rd(midi, 0x40).hex()
            if QUIT_ON_WRITER:
                emit(row)
                gdb.execute("quit 0")
                return False

        emit(row)
        return False


ChainBP("export_cb", 0x82F6F0)
ChainBP("track_transform", 0x8BAF80)
ChainBP("event_record", 0x8BB620)
ChainBP("writer", 0x7F6230)

gdb.events.exited.connect(lambda _event: out.close())
gdb.execute("continue")
