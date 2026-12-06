# Riffer 4.1.0 — compact event materializer at 0x8bb620 (2026-12-06)

## Status

The earlier classification of 0x8bb620 as only a subdivision-position generator was incomplete.

Fresh static disassembly of the pristine 4.1.0 ELF closes an additional downstream stage: after generating, sorting and uniquing fractional positions, the same helper converts each surviving position into a compact native Note-On message.

## Verified call boundary

The track transform at 0x8bbaf80 calls 0x8bb620 with:

- RSI = rsp + 0x18: packed [start:u32, end:u32] request;
- EDX = byte [descriptor + 0x04]: the descriptor vertical-displacement/octave lane already structurally verified in the descriptor path;
- ECX = selected/clamped byte: a track/lookup value prepared immediately before the call.

The selected/clamped byte is preserved through 0x8bb620 and later passed to the MIDI message helper as its third semantic input.

## Stage 1 — subdivision positions

The existing model remains correct for the first stage:

- low 16 bits of start/end are quantized into the 0..127 cell domain;
- end is decremented before quantization;
- cells read subdivision counts from track + 0x14 + 4*step;
- counts are clamped to 8;
- counts below 2 emit nothing;
- emitted positions are step*100 + 100*i/N, i=1..N-1;
- only strict interior positions start < position < end survive.

The resulting double vector is sorted and deduplicated.

## Stage 2 — position-to-pitch normalization

For every surviving position:

1. the position is normalized relative to a context object rooted at the temporary transform object;
2. a base integer value and a scalar double are loaded from that context;
3. the normalized value is compared against a 16-entry threshold table at context + 0x18;
4. the first matching bucket is materialized as an integer 0..15.

The exact user-facing meaning of this 16-way table remains OPEN.

## Stage 3 — AMSequencer pitch/channel selectors

The compact materializer dispatches through the AMSequencer vtable at runtime vptr offset 0x1ff8330.

The RTTI/typeinfo name is 11AMSequencer.

### Slot +0x70 — MIDI pitch mapper

The concrete target is 0x8baa70.

Its exact local formula is:

pitch_out = clamp(0, 127, pitch_in + [track+0x1b20] + 12*[*(track+0x898)+0x8e1fe] - 24)

The helper called by this implementation at 0x860670 is a constant-zero return.

The input pitch is the ESI value loaded immediately before the virtual call. The virtual return becomes EDX for the final MIDI constructor.

### Slot +0x78 — MIDI channel lookup

The concrete target is 0x8bdd40.

Its exact local lookup is:

channel = u8([track+0x8a0] + 0x20*u8([track+0x08]) + 0xd8)

The virtual return becomes ESI for the final MIDI constructor.

The runtime probe captured 26 calls/returns for each slot, with zero pitch-formula mismatches. Current observed selector/channel mappings are consistent with MIDI channel numbering 1..16.

## Stage 4 — final Note-On materialization

Helper 0x7f8e60 is a compact 3-byte MIDI message constructor:

- status byte: 0x90 + channel_nibble, with the channel nibble derived from ESI and constrained to the low 4 bits;
- data byte 1: EDX & 0x7f;
- data byte 2: min(ECX, 0x7f).

At 0x8bbb6c..0x8bbb7a, 0x8bb620 supplies exactly those three values.

Therefore the export-side chain now closes as:

packed [start,end] -> fractional positions -> normalized 16-way bucket -> virtual pitch/channel selection -> MIDI Note-On bytes

## Confidence boundary

**VERIFIED STATIC**

- the packed input is [start,end];
- descriptor +0x04 enters 0x8bb620;
- the selected/clamped fourth argument is preserved and becomes the final velocity/data-byte-2 input;
- the first virtual return becomes the final MIDI data-byte-1 input;
- the second virtual return becomes the MIDI status low-nibble input;
- 0x7f8e60 constructs a 3-byte Note-On message with status family 0x90.

**CLOSED**

- vtable identity: AMSequencer;
- slot +0x70 concrete target and exact pitch-mapping formula;
- slot +0x78 concrete target and exact channel-table lookup;
- downstream mapping into the 3-byte MIDI Note-On constructor;
- live runtime parity for both virtual dispatches.

**STILL OPEN**

- exact meaning/source ownership of the 16 threshold values at context +0x18;
- broader multi-seed / multi-style parity;
- exact higher-level creation of the upstream [start,end] request.

This refinement supersedes the narrower wording that 0x8bb620 was only a subdivision-position generator.
