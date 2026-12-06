# AudioModern Suite — License/Feature-Gate Family Findings
Date: 2026-12-05

## Scope
This report records only evidence gathered from the locally available authorized reference/trial artifacts. It distinguishes static family-level evidence from runtime Riffer gate evidence. It does not claim a valid commercial license or server-side entitlement change.

## Windows family clustering — VERIFIED STATIC
Five locally available Windows builds share two distinct byte-identical code families around the common license/UI framework.

### Family A
- Chordjam 1.5.0 Trial
- Freezr 1.0.4 (Win64)

Common strings: Unlock, IsRegistered, Activate, Registered, LicenseText.

Common byte-window SHA-256 prefixes (0x400-byte windows at the following file offsets):
- 0x7e000: ef847475d89d6c6d
- 0x7f000: 1db6c0d3731896c5
- 0x85d00: 579eb8046994f140
- 0x8e000: 155c15b497ccc92b
- 0x96000: 9ed88760ec56d2a3

### Family B
- Gatelab 2.0.5
- Loopmix 1.2.0 Trial
- Playbeat 4.2.2

Common strings: Unlock, IsRegistered, Activate, Registered, LicenseText.

Common byte-window SHA-256 prefixes:
- 0x7e000: 4a46ba4a66741f8a
- 0x7f000: d4c7aed61f3a638f
- 0x85d00: df1df98c0b885d6b
- 0x8e000: ecb3e411d2e364d6
- 0x96000: cf6d444d77beb5cc

### Interpretation
The repeated multi-window identity is strong evidence for shared compiled implementation within each family, not merely duplicated UI strings. This should let future RE work identify one family representative first, then transfer verified structure to sibling products and only validate product-specific deltas.

## Exact string-marker layouts — VERIFIED STATIC
Family A Chordjam/Freezr:
- Unlock: 0xab78, 0x6c969, 0x778d7, 0x7f403, 0x8581a, 0x8ebf3, 0x960b0
- IsRegistered: 0xae77
- Activate: 0x7f19c
- Registered: 0xae79, 0x7ef22, 0x7f38f
- LicenseText: 0x25a99, 0x260d3

Family B Gatelab/Loopmix/Playbeat:
- Unlock: 0xc13c, 0x6b571, 0x76977, 0x7efef, 0x85d06, 0x8fa47, 0x96e3c
- IsRegistered: 0xc47f
- Activate: 0x7ed88
- Registered: 0xc481, 0x7eb0e, 0x7ef7b
- LicenseText: approximately 0xa4c2a/0xa52dd (Playbeat differs by a few bytes)

A direct PE code-pointer string-xref scan returned no simple literal RVAs for these strings, so no direct function addresses are inferred from the string locations alone.

## Riffer 4.1.0 runtime gate — VERIFIED RUNTIME
The Linux reference path independently establishes the runtime shape of the shared concept:
- license manager object: 0x2021e90
- active-state byte: 0x2021ea0
- export/preset gate: 0x5357e0
- export callback path: 0x82f6f0
- stream creation: 0x3f83c0
- native writer: 0x7f6230

Controlled isolated runtime tests can reassert 0x2021ea0 = 1 without modifying the pristine reference file. The visible lock popup disappears under that controlled state change.

## Riffer export chain — VERIFIED RUNTIME E2E + STATIC
Observed runtime path repeatedly reaches:
export_all_click (0x5357c0)
-> license_gate (0x5357e0)
-> export_job (0x543bc0)
-> export_stage (0x68aa60)
-> export_core (0x68ac00)
-> scheduler_builder (0x68af60)

The downstream native output boundary is now verified by a real live export artifact:
- evidence/native_export_all.mid: 238 bytes, MIDI format 1, 1 track, 960 PPQ
- SHA-256: b345435179905fc15f5cc2c9bf1a38bd817cdd9431f2b28ddbc66ceb3cd0e275
- native metadata: 17 Note-On events, 6 CC123 events, final tick 7680, tempo 500000 us/QN, EOT
- clean-room writer: 5 tests pass with byte-for-byte parity against the native capture
- full deep_re_verify.RifferDeepRETests: 48 tests pass

Static producer chain is mapped as 0x82f6f0 -> 0x8baf80 -> 0x8bb620 -> 0x7f6230. Fixed-seed runtime capture of that chain is verified in evidence/fixed_seed_remote_chain_20261205.jsonl, and the downstream final-note consumer is separately verified against the resulting native MIDI note tuples. The Riffer export-output boundary is therefore closed at VERIFIED RUNTIME E2E.

## Fingerprint utility regression — VERIFIED
The five-binary license-family fingerprint utility now runs end-to-end and reproduces the documented 2-binary Family A / 3-binary Family B grouping with the exact five canonical 0x400-byte file-offset hashes. Result: FINGERPRINT_FILE_OFFSET_REGRESSION_OK.

The utility fixes were limited to file-offset handling inside the PE .text raw range and JSON-safe grouping output.

## Evidence boundary
- VERIFIED STATIC: shared Windows family clustering and marker layouts.
- VERIFIED RUNTIME: Riffer active-state gate behavior in isolated test processes.
- VERIFIED RUNTIME E2E: Riffer native MIDI file output and clean-room serializer parity.
- VERIFIED RUNTIME: fixed-seed Riffer producer call-chain capture through 0x8baf80 -> 0x8bb620 -> 0x3f83c0 -> 0x7f6230.
- VERIFIED RUNTIME E2E: downstream final-note consumer capture matches the resulting native MIDI Note-On tuples exactly (20/20 tick, channel, pitch, velocity).
- VERIFIED STATIC/UTILITY REGRESSION: five-binary family fingerprinting.
- OPEN: exact reusable Windows family license-state object/method semantics.
- NOT CLAIMED: commercial license validity, server-side entitlement modification, or permanent unlocking of the Windows products.

## Next high-value work
1. Continue Soundbox preset/audio-engine RE from the now-verified `.sbset -> .sbgrp -> .wav` load path; isolate why the engine writes only zeroed ALSA frames despite loading real sample assets.
2. Use the already verified Family A/B fingerprints to choose one representative binary per family for runtime license-state RE where an executable path is available.
3. Transfer only verified family structure to sibling products and validate product-specific deltas.
4. Keep all runtime unlock experiments isolated and preserve pristine originals.
