"""Clean-room structural model of the verified Chordjam 1.5.0 VST2 state.

This intentionally models only fields whose runtime behavior is already
verified. It does not decode proprietary binary code or factory content.
"""

from dataclasses import dataclass, field


@dataclass(frozen=True)
class ChordjamState:
    version: str = "1.5.0"
    sync_to_host: bool = True
    bpm: float = 90.0
    absolute_velocity: bool = True
    velocity_range_min: int = 20
    velocity_range_max: int = 100
    velocities: tuple[int, ...] = (100, 100, 100, 100, 100)
    root: int = 0
    scale: int = 2
    chord: int = 4
    invert_chord: bool = False
    chord_inversion: int = 4
    roots_triggered: str = "111111111111"
    scale_trigger: bool = False
    chord_trigger: bool = False
    chord_inversion_trigger: bool = False
    extra: dict[str, object] = field(default_factory=dict)

    def validate(self) -> None:
        if self.version != "1.5.0":
            raise ValueError("unsupported verified state version")
        if not 0 <= self.root <= 11:
            raise ValueError("root must be in 0..11")
        if not 0 <= self.scale <= 41:
            raise ValueError("verified scale domain is 0..41")
        if self.chord not in VERIFIED_CHORD_VOICINGS:
            raise ValueError("verified chord domain is 0..51; other native values remain unclassified")
        if not 0 <= self.chord_inversion <= 8:
            raise ValueError("verified inversion domain is 0..8")
        if len(self.velocities) != 5:
            raise ValueError("verified state contains five voice velocity slots")
        if any(not 0 <= v <= 127 for v in self.velocities):
            raise ValueError("MIDI velocity out of range")
        if not 0 <= self.velocity_range_min <= self.velocity_range_max <= 127:
            raise ValueError("invalid velocity range")
        if len(self.roots_triggered) != 12 or set(self.roots_triggered) - {"0", "1"}:
            raise ValueError("roots_triggered must be a 12-bit mask")


def normalize_input_velocity(input_velocity: int, state_velocity: int) -> int:
    """Verified absoluteVelocity=0 scaling: floor(v_in * state_v / 127)."""
    if not 0 <= input_velocity <= 127:
        raise ValueError("input velocity out of range")
    if not 0 <= state_velocity <= 127:
        raise ValueError("state velocity out of range")
    return (input_velocity * state_velocity) // 127


VERIFIED_CHORD_VOICINGS: dict[int, tuple[int, ...]] = {
    0: (60, 64, 67),
    1: (60, 64, 67, 69),
    2: (60, 64, 67, 71),
    3: (60, 64, 67, 71, 74),
    4: (60, 63, 67),
    5: (60, 63, 67, 71),
    6: (60, 63, 67, 69),
    7: (60, 63, 67, 70),
    8: (60, 63, 67, 70, 74),
    9: (60, 63, 68, 70),
    10: (60, 63, 67, 70, 73),
    11: (60, 63, 67, 71, 74),
    12: (60, 64, 68),
    13: (60, 64, 68, 70, 74),
    14: (60, 64, 68, 71),
    15: (60, 64, 68, 70),
    16: (60, 64, 68, 71, 74),
    17: (60, 63, 66),
    18: (60, 63, 66, 69),
    19: (60, 63, 66, 69, 74),
    20: (60, 63, 66, 69, 73),
    21: (60, 63, 66, 70),
    22: (60, 63, 66, 70, 74),
    23: (60, 63, 66, 70, 73),
    24: (60, 64, 66, 70),
    25: (60, 64, 67, 70),
    26: (60, 64, 67, 70, 74),
    27: (60, 64, 67, 70, 73),
    28: (60, 64, 67, 70, 75),
    29: (60, 64, 68, 70, 73),
    30: (60, 64, 67, 74),
    31: (60, 64, 67, 77),
    32: (60, 64, 67, 69, 74),
    33: (60, 64, 67, 70, 77),
    34: (60, 64, 67, 69, 70),
    35: (60, 63, 67, 74),
    36: (60, 63, 67, 77),
    37: (60, 63, 67, 69, 74),
    38: (60, 63, 67, 70, 77),
    39: (60, 63, 67, 69, 70),
    40: (60, 64, 67, 71, 77),
    41: (60, 63, 67, 71, 77),
    42: (60, 64, 67, 69, 71),
    43: (60, 65, 67, 71),
    44: (60, 63, 67, 69),
    45: (60, 62, 67),
    46: (60, 65, 67),
    47: (60, 65, 67, 69),
    48: (60, 65, 67, 70),
    49: (60, 65, 67, 70, 73),
    50: (60, 65, 67, 70, 74),
    51: (60, 65, 67, 71, 74),
}


def verified_chord_voicing(chord: int) -> tuple[int, ...]:
    """Return the runtime-verified default voicing for chord enum 0..51.

    The tuple is intentionally literal: it captures the observed VST2 output
    rather than guessing a generic chord-interval algorithm.
    """
    try:
        return VERIFIED_CHORD_VOICINGS[chord]
    except KeyError as exc:
        raise ValueError("verified chord voicing domain is 0..51") from exc


# Observed pitch-class corrections, measured with chromatic input and root C.
SCALE_CORRECTIONS = (
    (0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0),
    (0, -1, 0, -1, 0, 0, -1, 0, -1, 0, -1, 0),
    (0, -1, 0, 0, -1, 0, -1, 0, 0, -1, 0, -1),
    (0, -1, 0, 0, -1, 0, -1, 0, -1, -1, 1, 0),
    (0, -1, 0, 0, -1, 0, -1, 0, -1, 0, 1, 0),
    (1, 0, -1, 0, -1, 1, 0, -1, 0, -1, 0, -1),
    (0, -1, 0, -1, -2, 0, -1, 0, -1, -2, 0, -1),
    (0, -1, -2, 0, -1, 0, -1, 0, -1, -2, 0, -1),
    (0, -1, 0, -1, 0, -1, -2, 0, -1, 0, -1, -2),
    (0, -1, -2, 0, -1, 0, 0, 0, -1, -2, 0, -1),
    (0, -1, 0, 0, -1, 0, -1, 0, -1, 0, 0, -1),
    (0, -1, 0, -1, 0, 0, -1, 0, -1, 0, 0, -1),
    (0, 0, -1, 0, -1, 0, -1, 0, 0, -1, 0, -1),
    (0, -1, 0, -1, 0, -1, 0, 0, -1, 0, -1, 0),
    (0, 0, -1, 0, -1, 0, 0, -1, 0, -1, 0, -1),
    (0, 0, -1, 0, 0, -1, 0, 0, -1, 0, 0, -1),
    (0, -1, 0, 0, -1, 0, 0, -1, 0, 0, -1, 0),
    (0, -1, -2, 0, 0, -1, 0, -1, 0, -1, -2, 0),
    (0, -1, 0, 0, -1, -2, 0, 0, -1, 0, 0, -1),
    (0, 0, -1, -2, 0, 0, -1, 0, 0, -1, 0, -1),
    (0, -1, 0, -1, 0, 0, -1, 0, -1, 0, -1, -2),
    (0, 0, -1, -2, 0, 0, -1, 0, 0, -1, -2, -1),
    (0, 0, -1, 0, 0, 0, 0, -1, 0, -1, 0, -1),
    (0, 0, -1, -2, 0, -1, 0, -1, 0, -1, 0, 0),
    (0, -1, 0, 0, -1, 0, 0, 0, 0, -1, -2, 0),
    (0, -1, 0, 0, -1, 0, 0, -1, 0, 0, -1, 0),
    (0, -1, 0, -1, 0, 0, 0, -1, 0, -1, 0, -1),
    (0, 0, -1, 0, -1, -2, 1, 1, 0, -1, -2, -3),
    (0, 0, -1, -2, 0, 0, -1, 0, 0, -1, -2, 0),
    (0, -1, -2, -3, 0, -1, 0, 0, -1, -2, -3, 0),
    (0, -1, 0, -1, -2, 0, -1, 0, -1, -2, 0, -1),
    (0, -1, 0, -1, 0, 0, -1, 0, 0, -1, 0, -1),
    (0, -1, 0, 0, -1, -2, -3, 0, 0, -1, -2, -3),
    (0, -1, 0, 0, -1, -2, 0, 0, 0, -1, -2, 0),
    (0, 0, -1, -2, 0, 0, -1, 0, 0, -1, -2, 0),
    (0, 0, -1, -2, -3, 0, -1, 0, 0, -1, -2, -3),
    (0, -1, 0, -1, -2, 0, -1, 0, 0, -1, -2, -3),
    (0, 0, -1, -2, 0, 0, 0, -1, 0, -1, -2, 0),
    (0, -1, 0, -1, 0, -1, 0, -1, -2, 0, 0, -1),
    (0, 0, -1, -2, 0, 0, -1, -2, 0, 0, -1, -2),
    (0, 0, -1, 0, 0, -1, 0, -1, 0, -1, 0, -1),
    (0, -1, 0, -1, 0, -1, 0, -1, 0, -1, 0, -1),
)


def compose_voicing(note: int, chord: int=0, scale: int=0, root: int=0,
                    invert: bool=False, inversion: int=4) -> tuple[int, ...]:
    """Compose the observed ordered voicing; native matrix covers notes 60..71.

    Out-of-range MIDI outputs are rejected, not silently clipped: native
    behavior at the MIDI boundary has not yet been established.
    """
    if not all(isinstance(v,int) for v in (note,chord,scale,root,inversion)):
        raise ValueError('integer musical control required')
    if not 0 <= note <= 127 or not 0 <= root <= 11 or not 0 <= scale < len(SCALE_CORRECTIONS) or not 0 <= inversion <= 8:
        raise ValueError('musical control outside verified domain')
    correction = SCALE_CORRECTIONS[scale]
    raw = [note+n-60 for n in verified_chord_voicing(chord)]
    pitches = [n+correction[n%12]+root for n in raw]
    if invert:
        shift = inversion-4
        for i in range(abs(shift)):
            index = i%len(pitches) if shift>0 else len(pitches)-1-i%len(pitches)
            pitches[index] += 12 if shift>0 else -12
    if any(not 0 <= n <= 127 for n in pitches):
        raise ValueError('native boundary handling unverified')
    return tuple(pitches)
