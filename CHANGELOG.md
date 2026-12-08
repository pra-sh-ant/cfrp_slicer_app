# Changelog

All behaviour changes are listed here. Refactors that keep the golden
outputs identical are listed under "Internal".

## [Unreleased]

### Added (steps E1 and E2 of docs/PLAN_STL_ENGINE.md: load case and built-in solver)
- Load cases in the core: where the part is held (Fixture) and how it is
  loaded (Load, N), picked by geometry -- a hole by number (1 = largest),
  the faces on a plane, or the faces in a box -- so they survive
  re-meshing and turning the part. A load spreads by area, or as a pin
  bearing on the side of a hole it pushes against. `ProcessConfig` has
  `load_case` (None by default: slicing is unchanged) and `lamina`, a
  material card for one fibre layer (typical values, marked not measured,
  until the specimen library measures them). Both are kept in the project
  file and undo. Problems are reported in plain words ("Load 1: the part
  has 3 holes, so there is no hole 4.").
- A built-in structural solver (`cfrp_core/fea`), numpy only: plane stress
  on square pixels for flat parts, 3D on voxels a whole number of layers
  tall for meshes. Cells carry incompatible bending modes, so they do not
  lock: cantilever tip deflections are within 1 % of Timoshenko beam
  theory in 2D and 3D, and the patch test is exact. Solved matrix-free by
  conjugate gradients; about 60 k cells in 9 to 13 s on the benchmark
  meshes, with progress, cancel within a second, and a cache. Isotropic
  and fibre-layer (orthotropic, any angle) cells, mixed per cell.
- Five benchmark parts with their load cases (open-hole tension plate,
  pin-loaded lug, three-point bend beam with holes, L-bracket, hook), for
  the strength steps that follow. Flat outlines are extruded to watertight
  meshes without a triangulation library.

### Changed (phase 7 of docs/PLAN_REMAKE_2026-12.md: what phases 5 and 6 left open)
- Ink is a preset like Part, Fibre & resin and Machine (controls audit C8):
  Board's Ink settings start with an Ink picker (the five built-in inks,
  read-only, and your own) that says "Modified from …", resets, saves your
  copy and deletes it. It replaces the Ink profile row and the Ink preset
  fill-in. Ink profiles saved before are your ink presets. A preset holds
  the ink process, not the build's own settings (the ink layers' order,
  the carbon board, where the ink starts). Board's Easy step 6 lists the
  same inks, and the ink in use carries over to the next start. The
  insulation fill-in stays, as "Insulation material".
- Ink heads are edited in Board's Ink settings (at the end): tick "Several
  ink heads" and Head 1 starts from the one-head settings; add and remove
  heads, and set each one's name, tool command, offset, valve and UV
  commands, cure time and whether to pause to mount it. Each ink
  (insulation, ink, cover) is printed by one head, chosen per ink, so a
  setup the G-code writer would refuse cannot be made; a removed head's
  inks go to the first head. Before, a project's heads could only be kept,
  not changed.
- An ink issue's "Show on part" opens the first layer of the ink it is
  about: "ink is less than … inside the insulation" and "no dielectric
  layer" open the first insulation layer, a wire crossing a pad opens the
  first bridge layer. Before, every ink issue opened the first wires layer.
  The ink checks now return, beside each message, the ink it concerns
  (`"features"` in the DRC result: conductor, dielectric, crossover or
  none).

### Changed (phase 8 of docs/PLAN_REMAKE_2026-12.md: the UX audit of 2026-12-07)
- The settings are grouped by the preset that saves them: Part, Fibre layout,
  Top & bottom, Layers & seams, 3D moves and Holds & pauses are the part's;
  Fibre & resin and Speed are the fibre & resin preset's. "Modified from …"
  under a preset now points to whole sections. Pressure advance, the PA
  table and the pump-stall floor are under Fibre & resin (they were under
  Speed); Seam stagger and the adaptive layer heights under Layers & seams;
  the overhang and Mushroom moves under 3D moves. Settings, projects and
  G-code are unchanged.
- The machine's settings (bed size, edge margin, UV light, purge and approach)
  have their own window: "Machine settings…" in the Machine preset's menu or
  Edit > Machine Settings…. It lists all ten at any level. They are set once
  per machine, so they no longer sit in every part's list. Searching for one
  says where it is and opens the window on a click.
- Plainer setting names, in sentence case like the rest of the app: "Fibre
  pattern", "Nozzle height above the layer", "Start anchor", "Layer-change
  climb angle", "Resin flow", "Resin density", "Tow weight", "Lowest feeding
  speed", "Pressure advance by speed", "Speed in tight bends", "Position X",
  "Edge loop", "Print separate pieces" and others. No label carries an
  explanation in brackets any more; the help gives it. The old names are
  still found by the search (and by the command palette), and a slicing
  error that uses an old name still marks its setting.
- The pattern lists show short names: Spiral, Double spiral, Back and forth,
  Diagonal 45°, Corner-step spiral, Auto. Project files keep the full names.
- The "A" and "E" letters beside advanced and expert settings are gone; the
  setting's tooltip says its level.
- Long preset names end with "…" instead of being cut off mid-letter; the
  tooltip gives the whole name.
- Units as data sheets and people give them: tow weight in tex (was g/mm:
  4489 tex = 0.004489 g/mm), resin density in g/cm³ (1.15, was 0.00115
  g/mm³), UV power in % (88.2 %, was PWM 225 of 255), purge and approach
  speeds in mm/s (1 and 10, were 60 and 600 mm/min). Only the fields change:
  project files, presets and the G-code keep the old units, and a value
  shows and saves back unchanged.
- Four pairs of settings are one row each. Fill: a number of tracks, or
  "solid" below 1 (was Tracks per layer and Fill solid; no "solid" on a
  shell). Bend radius: Strict, Zigzag turns only or Allow tighter (was
  Strict bend radius and Zigzag keeps the bend radius). Pause by distance
  and Pause by time: "off" or a value (were a switch and a value each).
  Layer height growth: a switch and the % per layer (was Adaptive layer
  height and Layer height step). Project files and presets keep both
  settings, every old combination opens and saves back the same, and the
  old names still find the rows.
- Board's Ink settings are grouped like the part's: Ink & insulation, Lines,
  Spacing & checks, Speeds, Dispensing, Curing & drying, with Simple /
  Advanced / Expert, a search and a reset button per setting. Simple lists
  six settings under the ink preset. Surface height and "Board is carbon
  fibre" are listed for Electronics only, "Embed after layer" for Embedded.
  The printer's commands for the ink head (valve, tool, UV on and off), the
  head offset, the pause before the ink and the ink heads are in their own
  window, "Ink machine settings…". Projects, ink presets and G-code are
  unchanged.
- Preview's summary starts with what you plan with: print time, fibre length,
  fibre mass (in grams, one decimal: "11.2 g"), layers and size; the spans,
  points and G-code lines come last. "Fibre" everywhere. A clean slice says
  "One continuous stroke, every bend within the radius, no layer
  collisions." Notes are in body text; blue is kept for links.
- An empty board says "Add parts and wires (steps 3–4), or load the
  Example." instead of a yellow warning; Checks lists notes and wires in
  body text.
- Test prints: Simple shows the specimen, thickness, fibre levels and how
  many per level; the rest is under "More options". The template's warnings
  are shown above Write files, not at the end of the form.
- Calibrate cards use the panel's names ("Set Lowest feeding speed to…")
  and say "slow, then fast, then slow".

### Fixed (phase 8)
- Board's left panel (the Simple steps and the Advanced tools) was wider than
  its space, so the right edge of every field and button was cut off: the
  panel now takes the width of the page shown, the Selection buttons sit in
  two columns and the print mode list shortens long names.
- The help and two messages still sent you to the "PCB editor"; the
  workspace is called Board.
- Strict Bend Radius could drop almost a whole layer: when a layer began with
  a tight corner just past its start and its own hop from the last layer
  already crossed a hole, the repair ended the layer there (23 of 511 mm
  kept on a 90° zigzag layer of a plate with two close holes). It now
  starts the layer after the corner, as the climb replaces that hop anyway.
  Found by the random-outline property test.
- A zigzag layer (Oriented Serpentine, 45° Diagonal Hatch) on a part with
  holes could climb from the last layer's end straight over a hole (on a
  90 x 30 mm plate with three holes, up to 1.75 mm into a 4 mm hole). The
  detour search only hopped a few mm between the rings round holes and the
  outline, so mid-plate it found nothing; it now also takes longer straight
  hops on the part, and a start corner reached on the part comes before a
  nearer one that is not. Found by the random-outline property test.

### Fixed (phase 7)
- Board's Ink settings were wider than their panel at any window size, so
  the right edge of every field was cut off: the check boxes now take a
  whole row and long insulation names are shortened.

### Internal
- The tests set Qt's font folder themselves (`tests/conftest.py`, Windows):
  CI did not, so offscreen Qt measured text with fallback metrics and the
  two "fits a 1280-wide screen" tests failed there (the first CI run of
  0.2.0); a plain `pytest` now matches CI.

## [0.2.0] - 2026-12-04

The rebuilt desktop app (docs/PLAN_REMAKE_2026-12.md, phases 0 to 6): four
workspaces (Prepare, Preview, Board, Test prints) over a Qt-free application
layer (`src/cfrp_app/`: every setting as data, the project with undo,
presets, the slicing service in a worker process that a change cancels), a
design system with dark and light themes, the Library and test specimens,
the Board rebuilt, keyboard-only use and a screen-reader name on every
control (not yet tried with a real screen reader), a command palette,
and a Windows exe that CI builds and smoke-tests. The rebuild left the
golden G-code unchanged. The first numbered release in this file: it holds
everything listed below (the version was 0.1.0 before, never tagged).

### Fixed
- Fill Centre could stop the slice with a GEOS "unable to assign free hole
  to a shell" error (found on a heptagon, gap 1.07 mm, bend radius 2 mm):
  the laid track buffered into an invalid polygon. It is repaired before
  the centre's free area is worked out; other parts slice as before.
- Fill Centre after an inward Corner-Step Spiral (or Archimedean) could
  start on the far line of the centre fill when that corner was nearer by
  a hair, so the way in crossed the fill's own lines (found on a 48 x 30
  plate, gap 1.48 mm, bend radius 3 mm). The fill now starts where the way
  in crosses nothing, then the nearest; other parts slice as before.

### Changed (phase 6 of docs/PLAN_REMAKE_2026-12.md: finish and release)
- Screen readers name every control: each setting's field reads its label
  (before, only check boxes did), Board's ink settings and Selected fields
  read theirs, and the 3D view, the board drawing, the parts list, the
  tables, the G-code text and the panels say what they are and what they
  do. Fields that had no tooltip have one.
- Keyboard: a row of choices (the workspace bar, Simple / Advanced /
  Expert, Board's mode and tools, Preview's Summary / Fibre per layer /
  G-code, Specimens / Calibrate) is one Tab stop, on the chosen one; the
  arrow keys move along it and choose. Before, Tab stopped on its first
  button, whichever was chosen. Tables no longer keep the Tab key (it
  stuck in the Fibre levels table of Test prints); the arrow keys move
  between cells. Tab now reaches every control of each workspace.
- Command palette (Ctrl+K, View > Command palette): type part of any menu
  action or setting and press Enter. A setting opens Prepare with its field
  in view and focused, showing more settings if it is not listed at the
  level shown; a menu action that is not available yet says so.
- Help > Keyboard shortcuts lists every key: the menu shortcuts and the
  keys of the 3D view, the board drawing, the Layer stack and the rows of
  choices.
- View > Side panels (Ctrl+\) hides the settings, the Layer stack and
  Preview's details, so the 3D view fills the window; going to a setting or
  the Library shows them again. The window remembers this, and the widths
  of Prepare's and Preview's panels, for the next start.

- The Windows exe build moved to `packaging/` (`packaging/build_exe.py`,
  `packaging/cfrp_slicer.spec`, PyInstaller pinned in
  `packaging/requirements-build.txt`); it runs with any Python that has the
  requirements, not only `.venv`. One spec makes both the folder and the
  `--onefile` bundle (the old `--onefile` list left out `cfrp_app` and the
  slicing worker). `--smoke` slices the sample project with the built exe.
- `gui_app.py --smoke-slice OUT.gcode [PROJECT]` (and the exe): slice
  without showing the window, write the G-code, exit 0, or write OUT.log
  with the reason. CI builds the exe after the tests, smoke-slices the
  sample with it and keeps the bundle as a build artifact.
- Docs for 0.2.0: README with screenshots (`docs/images/`, made by
  `tools/readme_screenshots.py` on a desktop, so the 3D view is drawn) and
  a "Use" section with the workspaces and keys; ARCHITECTURE lists
  `src/cfrp_app/`, every `gui/` module, `tools/` and `packaging/`, and the
  slice through the worker process; SPEC section 14 describes the app.
  Help > About shows the version (0.2.0, the same number as `pyproject.toml`
  and `cfrp_core.__version__`).

### Fixed (phase 6)
- Esc in Board never stopped drawing a wire or outline: the window's Esc
  (stop the slice) took the key. It stops drawing (and leaves the tool or
  selection) when there is something to stop, and stops a slice otherwise.

### Changed (phase 5 of docs/PLAN_REMAKE_2026-12.md: Board)
- One undo for the app: Ctrl+Z / Ctrl+Y take back the last edit, board or
  settings, in the order they were made and from any workspace. Before,
  Undo in Board went through board edits only and elsewhere settings only.
  The status bar says what was undone ("Undid: edit board.").
- One outline: the board and the part are the same shape. Board opens on
  the part from Prepare (a flat part: plate, disc, hexagon, triangle or
  custom outline), and changing its size or outline in Prepare moves the
  board's edge and holes; Step 1 shows the board's size. Changing the
  board's edge or holes in Board makes the part that Custom Outline, with
  the holes and their bolt / drill / ring marks, so the fibre slice steers
  round them. Pads and wires never change the part; a 3D or STL part leaves
  the board alone. Each edit and the change it causes in the other view
  are one undo step. Board no longer opens on the example circuit
  (**Example** loads it).
- The build in the Layer Stack: a **Build** box at its top chooses what to
  print (Structural, Fibre only, Electronics only, Embedded; the same
  choice as Board's print mode) and lists the stages that makes, top
  first, each marked Fibre or Ink (for example "Ink · Wires · 1 layer").
  Clicking an ink stage opens Board on its Layers tab; a fibre stage opens
  the settings in Prepare. Slice in Prepare now prints the chosen build:
  a part with a circuit drawn in Board prints the fibre and the ink, as
  Slice in Board does. Fibre only, or a board without pads, wires or
  zones, slices the part alone as before; the box says so. Embedded on
  fewer than 2 fibre layers says to raise Total Layers.
- Two ink heads: an ink process can print the insulation from one
  dispenser and the silver from another (`heads` in the ink process or
  project file: each head's inks, tool command, offset, valve commands and
  UV cure). The G-code changes heads between their layers: the ink stops,
  the layer just printed is cured by its own head, the gantry lifts 10 mm,
  the printer pauses to mount the next head (unless that head's `pause` is
  off) and selects it; its moves carry its own offset. Without `heads` the
  ink G-code is the same as before. Board has no editor for heads yet: it
  keeps them as loaded and greys out the one-head fields they replace.
- Preview of a build of fibre and ink: one issue list, each issue marked
  **Fibre** or **Ink** in words (no more "DIW:" in front of the text), and
  each has **Show on part**: an ink issue goes to the first wires layer, an
  upper-laminate issue to its layer in the build. A **Build** box in the
  view's Show row shows the whole build, the fibre only, the ink only, or
  one stage ("Ink · Wires · layer 5"); Show on part brings back what a
  filter hid.
- Icons instead of symbol characters that some fonts lack (they showed as
  a box): the reset and preset-menu buttons, Earlier / Later in the ink
  Layers table and Rotate 90° are drawn icons in the theme's colours; the
  Checks list in Board starts its rows with a bullet instead of ℹ, and a
  fibre pattern's caution reads "Caution:". Board's Easy steps fold when
  done: Board once anything is on it, then Holes, Parts and Wires, each
  showing a check and what was done ("2  Holes · 4 holes"); click a step
  to open it again; a step that is no longer done opens.

### Changed (phase 4 of docs/PLAN_REMAKE_2026-12.md: Specimens)
- Test prints > Specimens opens on a job that fits the bed: D7264 flexure
  bars, 1.6 mm thick. The summary under the form names the machine in use
  and its bed size.
- Too many specimens for the bed is said once, at Per level, with the
  counts ("Too many for the bed: 14 fit (2 across x 7 down), 42 asked
  for") and a button that sets as many as fit, keeping the spares ("Use
  12 per level"). The bed preview draws the specimens that fit ("Bed
  preview: 14 of 42 fit").
  Other faults are one line under the form.
- The bed preview is drawn in the app's colours (dark on the dark theme);
  the map saved with the files stays black on white.
- Yarn and Fibre density, which only feed the nominal Vf, read "Not set"
  until filled in, instead of "0.0 tex" and "0.00 g/cm³".
- Write files shows one row per file (waiting, slicing…, written with its
  name, or failed / not written) and a bar counting the files; the list
  stays until the next edit.
- Test prints > Calibrate: each card says which setting its coupon measures
  ("Measures: Min Bend Radius (mm)") and has a field for the value read off
  the print (empty until typed; Save checks the setting's range). Save to
  material sets it, as an undoable edit, and keeps it in the user's fibre &
  resin preset: the chosen copy, or "<name> (calibrated)" made from a
  built-in preset, which later measurements also go to. The card says where
  it went.

### Changed (controls audit, docs/AUDIT_CONTROLS_2026-12.md: tasks C1 to C9)
- Ctrl+S saves the project (part settings, board, specimen job), not only
  the settings: before, a user who pressed Ctrl+S and reopened the file
  had lost the board. The File menu reads Open… (Ctrl+O, opens projects
  and settings files), Open Recent, Save, Save As… (Ctrl+Shift+S),
  Import STL / OBJ…, Slice, Export ▸ and Quit. Reset to Defaults is in the
  Edit menu and can be undone.
- One place per output: File > Export lists G-code… (Ctrl+E), Report…,
  Trajectory CSV…, Image of the view… and Settings only (.json)…. The
  G-code page's Save and CSV buttons, the 3D view's Save image… and the
  status bar's Cancel are gone.
- The bar's primary button does the next step: Slice in Prepare and Board,
  Export G-code… in Preview once the slice is current (with More for the
  other exports), Cancel while slicing (Esc too). Test prints show neither
  it nor Auto-slice.
- Specimens and Calibrate are one workspace, Test prints (Ctrl+4), with a
  Specimens / Calibrate switch. The bar reads Prepare, Preview, Board,
  Test prints.
- One list of saved parts: a part saved in the Library appears in the Part
  preset list, and a Part preset saved there appears under My parts (both
  keep the outline and STL file). Part presets saved as JSON by earlier
  versions move to the Library's parts folder the first time the list is
  read. The Library's Load reads Use part; the wind turbine kit is a Kits
  entry in the Library (was File > Wind Turbine Kit…).
- Preview: Travel shows only when the result has ink travel (a fibre part
  is one stroke); Resin only in Feature colours; Measure sits with the
  camera buttons. The issue count is the issue-list button ("1 issue,
  2 notes"); the summary no longer repeats it.
- Board: Simple / Advanced (was Easy / Advanced) at the top of the left
  panel; Open and Save of board files are in Import / export (the project
  holds the board); Undo and Redo are Ctrl+Z / Ctrl+Y and the Edit menu;
  one Rotate 90° button (R, Shift+R the other way); Copy and Paste are on
  the right-click menu, Duplicate stays a button; How to… is a popover
  instead of a side tab; both auto-route buttons read Auto-route
  connections. The bar's Slice slices the board in this workspace (the two
  Slice board buttons are gone). The Board fits a 1280 px wide screen (was
  1611 px).
- "Board is carbon fibre" follows the print mode: ticked and greyed for
  Structural, Fibre only and Embedded; only Electronics only asks, and the
  answer comes back when you switch back to it.
- Specimens: Seed shows only with Shuffle levels; the file list only when
  there is more than one file.
- Every button has a tooltip, and a name where it shows only a glyph; the
  preset ↺ and each setting's ↺ say what they do even before a change; the
  Theme choices have their own tooltips.

### Changed (phase 3 of docs/PLAN_REMAKE_2026-12.md: Preview and slicing)
- Slicing runs in a separate worker process. Cancel (or Esc) stops a slice
  at once, also a long STL or blade slice (before, the window waited for it
  to finish in the background). The status bar shows the step: Reading the
  settings, Slicing, Building the 3D view. The worker stays started between
  slices; a slice that crashes it is reported and the next slice gets a new
  one.
- The Preview header shows the slice's status once (Pass / Warning / Fail
  pill; the status bar no longer repeats it). Each issue that names a layer
  has a "Show on part" button that moves the layer slider there; the fix
  hint sits under its issue. Issue icons are drawn (some fonts showed a box).
- After a slice, changing a setting shows "Settings changed since this
  slice" with a "Slice again" button, until the next slice comes back.
- Preview shows its details beside the 3D view instead of in tabs: a side
  panel with Summary (was Dashboard), Fibre per layer and G-code. The part
  stays in sight while you read the numbers; Prepare shows the 3D view only.
- New Fibre per layer chart: one bar per layer, the metres of tow laid on
  it, with the total; hover a bar for its value and share, or press Table
  for the numbers. The layers add up to the slice's Fiber length.
- The 3D view's display switches (Lower layers, Outlines, Resin, Part,
  Measure, Travel, Problems, Cavities) are labelled toggle buttons on their
  own "Show:" row instead of check boxes; Ortho is one too. Play reads
  Pause while playing.
- Prepare and Preview fit a 1280 px wide screen, also with the Layer Stack
  open (the hover readout under the 3D view needs less width).
- Summary notes start with a bullet; the info glyph showed as a box in some
  fonts.
- Screen readers say when a slice comes back, though the focus is
  elsewhere: "Slice finished: Pass, 3 notes" (polite: after what the reader
  is saying), or "Slice failed: …" (at once). Needs Qt 6.8 or later.

### Changed (phase 2 of docs/PLAN_REMAKE_2026-12.md: workspaces)
- The top tabs and the toolbar are replaced by one workspace bar: Prepare,
  Preview, Specimens, Board and Calibrate (Ctrl+1 to Ctrl+5), with Slice
  (F5) as the one primary button and Auto-slice next to it.
- Prepare is the settings (and Library, Ctrl+L) beside the 3D view; Preview
  is the 3D view, Dashboard and G-code after a slice. Slice opens Preview.
- Calibrate is a page of its own: each coupon with how to print and read it,
  a button per coupon and one to write them all. The Tools menu is gone;
  its entries are workspaces or in View and File.
- Settings show Simple / Advanced / Expert (top of the settings pane,
  remembered). A new install starts in Simple: about a dozen rows for a
  plate. Search finds a setting at any level; rows above Simple carry an
  A or E badge.
- A setting that differs from its default shows its label in bold blue and
  a reset button (↺) that puts the default back (one undo step).
- One label column for every section; labels wrap instead of being cut
  off at 360 px. A switch shows its short name in the label column (click
  the name to flip it); the explanation in brackets is in its tooltip.
- Three preset pickers on top of the settings: Part, Fibre & resin and
  Machine. Built-in presets (Plate 135 x 25, Starting values, Default bed
  180 x 220, CFRP printer 180 x 180) are read-only; change a value and the
  picker says "Modified from …: Track Gap" with a reset button; ⋯ > Save
  as… makes your copy (it remembers which preset it came from). Profiles
  saved by earlier versions appear as your presets. The Fibre & resin and
  Machine choices are remembered for the next start. The Profile rows in
  the Fibre & Resin and Machine sections are gone.
- The first start opens on the Library. With nothing picked it shows how
  to start: pick a sample, specimen or coupon, open an STL file, or set up
  a plate in Settings. Its action button is no longer styled as a primary
  button (Slice is the one primary action).
- The Height Ranges text box is replaced by the Layer Stack beside the 3D
  view: the part's height ranges as groups on a vertical bar, bottom
  first, with the part's own settings shown as gaps. Add (or click a gap),
  Split, Merge up, Delete and Clear; per group set From / To, pattern,
  layup, Edge Rings and Fill. Each edit is one undo step. Existing
  height-range text loads into groups and is written back in the same
  words, so saved projects slice the same. The stack folds to a
  "Layer stack" button (remembered).
- Hold Points, PA Table, Bolt Holes and Drill After Curing are tables
  instead of text boxes: one row per entry (Hold Points: height, hold time,
  cut; PA Table: speed, advance; holes: the hole number), a × per row and
  "+ Add". A row the slicer would refuse is not taken and the table says
  why. Stored text is kept exactly until a row is edited; edited rows are
  written in the form the help shows (`40: 20 s; 80: 30 s, cut`,
  `5:1, 10:3`, `1, 3`), which the slicer reads to the same values.

### Changed (phase 1 of docs/PLAN_REMAKE_2026-12.md: design system)
- Light theme next to the dark one: View > Theme > System / Dark / Light,
  applied at once and remembered. System follows the Windows setting.
- Unchecked check boxes now show their box (they were invisible on the dark
  background); check boxes, radio buttons and spin-box arrows have drawn
  indicators; every control is at least 24 px high.
- Contrast raised to WCAG AA: the primary button (white on blue was 3.2:1,
  now 5.5:1), input borders (1.6:1, now 3.6:1 on the window, 3.2:1 on a field)
  and muted text.
- The style sheet is set on the application, so dialogs and pop-ups match.

### Internal
- `cfrp_app.history.History.record(cmd)` keeps a step a widget already
  made. `ControlsPanel` and `PcbEditor` record their steps in a `History`
  (`use_history`); the main window gives both the same one (task 5.2).
  `PcbEditor.show_design` shows a design without recording it.
- `cfrp_app.outline_link` (no Qt): `board_for_part`, `part_for_board`,
  `same_outline`, `FLAT_SHAPES`. `History.join(step, cmd)` makes a change
  that followed a step part of it; `History.replaying` is set while undo
  and redo run; `History.top`. `ControlsPanel.take_linked`,
  `apply_part_outline` and `step_recorded`; `PcbEditor.board_step` and
  `show_board_size` (task 5.3a).
- `cfrp_app.project.build_stages(mode, layers, board, diw)`: a build's
  stages, bottom first (`Project.stack` uses it). `gui/build_stack.py`
  (`BuildStackBox`) shows them; `PcbEditor.mode_changed` (task 5.3b).
- `cfrp_core.diw.InkHead`; `DiwConfig.heads`, `head_for(feature)` and
  `own_head` (the one head the flat settings describe). Each ink must have
  exactly one head when heads are set (task 5.3d).
- `gui.toolpath_mesh`: `cut_ranges`, `tool_ranges`, `build_stages`
  (`BuildStage`); `ToolpathItem.set_ranges(..., hidden)`; `ViewerGL`
  `build_choices`, `build_filter`, `set_build_filter`, `hidden_ranges`. A
  validation dict may carry `process` and `layer` per message
  (`IssuesPanel.set_result`, `Issue.process`). `cfrp_app.project.INK_NAMES`
  (was private) (task 5.3c).
- `gui/design/icons.py`: `icon(name, role)` and `set_icon(button, name,
  role)` (redrawn on a theme change); SVGs with `currentColor` in
  `gui/design/icons/`. `gui.board.common.StepBox`; `PcbEditor.easy_steps`
  and `show_steps`. A test keeps symbol glyphs out of buttons, labels,
  actions, group titles and lists (task 5.4).
- The board editor is the `gui/board/` package (remake plan task 5.1):
  `gui/pcb_editor.py` (1,804 lines) split by job into `editor`, `canvas`,
  `palette`, `inspector`, `commands`, `render`, `files` and `common`, none
  over 500 lines. `PcbEditor` gets the moved methods, unchanged, from
  mixins; import it from `gui.board`. Screenshots are pixel-identical.
- `cfrp_core.specimens.layout.DoesNotFit` (a ValueError with the counts,
  same message as before) and `fitting_job()` (the job cut down to what
  the bed holds); `MAP_LINE` / `MAP_GUIDE` name the map's two colours so
  the GUI can redraw it in theme colours. `tests/test_gui_specimens.py`
  covers tasks 4.1 and 4.2. `make_specimen_job(progress=...)` reports each
  file as it starts and ends; `file_levels(job)` lists the files' level
  codes before slicing. `cfrp_core.calibration.MEASURES` maps each coupon
  to the setting it measures; `cfrp_app.presets.record_measurement` and
  `PresetPicker.record` keep a measured value in the user's material copy.
- `cfrp_app.presets` stores the user's Part presets as the Library's saved
  parts (`cfrp_core.library.my_parts`, `save_part`); `PresetPicker` takes
  `save_values` and emits `list_changed`. `gui/print_tests_page.py` is the
  Test prints page. `PcbEditor.request_slice()` is public (the bar calls
  it); `context_actions()`, `import_export_actions()`, `side_tab_names()`
  and `guide_text()` are for tests. `tests/test_gui_controls.py` covers
  C1 to C9, including a walk over every button for a name and a tooltip.
- `cfrp_core.pipeline.fibre_per_layer(trajectory)`: mm of fibre per
  layer, by the rule the Fiber length total uses (a layer change counts as
  none). `gui/fibre_chart.py` (`FibreChart`) draws it. `ResultsPanel` has
  `side_pages()`, `show_side(key)`, `side_page()`, `side_shown()` and a
  public `show_layer(layer)`; no `QTabWidget` any more. Toggle buttons in
  the viewer are `QToolButton#chip`. Theme-change hooks in the chart and
  the Layer Stack are bound methods, so a deleted widget is not repainted.
- `ResultsPanel.update(result)` is now `show_result(result)`: it hid Qt's
  own `QWidget.update()`, so a theme change failed on a top-level panel.
  `IssuesPanel` keeps its issues as `Issue` rows (`issues()`,
  `show_issue(i)`, `set_stale`).
- `cfrp_app/jobs.py` (no Qt): `JobService` runs "module:function" jobs in
  a warm spawn worker process; progress, results and `JobError`s
  (config / input / internal / crashed) come back as `Message`s.
  `gui/slice_task.py` is the slice it runs; `gui/slice_runner.py`
  (`SliceRunner`) polls it for the window. `gui/slicer_worker.py` (the
  QThread) is gone. `gui_app.py` calls `multiprocessing.freeze_support()`
  and the PyInstaller spec lists `gui.slice_task`.
- `cfrp_app/layer_stack.py` (no Qt): height-range text <-> groups and the
  edits (add, split, merge up, remove, change), using the core's parser;
  `gui/fibre_stack.py` (`LayerStackPanel`). `ControlsPanel.commit_setting`
  writes one setting as its own undo step (used by reset and the stack).
- `cfrp_app/text_tables.py` (no Qt): the four list settings as rows, read
  with the core's parsers; `gui/text_table.py` (`TextTable`, which the
  panel treats as a text field).
- `cfrp_app/presets.py` (no Qt) with the built-in presets in
  `cfrp_app/preset_data/`; `gui/preset_picker.py`. Part / Fibre & resin /
  Machine split every single-value setting with no overlap (tested).
- The settings panel builds its rows from `cfrp_app.schema` (one loop, in
  schema order) instead of eight hand-written sections; the schema gained
  text-field placeholders and a switch's short name. Widget attribute
  names, `get_params` and `load_params` are unchanged.
- `gui/shell/workspace_bar.py`, `gui/calibrate_page.py`;
  `cfrp_core.calibration.coupon_instructions(kind)` (the header text of a
  coupon). `MainWindow.show_workspace`, `workspace`, `show_library`,
  `slice_now`. The theme manager skips re-applying an unchanged style
  sheet, and the GUI test window is disposed after each test (the suite
  had slowed to minutes as windows piled up).
- `src/cfrp_app/` (new, no Qt): `schema.py` holds every fibre setting as
  data (key, label, section, kind, range, default, unit, config path,
  Simple / Advanced / Expert level, shapes and show-when rules, value
  conversions). The settings panel takes its shape groups and pattern lists
  from it; `tests/test_schema.py` checks it against the panel row by row.
  `cfrp_core.legacy.config_path(key)` names a setting's config field.
- `cfrp_app/project.py` and `history.py` (no Qt): one Project document
  (fibre settings, board design, ink settings, print mode, specimen job)
  with undo and redo as commands, typing in one field merged into one step,
  and a dirty flag from the save point. One outline: with a board, its
  outline and holes are the part's, and `set_outline` changes both in one
  step. `Project.stack()` gives the build as stages, bottom first, each
  fibre or ink (fibre only, electronics, structural, embedded), checked
  against what the core slices. Files stay `.cfrpproj`; `tests/test_project.py`
  round-trips the sample project, a board file and every golden parameter
  file. Not yet used by the GUI (phase 2).
- Test API: `ControlsPanel.setting(key)`, `set_setting(key, value)` (as a
  user would: signals fire, undo records it; a choice not in the list or a
  number out of range raises), `setting_enabled`, `setting_label`,
  `setting_tooltip`, `setting_marked`, `choices`, `sections`,
  `search_settings`, `pattern_caution`; `MainWindow.setting` /
  `set_setting`. The GUI tests use setting keys, not widget attribute
  names (a test keeps it so), so the panel can be rebuilt in phase 2.
- `gui/design/`: `tokens.py` (colour roles of both themes, spacing, type and
  size scales, WCAG contrast check; no Qt), `style.py` (style sheet from the
  tokens), `runtime.py` (theme manager, `color(role)`, `set_tone`,
  `set_problem`), `icons/`. `gui/theme.py` kept as a shim.
- No colour literal left in `gui/` outside `gui/design/`: status pills, issue
  lists, problem marks, the viewer legend and background, the range slider
  and the PCB canvas take theme roles and repaint on a switch.
- `tests/test_design_tokens.py`: contrast of every declared pair in both
  themes, the literal scan, visible unchecked indicators, 24 px controls,
  theme switch. `tools/ui_snapshots.py --theme both`.

### Internal (repo cleanup, phase 0 of docs/PLAN_REMAKE_2026-12.md)
- `docs/PLAN_REMAKE_2026-12.md`: UI audit of the running app (screenshots,
  contrast measured from the theme), code and file audit, and the plan to
  remake the GUI in place (phases 0 to 5).
- Root cleaned: `biswindmill.cfrpproj` moved to `samples/`; the four print
  outputs (`bis`, `dome6060`, `domecone`, `ring base` .gcode) untracked
  and moved to `samples/outputs/` (ignored); root `*.gcode` ignored.
- `graphify-out/cache/` untracked and ignored (local AST cache; the graph
  and its report stay committed).
- Docs: `docs/README.md` index (current vs archive); the stale copy
  `upgrade-plan-phases-43-49-answered.md` removed; the finished settings
  audit moved to `docs/archive/`; links updated.
- `tools/check_doc_links.py` (new CI step): every Markdown link, and every
  backticked repo path outside plans and history, must resolve.
- `tools/ui_snapshots.py`: offscreen screenshots of every workspace, for
  before/after checks of UI work.
- The two property tests that fail on the open Strict-Bend-Radius recipe
  crossings (docs/PLAN_SPECIMEN_LIBRARY.md section 15) are marked
  `xfail(strict=False)` with that reason; full suite 642 passed, 2 xfailed.

### Added (specimens as single parts)
- Library > Test specimens > **Load as part**: any specimen template
  (D7264 bar, D2344 short-beam, D3039 tensile, D150 coupon, D570 bar and
  disc) loads into Settings as one part to slice with the usual Slice
  button: the nominal outline grown by the serpentine pad, Oriented
  Serpentine at the template's layup, no edge rings, Strict Bend Radius
  off, layers = the standard's thickness / the layer height in use (D2344:
  the middle of its 2 to 6 mm range; no thickness named: 2 mm). Track gap,
  min bend radius and layer height stay as set. The detail line gives the
  size and layers, and says when the part is larger than the bed (the
  250 mm D3039 bars). `cfrp_core.library.specimen_part`.

### Added (Library and Test Specimens tab)
- **Library** tab beside Settings (Ctrl+L, or the toolbar's Library): every
  part to start from in one searchable list: test specimens (Add to bed),
  calibration coupons (Write G-code, one coupon), sample parts (Load: flat
  bar, cross-ply and quasi-isotropic plates, disc, hexagon, tube, dome,
  mushroom, blade, hub) and My parts (Load, Delete). *Save current as part*
  keeps the part settings in use; loading a part keeps the machine and
  fibre / resin settings. Double-click or Enter runs an item's action.
  The list comes from `cfrp_core.library` (UI-free).
- **Test Specimens** tab (was a dialog; the dialog stays under Tools): the
  job form beside a live bed map of every file it will write, redrawn on
  each change without slicing (`specimens.preview_job`, ~3 ms). The footer
  always shows one line saying what will print or why not; Write files
  slices in the background and shows the first bed in the 3D viewer.
  Write files is off whenever the bed cannot be laid out (before, a bed
  too big for the plate only failed after slicing).

### Added (test specimen library: pad choice, discs)
- Specimen jobs take `pad`: "nominal" (as before: fibre on the outline to
  within half a gap, small specimens under-filled) or "fill" (grown by the
  whole U-turn inset: worst layer 96 to 99 % covered, but the laid part is
  larger, e.g. a 24 x 8 mm short-beam bar 30 x 9.3 mm). In the dialog as
  *Outline pad*.
- Disc specimens (a Circle part; cylinders on a bed; circles on the bed
  map), and the bundled D570-WATER-DISC (50.8 mm).

### Added (test specimen library, steps S3 to S5)
- Mixed fibre levels on one bed (`mix_levels`): every specimen in one
  stroke, each filled at its own level's track gap (new internal geometry
  field `island_track_gaps`; no GUI setting), levels shuffled over the slots
  by the seed. Levels on one bed must share a layup.
- *Tools > Test Specimens…*: pick the specimen, thickness, layer height,
  fibre levels (gap, layup), count, spares, spacing, seed, yarn tex and
  density; the dialog shows what will print (sizes, layers, pad, warnings;
  red when it does not fit) and writes the same files as
  `tools/make_specimens.py`, then shows the first bed in the viewer.
  *Save as template…* keeps a copy of a template under your own id. The
  last job is saved in the project file (`specimen_job`; old files load
  unchanged).
- Each specimen row has `coverage_min`: the worst layer's share of the
  nominal outline covered by fibre. Below 85 % the report says LOW: e.g. a
  2 mm short-beam bar (12 x 4 mm) at r_min 3 mm reaches only 41 to 60 %,
  the inset for the U-turns leaving no room.
- `tools/validation_sweep.py` (and CI's quick sweep) slices a D7264 bed and
  a mixed D2344 bed; a tight turn in a gauge zone or low coverage fails it.

### Added (test specimen library, step S2: beds)
- A specimen job with more than one specimen per level (or spares) prints
  a bed of them in one stroke, one fibre level per file, laid out in a grid
  inside the bed's margin (`specimens/layout.py`). Every specimen's start is
  commented in the G-code (`; SPECIMEN ML01-H-B3 START`); the CSV has one
  row per specimen (yarn length, nominal Vf, turns under r_min and in the
  gauge zone; `role` test or spare); `_bedmap.svg` shows the bed 1:1 with
  every ID for labelling; `_report.txt` accounts for all the yarn
  (specimens, bridges, the rest) and lists the checks.

### Added (test specimen library, step S1; see docs/PLAN_SPECIMEN_LIBRARY.md)
- `cfrp_core.specimens`: standard test specimens as templates (ASTM D7264
  flexure, D2344 short-beam, D3039 tensile 0 / 90 / balanced, D150
  dielectric, D570 water), size rules in terms of thickness, gauge zones,
  and user templates in `~/.cfrp_slicer/specimens/`.
- Traceable names: specimen ID (`H-B3`), trace ID (`ML01-H-B3`) and job
  file names that parse back into every setting.
- `tools/make_specimens.py`: one specimen per fibre level, as G-code with a
  specimen header plus a CSV row (yarn length, nominal Vf, turns under the
  min bend radius, turns inside the gauge zone). The specimen outline is
  grown by `max(r_min, gap) - gap/2` per side so Oriented Serpentine's fibre
  reaches the nominal outline (without it a 13 mm bar came out about 7 mm).
- `tools/make_specimen_bed_stl.py`: an STL of a bed of bars (padded the same
  way) for slicing many bars in one stroke with STL Import and Print All
  Islands, until beds come to the library (step S2).

### Fixed (several pieces in one stroke; found slicing a bed of test bars)
- Serpentine islands (Print All Islands, pieces split by holes): the stroke
  enters each piece at whichever of its four corners it can reach without
  crossing the piece or the track already laid, or along the outer track
  ring when none is clear; it no longer drives over a piece already filled
  to reach the next; and leaving a piece it goes round the ring the way that
  crosses nothing. A bed of 14 bars at 0.6 mm gap had up to 105 crossings on
  one layer; now none outside the layer-change ramps on layers 3 to 5. Jumps
  between pieces can be longer (more bridge to trim). Single-piece parts
  are unchanged (golden outputs identical).
- "Disjointed Z-Seam" no longer fails a layer change whose climb steps are
  wider than a narrow track gap (every part at 0.6 mm gap could fail); a
  layer start without a climb is still checked against the gap.

### Changed (settings panel audit; see docs/archive/AUDIT_SETTINGS_2026-11.md)
- The settings panel has eight sections that follow the saved profiles:
  Part, Fibre Path, Skins, Fibre & Resin, Speed, Layer Changes, Holds &
  Pauses, Machine (Placement, Mushroom Test, G-code Start and Seams &
  Transitions are folded in; Fibre & Resin + Speed are the material profile,
  Machine the machine profile). Rows of other kinds of part are hidden, not
  greyed; sub-settings of a switch that is off are hidden until it is on.
- **First Layer Solid** is gone from the panel: Solid Bottom Layers = 1 does
  the same (default 1). Old files with it load as one bottom skin. On STL
  parts a bottom skin also covers overhang undersides.
- **Stem Top** (Mushroom) is the same row as the shell's Height (Z); the
  label follows the shape. **Zigzag turns at Min Bend Radius** is hidden
  while Strict Bend Radius is on (it could not change anything then).
- `wall_thickness` is removed from `GeometryConfig` and the legacy keys:
  nothing read it. Saved files with it still load.
- **Reset to Defaults** restores every setting (it skipped the blade, hub,
  holds, adaptive-layer, PA-table and STL keys) and clears the STL file and
  custom outline. The About dialog no longer lists "Phases 0-21".
- Knowledge graph of the code and docs in `graphify-out/` (`graph.html`).

### Added (Wind turbine: blade, hub, kit; holds and pauses; brim; adaptive layer height)
- **Wind Turbine Blade (Z)** shape: a blade standing on its root, laid as one
  helical stroke to the tip like the other Z shells. The root is printed first
  and straight, Root Length long (default 30 mm): a rounded rectangle (Root
  Width x Root Thickness, default 50 x 28 mm) whose flat faces the hub clamps,
  a square (Root Width a side), or Round (Outer Radius). Above it, Height (Z)
  of blade: the root blends into a NACA 4-digit airfoil (2 % camber) over the
  first 30 %, then the chord tapers from Max Chord (default 80 mm) to Tip
  Chord and the twist falls to 0 at the tip. The airfoil is set at Pitch
  (default 4 degrees) + twist against the root's faces, so every blade comes
  out at the same angle (`geometry/blade.py`). The trailing edge is cut blunt,
  2 x (1.05 x Min Bend Radius + Track Gap) thick, so the tow can turn round
  it; the notes say so, and warn when the root transition leans out more than
  45 degrees (its outer rings lie partly over air).
- Each blade layer is its rings laid as exact laps, joined by lane changes on
  the upper surface's flattest stretch (as Corner-Step's stitched rings), and
  the layers by a lane change along the last lap (`layers/revolve.py`,
  `_ring_connector`). Blending ring into ring, as the Archimedean spiral does,
  bent far tighter than either ring near the blunt trailing edge, where each
  ring is cut back well short of the one outside it. Fermat is not offered on
  the blade or the hub (a note says so if a saved project asks for it); Seam
  Stagger does not apply to the blade.
- **Wind Turbine Hub** shape: a disc, printed twice, that clamps the blades'
  roots between it (one disc in front, one behind, Root Thickness apart), with
  two screws beside each root through both discs (`geometry/hub.py`). Settings:
  Blades (2-6), Shaft Hole (printed, default 8 mm), Screw Size (default M4),
  Disc Thickness (default 4 mm); its seats come from the blade's root
  settings. The layout keeps the seats apart and clear of the shaft coupler,
  every screw 2.5 x its size from the others and 3 x from the edge. The disc
  is laid as a short Z shell, rings from its edge in to the shaft hole in one
  helical stroke: as a flat Archimedean laminate with Strict Bend Radius the
  disc dropped whole layers at some sizes (the inside-out layers that start
  round the small shaft hole). The screw holes are drilled after curing (the
  fibre runs over them); the notes list where, which drill and which screw.
- **Wind Turbine Kit** (Tools menu): writes matching projects for the blade,
  the hub disc and a nose cone (Conical Dome (Z) sized to cover the screw
  heads), the hub's 1:1 drilling template (SVG, with each root's seat and its
  leading edge's direction) and assembly notes (what to print, buy and drill,
  how it goes together), all from the current settings (`turbine.py`).
  `tools/make_turbine_kit.py FOLDER --gcode` does the same and slices every
  part.
- **Hold Points** (new Holds & Pauses section, any part): e.g. `40: 20 s; 80:
  30 s, cut`. Where the stroke first reaches each height (mm above the first
  layer) the head holds still with the UV on (`G4`), so the tow cures where it
  lies; with `cut`, the UV goes off and the printer pauses (`M0`) so the fibre
  can be cut there, then the UV comes back on and tacks the tow (`G4 P500`)
  before the stroke goes on. The path itself stays one stroke; the notes say
  where each hold landed, and print time counts the holds (`holds.py`).
- **Cleaning pauses** (Holds & Pauses, any part, off by default): Pause by
  Distance (every so many metres of path) and / or Pause by Time (every so
  many minutes of printing). At each, the UV goes off and the head stays
  exactly where it is for Pause Length (default 10 s) to clean a clogging
  nozzle, then the UV comes back on and tacks the tow. None in the last half
  interval; print time counts them.
- **Brim Rings** (the blade, off by default): rings round the first layer, a
  track gap apart, flat on the bed, laid first and leading into the part in
  the same stroke, for a blade one track thick to grip the bed. Trim them off
  after curing.
- **Adaptive Layer Height** (Z shells, off by default): each layer Layer Height
  Step % taller than the one before (negative: thinner), from Layer Height up
  to Layer Height Limit; each layer's resin follows its height. Layers of one
  height can stack up taller than planned and meet the nozzle. The notes say
  how many layers it made.
- Known limit: a blade whose root transition changes a lot from one layer to
  the next (a short blade at thick layers, e.g. 24 mm at 1 mm) can show a
  crossing where consecutive inner rings cross each other.

### Fixed (G-code)
- **G2/G3 arcs written the wrong way round.** The G-code writer chose clockwise
  (G2) or anticlockwise (G3) from the open point chain's shoelace sum, which
  measures the turn round the machine origin, not round the arc's centre:
  about 40 % of arcs (every arc on the side of a curve facing the origin) had
  the wrong direction, so the firmware and G-code viewers such as Repetier
  Host went the long way round, nearly a full circle, instead of along the
  path. The slicer's own 3D view draws the path points, so it looked right.
  The direction now comes from the turn round the arc's centre
  (`gcode/writer.py`).
- **Arcs of a whole lap, and arcs whose ends sat at two radii.** An arc could
  run a full ring (round shells, the hub disc) and end a hair past its start:
  the firmware then drew a sliver instead of the lap. Arcs now turn one way
  and less than half a turn. Their centre was fitted through three points, so
  start and end could sit up to 0.02 mm off one radius (GRBL-style firmware
  refuses that); the centre now sits at one radius from both ends (within
  0.002 mm as written), and the arc is shortened until its points still fit.
- **Resin one move late, and moves dropped.** A point's `dist` from the speed
  planner is the step to the next point, but the writer read it as the move
  into the point: every move got the next move's resin (a long connector
  starved, the short step after it a blob of the connector's resin; in a
  zigzag part up to 129 mm worth in one 0.15 mm step), a point whose next
  point sat on top of it was not moved to (an arc after it then started from
  where the head was not: up to 129 mm off the path in zigzag parts), and the
  path's last move was never written. The writer now takes each move's
  length from the coordinates. Total resin changes by under 3 % (zigzags
  less, spirals 0.01-0.1 % more: the last move).
- `tests/test_gcode_arcs.py` reads the written G-code back: every arc against
  the points it replaces, one radius, under half a turn, each move's resin
  from its own length, no move dropped. The 21 golden G-code files were
  regenerated deliberately (their trajectories and checks are unchanged).
  Re-slice and save G-code saved before these fixes.

### Added (Phase 45, last part: material limits, STL property test)
- Profiles carry the cure: a material profile saves the resin's Cure Dose, a
  machine profile the head's LED Irradiance and Spot Length; together they cap
  the speed (above). The recipe already follows the material's bend radius and
  track gap: an STL slice too narrow for zigzag lines at that radius gets rings
  along its walls.
- **Property test** on random extruded STL parts with bores
  (`tests/test_property_stl_phase45.py`; Edge Rings, Wrap Holes, zigzag or
  Fermat core, strict on): one stroke, Z never drops, no layer crosses itself,
  no fibre over a bore or off the part, no bend under r_min. `STL_EXAMPLES=200`
  runs it longer.

### Phase 45 against its plan
- Met: recipe per slice (narrow walls get rings), bores wrapped in turn, height
  ranges and load direction, overhangs found, slowed and reported, the UV dose
  cap, material limits, the property test.
- Partly: "the 25 test meshes have no new Fails or crossings and more coverage
  per slice" -- of the 13 audit meshes with Edge Rings 2, strict zigzag
  coverage rises (0.16 -> 0.3), Fermat and strict-off coverage falls a little,
  and two cases get worse (the tray's climbs, one crossing on the bored plate,
  see the known limits above). Overhang spans are reported, not left out: one
  stroke cannot leave a span out.
- Not met: "the slowest part no more than twice as slow": with Edge Rings and
  strict on, a sphere slices 7-14 x slower (the climbs between edge rings).
  Without Edge Rings, run times are unchanged.

### Added (Phase 45, fifth part: STL overhangs)
- **Overhangs on STL slices**: the part of a slice more than a gap out from the
  slice below has nothing under it (a tow closer than that still rests on the
  one below). Fibre over it runs at the Overhang Speed (now also an STL
  setting), reached and left at the accel / decel limits: the speed planner
  takes an optional limit per point (`calculate_trajectory(v_cap=)`), applied
  before its sequential scans, which are unchanged. On zigzag slices with a
  sizeable overhang the lines run across it the short way (the shortest
  spans). A note gives the overhang area, the slices and the longest
  unsupported run; markers show it in the 3D view (Problems); a run longer than
  **Max Unsupported Span** (`overhang_span_mm`, 15 mm) is a warning ("the tow
  may sag"). The fibre is not cut there: one stroke has no way to leave a span
  out.
- None of the 13 audit meshes (spheres, cones, tori included) has an overhang
  by this rule: their slices grow by less than a gap. A 40 mm cap on a 10 mm
  stem has one on its first cap slice.

### Added (Phase 45, fourth part: by loads)
- **Load Direction** (Pattern & Layers, `load_angle_deg`, 0 by default): the
  direction the part is loaded in. The layup, and every height range's, is
  measured from it, so a 0° layer runs along the load. Flat and STL parts.
- **Height Ranges** (`height_ranges`; text, e.g. "0-1: solid, edge 2; 1-20:
  serpentine, layup 45/-45"): from one height to another (mm above the first
  layer) a different pattern, layup, Edge Rings or Fill Solid, for a stiff
  flange at the bottom, say. The first range that holds a layer applies; the
  range's pattern replaces the main one before the spiral directions are
  planned, its layup counts from its own first layer. A bad entry is named
  ("Height Ranges: '0-a: solid': start with the heights ..."). A note lists the
  layers each range holds. Flat parts and STL slices (on STL slices a range's
  Edge Rings turn the recipe on or off per slice).
- Greyed out for Z shells and the Mushroom.

### Added (Phase 45, third part: curing in the path)
- **Cure Dose, LED Irradiance, LED Spot Length** (Speed & Flow; `uv_dose_mj_cm2`,
  `uv_irradiance_mw_cm2`, `uv_spot_mm`; off by default): the resin cures under
  the head's LED as it is laid, so with all three set every speed is capped at
  irradiance x spot / dose (dose = irradiance x spot length / speed): Print
  Speed, Min Bend Speed, Pump-Stall Floor, and the Mushroom's Overhang and Z Pull
  speeds. Applied before the speed planner, whose loops are untouched; a note
  names what was capped ("UV cure: Print Speed (Max) capped at 6.00 mm/s, so the
  resin gets 300 mJ/cm² (600 mW/cm² over a 3 mm spot)."). A dose without the LED
  values caps nothing and says so. The LED fields are greyed out until a dose is
  set. Goldens unchanged (off).

### Added (Phase 45, second part: bores wrapped on STL parts)
- **Wrap Holes on STL parts**: holes that line up through consecutive slices
  (centres within a gap or a third of the hole's radius, areas within a factor
  2) are bores, numbered from the bottom. On recipe slices an inward layer ends
  by spiralling into a bore's Hole Rings and the next slice starts by spiralling
  out of the same bore, the same way round, as on flat parts; bores take turns,
  least wrapped first. A layer wraps a bore only if the next slice has it and
  takes the recipe too. The note lists the wraps ("Bore wraps (2 ring(s), full
  laps): bore 1 at layers 1-2, ...") and the bores not wrapped. Bolt Holes stays
  off for STL parts (the slicer numbers the bores). Wrap Holes works without
  Edge Rings too.
- Measured: a 60 x 40 x 2 mm plate with four M3 bores (8 slices, strict on,
  Edge Rings 2, Oriented Serpentine): all four bores wrapped, Pass.

### Added (Phase 45, first part: the layer recipe on STL slices)
- **Edge Rings on STL parts** (zigzag or Fermat pattern): each slice that is one
  island with only small holes (bores, bolt holes: none over a tenth of the
  slice) gets Edge Rings along its outline, bending round its holes, then the
  core at the layer's angle, laid and judged as on flat parts. A slice whose
  walls leave the core no room (narrower than about 2 x r_min + gap inside the
  edge rings) gets rings along its walls instead, as without the recipe.
  Ring-shaped slices (a tube, a torus: one big hole) and slices in several
  pieces are laid as before (each piece of a multi-island slice must be entered
  and left at its edge). One note counts the slices of each kind. Wrap Holes
  stays off for STL parts.
- The recipe judge leaves out the hop from the last layer's end (the climb
  replaces it; it counted crossings that were never laid).

Audit of 13 meshes (cylinder, cube, plate, cone, sphere, tube, thin wall, torus,
pyramid, two parts, pen holder, tray, plate with a bore) x zigzag / hatch / Fermat
x strict on / off, Edge Rings 0 -> 2 (coverage, share of each layer):
- Strict zigzag cores: 0.16 -> 0.29 to 0.36 on the solid parts; the cone and
  pyramid slices (strict serpentine) went from Fail to Pass.
- Strict off: within 0.01 to 0.05 either way. Fermat cores lose 0.01 to 0.12
  (their own outer rings already ran along the edge).
- Tube, thin wall, torus: unchanged (ring-shaped slices).

### Known limits (Phase 45, first part)
- Strict climbs between edge rings search longer: a 24 mm sphere at 0.25 mm
  layers takes 70-90 s with Edge Rings 2 (7-14 s without).
- The tray (a plate with two 4 mm walls) fails with Edge Rings on (a climb over
  empty space between the walls): strict climbs on walls narrower than 2 x r_min
  loop at the radius when consecutive layers run opposite ways; the recipe only
  changed which way. The torus already fails without the recipe.
- With strict off, the plate with a 4 mm bore and a 45° hatch core keeps one
  crossing on its recipe layers.

### Added (Phase 44, fourth part: Auto weighs the recipe, holes marked on the canvas)
- **Auto (Best Fit) with Edge Rings**: each layer also weighs that many edge
  rings round a zigzag (at the layup angle or across it) or a Fermat core, and
  lays the recipe where it scores best (the summary says "zigzag at 0° in 2 edge
  ring(s)"). Edge Rings is no longer greyed out for Auto; Wrap Holes is (a wrap
  takes the recipe on two layers in a row, and Auto judges each layer alone: a
  note says so if it is set). Off (Edge Rings 0): Auto as before. On the 60 x 40
  plate with four M3 holes (strict, 4 layers) Auto still lays Archimedean on
  every layer: a recipe layer covers 30-45 % there, a spiral 63-77 %.
- **Holes marked on the canvas** (PCB editor, a selected hole): Fibre "Steer
  round", "Bolt hole (wrap first)" or "Drill after curing", and Rings (laps a
  wrap gives it; "Hole Rings" = the part's setting). Bolt holes are drawn with a
  gold ring, drill-after holes crossed out. Slicing the board fills Bolt Holes
  and Drill After Curing from the marks (the typed lists stay when no hole is
  marked) and gives each hole its own ring count (`hole_ring_counts`, by hole
  number; saved with the project). The wrap note names mixed counts ("rings: 3
  round hole 1, 2 round hole 4").
- **Cavity check names corner gaps**: a spot mostly within r_min + a gap of a
  convex corner of the outline is "in a corner" (fibre bent no tighter than the
  bend radius cannot reach it), no longer "at the edge".

### Fixed (Phase 44, fourth part)
- Outward recipe layers that unwrap a hole: when the full outer lap and the core
  entered from its end cross, the core is laid first from the foot of the
  band's channel (either way round) and the outer lap ends next to its start.
  Strict sweep of the 30 recipe cases: 30 Pass (28 before).
- Rings notched round holes (Archimedean, Corner-Step, Fermat on a Custom
  Outline): when one ring's rounding cut it off at a neck between holes, the
  next ring could take the other side and cross it; it now keeps to the last
  ring's side (found by the Phase 42 property test; no change where the rings
  were nested).
- Strict climbs at a small bend radius were laid in 0.75 mm chords, which read
  their arc ~2 % under the radius (a Fail at r_min 1 mm); the climb's points are
  now at most half the bend radius apart.
- Fermat seams: a seam whose keep-out penalty alone cannot beat the best so far
  is no longer scored for crossings (same choice, faster: the slowest strict
  recipe case 75 s -> 53 s).
- A recipe's Fermat core turns whichever way its way in from where the layer
  enters crosses least (it was entered across its own ring after the last
  layer ended inside the core).

### Fixed (Phase 44, third part: recipe property test, every bolt hole wrapped)
- **Property test** on random holed outlines with the layer recipe
  (`tests/test_property_recipe_phase44.py`; Edge Rings, Wrap Holes, Bolt Holes,
  Drill After Curing, strict on): one stroke, Z never drops, no layer crosses
  itself, no fibre over a hole that is not drilled or off the part, no bend under
  r_min. `RECIPE_EXAMPLES=300` runs it longer. Each failure it found is pinned:
  - An outward zigzag core could box its own end in with its route to the first
    line, so the join out to the edge rings crossed it. A zigzag that the stroke
    leaves (`laminate_layer(exit_to=)`) now also counts the lines its end
    crosses on the way out when it picks its start corner.
  - The joins before a hole wrap ran through the band kept for the wrap, which
    then crossed them; they now keep out of it.
  - Widely spaced zigzag lines (strict): a line cut back at both ends by turns on
    opposite sides left the next turn stretched past a line's end, 1.5 mm off
    the plate. The run is cut there (`_level_split`) when that keeps on the part
    and crosses no more.
  - A run that only a connector over a hole reached (a stub between two holes,
    beyond every margin ring) is left out instead.
  - Strict repair: a "later start" hopped straight from the last layer's end
    across a bolt hole (339 mm of the layer dropped); it now ends early instead
    when the hop leaves where fibre may lie. A replacing curve could cross
    fibre that the replaced stretch touched or lay on (a loop across an edge
    ring that a join ran along); it may now only come as near it.
  - Strict climb: the bend check now reaches past the layer's first millimetre,
    which the layer's own repair leaves to the climb (a climb landed before a
    90° corner there).
  - The radius smoothing (`enforce_min_radius_clear`) no longer moves a point
    across the path's own fibre (a strict Fermat corner nudged across the next
    arm); such a point goes back, as next to holes.
  - Recipe joins count crossings with the piece they lead into.
- Recipe layers are judged as laid, after the bend repair. A wrap that crossed
  once repaired was laid without the recipe and its hole left unwrapped; now
  the next candidate is tried. A candidate that crosses nothing and keeps 60 %
  of its fibre is laid; otherwise, of the candidates (and the layer without the
  recipe) laying at least 60 % of the longest, the one with no fibre over a hole
  and the fewest crossings. (Fewest crossings alone had laid a Fermat layer as
  53 mm of its 1783.)
- Faster zigzag joining on parts with holes: the connector costs between runs
  are tested in bulk (one tree query for all of them), a route is only scored if
  it could still win, and both start ends of a zigzag share the table. Same
  paths (goldens; costs compared with the old code on 196 000 connectors). The
  strict repair's search for fibre near a replaced stretch is done segment by
  segment (the same set). 4 layers of the 60 x 40 plate with four M3 holes, 45°
  Diagonal Hatch, edge rings 2, wraps, strict off: 205 s -> 47 s.

Wraps on the 60 x 40 plate with four M3 holes (gap 1.2, r_min 3, strict on,
hole rings 2), before -> now:

| Core, edge rings, layers, bolt holes | Before | Now |
|---|---|---|
| Oriented Serpentine, 1, 8, 1-4 | 4 of 4 | 4 of 4 |
| 45° Diagonal Hatch, 1, 8, 1-4 | 3 of 4 | 4 of 4 |
| 45° Diagonal Hatch, 2, 8, 1-4 | 4 of 4 | 4 of 4 |
| Zigzag cores, 1, 4, "1, 4" | 2 of 2 | 2 of 2 |
| Fermat, 1, 8, 1-4 | 3 into only (coverage 0.37) | 1 full, 3 into only (0.46) |
| Fermat, 2, 8, 1-4 | 1 into only (0.27) | 4 into only (0.42) |

Strict sweep of the 30 recipe cases: 28 Pass, 2 Warning (one crossing each;
before: 27 Pass, 3 Warning); 58 s on 12 processes (45 s before; Fermat cores
judge every candidate after the repair).

### Added (Phase 44, second part: layer recipe, hole wraps, drill-after holes)
- **Edge Rings** (`edge_rings`, 0 to 5, off by default; flat parts in one piece,
  on zigzag and Fermat layers): that many rings along the outline, bending round
  the holes, before the core on layers that run inward and after it on layers
  that run outward. The core (Oriented Serpentine or 45° Diagonal Hatch at the
  layer's angle, or Fermat) fills the rest. With the recipe on, Print Outer
  Boundary counts as one edge ring.
- **Wrap Holes** (`wrap_holes`, Custom Outline with holes, 2 layers or more): an
  inward layer ends by spiralling into a hole's rings and the next layer starts
  by spiralling out of them, turning the same way, so the hole gets full laps
  with no cut. **Hole Rings** (`hole_rings`, 1 to 5, default 2) sets the laps;
  the first lap is one Track Gap off the hole's edge and at least 1.05 x r_min
  from its centre. **Bolt Holes** (`bolt_holes`, hole numbers in drawing order)
  are the only holes wrapped when listed; else every hole in turn, least wrapped
  first. A layer keeps a wrap only if it then crosses none of its own fibre;
  otherwise it wraps no hole (both noted).
- **Drill After Curing** (`drill_holes`, hole numbers): those holes are printed
  over and listed in the notes to be drilled after curing (drilling cuts the
  fibre there). Hole numbers that do not exist are named in the notes; a typo
  in either list names its field.
- The pieces of a recipe layer are joined by `strict.smooth_join`: a Dubins
  curve (1.03 or 1.005 x r_min) between cuts in the end of one piece and the
  start of the next, tried least fibre dropped first, kept only if it stays on
  the part, crosses neither piece and keeps half a gap off them. Failing that,
  a route along the zones' edges.
- A recipe layer that crosses itself, before or after the strict bend repair,
  is laid without the recipe when that crosses less ("Layer(s) 3 laid without
  the layer recipe: its pieces crossed each other there").
- The first layer of a recipe starts on its edge ring and uses the ring's own
  first Anchor Length as the anchor; the straight stub back from there lay
  across the ring's end (2 crossings).
- GUI: the five settings with help text; greyed out where they do nothing
  (capability rules tested by slicing with each one changed). Validation sweep:
  30 recipe cases.
- Faster: margin-ring routes are interpolated in numpy (`serpentine._along`;
  GEOS walked the ring from its start for every point) and `smooth_join`
  builds each cut's segment index once. A 60 x 40 plate with four M3 holes,
  4 layers, zigzag core with wraps, strict off: 86 s -> 14 s; Fermat core:
  48 s -> 24 s. Paths unchanged (goldens).

Measured, Strict Bend Radius on, 4 layers at 0°/90°, Fill Solid, r_min 3 mm,
gap 1.2 mm; share of each layer covered by fibre, averaged over the layers
(`stats["coverage"]`). Plate: 60 x 40 mm with four holes 10 mm in from the
corners.

| Part, core | No recipe | Edge Rings 2 | Edge Rings 2 + Wrap Holes |
|---|---|---|---|
| 135 x 25 strip, Oriented Serpentine | 0.173 | 0.306 | (no holes) |
| 135 x 25 strip, 45° Diagonal Hatch | 0.159 | 0.239 | (no holes) |
| 135 x 25 strip, Fermat | 0.586 | 0.531 | (no holes) |
| Plate, 3.2 mm holes, Oriented Serpentine | 0.145 (1 crossing) | 0.221 | 0.183 |
| Plate, 3.2 mm holes, 45° Diagonal Hatch | 0.157 | 0.259 | 0.270 |
| Plate, 3.2 mm holes, Fermat | 0.412 (3 crossings) | 0.392 | 0.300 |
| Plate, 8 mm holes, Oriented Serpentine | 0.102 | 0.239 | 0.265 |
| Plate, 8 mm holes, 45° Diagonal Hatch | 0.106 | 0.241 | 0.286 (1 crossing) |
| Plate, 8 mm holes, Fermat | 0.937 | 0.866 | 0.856 |

With strict on, edge rings fill the band along the outline that sparse strict
zigzag lines leave empty, so zigzag cores gain; Fermat cores lose, as their
rings cannot bend round a 3.2 mm hole within r_min and the edge rings take the
outer laps. Strict validation sweep of the 30 recipe cases: 28 Pass, 2 Warning
(one crossing each, added by the bend repair; the same plates without the
recipe also show such a crossing).

### Known limits (Phase 44, second part)
- (Met for zigzag cores in the third part, above.) The plan's "with twice as
  many layers as holes, every bolt hole is wrapped" was not met: on the plate
  with four holes, 8 layers, strict on, edge rings 1, zigzag cores wrapped 3 of
  the 4 holes. A Fermat core still wraps a hole fully only now and then: its
  outward layer, spiralling out of the hole, is mostly laid without the recipe.
- Strict zigzag cores are sparse (lines about 2 x r_min apart; 15 % to 30 % of
  each layer), recipe or not.
- With Strict Bend Radius off, zigzag cores on plates with holes cross
  themselves (1 to 11 crossings per layer, as without the recipe), and the
  zigzag joiner is slow there: up to 623 s for 4 layers of the 8 mm-hole plate
  with 45° Diagonal Hatch (260 s without the recipe). It scores every route
  between every pair of runs.
- Not used on parts in several pieces, with Auto (Best Fit), or on STL slices;
  hole numbers are typed, not set per hole on the canvas. Auto does not try
  recipes yet and Fill Pockets does not add lines into leftover slivers (the
  property test came in the third part).

### Added (Phase 44, first part: cavity check, Fill Pockets)
- **Cavity check** (`coverage.cavity_map`): the spots of the part that no layer
  fills, a void through the laminate. Every multi-layer flat or STL slice adds a
  note ("Cavities: 9.9 % of the part (233 mm²) is empty in all 4 layers: 164 mm²
  inside, 4 mm² next to hole 2 ...") and orange markers in the 3D view
  (Cavities toggle, apart from mesh Problems); `stats["cavity_share"]`. Holes of a
  Custom Outline are numbered in the order they are drawn. A run of N layers in
  a row can be asked for (`run=`).
- **Fill Pockets** (`fill_pockets`, Auto (Best Fit) on flat parts, off by
  default): Auto scores covering what every layer below left empty at twice the
  weight of other coverage (`auto.CAVITY_WEIGHT`), and judges each such layer
  afresh instead of reusing the last choice. Measured (Auto, Fill Centre, 4
  layers, empty in all layers): 60 mm triangle 11.7 % -> 5.1 % (strict 8.9 % ->
  3.7 %), coverage unchanged; 60 x 40 rectangle strict 7.6 % -> 5.6 %, but each
  layer covers less (90 % -> 83 %); hexagon and 135 x 25 strip about unchanged.
- Faster zigzag joining on parts with holes: each margin-ring route is built in
  one vectorised call (`serpentine._routes`). Auto on a 60 x 40 plate with four
  M3 holes, 2 layers: 797 s -> 193 s. Paths unchanged (goldens).

### Known limits (Phase 44, first part)
- The plan's target (60 x 40 plate with four M3 holes, Fill Solid, 4 layers,
  empty in all layers under 4 %) is not met with Strict Bend Radius on: 12.8 %
  (Archimedean), 9.9 % with Fill Centre (strict off: 9.9 %, 3.1 %). With strict on
  the hollow middle of the rings (about 6 mm wide) takes one line per layer, and
  a line can only be reached going forwards from the spiral's end, so its two
  ends stay empty; a ring cannot bend round an M3 hole closer than the bend
  radius. Cutting the spiral back to lengthen the line was tried and made it
  worse (12.3 %), as every inward layer cut the same ring stretch.
- Auto on parts with holes is still slow (193 s for two layers of the plate
  above): the zigzag joiner scores every route between every pair of runs.
- The layer recipe (edge rings, hole rings, wrapping bolt holes at layer
  changes, drill-after holes) came in the second part, above.

### Added (Phase 43: Strict Bend Radius)
- **Strict Bend Radius** (`strict_bend_radius`, Pattern & Layers): no fibre bend
  tighter than the min bend radius anywhere. The core default is off, so saved
  projects and the golden outputs are unchanged; the GUI turns it on for new
  projects and off for files saved without the setting (decision D1). Greyed out
  for Z shells and the Mushroom, whose paths are fixed.
- `geometry/strict.py`: every bend under r_min in a layer path is replaced by the
  shortest curve that never bends tighter (a Dubins path: arcs at 1.03 x r_min and
  straight lines) between a point before it and a point after it. The curve must
  stay on the part (0.4 gap in from edges and holes), cross no fibre of the layer
  and keep half a gap off it, except where the old stretch already lay on that
  fibre. Where no curve fits, a longer stretch is skipped, or the layer starts
  later or ends earlier. The notes say what was left out: "Left empty because of
  the bend radius: 12 mm² on layer 2, ...". This covers zigzag turns, joins
  between runs, entry routes, island bridges, wall lane changes and the Fermat
  centre turn (a loop at the radius into the middle, or a ring earlier).
- **Strict climbs** (`layers.common.strict_climb`): the ramp between layers is a
  Dubins curve between a cut in the last layer's tail and one in the new layer's
  head, both at vertices or inside straight segments (a cut mid-arc reads ~2 %
  under the radius). Cut pairs are tried, least fibre dropped first (up to 1500),
  until the curve stays on the part, keeps every bend of the join at r_min,
  crosses none of the new layer's fibre on its upper half (where it is at the new
  layer's height) and is long enough for the transition angle.
- Zigzags use the radius-keeping spacing (lines ceil(2 r_min / gap) gaps apart,
  shifted each layer); Fill Centre lays one line per layer, moving across the
  hollow; Auto (Best Fit) rejects candidates with a tight bend and repairs its
  candidates best first, stopping when none left can beat the best.
- Audit: with strict on, any bend under 0.98 x r_min, climbs included, is a Fail
  naming each layer and what bent: "layer 3 (climb), layer 5 (turn)" (turn: 150°
  or more; else join).
- Widely spaced zigzags with a wall loop (strict, or Zigzag Turns at Min Bend
  Radius): the step from the wall into the zigzag may retrace the wall ring; the
  corridor route ran into U-turns that reach out to it (60 x 60 square: 2
  crossings -> 0).
- `tools/validation_sweep.py --strict`; CI runs it (quick).
- Measured (validation sweep, 1262 cases, 1040 of them flat): strict off, 702
  flat cases warn of 710,348 tight points in all (up to 3,899 in one part); strict
  on, every flat case passes: no bend under 0.98 x r_min, climbs included, no
  crossing (3 with strict off), no Fail and no crash. The 16 warnings left are Z
  shells and the Mushroom, where strict does not apply. Sweep time 4 min 45 s ->
  9 min 26 s.

### Known limits (Phase 43)
- Strict zigzag layers cover about 15 % of a layer each (lines 2 x r_min apart);
  five layers at one angle fill the area once. Strict Fill Centre needs about
  five layers for a 6 mm wide hollow (135 x 25 plate, Auto: 95 % -> 83 % per
  layer).
- Acute corners (triangles) lose a little coverage where no curve fits (60 mm
  triangle, Corner-Step solid: 87 % -> 80 %).
- A join that cannot be rounded is skipped and reported; no other run order is
  tried (the plan's "another order").
- Slicing is slower: 0.9 s -> 3.0 s for a 60 x 40 plate (Auto, solid, 4 layers);
  the climb search is the main cost on widely spaced hatches (135 mm circle, 4
  layers: 0.5 s -> 6.7 s).

### Internal (clean app folder)
- The retired Streamlit front end (`legacy/streamlit/`) and its `streamlit-ui`
  extra are removed; the PySide6 app is the only front end.
- Removed unused files: the finished Phase 29–42 plan, two early design plots
  (`docs/*_preview.png`). They remain in the git history.
- `run.bat` creates `.venv` (Python 3.12) and installs `requirements.txt` on
  first run (no more `numpy-stl`, which nothing used); `gui_app.py` finds
  `src/` itself, so no editable install is needed. Qt 5 high-DPI attributes
  dropped (Qt 6 always scales).
- The exe build (`build_exe.py`, `cfrp_slicer.spec`) no longer bundles the
  removed `presets.py` / `ui/` or the unused `scipy`; it uses `.venv`.
- `requirements-dev.txt` lists `hypothesis` and `ruff`, which the tests and lint
  need; `requirements.lock` regenerated without the Streamlit packages and
  without the editable-install line that pointed at the old folder.
- `.gitattributes`: the golden data is never converted to CRLF. A fresh clone
  on Windows (`core.autocrlf=true`, also GitHub's Windows runners) failed all 21
  byte-identical G-code checks on line endings alone.
- Added `README.md`; next work is planned in `docs/UPGRADE_PLAN_43-49.md`.
  Golden outputs unchanged.

### Added (Phase 42 — Auto infill, filled centres, radius-keeping zigzags, PCB layer stack)
- **Auto (Best Fit)** infill pattern (`layers/auto.py`): on each layer it tries the
  three spirals filled solid and zigzags at the layup angle, across it, along the
  part's long side and at ±45°, and lays the one that keeps the fibre rules best --
  never over a hole, no crossings, fewest bends tighter than the minimum, most of the
  layer covered, a short way in from the last layer. Layers that look alike reuse the
  choice (re-judged if it would cross or cover less there). The info list says what
  each layer got. STL cup: 97 % covered (plain Archimedean, 3 tracks: 49 %).
- **Fill Centre** (`fill_centre`): spirals leave a hollow in the middle of each layer
  (no ring fits inside twice the bend radius); it is now filled with back-and-forth
  lines along its long side, joined to the spiral's end (or, on an outward layer,
  leading in from where the last layer ended, the spiral restarted where the fill
  ends). A 135 x 25 plate filled solid: 76 % -> 91 % covered; 60 x 40: 89 % -> 94 %;
  no crossings. Their turns are tighter than the bend radius (reported).
- **Zigzag turns at the min bend radius** (`zigzag_respect_radius`): lines one gap
  apart can only turn at gap/2 (0.6 mm against a 3 mm bend radius). On: lines
  ceil(2 r_min / gap) gaps apart, each layer at the same angle shifted one gap, so
  that many layers fill the area; every turn keeps the radius (ends cut level so wide
  turns stay inside slanted edges). 45° hatch, 10 layers: 2,390 -> 3 tight points.
- **Structural PCB layer stack** (`DiwConfig.stack`, editor *Layers* tab): every ink
  layer set on its own -- insulation / ink (level 1 or 2) / cover, what it covers
  (under the wires or the whole board), fill (lines at an angle, or rings), height,
  speed, UV cure after it, on/off -- added, removed and reordered. Off, the tab shows
  the automatic stack from the layer counts. Heights add up per layer (crossover
  wires climb over what is really under them); resistance and current use the ink
  actually printed at each level; a stack with no ink for a wire level is an error.
- **Insulation over the whole board** (`insulation_coverage`): the insulation can
  cover the entire top surface (minus holes and the edge) instead of only the wires.

### Known limits (Phase 42)
- With widely spaced zigzag lines a layer seam can keep one crossing where the climb,
  tangent to the last layer's end, overshoots the next layer's first line.

### Added (Phase 41 — holes, pieces, seams, mesh problems)
- **Fermat spiral round holes**: the Fermat spiral stopped at the first ring that
  came near a hole. On holed outlines it now uses the rings that bend round the
  holes (`notched_rings`), stitched as a double spiral (`corner_step.stitch_fermat`):
  in along every other ring, a half-circle turn at the centre, back out along the
  rings between, both passes changing lanes in one window on parallel diagonals, so
  they cannot cross; the seam moves off holes. Coverage on a 60 x 40 board with four
  corner holes 18 % -> 80 % (87 % filled solid); two close holes 23 % -> 84 %;
  no crossings, no fibre over a hole. A central hole (where every ring meets it at
  once) keeps the old spiral.
- **Seam stagger on flat Archimedean parts** (`seam_stagger_deg`, was round shells
  only): each layer's spiral runs a little further along each inner ring before
  stepping in, so the layer ends -- and the next starts -- that much further round
  (at most 60° per ring). Layer starts on a 60 x 40 plate, 6 layers: 0.4 mm apart ->
  22 mm apart at 137.5°, no crossings. (Shifting each ring's start instead made the
  blend cut corners: up to 9 crossings per layer.)
- **Parts split by holes** (Custom Outline): with *Print All Islands* every piece is
  filled in one stroke, joined by flagged fibre bridges (as STL islands); without it,
  spiral patterns fill the largest piece itself (a Fermat spiral on such a part
  printed nothing; Archimedean / Corner-Step rings crossed at the necks) and the
  info list says the other pieces get no fibre.
- **Mesh problems in the 3D view**: open edges of a non-watertight mesh, gaps the
  slicer bridged, outlines it had to drop and empty slices come back as markers
  (`SliceResult.markers`, `mesh_slicer.open_edges`) and show as red dots
  (*Problems* toggle).

### Not done (Phase 41)
- **Adaptive layer height for STL** (item 11): a continuous tow has one compacted
  thickness, so thinner layers on curved tops would need a thinner tow, not a
  different Z step. Solid top layers (Phase 38) close the top surface instead.

### Internal (Phase 41)
- The multi-island stroke helpers moved from `layers/stl.py` to `layers/islands.py`
  (`multi_island_layer`, `flag_bridges`, `island_path`), shared with flat parts.

### Added (Phase 40 — usability)
- **Projects** (`cfrp_core.project`, File > Open / Save Project, Ctrl+Shift+O / S):
  one `.cfrpproj` file with the slicer settings (machine included), the PCB
  design, the ink settings and the print mode. The STL is referenced relative to
  the project when it lies beside it, so the folder can be moved or shared.
  Projects open from Open Recent too.
- **Named profiles** (`cfrp_core.profiles`): *Machine* (bed, G-code start),
  *Fibre / resin* (needle, flow, density, tow weight, gap, bend radius, layer
  height, speeds, pressure advance) and *Ink process* (every DIW setting); pick,
  save as, delete, stored in `~/.cfrp_slicer/profiles` (`$CFRP_PROFILE_DIR`).
  A profile only carries its own settings (a machine profile never changes the
  part).
- **Settings undo / redo** (Edit menu, Ctrl+Z / Ctrl+Y on the fibre tab; the PCB
  editor keeps its own): changes are grouped once they pause for 0.6 s; loading a
  file can be undone.
- **Ignored settings are reported** when a parameters file or project from
  another version has keys this one does not use (instead of dropping them
  silently).
- **The setting an error names is outlined in red** (label or field path; the
  longer label wins, "Layer Height" is not "Height"), its section opened and
  scrolled to; cleared by the next successful slice.
- **Faster large parts**: the slicing thread also builds what the 3D view draws
  (thinned data and tube meshes, `toolpath_mesh.prepare`); the window only uploads
  them (300k points: ~0.7 s of mesh building moved off the UI thread).

### Added (Phase 39 — structural PCB: crossovers, current, spread, checks)
- **Crossovers**: a wire on level 2 (`Trace.level`, editor *Crossover (level 2)*
  or the wire's *Level*) may cross another net's wire. The DIW slicer prints the
  level-1 ink, then an insulating bridge over each crossing (`bridge_layers`,
  `bridge_margin_mm`, feature `crossover`), then the level-2 wires with
  **conformal Z**: each point one layer above what lies under it, climbs started
  early enough to stay under 30°. A level-2 wire joins its own net where it
  touches it; crossing another net's pad is an error (the pad must stay bare).
  *Auto-route* falls back to a crossover when level 1 has no way through.
- **Current capacity** (`max_current_density_a_mm2`, default 20 A/mm²): every
  wire's "carries up to"; a wire with a `current_a` above it is reported with the
  width it needs; voltage drop and power shown in the editor.
- **Bead spread** (`spread_factor`): fills, raster spacing and edge insets use the
  spread bead, and so do the width and clearance checks.
- **Insulation edge rule** (`min_insulation_overlap_mm`, default 0.5): ink closer
  than that to the insulation's edge is reported (it would touch the carbon).
- **Shorted two-pin parts**: a part whose two pads are on one net is reported;
  pin 1 of every part is marked in the editor.
- **Drying wait** between ink layers (`layer_wait_s`, G4); print time now
  includes drying and UV cure waits.
- `tools/pcb_audit.py` checks that no ink is printed below ink already laid
  (replacing "Z never drops inside a layer", which crossovers now do on purpose)
  and audits a spread / drying / 3-layer-bridge configuration; 80 random boards
  (4 crossovers routed): no problem.

### Fixed (Phase 39)
- Editor: the *Ink settings* page was forced visible in Advanced mode and drew
  over the *Checks* tab.
- `pyproject.toml` did not list `pyclipper`, which the core imports (a wheel
  install failed on import); `trimesh` is now the `stl` extra.

### Added (Phase 38 — robustness, multi-layer planning, code health)
- **Solid bottom / top layers** (`solid_bottom_layers`, `solid_top_layers`, GUI
  *Pattern & Layers*, default off): that many layers at the bottom and top are
  filled solid with the First Layer / Skin Pattern. On an imported STL every slice
  whose top or bottom is exposed gets them too (the top of a base under thinner
  walls, the underside of an overhang). The info list names the skin layers.
- **Layer plan** (`layers.plan_layers`): pattern, fill and spiral direction per
  layer. Archimedean / Corner-Step layers after a zigzag layer now start
  outside-in from the perimeter, where the zigzag ended (inside-out, the climb ran
  to the centre and the layer's rings crossed it): with a zigzag first layer under
  spiral layers, crossings on layer 2 fell from 30 to 11 (Corner-Step) and 26 to
  20 (Archimedean) over four shapes x two zigzags. A run of an odd number of
  spiral layers between zigzag layers ends with a Fermat layer, noted in the info.
  Without skins and with one pattern the plan is unchanged.
- **New checks** (errors): fibre over a hole of the part; Z going down; a
  layer-to-layer climb over a hole or off the part.
- **"How to fix"** under each warning / error in the issue list and the print
  report (`cfrp_core.hints.fix_hint`), in plain words.
- Info notes: laminate thickness (layers x layer height), and a Z-Offset under
  half the layer height.
- **Property tests** (`tests/test_property_fibre.py`, hypothesis): random convex
  outlines and plates with up to three holes, every pattern, random gap / radius /
  layers / fill, must keep the fibre rules. Cases found by longer runs are pinned.
- **Audits in CI**: `validation_sweep.py --quick`, `multilayer_audit.py --quick`
  and `pcb_audit.py 12` run after the tests and fail the build on a crash, a Fail
  status or a broken invariant.
- `cfrp_core.trajectory`: `TrajectoryPoint` (the keys a point may carry) and
  `check_trajectory` (missing / unknown keys, non-finite numbers, bad flags).

### Fixed (Phase 38 — found by the property tests and a 480-case holed-plate scan)
- Ring spirals on plates with holes (Archimedean's rings that bend round holes,
  Corner-Step on holed outlines) put the lane-change seam in the middle of the
  longest edge even when a hole sat there: the lane change ran 0.8 mm over the
  hole, or across the next ring (4 crossings). The seam now moves to the next
  clean place (other straights, then points round the ring), counting the jump
  from where the stroke arrives.
- Radius smoothing pulled a ring's inside corner by a hole 2 mm over the hole
  (`enforce_min_radius_clear` keeps smoothed points out of holes).
- Zigzag connectors that no single margin ring could serve fell back to a straight
  line, 1.9 mm across a hole by the plate's edge; they now go round on the margin
  rings, and a connector off the part is never chosen.
- The entry from the previous layer (or the wall loop) into a zigzag on a holed
  part hopped onto a ring across the plate, over a hole (7 Fails in the scan); entry
  routes must now stay on the part, and the zigzag starts at the corner whose way in
  crosses fewest lines.
- "Requested N tracks, but only N-1 fit" on holed plates although the constraint
  step had allowed N: the rings that bend round holes are now used whenever only
  they reach the requested count (10 refusals in the scan).
- STL parts whose bottom slices are empty (a sphere, a cone tip): the first printed
  slice and the next one could both run outside-in; directions now count from the
  first printed slice.
- Fill Solid with a different First Layer Pattern gave that first layer the main
  pattern's track count instead of filling it.

### Known limits (Phase 38)
- A zigzag around a hole close to a 45° edge can keep a crossing: the only clean
  order needs a connector along the edge, where the U-turns reach ~0.2 mm past
  the corridor. Zigzag layers on holed parts can still cross the climb from the
  previous layer when it ended mid-part. Both are warnings, not fibre over a hole.

### Internal (Phase 38)
- `layers.py` split into the `layers/` package (`common`, `planning`, `flat`,
  `stl`, `revolve`); no module imports another's private helpers
  (`is_rectangle`, `stitch_rings`, `resample_ring_cw`, `ring_from`, `wall_seam`
  are public now).
- The Streamlit front end moved to `legacy/streamlit/` with its own requirements
  and tests; the root requirements are the core + the PySide6 GUI.
- Golden outputs unchanged (63 golden tests).

### Added (Phase 37 — the suggested upgrades)
- **Auto-router** (`cfrp_core.diw.router`): unrouted connections (ratsnest: same-net
  islands joined by a minimum spanning tree) drawn dashed in the editor;
  Auto-route draws each with grid A* (8 directions, bend penalty) clear of other
  nets, holes, keepouts and the edge, re-planning after every wire, and names the
  nets it cannot reach.
- **Imports / exports** (`cfrp_core.diw.io`): board outline + holes from ASCII DXF
  (LWPOLYLINE, POLYLINE, LINE chains, ARC, CIRCLE, $INSUNITS); netlists as
  `ref,pin,net` CSV or `NET: R1.2 D1-1` text; DXF export of outline, holes, wires.
- **Ink presets** (silver flake, nanoparticle silver, carbon/graphene, liquid metal,
  copper) and insulation presets (UV, epoxy, silicone).
- **Flow start/stop compensation**: close the valve early (pneumatic), prime and
  retract (volumetric); **UV cure** between ink layers (commands and time).
- **Embedded electronics** (print mode `embedded`, `embed_after_layer`): lower
  laminate -> insulated electronics (covering forced on) -> upper laminate as a
  second fibre stroke, filled solid, with windows over the pads; one program
  (no re-homing, two pauses).
- **Print report** (`cfrp_core.report.html_report`, toolbar *Report…*): one HTML
  page with the 3D view, time, materials, checks, coverage per layer, ink and
  wire resistances.
- **Editor**: multi-select (Shift+click, area rectangle, Ctrl+A), move/rotate/
  delete of many, copy/paste/duplicate with new part names, corner/bend editing of
  wires, areas and the board outline (drag, double-click to add, right-click to
  remove), Import/export menu, connection lines toggle, Auto-route buttons, ink
  preset choice in Easy mode; Easy and Advanced print-mode boxes stay in sync.
- **Viewer**: see-through part overlay (STL model as placed, or the extruded
  outline) and a measuring tool (two clicks: distance, plan distance, height).
- `tools/pcb_audit.py` also routes half the random boards and checks the embedded
  mode (ink between the laminates, one program).
- **DIW flow coupon** (`cfrp_core.diw.calibration.flow_coupon`, written with the other
  calibration coupons): six lines with increasing close-early distance / retract.
- Fixed: the early valve close only fired when a path point happened to lie inside
  the distance (never on long straight raster lines); the move is now split exactly
  there.
- Fixed (found by the audit): holes that pinch a board split the wall centreline
  and `printable_boundary` crashed (MultiPolygon has no exterior); each piece is now
  rounded, and with Print Outer Boundary the stroke follows the largest piece
  instead of printing nothing.

### Fixed (Phase 36 — deep PCB / structural audit, usable Advanced panel)
- New `tools/pcb_audit.py`: random boards (outline, holes, every palette part,
  wires between random pads, moves and rotations) sliced in all three print
  modes, checking invariants. It found, now fixed:
  - **ink printed off the board** (174 points) and **over holes** (16) when a part
    or wire was placed too near an edge/hole: conductor paths are now clipped to
    the board minus holes (whole bead inside) and the checks say how much ink
    was left out;
  - **conductive ink off the insulation** near edges (288 points): the dielectric
    was trimmed further back than the ink; it now reaches as far as any ink.
  After the fixes 200 random boards x 3 modes: no invariant broken (also checked:
  shorts always reported, no fibre over a hole, ink above the fibre, ink on/off
  balanced, ink on the laminate's placement).
- Advanced editor panel rebuilt: grouped (Tools, New item settings, Sensors,
  Selection, Print), tools as a two-column grid of real buttons with the active
  one highlighted, board tools named in words; Easy/Advanced as a segmented
  switch; right side as tabs (Checks / How to / Ink settings) under the selected
  item instead of one long scroll; panel widths fixed (no dead gap).

### Changed / Fixed (Phase 35 — easy PCB editor, drag/drop/rotate, true bead width)
- PCB editor has **Easy** (default) and **Advanced** modes. Easy is six numbered
  steps in plain words: board size + Make board, 4 corner holes, a parts list to
  drag onto the board, Draw wire with three width presets, move/rotate, check &
  print (print mode + Slice board); the DIW process uses defaults and a "How to"
  guide replaces it. Advanced keeps every tool and setting. A hint line under the
  canvas says what the current tool expects.
- **Drag and drop** parts from the list onto the board; **live preview** while
  dragging; **rotate** the selection 90° (R / Shift+R or buttons); a placed
  footprint's pads select, move, rotate and delete as one part (labelled R1, D1…).
  Wires drawn without a net take the net of the pad they start on (or a new one).
  Palette includes sensors (strain gauge, heater, touch/humidity electrodes, coil).
  Editing logic is UI-free and tested (`cfrp_core.diw.edit`).
- **Bead width fixed in the viewer**: the bead was drawn as wide as Track Gap
  (the spacing, 1.2 mm) and the resin coat wider still; it is now the needle
  diameter (capped at the spacing), with the dry fibre tow inside at ~half that
  width. Outside Feature colours the full bead is drawn.
- Guide for designing a structural PCB in plain language: `docs/PCB_EDITOR_GUIDE.md`.

### Added / Fixed (Phase 34 — first layer, print modes, every setting tunable, plain-language help, viewer colours)
- **First layer**: `first_layer_solid` lays the first layer with as many tracks as fit;
  `first_layer_infill` picks its pattern (a spiral reaches 90-99 % on compact parts,
  zigzag line ends stay a bend radius in, ~83 %); `first_layer_min_coverage` warns
  below a target; `stats["first_coverage"]` reports it. A spiral base under zigzag
  layers runs inside-out so it ends on the perimeter where the zigzag starts, with
  its lead-in anchor laid on the innermost ring (`ring_tail`; a straight anchor
  from the centre was crossed by every ring). GUI default: on.
- **Print modes** for a structural PCB (`slice_structural_board(mode=...)`, editor
  drop-down): structural (fibre + electronics), fibre board only, electronics only
  (on an existing surface `DiwConfig.surface_z_mm` high, at Start X/Y).
- **More settings exposed**: STL crack closing and hole stitching; a Machine
  section (bed size, max height, edge margin; the viewer redraws the bed); DIW
  encapsulation layers, travel speed, Z-hop, valve open/close delays, E per mm³,
  tool command, head offset X/Y/Z, pause before ink, cure shrink, surface height.
  DIW settings that do not apply (valve codes in volumetric mode, …) are greyed
  with the reason.
- **Plain-language help** on every setting (fibre and DIW): what it does and what
  raising/lowering it changes.
- **Viewer colours**: carbon-grey fibre core inside a see-through amber resin coat
  (Feature colours, "Resin" toggle), layer transitions cyan, the last 10 mm of the
  stroke "End of path" pink with a red end marker (start marker green).
- Fixed: the tube shader was registered under pyqtgraph's default shader name and
  replaced the bed's shader (bed drew in the wrong colour).

Audit (all built-in shapes x patterns x settings, 1182 cases): no failures or
exceptions; the only warnings are curvature at U-turns (inherent while Track Gap <
2 x r_min) and one Fermat crossing on a triangle. 252-case multi-layer audit: no
errors; spiral "reversals" on triangles are seam trims on the r_min innermost ring.
Goldens unchanged.

### Added (Phase 33 — Structural PCB editor)
- New top-level tab **Structural PCB (DIW)** (`gui/pcb_editor.py`): mm canvas (Y
  up) with grid and snap, zoom/pan, cursor read-out; tools for the board outline
  (rectangle, rounded rectangle, polygon), holes, traces (width + net), pads, zones
  (conductor / dielectric / keepout), footprints with auto-numbered references,
  and generators for a strain-gauge/heater meander, interdigitated electrodes and
  a spiral coil; select, drag-move, delete, undo/redo; properties of the selection
  (trace length and resistance); live DRC list; DIW process settings;
  New / Example / Open / Save (`.spcb.json`).
- **Slice board** sends the outline (with its holes) to the fibre slicer as the
  Custom Outline and slices the ink on top: one 3D view (colour by Feature or
  Tool), merged fibre + DIW checks in the issue list, DIW ink, volume, time and
  per-trace resistance on the dashboard, combined G-code. The Custom Outline
  row's Edit… button and the toolbar's PCB Editor open the editor.

### Added (Phase 32b — DIW slicing for structural electronics)
- `cfrp_core.diw`: structural PCB design model (`BoardDesign`: outline, holes,
  traces with width/net, pads, conductor/dielectric/keepout zones; JSON
  `.spcb.json`), footprint library (1206/0805, SOT-23, headers, JST-PH, test
  pad), parametric sensors (meander strain gauge/heater, interdigitated
  electrodes, spiral coil) and an example board.
- DIW slicer (`DiwConfig`): dielectric raster under the conductors (carbon fibre
  conducts), conductors as centreline passes or concentric fills, optional
  encapsulation leaving pads open; segments chained into zigzags, rings of a pad
  into one path; nearest-neighbour + 2-opt ordering; Z-hop travel; pneumatic
  (valve codes + dwell) or volumetric (E) dispensing; tool select and offset.
- DRC: shorts by connectivity, net-to-net clearance, bead-width minimum, edge /
  hole / keepout clearance, missing dielectric on carbon; per-trace resistance
  estimate (resistivity, cured thickness); ink length/volume, starts, time.
- `cfrp_core.board.slice_structural_board`: fibre laminate of the board (Custom
  Outline with its holes) + DIW on its top surface at the same bed placement,
  combined G-code (fibre, pause to cut the tow, DIW head). `SliceResult.bed_shift`
  records the auto-positioning shift.

### Added / Fixed (Phase 32a — Custom Outline shape, rings that bend round holes)
- Shape **Custom Outline** (`geometry.custom_outline`, `custom_holes`, mm, placed at
  Start X/Y): any outline with holes, e.g. a structural PCB from the editor; sliced
  like the flat laminates. Too-small or degenerate outlines raise plain errors.
- **Holes stopped spirals at the first hole**: a 60 x 40 board with four corner
  bolt holes got one Archimedean ring (17 % coverage). New `notched_rings`: each
  ring is the shell inset minus a keep-out per hole that grows one gap per ring
  once reached, so rings bend round holes one gap apart (fibre steered round
  bolt holes). Archimedean uses them (joined by lane changes) when holes would
  stop it early (annuli keep the blended spiral); the track cap counts them.
  Board: 17 % -> 55 % (7 tracks), 88 % with Fill Solid, no fibre over a hole.
- **Corner-Step ran over holes**: an outline with holes was taken for a rectangle
  and got the analytic rectangle path (13 mm of fibre across bolt holes). Holed
  outlines now use the polygon path with notched rings.
- Zigzag layer entry on holed outlines is routed off the holes (straight only if
  that stays on the part and crosses nothing).
- Fermat on a custom outline with holes carries a caution in the pattern list.

Goldens unchanged.

### Added (Phase 31 — 3D viewer; Phase 30 remainder — toolbar, issues, theme)
- Viewer rebuilt (`gui/viewer_gl.py`, `gui/toolpath_mesh.py`, `gui/range_slider.py`):
  toolpaths as shaded tubes with the bead's elliptical cross-section in GPU
  buffers, custom Blinn-Phong shader (key light + headlight + hemispheric
  ambient, specular), 4x MSAA. The stroke is ordered by layer, so the dual-handle
  layer range slider and the move scrubber only change the drawn index range;
  lower layers optionally stay visible, dimmed. Colour modes: feature (fibre,
  ramp, anchor, bridge, pump floor, DIW kinds), speed, layer, height, flow,
  **bend radius** (red below r_min, count in the legend), **fibre direction**,
  tool. Playback in real print time (1x-500x) with a nozzle marker, click a
  point to inspect it, perspective/orthographic, view keys 0-6/F, PNG export.
  Shape-preserving decimation replaces every-n-th-point sampling; falls back to
  lines if the shader cannot compile. The camera re-frames only when the part
  moves or resizes.
- Validation banner replaced by an issue list (status pill, summary, warnings,
  notes); clicking an issue that names a layer shows that layer.
- Toolbar: Slice, Auto-slice toggle (remembered), Open STL, Save G-code, Export
  CSV, Calibration; busy indicator while slicing; new dark theme in which
  greyed-out settings read as disabled.

### Added (Phase 30 — option states, greyed-out settings, new controls panel)
- `cfrp_core.capabilities`: `field_states` / `infill_states` say which settings and
  patterns apply to a setup and why not (read off the builders; e.g. layup is
  ignored by spirals and the fixed ±45° hatch, Tracks Per Layer by zigzags,
  seam trim / transition angle by single-layer parts and helical shells, the
  fixed pressure advance by a PA table). `tests/test_capabilities.py` proves it:
  changing any setting reported as unused leaves the sliced path identical.
- GUI controls panel rebuilt: collapsible sections ("n not used here"), unit
  suffixes, a help tooltip on every setting, settings search; settings that do
  not apply are greyed out with the reason (nothing is hidden); patterns that do
  not apply are greyed in the Infill list, patterns that will raise curvature
  warnings carry a caution icon and an inline hint. Offscreen Qt tests added.
- Trajectory points of the lead-in anchor carry `is_anchor` (viewer colouring).

### Fixed (Phase 29 — robust STL slicing for continuous fibre)
Same 25-mesh suite as Phase 28 (250 runs): Pass 12 → 24, self-crossings 7970 →
771, curvature points 2.51 M → 1.28 M; remaining errors are only the intended
unit/thin-wall messages.
- **Spiral teardrop loops**: Clipper's invalid-ring repair (`buffer(0)`) returned
  rings clockwise; blended into counter-clockwise neighbours the spiral drew a
  loop across its rings (sliced cylinder, tube, vase). Repaired rings are now
  oriented like Clipper's output.
- **Zigzag crossings around holes**: run-to-run connectors are routed straight or
  along margin rings (both ways round), scored by crossings then length, and the
  run order and direction is chosen by an exact subset search (greedy beyond 8
  runs). A classic cellular decomposition is tried as well and the cleaner path
  kept. Plate with two bolt holes: 14 → 0 crossings at every angle.
- **Thin walls**: slices too narrow for zigzag U-turns, with no room for Fermat's
  two tracks, or fitting no Corner-Step ring now fall back to Archimedean rings
  (info note) instead of stubs or a failed part; thin islands in multi-island
  mode get one wall lap.
- **Fill Solid** (`fill_solid`, opt-in): spirals lay as many tracks as fit (flat
  parts and STL slices). Mean STL coverage 61 % → 79 %. The low-coverage warning
  names it.
- `count_crossings` moved to `geometry._common` (one bulk STRtree query).

Goldens unchanged.

### Fixed (Phase 28 — real-world STL import)
Tested 25 meshes (pen holder, cylinder, cube, cone, pyramid, sphere, tray, tube, torus,
bracket with holes, table, two parts, inch/metre models, off-origin, missing face,
flipped normals, overlapping bodies, thin walls, thin plate; binary/ASCII STL, OBJ)
with every infill and island mode.
- **Silent truncation of broken meshes**: a single missing triangle left slice
  contours open; those slices were dropped and a 30 mm cylinder printed 1.4 mm tall
  with status Pass. Open contours are now stitched (gaps up to `stl_stitch_mm`,
  default 5 mm, as Cura's stitching) and every mesh problem becomes a validation
  warning: not watertight, holes bridged, holes too large (outline dropped), empty
  slices inside the model.
- **Overlapping bodies cancelled** (even-odd across the whole mesh turned the overlap
  into a hole): bodies are now sliced separately and unioned; a body with inward
  normals is a cavity. numpy-only body split (`mesh_bodies`).
- **Serpentine / 45° hatch on parts with holes or concavities**: kept only the longest
  segment per scan line, so U-turns crossed holes (320 mm of an 880 mm tube layer in
  mid-air). Now a boustrophedon decomposition: every segment kept, runs where the
  convex hull of consecutive segments lies on the part, joined by connectors that stay
  on the part and avoid laid and future fibre. Convex parts keep the single zigzag.
- **Angled zigzag layers were shifted**: rotated back about the path's own centroid
  instead of the outline's (0.5 mm on a triangle, off the part around holes).
- Thin walls: zigzag erosion falls back to one gap (U-turns stay inside) before the
  bare outline.
- `printable_boundary` dropped holes (fillet works on the exterior): coverage and the
  boundary wall now respect bores.
- Layers on sliced meshes start where the last ended (outer-ring phase / Corner-Step
  seam follow the previous end) instead of a chord across the rings.
- `stl_scale` (GUI "STL Scale") and a unit hint for models under 5 mm; specific errors
  for walls thinner than one track and for Fermat on single-track walls; the
  width/height constraint note no longer appears for STL; low-coverage warning names
  the Tracks Per Layer cap.
- GUI: "Print All Islands" now triggers a re-slice.

Golden changes: `*_serp` and `layup_*_serp` move back by <= 0.29 mm (rotation pivot
fix); everything else byte-identical. Built-in sweep crossings 19 -> 1.

### Added (Phase 27 — calibration coupons, measured pressure advance, seam stagger)
All opt-in; with defaults every part's output is byte-identical (goldens unchanged).
- **Calibration coupons** (`cfrp_core.calibration`, GUI *Tools > Generate Calibration
  G-code…*, `tools/make_calibration.py`): pump floor (lines at descending speed, flow
  following speed), bend radius (U-turns at descending radius), pressure advance
  (slow/fast/slow lines, one per advance, planned with the part's own accel and
  look-ahead), track gap (one exact-offset spiral whose ring spacing grows band by
  band). One continuous stroke each, labelled bands, reading instructions in the
  header.
- **Pressure advance table** (`kinematics.pressure_advance_table`, GUI "PA Table"):
  measured (speed, advance) pairs interpolated per point; a constant table gives
  exactly the fixed-advance output.
- **Seam stagger** for round revolve shells (`seam_stagger_deg`, GUI "Seam Stagger";
  0 = aligned as before).
- G-code writer: optional per-point `comment` (used by coupons; absent in parts).

### Fixed (Phase 26 — multi-layer toolpath planning)
New `tools/multilayer_audit.py` judges what happens between layers (per seam: ramp
chord, fibre reversal, steepest step; per part: seam stacking, footprint drift,
coverage, Z monotonic) over 252 multi-layer cases. Sweep: Pass 451 → 518, steep ramps
6 → 0, config errors 32 → 0. Goldens regenerated deliberately (see bottom).
- **Seam tail trim dropped a whole segment**: `trim_trajectory_tail` deleted the
  vertex past the cut without adding the cut, so on long straight segments the
  layer ended early (113 mm on a Corner-Step rectangle edge, 128 mm on a wall side)
  and that stretch was driven as ramp (ramp speed, e_mult 1). The vertex is now
  moved onto the cut, keeping its planned speed/flow.
- **Corner-Step rectangles, multi-layer**: odd layers use a new analytic outward
  path (`_rect_path_outward`, same clockwise winding, starts where the inward path
  ends; its steps provably do not cross) instead of the reversed path, and inward
  layers after one start with ring 0's corner arc instead of cutting it. No fibre
  reversal at any seam; rectangles pass.
- Corner-Step polygon rings are sampled ≤ 0.5 mm (fixed 256 points left 1.6 mm
  chords on big rings, cutting their r_min corners).
- **Ramps**: a short Hermite whose end tangents disagree with the chord falls back
  to a straight ramp when any step would exceed the angle (was up to 67° on narrow
  triangle seams); head extension cuts inside long segments.
- **Zigzag layer start** penalises folding back on the arrival direction.
- **Flat track counts** (Archimedean, Corner-Step rectangle) are capped to what fits
  with a note, like revolve shells, instead of failing every layer.
- Curvature audit slack 2% (seam cut points inserted mid-arc read ~1.7% under).

Audit after: every spiral (Archimedean, Fermat, Corner-Step) on every shape has no
fibre reversal at seams (except the 135×25 triangle, whose innermost ring is a
sliver), ramp chords ~6 mm, steepest ≤ 2.3°, footprint drift ~0. Remaining by
design/physics: line patterns (serpentine/hatch) fold back at some seams because a
scan line ends heading into the edge; seams alternate between two spots on flat parts
and align on revolve shells (one vertical seam line).

Golden changes: every flat multi-layer case gains the seam cut point (≈1 point per
seam) and moves slightly; statuses unchanged.

### Fixed (Phase 25 — curvature: real kinks removed, audit made exact)
Sweep (`tools/validation_sweep.py`, 1182 cases): Pass 95 → 451, crossings 60 → 16,
steep ramps 33 → 6, no crashes. Goldens regenerated deliberately (see bottom).
- **`enforce_min_radius` was creating kinks**: arcs built at exactly r_min read
  2.99999… and were "smoothed", bending their joins to R ≈ 1.6 mm (every Corner-Step
  corner; also crossings). It now ignores radii within 0.1% of r_min.
- **Curvature audit measures bend over 1.5 mm of tow** (`local_bend_radii`):
  length / turning within the window. Exact on arcs at any sampling; a corner after
  a long straight still reads tight; a coarse polygonal arc resampled finely no
  longer reads as a tight bend.
- **Corner-Step on polygons**: ring-to-ring steps are lane changes of length
  1.5·√(6·gap·r) on one seam (middle of the longest straight), so they bend at
  ≥ r_min and never drift onto corners; outward (odd) layers keep the winding
  instead of reversing the fibre at the seam. Circle/hexagon/triangle multi-layer
  now pass. Rectangles keep the analytic path; its odd layers are still reversed.
- **Boundary wall hand-over**: the wall seam is the projection of the previous end
  (or the middle of the longest side), not the nearest polygon vertex (usually a
  corner), and wall↔infill steps are the same lane change. Fermat and Archimedean
  enter at the wall's seam in its direction.
- **Fermat on revolve shells** switches to Archimedean whenever gap < 2·r_min (its
  reversal joins adjacent tracks, ≤ gap/2 radius, on every layer — the old
  wall-band test did not capture that). Flat Fermat gets an explanatory note.
- **Ramp head extension** cuts inside long segments (it skipped to the next vertex,
  e.g. 120 mm away on a Corner-Step rectangle) and is capped at two seam-trims, so
  an impossible ramp (thick layer, shallow angle) is still reported. Reversal seams
  start the ramp at the tail cut point.
- **Coverage metric** repairs invalid tow strips and can no longer fail a slice.

Remaining curvature is physical: serpentine/hatch and Fermat U-turns join adjacent
tracks (radius ≤ gap/2) whenever gap < 2·r_min; the constraint notes say so.

Golden changes: G-code changed for `*_fermat`, `*_serp`, `layup_*_serp`,
`rectangle_arch`, `hexagon_arch`, `triangle_arch`, `rectangle_arch_boundary` (smoother
seams). Now Pass: `circle_arch`, `rectangle_arch`, `rectangle_arch_boundary`,
`sphere_arch`, `dome_arch`, `taper_arch`, `conical_dome`. Serpentine counts rise
(every point of their 0.6 mm U-turns is counted now).

### Fixed (Phase 24 — validation sweep: every shape × infill × key setting)
Found with `tools/validation_sweep.py` (1182 cases from GUI defaults). Before:
406 Pass / 702 Warning / 42 Fail / 32 config errors, and two checks were blind.
Goldens regenerated deliberately (see bottom).
- **Fail: empty trajectory, square tube with 1 track** (every size). The hole kept
  sharp corners inside ~5 mm outer fillets, thinning the wall to 0.8 mm at the
  corners so no ring passed the hole clearance. Hole corners are now concentric
  with the outer ones (`r_outer − wall`).
- **Fail: empty trajectory, revolve wall wider than the radius allows** (e.g. 7
  tracks at R 10 mm). The track count is now capped to what fits at min bend
  radius, with a constraint note; a part too small for one track raises a clear
  error, as does a shell where no layer fills.
- **Missing layers mid-shell** (tapered/conical, 1 track). pyclipper occasionally
  returns a micro self-intersecting offset; `fillet` grew it into a spike that hit
  the hole and dropped the ring. Invalid clipper output is now repaired.
- **Square tube connector cut the corners**: the helical connector lapped a circle.
  For non-round shells it now follows the rings' own outline (polar blend), and
  their spiral pairs ring points by angle (`resample_polar_ring`), which cannot
  cross for nested star-shaped rings. Round shells unchanged (byte-identical).
- **Fermat layers started across the part**: the 180° seam phase-shift left the
  jump from the previous layer as a straight chord at layer Z under every ring.
  Layers now enter where the last one ended, choosing the winding (`mirror`) that
  continues its direction instead of reversing.
- **Zigzag (serpentine / 45° hatch) entries cut across their own lines**: the
  layer now starts at the zigzag corner nearest the previous end (or the wall's
  end), routed along an edge corridor if the straight jump would still cross.
- **Zigzag U-turns**: were circular caps fitted to the chord (90° kinks at the
  joins; wrong-way bulges at slanted/curved edges). Now a straight level-off plus a
  semicircle of radius gap/2 (`_uturn`): tangent-continuous, never crosses its
  neighbours. Line ends are eroded by `max(r_min, gap)` so turns stay inside.
- **Steep layer ramps** (Corner-Step, short seams): `append_layer(min_run=...)`
  moves the head cut until the ramp has the horizontal run the transition angle
  needs; reversal seams (turn > 90°) use a straight ramp instead of a hairpin.
- **Validator: self-crossing check was blind and noisy.** It counted repeated points
  only when `is_simple` failed (false positives on seam overlaps, missed real
  X-crossings). It now counts segment pairs crossing at ≥ 20° (shallower overlap is
  reported by the coverage metric).
- **Validator: curvature audit was blind at corners after long segments.** The
  three-point circumradius grows with leg length (a 90° corner after a scan line
  read ~25 mm). Now `local_bend_radii`: ½·min(leg) / sin(θ/2) on the de-slivered
  path, 1% slack for arcs at exactly r_min.
- New constraint note for line patterns with gap < 2·r_min (U-turns are at most
  gap/2 radius — physics, not a defect).

After: 0 Fail; real crossings 999 → 60 (degenerate 135×25 triangle corners, Fermat
centre); steep ramps 252 → 33; curvature warnings now appear where they are real
(serpentine/hatch U-turns, Fermat centre, Corner-Step corners, wall joins).

Golden changes: paths changed for all `*_fermat`, `*_serp`, `layup_*_serp`,
`triangle_arch` (seam/entry/U-turn fixes) and `square_tube_arch` (corner fix:
9963 → 12739 points, full 3 rings through the corners). Archimedean and revolve
G-code is otherwise byte-identical; their validation messages changed only through
the stricter audits (1–6 tight points each; `rectangle_arch_boundary` 38 at the wall
join; `conical_dome` loses a false "crosses itself").

### Added / Fixed (Phase 23 — robust STL slicing, multi-island strokes, coverage metric)
See `docs/SLICER_BENCHMARK.md` item 1. Golden outputs unchanged (no STL cases).
- **Fix: STL import was broken without scipy/networkx.** Trimesh's `section()` needs
  scipy and `fill_holes()` needs networkx; neither is a declared dependency, and
  the exceptions were swallowed, so every slice was dropped ("no valid slices") and
  non-watertight meshes crashed on load. Slicing is now done in numpy + shapely:
  triangle-plane segments (edge points always interpolated from the lower vertex,
  so shared edges join exactly), chained into rings, combined even-odd. Holes and
  every island are kept, in world XY. Mesh repair is best-effort.
- **Slice closing radius** (`geometry.stl_closing_radius_mm`, default 0.049 mm, as
  Orca's `slice_closing_radius`): closes small leaks in bad meshes.
- **Multi-island STL** (`geometry.stl_islands="all"`, GUI "Print All Islands"):
  every island of a slice is printed in one stroke. Each island is filled with a
  path that enters and leaves on its perimeter (Fermat for spiral infills,
  serpentine for line infills); connectors leave from the side facing the next
  island, retracing the outer track ring when a straight exit would cross laid
  fibre. Connector points carry `is_bridge`; validation reports bridged length.
  Default `"largest"` keeps the previous single-island behaviour.
- Fix: an STL layer whose Archimedean or Corner-Step track count did not fit was
  silently skipped (Corner-Step could yield an empty trajectory); it now falls
  back to as many tracks as fit. If no layer fills, slicing raises a clear error.
- Fix: an empty slice no longer collapses the Z of every slice above it.
- **Coverage metric** (`cfrp_core.coverage`): per-layer fibre coverage (void %) and
  tow overlap; area-weighted totals in `SliceResult.stats` and the GUI stats panel.
- Validation: new warnings for island bridges and for layers with no toolpath.
- Internal: `arc_along_ring` moved from `fermat.py` to `geometry/_common.py`.

### Changed / Fixed (Phase 22 — continuous helical seams for revolve shells)
- **Revolve shells are one continuous stroke** (vase-mode style): rings are linked
  by a forward helical connector (no trimming, no F300 `STRICT Z-SEAM LIFT` block,
  no direction reversal at seams). Z climbs linearly over each ring + connector,
  radius blends with a smoothstep, speed is planned once over the whole path.
- Single-track (single-ring) layers are exactly one helical lap each (no retraced
  lap, no false "path crosses itself" warnings); first/last layers stay whole.
- Fermat spiral on a revolve wall band narrower than 2×min radius + gap is
  replaced by Archimedean with an info note (the Fermat U-turn cannot fit).
- Flat-laminate layer ramps are tangent-continuous (cubic Hermite) instead of a
  straight chord.
- Validation: Z-aware self-crossing check; new curvature warning computed on the
  final bed-fitted trajectory (replaces the pipeline info note).
- GUI: retired slicer threads are kept alive until finished (fixes a hard crash
  when parameters change during a running slice).
- Performance: vectorized ring resampling; per-layer Archimedean path cache
  (full sphere 4.6 s -> 1.6 s cold, 0.7 s when only non-geometry params change).

### Added / Fixed (Phase 18 — full outer perimeter + 45° diagonal entry + 45° diagonal hatch)
- **Full outer-boundary trace**: outside-in archimedean spiral now opens with a
  complete closed lap of the outermost ring before stepping inward, guaranteeing
  full perimeter coverage on every even layer.
- **45° diagonal entry segment**: after the outer lap, a 3 mm bridging segment
  exits the perimeter seam at ~45° (bisector of ring tangent and inward normal)
  and lands on ring-1, replacing the previous abrupt radial step.
- **45° Diagonal Hatch** infill pattern: new option in the infill dropdown.
  Uses `oriented_serpentine` at +45° on even layers and −45° on odd layers for
  balanced cross-ply coverage.
- **Seam-trim ramp fix** (triangle and other narrow shapes): passes the previous
  layer's endpoint as `seam_hint` to inside-out `archimedean_path`, aligning the
  innermost-ring phase anchor with the outside-in seam so the layer-to-layer
  ramp trim cuts diverge correctly and the ≤30° ramp limit is always met.

### Fixed (Phase 12 — Fermat 2+ islands ring-arc fix)
- **Fermat connector no longer crosses printed rings** in non-convex shapes with
  2+ simultaneously-open child branches.  Root cause: the straight connector
  between child sub-regions exited the innermost printed A-ring boundary in
  non-convex geometries (e.g. L-bracket).
  Fix: new `_arc_along_ring(ring_poly, p_from, p_to)` helper routes the
  inter-child connector along the shorter arc of `a_rings[-1].exterior`
  instead of using a straight line; `visit_children` receives `innermost_ring`
  and applies the arc bridge between every pair of children (not before the
  first). When no rings exist yet (very small shapes), `poly` itself is used
  as a proxy ring.
- `fermat_spiral_path` docstring updated: known limit note removed.
- `docs/ARCHITECTURE.md`: Phase 12 status, known issues cleared.

### Added (Phase 11 — About dialog + trajectory CSV export)
- **Help → About**: dialog showing Python version, PySide6 version, and a
  one-line summary of completed phases.
- **Export CSV** button in G-code tab: writes the full trajectory as a CSV
  (columns: idx, x, y, z, v, dist, e_mult, layer, is_transition, layer_start).
  Enabled only when a trajectory exists; disabled until first successful slice.

### Added (Phase 10 — keyboard shortcuts)
- Ctrl+S → Save Parameters
- Ctrl+O → Load Parameters
- Ctrl+Shift+R → Reset to Defaults
- F5 → Slice Now (bypass debounce, force immediate re-slice)
- Ctrl+Q → Quit
- Escape → Cancel running slice (window-level shortcut, works without opening menu)
- All shortcuts shown in the File menu next to their actions.

### Added (Phase 9 — cancel button + window geometry persistence)
- **Cancel button** in the status bar: visible while slicing, hides on
  completion. Calls `SlicerWorker.cancel()` (cooperative flag) then
  disconnects signals so stale results are silently dropped.
- **Window geometry persistence**: `closeEvent` saves geometry via QSettings;
  `__init__` restores it on next launch (size, position, maximised state).

### Added (Phase 8 — print time, fiber length, fiber mass)
- `SliceResult.stats`: pre-computed dict of `print_time_s`, `fiber_length_mm`,
  `fiber_mass_g` (sum over non-transition trajectory points using `dist/v` for
  time and `fiber_weight_g_per_mm` for mass).
- Dashboard tab now shows Print time (h/m/s), Fiber length (m + mm), and
  Fiber mass (mg + g) below a separator after the geometry stats.

### Added / Fixed (Phase 7 — Recent Files + layer-height clamp)
- **Recent Files** submenu (File → Open Recent): remembers the last 8 saved/
  loaded `.json` parameter files via QSettings; includes "Clear Recent Files".
- **Layer-height clamp consistency**: `build_flat_laminate` now clamps
  `layer_height` to ≥ 0.05 mm (same as `build_revolve_shell`), preventing
  degenerate zero-height layers if a very small value slips through.

### Fixed (Phase 6 — Fermat seam phase-shift)
- **Fermat layer transitions now Pass validation** (previously Warning for all
  Fermat cases including `cylinder_fermat`).  Root cause: both the end of
  layer N and the start of layer N+1 landed on the outer ring at nearly the
  same angular position → XY gap ≈ `track_gap` → near-vertical ramp.
  Fix: pass `entry_hint = opposite(previous_layer_end)` to
  `fermat_spiral_path`, rotating the outer-ring phase-anchor ~180° each
  layer.  XY gap is now ≈ infill diameter, ramp angle ≈ 0.3°.
- Applies to flat laminates (`laminate_layer`) and revolve shells
  (`build_revolve_shell`) using Fermat infill.
- Golden data regenerated for all 6 Fermat cases; all now Pass.

### Added (Phase 3 — PySide6 desktop app)
- `gui_app.py` — entry point: `.venv312\Scripts\python.exe gui_app.py`
- `gui/` package: `main_window`, `controls_panel`, `viewer_gl`, `results_panel`,
  `slicer_worker` (slicing runs in a background QThread; UI stays responsive).
- Dark-themed PySide6 window: left parameter panel + right tabs (3D View /
  Dashboard / G-code). Slices automatically 500 ms after any parameter change.
- 3D viewer uses pyqtgraph OpenGL — fiber path coloured by speed (Turbo
  palette), layer isolation slider, print-bed mesh.
- G-code export via Save dialog.
- `pyproject.toml` `[gui]` extra: `PySide6 ≥ 6.7`, `pyqtgraph ≥ 0.13`,
  `PyOpenGL ≥ 3.1`.

### Changed (Phase 2)
- **Spiral Z-ramping** for all revolve shells (sphere, dome, cylinder, tube,
  taper, conical dome). Z increases continuously along each layer's path
  instead of stepping at the seam, eliminating the visible layer transition.
- **Conical Dome** promoted from a fixed-speed specialty shape to the revolve
  pipeline: now gets multi-track walls, speed planning, and spiral Z-ramping.
  Radius profile: r = R(1 - progress).
- **Default part** changed from 10 to 7 tracks per layer so the default
  135 × 25 mm rectangle slices successfully at startup.
- **Mushroom stem height** labelled as "Stem Top Height (absolute Z, mm)" in
  the UI for clarity.

### Removed
- **Torus (Z)** shape deleted (was a decorative looping curve with 360
  self-intersections, not a printable geometric torus).

### Internal
- Phase 1: all slicing logic moved into the UI-free `src/cfrp_core` package
  (golden outputs unchanged: G-code byte-identical, arrays within 4e-15).
  - Typed, frozen pydantic v2 config (`ProcessConfig` and sections) replaces
    the flat `sys_config` dict; validators carry the legacy error messages.
    `from_legacy_dict` converts old dicts.
  - `e_const` is computed by the core, no longer by the sidebar.
  - `st.cache_data` replaced by `functools.lru_cache` (copies returned).
  - Speed planner vectorised (≈7× faster); accel/decel scans kept exact.
  - Machine bed moved to a `MachineProfile` JSON (same 180 × 220 × 200 mm,
    1 mm margin default).
  - Bed auto-positioning is returned as a note instead of the core calling
    `st.info`.
  - Root modules `geometry.py`, `kinematics.py`, `specialty.py`,
    `validation.py`, `gcode.py`, `machine.py` removed; the Streamlit app is a
    thin front end over the core.
- Phase 0: git repository, `pyproject.toml` (ruff, pytest, hypothesis
  config), `requirements.lock` pinned for Python 3.12, CI workflow for
  `windows-latest`, 27 golden characterization cases, `docs/ARCHITECTURE.md`,
  `docs/SPEC_current.md`. Lint-only code fixes (import order, explicit
  `zip(strict=False)`, one statement per line); no behaviour change.
