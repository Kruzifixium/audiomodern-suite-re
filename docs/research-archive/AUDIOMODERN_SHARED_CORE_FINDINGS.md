# AudioModern Shared-Core Findings — 2026-12-04

## Evidence scope
Static binary analysis of Riffer 4.1.0 Linux, Chordjam 1.5.0 Windows trial, Playbeat 4.2.2 macOS, and Freezr 1.0.4 macOS.
This document records only observed binary/string evidence. Runtime parity is not claimed unless separately marked.

## Strong shared components

### AMManager
Observed in all four product families, with product-specific state attached to a central manager.

### MIDI layer
Observed: AMMidiManager; MIDI state load/save paths; AMMidiMapping / MIDI mapping UI in Riffer/Playbeat; AMMidiLearnManager in Playbeat/Freezr; JUCE MIDI objects; explicit plugin MIDI output paths.
Inference: AudioModern has a reusable MIDI/control subsystem shared across multiple products.

### Playhead / transport
Observed: AMPlayhead, setPlaying, setSyncToHost, setTempo.
Inference: host transport/tempo synchronization is part of the shared product runtime.

### Preset/library system
Observed: AMPresetManager; preset import/export; factory/user presets; pack import/export; preset state serialization; smart/favorite/random preset workflows.
Inference: preset persistence is a shared service layer with product-specific state payloads.

### Randomization / Dice
Observed: AMDice; lock states; randomization modes; fixed-value/fixed-range generators; randomize-all and per-dimension randomizers; Infinity component.
This is highly relevant to procedural game generation.

### Serialization
Observed: jam::SerializationV2Detail; payload streams; immediate reader/writer backends; explicit save/load state functions; Riffer explicit serialize_V2 / deserialize_V2; Playbeat same SerializationV2 stack; Freezr state/preset XML fragments coexist with binary/preset state.
Inference: jam is likely a shared internal utility/library rather than product-specific code. This is a high-confidence shared-core hypothesis.

## Product-specific behavior on top of shared core

### Riffer
AMPerformanceManager; five generation-engine architecture already under active RE; scale/riff generation; explicit MIDI mapping and output; JUCE 8.0.8.

### Chordjam
Chord/scale/inversion state; AMDice; AMInversionsEditor; chord progression / arpeggiator state; explicit MIDI manager; embedded preset/state XML; JUCE 7.0.3.

### Playbeat
AMTrackBase::Step; 32-step track arrays; randomizeSteps, randomizeDensity, randomizeVolume, randomizePitch; setQuantization; setInfinityTimes; fixed-pitch-range controls; lock controls for steps/density/pitch/volume/pan; AMPlayhead; AMPerformanceManager; JUCE 7.0.12.

### Freezr
AMSequencer; complexity, density, motion, quantization; sequence range; infinity steps / active; stereo vs mono sequencer; link sequencers; random range/type; per-step lock; 16 remixes stored per preset; MIDI learn and MIDI input controls; explicit XML state fragments; JUCE 7.0.8.

## Architecture hypothesis
Likely shared stack:

AMManager -> AMPlayhead -> AMMidiManager / AMMidiMapping / AMMidiLearnManager -> AMPresetManager / library / pack layer -> AMDice / randomization / Infinity -> product-specific sequencer or generator -> performance/audio/MIDI output.

This is a hypothesis from repeated static evidence, not a full source-level reconstruction.

## Implication for our piano games
Do NOT reproduce each plugin independently.

Build a generic internal engine with:
1. transport + deterministic clock
2. MIDI event stream
3. state/preset serialization
4. constrained randomization
5. lockable parameter dimensions
6. pattern/step representation
7. scale/chord/voicing layer
8. generator modules
9. learnable difficulty constraints

Then plug in Riffer-like melodic generators, Chordjam-like harmony/chord generators, Playbeat-like rhythmic generators, Gatelab-like gating, Panflow-like modulation, and a Soundbox-like instrument/sample layer.

## Evidence level
Shared-core hypothesis: L2/L3 static cross-binary evidence.
Generator semantics: still require runtime differential matrices.

## Soundbox extension of the shared core

Soundbox 1.3.8 Linux provides:
- AMManager
- AMMidiManager
- AMPlayhead
- AMLibraryManager
- jam::ListenerList
- JUCE 8.0.8
- VST3 3.7.12, CLAP and LV2 plugin forms
- standalone Linux ELF
- AMChordEngine
- AMArpEngine / AMArpsManager / AMArpSequencer
- AMMPEInstrument / AMMPESynthesiser
- AMModulationEngine / AMModulationManager
- sample/mapping editor and sampler-voice backends
- XML pattern/state fragments
- library pack import/export jobs

This strengthens the shared-core hypothesis: Soundbox is not a separate technology stack. It appears to be another product built around the same AM/jam infrastructure, with a much richer instrument/editor layer.

## Loopmix status

Loopmix 1.2.0 trial was acquired and the Windows installer was verified intact. Its current trial loader uses a setup revision that the local innoextract 1.9 does not parse, so its engine binary has not yet been extracted.

Independent official documentation establishes the product surface:
- 6-loop multi-engine remixer
- Random / Remix / Infinity / Temporary Randomization
- 24 remix variants per preset
- dynamic presets and packs capturing samples + patterns
- MIDI drag/export and MIDI send to device/plugin/hardware
- advanced MIDI CC/mapping
- VST/VST3/AU/AAX/AUv3/Standalone

For piano-game work Loopmix remains P2 because its primary abstraction is audio-loop transformation rather than realtime note generation.

## Panflow / Filterstep 2 status

Both are in the full-suite scope and officially offer MIDI/sequence-oriented control, but the current official free-download flow routes through an email-delivery form. They are intentionally deferred behind the already acquired core products rather than blocking the suite RE.

Panflow is especially relevant as a reusable modulation/motion model:
- host tempo sync
- MIDI controllable
- MIDI output
- Infinity
- custom sequence range

Filterstep 2 is primarily an audio-motion/effects layer:
- five sequencing modes
- Random / Remix / Infinity
- custom filter shapes
- Density / Drive / Crush / Comb / Lo-Fi effect engines

## Current evidence matrix

| Product | Primary role | Local binary | Static RE | Runtime RE | Priority |
|---|---|---:|---:|---:|---:|
| Riffer 4.1.0 | melodic MIDI generator | yes | strong | active | P0 |
| Chordjam 1.5 | harmony/chord generator | yes | strong | next | P0 |
| Playbeat 4.2.2 | rhythmic MIDI/generative engine | yes | strong | next | P0 |
| Gatelab 2.0.5 | gate/flow MIDI FX | yes | strong | later | P0 |
| Panflow | motion/panning + MIDI | no | docs only | — | P0/P1 |
| Soundbox 1.3.8 | instrument/sample/MPE | yes, Linux | strong | next Linux | P1 |
| Loopmix 1.2.0 | loop/remix/audio engine | installer only | partial | — | P2 |
| Freezr 1.0.4 | freeze/stutter sequencer | yes | strong | later | P2 |
| Filterstep 2 | motion/effect sequencer | no | docs only | — | P2 |

## Recommended clean-room implementation architecture

Shared foundation:
- TransportClock
- MidiRouter
- MidiMapping / MidiLearn
- PresetStore
- SerializationV2-like state codec
- DeterministicRandom / Dice
- LockableRandomization
- InfinityGenerator
- Pattern / Step data model
- Performance snapshots

Domain engines:
- HarmonyEngine (Chordjam)
- MelodyEngine (Riffer)
- RhythmEngine (Playbeat)
- GateEngine (Gatelab)
- ModulationEngine (Panflow/Filterstep)
- InstrumentEngine (Soundbox)
- AudioRemixEngine (Loopmix/Freezr)

Game-facing layer:
- Scale/Chord constraints
- Difficulty tiers
- Required pitches/chords
- Timing windows
- Note/velocity/hold objectives
- MPE objectives
- Boon/modifier system
- deterministic challenge seeds

This is the architecture we should extract from the evidence rather than cloning plugin UIs or product-specific code structure.
