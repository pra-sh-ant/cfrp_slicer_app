"""One part outline, one source (remake plan section 4a, task 5.3a). No Qt.

The board's outline and holes are the part's outline: a Custom Outline part
with the board's holes and their fibre marks. A flat part made in Prepare
(plate, triangle, hexagon, disc, custom outline) is the board's edge. The
window applies these in whichever direction the user edited; the circuit
(pads, wires, zones) is never touched here.
"""
from __future__ import annotations

import math
import re

from shapely.geometry import Polygon

from cfrp_core.config import GeometryConfig
from cfrp_core.diw import BoardDesign, Hole
from cfrp_core.diw.design import hole_marks, hole_outlines
from cfrp_core.geometry.outlines import base_polygon

FLAT_SHAPES = frozenset({"Square/Rectangle", "Triangle", "Hexagon", "Circle", "Custom Outline"})
_ROUND = 6                                 # decimals compared (mm): 1 nm, below any edit


def _pts(points) -> tuple[tuple[float, float], ...]:
    return tuple((round(float(x), _ROUND), round(float(y), _ROUND)) for x, y in points)


def _numbers(text) -> tuple[int, ...]:
    if isinstance(text, (list, tuple)):
        return tuple(int(k) for k in text)
    return tuple(int(k) for k in re.findall(r"\d+", str(text or "")))


def same_outline(a: BoardDesign, b: BoardDesign) -> bool:
    """Same edge and holes (and hole marks): what the part takes from a board."""
    return _pts(a.outline) == _pts(b.outline) and a.holes == b.holes


def part_for_board(design: BoardDesign) -> dict:
    """The part settings a board gives: its outline and holes as a Custom
    Outline, its holes' marks as Bolt Holes / Drill After Curing / per-hole rings."""
    marks = hole_marks(design)
    return {"shape": "Custom Outline",
            "custom_outline": [tuple(map(float, p)) for p in design.outline],
            "custom_holes": [[tuple(map(float, p)) for p in h] for h in hole_outlines(design)],
            "bolt_holes": ", ".join(map(str, marks["bolt_holes"])),
            "drill_holes": ", ".join(map(str, marks["drill_holes"])),
            "hole_ring_counts": list(marks["hole_ring_counts"])}


def _part_outline(params: dict) -> tuple[tuple[float, float], ...] | None:
    shape = params.get("shape")
    if shape == "Custom Outline":
        pts = params.get("custom_outline") or []
        return tuple((float(x), float(y)) for x, y in pts) if len(pts) >= 3 else None
    geo = GeometryConfig(shape=shape, width_mm=float(params.get("width", 135.0)),
                         height_mm=float(params.get("height", 25.0)), start_x_mm=0.0, start_y_mm=0.0)
    poly = base_polygon(geo, 0.0, 0.0)
    if poly.is_empty or poly.geom_type != "Polygon":
        return None
    return tuple(poly.exterior.coords)[:-1]


def _holes(params: dict, design: BoardDesign) -> tuple[Hole, ...]:
    """The part's holes as board holes: the board's own where the drawn
    hole is unchanged, else a hole of the same area at the drawn centre;
    marks from the part's settings."""
    if params.get("shape") != "Custom Outline":
        return ()
    drawn = [list(h) for h in params.get("custom_holes") or [] if len(h) >= 3]
    mine = hole_outlines(design)
    bolt, drill = set(_numbers(params.get("bolt_holes"))), set(_numbers(params.get("drill_holes")))
    rings = _numbers(params.get("hole_ring_counts"))
    out = []
    for k, pts in enumerate(drawn, start=1):
        i = k - 1
        if i < len(mine) and _pts(mine[i]) == _pts(pts):
            hole = design.holes[i]
        else:
            poly = Polygon(pts).buffer(0)
            c = poly.centroid
            hole = Hole(x=round(c.x, 4), y=round(c.y, 4), d_mm=round(2.0 * math.sqrt(poly.area / math.pi), 4))
        fibre = "bolt" if k in bolt else "drill" if k in drill else "steer"
        ring = rings[i] if i < len(rings) else 0
        out.append(hole.model_copy(update={"fibre": fibre, "rings": ring}))
    return tuple(out)


def board_for_part(params: dict, design: BoardDesign) -> BoardDesign | None:
    """`design` with the part's edge and holes; `design` itself when they are
    already the same; None when the part is not flat (the board keeps its own)."""
    if params.get("shape") not in FLAT_SHAPES:
        return None
    outline = _part_outline(params)
    if outline is None:
        return None
    holes = _holes(params, design)
    if _pts(outline) == _pts(design.outline) and holes == design.holes:
        return design
    return design.model_copy(update={"outline": outline, "holes": holes})


__all__ = ["FLAT_SHAPES", "board_for_part", "part_for_board", "same_outline"]
