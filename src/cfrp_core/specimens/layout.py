"""Place a bed of specimens (docs/PLAN_SPECIMEN_LIBRARY.md, section 8): a
grid of slots centred on the bed, `gap` apart, inside the bed's margin,
numbered row by row from the front left. With several levels the level of
each slot is shuffled with the seed (step S3); with one level the order is
the slot order."""
from __future__ import annotations

import math
import random
from dataclasses import dataclass


class DoesNotFit(ValueError):
    """Too many specimens for the bed. Carries the counts, so a caller can
    say how many fit and lay out those (remake plan task 4.1)."""

    def __init__(self, message: str, count: int, cols: int, rows: int):
        super().__init__(message)
        self.count, self.cols, self.rows = count, cols, rows
        self.fits = cols * rows


@dataclass(frozen=True)
class Slot:
    index: int                    # 1-based, row by row from the front left
    centre: tuple[float, float]
    level: str


def grid(count, size_x, size_y, gap, bed_x, bed_y, margin):
    """Centres of `count` boxes of size_x x size_y in a grid centred on the
    bed, or ValueError naming how many fit."""
    usable_x, usable_y = bed_x - 2 * margin, bed_y - 2 * margin
    cols = max(0, int((usable_x + gap) // (size_x + gap)))
    rows = max(0, int((usable_y + gap) // (size_y + gap)))
    if count < 1:
        raise ValueError("A bed needs at least one specimen.")
    if cols * rows < count:
        raise DoesNotFit(
            f"{count} specimens of {size_x:g} x {size_y:g} mm with {gap:g} mm gaps do not fit on a "
            f"{bed_x:g} x {bed_y:g} mm bed with a {margin:g} mm margin: {cols * rows} fit "
            f"({cols} across x {rows} down).", count, cols, rows)
    rows = math.ceil(count / cols)
    span_x = cols * size_x + (cols - 1) * gap
    span_y = rows * size_y + (rows - 1) * gap
    x0 = (bed_x - span_x) / 2 + size_x / 2
    y0 = (bed_y - span_y) / 2 + size_y / 2
    return [(x0 + (k % cols) * (size_x + gap), y0 + (k // cols) * (size_y + gap)) for k in range(count)]


def layout(levels, count_per_level, size_x, size_y, gap, bed_x, bed_y, margin, randomise=True, seed=0):
    """Slots for `count_per_level` specimens of every level code in
    `levels`; size_x x size_y is a slot's padded size."""
    codes = [c for c in levels for _ in range(count_per_level)]
    centres = grid(len(codes), size_x, size_y, gap, bed_x, bed_y, margin)
    if randomise and len(set(levels)) > 1:
        random.Random(seed).shuffle(codes)
    return [Slot(i + 1, c, code) for i, (c, code) in enumerate(zip(centres, codes, strict=True))]


__all__ = ["DoesNotFit", "Slot", "grid", "layout"]
