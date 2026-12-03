# Upgrade plan: Phases 50–56

Request (2026-11-16), in short:

1. **Expert review.** Judge the slicer against what a continuous-fibre slicer,
   a DIW electronics slicer and a combined one should and should not have;
   turn the gaps into phases that follow 46–49.
2. **More parts.** Shapes and parts that can be printed, measured and written
   up as a research paper, including parts that look striking on a bench or
   in a figure.

This plan assumes Phases 46–49 (workspaces, tools and curing, reliability,
sensor output) land first or alongside; where a phase here depends on one of
those it says so. Settings-panel findings are in `archive/AUDIT_SETTINGS_2026-11.md`.

## Status

| Phase | Topic | State |
|---|---|---|
| 50 | Tow physics: corner offset, lift-off, volumetric resin | planned |
| 51 | Cure energy and layer interface | planned |
| 52 | Combined parts: hand-off, surface, keep-outs | planned |
| 53 | Electronics: vias, net budgets, sintering, placement | planned |
| 54 | Ply book, spool, multi-part, data export | planned |
| 55 | Research part library | planned |
| 56 | Experiment runner and paper pipeline | planned |

---

## 1. Review: what the slicer has, lacks, and should drop

### 1.1 Continuous fibre

| Has (keep) | Evidence |
|---|---|
| One stroke, no travel; r_min at generation, repair and audit; pump floor in the planner | `pipeline.py`, `geometry/strict.py`, `kinematics.py` |
| Layer recipe (edge rings, hole wraps across two layers), seam stagger, helical Z shells, holds and cuts, cavity map | `layers/recipe.py`, `layers/revolve.py`, `holds.py`, `coverage.py` |
| Checks: fibre over a hole, Z down, climb over void, self-crossing, curvature, seam jump, bed bounds | `validation.py` |

| Lacks | Why it matters | Phase |
|---|---|---|
| Tow tension: no convex-corner inward offset, no concave lift-off warning | The tow is pulled by shear; it cuts corners and lifts off concave bends | 50 |
| Volumetric resin: flow scales with v/v_max and e_const is dimensionless | Profiles do not transfer between speeds; fibre volume fraction is the real target | 50 |
| Cure model: dose cap only; no shadowing, no dose accumulation, no under-cure-before-climb check | Under-cured tow is pressed by the next layer and slips | 51 |
| Inter-layer interface: coverage and overlap exist, nesting vs stacking does not | Consolidation and ILSS depend on it; wind-turbine users ask for it | 51 |
| Ply book export (per layer: angle, pattern, rings, coverage, length, mass) | Composites engineers think in ply books | 54 |
| Unsupported span on Z shells (dome, taper, blade root) | Only a 45° lean note today | 50 |
| Spool length and multi-part projects | Long parts exceed a spool; kits are several parts | 54 |

| Should drop or move | Phase |
|---|---|
| Mushroom overhang test as a *shape*: it is a coupon; move to Tools | 56 |
| Print Outer Boundary vs Edge Rings: one count, boundary = ring 1 | 50 |
| Pump floor "unmeasured if equal to v_min" heuristic: explicit flag | 50 |
| Height Ranges / Hold Points / PA Table as typed mini languages: tables | 46 |

### 1.2 Electronics (DIW)

| Has (keep) | Evidence |
|---|---|
| Dielectric under conductor enforced on a conductive substrate; spread factor; insulation overlap; crossovers with bridge layers; current capacity; keep-outs; clearances | `diw/validation.py` |
| Pneumatic and volumetric dispense, on/off delays, stop-early, prime and retract; per-layer stack with UV cure and drying wait; netlist and DXF import; auto-route; flow coupon | `diw/config.py`, `diw/gcode.py`, `diw/router.py`, `diw/io.py` |

| Lacks | Phase |
|---|---|
| Vias between conductor layers (printed pillar or filled hole) with a DRC rule | 53 |
| Resistance and voltage-drop budget per net (pass/fail), not only per trace | 53 |
| Sintering schedule (thermal or photonic) reaching the header and the report; depends on Phase 47 heaters | 53 |
| Component placement export (centroid file) and a pause-for-placement step | 53 |
| Valve-aware cornering and line-start profile (reuse the fibre planner with a small r_min) | 53 |

Should not grow into a full EDA: DRC and routing stay limited to what the ink
can physically do; the netlist import carries design intent.

### 1.3 Combined parts

| Has (keep) | Evidence |
|---|---|
| Four explicit print modes; forced encapsulation under carbon; resume program without homing; hole marks flowing into the fibre recipe; merged checks | `board.py`, `main_window._show_board` |

| Lacks, in order of risk | Phase |
|---|---|
| Hand-off verification: the head swap trusts the tool offset; no fiducial, touch-off or re-zero step | 52 |
| Ink on the real fibre surface: first dielectric height from tow crown and top-layer sparsity, not the nominal plane | 52 |
| Material-pair check: ink sintering temperature vs resin Tg, solvent inks on under-cured resin | 52 (needs 47) |
| Upper laminate over ink: conductor union as a soft keep-out for climbs and tight bends | 52 |
| Split G-code per machine with a shared origin description | 52 |

The slicer should not auto-choose the mode; the user chooses, the DRC says
what the choice costs.

---

## 2. Limits the plan works within

- The three fibre rules and the trajectory contract stay as they are.
- Golden tests change only in phases that say so (50, 54); every other phase
  must leave them byte-identical.
- No new UI language: new settings go into the row registry with shape /
  predicate visibility, and new checks into `validation.py` or `diw/validation.py`.
- Heaters, IR and tool docks come from Phase 47; Phases 52 and 53 use them
  only when present and degrade to a note otherwise.

---

## 3. Phases

| # | You get | Size |
|---|---|---|
| 50 | Tow physics: corner offset, lift-off warning, volumetric resin, explicit pump floor, one edge-ring count | L |
| 51 | Cure energy map, nesting score, under-cure-before-climb check | M |
| 52 | Combined parts: fiducials and re-zero, surface-aware ink height, material-pair check, keep-outs over ink, split files | L |
| 53 | Electronics: vias, net budgets, sintering steps, placement export, valve-aware corners | L |
| 54 | Ply book, spool, multi-part projects, CSV/JSON data export | M |
| 55 | Research part library: 16 parts with a measurement each | L |
| 56 | Experiment runner: coupon IDs, DOE sweeps, paper figures | M |

### Phase 50: Tow physics

**Goal.** The planned path is the path the tow takes under tension.

| Setting | What it does |
|---|---|
| Corner Pull-in (0–1 × r_min) | Convex corners are offset inward by this fraction of the bend radius before filleting, so the tensioned tow lands on the outline. |
| Lift-off Check | Concave bends where the tow's chord leaves the laid surface by more than a tow thickness are reported, with the layer and position. |
| Fibre Volume Fraction (%) and Bead Cross-section | Resin per mm = bead area × (1 − Vf); the planner's speed term becomes a pressure correction only. `e_const` stays as an override for old files. |
| Pump floor | 0 = unmeasured (explicit); the equality heuristic goes. |
| Edge Rings | Absorbs Print Outer Boundary: ring 1 is the wall loop on spiral layers. |

**Checks.** Unsupported span per ring on Z shells (dome, taper, blade root)
with the same span setting STL uses. **Goldens:** regenerated once, with the
volumetric default chosen to reproduce today's resin amount at v_max.

**Done when.** The tensile coupon (Phase 55, P1) prints to its outline within
one track gap at the corners; curvature warnings on the blade root do not rise.

### Phase 51: Cure energy and layer interface

**Goal.** Every point of tow knows how much UV it received and what it sits on.

- Cure energy map: dose per point from irradiance, spot, speed, passes of the
  LED over neighbouring tracks (spot overlap) and shadowing under the nozzle.
  Shown in the 3D view as a colour mode; a layer whose climb lands on tow
  under the dose gets a warning.
- Nesting score: for each layer, the share of track length that sits on a
  track below (stacked) versus in the gap between two (nested). Setting
  **Layer Shift** (0, ½ gap, alternate) on spirals and zigzags.
- Report rows: minimum dose, share under dose, nesting share.

**Done when.** The short-beam coupon (P4) printed stacked and nested shows a
measurable ILSS difference and the report predicts the sign of it.

### Phase 52: Combined parts

**Goal.** The ink lands where the fibre is, and the fibre over the ink does
not crack it.

- Fiducials: two ink dots and two fibre marks at known offsets, printed before
  and after the hand-off; the pause message says what to probe. Tool offset
  is checked against the machine profile's probe result when Phase 49 reports
  one, else the operator confirms.
- Surface-aware ink height: the first dielectric layer height comes from the
  top layer's coverage map (sparse top = taller first layer) and the tow
  crown (track gap vs bead width); the note says the number.
- Material pair: `MaterialConfig` gains resin Tg and full-cure dose; ink
  presets gain sinter temperature and solvent flag; the DRC fails a sinter
  above Tg and warns on solvent ink over a resin under full dose.
- Keep-outs over ink: the conductor union (grown by the bridge margin) is a
  soft keep-out for upper-laminate climbs, tight bends and seam trims (the
  hole machinery already does this).
- Split output: one file per machine when the machine profile says the heads
  are on different controllers; a shared origin block in both headers.

**Done when.** The structural PCB coupon (P9) survives the upper laminate
with no open net, and the embedded strain gauge (P10) reads.

### Phase 53: Electronics

- **Vias:** a via element (position, from level, to level, diameter); printed
  as a pillar of conductor through the insulation with a bridge-style margin;
  DRC: via spacing, via-to-edge, via under a pad only if intended.
- **Net budgets:** per net, maximum resistance and current; the report gives
  resistance, drop at current, and pass/fail.
- **Sintering:** stack step kinds grow by `sinter` (temperature, time, or
  off-machine note); reaches the header, the timeline (Phase 47) and the report.
- **Placement:** centroid export (ref, x, y, rotation, side) and a
  pause-for-placement step before encapsulation.
- **Valve-aware corners:** the fibre planner with r_min = bead radius and the
  valve delays as pressure advance, so corners do not blob.

### Phase 54: Ply book, spool, multi-part, export

- Ply book: one row per layer (angle, pattern, rings, wraps, solid, coverage,
  length, mass, time, notes) in the dashboard and as CSV.
- Spool: material profile gains spool length; a part over it gets a
  suggested hold-and-cut height.
- Multi-part projects: a project may hold several parts with bed positions
  (the turbine kit becomes one project); one G-code per part, one report.
- Data export: every slice writes a JSON sidecar (settings, stats, checks,
  ply book) next to the G-code for the experiment runner.

### Phase 55: Research part library

Standard test specimens (flexure, short-beam, tensile, dielectric, water),
named and laid out a bed at a time, are planned in detail and brought
forward in `PLAN_SPECIMEN_LIBRARY.md` (steps S1 to S5); that plan also
covers Phase 56's coupon IDs.

**Goal.** Parts that each answer one question with one measurement, printable
on the fibre printer as it is, plus parts that make the method visible.
Each is a project file in `samples/` with a one-page card: what it tests,
what to measure, expected result, fixture.

**A. Test coupons (one variable each)**

| # | Part | Settings exercised | Measure | Standard / fixture |
|---|---|---|---|---|
| P1 | Tensile coupon, 250 × 25 mm, 0° serpentine with rounded ends | corner pull-in, layup, edge rings | stiffness, strength, Vf by burn-off | ASTM D3039 with tabs |
| P2 | Open-hole tension coupon, 6 mm hole, wrapped vs drilled | hole rings, wrap holes, drill-after | notched strength ratio | ASTM D5766 |
| P3 | Bearing coupon, two bolt holes | bolt holes, hole ring count 1–5 | bearing strength vs ring count | ASTM D5961 |
| P4 | Short-beam coupon, 12 layers, stacked vs nested | layer shift, nesting score | ILSS | ASTM D2344 |
| P5 | Curved beam (L-bracket), inner radius = r_min and 2 r_min | strict bend radius, cure map | delamination load | ASTM D6415 |
| P6 | Flexural plate with a stiffening ring vs plain | edge rings, fill centre | flexural stiffness per gram | 3-point bend |

**B. Structural demonstrators**

| # | Part | Why | Measure |
|---|---|---|---|
| P7 | Isogrid panel, 120 × 80 mm, triangular ribs laid as one serpentine of straight runs with r_min nodes | continuous lattices are the fibre's natural strength; prints flat; striking | stiffness vs mass against a solid plate of equal mass |
| P8 | Hat-section stringer on a skin (Custom Outline + height ranges, or STL) | a real aircraft stiffener; tests height ranges | buckling load |
| P9 | Structural PCB coupon: 60 × 40 plate, 4 M3 holes, LED + resistor net, encapsulated, then 2 upper layers | the combined process end to end | net continuity after flexure cycles |
| P10 | Embedded strain gauge: meander ink gauge between fibre layers of a tensile coupon | sensor-ready output (Phase 49) | gauge factor, drift |
| P11 | Pressure dome, 60 mm hemispherical shell, 2 tracks thick | Z shells under load | burst pressure |

**C. Eye-catching parts (also measurable)**

| # | Part | Slicer feature shown | Measure |
|---|---|---|---|
| P12 | Twisted vase: tapered cylinder, seam stagger 137.5°, adaptive layers, 150 mm tall | helical stroke, stagger, adaptive height | wall thickness map, straightness |
| P13 | Saddle (hyperbolic paraboloid) roof, 100 mm, STL, straight ruling lines in one stroke | STL overhangs, load direction, layup by height range | deflection under a point load |
| P14 | Möbius band, 20 mm wide, one lap of fibre returning to its start with a half twist | the continuous stroke made literal; no seams | stiffness, and a photograph |
| P15 | Wind turbine blade with an embedded ink strain gauge at the root (the kit + P10) | everything | root strain vs tip load |
| P16 | Woven lattice disc: Archimedean rings interleaved with a corner-step spiral (Auto per layer) | mixed patterns per layer | torsional stiffness |

**Done when.** Every part slices with no error on the shipped machine
profile, its card exists, and `tools/make_samples.py` regenerates them all.

### Phase 56: Experiment runner and paper pipeline

- Coupon IDs: each G-code header carries part id, variable set and a hash of
  the settings; the report and the JSON sidecar carry the same id.
- DOE sweeps: `tools/sweep_parts.py` takes a part and a grid (track gap,
  speed, ring count, layer shift) and writes one project and G-code per cell.
- Results sheet: a CSV template per coupon (id, measured value, failure mode,
  photo file); `tools/paper_figures.py` joins it with the sidecars and draws
  the standard figures (property vs variable with the slicer's prediction).
- Paper skeleton in `docs/PAPER_OUTLINE.md`: hypotheses H1–H5 (pull-in
  improves outline accuracy; wrapped holes beat drilled; nesting raises ILSS;
  ring count sets bearing strength; embedded gauges survive the upper
  laminate), methods (printer, materials, coupons), results tables fed by the
  CSVs.

---

## 4. Order and dependencies

```
50 tow physics ──► 51 cure & interface ──► 55 part library ──► 56 experiments
     │                                        ▲
     └──► 54 ply book / export ───────────────┘
47 tools & curing ──► 52 combined ──► 53 electronics ──► 55 (P9, P10, P15)
```

Phases 50 and 54 can start now; 55 A and C (fibre-only parts) can start after
50; 55 B needs 52 for the combined parts only.
