# Gatelab 2.0.5 gate gain

Eight native captures, 192,000 samples each, constant 0.15 input at 48 kHz,
120 BPM, four steps, 1/16 quantization, stereo/density/envelope/filter off,
no shuffle or infinity. State readback confirmed each requested setting.
Only ordinary musical state fields were edited. Native/host opaque trailers
preserved, original plugin unmodified.

Constant targets 0, .25, .5, 1 reproduce exact input multiplication.
Pattern [1, 0, .5, .25] repeats with 6000 samples per step. Smoothing
coefficient alpha = 0.1 - 0.099*smooth, verified at 0, .25, .5, 1.
For each sample gain += alpha*(target-gain); output = input*gain.
Phase and initial gain are aligned to one measured anchor per capture;
remaining full waveform matches under RMS 1e-8 and peak 3e-8. This does
not independently prove transport phase or sample-rate scaling.

Independent model: products/gatelab/models/gate_envelope.py.
Replay: python3 tools/verify_suite.py --lab-root ../audiomodern-re --strict.

Capture scripts in tools/native_probes/gatelab_steps are the executed
source snapshots. Copy to a fresh external lab directory, adjust the output
name in run.py, compile signal.c with cc -O2 -ljack -lm, and run from lab
root using an isolated Wine prefix and private PipeWire server. Never
overwrite the original evidence directory.
