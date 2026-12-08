# Plan: a strength-first STL engine for continuous fibre

Status: in progress. E1 tasks 1–3 and E2 tasks 1–5 done (2026-12-08);
open: E1.4 (Load Case panel) and E2.6 (wiring the solver into the slicing
job, done with E3, which is the first step to run it during a slice).
Steps E1 to E9; each needs a go-ahead before it starts. Results so far:
section 12.

Request (2026-12-08), in short: a more powerful engine and algorithm that
slices an STL for continuous fibre. Answers to the three questions asked:

| Question | Answer |
|---|---|
| Machine | 3-axis. Learn from Unlayered Slicer (installed locally) |
| Where stress data comes from | A solver built into the app |
| What comes first | Strength |

Place in the roadmap: independent of Phases 50 to 56 and the UI rebuild.
Steps are named E1 to E9 so they do not clash with phase numbers (S1 to S5
are the specimen library). E3's material card takes its numbers from the
specimen library's tests (D3039, D7264).

## 1. Goal

Given an STL, where it is held and how it is loaded, lay the one continuous
fibre stroke along the paths the load takes, and show by a built-in
analysis how much stiffer and stronger the part is than with the existing
patterns at the same fibre length.

The case for it: on a 3-axis continuous-carbon printer, paths that follow
the principal stress gave up to 71.4 % higher strength than
load-independent paths at the same or slightly less fibre (Chen et al.
2021, in Sources). That is this machine class, planar layers, our material.

Non-goals: multi-axis or robot printing, curved layers beyond gentle tops
(E8), topology optimisation (the outline is the user's), cutting the fibre.

## 2. The engine in one picture

```
STL + load case (E1)
   │
   ├─ orientation for strength (E7) ── rotates mesh and load case together
   │
   ├─ built-in solver (E2): voxel FEA, numpy only ──► stress tensor per cell
   │
   ├─ per slice (E4): in-plane principal stress field, magnitude, out-of-plane share
   │
   ├─ per layer (E5): Load Path pattern ── isocurves of a scalar field
   │       joined into one stroke, r_min in all three places, strict repair
   │
   ├─ stack plan (E6): which layers carry load paths, ±45 shear, hole wraps
   │
   └─ strength check (E3): orthotropic re-analysis of the printed trajectory
           ──► compliance, failure index, comparison with the other patterns
```

Everything is opt-in: with no load case set, slicing is byte-identical to
today (goldens unchanged).

## 3. What we take from Unlayered Slicer

Unlayered Slicer 0.1.9 is an OrcaSlicer fork (AGPL-3.0), installed here as
binaries only. We studied its changelog, settings and messages; no code is
copied, and none is in the install. What it does and what we take:

| Unlayered feature | What it does | Take for us |
|---|---|---|
| Nonplanar layers on 3-axis | Gently sloped tops print as curved layers (max angle 12°, max height 5 mm by default); the curved layers count as the top layers; "curved paths never step" | E8: curved top fibre layers, same limits as settings |
| Refuse with a reason, fall back flat | "A top that cannot be printed safely this way stays flat, and the slicer says why" | Every new step: refuse per layer or island in plain words and fall back to today's patterns (as `_FALLBACK_NOTES` in `layers/stl.py` already does) |
| Options off = unchanged | "Options left off still slice exactly as before" | Goldens unchanged while no load case is set |
| Z contouring | Flat layers under a curved top are contoured down to meet its underside, no staircase | E8 |
| Nozzle clearance model | Hotend as a pyramid capped by a sphere at the tip; a limit on how far below the current layer the nozzle may reach; the flat nozzle face touches a slope at its uphill edge | E8: a clearance check before any curved layer is accepted |
| Alternate 90° under the curved top | Curved top lines in one direction, the curved layers under it alternate by 90° | E6 stack plan rule for curved shells |
| Cut planes, skeleton (centreline) chunks, virtual 5-axis | A part is cut into chunks along its centreline, each printed in its own tilted build direction, chunk by chunk with lifts between them | Left out (section 10): chunks are joined by travel, which breaks the one stroke |
| Decimate a dense mesh first | Mesh reduced before skeletonisation, for speed | E2: voxelise from a decimated mesh above a face count |
| Long slices as a job with cancel | Nonplanar slicing runs as a cancellable job | Already here (`cfrp_app/jobs.py`); E2 reports solver progress through it |

## 4. Rules from CLAUDE.md that shape the design

- One continuous stroke: the Load Path pattern is joined like the
  zigzags (U-turns at r_min) and, between cells, by connectors on the
  part, never by travel.
- r_min in three places: Load Path runs are filleted at generation, go
  through `enforce_min_radius` and the curvature audit; with Strict Bend
  Radius every layer goes through `StrictBends.repair` and `strict_climb`.
- Trajectory shape unchanged: the strength check reads the trajectory and
  adds nothing to it.
- `cfrp_core` stays UI-free: solver, field and pattern live in `cfrp_core`;
  load case editing and the stress overlay in `gui/`.
- No new runtime dependency: the solver is numpy only (scipy is not
  installed; E2 says why it is not needed).
- Kinematics scans untouched.

## 5. Data model

New, in `cfrp_core/config.py` (pydantic); every field also in
`cfrp_app/schema.py` as data:

```python
class Fixture(BaseModel):        # where the part is held
    select: Selector             # hole k, face by normal + plane, or a box
    fix: Literal["all", "normal", "x", "y", "z"] = "all"

class Load(BaseModel):           # what pulls or pushes on it
    select: Selector
    force_n: tuple[float, float, float]           # total force, spread over the selection
    kind: Literal["surface", "pin"] = "surface"   # pin: cosine bearing pressure in a hole

class LoadCase(BaseModel):
    fixtures: list[Fixture]
    loads: list[Load]
    name: str = "Load case 1"

class MaterialCard(BaseModel):   # lamina values, measured with the specimen library
    e1_gpa: float; e2_gpa: float; g12_gpa: float; nu12: float
    xt_mpa: float; xc_mpa: float; yt_mpa: float; yc_mpa: float; s_mpa: float
    matrix_e_gpa: float          # resin-only cells
    measured: bool = False       # False = typical values, and every report says so
```

`ProcessConfig.load_case: LoadCase | None = None` (None = today's slicing),
`ProcessConfig.lamina: LaminaCard` (defaults: typical continuous carbon
in UV resin, `measured=False`).

As built (E1): `MaterialCard` is named `LaminaCard` and the field
`lamina`, because `ProcessConfig.material` already holds the tow and
resin; it also has `nu23` for 3D cells. `Fixture.fix` is `all`, `x`, `y`
or `z` (no `normal`: every selected face is held on the chosen axes).
`Selector` is one model with `kind` = `hole` | `plane` | `box`. In the
project these are the params keys `load_case` and `lamina` (nested dicts). Selectors are geometric, not face indices,
so they survive re-meshing and rotation. The project file
(`cfrp_app/project.py`) stores them, and undo covers them.

## 6. Steps

Each step lists tasks, acceptance tests and files. Verification for every
step: ruff, the full suite, `tools/check_doc_links.py`, goldens unchanged
unless the step says otherwise, CHANGELOG and this plan's status updated,
screenshots for any UI.

### E1. Load case and benchmark parts

Tasks:
1. `LoadCase`, `Fixture`, `Load`, `Selector`, `MaterialCard` in config and
   schema; validation in plain words ("Load 1 selects nothing: the part has
   no hole 3").
2. `cfrp_core/loads.py`: resolve selectors against a mesh or outline to
   surface patches (hole k = k-th largest inner loop; face = facets within
   5° of a normal and 0.2 mm of a plane; box).
3. Benchmark set in `tests/data/strength/`: open-hole tension plate,
   pin-loaded lug, L-bracket (STL), three-point-bend beam with holes, hook
   (STL), each with its load case; closed-form answers where they exist.
4. GUI: Load Case panel (fixtures and loads as a list, pick a hole or face
   in the 3D view, arrows drawn in the viewer), behind a capability flag.

Acceptance:
- Each benchmark's selectors resolve to the expected patches (area within
  1 %).
- A config with no load case slices byte-identical to today (goldens).
- A project with a load case saves, reloads and undoes.

Files: `config.py`, `loads.py` (new), `cfrp_app/schema.py`,
`cfrp_app/project.py`, `gui/load_case.py` (new), tests.

### E2. Built-in solver (numpy only)

Linear elastic, small strain, on a regular grid built from the part:
pixels (Q4, plane stress) for flat parts, voxels (H8) for STL parts. On a
regular grid every cell shares one element stiffness matrix, so the solve
is matrix-free: preconditioned conjugate gradients with a gather/scatter
product, the approach of the 88-line topology optimisation code
(Andreassen et al. 2011). That is why scipy is not needed.

Tasks:
1. `cfrp_core/fea/grid.py`: rasterise an outline (shapely) or voxelise a
   mesh (trimesh `contains` on cell centres; decimate first above a face
   count, as Unlayered does). Cell size auto from part size, by default so
   the grid has at most 60 k cells; the voxel height is a multiple of the
   layer height.
2. `fea/elements.py`: Q4 and H8 stiffness for isotropic and in-plane
   orthotropic material. Orthotropic through invariants,
   `Ke(θ) = K0 + cos2θ K1 + sin2θ K2 + cos4θ K3 + sin4θ K4`, so a cell's
   fibre angle costs five stored matrices instead of one per cell (on a
   3-axis machine fibres lie in XY, so θ is a rotation about Z).
   As built: the incompatible modes are condensed out per element, and
   condensation is not linear in the stiffness, so the invariant sum does
   not hold. Instead a model is a short list of element matrices (one per
   material and fibre angle; E3 bins angles, e.g. every 2°) and a per-cell
   index and scale; the solver groups cells by matrix.
3. `fea/solve.py`: matrix-free PCG with a Jacobi preconditioner. If a
   benchmark misses the time budget, add a two-level geometric multigrid
   preconditioner (grid coarsened by 2). As built: not needed for the
   benchmarks (section 12); a slender 240 x 25 x 10 mm beam at 1 mm cells
   (60 k cells, 1543 iterations) takes 18 s, so multigrid stays on the
   list for long thin parts.
4. Boundary conditions from E1 patches: fixtures as constrained DOFs,
   surface loads spread by area, pin loads as cosine bearing pressure.
5. Output: displacement, stress tensor per cell, strain energy per cell,
   compliance. Cached by (mesh hash, load case, cell size, material).
6. Runs inside the slicing worker (`cfrp_app/jobs.py`) with progress
   ("Solving: 42 %") and cancel within 1 s.

Acceptance:
- Patch test: uniform stress reproduced to 1e-9.
- Cantilever (2D and 3D): tip deflection within 5 % of Timoshenko beam
  theory at the default cell size.
- Plate with a hole in tension: peak hoop stress within 10 % of the
  finite-width Kt (Heywood), at cell size = hole diameter / 20. (Changed
  from / 10: pixel edges round a hole understate the peak, −13 % at
  hole / 10, −9 % at / 16, −7 % at / 20; see section 8.)
- 60 k cells solve in under 15 s on the dev laptop; cancel stops it within
  1 s.
- No import of Qt or scipy (`test_core_isolation.py` extended).

Files: `cfrp_core/fea/` (new: `__init__.py`, `grid.py`, `elements.py`,
`solve.py`), `cfrp_app/jobs.py`, tests.

### E3. Strength check of a trajectory (baseline first)

Built before the new pattern, so every later step is measured against the
existing patterns at equal fibre length.

Tasks:
1. `fea/fibre_map.py`: map the trajectory to the grid; per cell the fibre
   direction (mean of the doubled angles of the segments inside) and fibre
   volume fraction (tow cross-section × length / cell volume). Cells with
   no fibre get resin only.
2. Orthotropic re-analysis with E2 (invariant stiffness from E2.2), using
   `MaterialCard`.
3. Failure index per cell: Tsai–Wu (default) and max stress; predicted
   failure load = applied load / largest index.
4. Report section "Strength" (`report.py`): compliance, largest failure
   index and where, predicted failure load, fibre length. With
   `measured=False` it says "typical material values: measure them with
   the specimen library".
5. `tools/strength_benchmark.py`: every benchmark × every existing pattern,
   fibre length matched within 5 % through the track gap; writes a table.
   That table is the baseline in section 12.
6. GUI: overlay in the 3D view (failure index or principal stress per
   layer), colours from the design tokens.

Acceptance:
- A unidirectional coupon loaded along the fibre gives E1 within 3 %
  (rule of mixtures); across it, E2 within 3 %.
- Baseline table produced and recorded in section 12.
- Report text shown and tested; G-code unchanged.

Files: `fea/fibre_map.py`, `fea/failure.py` (new), `report.py`,
`tools/strength_benchmark.py`, the `gui/` overlay, tests.

### E4. Stress field per slice

Tasks:
1. `cfrp_core/field.py`: per slice, sample the stress tensor at the slice
   plane (trilinear), keep the in-plane part (σxx, σyy, τxy), and take the
   direction of the largest tensile principal stress (or the largest by
   magnitude, as a setting) and its value.
2. Smooth the direction field as doubled-angle vectors (a direction has no
   sign), weighted by magnitude.
3. Near the outline and holes, blend to the boundary tangent over one track
   gap, so paths follow edges where stress is low.
4. Find degenerate points (both principal stresses nearly equal) and mark
   them; E5 splits cells there.
5. Out-of-plane share per slice: strain energy of σzz, τxz and τyz over the
   total. Above 30 % a warning: "The load here runs through the layers,
   which the fibre cannot carry on a 3-axis printer. Try another
   orientation (E7)."

Acceptance:
- Plate in uniaxial tension: field within 1° of the load axis away from
  the hole.
- Plate with a hole: field bends round the hole as in Kirsch's solution
  (angle error under 5° at r = 1.5 a).
- Lug: degenerate point found within two cells of the reference solution.

Files: `field.py` (new), tests.

### E5. Load Path pattern

Following Chen et al. 2021: smooth the direction field, solve for a scalar
field whose gradient is perpendicular to it (least squares, solved with
E2's PCG), and lay fibre runs along its isocurves. Isocurves never cross,
and their spacing comes from the field's values, so density can follow
stress. Evenly spaced streamlines (Jobard and Lefer 1997) are the fallback
where the scalar field fits badly.

Tasks:
1. `geometry/load_path.py`: scalar field per slice region; spacing between
   isocurves in [gap, k × gap], denser where stress is higher (k is a
   setting; default 1 = even spacing).
2. Split the region into cells at degenerate points and where the fit
   residual is high; inside a cell the isocurves are runs joined at their
   ends like the zigzag (reuse the `serpentine` run joining, U-turns at
   r_min).
3. Join cells into one stroke: order by a minimum spanning tree over cell
   adjacency, connectors on the part (reuse `_corridor_route` /
   `_Roadmap`), never over a hole.
4. r_min in the three places: fillet in `load_path.py`,
   `enforce_min_radius`, the curvature audit; with Strict Bend Radius,
   `StrictBends.repair` and `strict_climb` in the layer loop.
5. Register `LOAD_PATH = "Load Path (Stress-Aligned)"` in `InfillPattern`
   and `capabilities.py` ("Set a load case first" while there is none);
   schema label "Along the load". In `layers/stl.py` and `layers/flat.py`
   fall back to today's pattern per layer when it does not fit, with a
   note in `_FALLBACK_NOTES`.
6. Hole wraps: keep Wrap Holes from `recipe.py`, and turn it on for a hole
   whose stress concentration is above a threshold.

Acceptance:
- Property test (random outlines and random load cases, like
  `test_property_fibre.py`): the fibre rules hold (no fibre over a hole,
  fibre on the part, Z never drops, well-formed trajectory, r_min held);
  plus a strict variant with the checks of `test_strict_phase43.py`.
- Strength (E3 tool): on at least 3 of the 5 benchmarks, compliance at
  least 15 % lower and predicted failure load at least 20 % higher than the
  best existing pattern at equal fibre length (within 5 %); more than 5 %
  worse on none.
- Open-hole plate and lug printed and tensile-tested through the specimen
  library flow; results go in section 12 (the user's test, not CI).

Files: `geometry/load_path.py` (new), `config.py`, `capabilities.py`,
`layers/stl.py`, `layers/flat.py`, `cfrp_app/schema.py`, tests.

### E6. Stack plan from the stress

Tasks:
1. Per layer, choose from the field: Load Path where in-plane stress is
   high and one direction dominates; ±45° Diagonal Hatch where shear
   dominates (|σ1| ≈ |σ2| with opposite signs); today's pattern in
   low-stress layers.
2. Setting "Load path layers": every layer, every second, or auto (from the
   field). Seams stay staggered as today.
3. Curved shells from E8 alternate by 90° under the top (Unlayered's rule).

Acceptance: on the benchmarks the auto stack is at most 3 % below
all-Load-Path in failure load, with no more fibre.

Files: `layers/planning.py`, `layers/stl.py`, tests.

### E7. Orientation for strength

On a 3-axis printer the fibre lies in XY, so the best orientation puts the
load in the plane of the layers.

Tasks:
1. Candidate orientations: the 6 axis-aligned ones, the largest flat faces
   down, and the plane of the largest principal stresses.
2. For each, a coarse E2 solve (cell size × 2) and a score: in-plane share
   of strain energy first, then printability (bed contact area,
   unsupported area, number of islands, height).
3. Suggest the best with its numbers ("In this orientation 91 % of the load
   is in the layers; as placed, 42 %"). The user applies it, and the load
   case rotates with the part. It is never applied automatically.

Acceptance: the L-bracket and the hook get the orientation an engineer
would pick (written into the test before it is run); the suggestion takes
under 20 s.

Files: `cfrp_core/orient.py` (new), a GUI button, tests.

### E8. Curved top fibre layers (from Unlayered)

Tasks:
1. Find gently sloped tops per island (max angle 12°, max height 5 mm, both
   settings).
2. Nozzle clearance check: the hotend as a pyramid capped by a sphere at
   the tip (dimensions in `machine.py`). A curved layer is accepted only
   if nothing printed comes inside the clearance; otherwise the top stays
   flat, with the reason in the report.
3. Curved fibre layers: the top shell layers follow the surface, each
   offset down by the layer height; the flat layers below are Z-contoured
   to meet the lowest curved layer.
4. Curved paths never step; the fibre runs up and down hill within a layer.

**Needs decision D1 first:** today validation and the property tests
expect Z never to drop, and a curved layer drops Z within the layer.

Acceptance: a dome-topped plate and a gently curved shell slice with
curved tops; the clearance check refuses a steep case with a reason; the
strength check (E3) shows the curved shell stiffer in bending than the
stepped one.

Files: `layers/curved.py` (new), `machine.py`, `validation.py`, tests.

### E9. Speed and island plan

Tasks:
1. Build layers in parallel (worker pool in the slicing job), then join
   them in order in one pass; cache identical slices.
2. Island plan across the height: track islands from slice to slice (merge
   and split events) and plan bridges once, weighted by unsupported span,
   instead of per layer.

Acceptance: the hook STL slices at least 2× faster on 4 cores with
byte-identical output; goldens unchanged.

Files: `layers/stl.py`, `layers/islands.py`, `cfrp_app/jobs.py`, tests.

## 7. Order and checkpoints

| Order | Steps | Checkpoint |
|---|---|---|
| 1 | E1, E2 | Solver passes its closed-form tests; report to the user |
| 2 | E3 | Baseline table of the existing patterns on the benchmarks; report |
| 3 | E4, E5 | Load Path beats the baseline (E5 acceptance); report, then print the open-hole plate and the lug |
| 4 | E6, E7 | Stack plan and orientation; report |
| 5 | E8 | Only after decision D1 |
| 6 | E9 | When slicing time matters |

## 8. Risks

| Risk | Impact | Mitigation |
|---|---|---|
| Voxel staircase lowers stress accuracy at curved edges | Med | The field is used for directions, which are less sensitive than peak values; finer cells near holes in 2D; acceptance tests at stated cell sizes. Measured in E2: cell-centre peaks at a hole are 13 % low at hole / 10 and 7 % low at hole / 20, and extrapolating to the edge does not help (the stair step disturbs the first cells). E3's failure index must use cells of hole / 20 or finer near holes, or a Kt correction, and say which |
| PCG slow on thin, long parts | Med | Multigrid preconditioner (E2.3); coarse solves for orientation |
| Isotropic stress directions differ from those in the fibre-reinforced part | Med | E3 re-analysis shows the difference; optional second pass recomputes the field from the orthotropic result |
| Degenerate points break the one stroke | High | Cells and connectors (E5.2–3); per-layer fallback to today's patterns, with a note |
| Typical material values mislead | Med | `measured=False` printed with every strength number; the specimen library measures them |
| Load cases are hard to enter | Med | Selectors by hole and face; benchmark presets as examples |

## 9. Decisions needed

- **D1 (before E8):** may Z drop within a curved top layer, only above
  material already printed and within the nozzle clearance check? Today
  validation and the property tests assume Z never drops.
- **D2 (before E3):** ship typical material values as defaults, or show
  strength numbers only with a measured material card?

## 10. Considered and left out

- **Cut planes and tilted chunks (Unlayered's multiplanar and virtual
  5-axis):** chunks are printed one after another with lifts between them,
  which is travel. Revisit only with a fibre cutter.
- **Curved layers through the whole part (S³-Slicer, Reinforced FDM):**
  need a multi-axis printer.
- **Topology optimisation:** changes the user's outline; out of scope.
- **scipy as a dependency:** not needed for a regular-grid solver; add it
  only if an unstructured mesh is ever needed.

## 11. Tests added

- `tests/test_fea_*.py`: patch test, 2D and 3D cantilever, plate with a
  hole, coupon E1 and E2, cancel.
- `tests/test_field.py`, `tests/test_load_path.py`, and a property test for
  Load Path on random outlines and load cases (plus a strict variant).
- `tests/test_strength_benchmark.py` (marked slow): the E5 acceptance
  numbers.
- Goldens untouched; `test_core_isolation.py` covers `fea/`, `field.py`
  and `load_path.py`.

## 12. Results

### E2 solver (2026-12-08, dev laptop, `tests/test_fea_solver.py`)

| Check | Result |
|---|---|
| Patch test, 2D and 3D | Uniform stress exact to 1e-9 |
| Cantilever 100 x 10 mm, 2D, cells 2 / 1 / 0.5 mm | Tip −0.27 / −0.21 / −0.19 % from Timoshenko |
| Cantilever 100 x 10 x 10 mm, 3D, cells 2 / 1 mm | Tip −0.89 / −0.76 % |
| Open-hole plate (d = 8 mm), peak σxx vs Heywood 54.4 MPa | 47.5 (d/10), 49.4 (d/16), 50.4 (d/20) MPa |
| Cancel | Within 1 s |

Benchmarks at the default grid (about 60 k cells):

| Part | Grid | Cells | Iterations | Solve |
|---|---|---|---|---|
| Open-hole tension plate | 2D, 0.25 mm | 56.8 k | 1381 | 3.3 s |
| Pin-loaded lug | 2D, 0.2 mm | 51.9 k | 1389 | 3.0 s |
| Three-point bend beam | 2D, 0.3 mm | 50.7 k | 3010 | 6.7 s |
| L-bracket | 3D, 0.85 x 0.85 x 0.5 mm | 54.9 k | 815 | 9.1 s |
| Hook | 3D, 0.7 x 0.7 x 0.5 mm | 56.0 k | 1100 | 12.7 s |

(Still to fill in: the E3 baseline table, the E5 Load Path table,
physical test results.)

## Sources

- Chen et al. 2021, Field-based toolpath generation for 3D printing
  continuous fibre reinforced thermoplastic composites, Additive
  Manufacturing 49, 102470: https://arxiv.org/abs/2112.12057
- Fang et al. 2020, Reinforced FDM: multi-axis filament alignment with
  controlled anisotropic strength, ACM TOG 39(6), SIGGRAPH Asia 2020,
  doi 10.1145/3414685.3417834: https://guoxinfang.github.io/ReinforcedFDM
- Chen et al. 2023 preprint, spatial printing with continuous fibre:
  curved slicing guided by principal stress lines:
  https://arxiv.org/abs/2311.17265
- Jobard and Lefer 1997, Creating evenly-spaced streamlines of arbitrary
  density, Visualization in Scientific Computing '97, pp. 45–55,
  doi 10.1007/978-3-7091-6876-9_5
- Andreassen, Clausen, Schevenels, Lazarov and Sigmund 2011, Efficient
  topology optimization in MATLAB using 88 lines of code, Struct.
  Multidisc. Optim. 43, 1–16, doi 10.1007/s00158-010-0594-7
- Unlayered Slicer 0.1.9 (OrcaSlicer fork, AGPL-3.0): changelog and
  settings text, read from the local install (no source code used)
