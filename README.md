# Audiomodern Suite RE

Reverse-engineering and interoperability research for Audiomodern products.

## Phase 1 — Riffer 4

Riffer is the initial research target. This repository documents observed behavior, file formats, binaries, presets, MIDI behavior, plugin-hosting behavior, and compatibility findings.

This is independent research. Do not commit proprietary binaries, copyrighted content, credentials, license keys, or material that bypasses entitlement/licensing controls.

## Scope

- Riffer 4: primary target
- Other Audiomodern products: investigate shared formats/runtime only where evidence supports it
- Prefer local evidence and reproducible experiments

## Research layout

- `products/riffer/` — Riffer-specific findings and experiments
- `docs/` — cross-product architecture and methodology
- `tools/` — reproducible analysis helpers
- `tests/` — compatibility/regression checks

## Audit and verification

- [Native engine models — 2026-12-09](docs/NATIVE_ENGINE_MODELS_2026-12-09.md)

- [Native differential closures — 2026-12-08](docs/RESEARCH_CLOSURES_2026-12-08.md)
- [Suite RE continuation — 2026-12-08](docs/SUITE_RE_CONTINUATION_2026-12-08.md)
- [RE Studio suite audit — 2026-12-08](docs/AUDIT_2026-12-08.md)
- Local full evidence replay: `python3 tools/verify_suite.py --lab-root ../audiomodern-re --strict`. External evidence remains outside Git; strict mode rejects skipped tests.
