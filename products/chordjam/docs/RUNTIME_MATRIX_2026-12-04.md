# Chordjam 1.5.0 - Runtime RE Matrix

Date: 2026-12-04
Plugin: official Chordjam 1.5.0 trial, Windows 64-bit VST2
Host: clean-room VST2 harness under Wine 11.20
Evidence level: RUNTIME / integration

## Harness verification

Observed and independently verified:
- DLL loads successfully through Wine.
- Plugin identifies as Chordjam Trial, vendor Audiomodern.
- AEffect reports 0 exposed VST parameters, 0 audio inputs, 2 audio outputs.
- VST2 audioMasterProcessEvents callbacks are received.
- Correct VST2 AEffect and VstMidiEvent layouts are required; earlier incorrect layouts produced malformed/zero MIDI data and were fixed.
- The harness sends a single MIDI NoteOn, processes 8 x 512-sample blocks, then sends NoteOff and processes 2 more blocks.
- Plugin emits 16 channel-wide CC123 cleanup events plus generated chord NoteOn/NoteOff events.
- Generated NoteOffs match generated NoteOns exactly in the tested matrix.

## Controlled matrix

36 fresh plugin runs:
- trigger notes: MIDI 60..71
- trigger velocities: 40, 100, 127
- 12 notes x 3 velocity values
- every run: exactly 3 generated NoteOns
- every run: exactly 3 corresponding NoteOffs
- every run: exactly 22 total outbound MIDI events in this default state
- every run: generated NoteOn velocity is exactly 100

### Verified velocity behavior

Input velocity 40  -> output chord velocities [100, 100, 100]
Input velocity 100 -> output chord velocities [100, 100, 100]
Input velocity 127 -> output chord velocities [100, 100, 100]

This is an observed default-state behavior. It does NOT prove that Chordjam ignores velocity in all modes; static evidence and product documentation expose velocity controls and a velocity-input detection feature.

### Verified note mapping (default state)

| Trigger | Generated chord notes | Relative offsets |
|---:|---|---|
| 60 | 60, 63, 67 | 0, +3, +7 |
| 61 | 60, 63, 68 | -1, +2, +7 |
| 62 | 62, 65, 68 | 0, +3, +6 |
| 63 | 63, 65, 70 | 0, +2, +7 |
| 64 | 63, 67, 70 | -1, +3, +6 |
| 65 | 65, 68, 72 | 0, +3, +7 |
| 66 | 65, 68, 72 | -1, +2, +6 |
| 67 | 67, 70, 74 | 0, +3, +7 |
| 68 | 68, 70, 75 | 0, +2, +7 |
| 69 | 68, 72, 75 | -1, +3, +6 |
| 70 | 70, 72, 77 | 0, +2, +7 |
| 71 | 70, 74, 77 | -1, +3, +6 |

The mapping is not a single fixed interval template. Some trigger notes are snapped to a different chord root and/or use different voicing intervals.

## MIDI hygiene

Every fresh run begins with:
B0..BF 7B 00

That is CC123 / All Notes Off on MIDI channels 1..16.

This is OBSERVED runtime behavior and is useful for understanding Chordjam reset/panic semantics. Do not yet infer whether it is initialization-only or triggered by a specific internal state transition.

## External documentation correlation

The Chordjam manual describes:
- Trigger buttons for Key, Scale Type, Chord Type and ARP; when enabled, a MIDI key press randomizes the selected parameter from its enabled choices. citeturn321748view0
- Relative keyboard mode where the incoming keyboard position is interpreted relative to the selected scale root. citeturn321748view0
- 16 assignable pads, triggerable through MIDI CC mappings and optionally mapped to keyboard keys. citeturn710566search12turn710566search14
- configurable external MIDI inputs/outputs and MIDI CC mappings. citeturn710566search15turn710566search13

## Classification

### OBSERVED
- exact 36-run matrix above
- generated MIDI bytes
- output velocity normalization in tested default state
- 3-note output arity
- matching NoteOff set
- 16-channel CC123 cleanup burst

### VERIFIED
- the VST2 runtime path works headlessly under Wine
- the clean-room harness receives Chordjam generated MIDI through audioMasterProcessEvents
- corrected VST2 ABI layouts are necessary for faithful event decoding

### INFERRED
- the default runtime state contains a constrained harmony/voicing configuration
- some incoming pitches are snapped to state-defined chord roots/voicings
- velocity input may require a separate Chordjam mode/setting before it affects generated note velocity

## Not yet closed
- exact Key / Scale Type / Chord Type state behind the default mapping
- exact five-voice activation mask and voicing offsets
- exact input-velocity detection mode semantics
- exact Trigger-button randomization state and seed behavior
- exact pad assignment and MIDI CC mapping serialization
- exact state/chunk schema mapping to runtime fields
