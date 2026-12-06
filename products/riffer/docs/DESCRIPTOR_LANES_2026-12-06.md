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

## +0x4c — secondary articulation/flag probability input

At 0x8e668a..0x8e6e72:

- config +0x4c is loaded into the stochastic workspace;
- a separate logarithmic/random threshold is derived;
- the final probability comparison produces AL;
- 0x8e6e61 writes that byte directly to descriptor +0x0a.

Therefore +0x4c is structurally verified as the input controlling the
secondary articulation/flag decision represented by descriptor +0x0a.

The semantic meaning of descriptor +0x0a is still intentionally unknown.
This finding must not be promoted to Bend, Slide, or Smart Randomization
without independent runtime evidence.

## Runtime verification status

The static/data-flow role is verified. Full one-variable runtime differential
parity for all four fields remains open.

The current GDB UI harness can follow desktop helper processes before the actual
generator process, so its present failure is an instrumentation/process-selection
limitation rather than product evidence.

Next runtime target:

- vary +0x34 while holding all other inputs fixed;
- vary +0x38 independently;
- vary +0x3c independently;
- vary +0x4c independently;
- compare descriptor/event outputs and RNG consumption.
