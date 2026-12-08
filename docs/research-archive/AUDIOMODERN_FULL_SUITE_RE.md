> Historical research snapshot. Soundbox 77-byte Group-S claims below are superseded by the [2026-12-08 continuation](../SUITE_RE_CONTINUATION_2026-12-08.md): the verified payload length is 75 bytes.

# AudioModern Full Suite — Clean-Room RE

## Goal
Reverse-engineer the complete AudioModern product family as one coherent ecosystem, with primary emphasis on MIDI/audio behavior useful for educational piano games, procedural music generation, and later general music production.

## Product surface
- Riffer 4.x — MIDI sequencer / riff generator
- Chordjam 1.5 — chord/progression generator, MPE
- Playbeat 4.2.x — generative drum/pattern engine, MIDI output
- Loopmix 1.2.x — multi-loop remix engine, pitch/MIDI export but not realtime MIDI sequencer
- Gatelab 2.0.x — gate/volume sequencer + MIDI generator
- Panflow — panning modulation + MIDI output
- Filterstep 2 — rhythmic motion/effects
- Freezr — realtime freeze/stutter sequencer
- Soundbox 1.3.8 — sampler/instrument platform; Linux player available

## Priority for piano-game / learning work

### P0 — MIDI semantics / reusable game logic
1. Riffer
2. Chordjam
3. Gatelab
4. Playbeat
5. Panflow

Questions:
- note/event generation
- deterministic/randomized pattern algorithms
- seed/state behavior
- timing/grid/quantization
- note length and velocity
- chord voicing / inversions / scale constraints
- MIDI CC and mapping
- MPE semantics
- preset/pack serialization
- drag/drop MIDI export vs realtime MIDI output
- host tempo synchronization

### P1 — instrument/sound layer
6. Soundbox
- instrument/package format
- sample mapping
- velocity layers / round robins
- MPE
- modulation
- preset/library structure
- Linux runtime behavior

### P2 — audio transformation / production engines
7. Loopmix
8. Filterstep 2
9. Freezr

Questions:
- sequencing model
- randomization model
- state/preset formats
- host sync
- automation/MIDI control
- offline rendering/processing behavior

## Architectural hypothesis
Treat the family as a shared behavioral surface rather than nine unrelated binaries. First identify common:
- product state model
- preset/pack serialization
- randomization/Infinity/Remix patterns
- MIDI event pipeline
- host transport abstraction
- controller/MIDI Learn mapping
- UI-to-engine parameter bridge
- audio/MIDI scheduling
- library/asset loading

Then build product-specific models on top.

## Evidence standard
No behavior is considered verified from marketing copy alone.
Levels:
- L0: documentation/marketing only
- L1: static binary/file evidence
- L2: controlled runtime observation
- L3: repeated runtime matrix / differential evidence
- L4: clean-room reproduction with regression tests

## Current anchor
Riffer 4.1.0 already has an active deep RE and runtime probe infrastructure under riffer-4.1.0.

## Immediate execution
- acquire official trial/free binaries where publicly downloadable
- inventory formats, architecture, strings, dependencies, install locations
- identify shared frameworks and common code signatures
- establish per-product runtime harnesses
- close MIDI generator semantics first
- only then move into audio/rendering internals

## 2026-12-05 verified Soundbox advancement

Soundbox 1.3.8 now has a real official Spectra .sbpack locally verified at:
products/soundbox/free-packs/range-probe/spectra/Spectra.sbpack

Verified pack graph:
- 30 presets
- 58 groups
- 55 sound-name entries
- 55 raw sample containers
- Group S@f indexes the pack-level Sounds list.
- Preset .sbset g0..g3 attributes reference group names.
- Samples are raw WAV PCM with verified distributions: 42 stereo 48 kHz/24-bit, 9 stereo 44.1 kHz/24-bit, 3 stereo 96 kHz/24-bit, 1 mono 48 kHz/24-bit.

The clean-room sbpack inspector now parses the manifest graph and sample headers; regression is SBPACK_INSPECTOR_TEST_GREEN.

Critical runtime boundary:
- IComponent::setState(.sbset) returns success but IComponent::getState() immediately returns the fresh 1.3.8 Soundbox_State with preset="" and empty g0..g3.
- IEditController::setState(.sbset) returns 3 (kNotImplemented on the non-COM VST3 result enum).
Therefore .sbset loading is outside the VST3 Component/Controller state ABI and must be driven through AMLibraryManager/application library loading.

New durable report:
products/soundbox/SOUNDBOX_PACK_RE_FINDINGS.md

## 2026-12-05 ImportJob anchor / Group-state advancement

Soundbox ImportPackJob was reconstructed from stripped ELF RTTI/vtable data.

Verified:
- ImportPackJob typeinfo: 0x1db9d00, name string 0xd45200
- direct base: juce::ThreadPoolJob
- vtable start: 0x1d88c88
- ThreadPoolJob worker slot: 0x8e3bf0
- within that worker: pack.amx XRef at 0x8e3d1e, _samples/s XRef at 0x8e4671, _presets/p XRef at 0x8e4b5b

The library-manager init path independently references User, Imported, ImageCache, library.amx, DownloadCache and img.png. Live isolated startup confirms the corresponding Presets/ hierarchy and Documents/Audiomodern/Soundbox/Imported Samples path.

The Group S mapping-state payload is exactly 103 characters for all 58 Spectra groups. It uses a sparse fixed-offset layout with dot padding and variable ranges at offsets:
3, 8-9, 13, 15-25, 27-36, 48-54, 59.
No semantic decode is claimed yet; raw payload is preserved by the inspector.

Final regression:
- SBPACK_INSPECTOR_TEST_GREEN
- REAL_SPECTRA_MANIFEST_GREEN presets=30 groups=58 sounds=55 samples=55

No commit/push: the research root is not a Git repository.

## 2026-12-05 Riffer export E2E closure

The Riffer 4.1.0 export path is now closed through the actual native MIDI writer and a captured file artifact.

Verified:
- live/native output: riffer-4.1.0/evidence/native_export_all.mid (238 bytes, MIDI format 1, 1 track, 960 PPQ)
- native artifact SHA-256: b345435179905fc15f5cc2c9bf1a38bd817cdd9431f2b28ddbc66ceb3cd0e275
- runtime export metadata: 17 Note-On events, 6 CC123 events, final tick 7680, tempo 500000 us/QN, EOT
- clean-room writer regression: 5 tests pass with byte-for-byte parity against the native capture
- full deep_re_verify.RifferDeepRETests: 48 tests pass

Riffer export-output boundary is now VERIFIED RUNTIME E2E. A fixed-seed run captured 20 final note-on records at the downstream MIDI consumer and the writer simultaneously; sorted `(tick, channel, pitch, velocity)` tuples matched the 20 Note-On tuples in `evidence/fixed_seed_final_note_map_20261205.mid` exactly. The 0x8bb620 packed-input records are now treated as an upstream internal representation, not an unresolved export-output gap.

## 2026-12-05 Riffer fixed-seed producer runtime capture

The previously open runtime call-chain boundary is now observed in a single fixed-seed reference-process artifact: `generator_entry -> 0x8baf80 track_transform -> 0x8bb620 event_record -> 0x3f83c0 stream -> 0x7f6230 writer`.

Verified from `riffer-4.1.0/evidence/fixed_seed_remote_chain_20261205.jsonl`:
- 2 generator entries, both with post-generator seed `0x12345678`.
- 6 track-transform invocations at `0x8baf80`.
- 22 event-materializer records at `0x8bb620`.
- 1 stream creation at `0x3f83c0`.
- 1 writer call at `0x7f6230`; SMF format 1, division 960, one track.

This upgrades the producer path from static-only to VERIFIED RUNTIME. The 22 compact `0x8bb620` records remain an upstream internal representation with partially open field semantics; the actual output boundary is independently CLOSED by the fixed-seed final-note capture and native MIDI parity tests.

## 2026-12-05 Windows feature-family fingerprint regression

The repaired tools/audiomodern_license_family_fingerprint.py now has a full five-binary regression:
- 2-binary Family A: Chordjam 1.5.0 Trial + Freezr 1.0.4
- 3-binary Family B: Gatelab 2.0.5 + Loopmix 1.2.0 Trial + Playbeat 4.2.2
- all five documented 0x400-byte file-offset hashes match the canonical family report
- regression result: FINGERPRINT_FILE_OFFSET_REGRESSION_OK

The utility is corrected to hash documented file offsets within the PE .text raw range and to emit JSON-safe family groups.

## 2026-12-05 Chordjam runtime regression

The existing clean-room VST2 harness was rerun against the extracted official Chordjam Trial VST2:
- 36-run matrix regenerated successfully
- velocities 40/100/127 and MIDI 60..71 covered
- regenerated matrix.tsv SHA-256 matched the existing artifact exactly
- result: MATRIX_REGEN_MATCH=YES


## 2026-12-05 Soundbox serializer boundary clarification

Static XRef of the embedded base64: marker shows a generic collection serializer at 0x5d8300 that calls virtual item serializers and prepends base64: after using the native 6-bit encoder. Because the actual .sbgrp Group <S> field is stored without the base64: prefix, this path is retained as shared serialization infrastructure but not claimed as the direct Group-S file writer.

## 2026-12-05 Soundbox Group <S> state encoding

The 103-character Group <S> mapping payload has been structurally decoded. The native Soundbox binary embeds the exact 64-symbol alphabet at 0xcaa280 (.ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+) and the native 6-bit encoder at 0x5906a0/0x5907d0.

The official Spectra corpus now has deterministic clean-room coverage:
- 58/58 Group payloads decode to 77 bytes
- 58/58 re-encode byte-for-byte
- decoded variability is sparse and reproducible
- reusable decoder/test: products/soundbox/pack_re/group_state_decode.py + pack_re/tests/test_group_state_decode.py

This closes the transport-format decoding question. It does not yet close semantic field decoding of the 77-byte state.

## 2026-12-05 Soundbox ImportPackJob runtime E2E

A fresh isolated Soundbox 1.3.8 runtime (Xvfb :100 + Openbox, temporary HOME/config/data/cache) exercised the real UI Import Pack path against the official Spectra pack. Only the external zenity file chooser was replaced by a local stub returning the already-known official pack path; Soundbox's own import worker and library writers executed unchanged.

Verified runtime output:
- 55 Spectra WAV samples materialized under Documents/Audiomodern/Soundbox/Imported Samples/Spectra/
- 58 .sbgrp groups materialized under the application Groups directory
- 30 .sbset presets materialized under Presets/Imported/Spectra/
- Presets/library.amx materialized and registered the Spectra pack
- Spectra cover/thumbnail assets materialized into ImageCache
- live Soundbox library browser displayed the imported Spectra pack and preset list

Formal differential checks:
- SOUNDBOX_IMPORT_GROUP_PARITY=PASS groups=58 states_exact=58
- SOUNDBOX_IMPORT_PRESET_PARITY=PASS presets=30 library_entries=30
- SOUNDBOX_IMPORT_E2E_PARITY=PASS

All 58 generated group <S> payloads are exactly the 103-character <S> payloads from the corresponding pack.amx groups. This closes the previously open group-state import boundary at the runtime/file-materialization level.

Runtime audio is now VERIFIED E2E on native Linux. A fresh isolated Soundbox 1.3.8 run imported the official Spectra.sbpack, double-click-loaded SOLS - PD Basik Pad, opened the three referenced imported WAVs during a virtual-key note, and produced non-zero PCM. pw-record measured RMS 0.025936 (-31.7 dBFS), peak 0.1196 on a 48 kHz stereo PipeWire capture; snd_pcm_writei samples contained 1018-1023 non-zero bytes per 1024-byte probe. The previous RMS=0 result was caused by the earlier probe selecting rather than loading the preset and by synthetic/VST3-state paths that bypassed the application library loader.

Durable evidence: products/soundbox/evidence/spectra-nonzero-audio-2026-12-05/.
