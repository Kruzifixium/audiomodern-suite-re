"""Clean-room copy of Riffer's 0x8e7b30 pitch-candidate table.

The selector is the normalized scale class at generator-config offset +0x04,
passed by 0x8e7290. Arrays are statically decoded from the pristine Riffer 4.1.0
binary and are consumed as signed 32-bit entries by the note-value path.
Names for the ten selector values are intentionally not assigned.
"""

from __future__ import annotations

PITCH_CANDIDATES: tuple[tuple[int, ...], ...] = (
    (0, 2, 4, 5, 7, 9, 11),
    (0, 2, 3, 5, 7, 8, 10),
    (0, 2, 3, 5, 7, 8, 11),
    (0, 2, 3, 5, 7, 9, 11),
    (0, 2, 3, 5, 7, 9, 10),
    (0, 1, 3, 5, 7, 8, 10),
    (0, 2, 4, 5, 7, 9, 10),
    (0, 3, 5, 7, 10),
    (0, 3, 5, 6, 7, 10),
    tuple(range(12)),
)


def pitch_candidates(selector: int) -> tuple[int, ...]:
    """Return the native candidate array; out-of-range selectors use case 1."""
    if not 0 <= selector <= 9:
        selector = 1
    return PITCH_CANDIDATES[selector]

MODE_RANGE_FACTORS: tuple[float, ...] = (0.28, 0.52, 0.58, 0.62)
MODE_JUMP_LIMITS: tuple[int, ...] = (12, 14, 19, 24)


def generated_pitch(
    *,
    root: int,
    scale_class: int,
    low: int,
    high: int,
    mode: int,
    degree: int,
    octave: int,
    previous_pitch: int,
) -> int:
    """Reproduce the pitch field written by Riffer's 0x8e7290 event shaper.

    This is based on the pristine binary and exact event-matrix parity. The
    mode names remain neutral: only their observed range factors and jump
    limits are represented here. Exact event-record pitch parity passes the
    232-row matrix and 261-row gate capture.
    """
    if low > high:
        raise ValueError("low must not exceed high")

    candidates = pitch_candidates(scale_class)
    quotient, index = divmod(degree, len(candidates))
    pitch_class = (root + candidates[index]) % 12
    pitch = root + candidates[index] + 12 * (quotient + octave)

    if pitch < low or pitch > high:
        factor = MODE_RANGE_FACTORS[mode] if 0 <= mode < 4 else 0.5
        center = low + int((high - low) * factor)
        center = min(max(center, low), high)
        in_class = [note for note in range(low, high + 1) if note % 12 == pitch_class]
        if in_class:
            # Native scan is low-to-high and only replaces on a strictly
            # smaller distance, so exact ties keep the lower note.
            pitch = min(in_class, key=lambda note: abs(note - center))
        else:
            pitch = center

    jump_limit = MODE_JUMP_LIMITS[mode] if 0 <= mode < 4 else 24
    while abs(pitch - previous_pitch) > jump_limit:
        adjusted = pitch + 12 if pitch <= previous_pitch else pitch - 12
        if adjusted < low or adjusted > high:
            break
        pitch = adjusted
    return min(max(pitch, low), high)
