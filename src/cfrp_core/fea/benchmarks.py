"""Benchmark parts for the built-in analysis and the strength tests (plan
E1.3, docs/PLAN_STL_ENGINE.md): each part with the load case it is tested
under. Flat parts are analysed in plane stress, mesh parts in 3D.

Kept in the core (not in tests) so the strength benchmark tool and the
Load Case panel can offer them as examples.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import shapely
from shapely.geometry import Point, Polygon, box
from shapely.geometry.polygon import orient

from ..config import Fixture, Load, LoadCase, Selector


def _plane(nx, ny, nz, at):
    return Selector(kind="plane", normal=(nx, ny, nz), offset_mm=at)


def _box(lo, hi):
    return Selector(kind="box", box_min=lo, box_max=hi)


def _hole(k=1):
    return Selector(kind="hole", hole=k)


@dataclass(frozen=True)
class Benchmark:
    name: str
    outline: Polygon              # flat parts: the outline; mesh parts: the profile that is extruded
    thickness_mm: float           # flat: plate thickness; mesh: extrusion depth
    load_case: LoadCase
    mesh: bool = False            # True: build `make_mesh()` and analyse in 3D
    turn_x_deg: float = 0.0       # mesh parts: turn about X after extruding along Z
    note: str = ""

    def make_mesh(self):
        m = extrude(self.outline, self.thickness_mm)
        if self.turn_x_deg:
            import trimesh
            m.apply_transform(trimesh.transformations.rotation_matrix(np.radians(self.turn_x_deg), (1, 0, 0)))
            m.apply_translation(-m.bounds[0] * np.array([0, 0, 1]))
        return m


def extrude(outline: Polygon, height: float):
    """A watertight prism (trimesh) of a polygon with holes, from z = 0 up to
    `height`. Triangulated with shapely's constrained Delaunay, so no extra
    triangulation library is needed."""
    import trimesh

    poly = orient(outline, 1.0)                    # exterior counter-clockwise, holes clockwise
    tris = [orient(t, 1.0) for t in shapely.get_parts(shapely.constrained_delaunay_triangles(poly))
            if poly.buffer(1e-9).covers(t)]
    verts, faces = [], []

    def tri(a, b, c):
        n = len(verts)
        verts.extend((a, b, c))
        faces.append((n, n + 1, n + 2))

    for t in tris:
        (a, b, c) = [tuple(p) for p in list(t.exterior.coords)[:3]]
        tri((*a, height), (*b, height), (*c, height))
        tri((*a, 0.0), (*c, 0.0), (*b, 0.0))
    for ring in (poly.exterior, *poly.interiors):
        pts = list(ring.coords)
        for (ax, ay), (bx, by) in zip(pts[:-1], pts[1:], strict=True):
            tri((ax, ay, 0.0), (bx, by, 0.0), (bx, by, height))
            tri((ax, ay, 0.0), (bx, by, height), (ax, ay, height))
    mesh = trimesh.Trimesh(np.asarray(verts), np.asarray(faces), process=True)
    mesh.merge_vertices()
    return mesh


def _lug() -> Polygon:
    body = box(0, -15, 60, 15).union(Point(60, 0).buffer(15, quad_segs=32))
    return body.difference(Point(60, 0).buffer(5, quad_segs=32))


def _hook() -> Polygon:
    """A J hook: a shank down from y = 80 into a half ring round (25, 25)."""
    ring = Point(25, 25).buffer(25, quad_segs=32).difference(Point(25, 25).buffer(13, quad_segs=32))
    lower = ring.intersection(box(-1, -1, 51, 25))
    shank = box(38, 25, 50, 80)
    return lower.union(shank).buffer(0)


def _l_profile() -> Polygon:
    """L in XY: a 60 x 8 base and a 8 x 50 upright; extruded 25 mm and
    turned so the L stands in XZ (the base flat on the bed)."""
    return box(0, 0, 60, 8).union(box(0, 0, 8, 50)).buffer(0)


BENCHMARKS: tuple[Benchmark, ...] = (
    Benchmark(
        "Open-hole tension plate", box(0, 0, 120, 30).difference(Point(60, 15).buffer(4, quad_segs=32)), 2.0,
        LoadCase(name="Tension 1 kN",
                 fixtures=(Fixture(select=_plane(-1, 0, 0, 0.0)),),
                 loads=(Load(select=_plane(1, 0, 0, 120.0), force_n=(1000.0, 0.0, 0.0)),)),
        note="120 x 30 x 2 mm, 8 mm hole in the middle; finite-width Kt (Heywood) 2.39 on the net section"),
    Benchmark(
        "Pin-loaded lug", _lug(), 4.0,
        LoadCase(name="Pin pull 2 kN",
                 fixtures=(Fixture(select=_plane(-1, 0, 0, 0.0)),),
                 loads=(Load(select=_hole(1), force_n=(2000.0, 0.0, 0.0), kind="pin"),)),
        note="60 mm arm, 30 mm head, 10 mm pin hole"),
    Benchmark(
        "Three-point bend beam with holes",
        box(0, 0, 160, 30).difference(shapely.union_all([Point(x, 15).buffer(5, quad_segs=32)
                                                        for x in (50, 80, 110)])), 3.0,
        LoadCase(name="Centre load 500 N",
                 fixtures=(Fixture(select=_box((0, -1, -1), (6, 0.5, 1e3))),
                           Fixture(select=_box((154, -1, -1), (161, 0.5, 1e3)), fix="y")),
                 loads=(Load(select=_box((77, 29.5, -1), (83, 31, 1e3)), force_n=(0.0, -500.0, 0.0)),)),
        note="160 x 30 x 3 mm on supports 6 mm wide at each end"),
    Benchmark(
        "L-bracket", _l_profile(), 25.0,
        LoadCase(name="Side pull 300 N on the upright",
                 fixtures=(Fixture(select=_plane(0, 0, -1, 0.0)),),
                 loads=(Load(select=_plane(0, 0, 1, 50.0), force_n=(300.0, 0.0, 0.0)),)),
        mesh=True, turn_x_deg=90.0,
        note="L standing in XZ: the load bends the upright across the layers"),
    Benchmark(
        "Hook", _hook(), 10.0,
        LoadCase(name="Hang 400 N",
                 fixtures=(Fixture(select=_plane(0, 1, 0, 80.0)),),
                 loads=(Load(select=_box((15, 10.5, -1), (35, 14.0, 1e3)), force_n=(0.0, -400.0, 0.0)),)),
        mesh=True,
        note="J hook 10 mm thick, loaded at the bottom of its inner curve"),
)

BY_NAME = {b.name: b for b in BENCHMARKS}


def flat_grid(bench: Benchmark, cell: float | None = None):
    from .grid import rasterise
    return rasterise(bench.outline, bench.thickness_mm, cell)


def mesh_grid(bench: Benchmark, layer_height: float = 0.5, cell: float | None = None):
    from .grid import voxelise
    return voxelise(bench.make_mesh(), layer_height, cell)


def grid_for(bench: Benchmark, cell: float | None = None):
    return mesh_grid(bench, cell=cell) if bench.mesh else flat_grid(bench, cell)


__all__ = ["BENCHMARKS", "BY_NAME", "Benchmark", "extrude", "flat_grid", "grid_for", "mesh_grid"]
