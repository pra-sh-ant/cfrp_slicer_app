# Graph Report - cfrp_slicer_app  (2026-11-16)

## Corpus Check
- 179 files · ~177,288 words
- Verdict: corpus is large enough that graph structure adds value.
- Unclassified: 52 file(s) not represented in the graph (top: .gcode 25, .npz 21, (none) 2)

## Summary
- 2218 nodes · 5375 edges · 99 communities (72 shown, 27 thin omitted)
- Extraction: 91% EXTRACTED · 9% INFERRED · 0% AMBIGUOUS · INFERRED: 490 edges (avg confidence: 0.88)
- Token cost: 0 input · 0 output

## Community Hubs (Navigation)
- Structural PCB Board Slicing
- DIW Ink Config & Crossovers
- PCB Design Footprints & Sensors
- Issues Panel (GUI)
- G-code Writer & Arcs
- Toolpath Mesh (Viewer)
- Archimedean Spiral Infill
- Reports & Coverage Map
- Layer Plan, STL Skins & Recipe
- Wind Turbine Blade & Kit
- Trajectory Contract & Property Tests
- Blade Planform & Revolve Shells
- Height Ranges & Layer Anchors
- Main Window (GUI)
- Ring Blending & Resampling
- Controls Panel & Option States
- Capabilities (Which Settings Apply)
- Airfoil Cross-Sections
- Layer Loop Common (Anchors, Ramps)
- Pre-slice Constraints & Sweep Tests
- ProcessConfig Validators
- Slice Pipeline & Worker
- DIW Conductors & Presets
- Trajectory Validation
- App Entry & Main Window
- Crossing Checks & Trajectory Checker
- Geometry Common & Min-Radius Audit
- Corner-Step & Laminate Layer
- Dashboard & G-code Tabs
- STL Mesh Slicer
- Board Design Model
- Serpentine Connectors & Scoring
- Strict Bends (Dubins Repairs)
- CI & Tooling Imports
- Revolve Regression Tests
- DIW Layer Stack UI
- PCB Editor Actions
- GL Viewer
- GeometryConfig Validators
- Recipe Phase 44 Tests
- Constraints & Hold Points Config
- Profile Row (GUI)
- Legacy Dict Parsers & ConfigError
- Test Helpers & Transitions
- STL Tests
- Island Strokes & Wall Seams
- Calibration Coupons & Kinematics Config
- DIW Config & Traces
- Auto (Best Fit) Candidates
- DXF / Netlist IO
- Layer Plan Tests
- Golden Regenerate & Runner
- Ring Insets & Gap Checks (Fermat)
- Geometry Unit Tests
- Overhang & Height Range Tests
- Range Slider Widget
- Strict Path Repairs
- Mesh Slicing & Islands
- PCB Editor Palette
- PCB Canvas Events
- Calibration Coupons
- Config Models (G-code, Holds)
- DIW Layer Spec
- Custom Outline Tests
- Controls Panel Sections
- PCB Editor Selection
- Rectangle Spiral Paths
- Path Cutting Helpers
- STL Fallback Tests
- Strict Phase 43 Tests
- Oriented Serpentine Runs
- Kinematics Speed Planner
- Toolpath Shader
- Serpentine Roadmap
- Spec Mismatches & Track-Gap Coupon
- Project Files
- Controls Panel Builders (old)
- Kinematics Legacy Comparison
- Build Script & Core Isolation
- Fibre Rules & Golden Docs
- DIW Trajectory Build
- GL View Widget
- Viewer Legend
- Golden Cases
- Slicer Worker Thread
- Local Bend Radii
- Revolve Radius Profiles
- Line Segment Index
- Recipe Layer Builder
- Crossing Pairs & Keepouts
- Drawn Holes
- Auto (Best Fit) Concept
- Project Metadata

## God Nodes (most connected - your core abstractions)
1. `from_legacy_dict()` - 108 edges
2. `ProcessConfig` - 106 edges
3. `slice_part()` - 106 edges
4. `DiwConfig` - 83 edges
5. `BoardDesign` - 83 edges
6. `PcbEditor` - 68 edges
7. `base_2d_config()` - 60 edges
8. `build_stl_laminate()` - 50 edges
9. `ViewerGL` - 45 edges
10. `ControlsPanel` - 42 edges

## Surprising Connections (you probably didn't know these)
- `Structural PCB (DIW electronics on fibre)` --references--> `PcbEditor`  [EXTRACTED]
  docs/PCB_EDITOR_GUIDE.md → gui/pcb_editor.py
- `Option states (which settings apply)` --references--> `field_states()`  [EXTRACTED]
  docs/ARCHITECTURE.md → src/cfrp_core/capabilities.py
- `Extrusion constant e_const` --references--> `ProcessConfig`  [EXTRACTED]
  docs/SPEC_current.md → src/cfrp_core/config.py
- `UV dose speed cap (Phase 45)` --references--> `resolve_process_constraints()`  [EXTRACTED]
  docs/DEEP_DIVE.md → src/cfrp_core/constraints.py
- `Legacy flat settings dict` --references--> `from_legacy_dict()`  [EXTRACTED]
  docs/ARCHITECTURE.md → src/cfrp_core/legacy.py

## Import Cycles
- 4-file cycle: `src/cfrp_core/__init__.py -> src/cfrp_core/pipeline.py -> src/cfrp_core/layers/__init__.py -> src/cfrp_core/layers/flat.py -> src/cfrp_core/__init__.py`
- 4-file cycle: `src/cfrp_core/__init__.py -> src/cfrp_core/pipeline.py -> src/cfrp_core/layers/__init__.py -> src/cfrp_core/layers/revolve.py -> src/cfrp_core/__init__.py`
- 5-file cycle: `src/cfrp_core/__init__.py -> src/cfrp_core/pipeline.py -> src/cfrp_core/layers/__init__.py -> src/cfrp_core/layers/flat.py -> src/cfrp_core/layers/islands.py -> src/cfrp_core/__init__.py`

## Hyperedges (group relationships)
- **The three physical fibre rules** — docs_deep_dive_one_continuous_stroke, docs_deep_dive_min_bend_radius, docs_deep_dive_pump_stall_floor [EXTRACTED 1.00]
- **Safety net: goldens, isolation test, CI audits** — docs_architecture_golden_tests, docs_architecture_core_isolation, github_workflows_ci_audits [EXTRACTED 1.00]

## Communities (99 total, 27 thin omitted)

### Community 0 - "Structural PCB Board Slicing"
Cohesion: 0.05
Nodes (34): Structural PCB (DIW electronics on fibre), board_process(), BoardResult, _check_bed(), combine_gcode(), _embedded(), _resume_gcode(), slice_structural_board() (+26 more)

### Community 1 - "DIW Ink Config & Crossovers"
Cohesion: 0.08
Nodes (37): DiwConfig, crossovers(), example_board(), diw_stats(), has_insulation(), ink_height_mm(), slice_diw(), drc() (+29 more)

### Community 2 - "PCB Design Footprints & Sensors"
Cohesion: 0.08
Nodes (33): BoardDesign, interdigitated(), meander(), pad_shape(), spiral_coil(), _all_targets(), auto_net(), centre() (+25 more)

### Community 3 - "Issues Panel (GUI)"
Cohesion: 0.05
Nodes (22): IssuesPanel, layers_in(), app(), editor(), _enabled(), panel(), test_fill_pockets_greyed_out_unless_auto_with_layers(), test_fill_solid_greys_out_track_count() (+14 more)

### Community 4 - "G-code Writer & Arcs"
Cohesion: 0.06
Nodes (24): _arc_direction(), _centre_through(), _circumcircle(), compile_gcode(), _detect_arcs(), _fits(), _own_line(), _steps() (+16 more)

### Community 5 - "Toolpath Mesh (Viewer)"
Cohesion: 0.07
Nodes (23): concat(), drawable(), from_trajectory(), _gradient(), hue(), mode_colors(), nearest_point(), prepare() (+15 more)

### Community 6 - "Archimedean Spiral Infill"
Cohesion: 0.08
Nodes (24): archimedean_path(), resample(), _twisted_chain(), blade_ring_path(), _seam_point(), hole_keepouts(), notched_rings(), resample_closed_ring() (+16 more)

### Community 7 - "Reports & Coverage Map"
Cohesion: 0.07
Nodes (23): cavity_map(), cavity_note(), _corners(), coverage_summary(), layer_coverage(), _layer_tow(), _runs(), fix_hint() (+15 more)

### Community 8 - "Layer Plan, STL Skins & Recipe"
Cohesion: 0.06
Nodes (21): slice_part pipeline, poly(), stl_skins(), Recipe, recipe_wanted(), _across(), _bolt_holes_only(), _bore_note() (+13 more)

### Community 9 - "Wind Turbine Blade & Kit"
Cohesion: 0.08
Nodes (19): Wind turbine blade, hub and kit, blade_notes(), root_label(), root_size(), hub_layout(), hub_notes(), hub_template_svg(), HubLayout (+11 more)

### Community 10 - "Trajectory Contract & Property Tests"
Cohesion: 0.08
Nodes (17): TrajectoryPoint, test_dedupe_path_keeps_endpoints_order_and_spacing(), outline(), _plate(), _boxes_stl(), _extruded_stl(), _frame_stl(), _layers() (+9 more)

### Community 11 - "Blade Planform & Revolve Shells"
Cohesion: 0.07
Nodes (20): Z shells as one helical stroke, blade_height(), blade_planform(), blade_trailing_edge(), enforce_min_radius(), KinematicsParams, plan_layer(), adaptive_note() (+12 more)

### Community 12 - "Height Ranges & Layer Anchors"
Cohesion: 0.07
Nodes (18): HeightRange, _end_direction(), _mark_anchor(), _ramp_min_run(), build_flat_laminate(), generate(), repair(), part_pieces() (+10 more)

### Community 14 - "Ring Blending & Resampling"
Cohesion: 0.09
Nodes (20): blend_chain(), dedupe_path(), resample_polar_ring(), smooth_join(), _channel(), _edge_aligned(), edge_path(), _heading() (+12 more)

### Community 15 - "Controls Panel & Option States"
Cohesion: 0.08
Nodes (4): Option states (which settings apply), Legacy flat settings dict, ControlsPanel, legacy_key()

### Community 16 - "Capabilities (Which Settings Apply)"
Cohesion: 0.10
Nodes (23): _family(), field_states(), first_enabled(), infill_states(), _num(), _off(), OptionState, _recipe_layers() (+15 more)

### Community 17 - "Airfoil Cross-Sections"
Cohesion: 0.11
Nodes (26): _airfoil(), blade_cross_section(), blade_section(), _camber(), root_corner(), _root_points(), _blade(), _chord_deg() (+18 more)

### Community 18 - "Layer Loop Common (Anchors, Ramps)"
Cohesion: 0.09
Nodes (16): walk(), add_arc_lead_in_anchor(), add_lead_in_anchor(), append_layer(), _append_ramp(), _apply_tail_cut(), _cut_at(), _extend_head_for_run() (+8 more)

### Community 19 - "Pre-slice Constraints & Sweep Tests"
Cohesion: 0.09
Nodes (21): Pre-slice checks and automatic adjustments, resolve_process_constraints(), run_slice(), _messages(), _seam_cosines(), test_boundary_wall_hands_over_with_a_lane_change(), test_corner_step_polygons_pass_multilayer(), test_corner_step_rectangle_layers_continue_without_reversal() (+13 more)

### Community 20 - "ProcessConfig Validators"
Cohesion: 0.09
Nodes (5): ProcessConfig (frozen pydantic model), ProcessConfig, _require_finite(), zigzag_pitch(), test_viewer_builds_ranges_and_modes()

### Community 21 - "Slice Pipeline & Worker"
Cohesion: 0.11
Nodes (21): _prepare(), from_legacy_dict(), slice_part(), _blade(), _pauses(), test_adaptive_layers_grow_by_the_step_up_to_the_limit(), test_adaptive_layers_only_on_z_shells(), test_adaptive_layers_slice_with_the_resin_following_each_layer() (+13 more)

### Community 22 - "DIW Conductors & Presets"
Cohesion: 0.09
Nodes (17): conductors(), joined(), trace_shape(), apply_preset(), _anchor(), auto_route(), _islands(), ratsnest() (+9 more)

### Community 23 - "Trajectory Validation"
Cohesion: 0.13
Nodes (24): _strict_bend_message(), validate_trajectory(), _z_chunks(), base_2d_config(), test_validation_reports_missing_layers(), test_strict_audit_names_layer_and_kind(), _plate_with_hole(), _pt() (+16 more)

### Community 25 - "Crossing Checks & Trajectory Checker"
Cohesion: 0.09
Nodes (14): count_crossings(), score(), joins_cross(), check_trajectory(), _layers(), test_auto_keeps_fibre_off_holes(), test_auto_picks_a_rule_keeping_pattern_per_layer(), test_fill_centre_closes_the_hollow_middle_without_crossings() (+6 more)

### Community 26 - "Geometry Common & Min-Radius Audit"
Cohesion: 0.13
Nodes (10): audit_min_radius(), _circumradii(), _clipper_to_polys(), fillet(), largest_polygon(), ring_of(), _offset_polygon(), _poly_to_clipper() (+2 more)

### Community 27 - "Corner-Step & Laminate Layer"
Cohesion: 0.11
Nodes (16): corner_step_path(), is_rectangle(), _corridor_route(), _crossing_count(), _entry_route(), laminate_layer(), again(), cost() (+8 more)

### Community 28 - "Dashboard & G-code Tabs"
Cohesion: 0.09
Nodes (5): DashboardTab, GcodeTab, ResultsPanel, ViewerTab, MachineProfile

### Community 29 - "STL Mesh Slicer"
Cohesion: 0.09
Nodes (13): _stl_triangles(), _edge_point(), _join_open_chains(), load_stl(), mesh_bodies(), mesh_bounds(), open_edges(), section_segments() (+5 more)

### Community 30 - "Board Design Model"
Cohesion: 0.11
Nodes (16): bounds(), conductor_union(), footprint(), Hole, hole_marks(), load_design(), _M, Pad (+8 more)

### Community 31 - "Serpentine Connectors & Scoring"
Cohesion: 0.10
Nodes (14): _along(), centre_fill(), _connector_costs(), evaluate(), score(), _join_runs(), _level_ends(), _order_runs() (+6 more)

### Community 32 - "Strict Bends (Dubins Repairs)"
Cohesion: 0.11
Nodes (14): _already_near(), _clear_of_rest(), _cut_points(), _dedupe(), dubins_curves(), dubins_points(), dubins_words(), _hop_ok() (+6 more)

### Community 33 - "CI & Tooling Imports"
Cohesion: 0.11
Nodes (7): CI: lint, tests, validation sweeps, PCB audit, audit(), _dir(), failures(), cases(), _holes(), run()

### Community 34 - "Revolve Regression Tests"
Cohesion: 0.15
Nodes (14): base_revolve_config(), test_seam_stagger_default_is_aligned(), _run(), test_hollow_cylinder_wall_reaches_the_bore(), test_layers_alternate_outside_in_and_inside_out(), test_no_negative_radius_points(), test_parameter_sweep_never_raises_unexpected_errors(), test_ring_seams_are_one_continuous_forward_stroke() (+6 more)

### Community 35 - "DIW Layer Stack UI"
Cohesion: 0.18
Nodes (3): _combo(), LayerStackTable, _num()

### Community 38 - "GeometryConfig Validators"
Cohesion: 0.11
Nodes (3): GeometryConfig, _require(), traj()

### Community 39 - "Recipe Phase 44 Tests"
Cohesion: 0.17
Nodes (15): _centre(), _layers(), _near_run(), _plate(), _sweep(), test_a_hole_can_have_its_own_ring_count(), test_auto_weighs_the_recipe_with_edge_rings(), test_bolt_hole_is_wrapped_across_the_layer_change() (+7 more)

### Community 40 - "Constraints & Hold Points Config"
Cohesion: 0.12
Nodes (8): Hold points and cleaning pauses, build_config(), ResolvedConfig, base_polygon(), place_clean_pauses(), place_holds(), SliceResult, _with_part_warnings()

### Community 41 - "Profile Row (GUI)"
Cohesion: 0.16
Nodes (8): ProfileRow, delete_profile(), _file(), list_profiles(), load_profile(), profile_dir(), save_profile(), test_profiles_keep_only_their_settings()

### Community 42 - "Legacy Dict Parsers & ConfigError"
Cohesion: 0.11
Nodes (9): ConfigError, parse_height_ranges(), parse_hold_points(), parse_hole_list(), parse_layup(), parse_pa_table(), to_nested(), test_parse_hold_points() (+1 more)

### Community 43 - "Test Helpers & Transitions"
Cohesion: 0.16
Nodes (10): layer_xy_bounds(), max_transition_angle_deg(), _run(), test_concave_shape_does_not_trigger_false_seam_jump_error(), test_multitrack_layers_stack_without_lateral_drift(), test_ramp_respects_configured_angle_when_geometry_allows(), test_seam_trim_length_controls_ramp_steepness(), test_single_track_circle_ramps_instead_of_jumping_vertically() (+2 more)

### Community 44 - "STL Tests"
Cohesion: 0.14
Nodes (13): pads_stl(), _stl_cfg(), test_all_islands_printed_in_one_stroke(), test_corner_step_falls_back_when_track_count_does_not_fit(), test_fill_solid_on_a_flat_part_lays_every_ring_that_fits(), test_island_connector_does_not_cross_its_own_track(), test_largest_mode_unchanged_single_island(), test_printable_boundary_keeps_holes() (+5 more)

### Community 45 - "Island Strokes & Wall Seams"
Cohesion: 0.14
Nodes (9): ring_from(), wall_seam(), _boundary_point_toward(), _exit_route(), island_path(), multi_island_layer(), _nearest_island(), _ring_loop() (+1 more)

### Community 46 - "Calibration Coupons & Kinematics Config"
Cohesion: 0.12
Nodes (9): make_coupon(), KinematicsConfig, fit_trajectory_to_bed(), _seam_stack(), test_constant_pa_table_equals_fixed_advance(), test_coupon_is_one_labelled_continuous_stroke(), test_pump_floor_coupon_flow_follows_speed(), test_seam_stagger_spreads_revolve_seams() (+1 more)

### Community 47 - "DIW Config & Traces"
Cohesion: 0.13
Nodes (9): build_diw_config(), Trace, test_diw_config_errors_are_plain(), test_easy_board_and_corner_holes(), test_ink_never_leaves_the_board_and_always_sits_on_insulation(), test_narrow_trace_and_missing_dielectric_on_carbon_are_errors(), test_part_moves_and_rotates_as_one(), test_short_between_nets_is_an_error() (+1 more)

### Community 48 - "Auto (Best Fit) Candidates"
Cohesion: 0.15
Nodes (10): _better(), candidates_for(), Choice, choose(), _choose_repaired(), fresh_share(), measure(), _strict_tight() (+2 more)

### Community 49 - "DXF / Netlist IO"
Cohesion: 0.14
Nodes (9): apply_netlist(), export_dxf(), import_dxf(), _pairs(), parse_netlist(), read_dxf_shapes(), test_editor_auto_route_import_and_presets(), test_dxf_lines_and_inch_units() (+1 more)

### Community 50 - "Layer Plan Tests"
Cohesion: 0.15
Nodes (16): _plan(), test_bottom_and_top_skins_are_solid_with_the_skin_pattern(), test_even_spiral_run_between_zigzag_skins_needs_no_fermat_layer(), test_fermat_layers_keep_their_order(), test_first_layer_solid_is_one_bottom_skin(), test_flat_part_skins_are_filled_and_reported(), test_negative_skin_count_is_refused(), test_odd_spiral_run_between_zigzag_skins_ends_with_a_fermat_layer() (+8 more)

### Community 51 - "Golden Regenerate & Runner"
Cohesion: 0.19
Nodes (9): main(), write_case(), flatten(), run_case(), _expected(), result(), test_gcode_is_byte_identical(), test_trajectory_arrays_match() (+1 more)

### Community 52 - "Ring Insets & Gap Checks (Fermat)"
Cohesion: 0.18
Nodes (11): arc_along_ring(), check_gap_radius(), inset_components(), fermat_spiral_path(), build_chains(), _next_ring(), _resample_sequential(), _smooth_reversal() (+3 more)

### Community 53 - "Geometry Unit Tests"
Cohesion: 0.11
Nodes (5): test_archimedean_fills_the_whole_hollow_wall_to_the_bore(), test_archimedean_traces_outer_ring_fully_in_both_directions(), test_generate_archimedean_path_more_gap_yields_fewer_rings(), test_generate_archimedean_path_thin_annulus_survives_without_fillet(), test_revolve_cross_section_inner_never_bigger_than_outer()

### Community 54 - "Overhang & Height Range Tests"
Cohesion: 0.20
Nodes (12): _mushroom(), test_fibre_over_an_overhang_slows_down(), test_long_unsupported_runs_are_reported(), test_overhang_settings(), _layers(), _line_angle(), _near(), _stack_stl() (+4 more)

### Community 57 - "Strict Path Repairs"
Cohesion: 0.14
Nodes (3): lost_area(), StrictPath, StrictBends

### Community 58 - "Mesh Slicing & Islands"
Cohesion: 0.18
Nodes (10): islands(), slice_mesh(), slice_mesh_regions(), extrude(), test_inward_body_is_a_cavity(), test_island_inside_hole_survives_even_odd(), test_legacy_slice_mesh_returns_largest_island(), test_overlapping_bodies_are_unioned_not_cancelled() (+2 more)

### Community 59 - "PCB Editor Palette"
Cohesion: 0.15
Nodes (4): _next_ref(), _ohms(), _Palette, _step()

### Community 61 - "Calibration Coupons"
Cohesion: 0.22
Nodes (6): bend_radius_coupon(), _flow(), pressure_advance_coupon(), pump_floor_coupon(), _Stroke, _turn_radius()

### Community 62 - "Config Models (G-code, Holds)"
Cohesion: 0.16
Nodes (4): _Frozen, GcodeConfig, HoldPoint, MaterialConfig

### Community 63 - "DIW Layer Spec"
Cohesion: 0.15
Nodes (3): DiwLayerSpec, default_stack(), layer_stack()

### Community 64 - "Custom Outline Tests"
Cohesion: 0.20
Nodes (9): _board(), _offset(), test_custom_outline_needs_a_real_outline(), test_fermat_bends_round_holes_without_crossing(), test_holes_that_pinch_the_board_do_not_crash(), test_notched_rings_stay_off_holes_and_a_gap_apart(), test_spiral_rings_bend_round_bolt_holes(), test_track_cap_counts_rings_that_bend_round_holes() (+1 more)

### Community 66 - "PCB Editor Selection"
Cohesion: 0.26
Nodes (4): num(), setter(), apply(), _spin()

### Community 68 - "Path Cutting Helpers"
Cohesion: 0.18
Nodes (7): _heading(), _Path, strict_path(), tight_clusters(), load_machine_profile(), test_strict_path_leaves_a_spot_empty_when_no_curve_fits(), test_strict_path_replaces_tight_turns_inside_the_part()

### Community 69 - "STL Fallback Tests"
Cohesion: 0.23
Nodes (11): _slice(), _stl(), test_fermat_on_single_track_walls_falls_back_to_rings(), test_fill_solid_fills_a_solid_slice(), test_mesh_problems_are_marked_where_they_are(), test_mesh_with_a_missing_face_keeps_its_full_height(), test_model_in_inches_gets_a_scale_hint(), test_sliced_cylinder_spiral_never_crosses_itself() (+3 more)

### Community 70 - "Strict Phase 43 Tests"
Cohesion: 0.18
Nodes (7): test_auto_strict_rejects_tight_candidates(), test_strict_holed_plate_keeps_holes_clear_and_reports_empty_spots(), test_strict_is_off_by_default_in_the_core(), test_strict_off_keeps_the_curvature_warning(), test_strict_parts_have_no_tight_bend(), test_strict_random_outlines_keep_the_radius(), _tight_points()

### Community 72 - "Oriented Serpentine Runs"
Cohesion: 0.19
Nodes (9): _boustrophedon_runs(), _level_split(), mid_ok(), pair_ok(), oriented_serpentine(), chain(), _wide_safe(), _x_span() (+1 more)

### Community 73 - "Kinematics Speed Planner"
Cohesion: 0.23
Nodes (6): _advance_indices(), _arc_radii(), estimate_arc_radius(), _limit_accel(), _plan(), test_estimate_arc_radius_matches_circle()

### Community 76 - "Serpentine Roadmap"
Cohesion: 0.20
Nodes (3): _Roadmap, _routes(), _join()

### Community 77 - "Spec Mismatches & Track-Gap Coupon"
Cohesion: 0.18
Nodes (7): Spec/code mismatches, Pump-stall floor, Cornering speed planner, Extrusion constant e_const, track_gap_coupon(), calculate_trajectory(), test_result_is_a_fresh_copy_each_call()

### Community 78 - "Project Files"
Cohesion: 0.25
Nodes (4): load_project(), save_project(), test_project_reports_unknown_keys_and_refuses_other_files(), test_project_round_trip()

### Community 80 - "Kinematics Legacy Comparison"
Cohesion: 0.38
Nodes (6): _assert_same(), _legacy_arc_radius(), _legacy_calculate_trajectory(), _run_both(), test_matches_legacy_on_random_paths(), test_matches_legacy_on_tie_heavy_grid_paths()

### Community 82 - "Fibre Rules & Golden Docs"
Cohesion: 0.22
Nodes (9): Rules that must not be broken, Golden characterization tests, Trajectory list[dict] contract, Layer recipe: Edge Rings and Wrap Holes (Phase 44), Minimum bend radius r_min, One continuous stroke per part, Strict Bend Radius (Phase 43), UV dose speed cap (Phase 45) (+1 more)

### Community 83 - "DIW Trajectory Build"
Cohesion: 0.22
Nodes (6): build_trajectory(), conformal_z(), order_paths(), _pt(), test_order_paths_reverses_to_shorten_travel(), test_conformal_z_ramps_up_before_a_step()

### Community 86 - "Golden Cases"
Cohesion: 0.43
Nodes (4): _e_const(), _flat(), _revolve(), _specialty()

### Community 88 - "Local Bend Radii"
Cohesion: 0.33
Nodes (3): local_bend_radii(), test_coarse_arc_resampled_finely_is_not_tight(), test_sharp_corner_after_long_straight_is_tight()

## Knowledge Gaps
- **8 isolated node(s):** `cfrp-slicer`, `One continuous stroke per part`, `Cornering speed planner`, `Auto (Best Fit) infill`, `ProcessConfig (frozen pydantic model)` (+3 more)
  These have ≤1 connection - possible missing edges or undocumented components. (Counts symbols only; 823 node(s) total have ≤1 connection when file, concept and rationale nodes are included.)
- **27 thin communities (<3 nodes) omitted from report** — run `graphify query` to explore isolated nodes.

## Suggested Questions
_Questions this graph is uniquely positioned to answer:_

- **Why does `ProcessConfig` connect `ProcessConfig Validators` to `Structural PCB Board Slicing`, `DIW Ink Config & Crossovers`, `Issues Panel (GUI)`, `G-code Writer & Arcs`, `Reports & Coverage Map`, `Layer Plan, STL Skins & Recipe`, `Blade Planform & Revolve Shells`, `Height Ranges & Layer Anchors`, `Layer Loop Common (Anchors, Ramps)`, `Pre-slice Constraints & Sweep Tests`, `Slice Pipeline & Worker`, `Trajectory Validation`, `Geometry Common & Min-Radius Audit`, `GeometryConfig Validators`, `Constraints & Hold Points Config`, `Legacy Dict Parsers & ConfigError`, `Island Strokes & Wall Seams`, `Calibration Coupons & Kinematics Config`, `Strict Path Repairs`, `Calibration Coupons`, `Config Models (G-code, Holds)`, `Spec Mismatches & Track-Gap Coupon`, `Config Model Validators`, `Drawn Holes`?**
  _High betweenness centrality (0.094) - this node is a cross-community bridge._
- **Why does `slice_part()` connect `Slice Pipeline & Worker` to `Structural PCB Board Slicing`, `DIW Ink Config & Crossovers`, `Issues Panel (GUI)`, `G-code Writer & Arcs`, `Reports & Coverage Map`, `Layer Plan, STL Skins & Recipe`, `Wind Turbine Blade & Kit`, `Trajectory Contract & Property Tests`, `Blade Planform & Revolve Shells`, `Height Ranges & Layer Anchors`, `Capabilities (Which Settings Apply)`, `Airfoil Cross-Sections`, `Pre-slice Constraints & Sweep Tests`, `ProcessConfig Validators`, `Trajectory Validation`, `Crossing Checks & Trajectory Checker`, `Dashboard & G-code Tabs`, `CI & Tooling Imports`, `GeometryConfig Validators`, `Recipe Phase 44 Tests`, `Constraints & Hold Points Config`, `STL Tests`, `Calibration Coupons & Kinematics Config`, `Layer Plan Tests`, `Golden Regenerate & Runner`, `Overhang & Height Range Tests`, `Custom Outline Tests`, `STL Fallback Tests`, `Strict Phase 43 Tests`?**
  _High betweenness centrality (0.073) - this node is a cross-community bridge._
- **Why does `ViewerGL` connect `GL Viewer` to `Issues Panel (GUI)`, `Viewer Scene Build`, `ProcessConfig Validators`, `Viewer Legend`, `Slicer Worker Thread`, `App Entry & Main Window`, `Range Slider Widget`, `Dashboard & G-code Tabs`?**
  _High betweenness centrality (0.059) - this node is a cross-community bridge._
- **Are the 84 inferred relationships involving `from_legacy_dict()` (e.g. with `._generate_calibration()` and `._show_board()`) actually correct?**
  _`from_legacy_dict()` has 84 INFERRED edges - model-reasoned connections that need verification._
- **Are the 54 inferred relationships involving `ProcessConfig` (e.g. with `board_process()` and `slice_structural_board()`) actually correct?**
  _`ProcessConfig` has 54 INFERRED edges - model-reasoned connections that need verification._
- **Are the 77 inferred relationships involving `slice_part()` (e.g. with `.run()` and `ProcessConfig`) actually correct?**
  _`slice_part()` has 77 INFERRED edges - model-reasoned connections that need verification._
- **Are the 61 inferred relationships involving `DiwConfig` (e.g. with `slice_structural_board()` and `flow_coupon()`) actually correct?**
  _`DiwConfig` has 61 INFERRED edges - model-reasoned connections that need verification._