"""The regular grid the solver works on: square pixels over a flat outline
(plane stress, 2D) or box voxels through a mesh (3D).

A cell is in the part when its centre is. All cells have the same size, so
one element matrix serves them all (fea/elements.py). Nodes are the lattice
corners the part's cells use, numbered 0..n-1; DOFs are node-major.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

import numpy as np
import shapely
from shapely.geometry import MultiPolygon, Polygon

from .elements import CORNERS

DEFAULT_MAX_CELLS = 60_000


@dataclass(frozen=True)
class Faces:
    """Cell faces on the part's surface (an active cell next to an empty
    one or the grid's edge)."""
    centre: np.ndarray        # (m, dim) mm
    normal: np.ndarray        # (m, dim) outward unit, along an axis
    area: np.ndarray          # (m,) mm^2 (2D: edge length x thickness)
    nodes: np.ndarray         # (m, 2**(dim-1)) node numbers


@dataclass(frozen=True, eq=False)
class Grid:
    dim: int
    origin: np.ndarray        # (dim,) corner of cell (0, 0[, 0])
    size: np.ndarray          # (dim,) cell size per axis, mm
    active: np.ndarray        # bool, shape (nx, ny[, nz])
    thickness: float = 1.0    # 2D only: plane-stress thickness, mm
    # The part's cross-section, used to find holes by number (2D: the
    # outline; 3D: the slice through the middle of the height).
    section: Polygon | MultiPolygon | None = None
    _cache: dict = field(default_factory=dict, compare=False, repr=False)

    # --- cells and nodes -------------------------------------------------------
    @property
    def cells(self) -> np.ndarray:
        """(ne, dim) integer index of every active cell."""
        if "cells" not in self._cache:
            self._cache["cells"] = np.argwhere(self.active)
        return self._cache["cells"]

    @property
    def n_cells(self) -> int:
        return int(self.cells.shape[0])

    def _lattice(self, idx: np.ndarray) -> np.ndarray:
        """Lattice node number of integer node coordinates (.., dim)."""
        dims = np.asarray(self.active.shape) + 1
        out = idx[..., 0].astype(np.int64)
        stride = 1
        for a in range(1, self.dim):
            stride *= int(dims[a - 1])
            out = out + idx[..., a].astype(np.int64) * stride
        return out

    def _numbering(self):
        if "nodes" not in self._cache:
            offsets = ((CORNERS[self.dim] + 1) // 2).astype(np.int64)        # (2**dim, dim)
            lat = self._lattice(self.cells[:, None, :] + offsets[None, :, :])  # (ne, 2**dim)
            uniq, inv = np.unique(lat.ravel(), return_inverse=True)
            self._cache["nodes"] = (uniq, inv.reshape(lat.shape))
        return self._cache["nodes"]

    @property
    def elem_nodes(self) -> np.ndarray:
        """(ne, 2**dim) node numbers of each cell, in element corner order."""
        return self._numbering()[1]

    @property
    def n_nodes(self) -> int:
        return int(self._numbering()[0].size)

    @property
    def nodes(self) -> np.ndarray:
        """(nn, dim) node coordinates, mm."""
        if "xyz" not in self._cache:
            lat = self._numbering()[0]
            dims = np.asarray(self.active.shape) + 1
            idx = np.empty((lat.size, self.dim), dtype=np.int64)
            rest = lat.copy()
            for a in range(self.dim):
                idx[:, a] = rest % dims[a]
                rest //= dims[a]
            self._cache["xyz"] = self.origin + idx * self.size
        return self._cache["xyz"]

    @property
    def centres(self) -> np.ndarray:
        """(ne, dim) cell centre coordinates, mm."""
        return self.origin + (self.cells + 0.5) * self.size

    @property
    def edof(self) -> np.ndarray:
        """(ne, dim * 2**dim) DOF numbers of each cell, node-major."""
        if "edof" not in self._cache:
            en = self.elem_nodes
            self._cache["edof"] = (en[:, :, None] * self.dim + np.arange(self.dim)).reshape(len(en), -1)
        return self._cache["edof"]

    @property
    def n_dofs(self) -> int:
        return self.n_nodes * self.dim

    @property
    def cell_volume(self) -> float:
        return float(np.prod(self.size)) * (self.thickness if self.dim == 2 else 1.0)

    # --- surface ---------------------------------------------------------------
    @property
    def faces(self) -> Faces:
        if "faces" in self._cache:
            return self._cache["faces"]
        act = np.pad(self.active, 1)
        cells = self.cells
        corners = ((CORNERS[self.dim] + 1) // 2).astype(np.int64)
        en = self.elem_nodes
        centre, normal, area, nodes = [], [], [], []
        for axis in range(self.dim):
            for side in (-1, 1):
                nb = cells + 1
                nb[:, axis] += side
                open_ = ~act[tuple(nb.T)]
                if not open_.any():
                    continue
                sel = cells[open_]
                corner_sel = np.flatnonzero(corners[:, axis] == (1 if side > 0 else 0))
                c = self.origin + (sel + 0.5) * self.size
                c[:, axis] += side * self.size[axis] / 2.0
                n = np.zeros((len(sel), self.dim))
                n[:, axis] = side
                a = float(np.prod(np.delete(self.size, axis)))
                if self.dim == 2:
                    a *= self.thickness
                centre.append(c)
                normal.append(n)
                area.append(np.full(len(sel), a))
                nodes.append(en[open_][:, corner_sel])
        faces = Faces(np.concatenate(centre), np.concatenate(normal), np.concatenate(area),
                      np.concatenate(nodes))
        self._cache["faces"] = faces
        return faces


def auto_cell(measure: float, dim: int, max_cells: int = DEFAULT_MAX_CELLS) -> float:
    """Cell size (mm) that puts about `max_cells` cells in an area (2D) or
    volume (3D) of `measure`, rounded up to 0.05 mm."""
    h = (measure / max_cells) ** (1.0 / dim)
    return max(0.05, math.ceil(h / 0.05) * 0.05)


def rasterise(outline: Polygon | MultiPolygon, thickness: float, cell: float | None = None,
              max_cells: int = DEFAULT_MAX_CELLS) -> Grid:
    """Square pixels over a flat part (plane stress, `thickness` mm)."""
    if outline.is_empty or outline.area <= 0:
        raise ValueError("The part has no area to analyse.")
    cell = cell or auto_cell(outline.area, 2, max_cells)
    x0, y0, x1, y1 = outline.bounds
    nx, ny = max(1, math.ceil((x1 - x0) / cell)), max(1, math.ceil((y1 - y0) / cell))
    xs = x0 + (np.arange(nx) + 0.5) * cell
    ys = y0 + (np.arange(ny) + 0.5) * cell
    gx, gy = np.meshgrid(xs, ys, indexing="ij")
    active = shapely.contains_xy(outline, gx, gy)
    if not active.any():
        raise ValueError(f"The part is thinner than one analysis cell ({cell:g} mm) everywhere.")
    return Grid(2, np.array([x0, y0]), np.array([cell, cell]), active, float(thickness), outline)


def voxelise(mesh, layer_height: float, cell: float | None = None,
             max_cells: int = DEFAULT_MAX_CELLS) -> Grid:
    """Box voxels through a mesh. The voxel height is a whole number of
    layers, the voxel width `cell` (auto when None)."""
    from ..geometry.mesh_slicer import slice_mesh_regions

    lo, hi = np.asarray(mesh.bounds[0], float), np.asarray(mesh.bounds[1], float)
    volume = abs(float(mesh.volume)) if getattr(mesh, "is_volume", False) else float(np.prod(hi - lo))
    if cell:
        hz = max(1, round(cell / layer_height)) * layer_height
    else:
        # The voxel height snaps to whole layers; size the width to it so the
        # grid stays near max_cells.
        hz = max(1, round(auto_cell(volume, 3, max_cells) / layer_height)) * layer_height
        cell = max(0.05, math.ceil(math.sqrt(volume / (max_cells * hz)) / 0.05) * 0.05)
    report: dict = {}
    slices = slice_mesh_regions(mesh, hz, z_offset=0.0, report=report)
    if not slices:
        raise ValueError("The mesh has no volume to analyse.")
    planes = np.arange(lo[2] + hz / 2.0, hi[2], hz)
    empty = set(report.get("empty_planes", []))
    first = next(k for k, z in enumerate(planes) if float(z) not in empty)
    nx, ny, nz = max(1, math.ceil((hi[0] - lo[0]) / cell)), max(1, math.ceil((hi[1] - lo[1]) / cell)), len(planes)
    xs = lo[0] + (np.arange(nx) + 0.5) * cell
    ys = lo[1] + (np.arange(ny) + 0.5) * cell
    gx, gy = np.meshgrid(xs, ys, indexing="ij")
    active = np.zeros((nx, ny, nz), dtype=bool)
    regions = {}
    for z_print, region in slices:
        k = first + round(z_print / hz)
        if 0 <= k < nz:
            active[:, :, k] = shapely.contains_xy(region, gx, gy)
            regions[k] = region
    if not active.any():
        raise ValueError(f"The part is thinner than one analysis cell ({cell:g} mm) everywhere.")
    mid = min(regions, key=lambda k: abs(k - (nz - 1) / 2.0))
    return Grid(3, lo.copy(), np.array([cell, cell, hz]), active, 1.0, regions[mid])


__all__ = ["DEFAULT_MAX_CELLS", "Faces", "Grid", "auto_cell", "rasterise", "voxelise"]
