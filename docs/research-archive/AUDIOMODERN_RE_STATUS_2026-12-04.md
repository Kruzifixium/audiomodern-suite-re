# AudioModern RE Status — 2026-12-04

## Verified
Chordjam 1.5: headless VST2 runtime baseline GREEN; 36-run matrix; 4206-byte XML state; effSetChunk round-trip; root and absoluteVelocity mutations verified; chord enums 0..51 partially mapped.
Soundbox 1.3.8: native Linux VST3 load/process/state verified with raw Steinberg SDK host; 5 audio outputs, 1 event input, 11,858-byte state; fresh state has no loaded preset/content and therefore RMS 0.
Playbeat 4.2.2: strong static RE, runtime still blocked by custom Windows installer/platform path.
Riffer: protected independent RE track; do not modify.

## Next highest-value
1. Locate Soundbox factory/library pack or known preset and load it via setState.
2. Verify Soundbox non-zero audio, MIDI, MPE and Arp behavior.
3. Only pursue Playbeat runtime when a usable executable plugin artifact becomes locally runnable; otherwise mine macOS state/format semantics statically.
4. Unify common Chord/Arp/MIDI state concepts with Chordjam.
