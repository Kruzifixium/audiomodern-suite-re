# Riffer 4.1.0 — AMSequencer virtual slots +0x70 / +0x78 (2026-12-06)

## Status

The previously open semantics of the two virtual selectors at the downstream 0x8bb620 event-materializer boundary are now closed to the level supported by static disassembly plus live runtime evidence.

The live reference process was driven through the real native export callback path:

0x5357c0 -> 0x5359e0 -> 0x82f9a0 -> 0x8baf80 -> 0x8bb620

The runtime probe reached the actual AMSequencer virtual dispatch rather than guessing an X11 export hitbox.

## Concrete class identity

The vtable address point observed at runtime is:

- vtable address point: 0x1ff8330
- runtime vptr: base + 0x1ff8330
- RTTI/typeinfo name: 11AMSequencer

The constructor at 0x8991c0 writes 0x1ff8330 into the object vptr at [this]. The typeinfo object at 0x1ff8600 points to the string 11AMSequencer.

Observed virtual entries:

| Slot | Target | Runtime meaning |
|---:|---:|---|
| +0x70 | 0x8baa70 | MIDI pitch mapper |
| +0x78 | 0x8bdd40 | MIDI channel lookup/selector |

## Slot +0x70 — pitch mapper

Static disassembly of 0x8baa70 gives:

1. copy input ESI to an integer accumulator;
2. call 0x860670, which is a constant-zero helper;
3. add track + 0x1b20;
4. read byte [track + 0x898 + 0x8e1fe];
5. multiply that byte by 3, then the intermediate by 4, yielding 12 * scale_byte;
6. subtract 24;
7. clamp the final value to MIDI range 0..127.

Exact local formula:

pitch_out = clamp(0, 127, pitch_in + [track+0x1b20] + 12*[*(track+0x898)+0x8e1fe] - 24)

At the 0x8bb620 call site, the pitch input is loaded into ESI from the saved compact-event state.

### Runtime parity

The 2026-12-06 live probe captured:

- 26 calls;
- 26 returns;
- 0 formula mismatches;
- observed vtable target exactly base + 0x8baa70.

The current capture included pitch-adjust and scale-byte source fields. For example, with scale_byte = 2 and pitch_adjust = 0, input 51 returned 51, input 48 returned 48 and input 36 returned 36, exactly as predicted.

The mapper therefore has a precise behavioral description even though the higher-level UI/domain names of +0x1b20 and +0x8e1fe remain intentionally neutral.

## Slot +0x78 — MIDI channel lookup/selector

Static disassembly of 0x8bdd40 is:

- load table base from [track + 0x8a0];
- read an 8-bit selector from [track + 0x08];
- multiply that selector by 0x20;
- read one byte at table offset +0xd8.

Exact behavioral form:

channel = u8([track+0x8a0] + 0x20*u8([track+0x08]) + 0xd8)

The function does not consume its incoming ESI/RDX values.

### Runtime parity

The 2026-12-06 live probe captured 26 calls and 26 returns.

Observed selector/channel pairs included:

- selector 0 -> channel 1
- selector 2 -> channel 3
- selector 3 -> channel 4
- selector 4 -> channel 5
- selector 5 -> channel 6

The static conclusion is the table lookup above, not a universal assumption that the table must always equal selector+1.

## Final MIDI Note-On constructor

At 0x8bbb69, the result of slot +0x78 becomes ESI and the result of slot +0x70 becomes EDX.

The preserved original compact-event byte becomes ECX.

Helper 0x7f8e60 performs:

- channel/status: min(ESI,16)-1 | 0x90, with 0x90 retained for non-positive channel input;
- pitch byte: EDX & 0x7f;
- data byte 2: min(ECX,0x7f).

Thus:

AMSequencer pitch mapper -> AMSequencer channel lookup -> 0x7f8e60 -> 3-byte MIDI Note-On

For ordinary channel values 1..16 this is exactly MIDI status 0x90..0x9f.

## Runtime unlock / probe path

The reference binary's experimental 0x85cf60 patch does not maintain the live entitlement byte during initialization.

The Suite probe therefore performs an isolated in-process state intervention before post-start UI initialization:

- active license state: base + 0x2021ea0
- immediate startup state write: 0 -> 1
- watchpoint reasserts 1 if startup code clears the field
- export gate 0x5357e0 reasserts 1 before its branch

This eliminates the false-positive "Unlock Riffer" startup modal in the RE harness.

The probe then invokes the actual export callback context constructed by Riffer startup rather than relying on fragile GUI coordinates.

## Evidence receipt

External raw evidence remains in the standalone research checkout.

Base virtual-selector capture:

/home/kruzi/Work/Research/audiomodern-re/riffer-4.1.0/evidence/virtual_slot_runtime_20261206.jsonl

- 111 JSONL rows
- SHA-256: 349d08e8ed32d92fe858c92c9c4abe637207716e66643e3617cbc6e12110db3f
- 26 slot +0x70 calls/returns
- 26 slot +0x78 calls/returns

Deep threshold capture:

/home/kruzi/Work/Research/audiomodern-re/riffer-4.1.0/evidence/virtual_slot_runtime_deep2_20261206.jsonl

- 102 JSONL rows
- SHA-256: 8825fe02ae9a89c337f813681d24fab78f0109f78c6680552e88f0d1cc6658cc
- 15 slot +0x70 calls with all sixteen threshold doubles equal to 0.0

Compact pack capture:

/home/kruzi/Work/Research/audiomodern-re/riffer-4.1.0/evidence/virtual_slot_runtime_pack2_20261206.jsonl

- 275 JSONL rows
- SHA-256: 35665b24353e6b30ccc1ca6c4fbcc7d470611849ddb51f7be6fd696ca4e6fe90
- 18 paired pre-pack/post-pack records
- exact record +0x00/+0x02 -> packed start/end mapping

## Confidence boundary

CLOSED

- vtable identity: AMSequencer;
- slot +0x70 target and exact pitch formula;
- slot +0x78 target and exact channel-table lookup;
- downstream mapping into the 3-byte MIDI Note-On constructor;
- live runtime parity for the two virtual dispatches;
- the sixteen-entry threshold region as zero-initialized export scratch with effective bucket 0;
- exact compact-record +0x00/+0x02 -> packed [start,end] export contract.

STILL OPEN

- product/UI semantic names for the internal pitch-adjust and scale-byte fields;
- broader multi-seed/multi-style parity;
- higher-level meaning of compact-record +0x04 and remaining generator/profile semantic names.
