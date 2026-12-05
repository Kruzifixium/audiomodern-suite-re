"""Clean-room Standard MIDI File writer matching the verified Riffer/JUCE path.

The implementation mirrors only behavior independently established from the
reference binary: big-endian MThd/MTrk chunks, delta-time VLQ encoding, the
reference timestamp-to-tick conversion trick, verbatim MIDI payload emission,
and conditional EOT insertion.
"""

from __future__ import annotations

from dataclasses import dataclass
import math
import struct
from typing import Iterable, Sequence


TIMESTAMP_ROUNDING_OFFSET = float(1 << 52)


@dataclass(frozen=True)
class MidiEvent:
    timestamp: float
    payload: bytes


def timestamp_to_tick(timestamp: float) -> int:
    """Match the writer's +2^52 / low-32-bit integer conversion.

    The reference adds 2^52 to the event timestamp in double precision,
    transfers the raw IEEE-754 bits to an integer register, and consumes the
    low 32 bits. For timestamps in the supported MIDI-file range this is the
    same nearest-even rounding behavior as the floating-point trick.
    """
    value = float(timestamp)
    if not math.isfinite(value):
        raise ValueError(f"non-finite MIDI timestamp: {timestamp!r}")
    return int(value + TIMESTAMP_ROUNDING_OFFSET) & 0xFFFFFFFF


def encode_vlq(value: int) -> bytes:
    """Encode a non-negative MIDI variable-length quantity."""
    if not 0 <= value <= 0x0FFFFFFF:
        raise ValueError(f"VLQ value out of range: {value}")
    out = bytearray((value & 0x7F,))
    value >>= 7
    while value:
        out.append((value & 0x7F) | 0x80)
        value >>= 7
    out.reverse()
    return bytes(out)


def _track_bytes(events: Sequence[MidiEvent]) -> bytes:
    buf = bytearray()
    previous_tick = 0
    has_eot = False

    for event in events:
        payload = bytes(event.payload)
        if not payload:
            raise ValueError("MIDI event payload must not be empty")

        tick = timestamp_to_tick(event.timestamp)
        delta = tick - previous_tick
        if delta < 0:
            delta = 0
        buf.extend(encode_vlq(delta))
        buf.extend(payload)

        if len(payload) >= 2 and payload[0] == 0xFF and payload[1] == 0x2F:
            has_eot = True
        previous_tick = tick

    if not has_eot:
        buf.extend(b"\x00\xff\x2f\x00")

    return bytes(buf)


def serialize_midi(
    format_type: int,
    division: int,
    tracks: Iterable[Sequence[MidiEvent]],
) -> bytes:
    """Serialize a Standard MIDI File using the verified native writer contract."""
    if not 0 <= format_type <= 0xFFFF:
        raise ValueError(f"invalid MIDI format: {format_type}")
    if not 0 <= division <= 0xFFFF:
        raise ValueError(f"invalid MIDI division: {division}")

    encoded_tracks = [_track_bytes(tuple(track)) for track in tracks]
    header = b"MThd" + struct.pack(">IHHH", 6, format_type, len(encoded_tracks), division)

    chunks = bytearray(header)
    for data in encoded_tracks:
        chunks.extend(b"MTrk")
        chunks.extend(struct.pack(">I", len(data)))
        chunks.extend(data)
    return bytes(chunks)
