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
