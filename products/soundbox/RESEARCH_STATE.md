# Soundbox RE state

Target: Soundbox 1.3.8 Linux, Build ID `8ce8bfe8463947ae1181b861116ddae168e09db8`.

## Verified

- The Spectra Group `<S>` field uses Soundbox's custom six-bit alphabet `.ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+` and decodes as 103 text characters to 77 bytes.
- The clean-room codec roundtrips all 58 Spectra groups exactly. Variable byte offsets are `2, 6, 7, 9, 11..27, 36..41, 44`; this distribution does not assign field semantics.
- The real Soundbox import path materializes 58 `.sbgrp`, 30 `.sbset`, 55 sample files and `library.amx`. Group `<S>` text is preserved byte-for-byte through import. The clean-room loader now accepts both standalone .sbgrp XML and pack.amx Group collections.
- A native UI preset load resolves the `.sbset` group references and opens the three referenced WAVs on note-on. Captured output contains non-zero PCM (RMS `0.025936`, peak `0.1196`) at 48 kHz stereo.
- Static inspection of `0x8bee20` → `0x8c0fa0` shows another encoder-backed `Engines` XML record, including selected entry bytes plus an 0x80-byte block. This path is not yet linked to the Group `<S>` consumer.

Evidence identifiers and external artifact digests are recorded in [the Soundbox evidence receipt](evidence/SOUNDBOX_EVIDENCE.md). Proprietary binaries, pack assets and raw captures remain outside this repository.

## Still open

1. Prove the direct GroupManager/group-load caller that consumes the 77 decoded bytes.
2. Correlate concrete `AMSamplerSound` and group-state fields to exact byte/bit offsets.
3. Perform at least one controlled runtime parameter change, then correlate setter, live field and changed Group `<S>` byte(s).
4. Implement a semantic clean-room decoder only for fields proven by differential runtime evidence.
5. Extend regression fixtures as semantic fields close, then verify the complete group → preset → engine state → audio chain against controlled state changes.

The codec layer is closed; Group `<S>` semantics and the end-to-end semantic mapping are not.

## Audit — 2026-12-08

Canonical pack inspector now validates the observed preset/group/sample graph with bounded sample-header reads. Real Spectra pack: 30 presets, 58 groups, 55 sounds and 55 sample containers, PCM WAV. Missing/malformed presets and dangling references are covered by regression. This is structural validation, not a new native audio or Group-S semantic result. See [suite audit](../../docs/AUDIT_2026-12-08.md).
