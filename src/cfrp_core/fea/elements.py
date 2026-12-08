"""Element stiffness for the regular-grid solver.

Every cell of the grid is a box of the same size, so one stiffness matrix
serves every cell of a material: bilinear quads (plane stress) in 2D,
trilinear hexahedra in 3D. Both carry Wilson's incompatible bending modes
(1 - xi^2 per axis), condensed out per element, so a cell does not lock in
bending the way a plain bilinear cell does; on box-shaped cells they pass
the patch test.

Units: mm, N, MPa. Strains in Voigt order with engineering shear:
2D (xx, yy, xy), 3D (xx, yy, zz, yz, xz, xy).
"""
from __future__ import annotations

import itertools
import math
from dataclasses import dataclass

import numpy as np

_VOIGT = {2: ((0, 0), (1, 1), (0, 1)), 3: ((0, 0), (1, 1), (2, 2), (1, 2), (0, 2), (0, 1))}


def isotropic(e_mpa: float, nu: float, dim: int) -> np.ndarray:
    """Plane-stress (2D) or 3D isotropic stiffness, Voigt form."""
    if dim == 2:
        c = e_mpa / (1.0 - nu * nu)
        return c * np.array([[1.0, nu, 0.0], [nu, 1.0, 0.0], [0.0, 0.0, (1.0 - nu) / 2.0]])
    lam = e_mpa * nu / ((1.0 + nu) * (1.0 - 2.0 * nu))
    mu = e_mpa / (2.0 * (1.0 + nu))
    d = np.zeros((6, 6))
    d[:3, :3] = lam
    d[np.arange(3), np.arange(3)] += 2.0 * mu
    d[np.arange(3, 6), np.arange(3, 6)] = mu
    return d


def lamina(e1: float, e2: float, g12: float, nu12: float, dim: int, nu23: float = 0.4,
           theta_deg: float = 0.0) -> np.ndarray:
    """A unidirectional layer with its fibre at `theta_deg` from X in the XY
    plane (transversely isotropic about the fibre in 3D), Voigt form, MPa."""
    if dim == 2:
        s = np.array([[1 / e1, -nu12 / e1, 0.0], [-nu12 / e1, 1 / e2, 0.0], [0.0, 0.0, 1 / g12]])
    else:
        g23 = e2 / (2.0 * (1.0 + nu23))
        s = np.zeros((6, 6))
        s[0, 0], s[1, 1], s[2, 2] = 1 / e1, 1 / e2, 1 / e2
        s[0, 1] = s[1, 0] = s[0, 2] = s[2, 0] = -nu12 / e1
        s[1, 2] = s[2, 1] = -nu23 / e2
        s[3, 3], s[4, 4], s[5, 5] = 1 / g23, 1 / g12, 1 / g12
    return rotate_z(np.linalg.inv(s), theta_deg)


def rotate_z(d: np.ndarray, theta_deg: float) -> np.ndarray:
    """Rotate a Voigt stiffness about Z by `theta_deg` (material axis 1 ends
    up at that angle from X)."""
    if theta_deg == 0.0:
        return d.copy()
    dim = 2 if d.shape[0] == 3 else 3
    t = math.radians(theta_deg)
    r = np.eye(dim)
    r[0, 0], r[0, 1], r[1, 0], r[1, 1] = math.cos(t), -math.sin(t), math.sin(t), math.cos(t)
    c4 = np.zeros((dim,) * 4)
    pairs = _VOIGT[dim]
    for a, (i, j) in enumerate(pairs):
        for b, (k, l) in enumerate(pairs):
            for ii, jj in {(i, j), (j, i)}:
                for kk, ll in {(k, l), (l, k)}:
                    c4[ii, jj, kk, ll] = d[a, b]
    c4 = np.einsum("ip,jq,kr,ls,pqrs->ijkl", r, r, r, r, c4)
    return np.array([[c4[i, j, k, l] for (k, l) in pairs] for (i, j) in pairs])


# Corner order: counter-clockwise in 2D; in 3D the bottom face then the top.
CORNERS = {
    2: np.array([(-1, -1), (1, -1), (1, 1), (-1, 1)], dtype=float),
    3: np.array([(-1, -1, -1), (1, -1, -1), (1, 1, -1), (-1, 1, -1),
                 (-1, -1, 1), (1, -1, 1), (1, 1, 1), (-1, 1, 1)], dtype=float),
}


def _strain_rows(grads: np.ndarray, dim: int) -> np.ndarray:
    """B matrix (nstrain x n*dim) from shape-function gradients (n x dim)."""
    n = grads.shape[0]
    pairs = _VOIGT[dim]
    b = np.zeros((len(pairs), n * dim))
    for row, (i, j) in enumerate(pairs):
        if i == j:
            b[row, i::dim] = grads[:, i]
        else:
            b[row, i::dim] = grads[:, j]
            b[row, j::dim] = grads[:, i]
    return b


def _gradients(xi: np.ndarray, size: np.ndarray, dim: int):
    """Physical gradients of the corner shape functions and of the
    incompatible modes at natural point `xi`."""
    c = CORNERS[dim]
    half = size / 2.0
    terms = 1.0 + c * xi                                  # (n, dim)
    g = np.empty_like(c)
    for a in range(dim):
        others = np.prod(np.delete(terms, a, axis=1), axis=1)
        g[:, a] = c[:, a] * others / 2.0 ** dim / half[a]
    inc = np.zeros((dim, dim))                            # mode m = 1 - xi_m^2
    for m in range(dim):
        inc[m, m] = -2.0 * xi[m] / half[m]
    return g, inc


@dataclass(frozen=True)
class Element:
    """One cell's stiffness `k` (nodal DOFs, node-major) and `s0`, the
    stress at the cell centre from the nodal displacements."""
    k: np.ndarray
    s0: np.ndarray


def element(d: np.ndarray, size, thickness: float = 1.0, incompatible: bool = True) -> Element:
    """Stiffness of a box cell of `size` (mm per axis) with Voigt stiffness
    `d`; `thickness` scales a 2D (plane stress) cell."""
    size = np.asarray(size, dtype=float)
    dim = len(size)
    vol = float(np.prod(size / 2.0)) * (thickness if dim == 2 else 1.0)
    gp = 1.0 / math.sqrt(3.0)
    nu_, na = (2 ** dim) * dim, dim * dim
    kuu, kua, kaa = np.zeros((nu_, nu_)), np.zeros((nu_, na)), np.zeros((na, na))
    for xi in itertools.product((-gp, gp), repeat=dim):
        xi = np.asarray(xi)
        g, inc = _gradients(xi, size, dim)
        bu, ba = _strain_rows(g, dim), _strain_rows(inc, dim)
        kuu += bu.T @ d @ bu * vol
        kua += bu.T @ d @ ba * vol
        kaa += ba.T @ d @ ba * vol
    k = kuu - kua @ np.linalg.solve(kaa, kua.T) if incompatible else kuu
    g0, _ = _gradients(np.zeros(dim), size, dim)          # modes have no strain at the centre
    return Element(k=(k + k.T) / 2.0, s0=d @ _strain_rows(g0, dim))


__all__ = ["CORNERS", "Element", "element", "isotropic", "lamina", "rotate_z"]
