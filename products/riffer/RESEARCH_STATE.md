# Riffer Research State

Source baseline: `/home/kruzi/Work/Research/audiomodern-re/riffer-4.1.0`

The prior Riffer research checkout is clean on `main` and contains substantial verified work. This suite repository now carries the clean-room baseline/model/test subset; proprietary binaries, factory assets and raw runtime evidence remain outside the suite repository.

## Verified baseline carried forward

- Target: Riffer 4.1.0 Linux
- `StepSequencerAlgorithm` / `IRiffAlgorithm` RTTI and generator path characterized.
- MT19937 generator state and random primitive characterized.
- Visible style selection is modeled as a multi-layer pipeline rather than a single style enum.
- Pattern density/thinning/addition behavior has substantial verified coverage.
- Event-shaper/onset behavior has substantial verified coverage.
- Native MIDI export path has runtime and E2E evidence in the source research checkout.
- Clean-room MIDI writer/export models and regression tests are included here.

## Still open / highest-value

1. Close remaining generator/profile semantics with runtime evidence.
2. Map remaining note/value transformation around `0x8e73xx`.
3. Consolidate the verified export model into the suite-level regression structure.
4. Identify which Riffer subsystems can provide evidence for an Audiomodern shared core.
5. Then move to Soundbox Group-S → preset/state → engine/audio.

## Verification receipt — 2026-12-06

- Suite checkout verified on `main`; Riffer executable Build ID matches the recorded `96d35eff65b2a8a0b34260fd54fdcd32a7133caa`.
- The executable's current SHA-256 is `71701aa9005411f419c72d04336fe182ca45f5c8c2afdaa18421c1cc92962adf`; the prior handoff's digest does not match this live file. Build ID alone does not establish byte identity, so binary-derived notes should be rechecked against this copy before relying on offsets.
- Parity tests now accept external runtime evidence via `RIFFER_EVIDENCE_DIR` and skip cleanly when it is absent. This preserves the clean-room repo without copying raw captures.
- Offline test run: 23 tests, 17 passed, 6 skipped (external evidence absent).
- External evidence run against `/home/kruzi/Work/Research/audiomodern-re/riffer-4.1.0/evidence`: 23 tests passed, 0 skipped.
- Commit `5873661` pushed to `origin/main`.
- This closes test portability only. It does not close the open runtime semantics in `0x8e73xx` or the generator as a whole.

## Evidence policy

Raw runtime logs, generated MIDI files, proprietary binaries, installer archives and factory preset content stay in the local research checkout unless there is a clear, legally appropriate reason to publish them. This repository stores reproducible models, tests and factual research notes.
