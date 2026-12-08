"""Built-in structural solver (plan E2, docs/PLAN_STL_ENGINE.md): linear
elastic analysis of a part on a regular grid of pixels (flat parts, plane
stress) or voxels (meshes), numpy only."""
from .elements import element, isotropic, lamina, rotate_z
from .grid import Grid, auto_cell, rasterise, voxelise
from .solve import Model, Result, SolveCancelled, SolveError, build_model, solve

__all__ = ["Grid", "Model", "Result", "SolveCancelled", "SolveError", "auto_cell", "build_model", "element",
           "isotropic", "lamina", "rasterise", "rotate_z", "solve", "voxelise"]
