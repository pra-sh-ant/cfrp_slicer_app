"""Write an STL of a bed of identical rectangular test bars, as separate
boxes, for slicing in one stroke with STL Import and Print All Islands
(the fast path in docs/PLAN_SPECIMEN_LIBRARY.md, section 13).

    python tools/make_specimen_bed_stl.py --track-gap 1.2 [--min-radius 3]
        [--count 14] [--length 65] [--width 13] [--thickness 1.6]
        [--gap 5] [--bed 180 180] [--margin 10] [--pad P] [--out bars.stl]

Bars lie with their length along X, in a grid centred on the bed. The
script refuses, and says how many would fit, if the count does not fit
inside the bed minus the margin. Slice the STL with: STL Import, Print All
Islands = all, Oriented Serpentine, the layup you want (0 runs along the
bar), and the same track gap and min bend radius given here, Strict Bend
Radius off.

Pad: Oriented Serpentine keeps its line ends max(r_min, gap) inside the
outline, and separate islands get no edge rings, so a bar drawn at its
nominal size comes out that much smaller on every side (no fibre, no
material). Each box is therefore drawn `pad` larger per side, by default
max(r_min, gap) - gap/2, so the laid fibre lands on the nominal outline
to within +-gap/2 (across the lines the tow edge sits a gap/2 further in,
along them the U-turns reach a gap/2 further out). `--gap` is the space
between the padded boxes.
"""
from __future__ import annotations

import argparse
import math
import sys
from pathlib import Path

import trimesh

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from cfrp_core.specimens import serpentine_pad  # noqa: E402


def grid(count, length, width, gap, bed_x, bed_y, margin):
    """Centres of `count` bars in a grid centred on the bed, or raise
    ValueError naming how many fit."""
    usable_x, usable_y = bed_x - 2 * margin, bed_y - 2 * margin
    cols = max(0, int((usable_x + gap) // (length + gap)))
    rows = max(0, int((usable_y + gap) // (width + gap)))
    if cols * rows < count:
        raise ValueError(
            f"{count} bars of {length:g} x {width:g} mm with {gap:g} mm gaps do not fit on a "
            f"{bed_x:g} x {bed_y:g} mm bed with a {margin:g} mm margin: {cols * rows} fit "
            f"({cols} across x {rows} down).")
    rows = math.ceil(count / cols)
    span_x = cols * length + (cols - 1) * gap
    span_y = rows * width + (rows - 1) * gap
    x0 = (bed_x - span_x) / 2 + length / 2
    y0 = (bed_y - span_y) / 2 + width / 2
    return [(x0 + (k % cols) * (length + gap), y0 + (k // cols) * (width + gap)) for k in range(count)]


def default_pad(track_gap, min_radius):
    """Per-side growth that puts the serpentine's fibre on the nominal
    outline: the library's `serpentine_pad` (see the module docstring)."""
    return serpentine_pad(track_gap, min_radius)


def bar_bed(count, length, width, thickness, gap, bed_x, bed_y, margin, pad=0.0):
    """One mesh of `count` separate boxes standing on Z = 0, each `pad`
    larger per side than length x width."""
    length, width = length + 2 * pad, width + 2 * pad
    boxes = []
    for cx, cy in grid(count, length, width, gap, bed_x, bed_y, margin):
        box = trimesh.creation.box(extents=(length, width, thickness))
        box.apply_translation((cx, cy, thickness / 2))
        boxes.append(box)
    return trimesh.util.concatenate(boxes)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--track-gap", type=float, required=True, help="the job's Track Gap (mm)")
    ap.add_argument("--min-radius", type=float, default=3.0, help="the job's Min Bend Radius (mm)")
    ap.add_argument("--pad", type=float, default=None, help="per-side growth (mm); default max(r_min, gap) - gap/2")
    ap.add_argument("--count", type=int, default=14)
    ap.add_argument("--length", type=float, default=65.0)
    ap.add_argument("--width", type=float, default=13.0)
    ap.add_argument("--thickness", type=float, default=1.6)
    ap.add_argument("--gap", type=float, default=5.0)
    ap.add_argument("--bed", type=float, nargs=2, default=(180.0, 180.0), metavar=("X", "Y"))
    ap.add_argument("--margin", type=float, default=10.0)
    ap.add_argument("--out", type=Path, default=None)
    a = ap.parse_args(argv)
    pad = default_pad(a.track_gap, a.min_radius) if a.pad is None else a.pad
    try:
        mesh = bar_bed(a.count, a.length, a.width, a.thickness, a.gap, a.bed[0], a.bed[1], a.margin, pad)
    except ValueError as exc:
        print(exc, file=sys.stderr)
        return 2
    out = a.out or Path(f"bars_{a.count}x{a.length:g}x{a.width:g}x{a.thickness:g}_g{a.track_gap:g}.stl")
    mesh.export(out)
    print(f"wrote {out} (boxes {a.length + 2 * pad:g} x {a.width + 2 * pad:g} mm: pad {pad:g} mm per side)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
