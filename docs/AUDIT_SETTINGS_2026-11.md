# Settings and UI audit (November 2026)

Written for the people working on cfrp_slicer: what the audit of the app
and its settings panel found, what was changed on the `wind-turbine-blade`
branch as a result, and what is left as a recommendation.

Companion: the knowledge graph in `graphify-out/` (`graph.html` to browse,
`GRAPH_REPORT.md` for the god nodes, communities and suggested questions).
Rebuild it after larger changes with `/graphify . --update`.

## 1. How the audit was done

- Read `config.py` (every ProcessConfig field), `legacy.py` (the flat
  settings keys), `capabilities.py` (the grey-out rules), `controls_panel.py`
  (94 rows in 10 sections), `main_window.py`, `profiles.py`, `settings_help.py`.
- Counted, for every config field, where the core reads it (outside config,
  legacy, capabilities and hints). A field with no reader is dead.
- Compared the three places that held defaults: the pydantic models, the
  widgets' initial values and `main_window._DEFAULTS` (Reset to Defaults).
- Ran ruff and the full test suite before any change: 295 passed, 1 failed.
- Built the knowledge graph (AST of 165 Python files + the docs).

## 2. Findings

### 2.1 Dead, duplicated or no-effect settings

| Setting | Finding | Done |
|---|---|---|
| `wall_thickness` / `GeometryConfig.wall_thickness_mm` | No reader anywhere in the core; the panel always sent `0.0`. | Removed from the model, the legacy map and the panel. Old files still load (unknown keys are ignored). |
| `stem_top` (panel only) | A second spin box for the same field (`stem_height_mm`): one for shells, one for the Mushroom. | One row, `stem_height`; its label follows the shape ("Height (Z)", "Blade Length", "Stem Top (abs. Z)"). |
| `first_layer_solid` | On flat parts it is exactly `solid_bottom_layers >= 1` (`layers/planning.py` sets `skins[0] = True`, which is what one bottom skin does). Two switches for one thing. | Dropped from the panel; Solid Bottom Layers defaults to 1. Old files with `first_layer_solid: true` load as Solid Bottom Layers = max(value, 1). The core field stays for scripts and the goldens. On STL parts one bottom skin also covers overhang undersides, which First Layer Solid did not. |
| `zigzag_respect_radius` | Everywhere the core reads it as `zigzag_respect_radius or strict_bend_radius`. With Strict Bend Radius on (the default for new projects) it cannot change anything. | Still a setting (older projects with Strict off need it) but the row is hidden while Strict is on instead of greyed. |
| `pump_stall_floor` | Defaults to `v_min`, and "unmeasured" is detected by *equality with v_min*. Change v_min and the floor silently stops being "unmeasured" without anyone measuring it. The docs call it "no real stall protection". | Not changed (behaviour, goldens). Recommendation in §4. |
| `first_layer_min_coverage` | A warning threshold only, default 0 = off. Not a slicing setting. | Kept, moved under Skins as "First Layer Target". |
| `e_const` (legacy override) | Never shown; only the golden cases use it. | Kept (goldens depend on it). |
| `uv` (PWM) vs `uv_irradiance` | Two numbers about the same LED in two different sections. | Now side by side in Machine. |

### 2.2 Defaults lived in three places and disagreed

- `base_radius`: model 10 mm, panel 20 mm.
- `strict_bend_radius`: model off, panel on (deliberate, Phase 43 D1).
- `first_layer_solid`: model off, panel on.
- `main_window._DEFAULTS` lacked 20 keys (all blade, hub, holds, adaptive,
  PA table, STL keys), so **Reset to Defaults left those at whatever they
  were**. Fixed: the panel snapshots its own starting values and `reset()`
  restores them (and clears the STL path and custom outline). `_DEFAULTS` is
  now complete and only used by scripts and tests.

### 2.3 Grouping did not match how settings are used or saved

- `profiles.py` saves a *material* profile as needle, E-mult, density,
  weight, track gap, min radius, layer height, speeds, PA, pump floor, UV
  dose, and a *machine* profile as bed, UV PWM, purge, approach, LED
  irradiance and spot. The panel scattered those over Material, Placement,
  Speed & Flow and G-code Start, and the LED numbers sat under Speed & Flow.
- `v_overhang` lived in "Mushroom Test" but is also the STL overhang speed.
- `min_radius` (a fibre property) sat under Speed & Flow; `layer_height` under
  Material; `track_gap` under Placement.
- 29 rows in Part of which 3 to 12 apply to any one shape; all shown, greyed.
- Three sections were tiny (Placement 4, Mushroom Test 3, G-code Start 4).

### 2.4 Other findings (not changed)

- `tests/test_property_stl_phase45.py::test_stl_recipe_keeps_the_fibre_rules`
  fails on this branch before any change (45° Diagonal Hatch, 1.0 mm gap,
  r_min 3, 2 slices, edge 1). Deselected for the post-change run.
- `docs/SPEC_current.md` §4 still lists "Serpentine: gap = max(gap, 2·r_min)"
  as an automatic adjustment; `constraints.py` no longer changes the gap, it
  only notes it.
- The About dialog said "Phases completed: 0–21" (fixed: now a one-line
  description pointing at CHANGELOG.md).
- Height Ranges, Hold Points, PA Table, Bolt Holes and Drill Holes are small
  text languages typed into one-line boxes. They work and are documented in
  tooltips, but a table editor would remove the parsing errors users hit.
- Untracked G-code files in the repo root (`bis.gcode`, `dome6060.gcode`,
  `domecone.gcode`, `ring base.gcode`, `biswindmill.cfrpproj`): move to a
  samples folder or add to `.gitignore`.
- The graph report lists three import cycles through `cfrp_core/__init__.py`
  (pipeline -> layers -> flat/revolve/islands -> `cfrp_core`), which work only
  because the inner imports are lazy.

## 3. The new settings panel

Eight sections instead of ten; 92 rows instead of 94; rows of other kinds
of part are hidden rather than greyed, so a flat plate shows about 45 rows
and a cylinder about 40. Greying (with the reason as tooltip) is still used
for rows that belong to this part but do not apply to the current pattern or
switch. Sub-settings of a switch that is off (cleaning pause spacing,
adaptive layer step and limit, the old zigzag switch) are hidden until it is on.

| Section | Rows | Shown for |
|---|---|---|
| Part | shape, start X/Y, then the chosen shape's sizes: plate width/height; custom outline, drill-after holes; STL file, scale, cracks, stitching, islands, outer boundary, unsupported span, overhang speed; shell radius, height, seam stagger, adaptive layers; Mushroom disc, Z pull, dwell; blade airfoil and root; hub blades, shaft, screws, disc | per shape |
| Fibre Path | infill pattern, total layers, layup, load direction, tracks per layer, fill solid, fill centre, strict bend radius, fill pockets, edge rings, wrap holes, hole rings, bolt holes, height ranges | laminates (flat, custom, STL) |
| Skins | solid bottom layers (1 = the old First Layer Solid), solid top layers, skin pattern, first layer target | laminates |
| Fibre & Resin | profile row, needle, layer height, track gap, min bend radius, E-multiplier, density, fibre weight, cure dose | all |
| Speed | print speed, min bend speed, accel, decel, pressure advance, PA table, pump-stall floor | all |
| Layer Changes | Z-offset, anchor length, transition angle, seam trim | all |
| Holds & Pauses | hold points, pause by distance / time and their spacing and length | all (collapsed) |
| Machine | profile row, bed X/Y/Z, margin, UV PWM, LED irradiance, LED spot, purge amount/speed, approach speed | all (collapsed) |

Fibre & Resin + Speed are exactly the material profile's keys and Machine is
exactly the machine profile's keys (`test_sections_follow_the_profiles`).

Saved projects and parameter files are unchanged in format: every key the
panel wrote before is still read, and the three legacy keys
(`first_layer_solid`, `stem_top`, `wall_thickness`) are accepted and mapped
rather than reported as "ignored".

## 4. Recommendations not done here

1. **Pump-stall floor**: make "unmeasured" explicit (0 = unmeasured, or a
   checkbox) instead of equality with v_min; the G-code header and the
   validation warning already special-case it.
2. **Print Outer Boundary vs Edge Rings**: on recipe layers one edge ring is
   the boundary; on spiral layers the boundary is a separate wall loop. A
   single "Edge Rings" count with 0 = none would cover both once the spiral
   wall loop is expressed as ring 1. Needs golden regeneration.
3. **Unify the model default for `base_radius`** (10 vs 20 mm). Scripts that
   build `ProcessConfig()` directly get a 10 mm shell; the app gives 20 mm.
4. **Table editors** for Height Ranges and Hold Points (and PA Table).
5. **Docs**: §4 of SPEC_current.md; the knowledge graph report lists the
   modules each doc section should cite.
6. **Fix or quarantine** the failing STL recipe property test.
7. Consider a "Simple / Advanced" toggle: Simple = Part, Fibre Path, Skins and
   the two profile rows; Advanced reveals Speed, Layer Changes, Holds,
   Machine. The row registry already supports hiding by predicate.

## 5. Verification

- `ruff check .` clean.
- GUI, capabilities and profile tests pass (4 new tests: section/profile
  parity, hidden sub-settings, First Layer Solid migration, reset).
- Full suite run after the change with the pre-existing STL property failure
  deselected; result recorded in CHANGELOG.md under "Unreleased".
