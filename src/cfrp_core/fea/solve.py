"""Linear elastic solve on a grid, matrix-free.

K u = f is solved by conjugate gradients with a Jacobi preconditioner. The
product K p is never assembled: each cell's DOFs are gathered, multiplied
by its element matrix (one per material) and scattered back with
np.bincount -- the approach of the 88-line topology optimisation code
(Andreassen et al. 2011). numpy only.

`progress(fraction)` and `cancelled()` are called every few iterations, so a
slicing job can show progress and stop the solve within a fraction of a
second.
"""
from __future__ import annotations

import hashlib
import math
from collections import OrderedDict
from collections.abc import Callable
from dataclasses import dataclass

import numpy as np

from .elements import Element, element
from .grid import Grid

_AXES = "XYZ"
_CHECK_EVERY = 10
_CACHE: OrderedDict[str, Result] = OrderedDict()
_CACHE_SIZE = 4


class SolveError(ValueError):
    """The analysis cannot run or did not settle; the message says why."""


class SolveCancelled(Exception):
    """The caller's `cancelled()` returned True."""


@dataclass(frozen=True, eq=False)
class Model:
    """A grid and the stiffness of each of its cells: cell i uses
    `elements[kind[i]]` scaled by `scale[i]`."""
    grid: Grid
    elements: tuple[Element, ...]
    kind: np.ndarray
    scale: np.ndarray


def build_model(grid: Grid, materials, kind=None, scale=None) -> Model:
    """`materials`: Voigt stiffness matrices; `kind`: per cell, which one
    (default all 0); `scale`: per cell factor (default 1)."""
    els = tuple(element(d, grid.size, grid.thickness) for d in materials)
    n = grid.n_cells
    kind = np.zeros(n, dtype=np.int64) if kind is None else np.asarray(kind, dtype=np.int64)
    scale = np.ones(n) if scale is None else np.asarray(scale, dtype=float)
    if kind.shape != (n,) or scale.shape != (n,):
        raise ValueError("kind and scale need one value per cell")
    return Model(grid, els, kind, scale)


@dataclass(frozen=True, eq=False)
class Result:
    u: np.ndarray             # (nn, dim) mm
    stress: np.ndarray        # (ne, 3 | 6) MPa at cell centres, Voigt order
    energy: np.ndarray        # (ne,) strain energy per cell, N mm
    compliance: float         # f . u, N mm
    iterations: int
    residual: float           # final relative residual


def _key(model: Model, forces, fixed, tol) -> str:
    h = hashlib.sha1()
    g = model.grid
    for arr in (g.origin, g.size, g.active, np.array([g.thickness]), model.kind, model.scale, forces,
                fixed, np.array([tol])):
        h.update(np.ascontiguousarray(arr).tobytes())
    for el in model.elements:
        h.update(el.k.tobytes())
    return h.hexdigest()


def solve(model: Model, forces: np.ndarray, fixed: np.ndarray, tol: float = 1e-8, max_iter: int | None = None,
          progress: Callable[[float], None] | None = None, cancelled: Callable[[], bool] | None = None,
          cache: bool = True) -> Result:
    """Displacements, cell stresses and energies for nodal `forces` (ndof,)
    with the DOFs in `fixed` (bool, ndof) held at zero."""
    g = model.grid
    ndof, dim = g.n_dofs, g.dim
    forces = np.asarray(forces, dtype=float)
    fixed = np.asarray(fixed, dtype=bool)
    if forces.shape != (ndof,) or fixed.shape != (ndof,):
        raise ValueError("forces and fixed need one value per DOF")
    for a in range(dim):
        if not fixed[a::dim].any():
            raise SolveError(f"Nothing holds the part along {_AXES[a]}: add a fixture that holds it there.")
    free = ~fixed
    b = forces * free
    if not b.any():
        raise SolveError("No load reaches the part: every loaded place is also held.")
    key = _key(model, forces, fixed, tol) if cache else ""
    if cache and key in _CACHE:
        _CACHE.move_to_end(key)
        return _CACHE[key]

    edof = g.edof
    groups = []
    for kind, el in enumerate(model.elements):
        idx = np.flatnonzero(model.kind == kind)
        if idx.size:
            groups.append((el, idx, edof[idx], model.scale[idx][:, None]))
    # One material, one scale (the usual case): fold the scale into the
    # element matrix and skip the per-cell multiply.
    uniform = len(groups) == 1 and bool(np.all(model.scale == model.scale[0]))
    flat = [(el.k * (float(sc[0, 0]) if uniform else 1.0), ed, None if uniform else sc, ed.ravel())
            for el, _idx, ed, sc in groups]

    def apply(x):
        out = None
        for k, ed, sc, ed_flat in flat:
            fe = x[ed] @ k
            if sc is not None:
                fe *= sc
            part = np.bincount(ed_flat, fe.ravel(), minlength=ndof)
            out = part if out is None else out + part
        out[fixed] = 0.0
        return out

    diag = np.zeros(ndof)
    for el, _idx, ed, sc in groups:
        diag += np.bincount(ed.ravel(), (np.diag(el.k)[None, :] * sc).ravel(), minlength=ndof)
    diag[fixed] = 1.0
    if (diag[free] <= 0).any():
        raise SolveError("Part of the model has no stiffness (a cell with zero material).")
    inv_d = 1.0 / diag

    max_iter = max_iter or max(2000, 60 * max(g.active.shape))
    x = np.zeros(ndof)
    r = b.copy()
    z = r * inv_d
    p = z.copy()
    rz = float(r @ z)
    b_norm = float(np.linalg.norm(b))
    res = 1.0
    span = math.log(1.0 / tol)
    it = 0
    tmp = np.empty(ndof)
    for it in range(1, max_iter + 1):
        q = apply(p)
        pq = float(p @ q)
        if pq <= 0.0:
            raise SolveError("The part is free to move under this load: hold it at a second place.")
        alpha = rz / pq
        np.multiply(p, alpha, out=tmp)
        x += tmp
        np.multiply(q, alpha, out=tmp)
        r -= tmp
        res = math.sqrt(float(r @ r)) / b_norm
        if res <= tol:
            break
        np.multiply(r, inv_d, out=z)
        rz_new = float(r @ z)
        p *= rz_new / rz
        p += z
        rz = rz_new
        if it % _CHECK_EVERY == 0:
            if cancelled is not None and cancelled():
                raise SolveCancelled()
            if progress is not None:
                progress(min(1.0, max(0.0, math.log(1.0 / max(res, tol)) / span)))
    else:
        raise SolveError(f"The analysis did not settle in {max_iter} steps (residual {res:.1e}): the part may be "
                         "free to turn; hold it at a second place.")
    if progress is not None:
        progress(1.0)

    stress = np.zeros((g.n_cells, 3 if dim == 2 else 6))
    energy = np.zeros(g.n_cells)
    for el, idx, ed, sc in groups:
        ue = x[ed]
        stress[idx] = (ue @ el.s0.T) * sc
        energy[idx] = 0.5 * np.einsum("ij,ij->i", ue @ el.k, ue) * sc[:, 0]
    result = Result(x.reshape(-1, dim), stress, energy, float(forces @ x), it, res)
    if cache:
        _CACHE[key] = result
        while len(_CACHE) > _CACHE_SIZE:
            _CACHE.popitem(last=False)
    return result


__all__ = ["Model", "Result", "SolveCancelled", "SolveError", "build_model", "solve"]
