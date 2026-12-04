# Audit of every clickable control (December 2026)

Date: 2026-12-03, on branch `ui-rebuild` after task 3.3 of
[PLAN_REMAKE_2026-12.md](PLAN_REMAKE_2026-12.md). Source: the running app
(every button, toggle, tab, menu entry, combo box, slider and text field,
listed by walking the widget tree offscreen) plus the code behind each one.

Not covered here: the 92 setting rows of the Settings panel. They have
their own audit, [AUDIT_SETTINGS_2026-11.md](archive/AUDIT_SETTINGS_2026-11.md).
Repeated controls (one row per layer in a table, one card per coupon)
count once: about 150 controls in the app, about 80 distinct ones below.

## 1. Method

Each control gets the same six questions:

1. **Why is it needed?** What job does a user do with it, and how often?
2. **Why is it here?** Is this where the user is when they need it?
3. **Is it redundant?** Does another control do the same thing?
4. **Remove, move, merge or keep?** What happens to the user if it goes?
5. **Advantages and disadvantages** of the present form.
6. **What to do**, as a verdict:

| Verdict | Meaning |
|---|---|
| Keep | Right job, right place |
| Change | Keep the job, fix the label, state or look |
| Move | Right job, wrong place |
| Merge | Two controls do one job: keep one |
| Hide | Only show it when it applies |
| Remove | No job left once the rest of the plan is done |

Rules used to judge (from the design contract, section 3 of the plan): one
primary action per workspace; a control is shown only where it applies;
one place per job; a menu entry may mirror a button (menus are how users
find things and learn shortcuts) but two buttons must not.

## 2. Summary

Most controls earn their place. The largest problems:

1. **Files are saved and opened three ways.** File > Save/Open Project,
   File > Save/Load Parameters, and the Board's own Open/Save. Ctrl+S
   saves *parameters*, not the project: a user who presses Ctrl+S and
   reopens the file has lost the board.
2. **Export is spread over four places.** File menu (Save G-code, Export
   CSV, Save Report), the G-code page (Save G-code, Export CSV), the 3D
   view (Save image), and the Board (Export DXF). Task 3.4 already plans
   one export menu.
3. **Two slice buttons in the Board** (the bar's Slice and "Slice board
   ▶"), which slice different things.
4. **Two ways to keep a part.** A Part preset (Save as… under ⋯) and a
   saved part in the Library (Save current as part…) both store the part
   settings, in different lists.
5. **Toggles that do nothing for most parts.** "Travel" shows ink travel
   moves, but a fibre part has none (one continuous stroke is a rule of
   the slicer), and it is on by default. "Resin" only works in Feature
   colours.
6. **The Board does things its own way.** Easy/Advanced where Prepare has
   Simple/Advanced/Expert; ink profiles in a Save as/Delete row where
   Prepare has preset pickers; its own Undo/Redo buttons; two rotate
   buttons. Its tool row is 1037 px wide on one line.

## 3. Shell: workspace bar, status bar, menus

| Control | Why needed / why here | Redundant with | Verdict | Reasoning |
|---|---|---|---|---|
| Prepare / Preview tabs (Ctrl+1, 2) | The main flow: set up, then check | View menu (mirror, fine) | Keep | Every slicer has these two; the bar is where the eye starts |
| Specimens tab (Ctrl+3) | Lab test pieces to a standard (ASTM) | None | Merge (D1) | Used rarely and by fewer people than Prepare; it sits in the main flow but never uses Preview |
| Calibrate tab (Ctrl+5) | Coupons that measure the machine and the material | None | Merge (D1) | Same as Specimens: a side job that writes G-code files of test pieces |
| Board tab (Ctrl+4) | The circuit on the part | None | Keep | Decided (section 12 of the plan): the board editor stays in the app |
| Auto-slice | Slice again on every change, stay in Prepare | None | Keep | Pro: instant feedback. Con: slow on big STLs, so it must be possible to switch it off |
| Slice (F5) | The primary action of Prepare | File > Slice (mirror) | Change | In Preview the primary action is Export (task 3.4). The button should read **Slice** in Prepare, **Export G-code** in Preview, and **Cancel** while slicing |
| Status bar Cancel | Stop a slice | Esc | Merge | Into the Slice button (above): the eye is on the button that started the slice |
| File > Open Project… (Ctrl+Shift+O) | Open the whole document | Load Parameters, Board's Open… | Merge | Into **File > Open…** (Ctrl+O), which already reads both `.cfrpproj` and `.json` (`_load_from_path`) |
| File > Save Project… (Ctrl+Shift+S) | Save the whole document | Save Parameters, Board's Save… | Change | Becomes **Save** (Ctrl+S) and **Save As…** (Ctrl+Shift+S). Desktop apps save the document on Ctrl+S |
| File > Save Parameters… (Ctrl+S) | Settings only as JSON (the old format) | Save Project | Move | To **File > Export > Settings only (.json)…** (D3). Today it holds the most used shortcut and drops the board |
| File > Load Parameters… (Ctrl+O) | Read the JSON | Open | Merge | Into File > Open… (same function underneath) |
| File > Open Recent | Back to recent files | None | Keep | Standard |
| File > Reset to Defaults (Ctrl+Shift+R) | Start over | The preset ↺ button, Undo | Move | To the Edit menu, next to Undo (it is an edit). Check it can be undone |
| File > Open STL… | Bring in a model | Library card "Open an STL file…", the STL setting's Browse | Change | Rename **Import STL / OBJ…**. The other two stay: one is an empty state, one sits at its setting |
| File > Slice (F5) | Menu mirror of the button | Slice | Keep | Menu mirror, teaches F5 |
| File > Save G-code… / Export Trajectory CSV… / Save Report… | Outputs of a slice | G-code page buttons | Merge | Into **File > Export ▸** (G-code, Report, Trajectory CSV, Image of the view), the same list as the Export button (task 3.4) |
| File > Wind Turbine Kit… | Writes matching blade, hub and nose projects | None | Move | To the Library as a kit entry: the Library is where ready parts come from; the File menu is for files |
| File > Quit | — | Window close | Keep | Standard |
| Edit > Undo / Redo Settings Change | Undo a setting | Board's Undo/Redo buttons | Keep, then Merge | One undo stack for the app is task 5.2; then the labels become plain "Undo" / "Redo" |
| View > workspaces, Library (Ctrl+L) | Keyboard and discovery | Bar, Library tab | Keep | Menu mirrors |
| View > Theme > System / Dark / Light | Theme choice | None | Change | All three carry the System tooltip ("System follows the light or dark setting of Windows"); give Dark and Light their own |
| Help > About | Version | None | Keep | Add the shortcut map and the docs link (task 6.2) |

## 4. Prepare: left panel

| Control | Why needed / why here | Redundant with | Verdict | Reasoning |
|---|---|---|---|---|
| Settings / Library tabs | Two ways to start: set it up, or pick a part | View > Library | Keep | One tab level, as the contract allows |
| Preset combos: Part, Fibre & resin, Machine | Pick a starting set | Library (for Part, see D2) | Keep | The pattern current slicers use (printer, material, process) |
| Preset ↺ | Back to the preset's values | Reset to Defaults | Change | Has an accessible name but no tooltip; add "Back to the preset's values" |
| Preset ⋯ (Save as…, Delete) | Keep your own copy | Library "Save current as part…" (Part only, D2) | Keep | If D2 merges, Save as… under Part is the one way |
| Simple / Advanced / Expert | How many settings show | Board's Easy / Advanced | Keep | Decided. The Board should use the same words |
| Search settings (and its clear ×) | Find any setting by name | None | Keep | Search finds every setting at any level: the reason three levels are safe |
| Layer stack (fold) | Show or hide the height ranges | None | Keep | Folded by default keeps Prepare simple |
| Stack: Add / Split / Merge up / Delete | Edit the height ranges as groups | Typing ranges in Expert | Keep | Each is one step in the editor; the text setting stays for power users |
| Stack: Clear | Remove every group | Delete, Undo | Change | Destructive and next to Delete; move it under a ⋯ at the end of the row (Undo still covers it) |
| Stack group fields (pattern, fill, layup, heights) | The group's own settings | The part's settings | Keep | "Part's own" as first item says what an empty field means |

## 5. Prepare: Library

| Control | Why needed / why here | Redundant with | Verdict | Reasoning |
|---|---|---|---|---|
| Search parts, standards, shapes | Find a part | None | Keep | — |
| Empty state: Open an STL file…, Set up a plate in Settings | First start: two ways in | File > Import STL | Keep | Empty states are where new users look |
| Load | Use the selected part | None | Change | Rename **Use part** (what it does, not how) |
| Load as part | Use a specimen as one ordinary part | Specimens workspace | Hide | Show it only when the selection is a specimen; next to Load it asks "which load?" |
| Delete | Delete my saved part | Preset ⋯ > Delete | Keep (D2) | Only for my parts |
| Save current as part… | Keep the part settings in My parts | Part preset Save as… | Merge (D2) | Two lists of saved parts is one too many |

## 6. Preview

| Control | Why needed / why here | Redundant with | Verdict | Reasoning |
|---|---|---|---|---|
| Status pill and summary | Pass / Warning / Fail once | None | Keep | Done in 3.2 |
| Issues show/hide (arrow) | Open the issue list | None | Change | No text: make "4 note(s)" itself the button |
| Show on part (per issue) | Jump to the layer | None | Keep | Done in 3.2 |
| Slice again (stale badge) | Settings changed since the slice | Slice button | Keep | Only shown when stale; it says why the view is old |
| Iso / Top / Front / Side / Fit | Camera presets | Keys 0, 1, 3, 6, F | Change | Keep, as one segmented group. Keys 2, 4, 5 (bottom, rear, left) have no button: list them in the shortcut map |
| Ortho | Projection | None | Keep | Labelled toggle (3.3) |
| Colour: Feature / Speed / Layer / … | What the colour means | None | Keep | The legend under the view follows it |
| Save image… | PNG of the view | None | Move | Into the Export menu as "Image of the view…". Rare; frees the top row |
| Show: Lower layers, Outlines, Part | What is drawn | None | Keep | Each hides something you may need to see past |
| Show: Resin | The resin coat in Feature colours | None | Hide | Only in Feature colours (its own tooltip says so); in other modes it does nothing |
| Show: Travel | Ink travel moves | None | Hide | A fibre part has no travel: one continuous stroke. Show it only when the result has ink travel |
| Show: Measure | Click two points for a distance | None | Move | It is a tool, not something drawn: put it with the camera buttons |
| Show: Problems, Cavities (n) | Broken mesh spots, voids | None | Keep | Already shown only when there are any, with a count: the pattern the others should follow |
| Layer range slider | Which layers show | None | Keep | — |
| Play / Pause, speed (1x…500x), scrubber | Watch the print in time | None | Keep | — |
| Summary / Fibre per layer / G-code | Details beside the part | None | Keep | Done in 3.3 |
| G-code page: Save G-code… / Export CSV… | Write files | File menu, Export button | Remove | After 3.4 the Export button does both; the page shows the text |
| Fibre chart: Table | Same numbers as a table | None | Keep | Accessibility: a chart needs a table view |

## 7. Specimens

| Control | Why needed / why here | Redundant with | Verdict | Reasoning |
|---|---|---|---|---|
| Specimen (template) combo | Which standard | Library specimens | Keep | — |
| Project code, thickness, count, spares, gap | The job | None | Keep | — |
| Add level / Remove level | Several layups in one job | None | Keep | — |
| All levels on one bed | One stroke for all | None | Keep | — |
| Shuffle levels + Seed | Random slots | None | Change | Show Seed only when Shuffle is on |
| Yarn tex, fibre density (Vf) | Nominal fibre volume | None | Change | Task 4.2: empty with a placeholder, no fake zeros |
| Write files… | The primary action | None | Keep | One primary button: right |
| Save as template… | My own template | None | Keep | — |
| Bed preview file combo | Which written file to show | None | Hide | Empty until files are written: hide it until then |

## 8. Calibrate

| Control | Why needed / why here | Redundant with | Verdict | Reasoning |
|---|---|---|---|---|
| Write all coupons… | One folder with all coupons | The per-card buttons | Keep | Batch and single are different jobs |
| Write G-code… (per card) | One coupon | Write all | Keep | Task 4.3 adds the measured-value field to each card, the reason the page exists |

## 9. Board

| Control | Why needed / why here | Redundant with | Verdict | Reasoning |
|---|---|---|---|---|
| Easy / Advanced | Fewer or all tools | Prepare's Simple / Advanced / Expert | Change | Rename Easy to **Simple**: one word for one idea across the app |
| New, Example | Start a board | — | Keep | — |
| Open… / Save… (.spcb.json) | Board files | File > Open / Save (the project holds the board) | Move | Into Import/export ▾ as "Board file…"; the project is the document (D4). Also frees width toward 1280 px |
| Undo / Redo buttons | Undo a board edit | Ctrl+Z / Ctrl+Y, Edit menu | Remove | After task 5.2 (one undo stack). Until then keep |
| Fit | Whole board in view | None | Keep | — |
| Import / export ▾ (DXF outline, netlist, export DXF) | Outside files | File menu | Keep | Board imports belong with the board; File > Export lists the export too |
| Show connections | Dashed lines between unconnected pads | None | Keep | — |
| Tools: Select, Square / Rounded / Free-shape board, Hole, Wire, Pad, Zone, Part | Drawing tools | Simple mode's steps (Make board, Place a hole…, Draw wire, Select) | Keep | The steps are a guided version of the same tools; fine while only one set shows at a time |
| Auto-route connections | Draw every dashed connection | Simple mode's "Auto-route the dashed connections" | Keep | Same function, one per mode; give both the same label |
| Crossover (level 2) | New wires on level 2 | None | Keep | — |
| Strain gauge… / Electrodes… / Coil… | Sensor generators | None | Keep | The Board's real strength |
| ⟲ 90° / ⟳ 90° | Rotate | R / Shift+R | Merge | One **Rotate 90°** button (R); Shift+R rotates back. The glyphs are missing from some fonts (task 5.4) |
| Delete | Remove the selection | Delete key | Keep | Visible for mouse users |
| Copy / Paste / Duplicate | Clipboard | Ctrl+C / V / D | Change | Keep Duplicate as a button; Copy and Paste go to a right-click menu (keyboard habits) |
| Slice board ▶ | Slice fibre and ink | The bar's Slice | Remove | After task 5.3b the bar's Slice slices the whole project, fibre and ink stages. Two slice buttons in one workspace make the user guess |
| Print mode (Structural / Fibre only / Electronics only / Embedded) | What to print | Shown in both modes | Keep | Becomes the stage choice in task 5.3b |
| Side tab: Checks | Design rule checks | None | Keep | — |
| Side tab: How to | Help text | None | Move | Into a "?" popover or first-run tip; a tab of text pushes the useful tabs aside |
| Side tab: Ink settings | DIW process settings | Prepare's Settings | Move | Into the stage settings (task 5.3b): settings follow the selected stage |
| Side tab: Layers (table, +Insulation / +Ink / +Cover, Earlier / Later, UV cure) | Order of ink layers | Prepare's Layer Stack | Merge | Task 5.3b: one stack shows fibre and ink stages |
| Ink profile row (combo, Save as…, Delete) | Saved ink settings | Prepare's preset pickers | Merge | Make Ink a fourth preset kind with the same picker (combo, ↺, ⋯) |
| Conductive / dielectric "(keep), Silver flake…" combos and Simple mode's ink combo | Fill in typical values | Ink presets | Merge | These are built-in ink presets in another shape: fold them into the Ink picker |
| Board is carbon fibre (conducts) | Turns on insulation checks | Print mode | Change | Structural and Embedded already mean a carbon board: tick and grey it for them; only Electronics only needs the choice (D5) |
| Insulate under the ink, Cover the wires, Pause before ink, UV cure between ink layers | Process choices | Layer table rows | Keep, then Merge | Become stage rows in 5.3b |

## 10. Decisions

Decided 2026-12-03: D1 merge, D2 one list, D3 Export / Import
only, D4 and D5 fold in (Board files into Import/export, Slice board
removed, carbon board derived from the print mode). The table keeps the
options for the record.

| # | Question | Options | Recommendation |
|---|---|---|---|
| D1 | Specimens and Calibrate: two top-level workspaces, or one "Test prints" workspace with two sections? | Keep both / Merge | Merge: the bar reads Prepare, Preview, Board, Test prints; the main flow stands out |
| D2 | Part presets and the Library's "My parts" both save part settings. One list? | Merge into the Library / Keep both | Merge: My parts also appear in the Part preset combo |
| D3 | Parameters JSON (Save/Load Parameters) | Keep as Export / Import "Settings only" / Remove | Keep as Export / Import: old files still open, the project is the document |
| D4 | Board's own Open/Save (.spcb.json) | Into Import/export / Remove | Into Import/export (a board from another project can still be brought in) |
| D5 | "Board is carbon fibre": derive from print mode? | Derive / Keep as a choice | Derive; a choice only for Electronics only |

## 11. Plan

New tasks C1 to C9. Where a task belongs in an existing one, it is folded
in. Order: C1 and C2 first (the primary action, and the Ctrl+S data
loss), then C3 and C4 (small), then the rest with their phase.

| # | Task | Acceptance | Size | Where |
|---|---|---|---|---|
| C1 | One Export: the bar's primary button reads Slice in Prepare, Export G-code in Preview, Cancel while slicing; File > Export ▸ (G-code, Report, Trajectory CSV, Image of the view, Settings only); remove the G-code page buttons, Save image… and the status bar Cancel | One place per output; a test finds no second Save G-code button; Esc and the button both cancel | M | Replaces 3.4 |
| C2 | File menu: Open… (Ctrl+O, both formats), Save (Ctrl+S, project), Save As… (Ctrl+Shift+S); Import STL / OBJ…; Reset to Defaults into Edit; Wind Turbine Kit into the Library | Ctrl+S then reopen gives the board back; old `.json` files still open | S | New, phase 3 |
| C3 | Preview toggles: Travel only with ink travel, Resin only in Feature colours, Measure beside the camera buttons; the note count is the issues button | A fibre part shows no Travel toggle; an ink build does | S | New, phase 3 |
| C4 | Labels and tips: preset ↺ tooltip, Theme item tooltips, Board Easy → Simple, one label for both Auto-route buttons; a test that every clickable has text or an accessible name, and a tooltip | The test passes | S | Into 6.1 |
| C5 | Library: Use part; Load as part only for specimens; D2 (one list of saved parts) | A saved part shows in the Library and the Part combo | M | New, phase 4 |
| C6 | Specimens: Seed only with Shuffle; bed preview combo hidden until files exist | No empty combo on first open | XS | Into 4.1 / 4.2 |
| C7 | Board tool row: Open/Save into Import/export, one Rotate button, Copy/Paste to a right-click menu, How to as a "?" popover | Board minimum width ≤ 1280 px | M | Into 5.1 and 5.4 |
| C8 | Board into the project: remove Slice board ▶ and the Undo/Redo buttons; Ink settings and the layer table become stages; ink profiles and ink fill-in combos become an Ink preset picker; carbon board derived (D5) | One Slice and one Undo in the app; the Ink picker looks like the other three | L (split) | Into 5.2 and 5.3b |
| C9 | D1: Specimens and Calibrate as one "Test prints" workspace | Four tabs on the bar; Ctrl+4 opens Test prints (the bar's order is Prepare, Preview, Board, Test prints) | S | New, phase 4 |

Checkpoint after C1 to C3: snapshots in both themes, the full suite, and
a keyboard-only run Prepare → Slice → Export.

## 12. Status

2026-12-03, tests in `tests/test_gui_controls.py`.

| # | Status | Notes |
|---|---|---|
| C1 | Done | Replaces task 3.4 |
| C2 | Done | Edit > Undo / Redo read plain "Undo" / "Redo": in the Board workspace they already undo the board |
| C3 | Done | |
| C4 | Done | The test walks every button in the window; 6.1 extends it to every control (`tests/test_gui_a11y.py`) |
| C5 | Done | One store: the Library's parts folder (`.cfrpproj`). Old JSON part presets move there when first listed |
| C6 | Done | |
| C7 | Done | Board minimum width 1167 px (was 1611). Simple / Advanced moved to the top of the left panel, the panel it changes |
| C8 | Done | Done: both Slice board buttons and the Undo / Redo buttons removed (the bar's Slice slices the board), carbon board derived (D5). One undo stack for board and part done (task 5.2); the build's stages in the Layer Stack done (task 5.3b); the Ink preset picker done (task 7.1) |
| C9 | Done | |

Not yet done from the checkpoint: the keyboard-only run Prepare → Slice →
Export on a real screen (snapshots and the suite are done).
