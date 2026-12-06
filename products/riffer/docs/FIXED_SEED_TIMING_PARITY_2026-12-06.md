# Riffer 4.1.0 — fixed-seed MIDI timing parity (2026-12-06)

## Status

The fixed-seed producer path already has runtime end-to-end timing parity
between the internal 0x8bb620 packed event records and the native MIDI
Note-On/Note-Off stream.

The canonical regression is products/riffer/tests/test_fixed_seed_event_timing.py.

## Verified result

For the captured fixed-seed run:

- 22 packed 0x8bb620 records were captured.
- 22 native MIDI note pairs were decoded.
- Native start tick = packed start * 12/5.
- Native note duration = packed duration * 12/5.
- Sorted start/duration tuples match exactly.
- The native artifact and clean-room writer parity are independently verified.

Thus the final note-off timing conversion is VERIFIED for this fixed-seed
reference-process path.

## Still open

This does not prove universal parity across every generator seed, style, profile,
or unusual timing configuration.

The upstream timing representation itself is now closed further than this fixed-
seed receipt alone: direct runtime capture shows the native compact record's
+0x00/+0x02 fields are copied into the 0x8bb620 packed [start,end] request as
start and start+duration.

The remaining exactness work is:

1. broader multi-seed / multi-style native timing and serializer coverage;
2. semantic decoding of non-timing compact record fields, especially +0x04/+0x05.
