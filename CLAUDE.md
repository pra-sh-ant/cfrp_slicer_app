# cfrp_slicer

Continuous carbon-fiber / UV-cured thermoset slicer. Core library: `src/cfrp_core/` (UI-free). Entry point: `pipeline.slice_part(ProcessConfig)`. Desktop app: `gui/` (PySide6), started by `gui_app.py` / `run.bat`.

Docs index (current vs archive): `docs/README.md`; links checked by `tools/check_doc_links.py` in CI. Read first: `docs/DEEP_DIVE.md` (how slicing works), then `docs/ARCHITECTURE.md`, `docs/SPEC_current.md`. Next work: `docs/UPGRADE_PLAN_43-49.md`, then `docs/UPGRADE_PLAN_50-56.md` (expert review, research part library). Strength-first STL engine (built-in solver, load-path fibre, steps E1-E9): `docs/PLAN_STL_ENGINE.md`. In progress now: `docs/PLAN_SPECIMEN_LIBRARY.md` (test specimens, steps S1-S5; package `cfrp_core/specimens/`). Settings panel layout and open recommendations: `docs/archive/AUDIT_SETTINGS_2026-11.md`. UI and app rebuild (reference study, design contract, UI audit, phases 0-6): `docs/PLAN_REMAKE_2026-12.md`. Knowledge graph: `graphify-out/graph.html` (`/graphify . --update` after larger changes).

## Rules that must not be broken
- One continuous stroke per part: no travel moves, no retraction, no cutting the fiber.
- Min bend radius `r_min` is enforced in three places (fillet in geometry, `enforce_min_radius`, curvature audit in `validation.py`). New path generators must go through all three. With Strict Bend Radius (`strict_bend_radius`, Phase 43) the layer loops also pass every layer path through `StrictBends.repair` (`geometry/strict.py`) and climb with `strict_climb`; new layer loops must do the same.
- Trajectory = `list[dict]` with `x,y,z,dist,v,e_mult,layer,layer_start,is_transition,...`. G-code, validation and viewer all read it; keep its shape.
- `cfrp_core` must not import Qt or any other UI library (`tests/test_core_isolation.py`).
- Kinematics accel/decel scans are intentionally sequential loops; do not vectorise them (changes golden results).
- Golden tests (`tests/golden`): regenerate only deliberately with `python -m tests.golden.regenerate`.

## Layout
`config.py` models, `constraints.py` soft fixes, `geometry/` path generators (`zones.py`: layer recipe pieces), `layers/` layer loops/seams/ramps (`recipe.py`: Edge Rings / Wrap Holes), `kinematics.py` speed planner, `gcode/writer.py`, `validation.py`, `machine.py`, `diw/` + `board.py` structural electronics. `tools/` audits (also run in CI). `src/cfrp_app/` (no Qt): `schema.py` every setting as data, `project.py` + `history.py` the project document with undo and the fibre/ink stage stack; `jobs.py` the slicing service (worker process, cancel; `gui/slice_runner.py`); `presets.py` read-only built-in presets (`preset_data/`) + user copies; `layer_stack.py` height ranges as groups (the Layer Stack editor, `gui/fibre_stack.py`); `text_tables.py` Hold Points / PA Table / hole lists as table rows (`gui/text_table.py`); `gui/design/`: theme tokens, style sheet, theme manager (no colour literals elsewhere in `gui/`).
