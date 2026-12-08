# Original 4.1.0 VST3 transport probe

Run only with the legitimate, pristine installer payload in a separate
external lab directory. Copy these three source files to a **fresh**
runtime-20261208-pristine/midi-probe directory (no existing request/start/
ack/done markers), alongside the external payload and isolated-home.
Build the capture utility with
`cc -O2 midi.c -o midi $(pkg-config --cflags --libs jack)`.
Use the installed Carla Python bindings, PipeWire/JACK and Xvfb.
Run `python3 run.py` from that fresh directory. It starts its own private
PipeWire server and connects only the generated MIDI ports; no physical
audio or MIDI device is used. It stops only the child processes it creates.
The recorded reference receipts are not overwritten by the regression suite.
