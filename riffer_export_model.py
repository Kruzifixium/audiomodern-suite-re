"""Clean-room behavioral models for verified Riffer export-side primitives."""
from __future__ import annotations
import struct

def quantize_step(value: int) -> int:
    """Observed 0x8bb620 0..127 step-cell quantization."""
    raw = ((int(value) & 0xFFFF) >> 2) * 0x147B
    return min(raw >> 17, 127)

def enumerate_subdivision_positions(start: float, end: float,
                                    subdivision_counts: dict[int, int]) -> list[float]:
    """Observed strict-interior fractional positions from 0x8bb620."""
    start = float(start)
    end = float(end)
    if start >= end:
        return []
    lo = quantize_step(int(start))
    hi = quantize_step(int(end) - 1)
    if lo > hi:
        return []
    out: list[float] = []
    for step in range(lo, hi + 1):
        count = min(max(int(subdivision_counts.get(step, 0)), 0), 8)
        if count < 2:
            continue
        base = step * 100.0
        for i in range(1, count):
            pos = base + (100.0 * i / count)
            if pos > start and pos < end:
                out.append(pos)
    return sorted(set(out))

def encode_raw_midi_record(sample_position: int, payload: bytes) -> bytes:
    """Observed raw-record layout: uint32 position, uint16 length, payload."""
    if not 0 <= int(sample_position) <= 0xFFFFFFFF:
        raise ValueError("sample_position must fit uint32")
    if len(payload) > 0xFFFF:
        raise ValueError("payload too large for uint16 length")
    return struct.pack("<IH", int(sample_position), len(payload)) + bytes(payload)

def decode_raw_midi_record(record: bytes) -> tuple[int, bytes]:
    """Decode one complete observed raw MIDI record."""
    if len(record) < 6:
        raise ValueError("record shorter than 6-byte header")
    sample_position, payload_len = struct.unpack_from("<IH", record, 0)
    end = 6 + payload_len
    if len(record) != end:
        raise ValueError("record length does not match embedded payload length")
    return sample_position, bytes(record[6:end])
