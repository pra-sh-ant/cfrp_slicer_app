# Plan: test specimen library

Status: in progress (started 2026-12-02). Owner: Prashant.
Done so far: the fast path (section 13, `tools/make_specimen_bed_stl.py`)
and step S1 (section 12). Findings from the first slices: section 15.

Place in the roadmap: this brings forward the test coupons of Phase 55 A
and the coupon IDs of Phase 56 in `UPGRADE_PLAN_50-56.md`, for the
Materials Letters prints. It does not depend on Phases 50 to 54. Its steps
are named S1 to S5 so they do not clash with that plan's phase numbers.

## 1. Goal

Pick a test standard and a specimen from a library, say how many and at which
fibre levels, and get print-ready G-code for a whole bed of specimens in one
continuous stroke, plus a label sheet and the yarn length inside every
specimen (needed for fibre volume fraction). Every file and specimen gets a
name that can be traced from the G-code to the test result.

Non-goals: new path patterns, tabs printed in place, notched specimens
(Iosipescu, V-notch), anything that cuts the fibre.

## 2. What the code already gives us

| Need | Existing code | Use |
|---|---|---|
| Rectangle part, layup per layer, zigzag at a chosen gap | `GeometryConfig(shape="Square/Rectangle")`, `layup_deg`, `infill_type="Oriented Serpentine"`, `track_gap_mm` | One specimen = one ProcessConfig |
| Several pieces in one stroke | `layers/islands.multi_island_layer`, `flag_bridges` (used by STL Import with `stl_islands="all"`) | A bed of specimens in one stroke; bridges between them are the loops cut afterwards |
| Library of named things in a user folder | `profiles.py` (`~/.cfrp_slicer/profiles/<kind>/<name>.json`) | Same pattern for user specimen templates |
| Separate G-code files that never change part slicing | `calibration.py`, `tools/make_calibration.py`, GUI *Tools > Generate Calibration* | Same pattern for the specimen generator, CLI tool and menu |
| Labelled G-code bands | `trajectory` `comment` key, writer support | Comment each specimen's start in the G-code |
| Bed size | `machine.py`, `data/machine_profiles/default.json` (180 x 220 mm) | Layout check. The CFRP printer's bed is 180 x 180 mm (confirmed 2026-12-02): the specimen tools default to it |

## 3. Rules from CLAUDE.md that shape the design

1. One continuous stroke per job. A bed of specimens is one stroke with
   bridges between them, never travel moves.
2. Min bend radius. This is the hard one, see section 4.
3. Trajectory shape unchanged. Per-specimen data (ID, yarn length) goes in the
   report and a CSV, not new required trajectory keys. An optional
   `specimen` key on points is allowed only if `trajectory.TrajectoryPoint`
   and `check_trajectory` are updated together.
4. `cfrp_core` stays free of Qt. Library, layout and naming live in the core;
   the GUI only calls them.
5. Golden outputs must not change. Everything here is a new entry point; no
   existing shape or default changes.

## 4. The bend-radius problem for dense specimens

A zigzag U-turn between neighbouring lines has radius = gap / 2 (UPGRADE_PLAN
section 2). For the Materials Letters plates the gaps are 1.20 and 0.60 mm, so
the turns are 0.60 and 0.30 mm, far below r_min (3 mm by default).

Options:

| Option | What happens | Fibre volume fraction | Verdict |
|---|---|---|---|
| A. Tight turns at the specimen edge, `strict_bend_radius` off | Lines at the true gap; turns slowed and reported (today's behaviour with Strict off) | As designed, uniform in every layer | Use. Report turn radius in the paper's methods |
| B. `zigzag_respect_radius` | Lines 2 x r_min apart, shifted one gap per layer at the same angle | Not uniform per layer; a [0/90/0/90/0] stack never fills | Reject for specimens |
| C. Omega turns outside the specimen | Turns bulge into a margin cut off later | As designed | Reject: no saw, and every line end would need cutting |

Decision: option A (r_min 3 mm; tight edge turns have printed cleanly
before, confirmed 2026-12-02), plus a **gauge zone** per template. Turns
tighter than r_min are accepted outside the gauge zone and counted; inside
it they are an error. Example: a D7264 bar's gauge zone is the 51.2 mm
span; 0 degree plies turn at the ends (outside, accepted); 90 degree plies
turn along the long edges (inside the span length), so the flexure template
marks long edges as an accepted turn band of width gap/2 and reports the
count. The report states for each job: number of sub-r_min turns, where,
and the smallest radius.

**Outline pad (found 2026-12-02, section 15).** Oriented Serpentine keeps
its line ends `max(r_min, gap)` inside the outline. A part normally fills
that band with edge rings, but a specimen must not (rings would put fibre
along the edges of a 90 degree ply). So the outline handed to the slicer is
the nominal outline grown by `pad = max(r_min, gap) - gap/2` per side; the
laid fibre then lands on the nominal outline to within +-gap/2.
`specimens.serpentine_pad()` is the one place this is computed.

## 5. Data model

New package `src/cfrp_core/specimens/`:

```
specimens/
  __init__.py        public API
  templates.py       SpecimenTemplate model, load/list/save (bundled + user folder)
  sizes.py           safe evaluation of size rules ("6*t")
  naming.py          IDs, file names, parsing
  build.py           job -> ProcessConfig -> SliceResult + CSV row
  layout.py          place N specimens on the bed, randomised, with gaps   (S2)
  report.py          per-specimen yarn length, nominal Vf, bed map SVG     (S2)
  data/*.json        bundled templates (section 6)
```

```python
class SpecimenTemplate(BaseModel):          # frozen, extra="forbid"
    id: str                                 # "D7264-FLEX-32"
    standard: str                           # "ASTM D7264/D7264M"
    edition_checked: str                    # "D7264/D7264M-15 (preview)"; who checked, when
    title: str                              # "Flexure bar, 3-point, span 32:1"
    test: Literal["flexure", "short_beam", "tensile", "dielectric", "water", "custom"]
    outline: Literal["rect", "disc"]
    # Fixed size, or a rule in terms of thickness t (None = use fixed value):
    length_mm: float | None
    width_mm: float | None
    length_rule: str | None                 # "6*t" (D2344), "1.2*32*t" (D7264 span 32:1 + 20%)
    width_rule: str | None                  # "2*t"
    thickness_range_mm: tuple[float, float] | None   # D2344: (2, 6)
    default_layup: tuple[float, ...]        # (0, 90, 0, 90, 0)
    fibre_axis: Literal["length", "width"]  # 0 degrees runs along this
    gauge_zone: GaugeZone                   # rect inset or centred disc; turns forbidden inside
    turn_band_mm: float = 0.0               # accepted turn band along edges inside gauge length
    notes: tuple[str, ...] = ()             # e.g. "Tabs bonded after printing"
    source_url: str | None = None
```

Size rules are evaluated with a tiny safe parser (numbers, `t`, `+ - * /`,
brackets), never `eval`.

```python
class LevelSpec(BaseModel):                 # one fibre level in a job
    code: str                               # "L", "H", "N" (one letter, A-Z)
    track_gap_mm: float                     # 1.20, 0.60
    layup: tuple[float, ...] | None = None  # None = template default

class SpecimenJob(BaseModel):
    project: str                            # "ML01" (Materials Letters paper 1)
    template_id: str
    thickness_mm: float                     # nominal, drives rules + layers
    layer_height_mm: float                  # layers = round(thickness / layer_height)
    levels: tuple[LevelSpec, ...]
    count_per_level: int
    spare_per_level: int = 0
    gap_between_mm: float = 5.0
    randomise: bool = True
    seed: int = 0                           # stored in the report so the layout can be rebuilt
    bed_margin_mm: float = 10.0             # kept clear round the bed's edge
    date: date | None = None                # job name date; None = today
    fibre_tex: float | None = None          # dry yarn, g/km   } for the nominal Vf;
    fibre_density_g_cm3: float | None = None  #                 } blank without both
```

Fibre and resin, kinematics and machine come from the usual material and
machine profiles, so a job never duplicates them.

## 6. Bundled templates (version 1)

Values checked against publisher preview copies on 2026-12-02. Keep
`edition_checked` honest and re-check against the full standard.

| ID | Standard | Size | Notes |
|---|---|---|---|
| D7264-FLEX-32 | ASTM D7264/D7264M | width 13 mm, span 32 t, length 1.2 x span | Standard t is 4 mm; speed scaled to keep strain rate (1.0 mm/min at 4 mm) |
| D2344-SBS | ASTM D2344/D2344M | length 6 t, width 2 t, span 4 t | Thickness 2 to 6 mm; a 1.6 mm plate is below range: template warns |
| D3039-T-0 | ASTM D3039/D3039M | 15 x 250 x 1.0 mm, tabs 56 mm | 250 mm does not fit a 180 mm bed: template refuses unless a "short" variant is chosen and labelled non-standard |
| D3039-T-90 | ASTM D3039/D3039M | 25 x 175 x 2.0 mm, tabs 25 mm | Fits the 220 mm axis only; on a 180 x 180 bed it does not fit |
| D3039-T-BAL | ASTM D3039/D3039M | 25 x 250 x 2.5 mm, emery cloth | Same length problem as 0 degrees |
| D150-DIEL-50 | ASTM D150 | 50 x 50 mm square | Gauge zone: centred 30 mm disc (electrode) plus 2 t margin |
| D570-WATER-BAR | ASTM D570 | 76.2 x 25.4 mm | Or a 50.8 mm disc variant |
| LAB-P2-165 | Lab template | 165 mm bar | Your P2 bars; rename to match the P2 paper's exact geometry |

Tabs: never printed; the template only reports tab length so the gauge zone
excludes it.

Bundled in S1: the first seven. LAB-P2-165 is not bundled: its width and
thickness are not written down here; save it as a user template
(`save_template`) once the P2 geometry is confirmed. D3039-T-BAL's gauge
zone assumes 56 mm grips (as for 0 degrees); its note says so.

## 7. Naming convention

Three levels of name, all built and parsed by `naming.py`:

1. **Specimen ID** (written on the part, short): `<LEVEL>-<TYPE><n>`, for
   example `H-B3`. TYPE letters: B flexure bar, S short-beam, T tensile,
   C dielectric coupon, W water. n starts at 1 per level and type.
2. **Trace ID** (CSV, data files): `<PROJECT>-<LEVEL>-<TYPE><n>`, for example
   `ML01-H-B3`. Test machine exports are named `<TraceID>_<test>.csv`
   (`ML01-H-B3_flex.csv`, `ML01-L-C2_dry.csv`, `ML01-L-C2_wet.csv`).
3. **Job file name**:
   `<PROJECT>_<YYYYMMDD>_<TEMPLATE>_<LEVELS>_t<thick>_h<layer>_<layup>_n<total>.gcode`,
   for example `ML01_20261202_D7264-FLEX-32_L1.20-H0.60_t1.60_h0.32_0-90-0-90-0_n14.gcode`.
   Only `[A-Za-z0-9._-]`; layup angles joined with `-`, negatives as `m45`.

`parse_job_name()` recovers every field, and a round-trip test proves it.

## 8. Layout and stroke

1. `layout.py` places specimens in rows on the bed (bed size and margin from
   the machine profile), `gap_between_mm` apart, with the fibre axis along
   the template's direction. With `randomise`, the level of each slot is
   shuffled with `seed`. Refuse with a plain message if they do not fit and
   say how many do. Slots are sized with the outline pad (section 4).
2. `build.py` turns the layout into one stroke per layer with
   `multi_island_layer`. Each island needs its own track gap when levels are
   mixed; `island_path` takes one `spacing` today. Change: let
   `multi_island_layer` accept a per-island spacing list (default None keeps
   today's behaviour, golden tests unchanged).
3. Fallback if per-island spacing is not ready: one level per job (layout
   still randomised within the level). The report says so.
4. Each specimen's first point gets a G-code comment
   `; SPECIMEN ML01-H-B3 START`, and bridges are flagged as today.
5. Then the normal pipeline steps: speed plan, `fit_trajectory_to_bed` (must
   not move a laid-out bed; check and refuse instead), G-code, validation.
6. Fix the connector between serpentine islands first (section 15, finding 2).

## 9. Report and files written

For each job, next to the G-code:

- `<job>_specimens.csv`: Trace ID, template, level, slot, x and y of the
  centre, layers, gap, yarn length inside the outline (m), nominal Vf =
  yarn length x fibre area / outline volume, sub-r_min turns (count, smallest
  radius), gauge-zone violations.
- `<job>_bedmap.svg`: the bed with outlines and IDs, to print and lay under
  the build plate or tape to the printer for labelling.
- `<job>_report.txt`: template, standard and edition checked, settings,
  seed, notes and warnings in plain language.

Yarn length per specimen = sum of trajectory segment lengths whose midpoint
lies inside that specimen's outline grown by one track gap (bridges
excluded). Fibre area = yarn tex / fibre density, both given on the job
(`fibre_tex`, `fibre_density_g_cm3`); the material profile's
`fiber_weight_g_per_mm` cannot be used, it is calibrated with resin
(section 15, finding 5). Vf is left blank without them.

## 10. Interfaces

- Core: `make_specimen_job(job, cfg, machine) -> SpecimenResult` (trajectory,
  gcode, rows, svg, report text).
- CLI: `tools/make_specimens.py --job job.json --out DIR`, like
  `tools/make_calibration.py`.
- GUI: *Tools > Test Specimens...* dialog: template list (bundled + user),
  thickness, layer height, levels table (code, gap, layup), count, spares,
  randomise, seed; preview in the existing viewer; *Write files*. A *Save as
  template* button writes a user template to
  `~/.cfrp_slicer/specimens/<id>.json`.
- Project file: a `.cfrpproj` can store the last SpecimenJob (optional key;
  old files load unchanged).

## 11. Tests

1. Templates: every bundled JSON validates; size rules evaluate; D2344 warns
   below 2 mm; D3039 0 degree refuses on a 180 mm bed.
2. Naming: build/parse round trip (hypothesis); illegal characters rejected.
3. Layout: specimens never overlap, all inside bed minus margin; same seed
   gives the same layout; refusal message names how many fit.
4. Stroke: one continuous stroke (reuse the calibration test's check), Z never
   goes down, every specimen's outline is covered, bridges flagged.
5. Gauge zone: no sub-r_min turn inside any gauge zone; turns outside are
   counted in the report.
6. Yarn length: for one rectangle, sum of per-specimen lengths plus bridge
   length equals total trajectory length within 0.1%.
7. Core isolation test passes; golden tests unchanged (no regeneration).
8. Add a quick mode to `tools/validation_sweep.py` covering two templates.

## 12. Steps

| Step | Content | Done when |
|---|---|---|
| S1 (done 2026-12-02) | Templates, naming, single specimen per job via `Square/Rectangle` (padded outline) | CLI writes G-code + CSV for one D7264 bar; tests 1, 2 pass (`tests/test_specimens.py`) |
| S2 (done 2026-12-03) | Serpentine-island connector fix, layout, one level per job, multi-island stroke, report, bed map | 14 bars in one stroke on a 180 x 180 bed with no self-crossing; tests 3 to 6 pass |
| S3 (done 2026-12-03) | Per-island spacing (mixed levels in one job) | L and H bars randomised in one job; golden unchanged |
| S4 (done 2026-12-03) | GUI dialog, user templates, project key | Dialog writes the same files as the CLI |
| S5 (docs done 2026-12-03; standards review open) | CHANGELOG, ARCHITECTURE, SPEC entries; `edition_checked` reviewed against full standards | Docs updated |

S3: `geometry.island_track_gaps` ((x, y, gap) per island) is read only by
`multi_island_layer`; the part's own gap is the widest level's. S4:
`gui/specimens_dialog.py`, *Tools > Test Specimens…*, project key
`specimen_job`. S5: the `edition_checked` of every bundled template still
names the publisher preview or a summary; checking them against the full
standards needs the purchased copies, which this work did not have. Do it
before the paper is submitted and update each template's
`edition_checked`.

## 13a. Beds from the library (S2, 2026-12-03)

A job with `count_per_level` above 1 (or spares) is now a bed, one fibre
level per file:

```
python tools/make_specimens.py --job ml01_flex.json --params my_settings.json --out jobs
```

with `{"project": "ML01", "template_id": "D7264-FLEX-32", "thickness_mm": 1.6,
"layer_height_mm": 0.32, "levels": [{"code": "L", "track_gap_mm": 1.2},
{"code": "H", "track_gap_mm": 0.6}], "count_per_level": 12, "spare_per_level": 2,
"fibre_tex": 158, "fibre_density_g_cm3": 1.44}`. `--params` is a GUI
parameter file (material, speeds, G-code start); without it the defaults
are used. Each level writes the G-code (every specimen's start commented
`; SPECIMEN ML01-H-B3 START`), the CSV (one row per specimen, `role` test or
spare), `_bedmap.svg` (the bed 1:1 with IDs; print at 100 %) and
`_report.txt`.

How: the padded outlines become the boxes of a temporary STL, sliced with
Print All Islands, so the bed uses the same multi-island stroke as STL
parts (with the fixes of finding 2). The slicer must not move the bed to
fit it; if it would, the job is refused.

First numbers (D7264 bar, 1.6 mm, 12 + 2): yarn per bar 3.15 to 3.23 m (L)
and 6.51 to 6.59 m (H); Vf 0.27 and 0.56 at 158 tex / 1.44 g/cm3; 0 turns in
a gauge zone; bridges 0.24 m (L) and 0.93 m (H); about 2 % of the stroke
outside the specimens (start anchor, routes round the slots, climbs).

## 13. Fast path for this week (no core change)

The library will not be ready for the 2 to 4 December prints. A bed of bars
can already be sliced in one stroke:

1. Write the STL with `tools/make_specimen_bed_stl.py`, one per fibre level:

   ```
   python tools/make_specimen_bed_stl.py --track-gap 1.2 --out bars_L.stl
   python tools/make_specimen_bed_stl.py --track-gap 0.6 --out bars_H.stl
   ```

   Defaults: 14 bars of 65 x 13 x 1.6 mm, 5 mm apart, on a 180 x 180 mm bed
   with a 10 mm margin, r_min 3 mm. Each box is drawn larger by the outline
   pad (2.4 mm per side at 1.2 mm gap, 2.7 mm at 0.6 mm), so the fibre lands
   on the 65 x 13 mm outline. Without the pad the bars come out about
   59 x 7 mm (section 15, finding 1).
2. STL Import, `stl_islands = all`, Oriented Serpentine, layup 0, 90, layers
   5, layer height 0.32 mm, the same track gap as the STL (1.20 for L, 0.60
   for H), Min Bend Radius 3 mm, Strict Bend Radius off. Set the machine
   profile to the 180 x 180 mm bed.
3. Check in the viewer that every bar gets a serpentine, and read the
   warnings: curvature (expected: the tight edge turns), island bridges
   (expected: trim after cure) and "path crosses itself" (finding 2: at the
   bar ends, outside the span).
4. Yarn length per specimen: until S2 exists, take total yarn length minus
   bridges and divide by the number of specimens, and say so in the methods.

Consequence: one fibre level per job, so mixing L and H on one bed waits for
S3. The paper should then state that each level was printed as its own job.

## 14. Open questions (answered 2026-12-02)

1. Min bend radius for the aramid yarn: 3 mm. Tight edge turns (option A)
   have printed cleanly before.
2. Bed size of the CFRP printer: 180 x 180 mm. The specimen tools default to
   it; save it as a machine profile for the GUI.
3. Still open: which tests beyond flexure, short-beam and dielectric are
   needed in the next six months (tensile needs a longer bed or a
   non-standard short specimen).
4. Answered by an option (2026-12-03): `pad` "nominal" (default) or
   "fill" per job. Measured (worst layer coverage / laid size): D2344 4 mm
   gap 1.2 84 % 24.1 x 8.1 vs 97 % 30.0 x 9.3; D7264 1.6 mm gap 1.2 91 %
   61.5 x 13.1 vs 99 % 65.1 x 14.3. Still open: which to use for the paper
   (print one bar of each and section it). Short-beam at 2 mm is poor with
   either (41 to 83 %): use a smaller min bend radius or a thicker bar.
5. Open: the width and thickness of the P2 165 mm bar (LAB-P2-165), to
   save it as a template.

## 15. Findings from the first slices (2026-12-02)

Bed of 14 bars, 65 x 13 x 1.6 mm, layup 0/90 x 5 layers at 0.32 mm, gaps
1.20 (L) and 0.60 (H), r_min 3 mm, Strict off, sliced with STL Import and
Print All Islands.

1. **Edge band without fibre.** Without padding, every bar had a band of
   about r_min (3 mm) with no fibre all round: 52 % of each bar covered,
   1.93 m of yarn per bar at L against about 3.5 m for a solid bar. Cause:
   `oriented_serpentine` erodes the outline by `max(r_min, gap)` before
   placing lines (`geometry/serpentine.py`), and separate islands get no edge
   rings. With the pad of section 4, coverage of the nominal bar is
   92 to 97 % (L) and 97 to 98 % (H) per layer.
2. **Connector crosses the U-turns.** With several serpentine islands the
   path crosses itself: 0 to 3 times per layer at L, up to 105 times on one
   layer at H, always at a bar end within 0.6 mm of the nominal end (outside
   a flexure span). Cause: after an island, `_exit_route`
   (`layers/islands.py`) retraces the outer track ring towards the next
   island, a ring a Fermat fill has but a serpentine does not, so it runs
   across the serpentine's own end turns. Fix in S2 (the stroke for a bed
   is built on `multi_island_layer`). The property test
   `test_stl_recipe_keeps_the_fibre_rules` already fails on a saved example
   with "a layer crosses itself"; check whether it shares this cause.

   **Fixed in S2 (2026-12-02), `layers/islands.py`.** The real cause was
   three things: (a) `island_path` only offered two of a serpentine's four
   start corners, so the connector to a corner diagonally across ran down
   the bar's end over every U-turn; it now tries all four and takes the
   nearest whose approach crosses neither the bar nor the path laid so far,
   and when none is clear enters along the outer track ring
   (`_enter_along_ring`). (b) `_next_island` no longer picks the nearest bar
   when the straight way there runs over a bar already filled (a 68 mm
   connector lay across one bar). (c) `_exit_route` tries both ways round
   the ring, and entry and exit follow the ring's own vertices so a retrace
   lies on itself. Result on the 14-bar beds: no crossings outside the
   layer-change ramps on layers 3 to 5; layer 1 keeps one at the start
   anchor and layer 2 one or two tiny ones at a ring corner outside the
   nominal bar. Cost: longer jumps between bars, e.g. 994 mm of bridge on
   the H bed against 354 mm (about 14 mm a jump, trimmed after cure); tune
   the island order when S2 reports per-specimen yarn. Goldens unchanged.
   The property test above still fails: a different cause (recipe with
   45 degree Diagonal Hatch), not this one. Reproduced 2026-12-03: a 40 x 34
   mm plate with one 6 mm hole at (12, 15), STL of 2 slices, 45 degree
   Diagonal Hatch, gap 1.0, r_min 3, Strict Bend Radius on, one edge ring:
   on layer 2 two long straight connectors cross near the hole, (10.0, 7.5)
   to (17.6, 11.8) and (13.0, 6.5) to (5.6, 22.1). Neither is a hatch line,
   so they come from the strict repair or the recipe's joins. Specimens never
   take this path (Strict off). Fix as its own task. A second property test,
   `test_property_recipe_phase44.py::test_layer_recipe_keeps_the_fibre_rules`,
   found another recipe layer that crosses itself (Oriented Serpentine, gap
   1.31, r_min 1, two edge rings) on 2026-12-03; it fails the same way on
   f63d4f8, before any of this work. Both need Strict Bend Radius on,
   which specimens never use.

   **Partly fixed 2026-12-03 (`geometry/laminate.py`).** Cause of both: with
   Strict on, zigzag lines are spaced k gaps apart so their turns keep the
   bend radius, and round holes the blocks of such a zigzag can chain into a
   stroke that crosses itself from one end and not from the other. The
   zigzag's start is now chosen with its own crossings first (then the old
   rules), and on a first layer with no entry point the other end is tried
   too. That fixed the STL case (phase 45 property test passes) and the
   73.8 x 44.3 mm phase 44 case (kept as an `@example`). Still open: a 73.75
   x 38 mm plate, holes d 3 at (14, 30), d 4 at (47, 12), d 3 at (9, 17),
   serpentine gap 1.28125, r_min 1, Strict on, layer 2 at 90 degrees: every
   start crosses (8 from one end, 1 from the other), so the fix has to be in
   how `serpentine._join_runs` chains widely spaced runs round holes. A task
   of its own. A later random run of the phase 45 test found one more with a
   Fermat core (gap 1.16, r_min 2.10, 6 slices, one edge ring, Strict on): the
   strict recipe's crossings are a long tail across all three cores.
8. **Small specimens are not solid** (S5, measured with `coverage_min`,
   r_min 3 mm, worst layer): D2344 short-beam at t 2 mm (12 x 4 mm) 41 %
   (gap 1.2) and 60 % (0.6); at 4 mm 84 / 87 %; at 6 mm 87 / 93 %; D7264 bar
   1.6 mm 91 / 96 %; D150 and D570 93 to 98 %. Cause: after the r_min inset
   a 4 mm wide bar has room for two 0 degree lines, and its 90 degree lines
   are about as long as their own U-turns. The pad trades accuracy across
   the lines (tow edge gap/2 inside) against along them (turns gap/2
   outside); a pad of max(r_min, gap) instead would fill to the outline and
   put the turns a gap outside it. Open decision for Prashant (section 14).
7. **False "Disjointed Z-Seam" at narrow gaps.** The check compared the
   layer start with the point before it, which on a climb is a climb step
   (up to 0.75 mm in XY), so every H bed (gap 0.60) failed. Fixed in S2
   (`validation.py`): a climb's last step may be up to the climb's own step;
   a layer start reached without a climb is still checked against the gap.
3. A bar on the last row gets 5 to 8 % more yarn than the others (the
   stroke's first or last island). Look again once S2 measures yarn per
   specimen.
4. **Layer-change ramps cross the next layer's first tracks** (S1, single
   bar): the validator's "path crosses itself" on a single H bar is the
   climb (`is_transition`) running under the next layer's first lines at
   the bar corner, outside the span. Every ramped part does this; not a
   specimen problem, but it is counted in the same warning as finding 2.
5. **Vf input.** The material profile's `fiber_weight_g_per_mm` (default
   0.55 g / (pi x 39 mm), about 4.5 g/m) gave Vf = 7.6, so it is not the dry
   yarn's linear density. The job takes `fibre_tex` and
   `fibre_density_g_cm3` instead. With 158 tex aramid at 1.44 g/cm3 a
   D7264 bar (t 1.6 mm, 5 layers) comes out at Vf 0.27 (gap 1.20) and 0.56
   (gap 0.60).
6. **S1 numbers** for that bar: 3.13 m (L) and 6.52 m (H) of yarn, 128 and
   268 turns under r_min, all at the bar ends or within the long-edge band,
   0 in the gauge zone. Without the band, more than 40 turns of the 90
   degree plies fall inside the span (tested).

## Sources

- ASTM D7264/D7264M-15 preview: https://cdn.standards.iteh.ai/samples/90947/c209a4f96419480598cc1d484b13662e/ASTM-D7264-D7264M-15.pdf
- ASTM D3039/D3039M-17 preview (Table 2 geometry): https://cdn.standards.iteh.ai/samples/98550/f0588f51192448929f16abe9c05f15f1/ASTM-D3039-D3039M-17.pdf
- ASTM D2344 summary (Instron): https://www.instron.com/en/testing-solutions/astm-standards/astm-d2344/
- ASTM D150-22 preview: https://cdn.standards.iteh.ai/samples/113504/54fedbdafc024ad0ab714a6b1869759a/ASTM-D150-22.pdf
- ASTM D570 summary (Intertek): https://www.intertek.com/polymers-plastics/testlopedia/water-absorption-astm-d570/
