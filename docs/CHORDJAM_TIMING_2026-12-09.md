# Chordjam: MIDI boundaries, delay and arpeggiation

Observed with the unmodified Chordjam 1.5.0 VST2 trial in a Wine host.
The state mutator edits only named musical controls. No entitlement state is
modified. Raw chunks, binaries and logs remain in the external laboratory.

## New evidence

- host-v6-20261209: 512 input-note trials over the full MIDI range, four
  configurations. All output pitches match octave folding after composition.
  Duplicate-pitch collision/release ordering is not modeled by the scheduler.
- host-v7-20261209: 33 cases, 44.1/48 kHz, multiple BPMs, milliseconds and
  sync delays, all 12 arp divisions and all six modes. Mode 0 pitch randomness
  is not reconstructed; its timing and release lifecycle are tested.
- host-v8-20261209: 17 cases, inverted unsorted voicing, unequal velocities,
  five swing values, early release and simultaneous onset ties. Exact MIDI
  event lists match for these deterministic cases.

## Independent formulas

Milliseconds delay is floor(sample_rate * control / 254). Sync delay is
floor(samples_per_beat * division). Arpeggiator onset is ceil(step * period),
with odd steps displaced by period * swing / 254 (tested swing 0/25/50/75/100
at division 7). The arp traverses voice order, not sorted pitch order.
Scheduled voices that have not sounded when the key is released are canceled.
Release events retain the original voice order in the tested chords.
The beat factors for indices 0..11 are 4, 2, 4/3, 1, 2/3, 1/2, 1/3, 1/4,
1/6, 1/8, 1/12, 1/16; sync-only index 12 means no delay.

## Scope

Executable independent single-held-input scheduler, not a finished plugin.
Random selection, simultaneous inputs, duplicate pitches, tempo changes while
playing, pads, full state/UI parity and remaining product behavior are open.

Replay: python3 tools/verify_suite.py --lab-root ../audiomodern-re --strict
Native host source and v8 capture runner: products/chordjam/tools/.
