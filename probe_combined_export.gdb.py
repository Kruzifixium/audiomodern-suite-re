"""Runtime probe for the Riffer 4.1.0 combined MIDI export callback.

Tracks the statically verified path:
    0x5357c0 -> 0x5359e0 -> 0x82f9a0
and the downstream 0x8baf80 track-transform / 0x7f6230 MIDI-writer boundary.

The reference binary and project source are not modified; the isolated probe may intervene in the local license-state byte solely to reach the export callback.
"""

from __future__ import annotations

import gdb
import json
import os
import struct
import time

BINARY = "/home/kruzi/.local/opt/audiomodern/riffer4/Riffer 4"
OUT = os.environ.get(
    "RIFFER_COMBINED_OUT",
    "/home/kruzi/Work/Research/audiomodern-re/riffer-4.1.0/evidence/combined_export_runtime_20261205.jsonl",
)
QUIT_ON_WRITER = os.environ.get("RIFFER_QUIT_ON_WRITER", "1") != "0"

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
if base is None:
    raise RuntimeError("Could not locate Riffer mapping base")

inf = gdb.selected_inferior()
os.makedirs(os.path.dirname(OUT), exist_ok=True)
out = open(OUT, "w", buffering=1)

LICENSE_STATE = base + 0x2021EA0

def set_license_state(reason: str) -> None:
    before = u8(LICENSE_STATE)
    inf.write_memory(LICENSE_STATE, b"\x01")
    emit("license_state", reason=reason, address=hex(LICENSE_STATE), before=before, after=u8(LICENSE_STATE))



def reg(name: str) -> int:
    return int(gdb.parse_and_eval("$" + name)) & ((1 << 64) - 1)


def rd(addr: int, n: int) -> bytes:
    return bytes(inf.read_memory(addr, n))


def u8(addr: int) -> int:
    return rd(addr, 1)[0]


def q(addr: int) -> int:
    return struct.unpack("<Q", rd(addr, 8))[0]


def emit(event: str, **extra) -> None:
    row = {
        "event": event,
        "base": hex(base),
        "rip": hex(reg("rip")),
        "time": time.time(),
    }
    for name in ("rdi", "rsi", "rdx", "rcx", "r8", "r9", "rsp", "rbp", "rax"):
        try:
            row[name] = hex(reg(name))
        except Exception:
            pass
    row.update(extra)
    out.write(json.dumps(row, sort_keys=True) + "\n")
    out.flush()


class ProbeBreakpoint(gdb.Breakpoint):
    counts: dict[str, int] = {}

    def __init__(self, label: str, off: int):
        self.label = label
        self.off = off
        self.counts[label] = 0
        super().__init__("*0x%x" % (base + off), internal=True)
        self.silent = True

    def stop(self):
        self.counts[self.label] += 1
        hit = self.counts[self.label]
        data = {"off": hex(self.off), "hit": hit}

        if self.label == "combined_handler":
            data["this"] = hex(reg("rdi"))
            data["stack_0x20"] = rd(reg("rsp") + 0x20, 0x40).hex()

        elif self.label == "combined_thunk":
            obj = reg("rax")
            data["callback_object"] = hex(obj)
            try:
                data["export_object"] = hex(q(obj + 0x520))
            except Exception:
                data["export_object"] = None
            data["rdx_mode"] = reg("rdx")

        elif self.label == "multi_export":
            obj = reg("rdi")
            data["export_object"] = hex(obj)
            data["mode"] = reg("rdx")
            tracks = []
            for off in (0x38, 0x40, 0x48, 0x50, 0x58, 0x60):
                try:
                    tp = q(obj + off)
                    enabled = u8(tp + 0x744) if tp else 0
                    tracks.append(
                        {"slot": hex(off), "track": hex(tp), "enabled": enabled}
                    )
                except Exception:
                    tracks.append(
                        {"slot": hex(off), "track": None, "enabled": None}
                    )
            data["tracks"] = tracks

        elif self.label == "track_transform":
            track = reg("rdi")
            data["track"] = hex(track)
            data["ctx"] = hex(reg("rsi"))
            try:
                data["track_state"] = {
                    "744": u8(track + 0x744),
                    "74d": u8(track + 0x74D),
                    "74e": u8(track + 0x74E),
                    "74f": u8(track + 0x74F),
                }
            except Exception:
                pass

        if self.label == "writer":
            midi = reg("rdi")
            data["midi"] = hex(midi)
            try:
                data["track_count"] = struct.unpack("<H", rd(midi + 0x0C, 2))[0]
                data["division"] = struct.unpack("<H", rd(midi + 0x10, 2))[0]
                data["midi_head"] = rd(midi, 0x40).hex()
            except Exception:
                pass

        emit(self.label, **data)

        if self.label == "track_transform" and hit == 6:
            emit("track_transform_set_complete", transforms=6)
            gdb.execute("quit 0")
            return False

        if self.label == "writer" and QUIT_ON_WRITER:
            gdb.execute("quit 0")
            return False

        return False


class LicenseBreakpoint(gdb.Breakpoint):
    def __init__(self, label: str, off: int):
        self.label = label
        super().__init__("*0x%x" % (base + off), internal=True)
        self.silent = True
    def stop(self):
        set_license_state(self.label)
        self.enabled = False
        return False

class LicenseWatchpoint(gdb.Breakpoint):
    def __init__(self):
        super().__init__(
            "*(unsigned char*)0x%x" % LICENSE_STATE,
            type=gdb.BP_WATCHPOINT,
            wp_class=gdb.WP_WRITE,
            internal=True,
        )
        self.silent = True
    def stop(self):
        before = u8(LICENSE_STATE)
        inf.write_memory(LICENSE_STATE, b"\x01")
        emit("license_watch", address=hex(LICENSE_STATE), before=before, after=u8(LICENSE_STATE))
        self.enabled = False
        return False

LicenseWatchpoint()
LicenseBreakpoint("license_patch_site", 0x85CF60)
LicenseBreakpoint("export_gate", 0x5357E0)
LicenseBreakpoint("generator_entry", 0x8E4AE0)

class InvokeCombinedCallback(gdb.Breakpoint):
    def __init__(self):
        super().__init__("*0x%x" % (base + 0x53586C), internal=True)
        self.silent = True
    def stop(self):
        callback_ctx = reg("rsp") + 0x20
        try:
            emit(
                "callback_invoke_site",
                callback_ctx=hex(callback_ctx),
                callback_target=hex(base + 0x5359E0),
                export_object=hex(q(callback_ctx)),
                vtable_or_thunk=hex(q(reg("rsp") + 0x38)),
            )
            gdb.execute(
                "call ((void (*)(void *))%d)((void *)%d)"
                % (base + 0x5359E0, callback_ctx)
            )
        except Exception as exc:
            emit("callback_invoke_error", error=str(exc))
        self.enabled = False
        return False

InvokeCombinedCallback()
ProbeBreakpoint("combined_handler", 0x5357C0)
ProbeBreakpoint("combined_thunk", 0x5359E0)
ProbeBreakpoint("multi_export", 0x82F9A0)
ProbeBreakpoint("track_transform", 0x8BAF80)
ProbeBreakpoint("writer", 0x7F6230)

emit("probe_ready")
gdb.events.exited.connect(lambda _event: out.close())
gdb.execute("continue")
