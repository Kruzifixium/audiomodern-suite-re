# Riffer Research State

Source baseline: `/home/kruzi/Work/Research/audiomodern-re/riffer-4.1.0`

The prior Riffer research checkout is the local deep-research/evidence lab and currently contains uncommitted current-state research edits. This suite repository carries the canonical clean-room baseline/model/test subset plus the reproducible research tooling and deep RE narrative; proprietary binaries, factory assets and raw runtime evidence remain outside the suite repository.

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

1. Native `.mid` serializer breadth across styles and factory profiles; generator-level multi-seed/style parity is already closed for the five modeled families.
2. Remaining generator/profile semantics: +0x4c / descriptor +0x0a UI semantics, runtime activation of the 0x8daa60 root fallback, and rare ghost/Smart-Randomization branches.
3. Compact-record +0x05 upstream writer/source; its export-boundary behavior is closed as an eligibility gate. Compact-record +0x04 is closed as the MIDI pitch input forwarded to AMSequencer +0x70.
4. Identify which Riffer subsystems can provide evidence for an Audiomodern shared core.
5. Then move to Soundbox Group-S → preset/state → engine/audio.

## Verification receipt — 2026-12-06

- Suite checkout verified on `main`; Riffer executable Build ID matches the recorded `96d35eff65b2a8a0b34260fd54fdcd32a7133caa`.
- The installed `Riffer 4` SHA-256 is `71701aa9005411f419c72d04336fe182ca45f5c8c2afdaa18421c1cc92962adf`, while the preserved `Riffer 4.orig-20261205` exactly matches the handoff's pristine digest `56a0f649f4198304ec92bb603d24991a40480583c0ff24f727bf6956fc891f79`. Both report Build ID `96d35eff65b2a8a0b34260fd54fdcd32a7133caa`. The mismatch is consistent with the previously documented experimental local patch; use the preserved pristine file for static binary-derived claims and do not treat same Build ID as byte identity.
- Parity tests now accept external runtime evidence via `RIFFER_EVIDENCE_DIR` and skip cleanly when it is absent. This preserves the clean-room repo without copying raw captures.
- Offline test run: 23 tests, 17 passed, 6 skipped (external evidence absent).
- External evidence run against `/home/kruzi/Work/Research/audiomodern-re/riffer-4.1.0/evidence`: 23 tests passed, 0 skipped.
- Event-shaper model replay against the existing runtime matrices passed independently: 192 calls / 232 events / 228 note and velocity consumer checks, plus 175 calls / 261 events / 261 note and velocity consumer checks; both with zero mismatches.
- The model and baseline now call descriptor byte `+0x0a` and event code `+0x20` neutral names where semantics are still open. This preserves the observed behavior without presenting a behavioral correlate as a proven UI/domain label.
- Re-ran the source research checkout's full evidence-backed Riffer verification suite with Python 3.14: `deep_re_verify.py` ran 112 tests and passed. ResourceWarnings report unclosed reads in the old research scripts; no test failed. The suite checkout's own 23 tests also pass as recorded above.
- Replayed the canonical suite-repository clean-room models against external captured runtime rows: Hook (44 calls/301 events), Neon Drive (114 runs), Rubycon (74 runs), Lead Arps (94/94 E2E), Guitar (62/62 E2E), Swing/Fill (228 setters, 341 maps, 132 fills), UI config (38 generations), Step Descriptor (214 calls), and Bass Hooks (212/212 E2E; 548/548 bar lists; 212/212 RNG end states). Every checker returned zero failures.
- Removed the event-shaper model's NumPy runtime dependency while preserving explicit IEEE-754 binary32 rounding; added unit coverage for rounding, swing offsets, repeated gates, velocity clamps and the neutral derived-code behavior. Replay against both event-shaper runtime matrices remained exact (zero mismatches); suite tests now run without an external numeric package.
- The suite-level export implementation/regression path is now covered by fixed-seed native MIDI capture parity plus a five-artifact native MIDI roundtrip matrix. Generator-level multi-seed/style parity is also covered for Guitar, Hook, Lead Arps, Neon Drive and Rubycon. Remaining export breadth is specifically additional native receipts for styles/internal profiles not represented by the preserved five MIDI artifacts.
- Latest Riffer commits pushed to `origin/main`: `7549fb2` compact record export semantics, followed by the serializer matrix changes in the current worktree.

- Historical note, superseded by later evidence in this file: test portability alone did not close the runtime semantics. The pitch table, formula, and full selector domain were subsequently closed with static and controlled runtime evidence; other generator/profile semantics remain open.

## Pitch candidate update — 2026-12-06

- Corrected the prior misclassification of `0x8e7b30`: it allocates one of ten signed `int32` pitch-candidate arrays; selector comes from normalized generator config `+0x04` (scale class).
- Added the clean-room table model and regression tests, including the native default for selectors outside `0..9`. The existing UI-config mapping resolves its visible scale IDs into this table domain.
- Runtime cross-check: captured event-shaper matrices show config `+0x04 = 1` for 192 baseline and 175 gate rows. A controlled runtime override then exercised every selector 0 through 9 and matched 120/120 event pitch values; the full formula and selector domain are closed. UI scale-to-class mapping is separately modeled; visible style/profile semantics remain open.
- Suite tests: 40 passed with `RIFFER_EVIDENCE_DIR` set; runtime pitch regression covers the 493 baseline/gate records and 120 all-selector records. The full source verification suite ran 112 tests and passed.
- Commits pushed: `22e377f` (table mapping), `c675cf9` (scale-class connection).

## Fixed-seed MIDI timing closure — 2026-12-06

The native fixed-seed path now has explicit runtime timing parity at the final
MIDI note boundary:

- 22 packed 0x8bb620 records;
- 22 native note pairs;
- exact 12/5 start conversion;
- exact 12/5 duration conversion;
- clean-room/native writer parity.

Canonical receipt: products/riffer/docs/FIXED_SEED_TIMING_PARITY_2026-12-06.md.

Universal multi-seed/style timing breadth remains open. The compact 0x8bb620
helper is now closed through its full verified native export boundary:
subdivision positions are normalized through a zero-initialized scratch region
whose effective bucket is 0, then passed through AMSequencer +0x70 (exact MIDI
pitch mapper) and +0x78 (exact MIDI channel lookup) into the 0x7f8e60 3-byte
Note-On constructor.

The upstream compact timing contract is also closed: the eight-byte source
record uses +0x00 as start and +0x02 as duration/span, and the final packed
request is exactly [start, start+duration]. Direct runtime evidence matched all
18 paired pre-pack/post-pack records.

Descriptor generator lanes +0x34/+0x38/+0x3c/+0x4c are now closed at both
static data-flow and runtime-differential level. The +0x4c lane is confirmed as
a logarithmic random-accumulation input feeding descriptor +0x00.

Still open here: broader native export parity, compact record +0x05 upstream
writer/source (export eligibility is closed), descriptor +0x0a semantics,
root fallback runtime activation and rare generator branches. Compact record
+0x04 export pitch is closed.

## Evidence policy

Raw runtime logs, generated MIDI files, proprietary binaries, installer archives and factory preset content stay in the local research checkout unless there is a clear, legally appropriate reason to publish them. This repository stores reproducible models, tests and factual research notes.


## All-selector pitch runtime verification — 2026-12-06

- A GDB probe used the pristine Riffer 4.1.0 binary, isolated HOME/XDG directories, and a temporary in-process config override that was restored after each event-shaper call. No binary patch was made; locked export/import features were not accessed.
- Selectors 0 through 9 each received 12 event-shaper calls. The clean-room pitch model matched all 120 emitted pitch fields exactly. Raw capture remains external at `/home/kruzi/Work/Research/audiomodern-re/riffer-4.1.0/evidence/pitch_scale_runtime_20261206.jsonl` (SHA-256 `ac62bbbf649f10a036769c00be6ccffaf671775d5f706c2e452414c7da174b9f`).
- The full formula is now verified across the complete table selector domain. Visible style/profile closure and the remaining generator breadth are still open.

## Audit — 2026-12-08

Six static test modules now default to the pristine executable; identity regression checks its SHA-256. Fresh native Riffer runtime was not executed in this audit. See [suite audit](../../docs/AUDIT_2026-12-08.md).
