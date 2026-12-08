# Isolated Gatelab audio probe

These are the scripts used for the native JACK/PipeWire capture on 2026-12-08.
Copy the three files to the external lab directory suite-audio-runtime (do not
overwrite a previous receipt), compile jack_signal.c with gcc -O2 -Wall
jack_signal.c -o jack_signal -ljack -lm, create private runtime subdirectory
pw (mode 0700), then run run_gate.py from the external lab root.

Requires the existing isolated Gatelab Wine prefix and yabridge HOME documented
in the suite continuation receipt. The script starts a private PipeWire server
with dummy driver, links only Gatelab and RE_signal audio ports, and terminates
only its own child process groups. No speaker or microphone routing.
The runner writes fixed filenames; archive any existing captures first.
Requested parameter 0 values are 0 and 1; runtime readback was not captured.
The results establish real periodic DSP output, not the exact dry/wet mapping.
