# Riffer 4.1.0 — Deep Clean-Room RE Baseline

Reference binary:
- Version: Riffer 4.1.0
- Linux ELF: `/home/kruzi/.local/opt/audiomodern/riffer4/Riffer 4`
- Research copy: `ghidra/Riffer-4.1.0`
- SHA-256: `56a0f649f4198304ec92bb603d24991a40480583c0ff24f727bf6956fc891f79`
- Build ID: `96d35eff65b2a8a0b34260fd54fdcd32a7133caa`

## Verified architecture

### RTTI / interface
- RTTI string: `N14MidiRiffEngine14IRiffAlgorithmE`
- RTTI string: `N14MidiRiffEngine22StepSequencerAlgorithmE`
- Typeinfo relationship: `StepSequencerAlgorithm : IRiffAlgorithm`
- StepSequencer vtable has 5 relevant slots after RTTI:
  - `0x8e4aa0` destructor/no-op
  - `0x8e4ab0` deleting destructor
  - `0x8e4ac0` returns `StepSequencer`
  - `0x8e4ad0` returns zero
  - `0x8e4ae0` generator implementation

### Generator pipeline
`0x8e4ae0` copies the generation config from the caller object, normalizes it through `0x8e4960`, initializes an MT19937 state, creates a pitch/MIDI candidate vector via `0x8e4f00`, selects an algorithm profile through `0x8e5220`, derives a step-count/subdivision parameter, and calls the major step/pattern helpers `0x8e57e0`, `0x8e6250`, and `0x8e7290`.

### RNG
`0x8e47a0` is the generator's random-number primitive.
Evidence:
- state index at object offset `+0x1380`
- state length `0x270 = 624`
- twist recurrence constants and masking match MT19937:
  - seed initialization multiplier `0x6c078965`
  - twist constant `0x9908b0df`
  - temper masks `0x9d2c5680` and `0xefc60000`
- the generator consumes this state repeatedly for bounded integer and normalized floating-point random values.

### Algorithm/profile factory
The factory at `0x8e5220` dispatches 8 internal algorithm/profile IDs. The factory itself is proven to branch on a small integer in the range `1..8`; values outside that range take a separate default-profile path at `0x8e56fc`.

The factory jump-table destinations are:
- input ID 1 → `0x8e524b`
- input ID 2 → `0x8e5520`
- input ID 3 → `0x8e5356`
- input ID 4 → `0x8e53ec`
- input ID 5 → `0x8e52e1`
- input ID 6 → `0x8e55d0`
- input ID 7 → `0x8e5666`
- input ID 8 → `0x8e5482`

The visible style-string mapper at `0x8a7b20` is now closed. It returns these IDs:
- Pulse → 0
- Hook / Hook Riffs → 1
- Guitar Hybrid → 2
- Lead Arps → 3
- Bass Hooks → 4
- Bass → 5
- Neon Drive → 6
- Rubycon Loop → 7

Those IDs feed a separate style-config dispatch table at `0xa5d48c`:
- 0 → `0x8a816f`
- 1 → `0x8a81dd`
- 2 → `0x8a809c`
- 3 → `0x8a811a`
- 4 → `0x8a8047`
- 5 → `0x8a822f`
- 6 → `0x8a800a`
- 7 → `0x8a800a`

The shared `0x8a800a` block explicitly checks the original style ID and applies an additional parameter when it is `6`, which separates Neon Drive from Rubycon Loop even though they share the same structural default block. The manual's visible `Hybrid` card follows a separate content-selection path and is not represented by this string mapper; it is therefore intentionally not forced into one of the numeric IDs.

The generator factory `0x8e5220` remains a separate internal profile factory whose input is 1-based (1..8) after decrementing the supplied value. The normal visible-style config path does **not** write 1..8 into `config+0x58`: it writes event/profile type encodings 94 (`0x5e`) or 96 (`0x60`), so the factory normally follows its explicit default/profile path at `0x8e56fc`. The 1..8 factory cases are therefore an internal profile-family layer, not a direct visible-style enum.

Visible style config branch evidence:
- Pulse writes `+0x2c/+0x3c/+0x4c` preset float/double groups and type 94.
- Hook writes `+0x2c=0.85/0.78`-style parameters and type 96.
- Guitar writes `+0x2c=0.76/0.34`-style parameters and type 96.
- Lead Arps writes `+0x2c=0.74/0.45`-style parameters and type 94.
- Bass Hooks writes `+0x2c=0.74/0.28`-style parameters and type 94.
- Neon Drive and Rubycon Loop share the structural default branch but ID 6 applies an additional parameter; both use the same event/profile type family.

The exact semantic names of every float field are intentionally not guessed. Their storage and value families are verified; mapping each field to UI labels remains an empirical task.

### Runtime profile probes
The live generator input at `config+0x58` was experimentally overridden with values 1, 2, 4, 6, 7 and 8. The factory received the corresponding IDs and produced distinct pre-dispatch states. These probes are useful only for the internal factory itself; they are not evidence that visible styles use those IDs.

### Note/value mode path
The note/value path at `0x8e7290` is now partially closed:
- candidate input range is `high-low` from `[rdi+0xc]-[rdi+0x8]`
- mode `[rdi+0x10]` selects exactly four scaling constants through table `0xa5e6a4`
- mode 0 → `0.28`
- mode 1 → `0.52`
- mode 2 → `0.58`
- mode 3 → `0.62`
  (corrected 2026-12-03: decoding table `0xa5e6a4` gives mode 1 → `0x8e731a` → `0xa5d3e8` = 0.52 and mode 3 → `0x8e7307` → `0xa5d3d8` = 0.62; the earlier listing had 1 and 3 swapped — test `test_mode_jump_table_resolves_mode_to_multiplier`)
- modes outside 0..3 use an integer half-range fallback
- the scaled integer offset is added to a selected MIDI candidate and then clamped to the configured low/high range
- the same function then shapes onset, duration and velocity and writes the `0x30` event record(s); see **Event shaper `0x8e7290`** below.
- correction: `0.74/0.76/0.78` are visible-style density presets (`+0x2c`, style-config layer) and `0.58` is the mode-2 pitch multiplier; none of them is used by duration/velocity shaping. `1.08` and `1.35` are gate caps (duration), not velocity constants.

### Random parameter shaper 0x8e9550
This helper is now characterized at the algorithmic level:
- starts from an integer index multiplied by profile double +0x20
- when spread +0x50 is positive, applies a linear factor of 1 + 0.5 * spread
- when the second mode +0x54 is active, uses logarithmic transforms (logl) to sample a non-linear distribution
- obtains the random input from the same MT19937 primitive 0x8e47a0
- maps the generated random value through normalized double constants around 1.0 and clamps the result back to a non-negative range
- the helper therefore explains the binary evidence for Riffers non-uniform parameter randomization rather than simple uniform noise

Refined 2026-12-03 (static + runtime): `0x8e9550(cfg, stepIndex, rng)` returns only the **onset** in beats:
`t = step * cfg[+0x20]`; if `cfg[+0x50] > 0` (swing) and the step index is odd, `t += cfg[+0x20] * cfg[+0x50] * 0.5`; if `cfg[+0x54] > 0` (humanize), `t += U(-h, +h)` from `generate_canonical<double>` on MT19937; finally `t = max(t, 0)`. Its return is used solely as the onset base of event `+0x08`; it does not touch duration or velocity.

Verified constants:
- 0x9ea1e0 = double 0.5
- 0x9ea1b8 = double 1.0
- 0x9ea014 = float 2.0
- 0x9ea3a0 = four 0x80000000 negative-zero masks

### Config normalization
`0x8e4960` clamps MIDI-like integer bounds to `0..127`, enforces ordered low/high values, clamps several floating-point fields, and normalizes additional parameter ranges before generation.

### Pitch candidate preparation
`0x8e4f00` builds a unique integer candidate vector:
- MIDI-like values are constrained to `0..127`
- candidate pitch classes are normalized before candidate creation
- duplicates are explicitly rejected
- the result is dynamically stored as a `std::vector<int>`-like structure

Correction (2026-12-06): the earlier interpretation of `0x8e7b30` as an event/variant-object factory was wrong. The pristine 4.1.0 disassembly shows a selector-controlled factory of contiguous 32-bit integer arrays, consumed immediately by the note-value path as pitch-candidate offsets. See the suite repository research state for the extracted selector table and evidence. The complete runtime pitch formula remains open.

### Step/pattern layer
`0x8e57e0` operates on a dynamically allocated 64-bit bitset:
- one bit per generated step
- 64-step word addressing
- deterministic allocation/zeroing
- a style/profile pattern is established first and repeated across the requested step domain
- active-step count is divided by the effective step count to obtain current density
- target density is clamped to `0.04..0.96`
- target density is read from the normalized style-config density field (`+0x2c`) plus the generation delta
- profile scaling is:
  `((1 - config[0x30]) * 0.4) + (config[0x34] * 0.26) + 0.5`
- thinning probability has the form:
  `clamp(0.05 * config[0x34] + (currentDensity - targetDensity) * scale, 0, 1)`
  for non-protected steps
- steps divisible by 4 are explicitly skipped by the thinning branch, protecting downbeats
- adding probability has the form:
  `clamp(0.04 * config[0x34] + factor * max(targetDensity - currentDensity, 0) * scale, 0, 1)`
  where the factor is `0.5` on downbeats and `0.8 + 0.4 * config[0x04]` on non-downbeats
- both branches use the same MT19937-derived normalized random source
- the random source uses a logarithmic/non-uniform transform before the final comparison
- a late post-pass checks that a usable pattern remains when the profile enables that behavior

Verified global constants:
- `0.04` target-density floor
- `0.96` target-density ceiling
- `0.05` thinning base
- `0.04` adding base
- `0.5` downbeat add factor
- `0.8` non-downbeat add base
- `0.4` profile scale contribution
- `0.26` profile scale contribution

Visible style density presets independently observed in the style-config layer:
- Pulse: density-like `0.70`, companion parameter `0.20`, profile `0.85/0.14` group
- Hook: `0.78`, companion `0.32`, profile `0.85/0.78`
- Guitar Hybrid: `0.76`, companion `0.34`
- Lead Arps: `0.74`, companion `0.45`
- Bass Hooks: `0.74`, companion `0.28`

The exact UI semantic names of every companion field remain deliberately unguessed, but their numerical role in the density algorithm is now closed.

### Parameter randomization
The generator and its helpers repeatedly produce normalized random floating-point values and use logarithmic interpolation before storing output values. Confirmed parameter families from binary strings and code:
- Pitch
- Duration
- Velocity
- Density
- Bend

UI strings additionally confirm:
- Smart Randomization
- Random seed display
- Randomize Pitch/Duration/Velocity/Density/Bend
- Fill empty 16th-note steps with root ghost notes
- Lock pitch range

## Style-selection pipeline — 2026-12-03

The visible **Pick a Style** UI is confirmed in the live standalone runtime. The current Riffer 4.1.0 build exposes eight visible entries:
- Pulse
- Hook Riffs
- Guitar Hybrid
- Lead Arps
- Bass Hooks
- Neon Drive
- Rubycon Loop
- Hybrid

The binary contains a dedicated visible-style mapper at 0x8a7b20. Its explicit string branches return:
- Pulse → 0
- Hook → 1
- Guitar → 2
- Lead Arps → 3
- Bass Hooks → 4
- Neon Drive → 6
- Rubycon Loop → 7
- unmatched/fallback → 5

The important finding is that these mapper IDs are **not** the same thing as the later factory profile index. A separate style-config dispatch table exists at 0xa5d48c, and the profile factory has its own eight-entry jump table. Runtime evidence confirms the distinction: a real generation state selected through the live UI reached the generator with config+0x58 = 5 and the factory with ESI = 5, while the visible Pulse mapper branch returns 0.

The caller at 0x8a7dc0 consumes the visible mapper result and indexes a separate float table at 0xa5ec70. The eight observed float constants are:
0.60, 0.68, 0.64, 0.78, 0.68, 0.64, 0.65, 0.65.

This establishes a three-layer model:
visible style label → mapper/style-config ID → generator/factory profile
rather than a single shared style number.

### Runtime style-generation evidence

A controlled live Pulse selection was performed in the standalone UI and followed by the real generation button under Xvfb/GDB. The post-selection generator capture differed from the startup capture in the leading configuration words while retaining the observed +0x58/+0x5c/+0x60 values. This proves that style selection changes generator configuration, but the current evidence does not yet justify assigning each changed field a semantic name.

The live Pulse capture is therefore **RUNTIME verified**, while the complete eight-style mapping into downstream factory profiles remains **STATIC/INFERRED**.

### Event record and downstream ordering

The event shaper `0x8e7290` (not `0x8e6250`, corrected 2026-12-03) writes a fixed `0x30`-byte event record; `0x8e6250` only fills a `0x14`-byte step descriptor consumed by `0x8e7290`. Field sources are runtime-verified in **Event shaper `0x8e7290`** below:

| Offset | Observed field |
|---:|---|
| `+0x00` | current pitch/value integer |
| `+0x08` | double used as the event time/order key |
| `+0x10` | duration in beats (gate fraction × step length) |
| `+0x18` | generated velocity integer; clamped to `1..127` before writing |
| `+0x1c` | copy of config `+0x68` (corrected: **not** previous pitch; the `[record-0x30]` read at `0x8e4e82` takes `+0x00` of the last record as the next call's previous-pitch argument) |
| `+0x20` | articulation code: 3 = repeat/ratchet, 2 = tie flag, else descriptor byte `+0xa` (0/1) |
| `+0x24` | accent flag (descriptor `+0x08`) |
| `+0x25` | tie flag (descriptor `+0x09`) |
| `+0x28` | step index |
| `+0x2c` | repeat index within the step, `0..repeats-1` (corrected: not a global event index) |

The container advances by exactly `0x30` bytes per event. A later ordering consumer compares the `+0x08) doubles and uses `+0x2c) as the deterministic tie-breaker, so `+0x08) is verified as the event ordering/time key. The semantic label `onset` is still avoided because native MIDI parity has not yet been established.

The same generator path contains distinct parameter/lane inputs at the supplied secondary profile object:
- `+0x34`
- `+0x38`
- `+0x3c`
- `+0x44`
- `+0x4c`
and a gate/enable byte at `+0x6d).

The field `+0x44` is **VERIFIED as the accent-strength input** of velocity shaping (refined 2026-12-03): it scales the bar/beat accent `cfg[+0x64]` and the flagged-accent bonus `int(cfg[+0x44]*20)`, and (in `0x8e6250`) the accent-flag probability. The velocity base is `cfg[+0x5c]` and its random spread is `cfg[+0x60]`; see **Event shaper `0x8e7290`**. Note: the object called "secondary profile" here is the normalized generator config (`RDI` of `0x8e7290`, `RSI` of `0x8e6250`, the `RSP+0x60` copy in `0x8e4ae0`); the factory profile is a separate object (`RSP+0xf0`).

The event field `+0x10` is now **VERIFIED as the generated note-length/duration parameter at the internal note-event boundary**. In the `0x8e75xx` path its value is derived from the randomized/shaped float, multiplied by config `+0x48`, then converted to double and multiplied by config `+0x20` (step length); the exact formula is given in **Event shaper `0x8e7290`**. The higher-level consumer (generator call at `0x8a8da7`, conversion at `0x8a8e99..0x8a8f38`) rescales event `+0x08` and `+0x10`, then passes the scaled `+0x08` value as the note start and the clamped `+0x10` value as the note length to `0x89d2c0`, which stores the pair in the internal note-event table. This closes the internal duration semantics; exact final MIDI note-off timing/parity is still a separate downstream question.

The `0x8a98d0..0x8a9958` block is **VERIFIED as a vector reallocation/copy path** for a record type with a fixed `0x18`-byte stride. The record layout there is `+0x00` DWORD, `+0x04` BYTE, `+0x05` BYTE flag `1`, `+0x08` DWORD, `+0x0c` DWORD, and `+0x10` QWORD; the enclosing vector stores begin/end/capacity at `+0/+0x8/+0x10`.

A separate consumer in the same processing family, `0x8a9773..0x8a9802`, is **VERIFIED to consume one `0x18`-byte record type** as follows: `+0x00` supplies note start (bounded to `0..0xC7F`), `+0x04` supplies duration before clamping against the remaining `0xC80`-tick span, `+0x0C` supplies a note-data/velocity-like value clamped to `2..127`, and `+0x08` is range-checked to `0..127` in this path. The path calls `0x89d2c0` with the start/duration pair and `0x89ed30` with the derived slot/value.

The producer bridge is also **VERIFIED**: the variant helpers `0x9e1d10` / `0x9e4220` populate a local result object; the function reads that object's `+0x18` field through `[rsp+0xa8]`, copies it to `[rsp+0x68]`, and the later consumer loads the resulting pointer into `R12` before iterating the `0x18`-byte records. This closes the concrete producer → container field → consumer link for this path. The record field labels remain **path-local**, not a universal semantic definition of every `0x18`-byte record in the function, because the stride/layout is reused by other producers.
Upstream of that bridge, the function call sequence is **VERIFIED** as `0x8a75f9 → 0x8a7dc0 → 0x8a8410`: `0x8a7dc0` constructs the style/profile object consumed by `0x8a8410`, and its style ID comes from `0x8a7b20` and the verified style parameter table at `0xa5ec70`. Therefore the current architecture boundary is: **style/profile selection → profile processing → compact internal event vector → internal note-event consumers**. Raw ALSA/MIDI emission remains a separate downstream subsystem.

## Generator → factory linkage — 2026-12-03

The generator at `0x8e4ae0` receives a prepared config object through `RDX`.
Its prologue copies the 16-byte block at `RDX+0x50..0x5f` to `RSP+0xb0..0xbf`.
Immediately before the profile factory call at `0x8e5220`, the generator loads `ESI` from `RSP+0xb8`.
Therefore the factory profile input is statically linked to the generator config field at **`+0x58`**.

This explains the earlier runtime capture:
- generator config `+0x58 = 5`
- factory `ESI = 5`

That equality is now **STATIC verified for the call linkage and RUNTIME observed for one real generation state**. It does **not** by itself prove that visible style ID 5 is the final factory profile for every style; the missing step remains the style-specific construction of the generator config object.

## Style-config dispatch — 2026-12-03

The mapper and the style-config jump table can now be connected statically, without guessing from runtime profile numbers.

Visible mapper IDs and dispatch targets:
- `0` — Pulse → `0x8a816f`
- `1` — Hook Riffs → `0x8a81dd`
- `2` — Guitar Hybrid → `0x8a809c`
- `3` — Lead Arps → `0x8a811a`
- `4` — Bass Hooks → `0x8a8047`
- `5` — mapper fallback → `0x8a822f`
- `6` — Neon Drive → `0x8a800a`
- `7` — Rubycon Loop → `0x8a800a`

The shared `0x8a800a` handler explicitly checks the incoming style ID against `6` and uses that boolean to select one of the first two float constants at `0xa5d388`:
- ID `7` path → `0.25`
- ID `6` path → `0.35`

Therefore Neon Drive and Rubycon Loop share a config-generation handler but are **not** identical configurations.

The fallback handler at `0x8a822f` is separately encoded and should not be equated with the visible Hybrid card until the UI-to-mapper input path proves that relationship.

The style configuration stage therefore has a verified structure:
`visible label/input → mapper ID → dispatch handler → parameter field writes`
while the semantic names of every written field remain open.

## Native MIDI output boundary — 2026-12-03

The generated/event path has now been traced through the native standalone MIDI output boundary at static level.

### Raw-MIDI record adapter
Function 0x7f7820 is a small record constructor used by the output path. It stores:
- +0x08 — a double timestamp/order value supplied by the caller
- +0x10 — raw MIDI byte-stream length
- +0x00 — pointer to the raw MIDI byte buffer when length >= 9

For short messages (<9 bytes) the message is kept inline at +0x00; for longer messages the function allocates and copies the byte stream.

### ALSA encoder/output boundary
Function 0x56d0c0 is a verified ALSA MIDI emitter:
1. it maintains an snd_midi_event encoder handle at the containing object's +0x18, sized via snd_midi_event_new;
2. it passes the raw MIDI byte stream from the 0x7f7820 record to snd_midi_event_encode at 0x56d136;
3. it then submits the resulting snd_seq_event_t with snd_seq_event_output_direct at 0x56d160;
4. the encoder state is reset with snd_midi_event_reset_encode when the current byte stream is exhausted.

This is STATIC verified binary evidence that Riffer's standalone output path converts an internal raw-MIDI byte stream into an ALSA sequencer event and sends it directly to the configured MIDI output client.

### Direct raw-buffer transport path
Function `0x55cc70` is a direct raw-buffer transport path. It iterates an existing record container through `0x7f3930`. That helper returns:
- RAX = record + 0x06 (start of raw MIDI bytes)
- RDX[31:0] = WORD(record + 0x04) (raw MIDI length)
- RDX[63:32] = DWORD(record + 0x00) (caller-supplied time/order value)

The caller converts the high DWORD to double, constructs the raw-MIDI record through 0x7f7820, then passes that record to 0x56d0c0. Therefore the verified static chain is:

internal MIDI/event record → raw MIDI bytes + timestamp → 0x7f7820 → snd_midi_event_encode → snd_seq_event_output_direct

A second scheduling path around 0x55cd10 applies an additional time transform before constructing the same raw-MIDI record, so this boundary is not limited to one producer.

### Timestamped raw-event scheduler
Function `0x55cd10` is **VERIFIED** as a timestamped raw-event queue builder. It reads an existing iterator/container, obtains raw MIDI bytes and length through `0x7f3930`, computes the event timestamp from the caller-supplied time base, allocates a native `0x20`-byte raw-event record through `0x7f7820`, and inserts that record into a time-ordered linked list rooted at scheduler-object `+0x1d8`. The record's timestamp is read from `+0x08`; its link field is `+0x18`.

The complementary drain path `0x55cf00` is **VERIFIED** to inspect the head at `+0x1d8`, compare its `+0x08` timestamp against the current transport position, remove due records, send them through the output sink at scheduler-object `+0x1a8` and `0x56d0c0`, then release the raw record through `0x7f7cd0`. The scheduler's immediate input is now identified as a block-MIDI path, not an unknown generator-owned raw-event container.

### MIDI input → block-MIDI bridge
The previous `+0x2e0 source-container` label is **CORRECTED**. Host construction at `0x584af0` initializes `+0x2e0` by calling `0x5650b0`; that constructor installs a vtable/typeinfo containing `N4juce20MidiMessageCollectorE`. The object therefore belongs to JUCE's `MidiMessageCollector` family, not to the generator's raw-event format.

The relevant lifecycle is statically **VERIFIED**:
- `0x565210` stores the sample-rate-like double at `+0x50`, resets the internal message buffer at `+0x40`, and establishes the collector timing base.
- `0x565260` consumes a JUCE-shaped `MidiMessage` (`+0x08` timestamp, `+0x10` size, payload rooted at `+0x00`) and queues it into the collector's internal `+0x40` buffer through `0x7f3970`.
- `0x565670` has the same `MidiMessage` timestamp/payload access pattern and is the virtual incoming-MIDI callback path that feeds the collector queue.
- `0x5652f0` drains the collector queue into the separate host-side block-MIDI buffer at `+0x2d0`, iterating queued records through `0x7f3930` and materializing them with `0x7f3b30`.

The resulting transport chain is therefore:

**incoming MIDI callback → `MidiMessageCollector` at `+0x2e0` → block-MIDI buffer `+0x2d0` → `0x55cd10` timestamp scheduler → `0x55cf00` → `0x56d0c0` / ALSA**.

This is a distinct realtime MIDI-input path. It must **not** be conflated with the Riffer generator's `0x30`-byte event records or the unresolved generator-event → raw-MIDI serialization path.

Function `0x7f3b30` is **VERIFIED** as the raw-byte append/insert helper used when converting the block-MIDI records into the scheduler-compatible raw-event representation: it parses the incoming MIDI status byte, determines message length, grows the backing buffer as required, writes the tick/order DWORD and WORD byte length header, then copies the actual MIDI bytes after the six-byte header.


A clean-room model is now maintained in riffer_export_model.py with regression coverage for both verified primitives:
- enumerate_subdivision_positions() models 0x8bb620 boundary/cell/count behavior.
- encode_raw_midi_record() / decode_raw_midi_record() model the observed six-byte raw-record header plus variable payload.
The model is deliberately separated from binary-specific probes; the tests assert only observed behavior.

### Generator event → note/MIDI data bridge
The previously open velocity linkage is now STATIC verified in the downstream consumer at 0x8a8e43..0x8a8f38:

- event +0x00 is read as the generated pitch/value and passed into the note-record builder 0x89d2c0.
- event +0x08 and event +0x10 are converted into bounded timing/duration values before note materialization.
- event +0x18 is read explicitly into EBP at 0x8a8ee5.
- that value is clamped again to the MIDI-safe range 1..127 at 0x8a8eec..0x8ef2;
- the clamped value is then passed as EDX to 0x89ed30 at 0x8a8f38;
- 0x89ed30 writes that byte to the per-step note-data structure at [base + step*4 + 0x13].

This closes the semantic chain:

generator event +0x18 → downstream velocity clamp → note/MIDI data velocity byte

The pitch path is independently visible in the same block: event +0x00 is passed as the pitch/value argument to 0x89d2c0, which stores it in the downstream note record.

The producer-side conversion from this per-step note-data structure into raw MIDI status/data bytes remains open, but the native `.mid` writer and its runtime output format are verified below. The generator's velocity field is no longer an inference from the event record alone; it has an independently verified consumer-side destination.

### Native MIDI file export writer — STATIC + RUNTIME E2E VERIFIED (2026-12-05)

The standalone .mid export path is now closed through the actual JUCE file writer and a real live export capture.

**Export callback / file stream**
- 0x82f6f0 is the export callback path. It carries the .mid;midi filter string and the mid extension string, creates the output stream through 0x3f83c0, and then invokes the native MIDI writer at 0x7f6230.
- 0x3f83c0 allocates the 0x48-byte juce::FileOutputStream object and calls its constructor at 0x3fbb90 with an 0x8000-byte buffer size.
- The concrete stream implementation is juce::FileOutputStream; its write path is 0x3fc0f0 and its flush/sync path is 0x3fc170.

**MIDI file header**
- 0x7f6230 writes MThd through the output stream virtual write helper at vtable offset +0x58.
- It writes the fixed header length 6.
- It then writes the format selector supplied by the caller, the track count from MidiFile +0x0c, and the time division from MidiFile +0x10, using the stream 16-bit write helper at vtable offset +0x48.
- It iterates the track-pointer array and calls 0x7f62f0 once per track.

**Track/chunk writer**
- 0x7f62f0 builds each track in an in-memory output buffer first, then emits MTrk plus the final chunk length and the buffered bytes to the destination stream.
- Track entries use the JUCE MidiMessage-shaped layout already seen elsewhere: message payload at +0x00 (or inline/heap indirection for longer messages), timestamp/order at +0x08, message length at +0x10.
- Delta time is derived from the event timestamp, encoded as MIDI variable-length quantities, and written through the temporary stream byte writer at vtable offset +0x30.
- Existing end-of-track messages (FF 2F) are detected. If none is present, the writer appends a zero-delta FF 2F 00 end marker before finalizing the MTrk chunk.
- The track chunk is then emitted as MTrk + 32-bit chunk length + buffered bytes.

**Runtime capture**
- `evidence/native_export_all.mid` is a real Riffer 4.1.0 live export produced through the export UI path in an instrumented reference process.
- `evidence/native_export_all.json` stores the independently decoded header, note events, controller events, tempo and final tick metadata.
- Capture: 238 bytes, format 1, one MTrk track, PPQ 960, tempo 500000 us/QN, 17 Note-On events, six CC123 All-Notes-Off events, final absolute tick 7680, and a valid FF 2F 00 EOT.
- SHA-256: `b345435179905fc15f5cc2c9bf1a38bd817cdd9431f2b28ddbc66ceb3cd0e275`.
- `deep_re_verify.RifferDeepRETests.test_native_midi_live_export_capture` parses the frozen bytes independently and checks the full structural contract.

**Clean-room serializer parity**
- `riffer_midi_writer.py` independently implements the verified Standard MIDI File contract: big-endian `MThd`/`MTrk`, timestamp-to-tick conversion, MIDI VLQ encoding, verbatim event payloads and conditional EOT insertion.
- `test_riffer_midi_writer.py` contains five focused regressions, including a full byte-for-byte comparison against `evidence/native_export_all.mid`.
- The clean-room serializer reproduces the captured 238-byte export exactly, including SHA-256 `b345435179905fc15f5cc2c9bf1a38bd817cdd9431f2b28ddbc66ceb3cd0e275`.

**Confidence boundary**
- VERIFIED STATIC: export callback -> FileOutputStream -> MidiFile writer -> MTrk track builder -> write()/flush() implementation.
- VERIFIED RUNTIME E2E: the real UI export path produced a valid .mid matching the statically reconstructed header/track/EOT contract.
- VERIFIED CLEAN-ROOM: the independent serializer reproduces the frozen native capture byte-for-byte.
- CLOSED: fixed-seed runtime conformance is independently verified by evidence/fixed_seed_final_note_on_20261205.jsonl + evidence/fixed_seed_final_note_map_20261205.mid; sorted (tick, channel, pitch, velocity) tuples match exactly.

### Combined MIDI export command 0x5357c0 — STATIC + RUNTIME VERIFIED (2026-12-05)

The UI command handler for the combined “Export all riffs as MIDI” action is now identified unambiguously.

**Command identity**
- 0x5357c0 is the combined MIDI export command handler.
- .rodata references in the handler resolve to:
  - 0xa34b7a: riffer_all_riffs_%Y-%m-%d_%H-%M.mid
  - 0xa34b9e: Export all riffs as MIDI
  - 0xa34bb7: *.mid;*.midi
- The handler constructs the export dialog/context, then calls 0x400fb0 and 0x543bc0, after which the callback path reaches the already verified native MIDI producer/writer chain.
- The surrounding dispatch site invokes the callback through the object slot at this + 0x2e0, tying the static handler to the runtime command dispatch object.

**Confidence boundary**
- VERIFIED STATIC: command-handler identity, filename template, dialog caption, and MIDI file filter.
- VERIFIED STATIC: handler reaches the export helper chain.
- VERIFIED RUNTIME: the fixed-seed export artifact demonstrates the downstream producer/writer chain in a reference-process run.

### Combined export callback bridge 0x5357c0 -> 0x5359e0 -> 0x82f9a0 — RUNTIME E2E VERIFIED (2026-12-05)

The combined “Export all riffs as MIDI” command now has a fresh native runtime capture through the real export callback and native MIDI writer, ending in a byte-verified .mid artifact.

**Callback bridge**
- 0x5357c0 installs a local callable whose concrete thunk is 0x5359e0.
- 0x5359e0 loads the export object from this + 0x520, sets EDX = 1, and jumps directly to 0x82f9a0.
- 0x82f9a0 is the multi-track export mode. In mode=1 it conditionally invokes 0x8baf80 for six track slots at +0x38, +0x40, +0x48, +0x50, +0x58, and +0x60, each gated by the track byte at +0x744.
- The path then reaches the native MidiFile writer boundary at 0x7f6230.

**Fresh native file-level capture**
- An isolated Xvfb/Openbox/DBus runtime triggered the real visible EXPORT control in the reference UI and hit 0x5357c0.
- The export gate at 0x5357e0 observed the local reference test-state transition 0 -> 1; this is an isolated runtime-state intervention for RE and is not a commercial license/entitlement claim.
- The real callback entered 0x5359e0, reached 0x82f9a0 with mode = 1, and then hit 0x7f6230.
- The file-chooser frontend was replaced only through an isolated PATH shim around zenity that returned a predetermined /tmp output path; the Riffer binary itself and system zenity were not modified. The stock zenity file-selection launch was independently observed.
- Native output: evidence/combined_native_export_20261205.mid, 218 bytes, SHA-256 ce0da3df2def53e0d22481244ca55d1ce6bebc47c6bb781238286257db9954cf.
- Independent byte parsing: SMF format 1, one MTrk, PPQ 960, track length 196, tempo 500000, 15 note-ons, 15 note-offs, 6 controller events, final tick 7680, and a valid FF 2F 00 end-of-track marker.
- Runtime trace: evidence/combined_native_export_runtime_20261205.jsonl.
- Regression coverage: deep_re_verify.RifferDeepRETests.test_native_combined_export_file_e2e plus the existing combined callback runtime test.

**Confidence boundary**
- VERIFIED STATIC: 0x5357c0 -> 0x5359e0 -> 0x82f9a0.
- VERIFIED RUNTIME E2E: real combined EXPORT UI -> callback thunk -> multi-track export -> native writer -> non-empty native .mid artifact.
- VERIFIED BYTES: the captured file is independently structurally valid MIDI and matches the frozen evidence hash.
- Remaining distinction: the exact stock GTK/Zenity chooser was not used to complete the save; the chooser process itself was observed, while the final path transport used the isolated shim.

### Native MIDI producer chain `0x82f6f0 -> 0x8baf80 -> 0x8bb620` — STATIC + RUNTIME VERIFIED (2026-12-05)

The remaining generator-to-MIDI boundary is now narrowed to a concrete native export transformation chain.

**Export callback `0x82f6f0`.**
- The callback builds the MIDI export context with a 960 PPQ division.
- It selects the track object from `r14 + 8*rax + 0x38` and calls `0x8baf80` with that track pointer plus the export context.
- After the track transform returns, the callback creates the output stream and calls the native MIDI file writer `0x7f6230`.
- The same callback owns the six-track export loop; the track objects are therefore transformed before the final `MTrk` serialization.

**Track transform `0x8baf80`.**
- The transform reads track-local timing/control fields at `+0x74d`, `+0x74e`, and `+0x74f`.
- It consumes the internal event/descriptor structure rooted at `track + 0x618` and iterates the per-track data before materializing export events.
- At the event-building call site it passes `rdi = rsp + 0x90`, `rsi = rsp + 0x18`, `edx = byte [r12 + 0x04]` into `0x8bb620`.
- The packed 64-bit input at `rsp + 0x18` is assembled as two 32-bit values: one value shifted into the high half and another into the low half. This is the first concrete export-side representation immediately before `0x8bb620`.

**Subdivision-position helper 0x8bb620.**
- The input at rsi is a packed pair of DWORDs: [start, end]. The helper uses the low 16 bits of each bound, with end decremented by one before quantization.
- Both bounds are mapped into a 0..127 integer step-cell domain by (value >> 2) * 0x147b >> 17, clamped to 127. Over the observed export range this is the integer mapping used for 100-unit cells.
- For each covered step cell s, it reads the track subdivision-count byte at track + 0x14 + 4*s, clamps it to 8, and ignores counts below 2.
- The emitted positions are s*100 + 100*i/N for i = 1..N-1, with strict interior tests start < position < end.
- The helper appends IEEE-754 doubles to a vector and then passes the resulting range to the downstream ordering/unique helper at 0x8ec020.
- The constant at 0xa0e6d8 was independently read as 100.0, confirming the 100/N spacing factor.
- This is the first stage of a compound event materializer: it generates subdivision positions, then continues into position normalization and final MIDI Note-On construction within the same helper.


### 2026-12-06 refinement — compact event materializer

The earlier wording above was too narrow. Fresh disassembly of the pristine 4.1.0 ELF closes the downstream half of `0x8bb620`:

- After the subdivision positions are sorted and uniqued, each surviving position is normalized relative to an object rooted at the temporary transform context.
- Sixteen doubles at `context + 0x18` are read as the candidate bucket thresholds, but the verified native export path points them into a zero-initialized scratch region created by `0x8baf80` (`rsp+0xd8`, `memset(..., 0, 0x4000)`). Runtime evidence observed all sixteen values as `0.0`, so the effective bucket is deterministically 0 for the captured non-negative normalized values.
- The downstream object is an `AMSequencer` instance. Its vtable address point is `0x1ff8330`, confirmed by runtime vptr and RTTI name `11AMSequencer`.
- Virtual slot `+0x70` targets `0x8baa70` and is a MIDI pitch mapper. Its exact local formula is:
  `clamp(0,127, pitch_in + [track+0x1b20] + 12*[*(track+0x898)+0x8e1fe] - 24)`.
- The saved caller `EDX` value, which is `descriptor +0x04`, feeds the compact materializer's downstream state and the mapped pitch is passed to the final Note-On constructor as `EDX`.
- Virtual slot `+0x78` targets `0x8bdd40` and performs the exact lookup:
  `u8([track+0x8a0] + 0x20*u8([track+0x08]) + 0xd8)`.
  This value is passed as `ESI` to the final MIDI constructor and therefore selects the MIDI channel/status nibble.
- The original caller `ECX` value is preserved and becomes the final MIDI data-byte-2 input.
- `0x7f8e60` then constructs a 3-byte Note-On message: status family `0x90`, masked pitch byte and clamped data byte 2.
- Immediately upstream, the native transform's compact event record is eight bytes: `+0x00` start, `+0x02` raw duration/span, `+0x04` pitch/descriptor byte, `+0x05` state byte.
- At the final pack site, runtime evidence shows `packed_start == record+0x00` and `packed_end-packed_start == record+0x02` for all 18 paired captures. Thus the `0x8bb620` request is not a mysterious newly-created timing domain: it is the compact record's start/span pair packed into one 64-bit [start,end] request.
- The already-verified fixed-seed native timing conversion is `packed * 12/5 -> 960 PPQ`, so the packed timing domain is exactly 400 units per beat.

Runtime evidence from the isolated native export callback captured 26 slot `+0x70` calls/returns and 26 slot `+0x78` calls/returns. The slot `+0x70` formula matched all 26 returned pitches with zero mismatches.

Thus the verified local chain is:

`[start,end] -> subdivision positions -> normalization/16-way bucket -> AMSequencer pitch mapper -> AMSequencer channel lookup -> 3-byte MIDI Note-On`

The threshold scratch region and the compact record -> [start,end] packing contract are closed for the verified native export path. Compact record +0x04 is closed as the MIDI pitch input forwarded to AMSequencer +0x70; +0x05 is closed at the export boundary as the eligibility gate, with its exact upstream writer/source still open.

**Probe.** `probe_midi_track_transform.gdb.py` is the reusable runtime probe for exactly these four boundaries: `0x82f6f0`, `0x8baf80`, `0x8bb620`, and `0x7f6230`. It records the track fields, packed event input, and final `MidiFile` header when a real export is triggered.

**Confidence boundary**
- VERIFIED STATIC: `0x82f6f0 -> 0x8baf80 -> 0x8bb620 -> 0x7f6230`.
- VERIFIED STATIC: track object selection and the packed event input at the `0x8bb620` boundary.
- VERIFIED RUNTIME: the fixed-seed runtime artifact `evidence/fixed_seed_remote_chain_20261205.jsonl` captures `generator_entry -> 0x8baf80 track_transform -> 0x8bb620 packed-input -> 0x3f83c0 stream -> 0x7f6230 writer` in one export run. The same run records a fixed post-generator seed value `0x12345678` and six track transforms.
- VERIFIED RUNTIME E2E: a later fixed-seed run captured 20 final `note_on` records at the downstream MIDI consumer and the writer simultaneously. After sorting by absolute tick, `(tick, channel, pitch, velocity)` matched the 20 Note-On tuples in the resulting native MIDI byte-for-byte.
- Evidence: `evidence/fixed_seed_final_note_on_20261205.jsonl` + `evidence/fixed_seed_final_note_map_20261205.mid`.
- The compact record -> packed [start,end] representation is directly verified. Record +0x04 is closed as the MIDI pitch input forwarded to AMSequencer +0x70. Record +0x05 is closed at the export boundary as an eligibility gate: non-zero records are skipped; all 160 observed native records had zero. The exact upstream writer/source for +0x05 remains open.

### Event-shaper 0x30-byte record schema — VERIFIED STATIC + RUNTIME (2026-12-05)

The runtime probe at `0x8e7290` plus its producer disassembly now establishes the semantic core of the 0x30-byte generated-event record:
- `+0x00`: pitch/note integer written directly from the shaper pitch calculation
- `+0x04`: not written by the shaper record constructor observed here; treat as residual/uninitialized auxiliary data, not a semantic field
- `+0x08`: onset as IEEE-754 double
- `+0x10`: duration as IEEE-754 double
- `+0x18`: velocity/intensity field (written from the generated velocity register)
- `+0x1c`: transform/state integer
- `+0x20`: transform/state integer
- `+0x24`: one-byte state flag
- `+0x25`: one-byte state flag
- `+0x28`: original entry `r9d`/previous-note state
- `+0x2c`: shaper sequence-slot counter

A controlled unlocked reference-process run produced eight live records with directly observable pitch/onset/duration/velocity tuples including `60 / 0.0 / 0.184680... / 120`, `67 / 0.5 / 0.171000... / 95`, and `60 / 1.0 / 0.184680... / 123`. This is a runtime confirmation of the field layout, not a claim that those eight records are the same generator state as `native_export_all.mid`.

### Fixed-seed runtime chain capture — VERIFIED RUNTIME (2026-12-05)

The previously open runtime boundary is now observed end-to-end in a single captured reference-process run.

Evidence: `evidence/fixed_seed_remote_chain_20261205.jsonl`
- 2 `generator_entry` records, both with `seed_after = 305419896` (`0x12345678`)
- 6 `track_transform` records at `0x8baf80`
- 22 `event_record` records at `0x8bb620`
- 1 stream creation at `0x3f83c0`
- 1 native writer call at `0x7f6230`
- writer reports SMF format 1, division 960, one track

This closes the **runtime call-chain capture**. It does not yet claim that each compact event record has been semantically decoded into the final MIDI messages; that remains the next exactness target.

### Evidence boundary
What is CLOSED:
- the native standalone output boundary is identified;
- a real `.mid` file has been captured from the live export UI path;
- raw MIDI bytes are materially present before ALSA encoding;
- the timed raw-event scheduler and its ALSA drain are statically verified;
- the output is sent through ALSA sequencer, not directly as an abstract game/event object;
- event +0x18 is verified to become the downstream MIDI/note velocity byte after a final 1..127 clamp;
- event +0x00 is verified to feed the downstream pitch/value path;
- the native `.mid` writer's header, track chunk, variable-length delta encoding and EOT behavior are confirmed by the live capture.
What is STILL OPEN:
- broader multi-seed/style parity from generator state through the final native MIDI artifact;
- semantic meaning of compact record +0x04/+0x05 and remaining non-timing generator fields;
- exact semantic labels for descriptor +0x0a and the +0x4c lane;
- runtime activation of the root fallback 0x8daa60;

## Event shaper `0x8e7290` — duration / velocity / onset — 2026-12-03

Closes the former open block "downstream duration/velocity shaping around `0x8e74xx..`". The whole range `0x8e7290..0x8e797d` is one function (eh_frame FDE); `0x8e74xx..0x8e79xx` is its second half.

### Call site and arguments (STATIC VERIFIED)
For every active step bit, `0x8e4ae0` calls `0x8e6250` then `0x8e7290` (`0x8e4e39` / `0x8e4e63`):

| Arg | Value |
|---|---|
| `RDI` | normalized generator config (`RSP+0x60` copy, output of `0x8e4960`) — "cfg" |
| `RSI` | factory profile from `0x8e5220` (`RSP+0xf0`) — "prof" |
| `RDX` | `0x14`-byte step descriptor produced by `0x8e6250` — "desc" |
| `ECX` | step index |
| `R8D` | index of the next active step (`-1` if none) |
| `R9D` | previous pitch = `+0x00` of the last emitted record |
| stack 7 | output `std::vector` of `0x30` event records |
| stack 8 | MT19937 state |

Step descriptor written by `0x8e6250`: `+0x00` scale degree, `+0x04` octave, `+0x08` accent flag, `+0x09` tie flag, `+0x0a` second articulation flag (semantic name OPEN; feeds articulation code 1), `+0x0c` repeat count (default 1; 2 or 3 when the cfg `+0x6f`-gated repeat roll succeeds; forced to 1 when cfg `+0x58 == 6`), `+0x10` gate multiplier `(accent ? 1.08 : 1.0) + (tie or flag+0xa ? 0.35 : 0)`. Flags `+0x09/+0x0a` are only rolled when the next active step is adjacent (`step+1 == next`); otherwise they stay 0.

### Descriptor articulation rolls in `0x8e6250` (RUNTIME VERIFIED, 2026-12-03)
Each roll is `hit = clamp(p, 0, 1) >= u`, with `u` from `generate_canonical<float>` on the generator's MT19937 (float32 arithmetic):

| Field | Rolled when | `p` | Compare site |
|---|---|---|---|
| `+0x08` accent | always | `cfg+0x44 × (step % 4 == 0 ? 0.72 : prof+0x04 × 0.32 + 0.18)` | `0x8e6b2f` |
| `+0x09` tie | next step adjacent | `cfg+0x6e ? (cfg+0x28 + 0.55) × prof+0x10 : 0` | `0x8e6cc8` |
| `+0x0a` flag A | adjacent and no tie | `prof+0x14 × (cfg+0x48 × 0.5 + 0.5)` | `0x8e6e40` |
| `+0x0c` repeats | `cfg+0x6f` set and neither tie nor flag A | `(cfg+0x28 × 0.9 + 0.35) × prof+0x18`; on a hit a second `u` gives 3 if `u > 0.78`, else 2 | `0x8e6fd8`, `0x8e710e` |

Then: `cfg+0x58 == 6` forces repeats to 1, and `+0x10 = (accent ? 1.08 : 1.0) + (tie or flag A ? 0.35 : 0)`.

Default live state: `cfg+0x6e = 1`, `cfg+0x6f = 0` (repeats off), `prof+0x04 = 0.46`, `prof+0x10 = 0.0` (ties never fire), `prof+0x14 = 0.02`, `prof+0x18 = 0.08`. With `cfg+0x44 = 0.72`, accent probability is 0.518 on quarter-note steps and 0.236 elsewhere.

Evidence: `probe_step_descriptor.gdb.py` captures `p` and `u` at every compare site plus the finished descriptor. `riffer_step_descriptor_model.py` checks that each captured `p` equals the model's float32 `p` bit-exactly, and that every descriptor field follows from the captured `u` values.

| Capture | Calls | Mismatches | Outcomes seen |
|---|---:|---:|---|
| `evidence/step_descriptor_matrix.jsonl` (12 rows, `.rows`) | 214 | 0 | accent 59, tie 3, flag A 5, repeats 2×16 / 3×10, `+0x58 = 6` forced to 1 in 18 of 18 |
| `evidence/step_descriptor_tie.jsonl` (unsaturated tie rows) | 154 | 0 | tie 6 |

A mutation test confirms that changing any of the ten roll constants breaks conformance on these captures.

### Behavioural model (RUNTIME VERIFIED)
Float32 operations are single-precision as in the binary.

**Duration** (`0x8e7557..0x8e7636`, written to `+0x10`), in beats:
```
x    = (prof[+0x0c] * 0.45 + 0.68) * cfg[+0x48] * desc[+0x10]
cap  = 1.35 if (desc.tie or desc.flagA) else 1.0
g    = min(cap, max(0.05, x))
if (desc.tie or desc.flagA) and step+1 == next:  g = min(g, 1.08)
dur  = g * cfg[+0x20]                       # cfg[+0x20] = step length in beats
n    = max(1, desc[+0x0c])
if desc[+0x0c] >= 2:  dur = min(0.82 * cfg[+0x20]/n, dur/n)
```
**Onset** (`+0x08`): `onset_k = k * cfg[+0x20]/n + 0x8e9550(cfg, step, rng)` for repeat `k = 0..n-1`.

**Velocity** (`0x8e784d..0x8e792e`, written to `+0x18`), recomputed for every repeat:
```
v  = cfg[+0x5c]
if cfg[+0x60] > 0:  v += uniform_int(-cfg[+0x60], +cfg[+0x60])     # 0x8e46b0, inclusive
if step & 15 == 0:  v += int(cfg[+0x64] * cfg[+0x44])               # bar accent
elif step & 3 == 0: v += int(cfg[+0x64] * cfg[+0x44] * 0.62)        # beat accent
if desc.accent:     v += int(cfg[+0x44] * 20)                        # flagged accent
v  = 1 if v < 2 else min(v, 127)                                     # truncation (cvttss2si), then clamp
```
**Other record fields**: `+0x00` pitch, `+0x1c = cfg[+0x68]`, `+0x20` articulation (3 repeat / 2 tie / desc `+0x0a`), `+0x24` accent flag, `+0x25` tie flag, `+0x28` step, `+0x2c` repeat index.

Constants: `0.45@0x9ea0a8`, `0.68@0xa2cf24`, `0.05@0x9ea0b4`, `1.35@0xa5e678/0xa5d3f8`, `1.0@0xa5d3fc`, `1.08@0xa5e67c`, `0.82@0xa5d400` (double), `0.62@0xa2cee4`, `20.0@0xa28d90`. All are rip-relative globals with no style branch inside `0x8e7290`, so they are **style-independent** (STATIC VERIFIED); style/profile dependence enters only through cfg/prof field values and the cfg `+0x58 == 6` repeat suppression in `0x8e6250`.

### What `0x8e9550` contributes
Only the onset base (swing on odd steps via cfg `+0x50`, humanize ±cfg `+0x54`, clamp ≥ 0). It plays no part in duration or velocity (STATIC + RUNTIME VERIFIED: the model reproduces all onsets with swing 0.5 exactly, and humanize stays within ±0.04).

### Native units (VERIFIED)
- Time and duration are **beats** (quarter notes): live state RATE 1/16 gives `cfg[+0x20] = 0.25`. The consumer at `0x8a8e99..0x8a8f38` converts with `round(x * 100 * 4)` (1.5·2⁵² rounding trick at `0x9ea1b0`) into **400 ticks per beat / 100 ticks per 16th**, drops events whose start is not below `0xc80 = 3200` ticks (8 beats = 32 sixteenths), clamps length to `max(1, ·)` and `≤ 3200 - start`, clamps pitch to `0..127`, re-clamps velocity to `1..127`, and passes velocity to `0x89ed30` at step slot `start / 100`.
- Velocity is an integer **MIDI velocity 1..127**; quantization is truncation of the float accent terms before the clamp.

### Runtime evidence
`probe_event_shaper.gdb.py` launches its own Riffer instance under GDB on a private Xvfb display. It breaks on `0x8e7290` entry, the `0x8e9550` return, the `0x8e46b0` return, the function exit, and the consumer calls `0x8a8f0e`/`0x8a8f38`, and can write one-variable overrides at entry (restored at exit). `riffer_event_shaper_model.py` replays a capture through the clean-room model.

| Capture | Calls | Events | Consumer notes | Mismatches |
|---|---:|---:|---:|---:|
| `evidence/event_shaper_baseline.jsonl` (unmodified default state, 1 generation) | 17 | 17 | – | 0 |
| `evidence/event_shaper_matrix.jsonl` (19-row matrix, `.rows`) | 192 | 232 | 228 | 0 |
| `evidence/event_shaper_gate.jsonl` (gate-cap matrix, `.rows`) | 175 | 261 | 261 | 0 |

The matrix varies one input per row: cfg `+0x44` 0/1, `+0x48` 0.2/2.5/1.4, `+0x5c` 120/−10, `+0x60` 0, `+0x64` 60, `+0x50` 0.5, `+0x54` 0.04, `+0x20` 0.5; prof `+0x0c` 1.0; desc accent/tie/flag `+0x0a`/repeats 2,3/tie+repeats. Across several generations the jitter differs per run (different RNG state), while the deterministic part matches every time. The four matrix events that were not passed to the consumer are exactly those with start ≥ 3200 ticks (the `cfg+0x20 = 0.5` row). A mutation test confirms that changing any of the nine shaping constants breaks conformance on these captures, so each constant is discriminated by evidence.

Default live state observed: `cfg+0x20 = 0.25`, `+0x44 = +0x48 = 0.72`, `+0x5c = 96`, `+0x60 = 8`, `+0x64 = 14`, `+0x68 = 1`, swing/humanize 0, `prof+0x0c = 0.6` → base duration 0.171 beats (0.1847 when accented), velocity range 88..116.

### Confidence
- VERIFIED: the formulas above, record field sources, units/tick conversion, the style-independence of the constants, and the role of `0x8e9550`.
- VERIFIED (2026-12-04): the UI sources of the cfg fields. Only key, scale, range and loop length are user-driven, and the rest are Pulse preset constants (see **UI state → StepSequencer config**).
- INFERRED: the names "accent" (`desc+0x08`, `cfg+0x44`) and "tie" (`desc+0x09`) are interpretations of the measured behaviour (velocity bonus and longer gate respectively); "repeat/ratchet" for `desc+0x0c` matches the observed sub-step subdivision.
- OPEN: the semantic name of desc `+0x0a` and cfg `+0x68`; and fixed-seed parity between the internal generator event source and the captured native MIDI byte stream.

## UI state → StepSequencer config — 2026-12-04

Question: which visible controls drive the generator config read by `0x8e6250`/`0x8e7290`? Answer: only **key, scale, note range and loop length**. Every shaping field (`+0x28..+0x6f`) is a constant of the **Pulse** style preset, and no knob changes it.

### Call chain (STATIC VERIFIED, RUNTIME CONFIRMED)
- INSTANT ("Instant Random") draws one style name for each of the 6 tracks and calls `0x8a7dc0` from `0x8a7606`. Runtime: 6 style-object constructions per press, with names drawn from Pulse/Hook/Guitar/Lead Arps/Bass Hooks/Neon Drive/Rubycon Loop, and a note range redrawn for each track.
- `0x8a7dc0` builds the style object. It reads these processor fields:
  - note range: packed low/high at `+0x910`
  - key pitch class: `+0x8a9`
  - scale id: `+0x8aa`
  - loop start/end: `+0x74d`/`+0x74e`
  It then dispatches to the per-style handler through `0xa5d48c`. Pulse's handler is `0x8a816f`.
- `0x8a8410` dispatches on the style id through `0xa5d4ac`. **Only id 0 (Pulse) reaches `0x8a8c64`.** That case copies the style object into the generator config, hard-codes `+0x54 = 0` and `+0x58 = 5`, runs `0x8e4960` and calls `0x8e4ae0` with the StepSequencer vtable `0x1ff89d8`. The other styles use other algorithm cases.
- Runtime: the center CREATE/generate button regenerated the whole grid without one `0x8e4ae0` call. The StepSequencer path is reached through INSTANT tracks that land on Pulse.

### Field sources (cfg offset ← source)
| cfg | value | source |
|---|---|---|
| `+0x00` | root note | key pitch class placed inside `[lo, hi]` near the midpoint (`0x8a7ea3..0x8a7f77`). Examples: C, 48..84 → 60; D, 50..68 → 50; A, 36..60 → 57 |
| `+0x04` | scale class | `0xa5e624[ui_scale − 2]`, default 9 when out of range. UI ids: Chromatic 1→9, Blues 2→8, Major 3→0, Minor 4→1, Dorian 5→4, Mixolydian 6→6, Phrygian 7→5 |
| `+0x08/+0x0c` | note range low/high | processor `+0x910`, clamped to 0..127. INSTANT redraws it per track |
| `+0x10` | range-width class | width < 13 → 0, < 25 → 1, < 44 → 2, otherwise 3 |
| `+0x18` | total length | 8.0 beats |
| `+0x20` | step length | `8.0 / (loop_end − loop_start + 1)`: EDIT "1 ↔ 32" gives 0.25 and "1 ↔ 20" gives 0.4 |
| `+0x28` | density | style table `0xa5ec70[0] = 0.6` |
| `+0x2c..+0x4c` | 0.7, 0.85, 0.14, 0.82, 0.78, 0.55, 0.72, 0.72, 0.82 | Pulse preset `0xa5cde0/0xa5cdf0/0xa5ce00/0xa5ce10`, then the clamps in the common tail `0x8a82a6` |
| `+0x50` | swing input = 0 | Pulse preset. The UI **SWING** knob is not copied here (19% in the UI still gave 0) |
| `+0x58` | factory profile 5 | hard-coded at `0x8a8d1f` |
| `+0x5c/+0x60/+0x64/+0x68` | 96 / 8 / 14 / 1 | Pulse preset (`0x8a8192`, `0x8a81a0`, the tail `mov eax,8`, and the init table `0xa5cd60[3]`) |
| `+0x6c..+0x6f` | 1, 1, 1, 0 | Pulse bytes at style `+0x69/+0x6a/+0x6b/+0x6e`. Ties are enabled (`+0x6e`) and repeats are disabled (`+0x6f`) |
| `+0x70` | seed | drawn per call |

Probe [`probe_ui_config.gdb.py`](probe_ui_config.gdb.py) records each style construction and each generator config while the UI is driven on a private Xvfb display. The model [`riffer_ui_config_model.py`](riffer_ui_config_model.py) rebuilds `cfg +0x00..+0x6f` from the style record.

Evidence: `evidence/ui_config_instant.jsonl` (38 Pulse generations).
- Coverage: keys C/D/F#/A, seven scales, loop lengths 32 and 20, range classes 1–3.
- Result: 0 byte mismatches.
- Mutation check: the replay fails if the total length, the scale table, the root rule, the width classes or the style density is changed.

### Confidence
- VERIFIED: the field sources above, that only Pulse uses the StepSequencer, and that the UI swing knob does not feed `cfg+0x50`.
- INFERRED: that the "1 ↔ N" loop control in EDIT is the source of `+0x74d/+0x74e` (observed for the selected riff); the label "density" for `+0x28`.
- VERIFIED (2026-12-04): the UI swing and FILL are applied outside this generator. See **UI SWING and FILL**.
- OPEN: what the remaining style handlers write for the non-StepSequencer algorithms. Neon Drive and Rubycon Loop are closed (see **Style algorithms**).

## UI SWING and FILL — 2026-12-04

Neither control reaches `0x8e4ae0`. Both are per-track fields. The editor applies a change to every selected track (all 6 in the captures).

### Routing (STATIC VERIFIED)
The editor's `sliderValueChanged` `0x52a900` dispatches on the slider pointer:

| Control | Editor slider | Handler → lambda | Track field |
|---|---|---|---|
| SWING knob | `+0x1d8` (0..100, step 1) | `0x52aa9c` → `0x536110` → setter `0x8a1050` | `+0x750` = percent; `+0x7b8` = ratio `s` |
| FILL slider | `+0x248` | `0x52ad9d` → `0x536280` → setter `0x87e140`, then `0x8ab930` | `+0x93b` = `min(v, 100)` |

The editor sync `0x523980` reads the same fields back into the controls.

### SWING: playback-time grid warp (RUNTIME VERIFIED)
`s = 0.5 + pct · 0.25 · 0.01`: 0 % gives 0.5 (straight), 100 % gives 0.75.

The step mappers read `s` from track `+0x7b8`:
- `0x8f46b0` runs on the audio thread, once per sample.
- `0x8f4550` is its UI twin.

Both map a play position `x`, measured in swing pairs (two steps), to a step and a phase:

```
f = floor(x); r = x − f
r ≤ s : step = 2f,     phase = r / s
r > s : step = 2f + 1, phase = (r − s) / (1 − s)
```

Notes are not moved. The first step of each pair is stretched to the fraction `s` of the pair, so every odd step starts late. The result then goes through the loop-range and direction handling (`+0x74d/+0x74e`, mode `+0x751`).

The generator's own swing input `cfg+0x50` is a separate mechanism, and the UI never sets it.

### FILL: RootFill post-pass `0x8ac7d0` (RUNTIME VERIFIED)
Both generation (`0x8aa6ea`) and the FILL slider run `0x8ac7d0`. The slider path (`0x8ab930`) first strips every note tagged `"RootFill"`, then runs the pass again. If FILL is 0 the pass returns at once.

Inputs:
- the track's note list (0x20-byte records: start/len in ticks with 100 ticks per 1/16 step, pitch, mute byte `+5`, velocity `+8`, tag `+0x18`)
- the style object (seed `+0x70`, range high `+0x14`)
- the scale pitch list
- the track's key `+0x8a9` and loop `+0x74d/+0x74e`

Algorithm (two `std::mt19937` instances, `seed ^ 0x8da6b343` and `seed ^ 0x3b92f47d`):
1. **Root.** The lowest unmuted note in the key's pitch class. If there is none, the lowest scale pitch in that class. If that is empty too, the fallback `0x8daa60` runs.
2. **Base velocity.** `trunc(mean velocity) − 4`.
3. **Steps.** For each step from `min(loop_start,31)` to `min(loop_end,31)`, draw `U(1,100)` on MT #1. If the draw is `≤ FILL` and no unmuted note covers tick `step·100`, add a note:
   - length `min(3200 − tick, [75, 88, 100, 100][U(0,3)])`
   - velocity `clamp(U(−14,8) + base, 1, 127)` (values below 2 become 1)
   - pitch = the root. If `root+12 ≤ range high` and `root+12` is in the scale, it is moved up an octave when `generate_canonical<double>` on MT #2 is `< 0.125`.
   - record fields: `+0x0c/+0x0d = 0/1`, `+0x14 = step`, tag `"RootFill"`
4. **Commit.** The list is sorted (`0x8dab80`/`0x8dad40`; every captured output is ordered by start) and committed through `0x8ac420`.

`U(a,b)` is `0x8e46b0`, libstdc++ `uniform_int_distribution` (Lemire's method).

### Runtime evidence
Probe [`probe_swing_fill.gdb.py`](probe_swing_fill.gdb.py) captures:
- the swing setter
- the audio-thread mapper (sampled every 997th call)
- each fill pass: input list, root and sorted output

The model [`riffer_swing_fill_model.py`](riffer_swing_fill_model.py) replays the captures.

Evidence `evidence/swing_fill_ui.jsonl` covers:
- 228 swing setter calls and 341 mapper samples at 20 %, 80 % and 100 %, in both halves of the pair
- 132 fill passes with FILL between 10 % and 74 %, keys C and E, loops 0..31 and 6..19, from both the slider and INSTANT
- 407 RootFill notes, 47 of them an octave up

Result: 0 mismatches. Every added note is bit-exact except bytes `+0x0e/+0x0f`, which the binary leaves unwritten.

The replay fails if the swing base, the mapper, the length table, the velocity offset, the octave probability, either seed XOR or the step range is changed.

### Confidence
- VERIFIED: the routing, the swing ratio and mapper, and the fill algorithm above.
- INFERRED: the audible effect of swing (odd steps start late) follows from the mapper. MIDI output timing was not captured. The UI twin `0x8f4550` did not fire during the captures; its math is identical by static reading.
- OPEN: the root fallback `0x8daa60` (not hit in the captures).

## Style algorithms — 2026-12-04

### Multi-seed clean-room style parity — VERIFIED 2026-12-06

The native style-family captures now have direct clean-room model receipts across five independently instrumented style paths:

- Guitar: 62 native captures, 1,142 render calls, end-to-end parity 62/62, model failures 0; captured pattern/template families 0,1,3,4,5.
- Hook: 44 native captures, 301 rendered events, model failures 0.
- Lead Arps: 94 native captures, 420 rendered events, end-to-end parity 94/94, rhythm-stage coverage 58 captures, model failures 0.
- Neon Drive: 114 native engine runs, model failures 0, patterns 2,3,4,6,8,9,10,11,12,14,16,17,18,19 and gate modes 1,2.
- Rubycon Loop: 74 native engine runs, model failures 0, patterns 1..10, gate modes 1,2, with 33 runs exercising slot-swaps.

The captures come from repeated INSTANT generations rather than one frozen single-run trace. Style byte-state is unique across all Guitar and Lead Arps captures, and the Neon/Rubycon parameter receipts contain 188 distinct seed values across 192 engine records.

Canonical clean-room regression: products/riffer/tests/test_style_model_receipts.py

### Native MIDI serializer artifact matrix — VERIFIED 2026-12-06

The clean-room writer now round-trips five preserved native Riffer MIDI artifacts byte-for-byte:

- native_export_all.mid
- combined_native_export_20261205.mid
- fixed_seed_export_20261205.mid
- fixed_seed_final_note_map_20261205.mid
- fixed_seed_consumer_map_20261205.mid

All five native tracks use explicit status bytes rather than running status, so the exact native payload stream can be reconstructed from absolute ticks and raw event payloads. The rebuilt MIDI bytes match each source file exactly, including the native cleanup/EOT sequence.

Canonical regression: products/riffer/tests/test_native_midi_roundtrip_matrix.py

This closes serializer-format breadth across the preserved native artifact set. It does not yet prove that every visible style/internal factory profile has its own native MIDI export receipt.

This closes generator-level multi-seed/style parity for the five modeled style families. The preserved native serializer artifact matrix is also closed byte-for-byte; remaining serializer breadth is specifically native receipts for additional visible style/internal profile combinations.

Question: what does each visible style run, and which of those algorithms can be reproduced exactly?

### Routing in `0x8a8410` (STATIC VERIFIED, RUNTIME CONFIRMED)
`0x8a8410` seeds an MT19937 from the style seed (`style +0x70`) and maps the style name through `0x8a7b20`. It then jumps through `0xa5d4ac`.

| Id | Style | Case | Algorithm |
|---|---|---|---|
| 0 | Pulse | `0x8a8c64` | StepSequencer `0x8e4ae0` (see the sections above) |
| 1 | Hook | `0x8a9973` | two `0x8c74e0` pattern objects, then built in place |
| 2 | Guitar | `0x8a96b4` | `0x8be220(track, style, 0)` |
| 3 | Lead Arps | `0x8a96bb` | `0x8c2fb0(track, style, mt, scale)` |
| 4 | Bass Hooks | `0x8a912e` | built in place |
| 5 | Bass | — | first remapped to a random id from `0xa5d5d0 = {0,1,2,3,4,6,7}`. So case `0x8a9c00` (`0x8be220(…, 1)`) is unreachable from this path (INFERRED) |
| 6 | Neon Drive | `0x8a9c19` | engine `0x9e1d10` → core `0x9e0720` |
| 7 | Rubycon Loop | `0x8a96df` | engine `0x9e4220` → core `0x9e2880` |

Runtime check ([`probe_style_algos.gdb.py`](probe_style_algos.gdb.py), `evidence/style_algorithms_instant.jsonl`): 78 tracks from 12 INSTANT presses. Every style hit exactly its case and algorithm. INSTANT never draws "Bass".

Output profile of the committed note lists, before the fill pass:

| Style | Notes per track | Tags | Typical lengths (ticks) |
|---|---|---|---|
| Pulse | 15–19 | Normal | 68 / 74 |
| Hook | 11–15 | Lead, Normal | 78 / 156 |
| Lead Arps | 14–17 | Lead, Ratchet, Slide | 78 / 156 / 234 |
| Guitar | 15–20 | Open, Lead, PalmMute, AccentPalm, Slide | 78 / 156 |
| Bass Hooks | 6–25 | Normal, Tie, Slide | 50, plus long ties |
| Neon Drive | 16–32 | Normal or Staccato (whole riff) | 25–95 |
| Rubycon Loop | 22–32 | Normal or Staccato (whole riff) | 25–125 |

All notes fall inside the note range except for Neon Drive and Rubycon Loop, which can snap outside it.

### Neon Drive and Rubycon Loop engines (RUNTIME VERIFIED, bit-exact)
Both are self-contained engines that work in 960 PPQ. They take a request from `0x8a8410`:
- seed: `style +0x70`
- key: track `+0x8a9`
- pitch classes: the major scale `0xa5d604`, or the active scale's pitch classes when track `+0x8d8` is set
- range: `style +0x10/+0x14`
- channel: `style +0x64`
- variation: `style +0x30` (0.35 for Neon Drive, 0.25 for Rubycon Loop)

The wrapper builds the engine block:
- root = the lowest key note `≥ lo` (minus 12 if above 127)
- pitch classes made relative to the key
- 2 bars; family, pattern, gate mode and velocity offset all 0 (meaning "choose")

There is no MT19937. Every decision is `hash32(seed ^ salt)·2⁻³²` (`x^=x>>16; x*=0x7feb352d; x^=x>>15; x*=0x846ca68b; x^=x>>16`). The salts are ASCII tags: `STYL MOTF GATE VOIC G^XR tmka e|zp PHAS PHAT`, and `VOID..VOIP` for Rubycon.

Shared steps:
1. **Candidates.** Every note in `[lo, hi]` whose pitch class relative to the root is in the sorted, unique pitch-class set.
2. **Pitch.** A degree on a 7-step scale becomes `root + pcs[d%7] + 12·⌊d/7⌋`. When the set does not have 7 entries, the nearest pitch class to natural minor `0xa6f528` is used. The result is snapped to the candidate with the smallest pitch-class distance, then the smallest absolute distance.
3. **Velocity.** Pattern base + offset, clamped to `1..127`. The accent flag is `offset > 0`.

**Neon Drive** has 14 pattern records at `0x2030808` (stride `0x138`, vectors filled by the loader). Each record holds:
- id, family 1–5, tempo
- 7-step degrees, degree order
- active 1/16 steps with lengths in steps, gates, base velocity, velocity offsets
- humanize, 32 per-step degree overrides

Per run:
- family from `STYL`, then pattern from `MOTF`
- gate mode 2 (fixed 0.25 gate) with p = 0.2 (`GATE`)
- degree variation: ±1 with p = v/2, ±octave with p = 0.3v
- phase offset into the order (`PHAS`/`PHAT`)
- velocity humanize from an xorshift32 seeded with the seed
- legato clamp

The wrapper converts with `lround(x/960·400)`, clamps to the 32-step grid, and clamps legato again.

**Rubycon Loop** has 10 pattern records at `0x2031938` (stride `0x80`). Each record holds:
- a cycle of (slot, duration) pairs, where slot −1 is a rest
- staccato flag, gates A/B (B from a cycle threshold onwards), base velocity, velocity offsets per step
- two cycle lengths

Variation swaps up to two used slots to their octave partner (slot ±7) with p = v/2. The wrapper converts with integers: `start·5/12`, `(len·5+6)/12` with a minimum of 1, grid clamp, no legato pass.

In both styles, `0x8a8410` tags the whole riff `"Staccato"` when the engine reports gate mode 2, and `"Normal"` otherwise.

Evidence: [`probe_neon_engine.gdb.py`](probe_neon_engine.gdb.py) records the wrapper request, the engine block, the core events, the converted ticks and the pattern tables. `evidence/neon_rubycon_engines.jsonl` holds:
- 114 Neon Drive runs, all 14 patterns, both gate modes
- 74 Rubycon Loop runs, all 10 patterns, both gate modes, 33 runs with slot swaps

The models [`riffer_neon_drive_model.py`](riffer_neon_drive_model.py) and [`riffer_rubycon_model.py`](riffer_rubycon_model.py) reproduce the engine block, the header, every event and every tick with **0 mismatches**. Mutating a probability, the golden-ratio step, the rounding, the tick conversion, a salt or the snap rule makes the replay fail.

### Hook renderer (RUNTIME VERIFIED, bit-exact)
Case 1 builds the Hook riff from static item banks. It uses the generator's MT19937, seeded with `style +0x70` at the start of `0x8a8410`.

**Preamble** (`0x8a9973..0x8aa189`):
- `rel` = the sorted pitch classes of the candidate notes relative to the root `style +0x08`.
- The second, third, fifth and seventh are the first `rel` index equal to {1,2}, {3,4}, {7} or {10,11}. If none matches, the nearest index wins (first on a tie).

**Banks** (`0x8c74e0`): chosen by density `style +0x28`.

| Density | Items per bank |
|---|---|
| < 0.35 | 6 |
| < 0.72 | 8 |
| otherwise | 10 |

Bank 0 is rendered at offset 0. Bank 1 is rendered at offset 16 only when the loop is longer than 16 steps.

Items are `0x14` bytes:
- step, length (in steps), velocity weight
- keep flag, lead flag
- role: 0 root, 1 second, 2 third, 3 third+1, 4 fifth, 5 seventh, otherwise fifth+1

**Renderer `0x8c77d0`**, per item at `t = step + offset` (skipped when `t ≥ loop length`):
1. **Keep.** Unless `keep` is set or the step is late (bar 2, step > 11), keep with `p = clamp((0.5·d+0.5)·f2c + base, 0.05, 0.98)` in float32. `base` is `f34·0.16·d` off the beat and `(1−f34)·0.06` on the beat.
2. **Lead / downbeat.** For lead items, steps 0/8 or late steps: with `u > 0.55·d`, retarget to the root (steps 0/8, bar 1) or the fifth. Variation then follows only if `u ≤ 0.35·d`.
3. **Variation.** With `u < (0.7d+0.2)·f30`, step `uniform_int(±1)` (±2 when d > 0.7). A zero result is replaced by a coin flip. When d > 0.75, ±7 with `u < 0.15·f30`.
4. **Octave.** When d > 0.65 and `u < 0.16·f30+0.14`, octave direction is +1 if `u < 0.66`, else −1.
5. **Pitch** (`0x8ca610`). The scale index wraps over `rel` with octaves. The note is moved by `round((0.62·(hi−lo)+lo−note)/12)+dir` octaves, then snapped to the nearest candidate of the same pitch class (lower on a tie), or to any candidate if none match.
6. **Velocity.** `rint(weight·f48) + i58 + uniform_int(±i5c)`, clamped to `1..127`.
7. **Length.** `max(len,1)` steps, forced to 1 when d > 0.55 and `u < 0.1·f30`. Duration is `rint(f4c·steps·100)`, clamped to `12..180` ticks.
8. **Ratchet.** Only when flag `+0x6e` is set, steps = 1, d > 0.72 and `u < 0.14·f30+0.08`, inside `total beats`: two "Ratchet" notes 50 ticks apart, the second 10 velocity lower. Otherwise one "Lead" or "Normal" note.
9. **Side draws** (`0x8caab0`, results discarded). Draws are made under flags `+0x6b` (d > 0.62) and `+0x6c` (d > 0.72). They matter only to keep the RNG in sync.
10. **Pickup.** When flag `+0x6d` is set, d > 0.6, the step is off the beat and `u < 0.1·f34+0.05`: a 40-tick "GhostMute" root note one step earlier.

`u` is `generate_canonical<double>` (two MT draws). `uniform_int` is `0x8e46b0`. `0x8a8410` then sorts the events, applies legato to adjacent non-ratchet notes and commits them.

Evidence: [`probe_hook.gdb.py`](probe_hook.gdb.py) captures each renderer call. That includes the full `std::mt19937` state (624 words + index), the context block, the bank items, the appended `0x28`-byte events and the MT index afterwards. In `evidence/hook_renderer.jsonl` (44 calls, 301 events), [`riffer_hook_model.py`](riffer_hook_model.py) reproduces every event field, the tag, the preamble indices and the final MT position with **0 mismatches**. Removing the side draws, the octave direction or the rounding, or breaking the preamble, makes the replay fail.

At Hook's preset (`d = 0.68`, f2c 0.78, f30 0.32, f34 0.82, flags `+0x6b..+0x6e` = 1,1,0,1), several branches can never fire: ratchet, the `+0x6c` side draws, ±7, ±2 steps and the pickup. They are modelled from the decompile and statically checked, but not exercised.

### Lead Arps `0x8c2fb0` (RUNTIME VERIFIED end to end, bit-exact)

**Stage 1: mode selection.**
`0x8c2fb0(track, style, mt, scale notes)` first prepares its inputs:
- loop steps `N = round(total/step)` (32 for the 8.0/0.25 defaults), half `max(1, N/2)`
- the root (`style +0x08`) clamped into the range and snapped to the nearest scale note

It then builds nine float32 weights from the style knobs: `d = +0x28` density, `a = +0x2c`, `b = +0x30`, `c = +0x34`.

```
a·.08+.10  c·.05+.12  (1−a)·.10+.13  c·.08+.10  d·.12+.07  (1−d)·.14+.12  b·.06+.08  d·.06+.10  .14·d+.08
```

`0x8d61a0` picks the mode with one `generate_canonical<float>` (a single 32-bit MT draw). It returns the first index whose running sum is at least u·Σw. A second float roll sets the sub-variant:

| Mode | Sub-variant |
|---|---|
| 0 | u ≥ .5 → 4, else 0 |
| 1 | u < .5 → 2, else 0 |
| 2 | u ≥ .55 → 2, else 1 |
| 3 | u < .55 → 6, else 3 |
| 4 | u < .2d+.55 → 8, else 4 |
| 5 | u < .5 → 7, else 2 |
| 6 | u ≥ .55 → 3, else 1 |
| 7 | u ≥ .55 → 5, else 3 |
| 8 | weighted pick {.25,.25,.13,.12,.25} into `{4,9,1,6,8}` |

Modes 0–7 then dispatch through `0xa5d500`. Each mode body combines rhythm and contour primitives (`0x8d63b0`, `0x8d64d0`, `0x8d65c0`, `0x8d6b90`, `0x8d6c80`, `0x8d6ee0`) into segment lists with `0x8d66b0`/`0x8d6d60`. Further passes and three render calls follow: `0x8d58c0`, `0x8d5f50`, `0x8d4170`, then sorting with `0x8d8cd0`/`0x8d8a50`.

Evidence: [`probe_lead_arps.gdb.py`](probe_lead_arps.gdb.py) records the style, the full MT state, the scale notes, the mode and sub-variant with the MT index at the first phrase-loop pass, and the committed notes (Lead/Slide/Ratchet). [`riffer_lead_arps_model.py`](riffer_lead_arps_model.py) reproduces mode, sub-variant and MT position for all 36 captured calls (`evidence/lead_arps_calls.jsonl`, 544 notes).

At the Lead Arps preset (d 0.78, a 0.74, b 0.45, c 0.62), the captures were mode 4 in 34 of 36 calls, with one call each of modes 3 and 5.

**Stage 2: rhythm cells (RUNTIME VERIFIED, bit-exact).** Rhythms are lists of 12-byte `{start step, length, f32 value}` cells.

They come from static tables (short when half ≤ 8, long otherwise):

| Primitive | Short table | Long table |
|---|---|---|
| P1 `0x8d63b0` | `0xa5dbdc` | `0xa5dc18` |
| P2 `0x8d64d0` | `0xa5dc90` | `0xa5dcb4` |
| P3 `0x8d65c0` | `0xa5dd08` | `0xa5dd38` |
| P4 `0x8d6b90` | `0xa5dd80` | `0xa5dda4` |
| P5 `0x8d6c80` | `0xa5ddf8` | `0xa5de1c` |
| P6 `0x8d6ee0` | `0xa5de58` | `0xa5de88` |
| P7 `0x8d6fe0` | `0xa5dfa8` | `0xa5dff0` |
| inline (mode 6) | `0xa5dee8` | `0xa5df24` |

Two helpers operate on them:
- `0x8d58c0` clips cells to the half-loop: it drops cells starting at or after `half`, clamps lengths to `1..half−start`, and stable-sorts by start.
- `0x8d6d60` shifts every start by k, then clips.

The mode bodies (`0xa5d500`) offer these candidates:

| Mode | Candidates |
|---|---|
| 0 | P1, P2, P3 |
| 1 | P2, P4, P5 |
| 2 | P5, P5+1, P2 |
| 3 | P4, P2 |
| 4 | P6, P3 |
| 5 | P5, P5+2 |
| 6 | inline, P5 |
| 7 | P1, P2, P5 |
| 8 | P3, P6, P4 |

Building the two rhythms:
1. `uniform_int(0, n−1)` picks one candidate.
2. If `a ≥ 0.35` or the candidate has fewer than 5 cells, P7 is appended when `a > 0.8` and half > 7. Otherwise every other cell is kept.
3. When `c > 0.65`, a float roll below `clamp(d)` shifts the rhythm by 1.
4. Clipping gives rhythm A.
5. The sub-variant then sets rhythm B (switch `0xa5d520`):

| Sub-variant | Rhythm B |
|---|---|
| 1 | P7 |
| 2 | A+1 |
| 5 | P2 if a ≤ 0.5, else P7 |
| 6 | P4 |
| 8 | P6 |
| 9 | P3 |
| otherwise | A (P2 if A is empty) |

Result: candidates, picked index, A, B and MT position match all 29 calls captured with the stage probe (modes 3/4, sub-variants 3/4/8).

**Stage 3: contours.**
- Contour A is the per-mode degree list from `0xa5d544` (mode 4 → `0xa5ebf0 = 0,7,4,5,2,4,0,7`). When the list is longer than 4 and a float roll is below 0.25, it is rotated left by `uniform_int(0,2)`. `0x8d5f50` then cycles it to rhythm A's length.
- Contour B depends on the sub-variant (switch `0xa5d564`):

| Sub-variant | Contour B |
|---|---|
| 0 | A + (i%3 == 0) |
| 2 | A ± 1, with +1 for the first half |
| 4 | A + 7 |
| 5 | `max(0, 4 − A[n−1−i])` |
| 7 | `max(0, 4 − A[i])` |
| 1, 3, 6, 8, ≥ 9 | a static list cycled to length (`0xa5ece0`, `0xa5ed14`, `0xa5e0f4`, `0xa5e110`, `0xa5ed30`) |

  The last element of contour B is always set to 0.
- From the second section on, a roll below clamp(`+0x30`) adds 1 to both contours.

**Stage 4: renderer `0x8d4170`.** It outputs 48-byte events `{double start beat, double dur, note, vel, step, sub-index, accent, tag}`. For each cell:
1. Step `t = start + pos`, length clipped to the loop.
2. Degree from the contour; an octave +1 for (flag and (mode 8 or sub-variant 4/9)), and another +1 when d > 0.75 and `u < 0.3b`. The degree is wrapped over `rel` with octave carry.
3. The note is the nearest scale note to `root + rel[deg] + 12·oct` (lower note on a tie).
4. Ratchet: needs flag `+0x6e`, length ≥ 2 and d > 0.68, then `u < 0.25·d·b + 0.1`. Under flag `+0x6b` with flag set, it is only allowed before step `2·half−4`. A ratchet gives 2 sub-notes tagged "Ratchet".
5. Gate is `max(f4c·len·step/count, 0.001)`.
6. Velocity is `roundf(v·f48·16) + i58 + uniform_int(±i5c)`, clamped to `1..127`. Accent is `v ≥ 0.86`.
7. "Slide": needs `+0x6b`, flag set, not a ratchet, and d > 0.7, then `u < 0.12b + 0.05`.
8. Discarded rolls are made under `+0x6c` when d > 0.82.

**Stage 5: sections and notes.**
- Sections of `2·half` steps each re-run stages 2–4: A at `pos` with flag 0, B at `pos+half` with flag 1. A leftover tail renders the `0xa5dbb0` cells with contour [4, 0].
- The events are stable-sorted by start and merged: an overlap cuts the earlier note (minimum 0.001 beats), and at the same start the louder note wins.
- Conversion to notes: tick = `rint(beat·400)` on the 3,200-tick grid, pitch and velocity clamped, attribute record `{vel, accent, 1, sub-index, step, tag}`.

**Evidence and result.** The probe now also captures every renderer call: cells, contour, arguments, pitch context and appended events.
- `evidence/lead_arps_calls.jsonl` holds 94 calls: modes 3/4/5 with sub-variants 2/3/4/6/7/8.
- `generate()` reproduces the committed notes (tick, length, pitch, velocity, accent, sub-index, step, tag) and the final MT position for **94/94** calls, from only the entry MT state, the style object and the scale notes.
- The 29 render-level captures also match every intermediate: 420 events.
- Mutating the rounding, the contours or the note conversion breaks the replay.

Remaining inputs:
- The relative pitch-class set comes from the runtime-built scale table `0x8cd400` (style `+0x0c`). Only Minor was observed.
- Modes 0/1/2/6/7/8, the thinning/extension branches (`a < 0.35`, `a > 0.8`), the `c > 0.65` shift, the multi-section path and the tail are modelled from the code but were not exercised at the Lead Arps preset.

### Guitar `0x8be220` (RUNTIME VERIFIED end to end, bit-exact)
Guitar never touches the generator's MT19937. It runs its own xorshift32: `x^=x<<13; x^=x>>17; x^=x<<5`, with 0 → `0xa341316c`, seeded from style `+0x70`. A uniform draw is `(x & 0xffffff)·2⁻²⁴` in float32.

Note records are 28 bytes: `{step, len, degree, kind, b0, b1, b2, b3, x5, x6}`.

1. **Setup.**
   - Pool = every note in `[lo, hi]` whose pitch class relative to the root is in the `0x8cd400` scale set.
   - Base = the root-pitch-class note nearest `lround(0.33·(hi−lo)+lo)`.
   - One draw picks template `x % (6 − !+0x6d)`; when `+0x6d` is off, ids ≥ 2 shift up by one. The templates come from switch `0x8be6ac`; their record heads are in `.rodata` near `0xa5cfd0`.
2. **Filter.**
   - Keep probability = `clamp(0.18·d + (0.68·a + 0.18))`.
   - When `d ≤ 0.34`, degrees are folded (6 → 5, |deg| > 7 → 7/−5) and kinds become 4/6.
   - Records with b1 that are off steps 0/8 are dropped by a roll. Kind 8 is dropped when `+0x6d` is off.
3. **Sort 1 and extras.** Sort, then `d > 0.62` may append `(7,1,0,4)` (roll below `clamp(0.35c+0.25)`), and `d > 0.72` appends `(15,1,7,6)`. Then sort 2.
4. **Even bars.** The list is deduped one record per step; the later record wins unless only the earlier one has b0.
5. **Variation (odd bars).**
   - Steps ≥ 12 are dropped when d > 0.24.
   - Records with b2 roll below `clamp(0.7b + 0.35d)`. The first such roll re-pitches from `0xa5db8c = {0,3,5,7,10,12,7,5,0}`: always from step 8 on, below that with a further roll < 0.45.
   - When d > 0.55, a roll < 0.35 flips kind 4 → 6 and other kinds → 7.
   - Step 10 becomes the fifth when d > 0.5.
   - Bar-end records are appended (depending on `d < 0.35`), kind 8 → 4 when `+0x6d` is off, then sort 3 and a last-wins dedupe.
6. **Render** (`0x8ccdf0`): bars of `lround(4/step)` steps alternate between the even and odd lists. For each record:
   - note = nearest pool note to the octave-folded `degree + base`
   - velocity = `lroundf(clamp(f48)·w·18) ± xorshift(i5c) + i58`, where w is 1/0.55/0.22/0 by beat position, +0.65 with b0
   - gate = `max(clamp(f4c, 0.05..1)·step·len, 0.1·step)`
   - a slide second note at `base + x5` when b3 and `+0x6b` are set; kind → 2
7. **Events → notes.**
   - Drop out-of-range events, stable-sort by start with ε = 1e-9, and merge equal starts (b0 wins).
   - When `+0x68` = 0: clamp note, velocity and duration. Otherwise: legato.
   - Commit only non-kind-8 events, on ticks `rint(beat·400)`. The tag comes from `0x1ff88f8` via the `RELATIVE` relocations: Normal, Tie, Slide, Ratchet, PalmMute, AccentPalm, Open, Lead, Ghost, Hybrid.

Evidence and result: [`probe_guitar.gdb.py`](probe_guitar.gdb.py) captures the style, the scale set, the template, every sort input, every render call (with xorshift state before and after) and the committed notes. In `evidence/guitar_calls.jsonl` (62 calls, templates 0/1/3/4/5), [`riffer_guitar_model.py`](riffer_guitar_model.py) reproduces every stage input, all 1,142 render events and the committed notes of **62/62** calls from only the style object and the scale set.

At the preset (d 0.64, a 0.76, b 0.34, c 0.58, flags `+0x6b..+0x6e` = 1,1,0,1) these parts are not exercised; they are modelled from the code:
- the low-density branches
- the `d > 0.72` extras
- template 2
- the b0 rule of the first dedupe, which never meets equal steps
- the octave fold, which never leaves the range
- the `+0x68` legato branch
- the inline ratchet path `0x8c0efc` (d > 0.68), which raises `NotImplementedError` in the model

### Bass Hooks `0x984150` — verified pattern/scale/event layer (2026-12-04)

The visible Bass Hooks case does **not** use the wrapper MT19937 for its internal pattern generation. The dedicated engine at `0x984150` has its own SplitMix64 state seeded from style `+0x4c`. This section deliberately covers only parts that are independently verified; the later per-note pitch mutation/filter stage is still open.

**Verified RNG.** The engine uses the standard SplitMix64 finalizer:

- state starts from `uint32(style +0x4c)` widened to 64 bits
- density selection uses `state = seed + 0x3c6ef372fe94f82a`
- pattern selection uses the density-selection state plus one `0x9e3779b97f4a7c15` step
- finalizer: `x ^= x>>30; x *= 0xbf58476d1ce4e5b9; x ^= x>>27; x *= 0x94d049bb133111eb; x ^= x>>31`

This is proven against the binary and the frozen runtime captures; the earlier MT19937 attribution for Bass Hooks was stale.

**Density/profile selection.** The density input is `style +0x20` (not `+0x28`). It is clamped to `0..1` and selects one of three static ID lists:

| Density | IDs |
|---|---|
| `< 0.35` | `1, 5, 10, 9, 13` |
| `0.35 .. 0.72` | `2, 3, 7, 8, 11, 12` |
| `> 0.72` | `3, 4, 6, 7, 11` |

The random index is `splitmix64(seed + 0x3c6ef372fe94f82a) % len(ids)`. Boundary semantics are exact: `0.35` and `0.72` stay in the middle bucket.

**Pattern bank.** `0x202eea0` points to a 52-record bank: 13 profile IDs × 4 records, each record 0x20 bytes with two pattern-string pointers at `+0x10/+0x18`. The live bank is frozen in `evidence/bass_profile_bank.json`; all 52 records were dumped from the running process, not inferred from output.

With the normal negative request selector (`request +0x10 < 0`), the record index is `splitmix64(seed + DELTA + GAMMA) % 4`. A non-negative selector takes `selector % 4` directly.

**Pattern parser `0x98e620`.** The parser clamps the string length to 16 and accepts exactly `O/X/Y/o/x`. It converts each source index to `index * 0.25`, snaps with the C/C++ `round()` function to the normalized grid, clamps to `[0, 4-grid]`, then stable-sorts and merges duplicate onsets. Flags are exact: `X/O` set the strong bit, `o/O` set the accent/open bit, while `Y` is a valid onset with neither flag. The raw fourth 32-bit field is derived from the source record and is intentionally not given a semantic name yet.

**Timing grid.** Entry normalization chooses the nearest of `{1.0, 0.5, 0.25, 0.125}` with the same tie behavior as the binary; the parser then calls `round@plt` on `onset/grid`.

**Scale table.** `0x202eec0` contains 68 outer slots; slot 0 is unused and 67 live vectors are initialized in the engine's static construction block. `style +0x04` selects the scale index; valid values are `1..67`, with invalid/zero input falling back to 1. The frozen table is stored in `evidence/bass_scale_sets.json`. The model converts the selected pitch-class set into an inclusive MIDI candidate pool over the normalized `[low,high]` range, using the high endpoint as the pitch-class reference. The base-note pass chooses the degree-0 candidate nearest to the 30%-range target. These scale/base-pool rules are decompile-verified and covered by model tests; full per-note Bass pitch mutation remains open.

**Engine event contract.** Bass Hooks internally builds 72-byte records (9×8-byte slots) and exports the first 56 bytes. In the shared dispatcher those seven 8-byte fields map to the common note record as follows: event[0]=start, event[1]=duration, event[2].low32=pitch, event[3].low32=style metadata, event[3].high32=tag ID, event[4].byte0=1, event[4].byte1=variation/accent flag, event[4].high32=0, event[5].low32=`round(start*4)`. The later renderer computes velocity. Tag ID 2 is observed in the runtime/UI captures as `Slide`; other tag IDs remain conservatively unnamed until their table is independently resolved.

The 10 canonical runtime captures in `evidence/bass_hooks_calls.jsonl` show that the selected pattern is then subject to a later `filter + mutate + add` stage: some pattern onsets are dropped, and extra onsets are inserted. That later stage is now independently bit-exact for both post branches; see the dedicated post-loop verification section below.

**Evidence/model:**
- `evidence/bass_hooks_calls.jsonl` — 10 real runtime Bass Hooks calls with the exported 56-byte events
- `evidence/bass_profile_bank.json` — frozen 52-record pattern bank
- `evidence/bass_scale_sets.json` — frozen 67 live scale vectors
- `riffer_bass_hooks_pattern.py` — deterministic RNG/pattern/scale model
- `test_bass_hooks_pattern.py` — 14 independent tests, all green

### Bass Hooks post-pattern stage `0x985450..0x9857b0` — static control-flow verified (2026-12-04)

A deeper pass through the dedicated Bass Hooks engine now closes an important part of the previously open `filter + mutate + add` block, but **not** its final probabilistic semantics. The binary shows the following concrete pipeline after the pattern-string parser:

1. The selected pattern records are converted into normalized 16-byte entries and copied into a working vector.
2. The working vector is traversed against another ordered onset vector. For each source onset, the engine searches the nearest candidate using absolute onset distance. The comparison threshold at `0xa5d3c0` is exactly `1e-9`, so this stage is effectively an exact-onset association/deduplication pass at floating-point tolerance.
3. When the working vector has multiple entries, the engine performs stable in-place removal with `memmove(..., -0x10)` semantics: one 16-byte entry is removed while preserving the remaining order.
4. The same dedicated SplitMix64 state continues through this stage. At `0x9856f1` and `0x985a20` the engine advances the state by `GAMMA` and applies the standard finalizer before comparing the resulting unit draw against a stored threshold.
5. A successful stochastic branch copies the source entry metadata (`+0x08/+0x0c`) into the selected working entry; the neighboring branch removes an entry. This proves that the stage is not merely deterministic pattern parsing: it conditionally mutates/removes generated entries.

The exact meaning of the probability thresholds and the conditions selecting the competing branches are still **OPEN**. In particular, we do not yet claim that the observed removal probability is simply a function of `style +0x20`; the engine has already derived several clamped floating-point controls from the style/request before entering this loop.

**New evidence:**
- `objdump` of the installed Riffer 4.1.0 binary, `0x984150..0x985b35`
- `0xa5d3c0 = 1e-9` exact floating-point constant
- repeated SplitMix64 finalizer at `0x9856f1` / `0x985a20`
- `memmove` removal path at `0x985776`

**Confidence:** VERIFIED structurally from the binary; runtime bit-exact parity of this sub-stage remains OPEN. *(Superseded by the next section, which closes it at RUNTIME level.)*

### Bass Hooks engine `0x984150` end to end (RUNTIME VERIFIED, bit-exact, 2026-12-04)

[`riffer_bass_hooks_model.py`](riffer_bass_hooks_model.py) `engine(request, config, config_vec)` reproduces the engine from the raw blocks (RDX = request 0x50 bytes, RCX = config 0x30 bytes plus its 0x18-byte range vector at `+0x20/+0x28`) to the exported 0x38-byte events at `out +0x68/+0x70`. It reuses the pattern bank, scale sets and parser of `riffer_bass_hooks_pattern.py`.

**Corrections to the section above.** The scale pool's pitch-class reference is the root `request +0x00` (clamped 0..127), not the high endpoint; the two agree only when `high ≡ root (mod 12)`. The variant selector is `config +0x10`. Velocity is set by the engine (`+0x14`), not by a later renderer. `+0x18` is `request +0x40` clamped to 1..16, and `+0x1c` is the onset's accent flag, or 2 for a slide.

**Request fields** (float fields clamped to 0..1):

| Offset | Meaning |
|---|---|
| `+0x00` | root |
| `+0x04` | scale index |
| `+0x08/+0x0c` | low/high (sorted, clamped) |
| `+0x10` | length in beats: `max(1/16, round(len·16)/16)`; non-normal → 8 |
| `+0x18` | grid, snapped to {1, ½, ¼, ⅛}; invalid → ¼ |
| `+0x20` | density *d* |
| `+0x24/+0x28/+0x2c/+0x30` | four controls *a, b, c, e* |
| `+0x34` | length factor |
| `+0x38` | base velocity (<2 → 1, ≤127) |
| `+0x3c` | velocity spread *r* (0..126) |
| `+0x40` | `+0x18` value (1..16) |
| `+0x44` | legato byte |
| `+0x45` | slide byte |
| `+0x46` | bend byte |
| `+0x47/+0x48` | post-stage bytes (ghost / ratchet; runtime verified below) |
| `+0x4c` | seed |

**Config fields:**

| Offset | Meaning |
|---|---|
| `+0x00` | profile override (0 = by density) |
| `+0x04` | merge/variation probability *p* |
| `+0x08/+0x0c` | two clamped controls |
| `+0x10` | variant selector (<0 = draw) |
| `+0x14` | pick-up enable byte |
| `+0x18` | range-cap weight |
| `+0x20` | vector of {start, length, pitch cap} ranges |

**RNG.** There is one SplitMix64 state, *S₀ = seed + γ*. A draw is *S += γ* followed by `mix(S)`. A unit draw is `(mix >> 11)·2⁻⁵³`. Density selection *sets* `S = seed + 2γ`. Several sites peek at *S+2γ* or *S+3γ* without storing it: the thinning scores, the shift index, the pick-up index, the bend pair and the e28 leap. Exception: the bar ≥2 leap pick **keeps** *S+2γ* (asm `0x987f92..0x987fdb`, stored at `0x9880f2`). Floats are compared in float32 exactly where the asm uses `ucomiss`: density 0.35/0.72/0.3, *a* 0.55, *c* 0.55, and the pick-up probability `(d−0.7f)·0.65f`.

**Profiles.** The pointer table VA `0x2016c08` holds 13 structs, dumped live. Each has *d0* (length scale), *d1* (slide probability), *d2*, *d3* (bend probability), a flag byte (record `+0x39`), and two interval sequences `+0x28` (even bars) and `+0x40` (odd bars) in semitones. Unknown ids fall back to VA `0x202ea80`, which is the id-3 struct.

**Per bar *k*** (loop while `4k < total − 1e-9`):

1. **Patterns.** Parse A and B.
   - Even bars use A; an empty A gives {0, strong}.
   - Odd bars merge: drop each A onset absent from B with probability *p*. Then, for each B onset, draw once: if the onset is present, copy B's flags with probability *p*; otherwise append it with probability *p*. Sort. An empty result gives {0.5, strong}.
2. **Thinning.** The target is `lround(n·(0.18d + (0.72a + 0.45)))`, set to `floor(4/grid)` if it exceeds that, and `<2 → 1`. While over target, remove the entry with the minimum score over j ≥ 1. The score is `(on-beat ? w+1.5 : 1.25c+w) + 0.5·accent + 0.35·u(S+jγ)`, where w = 5 if strong, else 1 (VA `0xa63390`). *S* advances by (n−1)γ.
3. **Fill.** While under target, pick a uniform grid slot not yet present. If *c* > 0.55f, prefer slots with fractional beat in (0.2, 0.95) (a second draw). The new entry is strong iff it falls on an even beat.
4. **Shifts** (k ≥ 2). Repeat `floor(2·(0.75d+0.25)·b) + 1` times: with probability `(0.75d+0.25)·b`, move entry 1+`mix(S+2γ) % (n−1)` by ±grid (sign from the next draw). The move happens only if the new onset is in [0, 4) and free.
5. **Pick-up** (d > 0.72f, grid ≥ ¼, config `+0x14` set, *a* > 0.55f). With probability `(d−0.7f)·0.65f`, add one free `onset − 1/8` copy. Then sort.
6. **Range drops** (config vector non-empty and weight > 0). A weak entry inside a range is dropped with probability `0.48·weight`.
7. **Per event.** Pick the interval in this order:
   - the profile sequence;
   - odd bars only: bar 0's intervals, used with probability 1−*p*;
   - k ≥ 2: the stored bar intervals, or with probability `(0.65d+0.2)·b` a leap from `{0,2,3,5,7,10,12,19}` (VA `0xa6469c`);
   - event 0 forced to 0;
   - on even beats, with probability `(0.82−0.22d)·cfg3`, replaced by 0 or 7 (0.76);
   - low-density and odd-bar octave rules;
   - a final `% 12` with probability `1 − clamp((0.7d+0.3)·cfg2 [+0.18 on odd bars])`.

   Intervals 1–2, 3–4 and 10–11 snap to the scale's nearest second, third and seventh. Pitch is the pool note nearest to base + interval, with ties going low on even bars and high on odd bars; then clamped to the range. Velocity:
   - is `base ± spread` (`mix % (2r+1)`);
   - strong and on-beat events get an accent (probability `0.65e+0.35`, +`lround(20e)`);
   - unaccented off-beat events lose `lround(5c)`.

   A slide (if enabled, interval > 1 semitone, probability `d1·(0.75d+0.25)`) sets `+0x1c = 2`, `+0x30 = 1` and `+0x34 = previous pitch`. A bend (if enabled, probability `d3·(0.8d+0.2)`) sets `+0x2c = ±50/±100`. The first bar of each parity stores its intervals for later bars.

**Post.**
- Sort by (onset, `+0x24`) and keep the first of equal onsets.
- Length is `min(cap, gap to next onset)`. The cap is the grid, 1.5·grid, 2·grid or the gap, chosen by accent and profile flag. Multiply by `clamp(d0·len_factor·0.82 + 0.18, 0.1, 1)`, round to 1/16 (minimum 1/16) and fit to the total. Legato cuts the length at the next onset.
- Export clamps pitch, velocity (1..127) and `+0x18` (1..16), and re-rounds onset and length.

**Runtime evidence.** [`probe_bass_engine.gdb.py`](probe_bass_engine.gdb.py) captures every stored RNG state (hardware watchpoint on the engine's `[rsp]`), the A/B parses, the sort inputs (per-bar lists at `0x987548`, odd merges at `0x985d36`) and the exported events. `RIFFER_BASS_OVERRIDE` patches request/config fields at entry; the recorded blocks are the patched ones.

| File | Content |
|---|---|
| `evidence/bass_engine_calls.jsonl` | 32 UI captures (INSTANT, 2 bars) |
| `evidence/bass_engine_overrides.jsonl` | 67 override captures (`evidence/bass_engine_patches.json`: 3–8 bars, densities 0.1–0.95, grids ⅛–½, scales 1/4/7/20, profile/variant overrides, slide/bend/legato/spread off) plus the live profile and scale tables |
| `evidence/bass_engine_post_a.jsonl` | branch-forced runtime capture with request `+0x47=1`, `+0x48=0`, density 0.95, profile 4 |
| `evidence/bass_engine_post_b.jsonl` | branch-forced runtime capture with request `+0x47=0`, `+0x48=1`, density 0.95, profile 4 |
| `evidence/bass_engine_post_threshold_matrix.jsonl` | 73 runtime captures spanning density thresholds 0.549/0.55/0.551 and 0.679/0.68/0.681/0.95, all three post-bit combinations, profiles 1/4/13 |
| `evidence/bass_engine_post_scale_matrix.jsonl` | 38 runtime captures spanning scales 1/4/20/67 at densities 0.55/0.68 with all three post-bit combinations and profiles 1/4 |

`deep_re_verify.BassHooksEngineTests`:
- end to end 99/99 bit-exact (padding bytes `+0x22/+0x23/+0x31..+0x33` masked);
- per-bar onset lists 322/322;
- final RNG state 99/99;
- constants and live tables checked against the binary;
- six mutations each break the replay.

### Bass Hooks post-loop stages +0x47/+0x48 — RUNTIME VERIFIED, bit-exact (2026-12-05)

The previously open post-loop branches are now closed at the engine level.

**request +0x47 — ghost stage, LAB_00a892b3.**
- Active for density >= 0.55.
- Per bar, advances the same SplitMix64 state by one gamma step and tests clamp(0.28*d + 0.12).
- On a hit, chooses a free 1/16 slot in the current bar; when multiple slots are available, the next SplitMix64 state selects the slot modulo the free-slot count.
- Appends a short kind-8 event at the base pitch with velocity >> 1 (minimum 1), unchanged channel, and 1/16 duration.

**request +0x48 — ratchet stage, LAB_00a89b20.**
- Active for density >= 0.68 and profile d2 > 0.
- Per bar, advances the same SplitMix64 state and tests clamp(d2*(0.65*d + 0.35)).
- Selects an eligible existing note with room for an onset at +1/8; when multiple candidates exist, the next SplitMix64 state selects the candidate modulo the candidate count.
- The selected note becomes kind 3; a duplicate is added 1/8 later with velocity reduced by 7 and i24=1.

Both stages preserve the exact RNG progression and feed into the existing equal-onset cleanup and length/export pass.

**Independent runtime verification against the installed Riffer 4.1.0 binary:**
- post_a=1, post_b=0: end-to-end 1/1, per-bar lists 2/2, RNG 1/1.
- post_a=0, post_b=1: end-to-end 1/1, per-bar lists 2/2, RNG 1/1.
- Combined post_a=1, post_b=1 case: end-to-end 1/1, per-bar lists 4/4, RNG 1/1.
- Threshold/profile matrix: `73/73` end-to-end, `146/146` per-bar lists, `73/73` RNG-end replay.
- Scale matrix: `38/38` end-to-end, `76/76` per-bar lists, `38/38` RNG-end replay.

Evidence is frozen in the two branch captures plus the threshold/profile and scale matrices above. `deep_re_verify.BassHooksEngineTests` contains regressions for all four evidence sets.

### Confidence
- VERIFIED (runtime, bit-exact): the whole Bass Hooks engine path above, including routing, the dedicated SplitMix64 RNG, profile/variant selection, the 52-record pattern bank, the parser including `Y`, 67 scale vectors, pitch pool and base note, the merge/thinning/fill/shift/pick-up stages, intervals, pitch, velocity, slide, bend, lengths, the +0x47 ghost stage, the +0x48 ratchet stage, and export.
- INFERRED (decompile only; not reached by any capture): config range drops and pitch caps, empty-pattern defaults, the duplicate-onset rule for `+0x20 == 0` records, the even/odd pitch tie rule (no equidistant tie captured yet), and that "Bass" (id 5) never reaches case `0x8a9c00`.
- OPEN: final wrapper parity and additional rare post-stage combinations outside the verified threshold/profile/scale matrices.

## License gate / controlled runtime unlock test — 2026-12-05

The unlicensed Riffer build exposes a persistent license-manager state byte and the UI gates use that byte directly. This was analyzed for the local reference instance only; no online license service was forged. The current local reference binary still contains the experimental 3-byte patch at `0x85cf60`; the pristine original is preserved as `/home/kruzi/.local/opt/audiomodern/riffer4/Riffer 4.orig-20261205`. Live verification in this pass shows that this byte patch does not itself write `1` back to the cached `0x2021ea0` field, so it must not be described as a verified permanent unlock.

### Static layout (VERIFIED)
- License manager global object: `0x2021e90`.
- Active-state field: `object +0x10`, i.e. `0x2021ea0`.
- Initialization clears the byte (`mov byte ptr [rbx+0x10], 0`) and later reaches `0x85cf60`, where the original instruction was `mov byte ptr [rbx+0x10], al`.
- The local RE reference is patched at `0x85cf60`: original bytes `88 43 10` are replaced by `0c 01 90` (`or al, 1; nop`). Static analysis confirms the patch preserves instruction length, but the modified instructions no longer store AL into `[rbx+0x10]`; therefore the patch bytes alone do not prove an active-state write.
- The export/preset gate at `0x5357e0` reads `0x2021ea0` and branches to the locked path when it is zero.
- The generic string/resource comparison helper around `0x3f0b20` was **not** patched globally because it is used beyond the license path.

### Runtime test (VERIFIED)
`riffer_license_test_shim.c` builds `/tmp/riffer-license-test-shim.so` and, via `LD_PRELOAD`, reasserts `AMLicenseManager+0x10 = 1` only in the isolated test process. The log captured a real transition `before=0 → after=1`; the reference application otherwise resets the byte during initialization, confirming that the state is live rather than a static UI constant.

The isolated `LD_PRELOAD` test used a separate `HOME`/`XDG_CONFIG_HOME` and successfully reasserted the cache field in that test process. The focused regression test (`test_license_runtime_patch.py`) verifies only the patch bytes, backup integrity, and cache-field address relationship; it does not prove a persistent runtime unlock. Current live verification reproduces the locked cache state unless a runtime shim explicitly writes the field. The pristine original binary remains available at `/home/kruzi/.local/opt/audiomodern/riffer4/Riffer 4.orig-20261205`.

`restore_riffer_reference_unlock.py` restores the pristine reference after first verifying both the backup and current patched hashes; `verify_riffer_reference_unlock.py` checks that the permanent patch bytes are present.

### Scope / confidence
- **VERIFIED:** license-state field, writer, UI gate, experimental local patch bytes, isolated runtime shim behavior, and pristine backup/restore path.
- **NOT VERIFIED:** that the current 3-byte binary patch alone produces a persistent unlocked runtime state or enables the export UI without the runtime shim.
- **NOT claimed:** a valid commercial license, any server-side entitlement change, or a portable patch for unrelated binaries/builds.

## Descriptor lane roles — 2026-12-06

The generator configuration lanes +0x34, +0x38, +0x3c and +0x4c are structurally
closed at the binary data-flow level. Runtime differential coverage then closed
the three directly observable output lanes.

- +0x34 / +0x38 feed the degree/integer stochastic selector at 0x8e8f50 and
  write descriptor +0x00. A targeted runtime matrix of 32 calls at each of
  0.0/0.5/1.0 produced distinct +0x00 distributions for both lanes.
- +0x3c feeds the octave/vertical-displacement path and writes descriptor +0x04.
  A targeted runtime matrix of 32 calls at each of 0.0/0.5/1.0 produced
  distinct +0x04 distributions.
- +0x4c feeds the secondary log/RNG threshold and changes descriptor +0x00.
  Values 0.0/0.5/1.0 were exercised in 31 calls each; a deeper 222-row matrix
  shows distinct +0x00 distributions while descriptor +0x0a remains zero in the
  targeted activation window. Its product/UI semantic name therefore remains open.
- Exact visible/UI semantic names remain open and are not inferred from the
  binary alone.

Broader descriptor runtime evidence:
- 199 real descriptor-builder calls are accepted by the clean-room descriptor
  checker with 0 model failures.
- Canonical targeted evidence:
  evidence/descriptor_targeted_runtime_20261206.jsonl
- Canonical broader evidence:
  evidence/descriptor_lanes_runtime_20261206.jsonl

See products/riffer/docs/DESCRIPTOR_LANES_2026-12-06.md and
products/riffer/tests/test_descriptor_lane_runtime.py for the canonical receipt
and regression anchors.

## Root fallback 0x8daa60 — 2026-12-06

The root fallback is structurally closed but still lacks a native runtime trigger
receipt in the current FILL harness.

- Direct call sites: 0x8ac38f and 0x8accb2 only.
- It receives a note/pitch lookup object plus three integer constraints.
- It derives bounded working limits, probes a baseline candidate through 0x841590,
  then scans successive positive offsets.
- The scan is bounded by 0x19, giving at most 24 increments.
- Each candidate is resolved through the ordered note/pitch lookup helper
  0x841590 and the result is clamped back into the requested bounds.
- 0x841590 performs bounded 0..127 ordered-tree lookup; it is not the source of
  randomness for this fallback.
- The FILL root-selection path is known to reach 0x8daa60 only when neither an
  unmuted note nor a scale pitch occupies the selected key pitch class.
- Controlled live generation has repeatedly reached the surrounding generator
  and FILL machinery, but the current UI route still does not activate the
  fallback branch itself.

The exact UI/domain names of the three integer constraints remain open.
Canonical receipt: products/riffer/docs/ROOT_FALLBACK_2026-12-06.md.

## Fixed-seed MIDI timing closure — 2026-12-06

The native fixed-seed path is no longer an unresolved final timing boundary.

The existing runtime receipt verifies 22 upstream 0x8bb620 packed records against
22 native MIDI note pairs with exact 12/5 scaling for both note start and note
duration. The clean-room writer is independently byte-parity verified.

Remaining timing work is native receipt breadth across additional style/profile combinations and semantic decoding of remaining non-timing compact record fields.

Canonical receipt: products/riffer/docs/FIXED_SEED_TIMING_PARITY_2026-12-06.md.

## Known open RE blocks
1. Descriptor lanes +0x34/+0x38/+0x3c have runtime differential closure; +0x4c is exercised but its output activation semantics remain open. Exact product/UI labels and descriptor +0x0a naming remain intentionally neutral.
2. Generator-level multi-seed/style parity is CLOSED for Guitar, Hook, Lead Arps, Neon Drive and Rubycon Loop. Serializer-format parity is CLOSED across the five preserved native MIDI artifacts. Remaining: native MIDI receipts for additional style/profile combinations and remaining semantic decoding of non-timing compact fields. The compact record +0x00/+0x02 -> packed [start,end] timing contract is CLOSED.
3. Remaining postprocessing/ghost/Smart Randomization behavior outside the already verified Bass Hooks stages, including runtime activation of the root fallback at 0x8daa60.
4. Runtime capture of generator input/output for rare style/profile branches and unusual configurations that are not represented in the current native receipts.
5. Native MIDI serializer receipts for additional visible styles/internal factory profiles beyond the five preserved artifacts already round-tripped byte-for-byte.

Closed in this pass:
- the combined export callback bridge 0x5357c0 -> 0x5359e0 -> 0x82f9a0 is runtime E2E verified through the native writer and a byte-verified combined MIDI artifact.
- `+0x44` is the accent-strength input of velocity shaping; the shaped value is clamped to `1..127` and written to `event +0x18` (refined below).
- `0x8e7b30` is a 10-way event/variant factory, not a pitch transform.
- `0x8e7290` has four verified mode branches with multipliers `0.28/0.52/0.58/0.62` for modes 0/1/2/3 (corrected order).
- event `+0x10` is an internal note-length/duration parameter: `0x8a8da7` rescales it and passes it with the event start to `0x89d2c0`; fixed-seed native note-off timing is CLOSED with exact 12/5 parity.
- visible style IDs are mapped through `0x8a7b20` and the style-config dispatch at `0xa5d48c`.
- Neon Drive and Rubycon Loop share `0x8a800a` but use an explicit ID split with selector values `0.35` and `0.25` respectively.
- the visible Hybrid card was captured in the live UI as mapper input `"Hybrid"` and the mapper returned ID `5` in a dedicated GDB finish probe.
- the event record is fixed-size `0x30` bytes and `+0x08` is the ordering/time key; corrected 2026-12-03: `+0x1c` is config `+0x68` and `+0x2c` is the per-step repeat index.

## Runtime verification — 2026-12-03

A live reference-runtime probe under Xvfb/GDB reached the real generator and factory path. The observed generator input was:
- `config+0x58 = 0x5`
- `config+0x5c = 0x60`
- `config+0x60 = 0x8`
- factory `ESI = 5`

This is runtime evidence for one real generation state only; it does **not** assign visible-style semantics to factory profile 5.

A separate live UI probe captured the visible `Hybrid` card reaching mapper `0x8a7b20` with string input `"Hybrid"`. A GDB finish breakpoint on that exact call observed `EAX=5` on return. Combined with the static mapper branch, this closes the visible Hybrid → mapper ID 5 relationship at **RUNTIME** level.

Controlled forced-input probes also reached the factory with `ESI=1` and `ESI=2`. Forced values `3..8` did not produce a stable factory capture in the same harness, so they remain unclassified rather than being treated as valid style mappings.

The binary-backed verification suite now passes **108/108** tests. The visible-style mapper test was corrected to match the actual zero-return encoding (`xor eax,eax`) rather than assuming an immediate `mov eax,0`.

## Research discipline

This is a clean-room behavioral reconstruction. No proprietary source code is copied into game projects. Observations from the reference binary are converted into independent specifications/tests only.
