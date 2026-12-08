# Chordjam RE State

Target: Chordjam 1.5.0, Windows VST2 trial. The raw plugin binary, Wine prefixes,
chunk captures and runtime logs remain in the local research workspace; this
repository carries clean-room findings and reproducible model-facing facts.

## Why Chordjam is M4

Chordjam is now the strongest third-product candidate because it provides an
independent Audiomodern runtime with a substantially different product role
and a directly writable VST2 state path. It is therefore useful for testing
whether the suite-level serialization/runtime hypotheses seen in Riffer and
Soundbox generalize beyond those products.

## Verified

- VST2 runtime loads under the existing clean-room Wine harness.
- The plugin emits generated MIDI through `audioMasterProcessEvents`.
- Default-state matrix: 36 fresh runs across trigger notes 60..71 and input
  velocities 40/100/127; each produced three NoteOns, matching NoteOffs, and
  22 total outbound MIDI events including the observed CC123 cleanup burst.
- Default generated NoteOn velocity is 100 across that matrix.
- VST2 program chunk is a 4206-byte `VC2!` wrapper containing UTF-8 XML state.
- The XML root is `AudiomodernChords_state`, version 1.5.0.
- `effSetChunk` mutations are accepted and can deterministically change runtime
  MIDI output.
- `absoluteVelocity`, `root`, `chord`, scale enum 0..41, and chord inversion
  axes have controlled runtime evidence.
- `absoluteVelocity=0` exposes input-velocity scaling; `absoluteVelocity=1`
  uses the state velocity array directly.
- Root trigger randomization has been exercised with one-hot and all-enabled
  masks; scale-trigger semantics remain open.

## Highest-value open work

1. Close the exact Chordjam state/chunk field mapping beyond the already verified
   axes.
2. Resolve enum-to-label alignment for the runtime-verified chord domain 0..51.
3. Investigate the timeout boundary observed at chord enums 52..55.
4. Close MIDI mapping trigger IDs 14..55 and pad assignment serialization.
5. Determine trigger randomization seed/state behavior under repeated identical
   chunks and inputs.
6. Compare the Chordjam state/container conventions against Riffer and Soundbox
   before declaring any shared Audiomodern core.

## Runtime-verified chord enum domain — 2026-12-07

Direct VST2 runtime probing closed stable NoteOn voicings for chord enums 0..51. The exact tuple matrix is documented in docs/CHORD_ENUM_RUNTIME_2026-12-07.md and represented by VERIFIED_CHORD_VOICINGS in the clean-room state model.

Enums 52..55 remain unclassified: controlled probes accepted the state chunk but did not produce stable NoteOn output and hit the probe timeout. This is a runtime boundary, not a proof that the values are invalid.

## Evidence boundary

Observed runtime receipts remain external to the suite repository. Do not copy
factory presets, plugin binaries, Wine prefixes, raw chunk captures or other
proprietary artifacts into this repository.

## Audit — 2026-12-08

Fresh native VST2 receipts for chord IDs 0, 4 and 51 match the model and full note lifecycle (including 16 CC123 events). The clean-room validator now rejects unverified chord IDs; this does not classify native 52..55. External capture hashes and replay details: [suite audit](../../docs/AUDIT_2026-12-08.md).
