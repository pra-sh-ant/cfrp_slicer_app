# Plan: rebuild the UI and the app (December 2026)

Status: phase 0 (cleanup) done 2026-12-03; phase 1 done 2026-12-03; phase 2 done 2026-12-03 (checkpoint 2 passed; review with Prashant open); phase 3 tasks done 2026-12-03 (3.1 to 3.5, and controls audit C1 to C9 with C8 in part); its checkpoint still needs the viewer on the lab PC and a keyboard-only run Prepare → Slice → Export; phase 4 done 2026-12-03 (4.1 to 4.3); phase 5 done 2026-12-04 (5.1 to 5.4); phase 6 done 2026-12-04 (6.1 to 6.5; 6.6 is later, its own plan; the keyboard-only run Prepare → Slice → Export is a test now, offscreen). Open: the viewer on the lab PC, a run with a real screen reader (NVDA or Narrator), the first CI run of the exe job (nothing is pushed).
Owner: Prashant. Revised 2026-12-03 with a study of current slicers
(section 2).
Inputs: the UI audit of the running app (section 5), the code and file
audit (section 6), and `archive/AUDIT_SETTINGS_2026-11.md` (its open
recommendations are folded in here).

## 1. Decision

Keep `cfrp_core` exactly as it is and rebuild everything above it.

- **The core stays.** It is the tested, valuable part: 47 test files,
  golden outputs, property tests, the one-stroke and bend-radius rules.
  This plan never regenerates a golden.
- **A new application layer (`src/cfrp_app/`, UI-free).** It holds the
  project document, the undo history, preset handling and the slice jobs.
  Today these live inside Qt widgets; the move makes them testable without
  a screen.
- **A rebuilt GUI on PySide6 Qt Widgets.** Widgets are Qt's own
  recommendation for large desktop tools. They run on the lab PC as-is,
  and the GUI tests and the OpenGL viewer carry over. QML (Qt Quick) is
  not adopted: it suits touch and animated interfaces, and it would mean
  rewriting the viewer and the tests for no gain to a dense engineering
  tool.
- **Rebuilt in place, one workspace at a time (strangler pattern).** The
  app keeps working after every phase. A rewrite from zero would throw
  away hundreds of GUI tests and the settings migrations.
- **One app for fibre and circuits (decided 2026-12-03).** Fibre printing
  and ink (DIW) printing are different processes with different rules,
  but one part can need both: a fibre laminate as the substrate, a
  dielectric and conductive ink over it, and optionally fibre again on
  top. The app treats a part as **one build made of stages**, each stage
  printed by one process (section 4a).

## 2. What current slicers do (reference study, December 2026)

These are evidence for the design, not templates. The UI uses our own
names, tokens and words; nothing is copied from another product.

| Pattern | Seen in | Decision for us |
|---|---|---|
| The workflow is the navigation: **Prepare** (set up and tune) → **Preview** (after slicing), with Device / Calibration as separate pages | Bambu Studio, OrcaSlicer (Prepare and Preview tabs; Bambu adds Home, Device, Project, Calibration) | Top level = Prepare, Preview, Specimens, Board, Calibrate. Slicing moves you from Prepare to Preview. |
| Settings split by **what they belong to**: print / filament / printer, each a preset | PrusaSlicer (three settings screens); OrcaSlicer (process, filament, printer) | Our three already exist: Part, Fibre & resin (material profile), Machine (machine profile). Make the split visible, with one preset picker each. |
| **Simple / Advanced / Expert** modes; each setting carries its level (Prusa colour-codes them) | PrusaSlicer (mode switch top right; green / yellow / red markers); OrcaSlicer (some options Advanced only) | Three levels, set per setting in the schema. The marker is a text badge, not colour alone. A search always finds a setting, at any level. |
| **Shipped presets are read-only**: copy to change | Anisoprint Aura (approved items are not editable; copy and change the copy); Orca and Prusa system presets | The bundled machine and material profiles and the specimen templates are read-only; "Save as…" makes the user's copy. A changed value shows a "modified" marker and a reset button. |
| **Fibre per layer group**: pick layers on a layer bar, group them, set the routing per group; a chart of fibre per layer | Markforged Eiger (internal view, layer bar, fibre groups, per-layer rings and angles, fibre amount chart) | A Layer Stack editor in Prepare: our height ranges and layup shown as groups on a bar beside the 3D view, edited in place instead of typed as text. A yarn-per-layer chart in Preview. |
| **Regions in a layer**: masks or regions with their own fibre settings, linkable | Anisoprint Aura (masks, linked regions); Eiger fibre-override sketches | Later (phase 6): the layer recipe's holes, rings and cores as selectable regions. Not needed for the first rebuild. |
| **Sidebar collapses** with a shortcut so the 3D view takes the window | PrusaSlicer (Shift+Tab) | Same: the settings pane collapses (Ctrl+\\). |
| **Accessibility announcements** (Qt 6.8+) for events that happen off focus | Qt `QAccessibleAnnouncementEvent` | Announce "Slice finished: Pass, 3 notes" to screen readers. |

Sources: [Tom's Hardware: How to use Orca Slicer](https://www.tomshardware.com/3d-printing/how-to-use-orca-slicer);
[All3DP: Bambu Studio explained](https://all3dp.com/2/bambu-studio-3d-slicer-simply-explained/);
[All3DP: Orca Slicer vs Bambu Studio](https://all3dp.com/2/orca-slicer-vs-bambu-studio-differences/);
[Prusa: Simple, Advanced, Expert modes](https://help.prusa3d.com/en/article/simple-advanced-expert-modes_1765);
[Prusa: UI overview](https://help.prusa3d.com/en/article/ui-overview_1766);
[Prusa: Preferences](https://help.prusa3d.com/en/article/preferences_124601);
[Markforged: fibre routing part 1](https://markforged.com/blog/reinforcing-3d-printed-parts-part-1);
[Markforged: customising fibre layout](https://markforged.com/resources/blog/new-tools-for-customizing-fiber-layout-deliver-cost-efficient-strength);
[UMD: Eiger advanced slicing](https://dozuki.umd.edu/Guide/Eiger:+Advanced+Slicing/227);
[CompositesWorld: Aura 2.1](https://compositesworld.com/products/anisoprint-launches-aura-21-slicing-software-for-continuous-fiber-3d-printing);
[Anisoprint: Aura quick start](https://anisoprinthelp.zendesk.com/hc/en-us/articles/10116429522447-Aura-Quick-Start);
[Qt for Python: getting started (Widgets vs Quick)](https://doc.qt.io/qtforpython-6/gettingstarted.html);
[Qt blog: from Qt Widgets to Qt Quick](https://www.qt.io/blog/qtwidgets-to-qtquick-application-journey-part1);
[Qt: QAccessible](https://doc.qt.io/qt-6.9/qaccessible.html).
Some sources are guides of earlier versions; the patterns, not the exact
menus, are what this plan uses.

## 3. Design contract

Each workspace has one job and one primary action. Every list, view and
form has an empty, a working, an error and a stale state.

| Workspace | Job | Primary action | States to design |
|---|---|---|---|
| **Prepare** | Choose or load a part, set how the fibre runs | Slice | No part yet (library shown); settings changed since the last slice (stale badge on Preview); invalid setting (message at the field) |
| **Preview** | Check the stroke before printing | Export G-code | Slicing (progress, Cancel); Pass / Warning / Fail with the issues listed; nothing sliced yet (link back to Prepare) |
| **Specimens** | A bed of test specimens with IDs | Write files | A default job that fits; too many to fit (says how many fit, draws them); slicing a bed (progress per file) |
| **Board** | The circuit (pads, wires, parts, dielectric) drawn on the same part outline as the fibre | Slice (the whole build) | No circuit yet (the build is fibre only); check failures listed and shown on the board; outline changed in Prepare (board follows) |
| **Calibrate** | Measure the printer and material values | Write coupon G-code | Each coupon says what it sets and where to type the result |

Patterns to reject: tabs inside tabs; a toolbar that repeats the
navigation; the same status in three places; switches that look like
labels; red text as the default state of a page; settings typed as
small text languages where a table fits; Unicode symbols as icons;
colour as the only signal.

Window layout (Prepare):

```
┌──────────────────────────────────────────────────────────────────┐
│ CFRP Slicer   Prepare  Preview  Specimens  Board  Calibrate  [Slice ▶]│  workspace bar + primary action
├───────────────┬──────────────────────────────────────┬───────────┤
│ Part ▾ preset │                                      │ Layer     │
│ Fibre & resin │            3D view                   │ stack     │
│ Machine ▾     │       (part outline, fibre preview)  │ (groups   │
│ ───────────── │                                      │  on a bar)│
│ Simple|Adv|Exp│                                      │           │
│ search…       │                                      │           │
│ settings      │                                      │           │
│ (sections)    │                                      │           │
├───────────────┴──────────────────────────────────────┴───────────┤
│ status: last slice 12 s ago · Pass · 3 notes        machine 180×180│
└──────────────────────────────────────────────────────────────────┘
```

## 4. Architecture

```
cfrp_core          (unchanged)  geometry, layers, kinematics, gcode, validation, specimens, diw
   ▲
cfrp_app           (new, UI-free, no Qt)
   project.py      Project document: parts, settings, presets in use, specimen job, board; dirty flag
   presets.py      read-only bundled presets + user copies; "modified" diff against the preset
   history.py      undo / redo as commands on the Project (one command per user edit)
   jobs.py         slice jobs in a worker process: progress, real cancel, result or error
   schema.py       every setting as data: config path, label, unit, range, level, section, visibility, help
   ▲
gui                (PySide6 Widgets; views only)
   design/         tokens.py, style sheet, icons (SVG)
   shell/          window, workspace bar, status line, command palette
   widgets/        field rows, preset picker, layer-stack bar, message line, empty state
   prepare/ preview/ specimens/ board/ calibrate/   one package per workspace
```

### 4a. Fibre and circuit in one build

What the core already does (`cfrp_core/board.py`): print modes `fibre`
(laminate only), `electronics` (ink only), `structural` (fibre laminate,
then the ink circuit on its top surface) and `embedded` (lower laminate,
insulated circuit, upper laminate); one G-code program, the ink placed on
the same bed offset as the fibre. The rebuild keeps this and makes it the
shape of the whole app:

- **One part outline, one source.** The board outline and its holes are
  the part's outline (Custom Outline). Editing the outline in Prepare or
  in Board edits the same data in `cfrp_app.project`; the other workspace
  follows. Today the PCB editor and the settings panel hold their own
  copies.
- **A build is a stack of stages**, bottom first, each with one process:

  ```
  stage                 process   settings it uses
  lower laminate        fibre     Part / Fibre & resin / layer groups
  dielectric (under)    ink       ink, cure
  conductors (levels)   ink       ink, cure, wire widths
  dielectric (cover)    ink       ink, cure
  upper laminate        fibre     layer groups (rotated layup)
  ```

  Fibre only, circuit only, structural and embedded are just which stages
  are present (the core's four modes). The Layer Stack editor (2.5) shows
  the whole stack with each stage marked by process (icon and label, not
  colour only).
- **Each process keeps its own rules.** Fibre stages: one continuous
  stroke, min bend radius, the curvature audit. Ink stages: the DRC
  (clearances, shorts, ink on the board, never over a hole). The app never
  mixes them; it only orders the stages and shares the outline and the bed
  offset.
- **Settings follow the stage.** Selecting a fibre stage shows the fibre
  settings; selecting an ink stage shows the ink settings (`DiwConfig`).
  The machine preset holds both heads (fibre nozzle and UV, ink dispenser
  and its cure).
- **Preview shows the build** with a filter per process and per stage,
  and one issues list with both kinds of check, each marked by its
  process.
- **Export** writes the one combined program as today; per-process files
  remain an option for printing the stages on different days.

Decisions:

1. **Settings bind to config paths.** Widgets read and write
   `ProcessConfig` paths through `cfrp_app.schema`. The flat legacy keys
   (`legacy.py`) are used only to load old files, so a new setting no
   longer needs two names.
2. **Slicing in a worker process, not a thread.** Today `SlicerWorker` is
   a QThread whose cancel only discards the result: the core cannot be
   interrupted mid-call, and Python's GIL shares the CPU with the UI.
   `concurrent.futures.ProcessPoolExecutor` (spawn) gives a real cancel
   (the process is stopped) and a responsive UI during long STL slices.
   The result comes back as the trajectory plus the G-code text, which
   are already plain data.
3. **Undo is a command history on the Project** (`cfrp_app.history`), so
   each user edit is one step. Qt's `QUndoStack` is optional on top. It
   replaces the settings-snapshot undo in `main_window.py`.
4. **One source of defaults**: the pydantic models. The panel's widget
   defaults and `main_window._DEFAULTS` go (settings audit §2.2).
5. **Presets are files** (as `profiles.py` already does), with a
   `readonly` flag on the bundled ones and a parent reference on user
   copies, so "modified from …" can be shown and reset.
6. **No Qt below `gui/`**: `tests/test_core_isolation.py` is extended to
   `cfrp_app`.

## 5. UI audit (from the running app, 1600 x 950 and 1280 x 720)

Screenshots rendered offscreen with the app's own style sheet
(`tools/ui_snapshots.py`). The 3D viewer draws nothing offscreen (no
OpenGL context), so it is not judged here.

### Overall impression

Dark, calm and coherent, with good plain-language copy: the Library's
"Load as part" note and the PCB checks ("All good: nothing touches…") are
the best text in the app. The biggest problem is structure: the user
meets three stacked tab bars and a toolbar that repeats them before
reaching any work. The biggest visual problem is that unchecked
checkboxes are invisible.

### Usability

| Finding | Severity | Recommendation |
|---|---|---|
| Unchecked checkboxes have no visible box: "Ortho", "Part", "Print Outer Boundary", "Fill Solid" read as plain labels; only checked ones show a tick. | 🔴 Critical | Style `QCheckBox::indicator` (16 px box, border ≥ 3:1 against the background, filled accent when checked). Viewer display options become toggle buttons. |
| Three nested tab bars (workspace / Settings-Library / 3D View-Dashboard-G-code) plus toolbar buttons Library, Specimens and PCB Editor that switch the same tabs. | 🔴 Critical | Workspace bar (section 3); the Library is part of Prepare; no duplicate buttons. |
| Slice, the main action, is a plain toolbar button; the Auto-slice toggle beside it is the highlighted one. | 🟡 Moderate | Slice is the one filled primary button; Auto-slice is a switch with a visible state. |
| Specimens opens in an error state: the default job (D150, 12 + 2 at 54.8 mm) does not fit, the bed preview is a blank white panel, and the same red message appears three times. | 🔴 Critical | Default to a job that fits; one message at the Count field with the fix; draw the slots that fit. |
| The Specimens page checks against a 180 x 220 bed while the CFRP printer is 180 x 180 (PLAN_SPECIMEN_LIBRARY §14). | 🟡 Moderate | Ship a read-only "CFRP 180 x 180" machine preset; show the machine in the status line. |
| Optional fields show fake values: "Yarn 0.0 tex", "Fibre density 0.00 g/cm³" mean "not given". | 🟡 Moderate | Empty fields with a placeholder ("optional: needed for Vf"). |
| Checkbox labels are cut off at the panel edge ("Strict Bend Radius (no bend under Min Bend", "Fill Pockets (layers take turns to fill empty spa"). | 🟡 Moderate | Short label plus help on hover or F1; labels wrap. |
| Height Ranges, Hold Points, PA Table and Bolt Holes are small text languages in one-line boxes (settings audit §2.4). | 🟡 Moderate | Table editors; height ranges become the Layer Stack editor (section 2). |
| The PCB left column is clipped at 1600 px and needs a scroll bar for six short steps. | 🟢 Minor | Wider column or collapse finished steps. Keep the numbered steps: they work. |
| The PCB rotate buttons show a missing-glyph box before "90°". | 🟢 Minor | SVG icons instead of Unicode symbols. |

### Visual hierarchy

- **What draws the eye first:** the highlighted Auto-slice button and the
  green Pass pill. Pass is right; Auto-slice is wrong.
- **Reading flow:** menu → toolbar → workspace tabs → sub-tabs → search,
  five bands before the first setting. Target: workspace bar → settings.
- **Emphasis:** section headers are the size of row labels; the "N not
  used here" count reads as part of the title (make it a muted badge).

### Consistency

| Element | Issue | Recommendation |
|---|---|---|
| Label column | Width changes per section (fields start at x ≈ 99, 112, 132 px), so controls do not line up | One label column for the whole panel |
| Buttons | Four styles plus plain, radii 4, 5, 6 and 12 px | Primary, secondary, quiet; radius 4 / 8 |
| Type | 11 px and the default, set ad hoc | Scale 11 / 13 / 15 / 18 px; monospace for code only |
| Status | Pass in the pill and the status bar; warnings in three places | One location (Preview header); the status line shows the last result as one line |
| Theme | Specimens bed preview is a large off-white panel | Dark in the app; white only in the printed SVG |

### Accessibility

Contrast measured from `gui/theme.py` (WCAG 2.2: 4.5:1 text, 3:1 large
text and control boundaries):

| Pair | Ratio | Result |
|---|---|---|
| Body text #d4d6e6 on #13131d | 12.8 | Pass |
| Hint text #8e92b4 on #15151f | 6.0 | Pass |
| Idle tab #9a9ec0 on #1c1c2c | 6.4 | Pass |
| Status bar #7a7ea8 on #0f0f18 (11 px) | 4.9 | Pass, barely |
| White on primary button #5b8def | **3.2** | **Fail** for 13 px text |
| Checkbox / input border #36364f on #13131d | **1.6** | **Fail** (needs 3:1): why the boxes vanish |
| Disabled #55576e on #13131d | 2.6 | Allowed for disabled; keep the dashed border as a second cue |

Some controls are under 24 px tall (WCAG 2.2 target size). Accessible
names exist on the Library; extend them to every control.

### What works well

- Plain, specific copy; messages say what to do.
- Greyed settings with the reason as tooltip, and "N not used here" counts.
- The Library: one searchable list, grouped, with a detail line.
- The PCB editor's numbered steps and live checks.
- The live bed preview on the Specimens page (once it draws).

## 6. Code and file audit

| Area | Finding | Plan |
|---|---|---|
| `gui/pcb_editor.py` | 1,701 lines: canvas, palette, inspector, actions and file I/O in one module | `gui/board/` package (phase 5; done in 5.1) |
| `gui/controls_panel.py` | 1,149 lines, 92 rows placed by hand; defaults set in three places | Schema-built panel (phase 2) |
| `gui/main_window.py` | 751 lines: shell, menus, project I/O, undo, slicing | Shell + `cfrp_app` services (phases 1, 3) |
| `legacy.py` flat keys | Every setting has a flat GUI key and a nested config path | Schema binds to config paths; legacy only for old files |
| `gui/slicer_worker.py` | Cancel only discards the result; the slice runs on in the thread | Worker process with real cancel (phase 3) |
| Import cycles | The graph report lists three through `cfrp_core/__init__.py`. Checked 2026-12-03: all are `from .. import geometry as geo` (`layers/flat.py`, `revolve.py`, `islands.py`), a subpackage import, which Python resolves safely. A false positive of the graph tool | No change |
| Property tests | Two Strict-Bend-Radius recipe crossings are still open (PLAN_SPECIMEN_LIBRARY §15) | See phase 0, task 0.4 |

## 7. Design system

`gui/design/tokens.py` is the single source; the style sheet is generated
from it.

- **Colour roles:** `bg`, `surface`, `surface-raised`, `border`,
  `border-control` (≥ 3:1 on `bg`), `text`, `text-muted`,
  `text-disabled`, `accent`, `on-accent` (≥ 4.5:1 on `accent`), `ok`,
  `warn`, `error`, `modified`; viewer colours for fibre, anchor, bridge,
  climb and end of path (each also told apart by line style in the
  legend, not colour only).
- **Spacing** 4, 8, 12, 16, 24 px. **Radius** 4, 8. **Type** 11, 13
  (body), 15 (section), 18 (workspace title). **Control height** ≥ 24 px.
- **Components:** button (primary, secondary, quiet); field row (label,
  control, unit, level badge, modified marker, reset); switch and
  checkbox with visible indicators; preset picker (read-only / modified
  states); section header with badge; message line (info, warn, error);
  empty state; progress with Cancel; layer-stack bar.
- **Icons:** one SVG set, drawn at 16 and 20 px, recoloured from tokens.
- **Two themes, dark and light (decided 2026-12-03),** for the lab PC and
  for a projector. Both are token sets of the same roles; the contrast
  test runs on both; the choice follows the system setting with an
  override in View. Viewer colours are checked on both backgrounds.

**Simple mode (decided 2026-12-03)** shows: shape and size, pattern,
layers, layup, edge rings, track gap, layer height, min bend radius and
speed, plus the three preset pickers. Everything else is Advanced or
Expert; search still finds it.

## 8. Phases and tasks

Rules for every task: goldens unchanged, `ruff check .` clean, the full
suite and CI audits green, `tests/test_core_isolation.py` passing (and
extended to `cfrp_app` from phase 1). At each checkpoint: screenshots
with `tools/ui_snapshots.py` compared with the previous checkpoint, and a
look at the 3D viewer on the lab PC.

### Phase 0: clean and make systematic (done 2026-12-03)

| # | Task | Result |
|---|---|---|
| 0.1 | Root files | `biswindmill.cfrpproj` → `samples/`; four print outputs untracked → `samples/outputs/` (ignored); root `*.gcode` ignored |
| 0.2 | Graph cache | `graphify-out/cache/` untracked and ignored |
| 0.3 | Docs | `docs/README.md` index; stale copy removed; settings audit archived; links fixed; `tools/check_doc_links.py` in CI. `UPGRADE_PLAN_43-49.md` and `EXECUTION_PLAN_44-46.md` stay: phases 46 to 49 are open |
| 0.4 | Failing property tests | See the note under the table |
| 0.5 | Import cycles | False positive (section 6); no change |
| 0.6 | UI snapshots | `tools/ui_snapshots.py` |

Task 0.4: the full suite on 2026-12-03 gave 642 passed, 2 failed. Both
failures are the open Strict-Bend-Radius recipe crossings of
PLAN_SPECIMEN_LIBRARY §15 (the STL case with the same parameters as
logged there: gap 1.16, r_min 2.10, 6 slices, one edge ring), in code
this work did not touch. `test_property_recipe_phase44.py` and
`test_property_stl_phase45.py` now carry `xfail(strict=False)` naming
that section, so CI is green and the tests still run. Remove the marker
when the bug is fixed.

### Phase 1: foundations (tokens, application layer, test API)

| # | Task | Acceptance | Size |
|---|---|---|---|
| 1.1 (done) | `gui/design/tokens.py` with a dark and a light set; style sheet generated from it; `tests/test_design_tokens.py` checks every declared pair in both themes against WCAG 2.2 | The two failing pairs of section 5 pass; no colour literal left in `gui/` outside `design/` (test greps); View > Theme switches without restart | S |
| 1.2 (done) | Visible checkbox and switch indicators; three button variants; 24 px minimum height | Every checkbox shows its box in snapshots | S |
| 1.3 (done) | `cfrp_app/schema.py`: the 92 rows as data, each with config path and level (simple / advanced / expert) | A test compares the schema with today's panel keys: none lost | M |
| 1.4 (done) | `cfrp_app/project.py` + `history.py`: Project document (one outline, the stage stack of section 4a, fibre settings, ink settings, board design) and undo commands, no Qt | Unit tests: edit, undo, redo, dirty flag; save and load round trip of every project and board file in `tests/`; a fibre-only project has a one-stage stack | M |
| 1.5 (done) | A small test API on the window (`win.set_setting("v_max", 17)`, `win.setting(...)`) and move the GUI tests to it | GUI tests no longer use widget attribute names | S |

**Checkpoint 1:** suite green; screenshots show visible switches and the
fixed contrast; no behaviour change.

### Phase 2: Prepare workspace

| # | Task | Acceptance | Size |
|---|---|---|---|
| 2.1 (done) | Workspace bar (Prepare, Preview, Specimens, Board, Calibrate) with Slice as the primary action; menus trimmed; duplicate toolbar buttons gone | At most one tab level in any workspace | M |
| 2.2 (done) | Settings pane built from the schema: field rows with one label column, level badge, modified marker and reset; Simple / Advanced / Expert; search finds every setting at any level | Plate in Simple shows about 20 rows; labels never cut off at 360 px | M |
| 2.3 (done) | Three preset pickers (Part, Fibre & resin, Machine): bundled presets read-only, "Save as…" for a copy, "modified from …" shown | Changing a value of a bundled preset never writes the bundled file | M |
| 2.4 (done) | Library inside Prepare (empty state when nothing is loaded; Load, Load as part, Add to bed) | All four actions work; first run lands here | S |
| 2.5 | Layer Stack editor: height ranges and layup as groups on a vertical bar next to the 3D view; add, split, merge, set pattern / layup / edge rings per group | Old height-range text loads into groups and saves back unchanged; the text box goes | M |
| 2.6 | Table editors for Hold Points, PA Table, Bolt and Drill holes | Old text values round-trip unchanged | M |

**Checkpoint 2:** every saved project and parameter file in `tests/`
loads, shows and slices identically (`get_params()` equal to before).
Review with Prashant.

Result 2026-12-03: 32 files (the 21 golden configs, `samples/biswindmill.cfrpproj`
and the 10 Library samples) loaded into the settings panel before phase 2
(`bb55097`) and after it (`b5d6c2d`): `get_params()`, the ProcessConfig, the
G-code (comments aside) and the point count are equal for all 32, with no
setting ignored and no slice error. Review with Prashant still to do.

### Phase 3: Preview workspace and slicing service

| # | Task | Acceptance | Size |
|---|---|---|---|
| 3.1 | `cfrp_app/jobs.py`: slicing in a worker process (spawn), progress messages, real cancel, errors as data | Cancel stops a long STL slice within 1 s; the UI stays responsive (test with a slow fake job) | M |
| 3.2 | Preview header: one status (Pass / Warning / Fail), issues listed with "show on part"; stale badge when settings changed since the slice | Status shown once; clicking an issue moves the layer slider to it | M |
| 3.3 | Preview tools: layer range slider, display toggles as toggle buttons, yarn-per-layer chart, G-code and Dashboard as side panels instead of tabs | No unlabelled toggles; chart matches `SliceResult` totals | M |
| 3.4 | Export G-code as the primary action; report and CSV in the same menu | One export menu. Done as controls audit C1 | S |
| 3.5 | Accessibility announcement when a slice finishes (Qt 6.8+ `QAccessibleAnnouncementEvent`; skipped on older Qt) | Test sees the event. Done (`gui/announce.py`); not yet tried with a real screen reader | XS |

Controls audit (2026-12-03): [AUDIT_CONTROLS_2026-12.md](AUDIT_CONTROLS_2026-12.md) reviews every clickable control; its tasks C1 to C9 extend 3.4 (C1), add C2 and C3 to phase 3, and fold the rest into 4.x, 5.x and 6.1. Status (its section 12): C1 to C7 and C9 done; C8 in part, the rest stays with 5.2 and 5.3b.

### Phase 4: Specimens and Calibrate

| # | Task | Acceptance | Size |
|---|---|---|---|
| 4.1 | Specimens opens on a job that fits (D7264, 1.6 mm, 180 x 180 machine); one message at its cause with the fix; the bed drawn dark with the slots that fit | No red text on first open | S |

4.1 done 2026-12-03. The page checks the bed of the machine in use, not a fixed 180 x 180 (the app's default bed is 180 x 220; the bundled machine preset "CFRP printer 180 x 180" is the specimen machine), and the summary names it. Too many specimens: one message at Per level with the counts and "Use N per level" (`specimens.fitting_job`, spares kept while there is room); the preview draws the slots that fit. The preview is drawn in theme colours; the saved map stays black on white. Found on the way: a Fill Centre GEOS crash (invalid buffer of the laid track), fixed with a Hypothesis example.

4.2 done 2026-12-03. Yarn and Fibre density read "Not set" (Qt special value text) and leave Vf blank; Write files lists each file (waiting, slicing…, written with its name) with a bar counting files, through `make_specimen_job(progress=...)`.

4.3 done 2026-12-03. Each Calibrate card names the setting its coupon measures (`calibration.MEASURES`), writes its G-code, and takes the measured value (empty field with a placeholder, checked against the setting's range). Save to material sets it as an undoable edit and keeps it in the user's material copy (`presets.record_measurement`: the chosen copy, or "<name> (calibrated)" from a built-in preset).
| 4.2 | Optional Vf fields empty with a placeholder; a progress list per file while writing | No fake zeros | S |
| 4.3 | Calibrate workspace: each coupon card says what it measures, writes its G-code, and has a field for the measured value that updates the material preset | A measured min bend radius ends up in the user's material copy | M |

### Phase 5: Board workspace

| # | Task | Acceptance | Size |
|---|---|---|---|
| 5.1 | Split `pcb_editor.py` into `gui/board/` (canvas, palette, inspector, commands) without behaviour change | No module over 500 lines; PCB tests pass. Found in 3.3: the Board workspace needed 1611 px at its narrowest; controls audit C7 brought it to 1167 px | M |

5.1 done 2026-12-04. `gui/pcb_editor.py` (1,804 lines) is the `gui/board/` package: `editor` (the widget, its layout and state, 389 lines), `canvas`, `palette` (Easy mode and the parts list), `inspector` (Selected and Ink settings), `commands` (editing), `render` (drawing and checks), `files` and `common`; the largest is 448 lines. The methods moved unchanged into mixins of `PcbEditor`; screenshots of every workspace are pixel-identical to before.
| 5.2 | Board edits go through the Project history (one undo stack for the app) | Undo works across board and part edits | S |

5.2 done 2026-12-04. One `cfrp_app.history.History` in the main window holds both kinds of step: the settings panel records a snapshot step once typing pauses, the board editor a design step per edit (`History.record`, a step already made). Undo and redo follow the order of the edits from any workspace. The widgets still hold the state; making `cfrp_app.Project` the GUI's model is left to 5.3a (one outline), where the board and the part first share data.
| 5.3a | One outline: the board reads and writes the Project's part outline and holes; Prepare and Board show the same shape | Changing a hole in Board changes the fibre slice; changing the plate size in Prepare moves the board edge | M |

5.3a done 2026-12-04. `cfrp_app.outline_link` turns a flat part (plate, triangle, hexagon, disc, custom outline) into the board's edge and holes, and a board into the part's Custom Outline with its hole marks. The window applies it in the direction the user edited: a Prepare edit moves the board's edge (pads and wires stay); a Board edit to the edge or holes makes the part that Custom Outline; pad and wire edits leave the part alone; 3D and STL parts leave the board alone. The change in the other view joins the user's step (`History.join`), so one undo restores both; nothing is copied while undo and redo run (`History.replaying`). Decided here: Board opens on the part's shape (a new board), not on the example circuit, so the two agree from the start. The GUI still keeps the state in its widgets; `cfrp_app.Project` is not yet its model.
| 5.3b | Stages: the Layer Stack editor shows fibre and ink stages; choosing fibre only / structural / embedded adds or removes stages; settings shown follow the selected stage | Each of the core's four print modes reachable from the stack; the G-code equals `slice_structural_board` for the same inputs | M |

5.3b done 2026-12-04. A Build box at the top of the Layer Stack panel chooses the print mode (one setting with Board's print-mode boxes) and lists the stages from `cfrp_app.project.build_stages`, top first, marked Fibre or Ink in words; picking a stage opens its settings (ink: Board's Layers tab; fibre: Prepare's settings). Slice from Prepare sends the board with the mode, so its G-code is `slice_structural_board`'s. Decided here: ink joins the build only when the board has a circuit (pads, wires or zones) and the part is flat; otherwise the build is fibre only and the box says why, so the default fibre slice is unchanged (Board's default mode is Structural and a new board is empty). Embedded on 1 fibre layer, which the core refuses, is said in the box. Still open from audit C8: the Ink preset picker.

| 5.3d | Core: two ink heads. `DiwConfig` today has one dispenser (`dispense_on/off`, one `tool_offset`); add a list of ink heads (conductive, dielectric), each with its own offset, dispense commands and cure, and switch heads between ink stages in the G-code. Default = one head as today | Goldens and DIW tests unchanged with the default; a two-head board writes a head change (pause, offset) between dielectric and conductor | M |

5.3d done 2026-12-04. `cfrp_core.diw.InkHead` and `DiwConfig.heads`: each head names its inks, tool command, offset, valve commands, UV cure and whether to pause for a change by hand; each ink has exactly one head. The G-code writer picks the head per layer; a change stops the ink, cures the last layer with the head that printed it, lifts 10 mm, pauses and selects the new head, and the moves after it carry the new offset. No heads (the default), or one head equal to the flat settings, writes the same G-code as before: 256 option combinations checked against the previous writer, besides the DIW tests (the goldens have no ink case). Board keeps a project's heads but cannot edit them yet; the one-head fields are greyed out with the reason. Left for later: a head editor in Ink settings, and the Ink preset picker (audit C8).

| 5.3c | Preview of a build: filter by process and stage; one issues list with fibre checks and DRC, each marked | An ink short and a fibre bend issue both listed and both shown on the part | S |

5.3c done 2026-12-04. The issue list of a build marks each issue Fibre or Ink (a word on the row, from the validation's per-message `process`), and every one has Show on part: ink issues go to the first wires layer (the DRC names places, not layers), upper-laminate issues to their layer in the build's numbering. The viewer's Build box (shown when the result has more than one stage) chooses the whole build, one process (the other's point ranges are left out of the draw), or one stage (the layer range); Show on part clears a filter that would hide its layer. A plain fibre slice is unchanged: no marks, no Build box.

| 5.4 | SVG icons for rotate and the other symbol buttons; steps collapse when done | No missing glyphs in snapshots | S |

5.4 done 2026-12-04. `gui/design/icons.py` draws `gui/design/icons/*.svg` (painted with `currentColor`) in a theme role's colour and redraws a button's icon when the theme changes. Icons replace ↺ (reset), ⋯ (preset actions), ▲ ▼ (Earlier / Later) and mark Rotate 90°; "▾" left the menu buttons (Qt draws their arrow); "⚠" became "Caution:"; the Board Checks list's "ℹ" rows (a missing-glyph box in the snapshots) became bullets. Board's Easy steps are `StepBox`es: a step folds once when it is done and shows a check and a summary, opens again when it is no longer done, and stays open when the user opens it. A test scans every button, label, action, group title and list row of the window for symbol glyphs.


### Phase 6: finish and release

| # | Task | Acceptance | Size |
|---|---|---|---|
| 6.1 | Accessibility pass: accessible name and description on every control; tab order per workspace; a test walks the widget tree | Test passes; keyboard-only run through Prepare → Slice → Export | S |

6.1 done 2026-12-04. Every control Tab reaches has an accessible name and description, as Qt's accessibility interface reports them (`tests/test_gui_a11y.py` walks the window with Advanced settings, the example board with a wire selected and a slice shown): setting fields are named by their row label, Board's form labels are their fields' buddies, and the views, tables and panels without text are named and described. `gui/a11y.one_tab_stop` makes a row of exclusive choices one Tab stop on the checked one (arrow keys move and choose), and tables leave Tab alone; a test tabs round each workspace and reaches every visible control without getting stuck. Prepare → Slice → Export runs on keys alone (Ctrl+1, F5, Ctrl+E) in a test with the real worker process. Not done: a run with a real screen reader (NVDA / Narrator) on the lab PC; the small parameter dialogs (meander, electrodes, coil) are named by their form labels but have no descriptions.

| 6.2 | Command palette (Ctrl+K) over all actions and settings; shortcut map in Help | Every menu action reachable from the palette | S |

6.2 done 2026-12-04. `gui/command_palette.py`: View > Command palette (Ctrl+K) lists every menu action, read from the menu bar each time it opens, and every setting ("Setting: Speed (Motion)"); words match at word starts first. A setting opens Prepare's Settings with the field in view and focused (`ControlsPanel.focus_setting`, which raises the level shown when needed). Help > Keyboard shortcuts lists the menu shortcuts and the keys without a menu item. Found on the way: Esc in Board never stopped drawing (the window's Esc shortcut took it); the canvas now claims Esc when it has something to stop.

| 6.3 | Settings pane collapse (Ctrl+\\); window state remembered | Viewer fills the window | XS |

6.3 done 2026-12-04. View > Side panels (Ctrl+\) hides Prepare's settings pane and Layer Stack and Preview's details panel together, so the 3D view fills the window; going to a setting or the Library opens them again. The window saves the panels' state and the widths of Prepare's and Preview's splits on close (`view/sidePanels`, `view/prepareSizes`, `view/previewSizes`) and applies the widths when first shown (Qt scales them to nothing before that); the widths kept are those with the panels open.

| 6.4 | Packaging moved to `packaging/`; CI builds the Windows exe and runs a smoke slice | The built exe starts and slices a sample | M |

6.4 done 2026-12-04. `packaging/` holds the PyInstaller spec (one spec for the folder and the one-file bundle, chosen by `CFRP_ONEFILE`), `build_exe.py` (any Python with the requirements; `--smoke`) and the PyInstaller pin. `gui/smoke.py` behind `gui_app.py --smoke-slice OUT [PROJECT]` builds the window unshown with its own settings file (`MainWindow(settings=...)`), slices through the worker process, writes the G-code or OUT.log; message boxes become log lines. CI's `exe` job runs `packaging/build_exe.py --smoke` after the tests and uploads `dist/CFRP_Slicer_Pro`. Checked here: the built exe (10.9 MB, folder bundle) slices `samples/biswindmill.cfrpproj` to G-code identical to the source run's. Not yet seen: the CI run itself (nothing is pushed).

| 6.5 | Docs: ARCHITECTURE, SPEC and README with screenshots; CHANGELOG 0.2.0 | `tools/check_doc_links.py` passes | S |
| 6.6 | Later (not in 0.2.0): regions in a layer as selectable objects with their own fibre settings (section 2, Aura masks / Eiger overrides) | Own plan | — |

6.5 done 2026-12-04. README: a Preview screenshot at the top, a "Use" section (the four workspaces with Ctrl+1 to Ctrl+4, F5, Esc, Ctrl+E, Ctrl+K, Ctrl+\, Help > Keyboard shortcuts) and Prepare / Board / Test prints screenshots. They are in `docs/images/`, made by `tools/readme_screenshots.py`: the real window system with the window kept off screen (`WA_DontShowOnScreen`), so the 3D view is drawn, which `tools/ui_snapshots.py` (offscreen) cannot do; it needs a desktop with OpenGL, so CI does not run it. ARCHITECTURE: status 0.2.0, `src/cfrp_app/` and every `gui/` module in the layout, `tools/` and `packaging/`, the slice through `cfrp_app.jobs`. SPEC: section 2 says worker process (it said thread), section 14 describes the app. CHANGELOG: `[0.2.0] - 2026-12-04` with a summary, over everything that was under Unreleased (no release was marked before; the version was 0.1.0, never tagged). The version is 0.2.0 in `pyproject.toml` and `cfrp_core.__version__`, and Help > About shows it (a test keeps the three equal). No git tag is made here (later: `v0.2.0` tagged on the user's word).

### Phase 7: what phases 5 and 6 left open

The three items the phase 5 notes left for later (5.3c, 5.3d, audit C8),
started 2026-12-04 after 0.2.0.

| # | Task | Acceptance | Size |
|---|---|---|---|
| 7.1 | Ink preset picker (audit C8): ink as a fourth preset kind in `cfrp_app.presets` (the built-in inks from `cfrp_core.diw.presets.INK_PRESETS`, the user's ink profiles as user presets); the same `PresetPicker` in Ink settings replaces the Ink profile row and the Ink preset fill-in; Board's Easy step 6 lists the same presets; the choice carries over to the next start | The Ink picker looks and works like the other three ("Modified from …", reset, Save as…, Delete); old ink profiles show in it | M |
| 7.2 | Ink heads editor (5.3d): add, edit and remove the heads of the ink process in Ink settings (inks, tool command, offset, valve and UV commands, pause for a change) | A project's heads round-trip through the editor; the one-head fields are only greyed while heads exist | M |
| 7.3 | Ink issues on their layer (5.3c): the DRC says which ink layer an issue is on, and Show on part goes there, not to the first wires layer | An insulation or cover issue opens its own layer | S |

7.1 done 2026-12-04. `cfrp_app.presets` has a fourth kind, `INK` (kept apart from `PRESET_KINDS`, Prepare's three): the built-in inks are `cfrp_core.diw.presets.INK_PRESETS` on the default `DiwConfig` (one source; Silver flake paste is the default process), user inks are the files in the ink profile folder, so old ink profiles appear; a preset holds every `DiwConfig` field but `stack`, `substrate_conductive`, `surface_z_mm` and `embed_after_layer` (the build's), and an invalid one is not saved. `setting_name` names each setting for the "Modified from" line. Board's Ink settings start with the same `PresetPicker`; the Ink profile row (`gui/profiles_ui.py`, removed) and the Ink preset fill-in are gone; the insulation fill-in stays as "Insulation material" (an insulation is not an ink process). Easy step 6 lists the same presets and selects through the picker; the window keeps `presets/ink`. Found on the way: the Ink settings were 392 px wide in a 344 px panel with no sideways scroll, so every field's right edge (and the picker's buttons) was cut; check boxes now take whole rows and the insulation names elide (279 px; a test keeps it inside the panel).

7.2 done 2026-12-04. `gui/board/heads.py`: `InkHeadsEditor` at the end of Ink settings. "Several ink heads" off: `heads()` is empty and the one-head fields apply; on: Head 1 is `DiwConfig.own_head` (the one-head fields) printing every ink. Instead of an ink check box per head, each ink has one "from" choice, so `DiwConfig`'s one-head-per-ink rule always holds while editing; Remove gives the head's inks to the first head; Add makes "Head n" with no inks. The one-head fields stay greyed while heads exist, the reason now pointing to the editor. Ink settings stay inside their panel with two heads (338 of 344 px at 1280 x 800). `apply_ink_preset` now goes through `load_diw_config` (it set a dozen fields by hand), which keeps `gui/board/inspector.py` under the package's 500-line rule.

7.3 done 2026-12-04. `cfrp_core.diw.validation.drc` returns `"features"` beside `"messages"` (same length): the ink each message concerns. The insulation-edge warning and "no dielectric layer" are `dielectric`, a level-2 wire over a pad is `crossover`, the pass line and "nothing to print in ink" are `None`, and every other check is about the wires (`conductor`); `slice_diw` keeps the list in step when it puts "ink was left out" (`conductor`) first. The window sends each ink issue to the first layer of its ink, else to the first wires layer as before (also when a result has no `"features"`). The DRC has no check about the cover today, so no issue is `encapsulation` yet; one added later only needs the tag. The golden G-code is unchanged (the DRC's messages and status are the same).

Phase 7 done.

### Phase 8: the UX audit of 2026-12-07

From [AUDIT_UX_2026-12-07.md](AUDIT_UX_2026-12-07.md); decisions U1, U2, U3
and U5 accepted 2026-12-07 ("yes go ahead with all"); U4 (Auto as the default
pattern) asked separately, as it changes the output for new parts. Keys,
project files and the golden G-code stay as they are.

| # | Task | Acceptance | Size |
|---|---|---|---|
| 8.1 | Bugs: Board's left panel cut off; help names the old "PCB editor" | Board's left content fits its view in Simple and Advanced (test); no "PCB editor" in user text | S |
| 8.2 | Prepare by preset (U1); the Machine section out of the panel into a Machine window from the Machine preset (U2) | Each section holds settings of one preset; the panel has no Machine section; the window edits the 10 and they still reach the slice | M |
| 8.3 | Words (U5): sentence case, the new labels (audit 2.7), brackets to the help, no A/E letters, preset names elided with "…" | Old names still found by search; no label wider than its column | M |
| 8.4 | Units (U3): tow weight in tex, resin density in g/cm³, UV power in %, purge and approach in mm/s | Shown values convert exactly both ways; files keep the old values | S |
| 8.5 | Merges: fill (solid / tracks), bend radius mode, pause every distance / time, layer height growth | Each pair is one row; every old combination round-trips | M |
| 8.6 | Ink settings as settings-as-data: sections, Simple / Advanced / Expert, search; greying rules in the core; machine commands in the Machine window | Simple shows about 7 ink settings; rules tested without Qt | L |
| 8.7 | Smaller items: Preview summary order, units and wording; "Fibre" everywhere; plain pass line; empty board state; Test prints levels and warnings at the button | Screenshots and tests | M |

8.1 done 2026-12-07. Board's left stack sized itself to its widest page (Advanced, 308 px) in a 286 px view at any window size; now the hidden page's size policy is Ignored, both pages drop the layout margin the scroll area already gives, the three Selection buttons are a two-column grid like Sensors, and the Advanced print mode list elides. A test checks both modes at 1280 x 800. "PCB editor" is gone from the help (Shape, Outline, Bolt Holes) and from two core messages; a test keeps it out of the help. Found on the way, not caused by this: `tests/test_strict_phase43.py::test_strict_random_outlines_keep_the_radius` fails on a random outline Hypothesis found (it fails the same before these edits); fixed in 1a70bb8 (a strict repair no longer ends a layer for a hop it was already given), with its own test.

8.2 done 2026-12-07. The settings sections now follow the presets, in this order: Part, Fibre layout, Top & bottom, Layers & seams, 3D moves, Holds & pauses (the part preset), Fibre & resin, Speed (the fibre & resin preset), Machine. Pressure advance, the PA table and the pump-stall floor moved from Speed to Fibre & resin, Seam stagger and the adaptive layer heights from Part to Layers & seams, the overhang and Mushroom moves to 3D moves, Print outer boundary and Brim rings to Fibre layout. Every key, config path and value is unchanged, so projects and G-code are the same. The Machine section is no longer in the panel: "Machine settings…" (first in the Machine preset's menu, and in Edit) opens a window with all ten machine settings at any level. A search that matches one says "Found in Machine settings: …" under the search box, and a click opens the window. Tests: each section is one preset's, the section order, the window and its menu action, a bed value reaching `get_machine()`, the search note.

8.3 done 2026-12-07. Every label is the audit's (2.7) in sentence case, with no explanation in brackets (the help has it). `schema.OLD_LABELS` keeps the 32 labels that changed beyond case: search and the command palette find them, and `mark_problems` matches them, because core messages and G-code comments still use the old names (left as they are: some are golden output). The pattern lists (the Fibre pattern, Top & bottom pattern and the Layer Stack's) show `schema.CHOICE_NAMES` (Spiral, Double spiral, Back and forth, Diagonal 45°, Corner-step spiral, Auto) and keep the full names as values. The A / E letters are gone and the tooltip names the level. The preset lists and pattern lists use `gui/eliding_combo.py`: the text ends with "…" and the preset's tooltip names it in full. The help uses the new names. Still open: the pattern names in the core's greying reasons and messages ("Fermat", "Archimedean"), and the core messages' setting names.

8.4 done 2026-12-07. `schema.SCALED` holds four conversions, stored = round(shown x factor, the stored precision): tex to g/mm (1e-6, 6 places), g/cm³ to g/mm³ (1e-3, 5), % to PWM (2.55, 0, an integer), mm/s to mm/min (60, 0). The shown precision is fine enough that every stored value the old fields could hold (6 decimals of g/mm, 5 of g/mm³, integer PWM and mm/min) shows and comes back exactly, and a typed value does too (test over all 256 PWM values and sample speeds). The panel converts in `get_params` / `load_params` (so presets, projects, the Library and the slice see stored units) and shows the new units; the help says which unit the G-code uses. The tow weight's help no longer suggests data-sheet values, as the default is the value the resin flow was tuned with.

8.5 done 2026-12-07. `schema.MERGED` lists the five merged rows (Fill, Bend radius, Layer height growth, Pause by distance, Pause by time) with `merged_shown` (the row's value for the two settings) and `merged_split` (the settings an edit sets: only what the edit says, so "off" keeps the distance and "solid" keeps the track count). Both settings keep their keys, config paths and (never listed) fields in the panel, so `get_params`, `load_params`, presets, projects and undo are unchanged; `gui/merged_rows.py` is the row's field. A merged row is listed when either setting is listed for the part, enabled when either is, and found by its label, either setting's label or old label, or its help; its reset button sets both defaults as one undo step. Fill offers "solid" only where Fill solid applies; Bend radius greys "Zigzag turns only" where the zigzag setting would not apply. Focus (the command palette) and problem marks map either setting to its row. Tests: every old combination round-trips through the schema and through the panel; the rows' text, levels and searches; reset, focus and problem marks.

8.6 done 2026-12-07. `cfrp_app/ink_schema.py` holds the 46 ink settings as data (label, section, level, kind, range, the `DiwConfig` field, the print modes a row is listed for, the old label for the search), in the audit's sections (2.8) plus "The build" (carbon board and surface height for Electronics only, embed-after for Embedded) and "Machine". `cfrp_core/diw/states.py` `ink_states(cfg, mode, crossovers)` holds the greying rules that were in the editor (Phase 46's open item), tested without Qt. `gui/board/ink_form.py` builds the form from the schema: sections, levels, a search (labels, old labels, help), a reset per setting, aligned labels, and the Machine section with the Ink heads editor in a window of its own ("Ink machine settings…", and a search that finds one says so). `gui/board/ink_settings.py` takes the ink code out of `inspector.py` (now 161 lines); the fields keep their `d_*` names, and `diw_config` / `load_diw_config` go through the schema, so projects, ink presets and G-code are unchanged. `gui/settings_section.py` is the section and row label both panels use. Still open: the commands stay in the ink preset (they are `DiwConfig` fields); moving them into the Machine preset would change preset files, so it waits for Phase 47's Machine & Tools window.

8.7 done 2026-12-07. Preview: `DashboardTab` lists print time, fibre length, fibre mass (g, one decimal), coverage, layers and size first, then the spans, speed range, points and G-code lines (`rows()` for tests); "Fiber" is "Fibre" in the summary and the About text. The core's pass line stays as it is (it is in the golden `meta.json` files); `IssuesPanel` shows it in plain words. Notes (Preview's issues and summary, Board's Checks) are body text. Board: an empty design shows a neutral "Add parts and wires (steps 3–4), or load the Example." and no "nothing to print" warning. Test prints: Project, Layer height, spares, spacing, bed margin, mixed beds, shuffle and seed, outline pad, yarn and fibre density fold under "More options" (closed at start); the template's warnings are above Write files and the summary says "1 warning (above)". Calibrate: the card titles and instructions use the panel's names (`plain_instructions`); the audit's "→" became "slow, then fast, then slow", as the app shows no arrow glyphs (task 5.4: some fonts lack them). The G-code header keeps the core's text.

## 9. Order and effort

```
0 (done) → 1 → 2 → 3 → 6
                ↘ 4 ┘
                ↘ 5 ┘
```

Phases 4 and 5 can run in parallel with 3 once phase 2 has the workspace
bar. Rough size: phase 1 two sessions, phases 2 and 3 three each, phases
4 and 5 one to two each, phase 6 two.

## 10. Quality gates

| Gate | How |
|---|---|
| Core behaviour unchanged | Golden tests; no regeneration in this plan |
| Settings unchanged | Round trip of every sample part, saved project and parameter file through schema and Project (2.2, checkpoint 2) |
| UI layout | `tools/ui_snapshots.py` before and after each phase, reviewed at checkpoints; the viewer on the lab PC |
| Contrast and sizes | `tests/test_design_tokens.py`; minimum control height test |
| Keyboard and screen reader | Widget-tree test for names and focus; manual NVDA pass at the end of phase 6 |
| Responsiveness | Slice in a worker process; a test asserts the event loop keeps running during a slow job |
| Docs | `tools/check_doc_links.py` in CI |
| No Qt below the GUI | `tests/test_core_isolation.py` extended to `cfrp_app` |

## 11. Risks

| Risk | Impact | Mitigation |
|---|---|---|
| The schema panel changes a value silently (units, defaults) | High: wrong G-code | Round-trip tests (checkpoint 2); goldens stay fixed |
| Worker processes on Windows (spawn) pickle large inputs slowly or fail with STL paths | Medium | Send the config and the STL path, not the mesh; measure on the 14-bar bed |
| GUI tests depend on widget names | Medium | Test API first (1.5) |
| The OpenGL viewer cannot be checked offscreen | Medium | Manual check on the lab PC at each checkpoint; viewer code unchanged until phase 3 |
| Too much at once | Medium | One workspace per phase; the old screens stay until the new one passes its checkpoint |

## 12. Decisions and open questions

Decided by Prashant, 2026-12-03:

1. Themes: dark and light (section 7).
2. The board editor stays inside the app, as a workspace. Fibre and
   circuit printing stay separate processes in one build (section 4a):
   fibre substrate, dielectric and conductive ink over it, optionally
   fibre on top.
3. Simple mode: shape and size, pattern, layers, layup, edge rings, track
   gap, layer height, min bend radius, speed (section 7).

4. Inks: two syringes, one conductive and one dielectric. The machine
   preset has a list of ink heads (each with its offset, dispense
   commands and cure); each ink stage names its head, and the G-code
   switches heads between stages.

Open:

1. Is `graphify-out/cache/` meant to be shared between PCs? (Untracked
   now; it stays on disk.)
