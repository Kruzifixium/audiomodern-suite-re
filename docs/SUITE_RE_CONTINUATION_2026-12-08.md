# Suite RE continuation — 2026-12-08

Scope: independent interoperability and behavioral research. Native binaries, factory assets and raw state/audio captures remain in the external audiomodern-re lab. No entitlement changes. Ordinary official installers were used in isolated Wine prefixes; normal host configuration was not changed.

## Verified closures and corrected claims

### Chordjam 1.5.0
- Corrected VST2 VstTimeInfo ABI (flags at 84, time signature at 64, bar start at 40), monotonic sample position, PPQ calculation and event handling. Compile-time layout checks prevent recurrence.
- Fresh native matrix: all 52 defined IDs 0–51 match expected ordered NoteOn/NoteOff and velocities; 16 CC123 events each. ID 52 timed out after PROGRAM 0 (12 seconds, no MIDI events); no claim that it is invalid.
- Reproducible host and capture script under products/chordjam/tools. External receipt products/chordjam/runtime/host-v2-20261208/matrix.json SHA-256 b8586fdfaf6120478cd292daac0a212551b0235446953bc8ce946ce323b55aad. Replay checks all cases.

### Gatelab 2.0.5
- Official Windows installer succeeds under Wine although archive extraction failed. Standalone window observed; VST3 loaded through yabridge/Carla.
- 2 audio input/output channels, 1 MIDI input/output, 2111 host parameters: 31 controls + 2080 MIDI mapping slots.
- Actual parameter edits to dryWet, shuffle, smooth, sequence length and quantization changed the serialized sequencer values. Baseline restored byte-exact. Length and quantization tested at all 32 + 12 normalized grid points: even length 2–64, quantization labels 1/1 through 1/64. Intermediate values are not extrapolated.
- Native VC2! XML audiomodern.gatelab2_State with opaque 60-byte trailer. Host wrapper is JUCE XML + MemoryBlock encoding. Evidence directory products/gatelab/runtime-audit-bridge-home. Native VST3 SHA-256 b45f4cccb8adaeb6517caeff4582008753b43082e97197707cc002a35db6c81f.
- Model and regression: products/gatelab. Native audio subsequently measured (see below).

### Soundbox 1.3.8
- CORRECTION: prior 103-character → 77-byte interpretation was false. Every real Group-S record starts with literal 75. followed by 100 encoded characters. Payload = 75 bytes, little-endian six-bit ordering. Native encoder at 0x5906a0 confirms low-bit extraction (0x5907bb..0x59080d) and dot prefix (0x59077b), alphabet table 0xcaa280.
- All 58 Spectra groups roundtrip with shared common/juce_memoryblock.py. Correct variable offsets: 0, 4, 8..25, 34..38, 42. The semantic interpretation of those offsets is unknown.
- JUCE MemoryBlock format independently verified in Gatelab and Freezr states. This establishes a shared serialization primitive, not an identical product DSP implementation. Reference: https://docs.juce.com/master/classjuce_1_1MemoryBlock.html
- Original native December 5 audio capture is hash-verified and remeasured: 48 kHz stereo float, note RMS 0.025936 vs baseline 0.000247, peak 0.1196. This is replay of prior native evidence, not a new audio render.

## Newly established Windows VST3 runtime evidence

All three official installers succeeded. Isolated prefix suite-audit-wineprefix, bridge HOME suite-audit-bridge-home. All three native VST3s actually load and expose buses, parameters, and state. No audible DSP output was established by these SDL dummy-host probes; Gatelab was subsequently measured in a private JACK graph. Carla returned ENGINE_CLOSE False; clean shutdown is not certified.

| Product | Audio in/out | MIDI in/out | Host parameters | State |
|---|---|---|---:|---|
| Playbeat 4.2.2 | 0/18 | 1/1 | 2165 (85 + 2080) | amst binary, 32035 bytes |
| Freezr 1.0.4 trial | 2/2 | 1/0 | 2098 (18 + 2080) | VC2! audiomodern.freezr_State |
| Loopmix 1.2.0 trial | 0/14 | 1/0 | 2081 (1 + 2080) | VstW binary, 4239 bytes |

- Playbeat: tested master volume, track 1 volume, pan and quantization. Six changed native offsets [75,104,105,106,115,31705]. Two independent save/load probes show repeatable non-identical restored state: eight changed offsets [322,4143,7961,11784,15607,19423,23246,27077]. No semantics assigned yet. Host readback confirmed mutations; no claim that all audible controls restore.
- Freezr: wet, smooth, length and quantization changed native sequencer state (61 bytes) and allStepsData (896 → 928 bytes). Baseline restored exactly. Opaque native trailer preserved.
- Loopmix: baseline native state restored exactly. Host exposes only one ordinary control (Bypass); does not imply internal controls are absent.
- All four hosted VST3 products including Gatelab expose 16 × 130 MIDI mapping slots with observed names MIDI CC channel|slot, alongside product-specific controls. Slots 128–129 are not ordinary 7-bit CC numbers. Native state formats differ; the common JUCE host envelope is not proof of shared proprietary implementation.
- Generic capture helper tools/vst3_carla_probe.py and replay tests/test_vst3_receipts.py; exact native receipts remain external.

## Remaining closure gates

- Riffer: remaining native generator and timing/transport differential coverage; prior MIDI export anchor remains green.
- Chordjam: broader runtime timing and performance controls; ID 52 hang is unresolved.
- Soundbox: actual group field offsets and controlled parameter-to-audio differential.
- Gatelab: exact envelope/gate mapping, isolated dry/wet differential and state field semantics beyond verified axes.
- Playbeat: pattern/sample state semantics, eight-byte restore discrepancy, actual audio.
- Freezr: field-wise sequencer state and actual audio freezing.
- Loopmix: native VstW state semantics and actual loop processing.
- Panflow, Filterstep: no authorized local installer found in existing lab. Official acquisition asks for an email; do not bypass or register without approval.

Full suite research is not equivalent to regression success. Reproduce using python3 tools/verify_suite.py --lab-root ../audiomodern-re --strict. Strict mode rejects skipped external evidence tests.

## Native Gatelab DSP follow-up

Private PipeWire dummy server, JACK multi-client Carla/yabridge, 48 kHz stereo. Generated 440 Hz, amplitude 0.15; captured 288000 frames in each of two runs at requested parameter-0 values 0 and 1. RMS 0.079502 and 0.079469; peak 0.15 in both. The 125 ms RMS windows show nonconstant modulation and repeat across three two-second cycles (four beats at 120 BPM). A clean JACK host close was observed in the preliminary startup test; capture runs terminated their own process groups. Parameter readback was not captured in these runs, and phase differed, so this is not a verified dry/wet transfer curve. Raw captures remain in external suite-audio-runtime; tools and regression are in products/gatelab.
