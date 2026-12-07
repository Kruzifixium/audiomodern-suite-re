# Riffer 4.1.0 — root fallback 0x8daa60 (2026-12-06)

## Status

The previously open root fallback at 0x8daa60 is now structurally understood
from the pristine 4.1.0 binary.

It is a deterministic fallback selector used when the normal root-note search
does not produce a usable candidate. It does not contain its own PRNG.

## Call sites

The helper has exactly two direct call sites in the reference binary:

- 0x8ac38f
- 0x8accb2

Both callers place the helper result into the generated root/pitch value.

The FILL call at 0x8accb2 is now argument-level verified:

- RDI = track + 0x8a8 (the note/pitch lookup object)
- ESI = style + 0x08
- EDX = style + 0x10
- ECX = style + 0x14

The first call site at 0x8ac38f is verified as a direct helper call with the
lookup object in RDI; its remaining integer arguments are inherited from the
surrounding pitch-preparation path and remain intentionally unlabeled here.

## Helper behavior

Function 0x8daa60:

1. accepts a note/pitch lookup object in RDI plus three integer constraints;
2. derives a lower/upper working bound from the three inputs;
3. first probes a baseline candidate through helper 0x841590;
4. if the result is outside the requested bounds, it scans successive
   positive offsets from the baseline;
5. the scan is bounded by the literal 0x19, i.e. at most 24 increments;
6. every candidate is validated through 0x841590;
7. the successful value is clamped back into the requested lower/upper bounds;
8. the final candidate is returned in EAX.

The repeated helper calls at 0x8daa99, 0x8daabf, and 0x8dab0f all use the same
lookup routine. The loop terminates at 0x8daaec after the 0x19 bound is reached.

## What 0x841590 contributes

0x841590 is a tree/ordered-note lookup helper, not the source of randomness.
It walks the note/pitch structure rooted in the supplied object and writes the
selected value through the output pointer. Its behavior includes bounded
0..127 note clamping and ordered tree traversal.

Therefore the root fallback is best described as:

normal root search exhausted
→ bounded nearby-candidate scan
→ ordered note/pitch lookup
→ bound clamp
→ root fallback result

## Confidence

VERIFIED STRUCTURAL from the pristine binary.

The exact user-facing label of the fallback and the precise semantic meaning
of each caller's three integer constraints remain deliberately neutral.
