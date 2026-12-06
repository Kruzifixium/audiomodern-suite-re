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

## Evidence policy

Raw runtime logs, generated MIDI files, proprietary binaries, installer archives and factory preset content stay in the local research checkout unless there is a clear, legally appropriate reason to publish them. This repository stores reproducible models, tests and factual research notes.
