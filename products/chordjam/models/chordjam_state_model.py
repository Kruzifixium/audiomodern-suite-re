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
