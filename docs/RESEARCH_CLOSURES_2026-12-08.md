# RE Studio: native differential closures, 2026-12-08 (second run)

This receipt extends SUITE_RE_CONTINUATION_2026-12-08.md. Native artifacts remain
outside Git. Tested ordinary musical parameters in isolated legal plugin/trial
instances; no entitlement changes, no factory content redistribution.

## Playbeat 4.2.2
17 isolated controls plus 65 further probes: all eight tracks, volume, pan,
quantization, filter frequency and resonance, mute, solo, filter active, plus
master volume and complexity. A marker/type-based read-only parser finds the
fields rather than assuming equal-sized track records. Exact control mutations
affect the corresponding fields only among the modeled fields. The initial
eight-byte restore difference is now narrowed to one repeated marker changing
from 1 to 2 on each track during the first restore. All 82 subsequent pre-change
captures match the restored baseline exactly; the marker's meaning is unknown.
Native pattern generation, samples and audio remain separate closure gates.

## Freezr 1.0.4 trial
25 single-axis probes and 29 additional grid points establish the 61-byte
sequencer header fields: wet, gate, smooth and complexity are LE binary64;
quantization, motion, stereo, length, stereo link, infinity steps/active,
lock, filter type and active are byte fields; filter frequency/resonance LE
binary32. Native quantization codes are 0,2,...14. Length code 0..5 maps 2..64
by doubling; all three motion and filter codes verified. Filter frequency
20..20000 Hz and resonance 1..15 are observed linear at five normalized grid
points. Do not equate the labels with arbitrary intermediate quantization or
the stored allStepsData payload semantics. The infinity-step UI shows 17 at
0.25 while the stored value is 16. Complexity mutates step data. Baseline
restores exactly across all 54 probes. Full step-data semantics remain open.

## Gatelab and Freezr: actual dry/wet DSP
Private PipeWire/JACK graph, same instance for three requested settings per
product, actual host readback and native saved wet value 0,1,0.5. Input
and both outputs captured together, 192000 frames per case at 48 kHz, 120 BPM.
Gatelab 440 Hz sine; Freezr frequency sweep. Both dry paths match the generated
input exactly after 1024 frames of total graph delay. Left-channel RMS
deviation from delayed dry input:

| product | 0% | 50% | 100% |
|---|---:|---:|---:|
| Gatelab | 0 | 0.0351010761 | 0.0698353050 |
| Freezr | 0 | 0.0271102741 | 0.0744721370 |

Gatelab modulation depth is verified at the three tested wet settings; the
capture phases differ, so no universal exact mixing equation is claimed.
Freezr demonstrably changes the time-varying input; the precise freeze
scheduling/window algorithm is still open. Both JACK hosts report CLOSE True.
Replay checks raw SHA-256, native parameter state, finite samples, dry-path
identity and measured deviation.

## Chordjam 1.5.0
Old mutation helper did not update VC2 XML length. Fixed musical-field helper
regenerates size and preserves opaque trailer. Using corrected chunks, IDs
0 and 51 still produce exact expected voicings; 52..55 all time out after 7 s
without MIDI. This is a bounded observation, not proof of invalid enum values.
Ten nonuniform velocity probes (voice values 40/80/120, inputs 1/40/64/100/127,
absolute on/off) match floor(v_in * voice / 127) when off and the literal
voice value when on. At input 1 and relative mode, all Note-On velocities
are zero; native MIDI output still has the matching explicit note-offs.

## Acquisition and remaining boundaries
Panflow and Filterstep 2 directories are empty; targeted search of Downloads,
Work, Dropbox and installed files found no installers. Vendor's free page
requires email delivery/marketing subscription (https://audiomodern.com/free/).
Vendor forum links the official updates page, which returns HTTP 403 here.
No email registration was performed without approval. Product listings are
not native runtime evidence.

Repro scripts: tools/native_probes. Replay:
python3 tools/verify_suite.py --lab-root ../audiomodern-re --strict.

## Riffer pristine native transport
Official 4.1.0 installer extracted without executing setup. Standalone, VST3
and CLAP hashes agree with its payload manifest; the installed untouched
VST3/CLAP agree as well. Isolated Carla state roundtrip exposes 2,204 parameters,
1 MIDI input/output and 2 audio outputs. The 55,359-byte amst component state
roundtrips byte-identically. The separate private PipeWire/JACK run closed
cleanly. At 48 kHz, 120 BPM in Playback mode, stopped transport emits zero
events; rolling captures with and without a C4 input trigger each contain
24 Note-Ons with identical channel, pitch, velocity and timing up to a 2,048
sample start shift. Relative onset grid is 6,000 samples within one sample.
The captures begin after transport start, not at the first event; complete
start, loop wrap, note lifecycle and generalized generation parity are open.
Carla logged a port assertion during startup but completed the capture and
closed successfully. Receipt tests verify hashes, parameters, logs and CSVs.
Original capture scripts are in products/riffer/tools/midi-probe; external
raw evidence is riffer-4.1.0/runtime-20261208-pristine.

## Loopmix native state and preset structure
The 4,239-byte native component has a VstW/CcnK/FBCh/Lpmx wrapper and a
length-checked VC2 XML record at byte 176, plus 31 opaque trailer bytes.
The new read-only model decodes the observed six-track state, 192-byte
sequencer block, 24-byte dice block, six 74-byte track-dice blocks, and 24
snapshot slots. All 26 installed factory preset XML files pass the decoder:
25 have six 92-byte track blocks, INIT has six 93-byte blocks, as does the
native state. The corpus is hashed externally; no preset contents are
committed. Field semantics, loop processing, sample playback and snapshot
behavior remain open. No WAV files were located in the isolated Wine prefix;
122 distinct sample references were observed, not verified as playable.

## Soundbox isolated native editor gate
Original standalone loaded the official free Spectra pack and selected a
preset in a private Xvfb session. Opening the Sample and Mapping Editor
displayed the original application's explicit license-key requirement:
"The Sample and Mapping Editor functions are currently locked".
Evidence: products/soundbox/group-differential-20261208/screen6.png in the
external lab. The dialog was dismissed and the isolated application closed.
No activation, bypass or state mutation was attempted. Existing 75-byte
Group-S codec and nonzero PCM receipts remain valid; direct mapping-field
differential testing needs authorized editor access.
