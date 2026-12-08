# Soundbox evidence receipt — 2026-12-06

## Target identity

- Version: Soundbox 1.3.8 Linux standalone
- Build ID: `8ce8bfe8463947ae1181b861116ddae168e09db8`
- Executable SHA-256: `4722e57b79675318b6f4fa7aab8c6cb71661feea3821cd49af50a266f8dd0a65`
- Executable and official pack remain in the local research tree, outside this repository.

## Group-S codec / corpus

- Spectra corpus: 58 groups, each literal 75. prefix + 100 encoded characters → 75 bytes (corrected 2026-12-08).
- Alphabet: `.ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+`.
- Historical corpus JSON SHA-256 (contains superseded decode): `ecf4f15ab63a23e2b08d41464690df8fdcb1e8bae5236ecd93ff8289aadfa84a`.
- Source: `/home/kruzi/Work/Research/audiomodern-re/products/soundbox/evidence/group_state_corpus_20261205.json`.
- Regression command: `SOUNDBOX_PACK_AMX=/home/kruzi/Work/Research/audiomodern-re/products/soundbox/free-packs/range-probe/spectra/inspect/pack.amx python3 -m unittest discover -s products/soundbox/tests -v`.
- Result in this run: 3 tests passed, including all 58 corpus roundtrips and the sparse-offset vector.

## Runtime import/load/audio

- Detailed capture: `/home/kruzi/Work/Research/audiomodern-re/products/soundbox/evidence/spectra-nonzero-audio-2026-12-05/README.md`.
- The reference run imported the official free Spectra pack, double-click-loaded `SOLS - PD Basik Pad`, opened its three referenced WAV samples on note-on and measured non-zero native PCM: RMS `0.025936` (−31.7 dBFS), peak `0.1196`.
- The earlier 2026-12-05 import note described a prior selection-only/synthetic path that produced silence. It is superseded for the full audio path by the later native UI run above; the earlier result remains valid only for its own setup.

## Serializer boundary

- Static note: `/home/kruzi/Work/Research/audiomodern-re/products/soundbox/evidence/group_state_serializer_boundary_20261206.txt`.
- Observation: `0x8bee20` creates an `Engines` XML node, calls `0x8c0fa0` for records, and `0x8c0fa0` calls the verified custom encoder at `0x5906a0`.
- Limit: no direct GroupManager → Group `<S>` caller/consumer relationship has been established; no semantic field names are inferred from this serializer path.

The historical MSB-first 77-byte interpretation and its offset vector are superseded by the corrected shared codec and native encoder evidence in [the continuation receipt](../../../docs/SUITE_RE_CONTINUATION_2026-12-08.md).
