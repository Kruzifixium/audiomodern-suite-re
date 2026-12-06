"""Runtime probe for Riffer track vtable slots +0x70/+0x78.

Reuses the known-good native export startup path and records the dynamic
vtable pointer plus the concrete function targets at the two slots immediately
before each virtual call, then records the returned EAX value immediately after
the call. Raw output belongs in the standalone evidence lab, not the canonical
clean-room repository.
"""

from __future__ import annotations

import gdb
import json
import os
import struct
import time

BINARY = "/home/kruzi/.local/opt/audiomodern/riffer4/Riffer 4"
LICENSE_STATE_OFF = 0x2021EA0
LICENSE_GATE_OFF = 0x5357E0
OUT = os.environ.get(
    "RIFFER_VTABLE_PROBE_OUT",
    "/home/kruzi/Work/Research/audiomodern-re/riffer-4.1.0/evidence/virtual_slot_runtime_20261206.jsonl",
)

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


def q(addr: int) -> int:
    return struct.unpack("<Q", bytes(inf.read_memory(addr, 8)))[0]


def emit(row: dict) -> None:
    row["time"] = time.time()
    out.write(json.dumps(row, sort_keys=True) + "\n")
    out.flush()


def u8(addr: int) -> int:
    return bytes(inf.read_memory(addr, 1))[0]


def set_license_state(reason: str) -> None:
    addr = base + LICENSE_STATE_OFF
    before = u8(addr)
    inf.write_memory(addr, b"\x01")
    after = u8(addr)
    emit(
        {
            "event": "license_state",
            "reason": reason,
            "address": hex(addr),
            "before": before,
            "after": after,
        }
    )


class LicenseGateBP(gdb.Breakpoint):
    def __init__(self):
        super().__init__("*0x%x" % (base + LICENSE_GATE_OFF), internal=True)
        self.silent = True

    def stop(self):
        # The real export/preset gate reads this byte immediately after the
        # breakpoint. Set it before the branch, then continue through the
        # original code unchanged.
        set_license_state("export_gate")
        self.enabled = False
        return False


class LicenseWatchpoint(gdb.Breakpoint):
    def __init__(self):
        super().__init__(
            "*(unsigned char*)0x%x" % (base + LICENSE_STATE_OFF),
            type=gdb.BP_WATCHPOINT,
            wp_class=gdb.WP_WRITE,
            internal=True,
        )
        self.silent = True

    def stop(self):
        addr = base + LICENSE_STATE_OFF
        before = u8(addr)
        inf.write_memory(addr, b"\x01")
        emit(
            {
                "event": "license_watch",
                "address": hex(addr),
                "before": before,
                "after": u8(addr),
            }
        )
        return False


# Set the live entitlement state before any post-start UI initialization.
# The async LD_PRELOAD shim was too late for the startup modal in some runs.
set_license_state("startup")
LicenseWatchpoint()
LicenseGateBP()


class ProbeBreakpoint(gdb.Breakpoint):
    def __init__(self, label: str, off: int):
        self.label = label
        self.off = off
        super().__init__("*0x%x" % (base + off), internal=True)
        self.silent = True

    def stop(self):
        emit({"event": self.label, "off": hex(self.off) if hasattr(self, "off") else None})
        return False


class InvokeCombinedCallback(gdb.Breakpoint):
    def __init__(self):
        super().__init__("*0x%x" % (base + 0x53586C), internal=True)
        self.silent = True

    def stop(self):
        callback_ctx = rv("rsp") + 0x20
        try:
            emit(
                {
                    "event": "callback_invoke_site",
                    "callback_ctx": hex(callback_ctx),
                    "callback_target": hex(base + 0x5359E0),
                    "export_object": hex(q(callback_ctx)),
                    "vtable_or_thunk": hex(q(rv("rsp") + 0x38)),
                }
            )
            gdb.execute(
                "call ((void (*)(void *))%d)((void *)%d)"
                % (base + 0x5359E0, callback_ctx)
            )
        except Exception as exc:
            emit({"event": "callback_invoke_error", "error": str(exc)})
        self.enabled = False
        return False


class InitExportCallbackBP(gdb.Breakpoint):
    def __init__(self):
        super().__init__("*0x%x" % (base + 0x5212C0), internal=True)
        self.silent = True

    def stop(self):
        ctx = rv("r15") + 0x2C8
        emit(
            {
                "event": "export_callback_context",
                "callback_object": hex(rv("r15")),
                "context_address": hex(ctx),
                "context_value": hex(q(ctx)),
            }
        )
        try:
            # The initialization above stores the actual export command
            # callback (0x5357c0) together with its real context pointer.
            # Invoke that same callback instead of guessing an X11 hitbox.
            gdb.execute(
                "call ((void (*)(void *))%d)((void *)%d)"
                % (base + 0x5357C0, ctx)
            )
            emit({"event": "export_callback_invoked"})
        except Exception as exc:
            emit({"event": "export_callback_invoke_error", "error": str(exc)})
        self.enabled = False
        return False


InvokeCombinedCallback()
InitExportCallbackBP()
ProbeBreakpoint("export_handler_alt", 0x5354F0)
ProbeBreakpoint("combined_handler", 0x5357C0)
ProbeBreakpoint("combined_thunk", 0x5359E0)
ProbeBreakpoint("multi_export", 0x82F9A0)


def slot_row(slot: int, phase: str) -> dict:
    track = rv("rbx")
    vptr = q(track)
    target = q(vptr + slot)
    source_898 = q(track + 0x898)
    source_8a0 = q(track + 0x8A0)
    track_selector = u8(track + 0x08)
    pitch_adjust = struct.unpack("<i", bytes(inf.read_memory(track + 0x1B20, 4)))[0]
    scale_byte = u8(source_898 + 0x8E1FE)
    channel_value = u8(source_8a0 + track_selector * 0x20 + 0xD8)
    row = {
        "event": "virtual_slot",
        "phase": phase,
        "slot": hex(slot),
        "track": hex(track),
        "vptr": hex(vptr),
        "vptr_offset": hex(vptr - base) if vptr >= base else None,
        "target": hex(target),
        "target_offset": hex(target - base) if target >= base else None,
        "rsi": hex(rv("rsi")),
        "rdx": rv("rdx"),
        "rcx": rv("rcx"),
        "source_898": hex(source_898),
        "source_8a0": hex(source_8a0),
        "track_selector": track_selector,
        "pitch_adjust": pitch_adjust,
        "scale_byte": scale_byte,
        "channel_value": channel_value,
        "time": time.time(),
    }
    return row


class SlotBP(gdb.Breakpoint):
    def __init__(self, phase: str, off: int, slot: int):
        self.phase = phase
        self.slot = slot
        super().__init__("*0x%x" % (base + off), internal=True)
        self.silent = True

    def stop(self):
        row = slot_row(self.slot, self.phase)
        if self.phase.endswith("_return"):
            row["eax"] = rv("rax") & 0xFFFFFFFF
        emit(row)
        return False


SlotBP("slot70_call", 0x8BBA3D, 0x70)
SlotBP("slot70_return", 0x8BBA40, 0x70)
SlotBP("slot78_call", 0x8BBB69, 0x78)
SlotBP("slot78_return", 0x8BBB6C, 0x78)

gdb.events.exited.connect(lambda _event: out.close())
gdb.execute("continue")
