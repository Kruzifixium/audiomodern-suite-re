# Native engine models — 2026-12-09

Scope: independent, observed musical behavior. This is not a full clone or full parity claim. All nine scoped products have been loaded in a native plugin host (Windows products under Wine/yabridge). No entitlement controls were removed or modified. Raw captures, installers, binaries and activation screens remain outside Git.

## Panflow 1.0.1 and Filterstep 1.1.3

Official free ZIP archives passed ZIP CRC tests: Panflow SHA256 b88a03729032f4176ed325a89671a134b8e77bbd800ac0d5852feef5f684839f; Filterstep SHA256 e759fab1037f03a8a3e5ff3a64ea7c0ae376cf45b01edf344e0df517b742d936. Installed into the existing isolated audit prefix; both installers exited 0, yabridge synced both VST3s.

- Panflow: 2 audio ins/outs, 1 MIDI in/out, 2098 parameters including 2080 mapping slots; host component VC2 XML PARAMETERS with 60-byte opaque trailer, 1929-byte native default. Save/load identical.
- Filterstep: 2 audio ins/outs, 1 MIDI in, 0 out, 2093 parameters including 2080 mappings; native 1167-byte VC2 PARAMETERS with 60-byte trailer. Save/load identical.
- 57 + 70 independent axis probes, baseline stable before every change. Model covers 17 + 12 non-bypass musical parameters and observed grid ties; not arbitrary continuous rounding proof. Exact capture source archived in tools/native_probes/free_effects. External lab evidence: suite-audit-bridge-home/axis-free-20261209.
- Audio: 6 default wet/dry captures and 22 further static Filterstep captures, 192000 frames per capture at 48 kHz, private PipeWire/JACK and original plugins. Input chirp is original synthetic signal. The 1024-sample measured pipeline delay is not assumed to be plugin latency. Both audio host sessions closed successfully. The SDL parameter host reported CLOSE False / JUCE assertions; audio host did not have that close failure.
- Panflow empty pattern: exact pass-through at 0/.5/1 wet after delay. GUI requires e-mail authorization; ordinary registration attempt did not show success. Empty pattern result does NOT establish active curve DSP.
- Filterstep static empty-sequence model: conventional 2nd-order LP/HP/BP (constant skirt BP, Q peak), mode IDs 2/0/1 respectively. At 48 kHz: LP f=5000-4000*range (tested 0,.13,.25,.5,.75,1); HP/BP f=500 for tested range values without a pattern; Q=floor(1+14*resonance) at tested values. Default f=3000, Q=8. Linear wet/dry reproduces independent 50% capture. All 22 static axis/grid captures match within RMS 1e-6 and peak 1e-5; default wet/dry match more tightly. No dynamic step, smoothing, randomization, other sample-rate or activated UI parity claim.
- Model: products/filterstep/models/biquad.py, common/free_effect_parameters.py. External dirs suite-audio-free-20261209, suite-audio-filter-axis-20261209, suite-audio-filter-grid-20261209.

## Chordjam 1.5.0 trial

80 separate musical state instances x12 input notes, plus 94 independently combined instances x12 notes = 2088 stimuli, MIDI note 60..71. All exited 0. Derived per-pitch-class correction table for 42 scales; transpose each chord voice by root after quantization, inversion index 4 neutral, positive inversion raises successive voices from first, negative lowers successive voices from last, wrapping. Ordered NoteOn and multiset NoteOff parity across all cases, with observed duplicate-pitch release reordering retained. Matrix identities:
- host-v4-20261209: a615979c67dd92ce75462b88c78bf03404400030f806f68b016bcf8ec4715f0a
- host-v5-20261209: a430b42ae0a50813ed2018133d5ae7b06469595f02359279410cb333d34eea91
Model compose_voicing in products/chordjam/models/chordjam_state_model.py. Native MIDI boundary, timing, arpeggiator, pads, randomization and >51 enum behavior remain open. Multi-note host and capture runner in products/chordjam/tools.

## Riffer 4.1.0 pristine VST3

Four pre-start/post-stop 12s captures at 60/90/120/180 BPM on an identical instance show same recurring 32-sixteenth-step pattern, all notes released after stop, 431/265/405/611 events respectively. Off-grid retriggers are real observations, not filtered from evidence. Cause unknown; old capture does not log xruns. Two further independent 120 BPM captures with JACK absolute frame timestamps had 413 events each, 42 positive NoteOns, 0 dropped events, 0 xruns, 0 callback gaps. Exact equality of all normalized events after 1024-sample start offset; 18 positive notes per 32 steps, loop repeated, no off-grid positive onset beyond 1 sample, no held notes after stop. Different default pattern across freshly initialized plugin instances, not generator determinism claim. Carla startup port assertion observed, host closed True. External dirs under riffer-4.1.0/runtime-20261208-pristine: midi-transport-20261209 and midi-clock-20261209; source snapshots in products/riffer/tools.

## Verification and limits

Strict replay: 135/135 unittest cases, no skips. This count includes parameter/audio/native capture comparisons as subtests, not 135 separate hardware measurements. Run python3 tools/verify_suite.py --lab-root ../audiomodern-re --strict.

Soundbox Mapping Editor still requires authorized access. Loopmix sample import and Playbeat sample/sequence DSP are open; other product dynamics and end-to-end UI/plugin clone work remain open. Do not equate complete product acquisition with complete reconstruction.
