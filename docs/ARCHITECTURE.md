# Architecture

Status: **0.2.0** (slicing core at Phase 45 + wind turbine parts: layers
package, per-layer plan with solid skins, layer recipe, strict bend radius,
UV dose cap, blade / hub / kit, holds and pauses; the PySide6 desktop app,
rebuilt in phases 0 to 6 of `docs/PLAN_REMAKE_2026-12.md`, is the only front
end, over the Qt-free application layer `src/cfrp_app/`; see CHANGELOG.md for
the history and `docs/archive/AUDIT_SETTINGS_2026-11.md` for the settings
panel layout).

## 1. Layout

```
src/cfrp_core/            UI-free slicing library (no Qt or other UI imports)
  __init__.py             public API: ProcessConfig, slice_part, from_legacy_dict, ...
  config.py               pydantic v2 models: ProcessConfig + GeometryConfig,
                          MaterialConfig, KinematicsConfig, GcodeConfig;
                          field/model validators = spec §4 hard errors; e_const
  constraints.py          resolve_process_constraints: spec §4 automatic adjustments + notes
  legacy.py               legacy flat sys_config dict -> ProcessConfig
  machine.py              MachineProfile (+ data/machine_profiles/default.json),
                          fit_trajectory_to_bed, check_bounds
  geometry/               _common (fillet, inset rings, resample, blend, dedupe),
                          outlines, archimedean, fermat, serpentine, laminate, revolve,
                          blade (wind turbine blade sections; rings stitched lap by lap),
                          hub (wind turbine hub layout, drilling template),
                          strict (Dubins repairs and joins), zones (layer recipe pieces:
                          edge rings, hole bands, wraps into / out of a hole)
  kinematics.py           speed planner (vectorised; exact accel/decel scans), lru-cached
  layers/                 layer loops, one module per kind of part:
    common.py             KinematicsParams, lead-in anchors, plan_layer, seam trims, append_layer
    planning.py           plan_layers (pattern, fill, spiral direction per layer; solid
                          skins), stl_skins (exposed STL slices), fill track counts
    flat.py               build_flat_laminate (built-in outlines, Custom Outline)
    stl.py                build_stl_laminate (slices, fallbacks, mesh notes and markers)
    islands.py            one stroke over several pieces (STL islands, flat parts split
                          by holes): multi_island_layer, flag_bridges
    auto.py               Auto (Best Fit): candidates per layer, scored on the fibre
                          rules (crossings, holes, tight bends, coverage)
    recipe.py             layer recipe (Phase 44): which hole each layer wraps, the plain
                          layer instead where the recipe's pieces cross, notes
    revolve.py            build_revolve_shell (helical shells, spiral Z; the blade's
                          layers joined along the last lap, _ring_connector; the hub disc)
  trajectory.py           TrajectoryPoint (the point dict's keys) + check_trajectory
  holds.py                hold points (dwell / pause for a cut) and cleaning pauses (UV off, head still)
  turbine.py              wind turbine kit: matching blade / hub disc / nose cone projects,
                          the hub's drilling template and assembly notes
  hints.py                fix_hint: plain-language fix for each check message
  project.py              .cfrpproj: settings + PCB design + ink settings + print mode
  profiles.py             named machine / fibre-resin / ink profiles (user folder)
  library.py              the part library: specimens, calibration coupons, sample parts, the
                          user's parts (~/.cfrp_slicer/parts/*.cfrpproj, part settings only)
  specimens/              test specimen library (docs/PLAN_SPECIMEN_LIBRARY.md): templates.py
                          (standards as data, bundled data/*.json + user folder), sizes.py (safe
                          size rules), naming.py (specimen / trace IDs, job file names),
                          layout.py (slots on the bed), build.py (one specimen: padded
                          Square/Rectangle; a bed: padded boxes as a temporary STL, Print All
                          Islands, per-island gaps via geometry.island_track_gaps; CSV rows,
                          bed map SVG, report)
  specialty.py            Mushroom overhang test (lru-cached, copies returned)
  gcode/writer.py         compile_gcode (Marlin-style, M1995 UV)
  validation.py           validate_trajectory (spec §13)
  pipeline.py             slice_part -> SliceResult
  capabilities.py         which settings / patterns apply to a setup, and why not
  diw/                    DIW structural electronics: design (BoardDesign, footprints,
                          sensors), config (DiwConfig), slicer, validation (DRC), gcode
  board.py                slice_structural_board: fibre laminate + DIW on top
src/cfrp_app/             application layer, no Qt (the GUI is a view of it)
  schema.py               every fibre setting as data: key, label, section, kind, range,
                          default, level (Simple / Advanced / Expert), help
  project.py, history.py  the project document (settings, board, fibre / ink stage stack)
                          with undo and redo as commands
  jobs.py                 the slicing service: a warm spawn worker process, progress
                          messages, cancel by killing the worker, errors as data
  presets.py              read-only built-in presets (preset_data/) + user copies
  layer_stack.py          height ranges as groups (the Layer Stack editor)
  text_tables.py          Hold Points / PA Table / hole lists as table rows
  outline_link.py         one part outline, one source: the board's edge and holes are
                          the part's outline, whichever side the user edited
gui/                      PySide6 app (started by gui_app.py; --smoke-slice for CI)
  main_window.py          the window: workspace bar (shell/), menus, undo, side panels
                          (Ctrl+\), remembered splits, Auto-slice, export
  shell/workspace_bar.py  Prepare / Preview / Board / Test prints, one row of choices
  controls_panel.py       Settings: sections from cfrp_app.schema, levels, search,
                          greyed settings with the reason; preset_picker (also Ink)
  viewer_gl.py            3D view (pyqtgraph GL + shader; toolpath_mesh, range_slider)
  results_panel.py        Preview's side: Summary, Fibre per layer (fibre_chart), G-code,
                          the issue list with fixes
  fibre_stack.py,         Layer stack beside the 3D view: height ranges; the build's
  build_stack.py          print mode and stages
  board/                  structural PCB editor (canvas, inspector, palette, commands,
                          heads: the ink heads editor)
  library_panel.py        Library tab: specimens, coupons, samples, the user's parts
  print_tests_page.py     Test prints: specimens_dialog (SpecimenForm + BedPreview) and
                          calibrate_page
  slice_runner.py         the window's side of cfrp_app.jobs (QTimer polling);
                          slice_task.py is what the worker runs
  a11y.py, announce.py    keyboard (one Tab stop per row of choices), screen-reader
                          announcements
  command_palette.py      Ctrl+K: every menu action and setting; Help > Keyboard shortcuts
  smoke.py                --smoke-slice OUT [PROJECT]: slice without a window (CI, exe)
  design/                 theme tokens, style sheet, theme manager, SVG icons in the
                          theme's colours (the only place with colour literals)
tools/                    audits (CI), doc link check, ui_snapshots (offscreen, every
                          workspace), readme_screenshots (docs/images/, 3D drawn)
packaging/                PyInstaller spec + build_exe.py (--smoke: CI builds the exe and
                          slices the sample with it)
tests/                    pytest + hypothesis; tests/golden = characterization data
```

## 2. Data model

- **Config:** `ProcessConfig` (frozen, hashable). Units in field names
  (`track_gap_mm`, `v_max_mm_s`, `purge_f_mm_min`). Built directly, from a
  nested dict (`build_config`), or from a legacy flat dict
  (`from_legacy_dict`). Invalid input raises `ConfigError(ValueError)` whose
  message is plain language (legacy wording).
- **Machine:** `MachineProfile` JSON; the bundled default is the former
  hard-coded 180 × 220 × 200 mm bed with a 1 mm margin.
- **Trajectory:** still `list[dict]` per point (Phase 1 keeps the shape):
  `x, y, z, dist, v, e_mult, pump_floored, layer_start, is_transition,
  layer, z_layer, cure_dwell` (+ `is_bridge`, `is_anchor`, `hold_s`,
  `hold_cut`, `clean_s`; DIW adds
  `feature, extruding, width, height`). `trajectory.TrajectoryPoint` lists
  them; `check_trajectory` reports missing / unknown keys and bad values
  (used by the property tests).
- **Result:** `SliceResult(config, trajectory, target_shapes, gcode,
  validation, max_z, constraint_notes, info)`. The core never prints or
  calls UI; notes (constraint adjustments, bed auto-positioning) are returned.

## 3. Call graph

```
slice_part(config, machine)
 ├─ constraints.resolve_process_constraints        -> (resolved config, notes)
 ├─ revolve:   layers.build_revolve_shell
 │               geometry.revolve_radius_profile / revolve_cross_section
 │               geometry.archimedean_path | fermat_spiral_path
 │               layers.add_lead_in_anchor (first printed layer)
 │               layers.plan_layer -> kinematics.calculate_trajectory
 │               layers._apply_spiral_z (continuous Z distribution)
 │               seam trim + interpolated transition (no Z ramp)
 ├─ specialty: specialty.specialty_shape -> overhang_test (mushroom)
 ├─ flat:      layers.build_flat_laminate
 │               layers.plan_layers (pattern / solid / direction per layer)
 │               geometry.base_polygon, printable_boundary + laminate_layer
 │                   -> archimedean_path | fermat_spiral_path | oriented_serpentine
 │                      | corner_step_path
 │               layers.recipe.Recipe.layer (Edge Rings, Wrap Holes): zones.recipe_layer
 │                   = edge rings + laminate_layer core + wrap, joined by
 │                   strict.smooth_join (else zones._join along the zones' edges)
 │               layers.add_lead_in_anchor (layer 1), enforce_min_radius_clear,
 │               StrictBends.repair (Strict Bend Radius: geometry.strict),
 │               plan_layer, append_layer (strict_climb when strict)
 ├─ STL:       layers.build_stl_laminate
 │               mesh_slicer.slice_mesh_regions, stl_skins + plan_layers,
 │               _stl_layer_path (pattern fallbacks, islands in one stroke)
 ├─ machine.fit_trajectory_to_bed (+ shift target outlines)
 ├─ holds.place_holds (hold points), holds.place_clean_pauses (cleaning pauses)
 ├─ gcode.compile_gcode
 └─ validation.validate_trajectory -> machine.check_bounds, geometry.dedupe_path
```

GUI: `gui.controls_panel.get_params` -> flat dict -> `gui.slice_runner` ->
`cfrp_app.jobs` (worker process: `gui.slice_task` -> `from_legacy_dict` ->
`slice_part`, or `slice_structural_board`) -> `SliceResult` back as data ->
`gui.results_panel` (issues with `hints.fix_hint`, Summary, Fibre per layer,
G-code) and `gui.viewer_gl`. A setting change while a slice runs cancels it
(the worker is killed and restarted warm).

## 4. Behaviour-preservation notes (Phase 1)

- G-code is byte-identical to the baseline for all 28 golden cases;
  `x, y, z, dist` arrays are bit-identical; `v` and `e_mult` differ by at
  most 4e-15 (numpy `hypot`/`dot` in the vectorised corner limits).
- The accel/decel passes are kept as exact sequential scans: a closed-form
  (cumulative-minimum) version rounds ~1 ulp differently, which flips the
  pump-floor comparison at speeds exactly equal to `v_min` and changed a
  golden validation status. See `kinematics._limit_accel`.
- The pressure-advance look-ahead uses prefix sums + `searchsorted`, with
  near-exact ties re-resolved by the legacy loop.
- A few `ProcessConfig` fields are `int | float` (`min_radius_mm`,
  `layer_height_mm`, `anchor_length_mm`) because the legacy G-code header
  prints them raw ("0" vs "0.0"). Phase 5 normalises number formatting.
- Speed planner: 0.10 s at 100k points (legacy 0.73 s), 0.96 s at 1M.

## 5. Spec/code mismatches

1. **E-constant units.** The spec calls `e_const` "E-units per mm";
   `needle_dia[mm]·layer_h[mm]·E_mult·density[g/mm³] / weight[g/mm]` is
   dimensionless. E-units are calibrated in firmware; the formula works.
3. **Mushroom stem height is absolute**, not relative to the Z-offset (labelled
   clearly in the UI).
4. **Pump floor is unmeasured** (defaults to `v_min`): no real stall protection.
5. **Extrusion per mm scales with v/v_max** (a modelling assumption).

## 6. Known issues

- **Remaining curvature violations** (Rectangle/Circle Fermat, 10-11 points each):
  structural Fermat reversals; validation reports them as a "Curvature" warning.
- **Seam angle drifts** between revolve layers (ring phases are not aligned to a
  fixed angle); the helical connector hides the lift but the seam position moves.
- G-code writer breaks G2/G3 arcs at every layer start flag, so revolve G-code is
  larger than necessary.
- Transition (ramp) points are excluded from the curvature audit; on tiny
  single-track squares they run at `v_min` with R ~1.4 mm < min radius.

## 7. Phase 2 behaviour changes

1. **Spiral Z-ramping** for all revolve shells (sphere, dome, cylinder, tube,
   taper, conical dome). Z increases linearly along each layer's path based
   on cumulative distance, eliminating the discrete Z-step at the seam. The
   old `append_layer` ramp is replaced by interpolated transition points with
   near-zero Z change.
2. **Torus removed.** It was a decorative looping curve with 360
   self-intersections, not a geometric torus.
3. **Conical Dome promoted** from a flat-speed specialty shape to the revolve
   pipeline, with its own radius profile `r = R(1 - progress)`. It now gets
   speed planning, multi-track walls, and spiral Z-ramping.
4. **Default part fixed.** Tracks per layer changed from 10 to 7 so the
   default 135 x 25 mm rectangle slices at startup.
5. **Mushroom stem height labelled** as absolute Z in the UI.

## 7b. Phase 22 — revolve shells as one helical stroke

`build_revolve_shell` collects each layer's min-radius-enforced ring, joins them
with `_helical_connector` (forward lap, smoothstep radius; `_skip_behind` trims
the next ring's head so the connector is short), collapses single-ring layers
into the connector, runs one speed plan over the whole path and assigns Z with
`_spiral_z` (linear in path length over ring + connector). Archimedean ring paths
are cached per cross-section (`_archimedean_cached`). `append_layer` (flat
laminates) now uses a tangent-continuous Hermite ramp.

## 8. Safety net

- `tests/golden/`: 27 reference configs (torus removed); `tests/test_golden.py`
  requires byte-identical G-code and arrays within 1e-9. Regenerate only
  deliberately: `python -m tests.golden.regenerate [NAMES]`.
- `tests/test_kinematics.py`: hypothesis comparison against a verbatim copy
  of the legacy planner (random and tie-heavy grid paths).
- `tests/test_core_isolation.py`: imports every `cfrp_core` module and slices
  with streamlit/plotly/Qt/VTK imports blocked.
- `tests/test_property_fibre.py`: hypothesis-generated outlines (convex shapes,
  plates with holes) x patterns x settings must keep the fibre rules (never
  over a hole, on the part, Z never down, spiral layers without crossings, a
  well-formed trajectory); refusals must be plain ValueErrors. Cases found by
  longer runs are pinned as `@example`s.
- Audits, also run by CI in quick mode (exit 1 on a failure):
  `tools/validation_sweep.py --quick` (shapes x patterns x settings),
  `tools/multilayer_audit.py --quick` (layer-to-layer planning),
  `tools/pcb_audit.py 12` (random structural boards in every print mode).
- `ruff`, CI on `windows-latest` / Python 3.12, `requirements.lock`.

## 9. Phase 38 — layer plan, skins, robustness

- `layers.plan_layers(config, n, skins)` decides each layer's pattern, fill and
  generator index (the index's parity sets a spiral's direction). Solid
  bottom/top skins use the First Layer Pattern. A run of Archimedean /
  Corner-Step layers ends inside-out before a zigzag (or Fermat) layer and
  starts outside-in after one; an odd run between zigzags ends with a Fermat
  layer (noted in `info`). With no skins and one pattern the plan is the old
  one (index = layer), so goldens are unchanged.
- STL skins: `stl_skins` marks a slice when it is within the skin count of the
  first/last slice or more than 20 % of it is uncovered by the next (top) /
  previous (bottom) slices.
- Holes: `stitch_rings(keepouts=...)` moves the lane-change seam off a hole
  (scoring the arrival jump when a seam hint is given), zigzag connectors that
  no single margin ring serves go round on a roadmap of the margin rings
  (`serpentine._Roadmap`) and are never allowed off the part, and
  `enforce_min_radius_clear` keeps the radius smoothing out of holes.
- Validation adds: fibre over a hole, Z going down, a layer climb over a hole
  or off the part (all errors).
