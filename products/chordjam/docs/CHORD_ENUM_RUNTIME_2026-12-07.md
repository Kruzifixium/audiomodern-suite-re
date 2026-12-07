# Chordjam 1.5.0 — runtime-verified chord enum matrix

Date: 2026-12-07
Reference: official Chordjam_64_Trial.dll, VST2 harness, state chunk with scale=0, root=0, trigger C4, velocity 100.

## Evidence

The runtime harness was driven through effSetChunk, then a C4 NoteOn/NoteOff was sent. The following NoteOn streams were observed.

| Enum | Runtime voicing |
|---:|---|
| 0 | 60,64,67 |
| 1 | 60,64,67,69 |
| 2 | 60,64,67,71 |
| 3 | 60,64,67,71,74 |
| 4 | 60,63,67 |
| 5 | 60,63,67,71 |
| 6 | 60,63,67,69 |
| 7 | 60,63,67,70 |
| 8 | 60,63,67,70,74 |
| 9 | 60,63,68,70 |
| 10 | 60,63,67,70,73 |
| 11 | 60,63,67,71,74 |
| 12 | 60,64,68 |
| 13 | 60,64,68,70,74 |
| 14 | 60,64,68,71 |
| 15 | 60,64,68,70 |
| 16 | 60,64,68,71,74 |
| 17 | 60,63,66 |
| 18 | 60,63,66,69 |
| 19 | 60,63,66,69,74 |
| 20 | 60,63,66,69,73 |
| 21 | 60,63,66,70 |
| 22 | 60,63,66,70,74 |
| 23 | 60,63,66,70,73 |
| 24 | 60,64,66,70 |
| 25 | 60,64,67,70 |
| 26 | 60,64,67,70,74 |
| 27 | 60,64,67,70,73 |
| 28 | 60,64,67,70,75 |
| 29 | 60,64,68,70,73 |
| 30 | 60,64,67,74 |
| 31 | 60,64,67,77 |
| 32 | 60,64,67,69,74 |
| 33 | 60,64,67,70,77 |
| 34 | 60,64,67,69,70 |
| 35 | 60,63,67,74 |
| 36 | 60,63,67,77 |
| 37 | 60,63,67,69,74 |
| 38 | 60,63,67,70,77 |
| 39 | 60,63,67,69,70 |
| 40 | 60,64,67,71,77 |
| 41 | 60,63,67,71,77 |
| 42 | 60,64,67,69,71 |
| 43 | 60,65,67,71 |
| 44 | 60,63,67,69 |
| 45 | 60,62,67 |
| 46 | 60,65,67 |
| 47 | 60,65,67,69 |
| 48 | 60,65,67,70 |
| 49 | 60,65,67,70,73 |
| 50 | 60,65,67,70,74 |
| 51 | 60,65,67,71,74 |

The tuple is the actual NoteOn order observed by the VST2 host, not a pitch-sorted reconstruction.

## Boundary behavior

Enums 52–55 are not classified as valid chord types.

- Enum 52 accepted a 4207-byte state chunk but the host produced no NoteOn and required a 20-second timeout.
- Enums 53, 54 and 55 likewise failed to produce a stable runtime result in the controlled 6-second probes and timed out.
- This is evidence of an unresolved runtime boundary, not proof that the values are semantically invalid.

## Clean-room representation

products/chordjam/models/chordjam_state_model.py now exposes:

- VERIFIED_CHORD_VOICINGS: exact enum-to-MIDI tuple mapping for 0..51
- verified_chord_voicing(enum): returns the verified tuple and rejects values outside the verified domain

No chord-name semantics are assigned here. The binary string table contains many chord names and aliases, but its exact enum-to-label alignment remains a separate RE question.

## Remaining RE

The useful next step is to determine the enum-to-label mapping and then close trigger/mutation semantics around those chord types. ScaleTrigger remains unresolved: one-hot scalesTriggered masks under scaleTrigger=1 did not alter the current C-major output in the tested cases.
