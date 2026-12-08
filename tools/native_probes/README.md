# Native 2026-12-08 differential probes

Original runtime capture scripts for the axis-v2, axis-v3 and suite-audio-v2
receipts. They operate only on the separate external audiomodern-re lab, using
the already installed legal trial/free or available product instances. Do not
put captured proprietary states or factory samples in Git.

Axis scripts: copy each probe to the corresponding fresh external
suite-audit-bridge-home/axis-v2 or axis-v3 directory as probe.py.
Run in the existing isolated Wine prefix and yabridge HOME, with
SDL_AUDIODRIVER=dummy, xvfb-run -a python3 -u probe.py "Playbeat 4" or Freezr_Trial.
Output directories must not exist; preserve historical receipts. See the
continuation report for lab paths. These scripts intentionally use the
lab-relative layout of the recorded experiment.

Audio: copy signal.c, host.py and run.py into a fresh suite-audio-v2 directory
in the external lab (archive prior captures instead of overwriting them).
Compile with gcc -O2 -Wall signal.c -o signal -ljack -lm.
Run python3 -u suite-audio-v2/run.py from the external lab root.
A private PipeWire server is started; only explicitly named test graph ports
are connected. No physical input/output. The host writes acknowledged
parameters and a native state chunk before each four-second capture.
Capture format: interleaved little-endian float32 generated input, left output,
right output; 48 kHz. Process groups are owned by the probe.
