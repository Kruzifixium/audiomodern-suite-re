# Audiomodern Suite RE — Canonical Roadmap

Status: ACTIVE  
Current primary target: **Riffer 4 / 4.1.0**  
Repository: `audiomodern-suite-re`

## Mission

Build a reproducible, evidence-driven technical understanding of Audiomodern's product family, starting with Riffer and expanding only where cross-product evidence justifies it.

The target is not a pile of isolated decompilation notes. The target is a **suite-level model**:

**L0 Inventory → L1 Static → L2 Runtime → L3 Artifact → L4 Behavioral Model → L5 Regression**

Every major claim should move through those evidence levels where practical.

---

## 2026-12-06 consolidation

The former Audiomodern RE research workspace is now integrated into this Git
repository at the clean-room/documentation level.

- Riffer deep-RE narrative and reproducible research tooling are versioned under
  products/riffer/docs/ and products/riffer/tools/.
- Historical suite-wide RE reports/manifests are archived under
  docs/research-archive/.
- The original Riffer checkout remains a local evidence lab for raw captures,
  reference binaries and Ghidra databases; those artifacts are intentionally
  not duplicated into the canonical repository.
- The suite remains the canonical Git source for clean-room models, tests,
  research notes and suite-level architecture.

## 2026-12-08 RE Studio audit

See [audit and prioritized frontier](AUDIT_2026-12-08.md) for live census, verification and evidence-based next steps. No shared implementation is claimed from marker names alone.

## Milestones

### M0 — Suite Census
**Goal:** establish the real local Audiomodern surface.

- Inventory installed products, versions, binaries, plugins and data locations.
- Identify existing RE repositories and prior analysis.
- Establish common tooling and evidence conventions.
- Record which products are actually available for analysis.
- Separate verified facts from hypotheses.

**Current:** partially established.

### M1 — Riffer Generator Closed
**Goal:** make Riffer the first deeply understood product.

- Binary/module inventory.
- Startup/runtime architecture.
- Generator/sequence model.
- Musical parameter flow.
- MIDI/event generation.
- Preset formats and state serialization.
- UI → engine mapping.
- Export pipeline.
- Plugin-hosting boundaries.
- Regression fixtures for closed behaviors.

**Important existing evidence:**
- Riffer 4.1.0 has already been locally analyzed.
- Existing Riffer Ghidra analysis classes exist.
- Factory `.amp` presets are present locally.
- Riffer export pipeline was previously closed:
  `EXPORT → 0x5357c0 → 0x5359e0 → 0x82f9a0(mode=1) → 0x7f6230 → native MIDI`.
- Prior Riffer RE work reached a clean repository state in the older `audiomodern-re/riffer-4.1.0` checkout.

**Current:** Riffer P0-1 / export path CLOSED; generator/runtime closure remains the main Riffer target.

### M2 — Soundbox Audible
**Goal:** establish a second product as an independent behavioral anchor.

Priority path:

**Group-S → Preset/Engine-State → Engine → Audio**

- Decode/characterize Group-S.
- Map preset loading to engine state.
- Identify sound engine boundaries.
- Verify audible behavior with controlled probes.
- Record serialization and parameter mappings.

**Current:** codec and runtime import/load/audio boundaries are verified; Group-S field semantics remain open. See `products/soundbox/RESEARCH_STATE.md`.

### M3 — First Shared Core
**Goal:** distinguish genuinely shared Audiomodern infrastructure from product-specific code.

Compare Riffer and Soundbox for:

- preset/state containers
- serialization conventions
- parameter IDs/ranges
- licensing/runtime scaffolding
- plugin wrappers
- MIDI abstractions
- UI/runtime boundaries
- shared resource conventions

Only promote a component to “shared core” after evidence from multiple products.

### M4 — Third-Product Confirmation
**Goal:** test whether the emerging shared model generalizes.

**Current candidate: Chordjam 1.5.0.** Existing local RE provides a working VST2 runtime harness, a writable XML state chunk, and controlled runtime closure for root/scale/chord/velocity/inversion axes. The canonical suite now carries the clean-room findings and state model. Raw plugin/chunk/runtime artifacts remain external.

**Status:** evidence-backed candidate; shared-core conclusions still provisional.

Select the third product based on evidence/value, not product-name symmetry.

Candidate families can include other Audiomodern instruments/effects, but selection follows the strongest shared-core hypotheses.

### M5 — Clean-Room Suite Models
**Goal:** convert verified observations into reproducible, clean-room-compatible models.

For each closed subsystem:

- behavioral specification
- input/output contract
- fixtures
- compatibility tests
- deterministic probes where possible
- implementation independent of proprietary code/assets

No proprietary binaries or copyrighted factory content belong in the repository.

### M6 — Critical Paths Closed
**Goal:** finish the suite-level model to the point where the important product behaviors are reproducibly understood.

Completion requires:

- critical Riffer generator paths closed
- critical Soundbox audio/preset path closed
- shared-core hypotheses confirmed or rejected
- cross-product evidence recorded
- regression suite green
- research receipts reproducible
- unresolved areas explicitly classified as unknown/speculative

---

## Current Priority Queue

### P0 — Riffer
1. Establish exact Riffer 4.1.0 binary/version inventory.
2. Consolidate the existing `audiomodern-re/riffer-4.1.0` research into this suite repository without blindly duplicating history.
3. Continue the generator/runtime closure work around the known high-value functions.
4. Turn existing discoveries into fixtures and regression checks.
5. Keep the already-closed MIDI export pipeline as a regression anchor.

### P0 — Soundbox
Current parallel evidence-backed work (without claiming Riffer closure):

1. Group-S characterization.
2. Preset → engine-state mapping.
3. Engine/audio path.
4. Controlled audible verification.

### P1 — Shared Core Census
Run early, but keep conclusions provisional until multiple products provide evidence.

---

## Working Method

For every task:

**INSPECT → ANALYZE → IMPLEMENT → TEST → VERIFY → REASSESS**

A task is not “done” because a hypothesis looks plausible or a single probe works.

A closed item needs:

- concrete evidence
- reproducible procedure
- observed result
- regression/verification where practical
- clean working state / receipt

---

## Research Rules

- Prefer local evidence and local tooling.
- Do not waste external API/token budget when local evidence is sufficient.
- Do not bypass licensing or entitlement controls as a research objective.
- Do not commit proprietary binaries, credentials, license keys or copyrighted factory content.
- Treat decompilation output as evidence, not automatically as ground truth.
- Record uncertainty explicitly.
- Latest verified evidence wins over stale notes.

## Verified continuation — 2026-12-08

See [native suite continuation receipt](SUITE_RE_CONTINUATION_2026-12-08.md). Gatelab, Playbeat, Freezr and Loopmix are now host-loaded, state receipts are regression-tested, Chordjam host timing ABI is corrected, and Soundbox Group-S uses the verified shared 75-byte codec. Product-level DSP and remaining field semantics are not yet closed.
