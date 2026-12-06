"""Verified Bass Hooks pattern/RNG layer extracted from Riffer 4.1.0."""

from __future__ import annotations

from dataclasses import dataclass
import math
from typing import Dict, Tuple

MASK = (1 << 64) - 1
GAMMA = 0x9E3779B97F4A7C15
DELTA = 0x3C6EF372FE94F82A
MUL1 = 0xBF58476D1CE4E5B9
MUL2 = 0x94D049BB133111EB

# Exact profile-ID banks copied from the live 0x202e960/0x202e980/0x202e9a0 vectors.
DENSITY_LOW = (1, 5, 10, 9, 13)
DENSITY_MID = (2, 3, 7, 8, 11, 12)
DENSITY_HIGH = (3, 4, 6, 7, 11)

PATTERN_BANK: Dict[int, Tuple[Tuple[str, str], ...]] = {
    1: (
        ('--O---x---O---x-', '--O---x-x-O-x-x-'),
        ('--x---O-x-x---O-', '--O-x-x---O---x-'),
        ('x-O---x---O-x-x-', '--O---x-x-O---xx'),
        ('--O-x-x---x---O-', 'x-O---xx--O-x-x-'),
    ),
    2: (
        ('X--x--x-X---x-x-', 'X-x---x-X--x--xx'),
        ('X---x-x--x--Xx--', 'X-x--x---Xx-x---'),
        ('X-x--x---xx-X---', 'X--xx---X-x--x-x'),
        ('X--x-x--X---xx--', 'X-x---xxX--x-x--'),
    ),
    3: (
        ('X-x-xx-xX-x-x-xx', 'X-xx-x-xX-xx-x-x'),
        ('X-x-x-xxx-X-x-xx', 'Xxx-x-xxX-x-xxx-'),
        ('X-xx-x-xx-Xx-x-x', 'X-x-xxx-X-x-xx-x'),
        ('Xx-x-xx-Xx-x-x-x', 'X-x-xx-xXxx-x-xx'),
    ),
    4: (
        ('Xx-xx-x-Xxx-x-xx', 'X-xxx-xxX-x-xx-x'),
        ('Xxx-xx-xX-xx-xxx', 'Xx-x-xxxX-xx-x-x'),
        ('Xx-xxx-xXxx--x-x', 'Xxxx-x-xx-xx-Xxx'),
        ('X-xx-xXx-x-xxx-x', 'Xxx-x-xxXx-x-xx-'),
    ),
    5: (
        ('--O---x---O---x-', '--O---x-x-O---x-'),
        ('--x---O---x-x-O-', '--O-x-x---O---x-'),
        ('--O---x-x-x---O-', '--O-x-x-x-O-x-x-'),
        ('--x-x-O---x---O-', '--O---xx--O-x-x-'),
    ),
    6: (
        ('-xxx-xxx-xxx-xxx', '-xxx-xxx-xx--xxx'),
        ('-xxx-xx--xxx-xxx', '-xx--xxx-xxx-xxx'),
        ('-xXx-xxx-xXx-xxx', '-xxx-xXx-xxx-xXx'),
        ('-xxx-xxx-x-x-xxx', '-xxx-x-x-xxx-xxx'),
    ),
    7: (
        ('X--x-x---x-Xx---', 'X-x---xx--X--x-x'),
        ('X---xx-x--X-x---', 'X-xx---x-X---xx-'),
        ('X-x--x---Xx---x-', 'X--x---xx-X-x-x-'),
        ('X--xx---x-X--x--', 'Xx---x-x--Xx---x'),
    ),
    8: (
        ('X-x-x-x-X-x-x-x-', 'X-x-xx-xX-x-x-xx'),
        ('X-xxxx-xX-xxxx-x', 'Xx-x-xx-Xx-x-xx-'),
        ('X-x-xx-xXx-x-xx-', 'Xxx-x-x-X-x-xxx-'),
        ('Xx-x-x-xx-Xx-x-x', 'X-x-xxx-Xx-x-xx-'),
    ),
    9: (
        ('X--x-x-xX-x--x-x', 'X-x--xx-X-x--xx-'),
        ('X---x-xxx---X-xx', 'Xx--x-x-Xx--x-x-'),
        ('X-x-x--xX--x-x-x', 'X--xx-x-X-x-x--x'),
        ('Xx---xx-X-x---xx', 'X-x--x-xXx--x-x-'),
    ),
    10: (
        ('O---x--xO---x--x', 'O--x----O--x--x-'),
        ('O---x-x---O---xx', 'O-x---x-O---x---'),
        ('O--x---xO-x---x-', 'O---xx--O--x-x--'),
        ('O-x----xO---x-x-', 'O---x--xO-x---xx'),
    ),
    11: (
        ('X--x-x--X-x--x-x', 'X-x--x-xX--x-x--'),
        ('X--x--x-X--x--x-', 'X-x---x-X-x---x-'),
        ('X-x--x---Xx--x-x', 'X--x-x-xX---x--x'),
        ('X---x-x-X--x-x--', 'X-x-x---Xx---x-x'),
    ),
    12: (
        ('O------x----O---', 'O---x------O--x-'),
        ('O-----x-O-----x-', 'O--x------O---x-'),
        ('O-------x--O----', 'O-x-----O----x--'),
        ('O---x---O------x', 'O------xO---x---'),
    ),
    13: (
        ('O-------O---x---', 'O----x------O--x'),
        ('O------xO-------', 'O---x---------O-'),
        ('O---x---O-----x-', 'O-x-----O---x---'),
        ('O-----x---O-----', 'O--x----O------x'),
    ),
}


# 67 live vectors initialized for the outer table at 0x202eec0; outer index 0 is unused.
SCALE_SETS = {
    1: (0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11),
    2: (0, 3, 5, 6, 7, 10),
    3: (0, 2, 4, 5, 7, 9, 11),
    4: (0, 2, 3, 5, 7, 8, 10),
    5: (0, 2, 3, 5, 7, 9, 10),
    6: (0, 2, 4, 5, 7, 9, 10),
    7: (0, 1, 3, 5, 7, 8, 10),
    8: (0, 2, 4, 6, 7, 9, 11),
    9: (0, 1, 3, 5, 6, 8, 10),
    10: (0, 2, 3, 5, 7, 8, 11),
    11: (0, 2, 3, 5, 7, 9, 11),
    12: (0, 2, 5, 7, 10),
    13: (0, 3, 5, 7, 10),
    14: (0, 2, 4, 7, 9),
    15: (0, 1, 3, 4, 6, 7, 10),
    16: (0, 2, 3, 5, 6, 8, 9, 11),
    17: (0, 3, 4, 6, 8, 11),
    18: (0, 2, 3, 6, 7, 9, 10),
    19: (0, 1, 4, 5, 7, 8, 10),
    20: (0, 2, 4, 5, 7, 9),
    21: (0, 1, 4, 5, 7, 8, 10),
    22: (0, 1, 3, 4, 5, 6, 8, 10),
    23: (0, 1, 4, 6, 8, 10, 11),
    24: (0, 2, 3, 5, 6, 7, 8, 11),
    25: (0, 2, 3, 5, 6, 8, 9, 11),
    26: (0, 2, 4, 5, 6, 8, 10),
    27: (0, 1, 3, 7, 8),
    28: (0, 1, 4, 5, 7, 8, 11),
    29: (0, 4, 6, 7, 11),
    30: (0, 2, 5, 7, 10),
    31: (0, 2, 4, 5, 7, 8, 10),
    32: (0, 2, 3, 7, 8),
    33: (0, 2, 3, 6, 7, 8, 11),
    34: (0, 1, 4, 5, 7, 8, 11),
    35: (0, 1, 5, 7, 8),
    36: (0, 2, 5, 7, 8),
    37: (0, 1, 4, 5, 6, 8, 11),
    38: (0, 2, 4, 6, 9, 10),
    39: (0, 1, 4, 5, 8, 9),
    40: (0, 1, 3, 4, 6, 8, 10),
    41: (0, 2, 4, 6, 8, 10),
    42: (0, 4, 7),
    43: (0, 3, 7),
    44: (0, 4, 7, 11),
    45: (0, 3, 7, 10),
    46: (0, 4, 7, 10),
    47: (0, 3, 7, 11),
    48: (0, 3, 6, 9),
    49: (0, 3, 6, 10),
    50: (0, 4, 7, 8),
    51: (0, 3, 7, 8),
    52: (0, 2, 4, 7, 11),
    53: (0, 2, 3, 7, 10),
    54: (0, 2, 4, 7),
    55: (0, 2, 3, 7),
    56: (0, 4, 8, 11),
    57: (0, 3, 8, 10),
    58: (0, 1, 4, 5, 7, 8),
    59: (0, 2, 4, 6, 8, 10),
    60: (0, 1, 4, 6, 7, 10),
    61: (0, 1, 2, 6, 7, 8),
    62: (0, 1, 3, 4, 7, 8, 9),
    63: (0, 2, 4, 6, 9),
    64: (0, 1, 3, 5, 8),
    65: (0, 3, 5, 8, 11),
    66: (0, 2, 3, 5, 8, 10),
    67: (0, 3, 5, 7, 8, 9, 10),
}


def normalize_scale_index(index: int) -> int:
    i = int(index)
    return i if 1 <= i < 68 else 1


def pitch_pool(low: int, high: int, scale_index: int) -> list[int]:
    """Reproduce the scale-filter pass over the inclusive MIDI range."""
    lo = int(low); hi = int(high)
    if lo > hi: lo, hi = hi, lo
    lo = max(0, min(lo, 127))
    hi = max(0, min(hi, 127))
    pcs = set(SCALE_SETS[normalize_scale_index(scale_index)])
    out = [note for note in range(lo, hi + 1) if ((note - hi) % 12) in pcs]
    return out or [hi]


def choose_base_note(pool: list[int], low: int, high: int) -> int:
    """Pick the degree-0 candidate nearest to the 30%-range target; first wins ties."""
    if not pool:
        raise ValueError("Bass Hooks pitch pool must not be empty")
    roots = [n for n in pool if (n - int(high)) % 12 == 0]
    candidates = roots or pool
    target = float(low) + (float(high) - float(low)) * 0.3
    return min(candidates, key=lambda n: (abs(float(n) - target), candidates.index(n)))


@dataclass(frozen=True)
class PatternEvent:
    """Normalized 16-byte parser record; raw pointer-low32 is intentionally left unresolved."""
    onset: float
    source_index: int
    strong: bool
    accent: bool


def splitmix64(state: int) -> int:
    state &= MASK
    z = ((state ^ (state >> 30)) * MUL1) & MASK
    z = ((z ^ (z >> 27)) * MUL2) & MASK
    return (z ^ (z >> 31)) & MASK

def density_profile(density: float, seed: int) -> int:
    """Select the profile ID using style+0x20 and splitmix64(seed+DELTA)."""
    if not math.isfinite(density): density = 0.0
    d = min(max(density, 0.0), 1.0)
    if d < 0.35:
        candidates = DENSITY_LOW
    elif d <= 0.72:
        candidates = DENSITY_MID
    else:
        candidates = DENSITY_HIGH
    if len(candidates) < 2:
        return candidates[0]
    return candidates[splitmix64((seed + DELTA) & MASK) % len(candidates)]

def select_pattern(seed: int, density: float, request_selector: int) -> tuple[int, int]:
    """Return (profile ID, one of its four pattern-record indices)."""
    pid = density_profile(density, seed)
    records = PATTERN_BANK[pid]
    if request_selector < 0:
        # 0x984150 currently arrives here with -1; the state is seed+DELTA after
        # density selection, then one +GAMMA step is applied before the draw.
        state = (seed + DELTA + GAMMA) & MASK
        idx = splitmix64(state) % len(records)
    else:
        idx = request_selector % len(records)
    return pid, idx

def snap_grid(value: float) -> float:
    """Reproduce the entry normalization to one of {1, .5, .25, .125}."""
    if not math.isfinite(value): return 0.125
    d05 = abs(value - 0.5)
    d10 = abs(value - 1.0)
    best = d10 if d10 <= d05 else d05
    d025 = abs(value - 0.25)
    candidate = best if best <= d025 else d025
    d0125 = abs(value - 0.125)
    if d0125 < candidate: return 0.125
    if d025 < best: return 0.25
    return 1.0 if d10 <= d05 else 0.5

def _round_nonnegative(value: float) -> int:
    # C/C++ round() rounds halfway away from zero; onset is nonnegative here.
    return math.floor(value + 0.5)

def parse_pattern(pattern: str, grid: float) -> tuple[PatternEvent, ...]:
    """Model 0x98e620: parse O/X/o/x, quantize, clamp, merge duplicates, stable-sort."""
    grid = snap_grid(grid)
    events: list[PatternEvent] = []
    for i, char in enumerate(pattern[:16]):
        if char not in "OXYox":
            continue
        onset = _round_nonnegative((i * 0.25) / grid) * grid
        onset = max(0.0, min(onset, 4.0 - grid))
        strong = char in "XO"
        accent = char in "oO"
        existing = next((e for e in events if abs(e.onset - onset) < 1e-9), None)
        if existing is not None:
            merged = PatternEvent(existing.onset, existing.source_index, existing.strong or strong, existing.accent or accent)
            events[events.index(existing)] = merged
        else:
            events.append(PatternEvent(onset, i, strong, accent))
    events.sort(key=lambda e: e.onset)
    return tuple(events)

def selected_pattern(seed: int, density: float, request_selector: int = -1) -> tuple[str, str]:
    pid, idx = select_pattern(seed, density, request_selector)
    return PATTERN_BANK[pid][idx]
