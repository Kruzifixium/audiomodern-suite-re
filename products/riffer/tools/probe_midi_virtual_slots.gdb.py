"""Runtime probe for Riffer's compact MIDI-export boundary.

Reuses the known-good native export startup path and records:
- AMSequencer vtable identity and concrete +0x70/+0x78 targets;
- returned pitch/channel values;
- compact 0x8bb620 request fields;
- the zeroed threshold scratch region;
- the pre-pack/post-pack compact-record timing boundary.

Raw output belongs in the standalone evidence lab, not the canonical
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


def i16(addr: int) -> int:
    return struct.unpack("<h", bytes(inf.read_memory(addr, 2)))[0]


def u16(addr: int) -> int:
    return struct.unpack("<H", bytes(inf.read_memory(addr, 2)))[0]


def u32(addr: int) -> int:
    return struct.unpack("<I", bytes(inf.read_memory(addr, 4)))[0]


def d64(addr: int) -> float:
    return struct.unpack("<d", bytes(inf.read_memory(addr, 8)))[0]


def xmm0_double() -> float:
    return float(gdb.parse_and_eval("$xmm0.v2_double[0]"))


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
class CompactEntryBP(gdb.Breakpoint):
    def __init__(self):
        super().__init__("*0x%x" % (base + 0x8BB620), internal=True)
        self.silent = True

    def stop(self):
        packed = rv("rsi")
        context = rv("rdi")
        track = q(context)
        emit(
            {
                "event": "compact_entry",
                "track": hex(track),
                "context": hex(context),
                "packed_ptr": hex(packed),
                "packed_start_u32": u32(packed),
                "packed_end_u32": u32(packed + 4),
                "descriptor_arg_edx": rv("rdx"),
                "selected_arg_ecx": rv("rcx"),
                "track_074c": u8(track + 0x74C),
                "track_074d": u8(track + 0x74D),
                "track_074e": u8(track + 0x74E),
                "track_074f": u8(track + 0x74F),
                "track_7cc": u32(track + 0x7CC),
                "track_7d0": u8(track + 0x7D0),
                "track_7d1": u8(track + 0x7D1),
                "track_86e": u8(track + 0x86E),
                "track_8e1e8": u32(q(track + 0x898) + 0x8E1E8),
                "track_8e1fe": u8(q(track + 0x898) + 0x8E1FE),
            }
        )
        return False


class PrePackBP(gdb.Breakpoint):
    def __init__(self):
        super().__init__("*0x%x" % (base + 0x8BB2CD), internal=True)
        self.silent = True

    def stop(self):
        record = rv("r12")
        track = rv("r15")
        emit(
            {
                "event": "pre_pack",
                "record": hex(record),
                "track": hex(track),
                "record_raw": bytes(inf.read_memory(record, 8)).hex(),
                "record_start_u16": u16(record),
                "record_span_u16": u16(record + 2),
                "record_descriptor_04": u8(record + 4),
                "record_active_05": u8(record + 5),
                "step_index": rv("rbp"),
                "pre_r13": rv("r13") & 0xFFFFFFFF,
                "pre_r14": rv("r14") & 0xFFFFFFFF,
                "track_074c": u8(track + 0x74C),
                "track_8e1e8": u32(q(track + 0x898) + 0x8E1E8),
            }
        )
        return False


class PostPackBP(gdb.Breakpoint):
    def __init__(self):
        super().__init__("*0x%x" % (base + 0x8BB446), internal=True)
        self.silent = True

    def stop(self):
        record = rv("r12")
        packed = rv("rax")
        emit(
            {
                "event": "post_pack",
                "record": hex(record),
                "track": hex(rv("r15")),
                "packed": hex(packed),
                "packed_start_u32": packed & 0xFFFFFFFF,
                "packed_end_u32": (packed >> 32) & 0xFFFFFFFF,
                "packed_raw": packed.to_bytes(8, "little").hex(),
                "low_from_r14": rv("r14") & 0xFFFFFFFF,
                "high_from_r13": rv("r13") & 0xFFFFFFFF,
            }
        )
        return False


CompactEntryBP()
PrePackBP()
PostPackBP()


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
    if phase == "slot70_call":
        sequencer_ctx = rv("r13")
        threshold_ptr = q(sequencer_ctx + 0x18)
        row["sequencer_ctx"] = hex(sequencer_ctx)
        row["threshold_ptr"] = hex(threshold_ptr)
        row["thresholds"] = [d64(threshold_ptr + 8 * i) for i in range(16)]
        row["normalized_value"] = xmm0_double()
        row["r13_0"] = hex(q(sequencer_ctx))
        row["r13_8"] = hex(q(sequencer_ctx + 8))
        row["r13_10"] = hex(q(sequencer_ctx + 0x10))
        row["r13_18"] = hex(q(sequencer_ctx + 0x18))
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
