# Loopmix factory PCM and Gatelab stereo

Loopmix: 26 factory presets reference exactly 122 installed WAVs. The Wine
Documents symlink points outside the isolated prefix, explaining the earlier
false missing-sample finding. All 122 references resolve: 87 stereo 24-bit
PCM at 44.1 kHz and 35 at 48 kHz. A full decode of every frame completed
successfully (88.5 seconds, original focused four-test suite). The strict
replay checks byte identity, all frame lengths, and bounded decoded windows.
The new independent streaming reader handles signed 16/24/32-bit PCM,
validates headers, rejects unsafe references and preserves six ordered slots.
No proprietary sample content is committed.

The ordinary standalone trial was also launched in a private Xvfb display
and clicked at its actual Start button. The welcome panel stayed unchanged.
User-loop import and expansion-pack import are explicitly unavailable in
the trial. This is not a sample-engine parity claim. Native sample playback
and slicer, stretch and cue behavior remain unverified.

Gatelab: six fresh native captures of 192,000 frames each at 48 kHz and
120 BPM. Three constant left/right gain pairs (.25,.75) with wet 0/.5/1,
two dynamic stereo patterns and one dynamic mono pattern. Readback confirms
all musical controls; no licensing fields changed. Independently aligned
capture phase, 6000 frames per step. Same smoothing coefficient at the
previously untested .33 control; both channels match RMS <1e-8 and peak <3e-8.
Mono mode uses left targets for both channels in the tested setup.
Independent model StereoGate reuses GateEnvelope. Different input samples
are covered by synthetic unit tests, not independent native measurements.
Further transport, density, envelope, shuffle and sample-rate behavior open.

External evidence: suite-gatelab-stereo-20261209 and
loopmix-standalone-20261209. Capture sources are in tools/native_probes.
Replay: python3 tools/verify_suite.py --lab-root ../audiomodern-re --strict.
