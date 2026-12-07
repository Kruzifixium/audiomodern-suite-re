# Chordjam 1.5.0 — State-driven Runtime RE

## Verified state path

VST2 chunk state is a 4206-byte binary container with:
- 8-byte VC2! wrapper/header
- UTF-8 XML payload
- trailing null

The XML root is AudiomodernChords_state, version 1.5.0.

The default program chunk was successfully:
1. captured with VST2 effGetChunk
2. decoded as UTF-8 XML
3. edited in clean-room code
4. reloaded via VST2 effSetChunk
5. verified against the runtime MIDI output

The unmodified captured chunk round-trips exactly enough to reproduce the original C4 -> C4/Eb4/G4 output.

## Directly verified state fields

Renderer:
- syncToHost=1
- bpm=90.0
- fluidTransitions=0
- fluidTransitionBendRange=48
- fluidTransitionDuration=0.1
- synthIsEnabled=1

Sequencer:
- enabled=0
- globalOctave=0
- steps=32
- noteLength=7
- rhythmicPreset=0
- noteProgression=0;5;7
- noteProgressionRandomize=0
- notePreset=3
- chordsCount=4
- infinityEnabled=0
- activeRangeMin=0
- activeRangeMax=31
- robotEnabled=1
- humanEnabled=1
- lockPadsToTempo=1

Dice:
- root=0
- rootTrigger=0
- scale=2
- scaleTrigger=0
- chord=4
- chordTrigger=0
- chordInversion=4
- chordInversionTrigger=0
- inversions=1;0;1;0;1;0;1;0;1;0
- velocityRangeMin=20
- velocityRangeMax=100
- velocities=100;100;100;100;100
- velocitiesInfinity=0
- velocitiesLock=0
- chordMode=1
- timingRangeMin=0
- timingRangeMax=100
- timings=0;0;0;0;0
- timingsInfinity=0
- timingsLock=0
- arpeggiatorMode=0
- arpeggiatorNoteLength=7
- arpeggiatorSwing=0
- syncTimingRangeMin=3
- syncTimingRangeMax=12
- syncTimings=12;12;12;12;12
- absoluteChordRoot=0
- absoluteVelocity=1

MIDI:
- one MIDI input channel state
- 16 default mapping entries in the captured state appear as CC=1 with trigger IDs 14..55
- five voice channels all set to MIDI channel 1

## Verified controlled state mutations

### absoluteVelocity
Setting Dice.absoluteVelocity from 1 to 0 changes the runtime velocity behavior.

For trigger note C4:
- input 40 -> output 31
- input 100 -> output 78
- input 127 -> output 100

This matches floor(inputVelocity * 100 / 127) for the observed range.

Therefore:
- absoluteVelocity=1 => fixed velocity from state array (100 in default state)
- absoluteVelocity=0 => input velocity is normalized into the current velocity range

This is runtime-verified, not inferred.

### root
Setting Dice.root from 0..11 transposes the generated triad by semitone:

root 0 -> 60,63,67
root 1 -> 61,64,68
root 2 -> 62,65,69
...
root 11 -> 71,74,78

This is a direct runtime-verified root transposition axis in the tested state.

### chord
With scale=0 and root=0, chord enum values directly alter generated voicing/voice count.

First tested range 0..15:
0 -> 60,64,67
1 -> 60,64,67,69
2 -> 60,64,67,71
3 -> 60,64,67,71,74
4 -> 60,63,67
5 -> 60,63,67,71
6 -> 60,63,67,69
7 -> 60,63,67,70
8 -> 60,63,67,70,74
9 -> 60,63,68,70
10 -> 60,63,67,70,73
11 -> 60,63,67,71,74
12 -> 60,64,68
13 -> 60,64,68,70,74
14 -> 60,64,68,71
15 -> 60,64,68,70

These interval patterns line up with the embedded chord type strings and provide a clean enum/voicing mapping method.

## Classification

### OBSERVED
Exact chunk XML fields, exact state mutations, exact MIDI output changes.

### VERIFIED
The state blob is writable through VST2 effSetChunk and can be used as a deterministic input to the clean-room runtime harness.

### INFERRED
- The AudioModern state format is intentionally human-readable XML wrapped in a small VC2 container.
- The common suite serialization layer probably preserves this product state tree rather than flattening every field into an opaque blob.
- Trigger/Randomization will likely be easiest to RE through direct state mutation plus controlled MIDI input, rather than GUI automation.


## Additional runtime-verified axes (2026-12-05)

### Scale enum

With root=0, chord=0, invertChord=0, chordInversion=4, trigger C4, the runtime was probed for scale values 0..47.

Values 0..41 produce stable, musically plausible three-note chord outputs and match the first 42 scale labels embedded in the binary. The validated enum order is:

| Enum | Scale |
|---:|---|
| 0 | Chromatic |
| 1 | Major |
| 2 | Minor |
| 3 | Harmonic Minor |
| 4 | Melodic Minor |
| 5 | Pentatonic |
| 6 | Pentatonic Neutral |
| 7 | Pentatonic Minor |
| 8 | Pentatonic Major |
| 9 | Blues |
| 10 | Dorian |
| 11 | Mixolydian |
| 12 | Phrygian |
| 13 | Lydian |
| 14 | Locrian |
| 15 | Dim Half |
| 16 | Dim Whole |
| 17 | Augmented |
| 18 | Roumanian Minor |
| 19 | Spanish Gypsy |
| 20 | Diatonic |
| 21 | Double Harmonic |
| 22 | Eight Tone Spanish |
| 23 | Enigmatic |
| 24 | Algerian |
| 25 | Arabian A |
| 26 | Arabian B |
| 27 | Balinese |
| 28 | Byzantine |
| 29 | Chinese |
| 30 | Egyptian |
| 31 | Hindu |
| 32 | Hirajoshi |
| 33 | Hungarian Gypsy |
| 34 | H Gypsy Persian |
| 35 | Japanese A |
| 36 | Japanese B |
| 37 | Persian |
| 38 | Prometheus |
| 39 | Six Tone Symetrical |
| 40 | Super Locrian |
| 41 | Wholetone |

Enums 42..47 do not represent additional scale types: the binary string table transitions at that point to chord-name labels, and runtime outputs become invalid/out-of-range (for example 109 and 123). Therefore the supported scale enum domain is runtime-verified as 0..41.

Representative runtime checks with chord=0, root C:
- scale 0 Chromatic -> 60,64,67
- scale 1 Major -> 60,64,67
- scale 2 Minor -> 60,63,67
- scale 5 Pentatonic -> 61,63,66
- scale 17 Augmented -> 60,64,66
- scale 39 Six Tone Symetrical -> 60,64,65
- scale 41 Wholetone -> 60,64,66

### Chord inversion

invertChord must be enabled for chordInversion to affect output.

With root=0, scale=0, chord=4 (C minor triad), invertChord=1, the nine tested inversion states produce this ordered MIDI voice stream:

| chordInversion | Output notes |
|---:|---|
| 0 | 48,51,43 |
| 1 | 48,51,55 |
| 2 | 60,51,55 |
| 3 | 60,63,55 |
| 4 | 60,63,67 |
| 5 | 72,63,67 |
| 6 | 72,75,67 |
| 7 | 72,75,79 |
| 8 | 84,75,79 |

After sorting by pitch, the sets form a continuous inversion ladder:

{43,48,51} -> {48,51,55} -> {51,55,60} -> {55,60,63} -> {60,63,67} -> {63,67,72} -> {67,72,75} -> {72,75,79} -> {75,79,84}.

This is strong evidence that the inversion engine repeatedly rotates chord tones across octaves rather than selecting unrelated voicings. The NoteOn ordering itself is voice-oriented and is therefore intentionally not pitch-sorted.

### Binary label table

The embedded string table immediately following the 42 scale labels starts with chord labels/aliases:

Major Scale, maj, Major6, maj6, Major7, maj7, Major9, maj9, Minor Scale, min, Minor/Major7, Minor6, Minor7, Minor9, Minor7#5, m7#5, Minor7b9, m7b9, Minor/Major9, mM9, aug, Augmented9, aug9, AugmentedMajor7, augM7, Augmented7(7#5), aug7, AugmentedMajor9, augM9, Diminished, dim, ...

The runtime chord enum mapping should therefore be treated as a state-domain table, with names to be correlated against the exact 0..51 MIDI matrix rather than inferred solely from string order.



### Velocity-array semantics

The direct voice-velocity path is runtime-verified:

- absoluteVelocity=1 reads the Dice velocities array directly, in voice order.
- Example velocities=20;40;60;80;100 produced C4/Eb4/G4 NoteOn velocities 20, 40, 60.
- velocities=127;64;32;16;8 produced 127, 64, 32.
- With absoluteVelocity=0, input velocity is multiplied by the selected state velocity and normalized to MIDI 127.
- Default input 40 with velocity slot 100 -> 31.
- Input 40 with velocity slot 50 -> 15.
- Changing velocityRangeMin/Max alone from 20/100 to 60/90 did not change this direct input-to-output result.
- Therefore velocityRangeMin/Max belong to the randomization/range-selection path, not the basic absoluteVelocity=0 scaling path.

### Root trigger randomization

rootTrigger=1 activates random root selection from rootsTriggered.

The rootsTriggered string is ordered opposite to the numeric root enum in the tested one-hot cases:
- one-hot at string position 0 selected root enum 11 -> C4 trigger produced 71,74,78.
- one-hot at string position 11 selected root enum 0 -> 60,63,67.
- one-hot at string position 5 selected root enum 6 -> 66,69,73.

With all 12 roots enabled, ten fresh runs selected different roots (observed outputs 64..76), confirming that this is a real randomized selection path rather than a static state alias.

With only the two endpoint roots enabled (100000000001), repeated runs selected only those two corresponding root values.

### Scale trigger status

scaleTrigger=1 was probed with one-hot scales 0,1,2,5,9,10,41 and chord=0. The output remained the current major-triad state in repeated fresh runs, so the scale-trigger action is not yet closed.

Do not infer scale-trigger mask semantics from rootTrigger semantics. The binary contains real states with chordTrigger=1 and selective chordsTriggered masks, but no embedded state with scaleTrigger=1 was found in the sampled XML corpus.


## Runtime-verified chord enum matrix (2026-12-07)

With scale=0, root=0 and a C4 trigger at velocity 100, direct VST2 state mutation produced stable NoteOn voicings for chord enums 0..51. The exact runtime tuples are captured in CHORD_ENUM_RUNTIME_2026-12-07.md and represented in the clean-room state model as VERIFIED_CHORD_VOICINGS.

The runtime boundary at enum 52 is not closed: a 4207-byte chunk was accepted by effSetChunk but produced no NoteOn and required a 20-second timeout. Enums 53..55 likewise failed to yield stable output in controlled probes. These values remain UNCLASSIFIED rather than being declared invalid.

The exact enum-to-name mapping is still open. The binary contains a large chord-name/alias table, but its positional relationship to the runtime enum sequence has not been independently proven.


## Next state probes
- exact chord enum-to-label alignment for the verified 0..51 runtime matrix
- Trigger masks / randomization behavior under repeated identical seeds/states
- scaleTrigger behavior beyond the currently negative one-hot probes
- MIDI Mapping trigger IDs 14..55
- investigate the runtime timeout boundary at chord enums 52..55
