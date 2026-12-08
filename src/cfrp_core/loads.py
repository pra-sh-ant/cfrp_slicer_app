"""Load cases on the analysis grid (plan E1, docs/PLAN_STL_ENGINE.md).

A `LoadCase` (config.py) names places on the part by geometry: a hole by
number, the faces on a plane, the faces in a box. Here those places are
found among the grid's surface faces (fea/grid.py) and turned into held
DOFs and nodal forces for the solver (fea/solve.py). Every problem is
reported in plain words, naming the fixture or load.
"""
from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np
import shapely
from shapely.geometry import LinearRing, MultiPolygon, Polygon

from .config import LoadCase, Selector
from .fea.grid import Grid
from .fea.solve import Result, build_model, solve

_AXIS = {"x": 0, "y": 1, "z": 2}


class LoadCaseError(ValueError):
    """A fixture or load that cannot be applied to this part."""


def holes(section) -> list[Polygon]:
    """The part's holes in its cross-section, largest first."""
    polys = list(section.geoms) if isinstance(section, MultiPolygon) else [section] if section else []
    found = [Polygon(r) for p in polys for r in p.interiors]
    return sorted(found, key=lambda h: h.area, reverse=True)


def _tol(grid: Grid) -> float:
    return 0.75 * float(np.max(grid.size[:2]))


def select_faces(grid: Grid, sel: Selector, what: str) -> np.ndarray:
    """Indices into `grid.faces` of the faces `sel` picks."""
    faces = grid.faces
    dim = grid.dim
    tol = _tol(grid)
    if sel.kind == "hole":
        found = holes(grid.section)
        if sel.hole > len(found):
            have = f"{len(found)} hole{'s' if len(found) != 1 else ''}" if found else "no holes"
            raise LoadCaseError(f"{what}: the part has {have}, so there is no hole {sel.hole}.")
        hole = found[sel.hole - 1]
        xy = faces.centre[:, :2]
        side = np.ones(len(xy), dtype=bool) if dim == 2 else np.isclose(faces.normal[:, 2], 0.0)
        near = shapely.distance(LinearRing(hole.exterior.coords), shapely.points(xy)) <= tol
        inside = shapely.contains_xy(hole.buffer(tol), xy[:, 0], xy[:, 1])
        picked = np.flatnonzero(side & near & inside)
    elif sel.kind == "plane":
        n = np.asarray(sel.normal, dtype=float)
        if dim == 2:
            if math.hypot(n[0], n[1]) < 1e-9:
                raise LoadCaseError(f"{what}: a flat part is analysed in its plane and has no top or bottom "
                                    "face to pick; pick an edge (a normal along X or Y).")
            n = n[:2]
        n = n / np.linalg.norm(n)
        facing = faces.normal @ n > 0.5
        on = np.abs(faces.centre @ n - sel.offset_mm) <= tol
        picked = np.flatnonzero(facing & on)
    else:
        lo, hi = np.asarray(sel.box_min)[:dim], np.asarray(sel.box_max)[:dim]
        picked = np.flatnonzero(np.all((faces.centre >= lo) & (faces.centre <= hi), axis=1))
    if picked.size == 0:
        where = {"hole": f"hole {sel.hole}", "plane": "that plane", "box": "that box"}[sel.kind]
        raise LoadCaseError(f"{what} selects nothing: no face of the part is on {where}.")
    return picked


@dataclass(frozen=True, eq=False)
class BoundaryConditions:
    forces: np.ndarray        # (ndof,) N
    fixed: np.ndarray         # (ndof,) bool
    areas: dict[str, float]   # "Fixture 1", "Load 1", ...: selected surface area, mm^2


def boundary_conditions(grid: Grid, case: LoadCase) -> BoundaryConditions:
    faces = grid.faces
    dim = grid.dim
    fixed = np.zeros(grid.n_dofs, dtype=bool)
    forces = np.zeros(grid.n_dofs)
    areas: dict[str, float] = {}
    for i, fx in enumerate(case.fixtures, 1):
        what = f"Fixture {i}"
        picked = select_faces(grid, fx.select, what)
        areas[what] = float(faces.area[picked].sum())
        nodes = np.unique(faces.nodes[picked])
        if fx.fix == "all":
            axes = range(dim)
        elif _AXIS[fx.fix] >= dim:
            raise LoadCaseError(f"{what}: a flat part is analysed in its plane; hold it along X or Y, not Z.")
        else:
            axes = (_AXIS[fx.fix],)
        for a in axes:
            fixed[nodes * dim + a] = True
    for i, ld in enumerate(case.loads, 1):
        what = f"Load {i}"
        picked = select_faces(grid, ld.select, what)
        areas[what] = float(faces.area[picked].sum())
        f = np.asarray(ld.force_n, dtype=float)[:dim]
        if np.linalg.norm(f) <= 0:
            raise LoadCaseError(f"{what}: a flat part is analysed in its plane; give the force an X or Y part.")
        w = faces.area[picked].copy()
        if ld.kind == "pin":
            fxy = f[:2]
            if np.linalg.norm(fxy) <= 0:
                raise LoadCaseError(f"{what}: a pin pushes across its hole; give the force an X or Y part.")
            centre = np.asarray(holes(grid.section)[ld.select.hole - 1].centroid.coords[0])
            d = faces.centre[picked, :2] - centre
            d /= np.maximum(np.linalg.norm(d, axis=1, keepdims=True), 1e-12)
            w *= np.clip(d @ (fxy / np.linalg.norm(fxy)), 0.0, None)     # cosine bearing
            if w.sum() <= 0:
                raise LoadCaseError(f"{what}: the pin does not bear on hole {ld.select.hole}.")
        share = w / w.sum()
        per_node = faces.nodes.shape[1]
        nodes = faces.nodes[picked]                                       # (m, per_node)
        for a in range(dim):
            np.add.at(forces, nodes.ravel() * dim + a, np.repeat(share * f[a] / per_node, per_node))
    return BoundaryConditions(forces, fixed, areas)


def analyse(grid: Grid, case: LoadCase, e_mpa: float = 3000.0, nu: float = 0.35, **solve_kw) -> Result:
    """Isotropic linear analysis of `grid` under `case` (stress directions
    for the fibre field do not depend on E)."""
    from .fea.elements import isotropic

    bc = boundary_conditions(grid, case)
    return solve(build_model(grid, [isotropic(e_mpa, nu, grid.dim)]), bc.forces, bc.fixed, **solve_kw)


__all__ = ["BoundaryConditions", "LoadCaseError", "analyse", "boundary_conditions", "holes", "select_faces"]
