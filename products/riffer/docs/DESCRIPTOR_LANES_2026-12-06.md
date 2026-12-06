# Riffer 4.1.0 — descriptor lane roles (2026-12-06)

## Status

The structural roles of generator configuration lanes +0x34, +0x38, +0x3c
and +0x4c in the step-descriptor path at 0x8e6250 are now verified against
the pristine 4.1.0 reference binary.

This closes data-flow roles, not the final product/UI semantic names. Those
names remain deliberately neutral until runtime differential evidence supports them.

## +0x34 / +0x38 — degree-selection randomizer inputs

At 0x8e64f5..0x8e651c the generator:

1. reads config +0x38;
2. multiplies it by the binary32 constant at 0xa5e674 (-0.55f);
3. adds 0x9ea004 (2^32 as float);
4. multiplies the result by config +0x34;
5. calls the non-uniform integer randomizer at 0x8e8f50;
6. stores the returned integer to descriptor +0x00.

Therefore +0x38 directly shapes the random degree/integer-selection input,
+0x34 scales the same stochastic lane, and 0x8e8f50 is the downstream
non-uniform integer randomizer.

No visible/UI semantic label is assigned here.

## +0x3c — octave / vertical-displacement input

At 0x8e632e..0x8e63d3 the generator reads config +0x3c, combines it with
the range/profile value at [RBP+0x08], runs the same logarithmic/random
normalization family, and writes the resulting integer into descriptor +0x04.

The clean-room descriptor model already represents +0x04 as octave.

Thus +0x3c is structurally verified as the octave / vertical-displacement
control of the descriptor generator. The exact product/UI label remains open.

## +0x4c — logarithmic random-accumulation input for degree generation

At 0x8e668a..0x8e6987:

- config +0x4c is loaded directly into the stochastic workspace;
- the value is transformed through a logarithmic path using the 60.0 constant at 0x9ea014;
- the derived integer controls the repeated random-accumulation loop calling 0x8e47a0;
- the accumulated result feeds the degree/integer output eventually written to descriptor +0x00 at 0x8e6987.

This is now runtime-differentially verified: forcing +0x4c to
-10.0, -1.0, 0.0, 0.5, 1.0, 2.0, 10.0 and 100.0 produced distinct
descriptor +0x00 distributions in the native generator.

Therefore +0x4c is part of the degree-generation randomization path, not a
direct semantic control for descriptor +0x0a.

Descriptor +0x0a remains a separate, still-unlabeled stochastic/articulation
field. No Bend, Slide, or Smart Randomization label is assigned without
independent evidence.

## Runtime verification status

A targeted one-variable runtime matrix was executed through the real step-
descriptor builder and captured 381 descriptor calls.

Verified runtime differential effects:

- +0x34: values 0.0, 0.5 and 1.0 produced distinct descriptor +0x00
  distributions across 32 calls per value;
- +0x38: values 0.0, 0.5 and 1.0 produced distinct descriptor +0x00
  distributions across 32 calls per value;
- +0x3c: values 0.0, 0.5 and 1.0 produced distinct descriptor +0x04
  distributions across 32 calls per value.

The clean-room descriptor checker remains exact on the broader runtime matrix:
199 calls, 0 model failures.

A dedicated +0x4c runtime matrix exercised -10.0, -1.0, 0.0, 0.5, 1.0, 2.0,
10.0 and 100.0. All values changed the native descriptor +0x00 distribution,
confirming a real differential effect in the degree-generation lane.

The +0x4c static path confirms the logarithmic random-accumulation structure:
the value is transformed using log(), normalized against the 60.0 constant at
0x9ea014, converted to an integer sample/iteration bound, and used in the
repeated random accumulator that feeds descriptor +0x00 at 0x8e6987.

This closes runtime differential parity for all four configuration lanes
+0x34/+0x38/+0x3c/+0x4c at the binary-behavior level.

Still open:
- exact product/UI labels;
- semantic interpretation of descriptor +0x0a;
- rare branches that may consume these lanes differently.

Evidence:
descriptor_targeted_runtime_20261206.jsonl
and
descriptor_4c_deep_20261206.jsonl.
