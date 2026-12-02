"""One stroke over several separate pieces ("islands") of a layer: each is
filled from a port on its perimeter (so the connector to the next never
crosses track already laid) and the pieces are joined by straight
connectors -- fibre bridges, flagged `is_bridge`. Used by STL slices with
several islands and by flat parts that holes split into pieces."""

from __future__ import annotations

import math

import numpy as np
import shapely
from shapely.geometry import LineString, Point
from shapely.ops import nearest_points, substring

from .. import geometry as geo
from ..config import DIAGONAL_45, ProcessConfig
from ..geometry.laminate import ring_from, wall_seam
from .planning import _ZIGZAGS


def _ring_loop(island, gap, r_min, cursor):
    """One closed lap of an island's wall centreline, from the point nearest
    `cursor` back to it: the fill for an island too thin for a Fermat
    spiral's two tracks (it enters and leaves at the same port)."""
    wall = geo.printable_boundary(island, gap, r_min)
    if wall.is_empty:
        return []
    wall = geo.largest_polygon(wall)
    if wall.geom_type != 'Polygon':
        return []
    return ring_from(wall, wall_seam(wall, cursor))


def island_path(island, config: ProcessConfig, angle, layer_idx, cursor, fallbacks=None, spacing=None,
                offset=0.0, laid=None):
    """Path for one island of a multi-island slice that enters AND leaves on
    the island's perimeter, so the connector to the next island never
    crosses track already laid. Spiral infills use the Fermat double spiral
    (in and back out); line infills use the serpentine, started at the
    nearest corner whose approach from the cursor crosses neither the
    island's own path nor `laid` (the layer's path so far). An island too
    narrow for the zigzag's U-turns gets the Fermat spiral, one too thin for
    that one lap of its wall (both counted in `fallbacks`)."""
    gap, r_min = config.track_gap_mm, config.min_radius_mm
    zigzag = config.infill_type in _ZIGZAGS and geo.zigzag_fits(island, gap, r_min)
    if not zigzag:
        tracks = None if config.fill_solid else config.tracks_per_layer
        path = geo.fermat_spiral_path(island, gap, r_min, track_count=tracks, entry_hint=cursor)
        if not path:
            path = _ring_loop(island, gap, r_min, cursor)
            if path and fallbacks is not None:
                fallbacks['lap'] += 1
        elif config.infill_type in _ZIGZAGS and fallbacks is not None:
            fallbacks['zigzag'] += 1
        return path
    if config.infill_type == DIAGONAL_45:
        angle = 45.0 if layer_idx % 2 == 0 else -45.0
    path = geo.oriented_serpentine(island, angle, gap, r_min, spacing=spacing, offset=offset)
    if cursor is None or len(path) < 2:
        return path
    # A serpentine can start at any of its four corners: from either end of
    # either the first or the last line. Of the two orders of one zigzag only
    # two corners are reachable, and the connector to a corner diagonally
    # across ran along the island's end and crossed every U-turn there (a
    # bed of test bars: up to 105 crossings on one layer). Take the nearest
    # start whose straight approach does not cross the island's own path.
    other = geo.oriented_serpentine(island, angle, gap, r_min, start_from_end=True, spacing=spacing, offset=offset)
    candidates = [path, path[::-1]] + ([other, other[::-1]] if len(other) > 1 else [])

    def cost(p):
        d = math.hypot(p[0][0] - cursor[0], p[0][1] - cursor[1])
        if d <= 1e-6:
            return (False, d)
        # Touching or running along (not only crossing): an approach up the
        # island's first line, which then runs back down it, is a hairpin.
        to_start = _inner(cursor, p[0], 0.0, 1e-4)
        blocked = to_start.intersects(LineString(p)) or (laid is not None and _inner(cursor, p[0]).intersects(laid))
        return (blocked, d)

    best = min(candidates, key=cost)
    if not cost(best)[0]:
        return best
    return _enter_along_ring(island, cursor, candidates, gap, laid) or best


def _enter_along_ring(island, cursor, candidates, gap, laid):
    """When no corner can be reached in a straight line: enter at the point
    of the outer track ring nearest the cursor, follow the ring (which lies
    outside the serpentine's lines) round to the corner, and step in. The
    shortest entry that crosses neither the serpentine nor `laid` is
    returned with its serpentine, else None."""
    ring = geo.largest_polygon(island.buffer(-gap / 2.0, join_style=1))
    if ring.is_empty or ring.geom_type != 'Polygon':
        return None
    entry = nearest_points(ring.exterior, Point(cursor))[0].coords[0]
    if laid is not None and _inner(cursor, entry).intersects(laid):
        return None
    best, best_len = None, math.inf
    for p in candidates:
        own = LineString(p)
        port = nearest_points(ring.exterior, Point(p[0]))[0].coords[0]
        if _inner(port, p[0], 0.0, 1e-4).intersects(own):
            continue
        for direction in (1, -1):
            arc = _ring_arc(ring, entry, port, direction)
            lead = LineString([cursor] + arc)
            if lead.intersects(own) or (laid is not None and LineString(arc).intersects(laid)):
                continue
            length = lead.length + math.hypot(p[0][0] - port[0], p[0][1] - port[1])
            if length < best_len:
                best, best_len = arc + _straight(port, p[0])[:-1] + list(p), length
    return best


_CONNECTOR_STEP_MM = 0.75


def _nearest_island(polys, point):
    pt = Point(point)
    return min(polys, key=lambda p: p.exterior.distance(pt))


def _inner(p0, p1, cut0=1e-4, cut1=1e-4):
    """The segment p0 -> p1 without its first `cut0` and last `cut1` mm, so
    the path it joins at either end does not count as touching it."""
    d = math.hypot(p1[0] - p0[0], p1[1] - p0[1])
    if d <= cut0 + cut1:
        return LineString()
    a, b = cut0 / d, 1.0 - cut1 / d
    return LineString([(p0[0] + (p1[0] - p0[0]) * a, p0[1] + (p1[1] - p0[1]) * a),
                       (p0[0] + (p1[0] - p0[0]) * b, p0[1] + (p1[1] - p0[1]) * b)])


def _next_island(remaining, cursor, path):
    """The nearest island the cursor can reach in a straight line without
    crossing the layer's path so far (a connector to a nearer-but-hidden
    island ran across a bar already filled: a bed of test bars); the nearest
    one when none is clear."""
    pt = Point(cursor)
    ordered = sorted(remaining, key=lambda p: p.exterior.distance(pt))
    if len(ordered) == 1 or len(path) < 2:
        return ordered[0]
    laid = LineString(path)
    for island in ordered:
        target = nearest_points(island.exterior, pt)[0].coords[0]
        if not LineString([cursor, target]).crosses(laid):
            return island
    return ordered[0]


def _boundary_point_toward(island, other):
    """Point on island's outline nearest the other geometry."""
    return nearest_points(island.exterior, other)[0].coords[0]


def _ring_arc(ring, p_from, p_to, direction):
    """Points along ring's exterior from the projection of p_from to that of
    p_to, going round in `direction` (+1 / -1): the ring's own vertices, with
    points added so none are more than _ARC_STEP_MM apart. Two passes over
    the same stretch (an entry and a later exit) then lie on each other
    instead of cutting a rounded corner differently and crossing."""
    ext = ring.exterior
    length = ext.length
    t0, t1 = ext.project(Point(p_from)), ext.project(Point(p_to))
    if direction > 0:
        parts = [substring(ext, t0, t1)] if t1 >= t0 else [substring(ext, t0, length), substring(ext, 0.0, t1)]
    else:
        parts = [substring(ext, t0, t1)] if t1 <= t0 else [substring(ext, t0, 0.0), substring(ext, length, t1)]
    coords = []
    for part in parts:
        pts = list(part.coords) if part.geom_type == 'LineString' else [part.coords[0]]
        coords.extend(pts if not coords else pts[1:])
    out = [coords[0]]
    for q in coords[1:]:
        out.extend(_straight(out[-1], q, _ARC_STEP_MM))
    return out


_ARC_STEP_MM = 0.5


def _exit_route(island, end_pt, target, gap, laid=None):
    """If the straight connector end_pt -> target would cut across the
    island's own laid track, retrace the outermost track ring to the point
    facing the target first (the route Fermat uses between its children).
    Of the two ways round the ring, the shorter one that does not cross
    `laid` (the layer's path so far, e.g. the connector that came in) is
    taken; when both cross, the shorter."""
    core = island.buffer(-gap, join_style=1)
    if core.is_empty or not LineString([end_pt, target]).intersects(core):
        return []
    ring = geo.largest_polygon(island.buffer(-gap / 2.0, join_style=1))
    if ring.is_empty or ring.geom_type != 'Polygon':
        return []
    exit_pt = nearest_points(ring.exterior, Point(target))[0].coords[0]
    arcs = sorted((_ring_arc(ring, end_pt, exit_pt, d) for d in (1, -1)),
                  key=lambda a: sum(math.hypot(q[0] - p[0], q[1] - p[1]) for p, q in zip(a, a[1:], strict=False)))
    if laid is None or laid.is_empty:
        return arcs[0]
    for arc in arcs:
        if not LineString([end_pt] + arc).crosses(laid):
            return arc
    return arcs[0]


def _straight(p0, p1, step=_CONNECTOR_STEP_MM):
    """Points after p0 up to and including p1, ~step apart."""
    n = max(1, int(math.ceil(math.hypot(p1[0] - p0[0], p1[1] - p0[1]) / step)))
    return [(p0[0] + (p1[0] - p0[0]) * k / n, p0[1] + (p1[1] - p0[1]) * k / n) for k in range(1, n + 1)]


def _island_config(island, config: ProcessConfig) -> ProcessConfig:
    """`config`, or a copy at the track gap `geometry.island_track_gaps`
    gives an island containing one of its points (the first that matches)."""
    for x, y, gap in config.geometry.island_track_gaps:
        if island.covers(Point(x, y)):
            return config if gap == config.track_gap_mm else config.model_copy(update={"track_gap_mm": float(gap)})
    return config


def multi_island_layer(islands, config: ProcessConfig, angle, layer_idx, last_pt, fallbacks=None, spacing=None,
                       offset=0.0):
    """One stroke over every island: nearest island first, each filled from
    a port on its perimeter, joined by straight connectors (fibre bridges)
    densified to the usual point spacing so bridges can be flagged. An
    island listed in `geometry.island_track_gaps` is filled at its own gap."""
    remaining = list(islands)
    if last_pt is not None:
        island = _nearest_island(remaining, last_pt)
        cursor = last_pt
    else:
        # First layer: start on the largest island, at the side facing the
        # island visited next, so the first connector is short.
        island = max(remaining, key=lambda p: p.area)
        others = [p for p in remaining if p is not island]
        nxt = min(others, key=lambda p: p.distance(island))
        cursor = _boundary_point_toward(island, nxt)
    path = [last_pt] if last_pt is not None else []
    while True:
        remaining.remove(island)
        laid = LineString(path) if len(path) > 1 else None
        own = _island_config(island, config)
        gap = own.track_gap_mm
        sub = island_path(island, own, angle, layer_idx, cursor, fallbacks, spacing, offset, laid)
        if sub:
            if path:
                path.extend(_straight(path[-1], sub[0]))
            path.extend(sub)
            cursor = sub[-1]
        if not remaining:
            break
        nxt = _next_island(remaining, cursor, path)
        if sub:
            target = nearest_points(nxt.exterior, Point(cursor))[0].coords[0]
            laid = LineString(path[:-1]) if len(path) > 2 else None
            route = _exit_route(island, cursor, target, gap, laid)
            path.extend(route)
            if route:
                cursor = route[-1]
        island = nxt
    return geo.dedupe_path(path)


def flag_bridges(layer_trajectory, region, tol, skip=0):
    """Mark points whose incoming segment's midpoint lies outside the slice
    (inflated by `tol`): fibre spanning empty space between islands."""
    if len(layer_trajectory) < 2 or region.is_empty:
        return
    zone = region.buffer(tol)
    xy = np.array([(p['x'], p['y']) for p in layer_trajectory], dtype=np.float64)
    mid = 0.5 * (xy[1:] + xy[:-1])
    inside = shapely.contains_xy(zone, mid[:, 0], mid[:, 1])
    for k in np.nonzero(~inside)[0]:
        if k + 1 >= skip:
            layer_trajectory[k + 1]['is_bridge'] = True
