"""Qt front end, run offscreen: option greying, settings search, params."""
import os
import re

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
QtWidgets = pytest.importorskip("PySide6.QtWidgets")
QtCore = pytest.importorskip("PySide6.QtCore")


@pytest.fixture(scope="module")
def app():
    return QtWidgets.QApplication.instance() or QtWidgets.QApplication([])


@pytest.fixture
def panel(app):
    from gui.controls_panel import ControlsPanel
    return ControlsPanel(level="expert")            # every row listed: these tests are about the rules


def _enabled(panel, key):
    return panel.setting_enabled(key)


def test_flat_rectangle_greys_out_shell_and_mushroom_settings(panel):
    assert _enabled(panel, "width") and _enabled(panel, "height")
    for key in ("base_radius", "disc_radius", "stl_scale", "v_z", "seam_stagger"):
        assert not _enabled(panel, key), key
    # Other kinds of part: their rows are hidden, not just greyed.
    for key in ("base_radius", "disc_radius", "stl_scale", "v_z", "blade_chord", "hub_blades"):
        assert not panel.row_shown(key), key
    assert panel.row_shown("seam_stagger")          # a flat Archimedean part can stagger its seams
    # Archimedean has no fibre angle; one layer has no transitions.
    assert not _enabled(panel, "layup_seq")
    assert not _enabled(panel, "transition_angle")
    assert "Not used here" in panel.setting_tooltip("layup_seq")


def test_revolve_greys_out_zigzags_in_the_pattern_list(panel):
    panel.set_setting("shape", "Hollow Cylinder (Z)")
    enabled = panel.choices("infill_type")
    assert enabled["Archimedean (Concentric Spiral)"]
    assert not enabled["Oriented Serpentine"] and not enabled["Corner-Step Spiral"]
    assert not _enabled(panel, "layers") and _enabled(panel, "tracks_per_layer")
    assert _enabled(panel, "seam_stagger")


def test_unavailable_current_pattern_is_replaced(panel):
    panel.set_setting("infill_type", "Oriented Serpentine")
    panel.set_setting("shape", "Hollow Cylinder (Z)")
    assert panel.setting("infill_type") == "Archimedean (Concentric Spiral)"


def test_zigzag_greys_out_tracks_and_shows_a_caution(panel):
    panel.set_setting("infill_type", "Oriented Serpentine")
    assert not _enabled(panel, "tracks_per_layer")
    assert _enabled(panel, "layup_seq")
    # New projects have Strict Bend Radius on: the caution says how zigzags keep it.
    assert "Strict Bend Radius" in panel.pattern_caution()
    panel.set_setting("strict_bend_radius", False)
    assert "U-turns" in panel.pattern_caution()


def test_fill_solid_greys_out_track_count(panel):
    panel.set_setting("fill_solid", True)
    assert not _enabled(panel, "tracks_per_layer")
    assert panel.get_params()["fill_solid"] is True


def test_mushroom_keeps_only_its_own_speeds(panel):
    panel.set_setting("shape", "3D Overhang (Mushroom)")
    for key in ("v_z", "v_overhang", "dwell", "disc_radius", "stem_height", "v_max"):
        assert _enabled(panel, key) and panel.row_shown(key), key
    assert panel.setting_label("stem_height") == "Stem top (abs. Z)"
    assert not panel.row_shown("width") and not panel.row_shown("layup_seq")
    for key in ("accel", "infill_type", "tracks_per_layer", "layers"):
        assert not _enabled(panel, key), key
    assert panel.get_params()["infill_type"] == "N/A"


def test_section_headers_count_unused_settings(panel):
    # Only rows that are listed count: the Archimedean default greys out Layup Angles.
    assert "not used here" in panel.section_header("Fibre layout")
    assert "not used here" not in panel.section_header("Holds & pauses")


def test_sections_follow_the_profiles(panel):
    from cfrp_core.profiles import KINDS
    by_section = {title: set(keys) for title, keys in panel.sections().items()}
    assert by_section["Fibre & resin"] | by_section["Speed"] == set(KINDS["material"])
    assert by_section["Machine"] == set(KINDS["machine"])


def test_each_section_is_saved_by_one_preset(panel):
    """UX audit 2026-12-07 (task 8.2, U1): a section's settings are all saved by one
    preset, so "Modified from …" under a preset names whole sections of the panel."""
    from cfrp_app.presets import KEYS, PRESET_KINDS
    owner = {k: kind for kind in PRESET_KINDS for k in KEYS[kind]}
    for title, keys in panel.sections().items():
        kinds = {owner.get(k, "part") for k in keys}          # the outline and the STL file: the part's
        assert len(kinds) == 1, (title, kinds)
    assert list(panel.sections()) == ["Part", "Fibre layout", "Top & bottom", "Layers & seams", "3D moves",
                                      "Holds & pauses", "Fibre & resin", "Speed", "Machine"]


def test_machine_settings_are_in_their_own_window(panel):
    """Task 8.2 (U2): the machine's settings are not in the part's list; the Machine
    preset's menu opens them, at any level, and they still reach the slice."""
    assert "Machine" not in panel.listed_sections()
    panel.set_level("simple")
    menu = panel.presets["machine"].menu_btn.menu()
    assert menu.actions()[0].text() == "Machine settings…"
    menu.actions()[0].trigger()
    assert panel.machine_window.isVisible() and panel.level() == "simple"
    assert all(panel.row_shown(k) for k in panel.sections()["Machine"])
    panel.set_setting("bed_x", 300.0)
    assert panel.get_machine().bed_x_mm == 300.0
    panel.machine_window.close()


def test_old_setting_names_are_still_found(panel):
    """Task 8.3 (U5): new labels; the old ones stay search words and still
    mark their row when a core message names them."""
    assert panel.setting_label("pump_stall_floor") == "Lowest feeding speed"
    panel.search_settings("pump-stall")
    assert panel.row_shown("pump_stall_floor")
    panel.search_settings("e-multiplier")
    assert panel.row_shown("e_mult")
    panel.search_settings("")
    assert panel.mark_problems("Z-Offset / SOD must be at least 0 mm") == ["z_offset"]
    panel.clear_problems()


def test_no_level_letters_beside_the_fields(panel):
    """Task 8.3: the A / E letters are gone; the tooltip says the level."""
    assert not hasattr(panel, "setting_level_badge")
    assert "Expert setting" in panel.setting_tooltip("p_advance")
    assert "Advanced setting" in panel.setting_tooltip("v_min")
    assert "setting:" not in panel.setting_tooltip("track_gap")


def test_pattern_lists_show_short_names(panel):
    """Task 8.3: the pattern lists show "Spiral", "Back and forth" …; the
    setting keeps its value."""
    panel.set_setting("infill_type", "Oriented Serpentine")
    assert panel.shown_choice("infill_type") == "Back and forth"
    assert panel.setting("infill_type") == "Oriented Serpentine"
    assert panel.shown_choice("first_layer_infill") == "Same as other layers"


def test_long_preset_names_end_with_an_ellipsis(panel):
    combo = panel.presets["part"].combo
    combo.resize(90, combo.height())
    assert combo.shown_text().endswith("…")
    assert panel.presets["part"].current().name in combo.toolTip()


def test_the_panel_shows_plain_units_and_keeps_the_stored_values(panel):
    """Task 8.4: the fields show tex, g/cm³, % and mm/s; parameter files and
    presets keep g/mm, g/mm³, PWM 0-255 and mm/min, value for value."""
    stored = {"weight": 0.0008, "density": 0.0012, "uv": 128, "purge_f": 61.0, "travel_f": 1234.0}
    panel.load_params(stored)
    assert (panel.setting("weight"), panel.setting("density"), panel.setting("purge_f")) == (800.0, 1.2, 1.02)
    assert panel.setting("uv") == pytest.approx(50.2)
    params = panel.get_params()
    assert {k: params[k] for k in stored} == pytest.approx(stored)
    assert isinstance(params["uv"], int)
    assert {k: panel.preset_values()[k] for k in stored} == pytest.approx(stored)
    panel.set_setting("travel_f", 12.5)                       # typed in mm/s
    assert panel.get_params()["travel_f"] == 750.0


def test_a_search_points_to_the_machine_window(panel):
    panel.search_settings("bed width")
    assert panel.machine_note().startswith("Found in Machine settings")
    panel.search_settings("track gap")
    assert panel.machine_note() == ""


def test_search_filters_rows(panel):
    panel.search_settings("radius")
    form_rows = {key: panel.row_visible(key) for key in panel.setting_keys()}
    assert form_rows["min_radius"]
    assert not form_rows["base_radius"]            # matches, but belongs to Z shells
    assert not form_rows["v_max"]
    panel.search_settings("")
    assert all(panel.row_visible(key) == panel.row_shown(key) for key in panel.setting_keys())
    assert all(panel.row_shown(k) for k in ("width", "infill_type", "min_radius", "purge_f"))


def test_sub_settings_hide_until_their_switch_is_on(panel):
    assert not panel.row_shown("clean_pause_s")
    panel.set_merged("pause_distance", 5.0)
    assert panel.row_shown("clean_pause_s")


def test_four_pairs_are_one_row_each(panel):
    """Task 8.5: Fill (solid / tracks), Bend radius (strict / zigzag turns
    only / allow tighter) and the two pauses (off / every …) are one row each;
    an edit sets only what it says."""
    merged = ("fill_solid", "tracks_per_layer", "strict_bend_radius", "zigzag_respect_radius",
              "clean_by_distance", "clean_every_m", "clean_by_time", "clean_every_min")
    assert not any(panel.row_shown(k) for k in merged)
    assert all(panel.merged_row_shown(n) for n in ("fill", "bend", "pause_distance", "pause_time"))
    panel.set_merged("fill", 0)
    assert panel.setting("fill_solid") and panel.merged_text("fill") == "solid"
    panel.set_merged("fill", 5)
    assert not panel.setting("fill_solid") and panel.setting("tracks_per_layer") == 5
    assert panel.merged_text("fill") == "5 tracks"
    panel.set_merged("bend", "Zigzag turns only")
    assert (panel.setting("strict_bend_radius"), panel.setting("zigzag_respect_radius")) == (False, True)
    panel.set_merged("pause_distance", 2.5)
    assert panel.setting("clean_by_distance") and panel.setting("clean_every_m") == 2.5
    panel.set_merged("pause_distance", 0)
    assert not panel.setting("clean_by_distance") and panel.setting("clean_every_m") == 2.5
    assert panel.merged_text("pause_distance") == "off"
    panel.search_settings("fill solid")                      # an old name finds its row
    assert panel.merged_row_shown("fill") and not panel.merged_row_shown("bend")
    panel.search_settings("")


def test_merged_rows_keep_every_old_combination(panel):
    from itertools import product
    for solid, tracks, strict, zz, on, metres in product((False, True), (3, 7), (False, True), (False, True),
                                                         (False, True), (0.5, 5.0)):
        stored = {"fill_solid": solid, "tracks_per_layer": tracks, "strict_bend_radius": strict,
                  "zigzag_respect_radius": zz, "clean_by_distance": on, "clean_every_m": metres}
        panel.load_params(stored)
        assert {k: panel.get_params()[k] for k in stored} == stored


def test_layer_height_growth_is_one_row(panel):
    panel.set_setting("shape", "Hollow Cylinder (Z)")
    assert panel.merged_row_shown("growth") and not panel.row_shown("adaptive_layers")
    assert panel.merged_text("fill") == "7 tracks" and panel.merged_minimum("fill") == 1   # no "solid" on a shell
    panel.set_merged("growth", (True, 2.0))
    assert panel.setting("adaptive_layers") and panel.setting("layer_height_step") == 2.0
    assert panel.row_shown("layer_height_limit")


def test_a_merged_row_resets_focuses_and_shows_problems_as_one(panel):
    panel.set_merged("fill", 0)
    panel.set_merged("pause_time", 12.0)
    panel.reset_merged("fill")
    assert (panel.setting("fill_solid"), panel.setting("tracks_per_layer")) == (False, 7)
    assert panel.setting("clean_by_time")                     # the other rows keep their edits
    assert panel.focus_setting("strict_bend_radius")          # the palette finds the merged row
    assert panel.mark_problems("Tracks per layer must be greater than 0") == ["tracks_per_layer"]
    assert panel.setting_marked("tracks_per_layer") and panel.setting_marked("fill_solid")
    panel.clear_problems()
    assert not panel.setting_marked("tracks_per_layer")


def test_first_layer_solid_loads_as_one_bottom_skin(panel):
    assert panel.get_params()["solid_bottom_layers"] == 1 and "first_layer_solid" not in panel.get_params()
    assert panel.load_params({"first_layer_solid": True, "solid_bottom_layers": 0}) == []
    assert panel.get_params()["solid_bottom_layers"] == 1
    panel.load_params({"first_layer_solid": False, "solid_bottom_layers": 0})
    assert panel.get_params()["solid_bottom_layers"] == 0


def test_reset_restores_every_default(panel):
    panel.set_setting("shape", "Wind Turbine Hub")
    panel.set_setting("hub_blades", 5)
    panel.set_setting("clean_by_distance", True)
    panel.reset()
    p = panel.get_params()
    assert p["shape"] == "Square/Rectangle" and p["hub_blades"] == 3 and p["clean_by_distance"] is False
    assert p == {k: v for k, v in panel.defaults().items() if k in p}


def test_params_round_trip(panel):
    p = panel.get_params()
    p.update(shape="Triangle", width=80.0, layers=3, fill_solid=True, layup_seq="0, 90")
    panel.load_params(p)
    q = panel.get_params()
    for key in ("shape", "width", "layers", "fill_solid", "layup_seq"):
        assert q[key] == p[key], key


# --- results panel / viewer (Phase 30-31) ---------------------------------------

def test_issue_messages_name_their_layers():
    from gui.results_panel import layers_in
    assert layers_in("Layer 21 path crosses itself (7 internal intersections).") == [21]
    assert layers_in("Curvature: 5 point(s) ... on layer(s) [2, 4, 6]; these") == [2, 4, 6]
    assert layers_in("All good") == []


def test_issues_that_name_a_layer_have_show_on_part(app):
    from gui.results_panel import IssuesPanel
    panel = IssuesPanel()
    got = []
    panel.layer_requested.connect(got.append)
    panel.set_result({"status": "Warning", "messages": ["Layer 7 path crosses itself.", "Speed limited."]},
                     ("a note",))
    assert [(i.kind, i.layer) for i in panel.issues()] == [("warning", 7), ("warning", None), ("info", None)]
    assert panel.show_on_part_rows() == [0]                # a button only where there is a layer to show
    panel.show_issue(0)
    assert got == [7]
    with pytest.raises(ValueError):
        panel.show_issue(1)


def test_viewer_builds_ranges_and_modes(app):
    from cfrp_core import ProcessConfig, slice_part
    from cfrp_core.config import GeometryConfig
    from cfrp_core.machine import DEFAULT_MACHINE
    from gui.toolpath_mesh import MODES
    from gui.viewer_gl import ViewerGL
    r = slice_part(ProcessConfig(layers=3, geometry=GeometryConfig(width_mm=50, height_mm=25)))
    v = ViewerGL(DEFAULT_MACHINE)
    v.update_scene(r.trajectory, r.target_shapes, r.max_z, 1.2, 0.2, 3.0)
    assert v.range.values() == (1, 3)
    v.show_layers(2)
    a, b, top = v._point_range()
    assert 0 < a < b and top == a
    for mode in MODES:
        v.mode_cb.setCurrentText(mode)
    v._draw_to(a + 5)
    assert v.info.text().startswith("L2")
    v.clear()


def test_worker_prepares_the_view_off_the_ui_thread(app):
    from cfrp_core.machine import DEFAULT_MACHINE
    from gui.main_window import _DEFAULTS
    from gui.slice_task import run
    from gui.toolpath_mesh import Prepared
    from gui.viewer_gl import MAX_DRAW_POINTS, ViewerGL
    v = ViewerGL(DEFAULT_MACHINE)
    steps = []
    res = run({"params": dict(_DEFAULTS), "layup": [0.0], "machine": DEFAULT_MACHINE,
               "view": (MAX_DRAW_POINTS, v.wants_core())}, steps.append)     # here, as the worker runs it
    assert steps[:2] == ["Reading the settings", "Slicing"]
    pre = res.prepared_view
    assert isinstance(pre, Prepared) and pre.tube is not None and len(pre.data) <= len(res.trajectory)
    v.update_scene(res.trajectory, res.target_shapes, res.max_z, prepared=pre)
    assert v._data is pre.data
    if v._view is not None:
        assert v._mesh is pre.tube                # built by the worker, not again here
        v.mode_cb.setCurrentText("Speed")         # another display mode builds its own
        assert v._mesh is not pre.tube or not pre.core_mode


# --- structural PCB editor (Phase 33) --------------------------------------------

@pytest.fixture
def editor(app):
    from gui.board import PcbEditor
    return PcbEditor()


def test_editor_starts_with_a_clean_example(editor):
    assert editor.last_drc["status"] == "Pass"
    assert editor.design.traces and editor.design.holes


def test_draw_trace_undo_redo(editor):
    from PySide6.QtCore import Qt
    n = len(editor.design.traces)
    editor.set_tool("trace")
    editor.net_edit.setText("SIG")
    for x, y in ((25, 33), (35, 33), (35, 36)):
        editor._press(x, y, Qt.LeftButton)
    editor._finish()
    assert len(editor.design.traces) == n + 1
    assert editor.design.traces[-1].net == "SIG" and len(editor.design.traces[-1].points) == 3
    editor.undo()
    assert len(editor.design.traces) == n
    editor.redo()
    assert len(editor.design.traces) == n + 1


def test_outline_hole_pad_footprint_and_delete(editor):
    from PySide6.QtCore import Qt
    editor.new_design()
    editor.set_tool("rect")
    editor._press(0, 0, Qt.LeftButton)
    editor._release(80, 50)
    assert editor.design.outline[0] == (0.0, 0.0) and len(editor.design.outline) == 4
    editor.set_tool("hole")
    editor._press(6, 6, Qt.LeftButton)
    editor.set_tool("pad")
    editor._press(40, 25, Qt.LeftButton)
    editor.set_tool("footprint")
    editor.fp_combo.setCurrentText("SOT-23")
    editor._press(60, 25, Qt.LeftButton)
    assert len(editor.design.holes) == 1 and len(editor.design.pads) == 4
    editor.set_tool("select")
    editor._press(40, 25, Qt.LeftButton)
    assert editor._sel == ("pad", 0)
    editor._release(45, 30)                       # drag moves it
    assert (editor.design.pads[0].x, editor.design.pads[0].y) == (45.0, 30.0)
    editor.delete_selected()
    assert len(editor.design.pads) == 3


def test_editor_marks_holes_for_the_fibre(editor):
    from PySide6.QtCore import Qt
    from PySide6.QtWidgets import QComboBox, QSpinBox
    editor.set_tool("select")
    h = editor.design.holes[0]
    editor._press(h.x, h.y, Qt.LeftButton)
    editor._release(h.x, h.y)
    assert editor._sel == ("hole", 0)
    fields = [editor.prop_form.itemAt(k).widget() for k in range(editor.prop_form.count())]
    role = next(w for w in fields if isinstance(w, QComboBox))
    rings = next(w for w in fields if isinstance(w, QSpinBox))
    role.setCurrentIndex(1)                       # bolt hole
    assert editor.design.holes[0].fibre == "bolt"
    rings.setValue(3)
    assert editor.design.holes[0].rings == 3


def test_editor_drc_flags_a_short(editor):
    from PySide6.QtCore import Qt
    editor.set_tool("trace")
    editor.net_edit.setText("OTHER")
    editor._press(36, 24, Qt.LeftButton)
    editor._press(36, 34, Qt.LeftButton)          # crosses the LED trace at y=28
    editor._finish()
    assert editor.last_drc["status"] == "Fail"
    assert any(m.startswith("Short") for m in editor.last_drc["messages"])


def test_editor_save_load_and_slice_request(editor, tmp_path):
    path = tmp_path / "b.spcb.json"
    editor.save_design_as(str(path))
    design = editor.design
    editor.new_design()
    editor.open_design(str(path))
    assert editor.design == design
    got = []
    editor.slice_requested.connect(lambda d, c, m: got.append((d, c, m)))
    editor.request_slice()
    assert got and got[0][0] == design and got[0][1].line_width_mm == editor.d_lw.value()
    assert got[0][2] == "structural"


def test_editor_greys_out_diw_settings_that_do_not_apply(editor):
    assert not editor.d_epm.isEnabled() and editor.d_on.isEnabled()        # pneumatic
    editor.d_mode.setCurrentText("volumetric")
    assert editor.d_epm.isEnabled() and not editor.d_on.isEnabled()
    assert "Not used here" in editor.d_on.toolTip()
    assert not editor.d_surface.isEnabled()
    editor.mode_cb.setCurrentIndex(2)                                      # electronics only
    assert editor.d_surface.isEnabled() and editor.print_mode() == "electronics"
    cfg = editor.diw_config()
    assert cfg.dispense == "volumetric" and cfg.tool_select == "T1"


def test_ink_heads_stay_with_the_ink_settings(editor):
    """Remake plan task 5.3d: a project's ink heads survive edits elsewhere in Ink settings; the
    one-head fields they replace are greyed with the reason (task 7.2 edits the heads)."""
    from cfrp_core.diw import DiwConfig, InkHead
    heads = (InkHead(name="Insulation", inks=("dielectric", "encapsulation")),
             InkHead(name="Silver", inks=("conductor",), tool_select="T2", tool_offset=(20.0, 0.0, 0.0)))
    editor.load_diw_config(DiwConfig(heads=heads))
    editor.d_vc.setValue(editor.d_vc.value() + 1.0)                       # an edit elsewhere in Ink settings
    assert editor.diw_config().heads == heads
    assert not editor.d_tool.isEnabled() and not editor.d_ox.isEnabled() and not editor.d_on.isEnabled()
    assert "2 ink heads" in editor.d_tool.toolTip()
    editor.load_diw_config(DiwConfig())
    assert editor.diw_config().heads == () and editor.d_tool.isEnabled()


def test_ink_settings_have_levels_a_search_and_a_machine_window(editor):
    """Task 8.6: Ink settings from `cfrp_app.ink_schema`: Simple lists about seven, a search finds
    any setting, the machine's commands and the ink heads are in their own window, each
    setting has a reset, and every value goes to the config and comes back."""
    from cfrp_core.diw import DiwConfig
    form = editor.ink_form
    assert form.level() == "simple" and form.shown_keys() == [
        "diel_preset", "conductor_layers", "dielectric", "encapsulate", "line_width", "clearance"]
    assert form.machine_window.isAncestorOf(editor.d_tool) and form.machine_window.isAncestorOf(editor.heads_editor)
    form.search("valve on")
    assert form.machine_note().startswith("Found in Ink machine settings: Valve on")
    form.search("solvent")                                   # a word of the help: Dry between layers
    assert form.shown_keys() == ["layer_wait"]
    form.search("")
    form.set_level("expert")
    assert "spread_factor" in form.shown_keys() and "surface_z" not in form.shown_keys()
    editor.d_lw.setValue(1.0)
    assert form.reset_shown("line_width") and editor.diw_config().line_width_mm == 1.0
    form.reset_setting("line_width")
    assert editor.diw_config().line_width_mm == DiwConfig().line_width_mm and not form.reset_shown("line_width")
    cfg = DiwConfig(nozzle_mm=0.3, dispense="volumetric", tool_offset=(1.5, -2.0, 0.25), insulation_coverage="board",
                    resistivity_ohm_mm=0.1, uv_cure_between_layers=True, embed_after_layer=3, layer_wait_s=4.0)
    editor.load_diw_config(cfg)
    assert editor.diw_config() == cfg


def test_ink_heads_are_edited_in_ink_settings(editor):
    """Remake plan task 7.2: add, edit and remove heads; each ink is printed by one head, always."""
    from cfrp_core.diw import DiwConfig, InkHead
    heads = (InkHead(name="Insulation", inks=("dielectric", "encapsulation"), tool_select="T1"),
             InkHead(name="Silver", inks=("conductor",), tool_select="T2", tool_offset=(20.0, 0.0, -0.5), pause=False))
    editor.load_diw_config(DiwConfig(heads=heads))
    he = editor.heads_editor
    assert he.multi.isChecked() and he.head_names() == ["Insulation", "Silver"]
    assert editor.diw_config().heads == heads                                 # round trip, untouched
    he.select_head(1)
    assert he.f_tool.text() == "T2" and not he.f_pause.isChecked()
    he.f_ox.setValue(25.0)
    assert editor.diw_config().heads[1].tool_offset == (25.0, 0.0, -0.5)
    he.f_name.setText("Silver paste")
    he.f_name.editingFinished.emit()
    assert he.head_names() == ["Insulation", "Silver paste"]
    he.set_printer("encapsulation", 1)                                        # the cover from the silver head
    cfg = editor.diw_config()
    assert cfg.head_for("encapsulation").name == "Silver paste" and cfg.heads[0].inks == ("dielectric",)
    he.add_head()
    assert he.head_names()[-1] == "Head 3" and editor.diw_config().heads[2].inks == ()
    he.remove_head(1)                                                         # its inks go to the first head
    cfg = editor.diw_config()
    assert [h.name for h in cfg.heads] == ["Insulation", "Head 3"]
    assert cfg.head_for("conductor").name == "Insulation" and cfg.head_for("encapsulation").name == "Insulation"
    he.multi.setChecked(False)                                                # back to one head: the flat fields
    assert editor.diw_config().heads == () and editor.d_tool.isEnabled() and he.body.isHidden()
    editor.d_tool.setText("T4")
    he.multi.setChecked(True)                                                 # Head 1 starts from them
    one = editor.diw_config().heads
    assert len(one) == 1 and one[0].inks == ("dielectric", "conductor", "encapsulation") and one[0].tool_select == "T4"
    assert not editor.d_tool.isEnabled() and "Ink heads" in editor.d_tool.toolTip()


def test_every_setting_has_plain_help(panel):
    from gui.settings_help import DIW_HELP, HELP
    for key in panel.setting_keys():
        assert len(HELP.get(key, "")) > 20, key
    assert all(len(v) > 20 for v in DIW_HELP.values())
    # the workspace is called Board (UX audit 2026-12-07, task 8.1)
    assert not [k for k, v in {**HELP, **DIW_HELP}.items() if "PCB editor" in v]


def test_easy_mode_drop_rotate_move_and_wire(editor):
    from PySide6.QtCore import Qt
    assert not editor.advanced and editor.side_tab_names() == ["Checks", "Layers"]
    editor.new_design()
    editor.e_w.setValue(70)
    editor.e_h.setValue(45)
    editor.make_board()
    assert max(x for x, _ in editor.design.outline) == pytest.approx(70)
    editor._drop("resistor", 20, 20)                  # drag-and-drop from the parts list
    assert editor._sel == ("part", "R1")
    editor._key(Qt.Key_R)                              # R rotates 90°
    assert all(p.angle_deg == 90 for p in editor.design.pads)
    editor._press(20, 21, Qt.LeftButton)               # grab the part ...
    editor._move(30, 26, True)                         # ... live preview while dragging
    assert editor._preview is not None
    editor._release(30, 26)
    assert editor._preview is None
    from cfrp_core.diw import edit as ed
    assert ed.centre(editor.design, ("part", "R1")) == pytest.approx((30.0, 25.0))
    editor._drop("led", 50, 25)
    editor.set_tool("trace")
    editor._press(30, 26.5, Qt.LeftButton)
    editor._press(48.5, 25, Qt.LeftButton)
    editor._finish()
    assert editor.design.traces[-1].net == "N1" and editor.design.traces[-1].width_mm == 1.0
    editor.set_advanced(True)
    assert "Ink settings" in editor.side_tab_names()
    assert sum(b.isChecked() for b in editor._tool_btns.buttons()) == 1


def test_editor_multi_select_copy_paste_and_vertices(editor, tmp_path):
    from PySide6.QtCore import Qt

    editor.set_tool("select")
    editor._press(24, 24, Qt.LeftButton)            # empty board: start a selection rectangle
    editor._move(48, 31, True)
    editor._release(48, 31)
    assert ("part", "R1") in editor._sels and ("part", "D1") in editor._sels
    n = len(editor.design.pads)
    editor._key(Qt.Key_C, Qt.ControlModifier)
    editor._key(Qt.Key_V, Qt.ControlModifier)
    assert len(editor.design.pads) == n + 4 and ("part", "R2") in editor._sels
    editor.delete_selected()
    assert len(editor.design.pads) == n
    # drag a wire bend
    editor._sels = [("trace", 0)]
    editor.redraw()
    editor._press(12, 28, Qt.LeftButton)            # the bend handle at (12, 28)
    editor._move(14, 30, True)
    editor._release(14, 30)
    assert editor.design.traces[0].points[1] == (14, 30)
    editor._double(20, 29.2)                         # double-click on the segment adds a bend
    assert len(editor.design.traces[0].points) == 4
    editor._press(20, 29, Qt.RightButton)            # right-click on it removes it again
    assert len(editor.design.traces[0].points) == 3
    # board corner
    editor._press(60, 20, Qt.LeftButton)            # on the board edge
    assert editor._sels == [("outline", None)]
    editor._release(60, 20)
    editor._press(60, 40, Qt.LeftButton)
    editor._move(64, 44, True)
    editor._release(64, 44)
    assert (64.0, 44.0) in editor.design.outline


def test_editor_auto_route_import_and_presets(editor, tmp_path):
    from cfrp_core.diw.io import export_dxf
    from cfrp_core.diw.router import ratsnest
    editor.commit(editor.design.model_copy(update=dict(traces=())))
    assert ratsnest(editor.design)
    rep = editor.auto_route()
    assert rep["failed"] == [] and not ratsnest(editor.design)
    export_dxf(editor.design, tmp_path / "b.dxf")
    editor.new_design()
    editor.import_dxf_dialog(str(tmp_path / "b.dxf"))
    assert len(editor.design.holes) == 4
    (tmp_path / "n.csv").write_text("ref,pin,net\nJ1,1,GND\n")
    editor.load_example()
    editor.import_netlist_dialog(str(tmp_path / "n.csv"))
    assert "1 pad(s)" in editor.hint.text()
    editor.set_advanced(True)
    editor.ink_picker.select("Liquid metal (EGaIn)")
    cfg = editor.diw_config()
    assert cfg.encapsulate and cfg.resistivity_ohm_mm == pytest.approx(2.94e-4)
    editor.mode_cb.setCurrentIndex(3)
    editor.set_advanced(False)
    assert editor.print_mode() == "embedded"


def test_editor_crossover_wire_level_current_and_pin1(editor):
    from PySide6.QtCore import Qt
    editor.set_advanced(True)
    editor.set_tool("trace")
    editor.net_edit.setText("OTHER")
    editor.level2_chk.setChecked(True)
    editor._press(36, 24, Qt.LeftButton)
    editor._press(36, 34, Qt.LeftButton)          # crosses the LED wire, now on level 2
    editor._finish()
    assert editor.design.traces[-1].level == 2
    assert not any(m.startswith("Short") for m in editor.last_drc["messages"])
    assert any("crossover" in n for n in editor.last_drc["notes"])
    assert editor.d_bridge_n.isEnabled()
    # the wire's properties: level and a current to check
    editor._sel = ("trace", len(editor.design.traces) - 1)
    editor._show_props()
    labels = [editor.prop_form.itemAt(i, editor.prop_form.ItemRole.LabelRole) for i in range(editor.prop_form.rowCount())]
    names = {w.widget().text() for w in labels if w is not None and w.widget() is not None}
    assert {"Level", "Current", "Carries up to"} <= names
    cfg = editor.diw_config()
    assert cfg.bridge_layers == editor.d_bridge_n.value() and cfg.spread_factor == editor.d_spread.value()
    editor.level2_chk.setChecked(False)


def test_failed_slice_marks_the_setting_it_names(panel):
    keys = panel.mark_problems("Layer Height must be greater than 0 mm (got 0).")
    assert keys == ["layer_height"]                       # not "height": the longer label wins
    assert panel.setting_marked("layer_height") and "Problem:" in panel.setting_tooltip("layer_height")
    assert panel.section_open("layer_height")
    assert panel.mark_problems("Track Gap must be greater than 0 mm.\nMin Bend Radius cannot be negative.") == \
        ["min_radius", "track_gap"]
    assert not panel.setting_marked("layer_height")      # the earlier marks are cleared
    assert panel.mark_problems("geometry.width_mm: Input should be a valid number") == ["width"]
    panel.clear_problems()
    assert not panel.setting_marked("width")
    assert panel.mark_problems("Something else went wrong.") == []


# --- Phase 40: settings undo, ignored keys, projects, profiles ------------------------

@pytest.fixture
def win(app, tmp_path, monkeypatch):
    from PySide6.QtCore import QSettings

    import gui.main_window as mw
    monkeypatch.setattr(mw, "QSettings", lambda *a: QSettings(str(tmp_path / "settings.ini"), QSettings.IniFormat))
    monkeypatch.setenv("CFRP_PROFILE_DIR", str(tmp_path / "profiles"))
    monkeypatch.setenv("CFRP_PARTS_DIR", str(tmp_path / "parts"))    # never the user's own parts
    w = mw.MainWindow()
    w._quiet = True
    w._act_auto.setChecked(False)
    yield w
    w._timer.stop()
    w._runner.close()                # ends the slicing worker process
    w.close()
    w.deleteLater()                  # live windows make every style-sheet change slower
    QtWidgets.QApplication.sendPostedEvents(None, QtCore.QEvent.DeferredDelete)


def test_settings_undo_and_redo(panel):
    gap0 = panel.setting("track_gap")
    panel.set_setting("track_gap", gap0 + 0.3)
    panel.set_setting("layers", 4)
    assert panel.undo_settings()                       # the pending change is recorded first
    assert panel.setting("track_gap") == pytest.approx(gap0) and panel.setting("layers") == 1
    assert panel.redo_settings()
    assert panel.setting("track_gap") == pytest.approx(gap0 + 0.3) and panel.setting("layers") == 4
    assert not panel.redo_settings()
    assert panel.undo_settings() and not panel.undo_settings()


def test_loading_reports_settings_this_version_does_not_use(panel):
    ignored = panel.load_params({"track_gap": 1.4, "layers": 2, "warp_drive": True, "old_knob": 3})
    assert ignored == ["old_knob", "warp_drive"]
    assert panel.setting("track_gap") == pytest.approx(1.4)
    assert panel.load_params(panel.get_params()) == []                   # what we write, we read


def test_project_saves_and_opens_everything(win, tmp_path):
    from cfrp_core.diw import DiwConfig, Trace
    win.set_setting("track_gap", 1.5)
    win.set_setting("bed_x", 300.0)
    d = win._editor.design
    win._editor.commit(d.model_copy(update=dict(traces=d.traces + (
        Trace(points=((36, 22), (36, 34)), width_mm=1.0, net="X", level=2),))))
    win._editor.load_diw_config(DiwConfig(layer_wait_s=9.0, spread_factor=1.2))
    win._editor.set_print_mode("embedded")
    path = win.save_project(str(tmp_path / "job"))
    assert path.endswith(".cfrpproj")
    design = win._editor.design
    win._reset_params()
    win._editor.new_design()
    win._editor.load_diw_config(DiwConfig())
    win._editor.set_print_mode("structural")
    win._open_project(path)
    assert win.setting("track_gap") == pytest.approx(1.5)
    assert win.setting("bed_x") == pytest.approx(300.0)
    assert win._editor.design == design
    assert win._editor.diw_config() == DiwConfig(layer_wait_s=9.0, spread_factor=1.2)
    assert win._editor.print_mode() == "embedded"
    assert win._recent_paths()[0] == path


def test_presets_from_the_panel(win, tmp_path):
    c = win._controls
    machine = c.presets["machine"]
    c.set_setting("bed_x", 250.0)
    assert machine.is_modified() and "Bed width (X)" in machine.status_text()
    machine.save_named("Big bed")
    assert not machine.is_modified() and machine.current().name == "Big bed"
    assert machine.current().parent == "Default bed 180 x 220"
    c.set_setting("bed_x", 180.0)
    c.set_setting("track_gap", 1.3)
    machine.select("Big bed")
    assert c.setting("bed_x") == pytest.approx(250.0)
    assert c.setting("track_gap") == pytest.approx(1.3)                       # a machine preset leaves the part alone
    assert win._settings.value("presets/machine") == "Big bed"
    c.presets["material"].save_named("CF 1k")
    assert (tmp_path / "profiles" / "material" / "CF 1k.json").is_file()
    ed = win._editor
    from cfrp_core.diw import DiwConfig
    ed.load_diw_config(DiwConfig(layer_wait_s=4.0))
    ed.ink_picker.save_named("solvent silver")
    ed.load_diw_config(DiwConfig())
    ed.ink_picker.select("solvent silver")
    assert ed.diw_config().layer_wait_s == 4.0
    assert (tmp_path / "profiles" / "ink" / "solvent silver.json").is_file()    # where ink profiles always were


def test_the_ink_preset_picker_works_like_the_other_three(win):
    from cfrp_core.diw import DiwConfig
    ed = win._editor
    ink = ed.ink_picker
    assert ink.current().name == "Silver flake paste" and not ink.is_modified()
    assert ink.names()[:2] == ["Silver flake paste", "Silver nanoparticle ink (fine lines)"]
    ed.d_surface.setValue(5.0)                                       # the build's, not the ink's
    ink.select("Liquid metal (EGaIn)")
    cfg = ed.diw_config()
    assert cfg.encapsulate and cfg.resistivity_ohm_mm == pytest.approx(2.94e-4) and cfg.surface_z_mm == 5.0
    assert ed.e_ink.currentText() == "Liquid metal (EGaIn)"          # Easy step 6 shows the same choice
    assert win._settings.value("presets/ink") == "Liquid metal (EGaIn)"
    ed.d_wait.setValue(4.0)                                          # an edit: "Modified from …" and reset
    assert ink.is_modified() and "Dry between layers" in ink.status_text()
    ink.reset()
    assert ed.diw_config().layer_wait_s == DiwConfig().layer_wait_s and not ink.is_modified()
    ed.e_ink.setCurrentText("Copper paste")                          # Easy step 6 picks the preset
    assert ink.current().name == "Copper paste" and ed.diw_config().resistivity_ohm_mm == pytest.approx(1.0e-4)
    assert not hasattr(ed, "ink_profile") and not hasattr(ed, "d_ink_preset")   # one picker, no fill-in


def test_undo_from_the_window_follows_the_tab(win):
    c = win._controls
    gap0 = c.setting("track_gap")
    c.set_setting("track_gap", gap0 + 0.2)
    win._undo()
    assert c.setting("track_gap") == pytest.approx(gap0)
    win.show_workspace("board")
    n = len(win._editor.design.traces)
    win._editor.new_design()
    win._undo()                                          # the editor's own undo
    assert len(win._editor.design.traces) == n


def test_viewer_shows_mesh_problem_markers(app):
    from cfrp_core import ProcessConfig, slice_part
    from cfrp_core.machine import DEFAULT_MACHINE
    from gui.viewer_gl import ViewerGL
    r = slice_part(ProcessConfig())
    v = ViewerGL(DEFAULT_MACHINE)
    v.update_scene(r.trajectory, r.target_shapes, r.max_z, markers=((10.0, 10.0, 0.2, "open edge"),))
    assert not v.problems_chk.isHidden() and v.problems_chk.text() == "Problems (1)"
    v.update_scene(r.trajectory, r.target_shapes, r.max_z)
    assert v.problems_chk.isHidden()


def test_editor_layers_tab_sets_each_ink_layer(editor):
    from cfrp_core.diw import DiwConfig, slice_diw
    tab = editor.layers_tab
    # automatic: the counts' stack, greyed
    assert not tab.custom() and tab.table.rowCount() == 3            # 2 insulation + 1 ink
    assert not tab.table.cellWidget(0, 1).isEnabled()
    assert editor.diw_config().stack == ()
    editor.d_diel.setValue(3)
    assert tab.table.rowCount() == 4                                 # follows the counts
    # set each layer: whole-board insulation, an extra ink layer, a cured cover
    tab.custom_chk.setChecked(True)
    assert tab.table.cellWidget(0, 1).isEnabled()
    tab.table.cellWidget(0, 2).setCurrentIndex(tab.table.cellWidget(0, 2).findData("board"))
    tab.table.selectRow(tab.table.rowCount() - 1)
    tab.add_row("conductor")
    tab.table.selectRow(tab.table.rowCount() - 1)
    tab.add_row("encapsulation")
    tab.cure_chk.setChecked(True)                                    # the selected (new) layer's detail
    cfg = editor.diw_config()
    assert [s.kind for s in cfg.stack] == ["dielectric"] * 3 + ["conductor"] * 2 + ["encapsulation"]
    assert cfg.stack[0].covers == "board" and cfg.stack[-1].cure
    res = slice_diw(editor.design, cfg)
    assert res.gcode.count("; UV cure") == 1
    # remove and reorder
    tab.table.selectRow(1)
    tab.remove_row()
    assert len(editor.diw_config().stack) == 5
    # a saved ink setting with its stack comes back
    editor.load_diw_config(DiwConfig())
    assert not tab.custom()
    editor.load_diw_config(cfg)
    assert tab.custom() and editor.diw_config().stack == cfg.stack
    editor.d_covers.setCurrentIndex(editor.d_covers.findData("board"))
    assert editor.diw_config().insulation_coverage == "board"
    editor.load_diw_config(DiwConfig())


def test_strict_bend_radius_on_for_new_projects_off_for_old_files(panel):
    # Phase 43 (D1): a new panel has it on; a file saved before the setting
    # existed opens with it off (prints as it did); a file with it keeps it.
    assert panel.get_params()["strict_bend_radius"] is True
    old = {k: v for k, v in panel.get_params().items() if k != "strict_bend_radius"}
    assert panel.load_params(old) == []
    assert panel.get_params()["strict_bend_radius"] is False
    assert panel.load_params(dict(old, strict_bend_radius=True)) == []
    assert panel.get_params()["strict_bend_radius"] is True
    panel.set_setting("infill_type", "Oriented Serpentine")
    assert not _enabled(panel, "zigzag_respect_radius")       # strict already keeps zigzag turns
    panel.set_setting("shape", "Hollow Cylinder (Z)")
    assert not _enabled(panel, "strict_bend_radius")


def test_viewer_shows_cavities_apart_from_mesh_problems(app):
    from cfrp_core import ProcessConfig, slice_part
    from cfrp_core.machine import DEFAULT_MACHINE
    from gui.viewer_gl import ViewerGL
    r = slice_part(ProcessConfig())
    v = ViewerGL(DEFAULT_MACHINE)
    v.update_scene(r.trajectory, r.target_shapes, r.max_z,
                   markers=((10.0, 10.0, 0.2, "open edge"), (20.0, 20.0, 0.4, "cavity"), (30.0, 20.0, 0.4, "cavity")))
    assert v.problems_chk.text() == "Problems (1)" and v.cavities_chk.text() == "Cavities (2)"
    assert not v.cavities_chk.isHidden()
    v.update_scene(r.trajectory, r.target_shapes, r.max_z)
    assert v.cavities_chk.isHidden()


def test_fill_pockets_greyed_out_unless_auto_with_layers(panel):
    panel.set_setting("infill_type", "Archimedean (Concentric Spiral)")
    assert not _enabled(panel, "fill_pockets")
    panel.set_setting("infill_type", "Auto (Best Fit)")
    panel.set_setting("layers", 4)
    assert _enabled(panel, "fill_pockets")


def test_layer_recipe_fields(panel):
    panel.set_setting("infill_type", "Archimedean (Concentric Spiral)")
    assert not _enabled(panel, "edge_rings") and not _enabled(panel, "wrap_holes")
    panel.set_setting("infill_type", "Oriented Serpentine")
    panel.set_setting("layers", 2)
    assert _enabled(panel, "edge_rings")
    assert not _enabled(panel, "wrap_holes")                  # a rectangle has no holes
    panel.load_params({"edge_rings": 2, "wrap_holes": True, "hole_rings": 3, "bolt_holes": [1, 3],
                       "drill_holes": "2"})
    p = panel.get_params()
    assert (p["edge_rings"], p["wrap_holes"], p["hole_rings"]) == (2, True, 3)
    assert (p["bolt_holes"], p["drill_holes"]) == ("1, 3", "2")
    from cfrp_core import from_legacy_dict
    cfg = from_legacy_dict(p)
    assert cfg.geometry.bolt_holes == (1, 3) and cfg.geometry.drill_holes == (2,)


def test_slicing_the_board_carries_its_hole_marks(win, monkeypatch):
    from cfrp_core.diw import BoardDesign, Hole
    design = BoardDesign(outline=((0, 0), (50, 0), (50, 30), (0, 30)),
                         holes=(Hole(x=8, y=8, fibre="drill"), Hole(x=42, y=8, fibre="bolt", rings=4)))
    monkeypatch.setattr(win, "_slice", lambda *a, **k: None)      # the settings only, no worker thread
    win.set_setting("bolt_holes", "1")
    win._slice_board(design, win._editor.diw_config(), "structural")
    p = win._controls.get_params()
    assert (p["bolt_holes"], p["drill_holes"], p["hole_ring_counts"]) == ("2", "1", [0, 4])
    # nothing marked: the typed lists stay
    win.set_setting("bolt_holes", "1")
    win._controls.set_hole_marks()
    p = win._controls.get_params()
    assert p["bolt_holes"] == "1" and "hole_ring_counts" not in p


# --- Tools > Test Specimens (docs/PLAN_SPECIMEN_LIBRARY.md, S4) ---------------------------------

def _specimens_dialog(tmp_path, job=None):
    from cfrp_core import ProcessConfig
    from cfrp_core.specimens import SPECIMEN_MACHINE
    from gui.specimens_dialog import SpecimensDialog
    return SpecimensDialog(ProcessConfig, lambda: SPECIMEN_MACHINE, job=job, root=tmp_path / "templates")


def test_specimens_dialog_builds_the_job_and_plans_it(app, tmp_path):
    dlg = _specimens_dialog(tmp_path)
    dlg.template.setCurrentIndex(dlg.template.findData("D7264-FLEX-32"))
    job = dlg.current_job()
    assert [lv.code for lv in job.levels] == ["L", "H"] and job.count_per_level == 12
    assert "L: 61.44 x 13 mm, 5 layers" in dlg.plan_lbl.text() and dlg.write_btn.isEnabled()
    dlg.template.setCurrentIndex(dlg.template.findData("D3039-T-0"))       # 250 mm: not on a 180 bed
    assert "does not fit" in dlg.summary.toolTip() and not dlg.write_btn.isEnabled()   # said once, in the footer


def test_specimens_dialog_writes_the_same_files_as_the_cli(app, tmp_path):
    from cfrp_core.specimens import LevelSpec, SpecimenJob
    job = SpecimenJob(project="ML01", template_id="D2344-SBS", thickness_mm=4.0, layer_height_mm=0.5,
                      levels=(LevelSpec(code="L", track_gap_mm=1.2),), count_per_level=2, spare_per_level=0)
    dlg = _specimens_dialog(tmp_path, job)
    written = dlg.write_to(tmp_path / "out")
    names = sorted(p.name.split("_n2")[1] for p in written)
    assert names == [".gcode", "_bedmap.svg", "_report.txt", "_specimens.csv"]
    assert dlg.job.template_id == "D2344-SBS" and len(dlg.files[0].rows) == 2


def test_specimens_dialog_saves_a_lab_template(app, tmp_path):
    dlg = _specimens_dialog(tmp_path)
    dlg.template.setCurrentIndex(dlg.template.findData("D570-WATER-BAR"))
    dlg.levels.item(0, 2).setText("0, 90, 0")
    path, mine = dlg.save_as_template("LAB-WATER-3", "Water bar, three plies")
    assert path.is_file() and mine.default_layup == (0.0, 90.0, 0.0)
    assert dlg.template.currentData() == "LAB-WATER-3"


def test_project_keeps_the_last_specimen_job(win, tmp_path):
    from cfrp_core.specimens import LevelSpec, SpecimenJob
    job = SpecimenJob(project="ML02", template_id="D7264-FLEX-32", thickness_mm=1.6, layer_height_mm=0.32,
                      levels=(LevelSpec(code="H", track_gap_mm=0.6),), count_per_level=4, seed=9)
    win._specimens.form.set_job(job)                 # the job on the Test Specimens tab is saved
    path = win.save_project(str(tmp_path / "spec"))
    win._specimens.form.seed.setValue(1)
    win._open_project(path)
    back = win._specimens.form.current_job().model_copy(update={"date": None})
    assert back == job and win._specimen_job.seed == 9



# --- Library and the Test Specimens tab ------------------------------------------------------

def test_library_lists_every_kind_and_searches(app, tmp_path):
    from gui.library_panel import LibraryPanel
    lib = LibraryPanel(lambda: {"shape": "Circle", "width": 40.0, "v_max": 99.0}, parts_root=tmp_path)
    heads = [lib.tree.topLevelItem(i).text(0) for i in range(lib.tree.topLevelItemCount())]
    assert [h.split("  (")[0] for h in heads] == ["Test specimens", "Calibration coupons", "Sample parts", "Kits",
                                                  "My parts"]
    lib.search.setText("D7264")
    assert lib.tree.topLevelItemCount() == 1 and lib.tree.topLevelItem(0).child(0).text(0) == "D7264-FLEX-32"
    lib.search.setText("zzzz")
    assert "Nothing matches" in lib.tree.topLevelItem(0).text(0)


def test_library_actions_emit_and_save_parts(app, tmp_path):
    from gui.library_panel import LibraryPanel
    lib = LibraryPanel(lambda: {"shape": "Circle", "width": 40.0, "v_max": 99.0}, parts_root=tmp_path)
    got = []
    lib.add_specimen.connect(lambda t: got.append(("spec", t)))
    lib.load_part.connect(lambda p: got.append(("part", p)))
    lib.write_coupon.connect(lambda k: got.append(("coupon", k)))
    assert lib.select("D2344-SBS") and lib.primary.text() == "Add to bed"
    lib.run_primary()
    assert lib.select("plate-60-cross") and lib.primary.text() == "Use part"
    lib.run_primary()
    assert lib.select("track_gap") and lib.primary.text() == "Write G-code…"
    lib.run_primary()
    path = lib.save_current_as("my disc")
    assert path.is_file() and lib.current().id == "mine:my disc" and lib.delete_btn.isVisibleTo(lib)
    lib.run_primary()
    assert got[0] == ("spec", "D2344-SBS") and got[1][1]["layup_seq"] == "0, 90" and got[2] == ("coupon", "track_gap")
    assert got[3][1] == {"shape": "Circle", "width": 40.0}          # machine / material keys not kept


def test_specimens_page_previews_the_bed_without_slicing(app, tmp_path):
    from cfrp_core import ProcessConfig
    from cfrp_core.specimens import SPECIMEN_MACHINE
    from gui.specimens_dialog import SpecimensPage
    page = SpecimensPage(ProcessConfig, lambda: SPECIMEN_MACHINE, root=tmp_path)
    page.form.select_template("D7264-FLEX-32")
    page.form.thickness.setValue(1.6)
    assert page.preview.files.count() == 2                     # L and H: one file each
    assert "L-B14 (spare)" in page.preview.current_svg()
    page.form.count.setValue(6)
    page.form.spares.setValue(1)
    page.form.mix.setChecked(True)                              # both levels on one bed
    assert page.preview.files.count() == 1 and "14 specimen" in page.preview.title.text()
    page.form.count.setValue(40)                                # does not fit: said at Per level, what fits drawn
    assert "Too many for the bed" in page.form.count_note.text() and not page.form.write_btn.isEnabled()
    assert "fit" in page.preview.title.text() and page.preview.current_svg()


def test_main_window_library_loads_parts_and_adds_specimens(win):
    win.set_setting("v_max", 17.0)
    win._library.select("disc-60")
    win._library.run_primary()
    p = win._controls.get_params()
    assert p["shape"] == "Circle" and p["width"] == 60.0 and p["v_max"] == 17.0      # speed kept
    win._library.select("D150-DIEL-50")
    assert win._library.load_btn.isVisibleTo(win._library)
    assert "Load as part" in win._library.detail.text()
    win._library.load_specimen_part()                                   # one specimen as a part to Slice
    p = win._controls.get_params()
    assert p["shape"] == "Square/Rectangle" and p["infill_type"] == "Oriented Serpentine"
    assert p["width"] > 50.0 and p["v_max"] == 17.0                     # padded outline; speed kept
    win._library.select("D150-DIEL-50")
    win._library.run_primary()
    assert win.workspace() == "tests" and win._tests.section() == "specimens"
    assert win._specimens.form.template.currentData() == "D150-DIEL-50"


# --- the test API (remake plan task 1.5) -----------------------------------------------

def test_settings_by_key_read_write_and_refuse_bad_values(panel):
    panel.set_setting("track_gap", 1.4)
    panel.set_setting("strict_bend_radius", False)
    panel.set_setting("infill_type", "Oriented Serpentine")
    panel.set_setting("layup_seq", "0, 90")
    assert (panel.setting("track_gap"), panel.setting("strict_bend_radius"), panel.setting("infill_type"),
            panel.setting("layup_seq")) == (pytest.approx(1.4), False, "Oriented Serpentine", "0, 90")
    p = panel.get_params()
    assert p["track_gap"] == pytest.approx(1.4) and p["layup_seq"] == "0, 90"
    with pytest.raises(ValueError, match="not one of the choices"):
        panel.set_setting("infill_type", "Spaghetti")
    with pytest.raises(ValueError, match="outside"):
        panel.set_setting("track_gap", 99.0)
    with pytest.raises(KeyError):
        panel.setting("no_such_setting")
    assert panel.setting_keys()[0] == "shape" and len(panel.setting_keys()) == 92


def test_window_sets_settings_like_a_user(win):
    win.set_setting("v_max", 14.0)
    assert win.setting("v_max") == pytest.approx(14.0)
    win._undo()
    assert win.setting("v_max") == pytest.approx(10.0)       # recorded for undo, as an edit


def test_gui_tests_use_setting_keys_not_panel_widget_names():
    import re
    from pathlib import Path
    src = Path(__file__).read_text(encoding="utf-8")
    widget = re.compile(r"\b(?:panel|c|_controls)\.\w+_(?:spin|chk|cb|edit|hint)\b|\._rows\b")
    found = [ln.strip() for ln in src.splitlines() if widget.search(ln) and "re.compile" not in ln]
    assert found == []


# --- workspaces (remake plan task 2.1) -------------------------------------------
def test_workspace_bar_switches_pages_and_has_one_slice_button(win):
    from gui.shell.workspace_bar import WORKSPACES
    assert win.workspace() == "prepare"
    for key, _label, _tip in WORKSPACES:
        win._bar.button(key).click()
        assert win.workspace() == key and win._bar.current() == key
    assert win._bar.slice_button.objectName() == "primary"
    assert win.findChildren(QtWidgets.QToolBar) == []            # the old toolbar is gone


def test_each_workspace_has_at_most_one_level_of_tabs(win):
    from gui.shell.workspace_bar import WORKSPACES
    for key, _label, _tip in WORKSPACES:
        win.show_workspace(key)
        page = win._pages.currentWidget()
        shown = [t for t in page.findChildren(QtWidgets.QTabWidget) if t.tabBar().isVisibleTo(page)]
        nested = [t for t in shown if any(o.isAncestorOf(t) for o in shown if o is not t)]
        assert nested == [], key


def test_prepare_and_preview_share_one_3d_view(win):
    win.show_workspace("prepare")
    assert win._prepare_split.isAncestorOf(win._results) and not win._results.side_shown()
    win.show_workspace("preview")
    assert win._preview_page.isAncestorOf(win._results) and win._results.side_shown()   # details beside the view
    win.show_workspace("prepare")
    assert win._prepare_split.isAncestorOf(win._results)


def test_slice_now_shows_preview_and_library_shortcut_opens_prepare(win, monkeypatch):
    called = []
    monkeypatch.setattr(win, "_slice", lambda: called.append(1))
    win.slice_now()
    assert win.workspace() == "preview" and called == [1]
    win.show_library()
    assert win.workspace() == "prepare" and win._left.currentWidget() is win._library


def test_calibrate_page_lists_every_coupon_with_how_to_read_it(win, monkeypatch):
    from cfrp_core.calibration import COUPONS, coupon_instructions
    win.show_workspace("calibrate")
    page = win._calibrate
    assert set(page.buttons) == set(COUPONS)
    for kind in COUPONS:
        assert coupon_instructions(kind)
    asked = []
    monkeypatch.setattr(win, "_write_coupon", lambda k: asked.append(k))
    page.write_one.disconnect()
    page.write_one.connect(win._write_coupon)
    page.buttons[COUPONS[0]].click()
    assert asked == [COUPONS[0]]



def test_calibrate_cards_say_what_they_measure_and_save_it_to_the_material(win):
    """Remake plan task 4.3: a measured min bend radius ends up in the user's material copy."""
    from cfrp_app import presets as P
    from cfrp_core.calibration import COUPONS
    win.show_workspace("calibrate")
    page = win._calibrate
    assert set(page.fields) == set(COUPONS)
    assert "Min bend radius" in page.measures_text("bend_radius")
    field, save = page.fields["bend_radius"], page.save_buttons["bend_radius"]
    assert field.text() == "" and field.placeholderText() and not save.isEnabled()   # empty, no fake zero
    field.setText("2.5")
    assert save.isEnabled()
    save.click()
    picker = win._controls.presets["material"]
    assert win._controls.setting("min_radius") == pytest.approx(2.5)
    assert not picker.current().bundled and not picker.is_modified()
    assert P.get("material", picker.current().name).values["min_radius"] == pytest.approx(2.5)
    assert picker.current().name in page.saved_text("bend_radius")
    win._controls.undo_settings()                            # the change is an ordinary, undoable edit
    assert win._controls.setting("min_radius") != pytest.approx(2.5)



def test_one_undo_for_board_and_part_edits(win):
    """Remake plan task 5.2: Ctrl+Z takes back the last edit, board or settings, from any workspace."""
    ed, panel = win._editor, win._controls
    board0, gap0 = ed.design, panel.setting("track_gap")         # the board opens on the part (task 5.3a)
    win.show_workspace("board")
    ed.commit(board0.model_copy(update={"name": "renamed"}))  # 1: a board edit (not its outline)
    empty = ed.design
    win.show_workspace("prepare")
    panel.commit_setting("track_gap", gap0 + 0.5)            # 2: a part setting
    win.show_workspace("board")
    ed.load_example()                                        # 3: a board edit
    win.show_workspace("prepare")
    win._undo()
    assert ed.design == empty and panel.setting("track_gap") == pytest.approx(gap0 + 0.5)
    win._undo()
    assert panel.setting("track_gap") == pytest.approx(gap0) and ed.design == empty
    win._undo()
    assert ed.design == board0 and "board" in win._status_lbl.text()
    win._redo()
    win._redo()
    assert ed.design == empty and panel.setting("track_gap") == pytest.approx(gap0 + 0.5)
    win._redo()
    assert ed.design.pads and panel.setting("shape") == "Custom Outline"   # the example, and the part follows it


def test_the_board_and_the_part_are_one_outline(win):
    """Remake plan task 5.3a: a plate's size is the board's edge; a hole added in Board is in the
    fibre slice; one Ctrl+Z takes back both views."""
    from cfrp_core import from_legacy_dict
    from cfrp_core.diw import Hole
    from cfrp_core.geometry.outlines import base_polygon
    ed, panel = win._editor, win._controls
    assert panel.setting("shape") == "Square/Rectangle"
    xs = lambda: max(p[0] for p in ed.design.outline)          # noqa: E731
    assert xs() == pytest.approx(panel.setting("width"))       # Board opens on the part's shape
    assert (ed.e_w.value(), ed.e_h.value()) == (round(panel.setting("width")), round(panel.setting("height")))
    win.show_workspace("prepare")
    panel.commit_setting("width", 90.0)
    assert xs() == pytest.approx(90.0)                         # the plate size moved the board edge
    assert ed.e_w.value() == 90
    win.show_workspace("board")
    area0 = base_polygon(from_legacy_dict(panel.get_params()).geometry, 0, 0).area
    ed.commit(ed.design.model_copy(update={"holes": (Hole(x=45, y=12.5, d_mm=6, fibre="bolt"),)}))
    params = panel.get_params()
    assert params["shape"] == "Custom Outline" and len(params["custom_holes"]) == 1 and "1" in params["bolt_holes"]
    area1 = base_polygon(from_legacy_dict(params).geometry, 0, 0).area
    assert area1 == pytest.approx(area0 - 9 * 3.14159, rel=0.02)   # the fibre slice steers round the new hole
    ed.commit(ed.design.model_copy(update={"name": "named"}))  # not the outline: the part stays as it is
    assert panel.get_params()["custom_holes"] == params["custom_holes"]
    win._undo()
    win._undo()                                                # the hole and the part's Custom Outline together
    assert panel.setting("shape") == "Square/Rectangle" and not ed.design.holes and xs() == pytest.approx(90.0)
    win._undo()                                                # the width and the board edge together
    assert panel.setting("width") != pytest.approx(90.0) and xs() == pytest.approx(panel.setting("width"))
    win._redo()
    win._redo()
    assert panel.setting("shape") == "Custom Outline" and len(ed.design.holes) == 1



def test_the_layer_stack_shows_the_builds_stages_in_every_mode(win):
    """Remake plan task 5.3b: the four print modes from the Layer Stack; fibre and ink stages
    listed (marked by process in words); a stage opens its settings."""
    from cfrp_app.project import build_stages
    win._editor.load_example()
    win.set_setting("layers", 4)
    box = win._build
    assert box.modes() == ["structural", "fibre", "electronics", "embedded"]     # as Board lists them
    for mode in box.modes():
        box.set_mode(mode)
        assert win._editor.print_mode() == mode
        want = build_stages(mode, win._controls.get_params()["layers"], win._editor.design, win._editor.diw_config())
        assert box.stage_texts() == [box.text_for(s) for s in reversed(want)]       # top of the build first
        assert all(("Fibre" in t) != ("Ink" in t) for t in box.stage_texts())
    win.set_setting("layers", 1)                              # the core refuses embedded on 1 layer: so does the stack
    assert "at least 2 fibre layers" in box.note.text() and not any(" 0 layers" in t for t in box.stage_texts())
    win._editor.set_print_mode("fibre")                       # Board's own box: the stack follows
    assert box.mode() == "fibre" and len(box.stage_texts()) == 1
    box.set_mode("structural")
    box.pick(0)                                               # the top stage is ink: Board, its layers
    assert win.workspace() == "board" and win._editor.side_tabs.tabText(win._editor.side_tabs.currentIndex()) == "Layers"
    box.pick(len(box.stage_texts()) - 1)                      # the laminate: Prepare, the settings
    assert win.workspace() == "prepare" and win._left.currentWidget() is win._controls


def test_slice_from_prepare_prints_the_build_chosen_in_the_stack(win, monkeypatch):
    """Remake plan task 5.3b: the G-code equals slice_structural_board for the same inputs."""
    from cfrp_core import from_legacy_dict
    from cfrp_core.board import slice_structural_board
    from gui.slice_task import run
    win._editor.load_example()
    win._build.set_mode("structural")
    sent = []
    monkeypatch.setattr(win._runner, "start_job", lambda payload: sent.append(payload))
    win.show_workspace("prepare")
    win.slice_now()
    payload = sent[-1]
    assert payload["board"] is not None and payload["board"][2] == "structural"
    got = run(payload, lambda *_: None)
    params = win._controls.get_params()
    want = slice_structural_board(win._editor.design, from_legacy_dict(params, layup=win._controls.get_layup()),
                                  win._editor.diw_config(), win._machine, mode="structural")
    assert got.gcode == want.gcode and got.diw is not None
    win._build.set_mode("fibre")
    win.slice_now()
    assert sent[-1]["board"] is None                          # fibre only: the part alone, as before


# --- settings pane from the schema (remake plan task 2.2) ------------------------
def _listed(panel):
    """The rows the panel's list shows (the machine's window lists all of its own)."""
    in_list = {k for t in panel.listed_sections() for k in panel.sections()[t]}
    return [k for k in panel.setting_keys() if panel.row_shown(k) and k in in_list]


def test_simple_level_lists_a_short_plate_page(app):
    from cfrp_app.schema import BY_KEY
    from gui.controls_panel import ControlsPanel
    p = ControlsPanel()                                       # a new panel starts in Simple
    assert p.level() == "simple"
    rows = _listed(p)
    assert 10 <= len(rows) <= 20, rows
    assert all(BY_KEY[k].level == "simple" for k in rows)
    assert {"shape", "width", "infill_type", "layers", "layup_seq", "edge_rings", "track_gap", "layer_height",
            "min_radius", "v_max"} <= set(rows)
    p.set_level("advanced")
    assert len(_listed(p)) > len(rows)
    p.set_level("expert")
    assert "purge_f" not in rows and p.row_shown("pump_stall_floor")
    with pytest.raises(ValueError):
        p.set_level("guru")


def test_search_finds_every_level(app):
    from gui.controls_panel import ControlsPanel
    p = ControlsPanel()
    p.search_settings("pressure")
    assert p.row_shown("p_advance")                           # an Expert setting, found from Simple
    p.search_settings("")
    assert not p.row_shown("p_advance")


def test_a_changed_value_is_marked_and_resets(panel):
    gap = panel.setting("track_gap")
    assert not panel.is_modified("track_gap") and not panel.reset_shown("track_gap")
    panel.set_setting("track_gap", gap + 0.5)
    assert panel.is_modified("track_gap") and panel.reset_shown("track_gap")
    assert panel.modified_marked("track_gap")
    panel.reset_setting("track_gap")
    assert panel.setting("track_gap") == pytest.approx(gap) and not panel.reset_shown("track_gap")
    assert panel.undo_settings() and panel.setting("track_gap") == pytest.approx(gap + 0.5)   # reset is an edit


def test_clicking_a_switch_label_flips_it(panel):
    before = panel.setting("fill_centre")
    panel.click_label("fill_centre")
    assert panel.setting("fill_centre") is (not before)
    assert panel.setting_label("fill_centre") == "Fill centre"
    assert "middle of each layer" in panel.setting_tooltip("fill_centre")


@pytest.mark.parametrize("shape", ["Square/Rectangle", "Custom Outline", "STL Import", "3D Overhang (Mushroom)",
                                   "Hollow Cylinder (Z)", "Wind Turbine Blade (Z)", "Wind Turbine Hub"])
def test_labels_are_never_cut_off_at_360_px(panel, shape):
    panel.set_setting("shape", shape)
    panel.resize(360, 900)
    panel.show()
    QtWidgets.QApplication.processEvents()
    assert panel.label_cut_off() == []
    panel.hide()


def test_window_remembers_the_settings_level(win):
    win._controls.set_level("advanced")
    assert win._settings.value("view/settingsLevel") == "advanced"


# --- preset pickers (remake plan task 2.3) ---------------------------------------
def test_pickers_start_on_the_built_ins_and_track_changes(panel, tmp_path, monkeypatch):
    monkeypatch.setenv("CFRP_PROFILE_DIR", str(tmp_path))
    part, mat, mach = (panel.presets[k] for k in ("part", "material", "machine"))
    assert not part.is_modified() and not mat.is_modified() and not mach.is_modified()
    assert mat.current().bundled and not mat.delete_action.isEnabled()
    panel.set_setting("track_gap", 1.6)
    assert mat.is_modified() and mat.changed_keys() == ["track_gap"] and not part.is_modified()
    assert mat.status_text().startswith("Modified from Starting values: Track gap")
    mat.reset()
    assert panel.setting("track_gap") == pytest.approx(1.2) and not mat.is_modified()
    mach.select("CFRP printer 180 x 180")
    assert panel.setting("bed_y") == pytest.approx(180.0) and not mach.is_modified()
    assert panel.undo_settings() and panel.setting("bed_y") == pytest.approx(220.0)    # picking is undoable
    with pytest.raises(ValueError):
        mach.save_named("CFRP printer 180 x 180")


def test_a_part_preset_round_trips_converted_settings(panel, tmp_path, monkeypatch):
    monkeypatch.setenv("CFRP_PROFILE_DIR", str(tmp_path))
    part = panel.presets["part"]
    panel.set_setting("first_layer_infill", "Oriented Serpentine")
    panel.set_setting("first_layer_min_coverage", 80.0)
    panel.set_setting("width", 60.0)
    part.save_named("Coupon 60")
    part.select("Plate 135 x 25")
    assert panel.setting("width") == pytest.approx(135.0)
    assert panel.setting("first_layer_infill") == "Same as other layers"
    part.select("Coupon 60")
    assert panel.setting("first_layer_min_coverage") == pytest.approx(80.0)
    assert panel.setting("first_layer_infill") == "Oriented Serpentine" and not part.is_modified()
    part.delete_named("Coupon 60")
    assert part.current().name == "Plate 135 x 25" and "Coupon 60" not in part.names()


def test_window_restores_the_machine_preset_at_start(win, tmp_path, monkeypatch):
    import gui.main_window as mw
    win._controls.presets["machine"].select("CFRP printer 180 x 180")
    again = mw.MainWindow()                       # same (temporary) settings file
    try:
        assert again._controls.presets["machine"].current().name == "CFRP printer 180 x 180"
        assert again._controls.setting("bed_y") == pytest.approx(180.0)
        assert not again._controls.can_undo()                     # start-up is not an undo step
    finally:
        again._timer.stop()
        again.close()
        again.deleteLater()


# --- the Library inside Prepare (remake plan task 2.4) -------------------------
def test_first_start_lands_on_the_library_with_its_empty_state(win):
    import gui.main_window as mw
    assert win.workspace() == "prepare" and win._left.currentWidget() is win._library
    assert win._library.current() is None and win._library.showing_empty_state()
    assert win._library.primary.objectName() != "primary"          # Slice is the one primary action
    win._library.plate_btn.click()
    assert win._left.currentWidget() is win._controls
    again = mw.MainWindow()                                         # same (temporary) settings file
    try:
        assert again._left.currentWidget() is again._controls       # later starts open on Settings
    finally:
        again._timer.stop()
        again.close()
        again.deleteLater()


def test_library_empty_state_opens_an_stl(win, monkeypatch):
    asked = []
    monkeypatch.setattr(win._controls, "_browse_stl", lambda: asked.append(1))
    win._library.open_stl.disconnect()
    win._library.open_stl.connect(win._controls._browse_stl)
    win._library.stl_btn.click()
    assert asked == [1]


def test_library_loads_my_part_and_writes_a_coupon(win, tmp_path, monkeypatch):
    lib = win._library
    lib._proot = tmp_path / "parts"
    win.set_setting("width", 77.0)
    lib.save_current_as("Bracket")
    win.set_setting("width", 120.0)
    assert lib.current().kind == "mine" and not lib.showing_empty_state()
    lib.run_primary()                                               # My parts: Load
    assert win.setting("width") == pytest.approx(77.0) and win._left.currentWidget() is win._controls
    out = tmp_path / "coupon.gcode"
    monkeypatch.setattr(QtWidgets.QFileDialog, "getSaveFileName", lambda *a, **k: (str(out), ""))
    from cfrp_core.calibration import COUPONS
    assert lib.select(COUPONS[0])
    lib.run_primary()                                               # Calibration coupons: Write G-code
    assert out.is_file() and "CALIBRATION COUPON" in out.read_text(encoding="utf-8")


# --- the Layer Stack editor (remake plan task 2.5) ---------------------------------
def test_the_height_range_text_box_is_gone(panel):
    panel.set_level("expert")
    assert not panel.row_shown("height_ranges")
    panel.search_settings("height")
    assert not panel.row_shown("height_ranges")
    panel.search_settings("")


def test_layer_stack_edits_the_height_ranges(win):
    st, c = win._stack, win._controls
    assert not st.isHidden() and st.groups() == []
    c.set_setting("layers", 10)                       # 10 x 0.2 mm = 2 mm tall
    st.add_group()
    assert c.setting("height_ranges") == "0-2:" and st.selected() == 0
    st.edit_group(infill_type="Oriented Serpentine", layup_deg=(45.0, -45.0))
    st.split_group(at_mm=0.5)
    st.edit_group(fill_solid=True, edge_rings=2)
    assert c.setting("height_ranges") == "0-0.5: serpentine, solid, layup 45/-45, edge 2; " \
                                         "0.5-2: serpentine, layup 45/-45"
    assert win._controls.undo_settings()                 # each edit is one undo step
    assert c.setting("height_ranges") == "0-0.5: serpentine, layup 45/-45; 0.5-2: serpentine, layup 45/-45"
    st.select(0)
    st.merge_group()
    assert c.setting("height_ranges") == "0-2: serpentine, layup 45/-45"
    st.edit_group(to_mm=0.0)                              # refused: the message says why
    assert "upwards" in st.message_text() and c.setting("height_ranges") == "0-2: serpentine, layup 45/-45"
    st.delete_group()
    assert c.setting("height_ranges") == "" and st.groups() == []


def test_layer_stack_reads_loaded_text_and_follows_the_shape(win):
    st, c = win._stack, win._controls
    c.load_params(dict(c.get_params(), height_ranges="0-1: solid, edge 2; 1-20: serpentine, layup 45/-45"))
    assert [(g.from_mm, g.to_mm) for g in st.groups()] == [(0.0, 1.0), (1.0, 20.0)]
    assert c.get_params()["height_ranges"] == "0-1: solid, edge 2; 1-20: serpentine, layup 45/-45"   # unchanged
    c.load_params(dict(c.get_params(), height_ranges="0-1: shiny"))
    assert "could not be read" in st.message_text()
    st.clear()
    assert c.setting("height_ranges") == "" and st.message_text() == ""
    c.set_setting("shape", "Hollow Cylinder (Z)")
    assert st.isHidden()                                  # shells have no height ranges
    c.set_setting("shape", "Square/Rectangle")
    assert not st.isHidden()


def test_clicking_a_gap_on_the_bar_adds_a_group_there(win):
    from PySide6.QtCore import QEvent, QPointF
    from PySide6.QtGui import QMouseEvent
    st, c = win._stack, win._controls
    c.set_setting("layers", 10)
    st.set_open(True)
    st.bar.resize(160, 400)
    rect, kind, _ref = st.bar.blocks()[0]
    assert kind == "gap"
    ev = QMouseEvent(QEvent.MouseButtonPress, QPointF(rect.center()), QPointF(rect.center()),
                     QtCore.Qt.LeftButton, QtCore.Qt.LeftButton, QtCore.Qt.NoModifier)
    st.bar.mousePressEvent(ev)
    assert c.setting("height_ranges") == "0-2:"


def test_list_settings_are_tables_that_keep_stored_text(panel):
    from gui.text_table import TextTable
    for key in ("hold_points", "pa_table", "bolt_holes", "drill_holes"):
        assert isinstance(panel.table(key), TextTable)
    stored = {"hold_points": "40: 20; 80: 30s, cut", "pa_table": "5:1.0, 10:3", "bolt_holes": "1;3"}
    panel.load_params(dict(panel.get_params(), **stored))
    p = panel.get_params()
    assert {k: p[k] for k in stored} == stored                      # not rewritten while not edited
    holds = panel.table("hold_points")
    assert holds.rows() == [(40.0, 20.0, False), (80.0, 30.0, True)]
    holds.set_cell(0, 0, 45.0)
    assert panel.get_params()["hold_points"] == "45: 20 s; 80: 30 s, cut"
    holds.set_cell(1, 2, False)
    assert panel.setting("hold_points") == "45: 20 s; 80: 30 s"
    holds.set_cell(1, 1, 0.0)                                       # refused: neither a time nor a cut
    assert "hold time" in holds.message_text() and panel.setting("hold_points") == "45: 20 s; 80: 30 s"
    holds.remove_row(0)
    assert panel.setting("hold_points") == "80: 30 s" and holds.message_text() == ""
    pa = panel.table("pa_table")
    pa.add_row()
    assert panel.setting("pa_table") == "5:1, 10:3, 15:3"


def test_list_table_edits_undo_and_reset(panel):
    holds = panel.table("hold_points")
    panel.start_history()
    holds.add_row()
    assert panel.setting("hold_points") == "10: 20 s" and panel.is_modified("hold_points")
    panel.reset_setting("hold_points")
    assert panel.setting("hold_points") == "" and holds.rows() == []
    assert panel.undo_settings()
    assert holds.rows() == [(10.0, 20.0, False)]


def test_list_table_shows_text_it_cannot_read(panel):
    drill = panel.table("drill_holes")
    panel.load_params(dict(panel.get_params(), drill_holes="2, x"))
    assert "Could not be read" in drill.message_text() and panel.setting("drill_holes") == "2, x"
    drill.add_row()
    assert panel.setting("drill_holes") == "1" and drill.message_text() == ""


# --- slicing service (remake plan task 3.1) ----------------------------------------
def _pump_until(app, done, timeout):
    import time
    end = time.monotonic() + timeout
    while not done() and time.monotonic() < end:
        app.processEvents()
        time.sleep(0.01)
    return done()


def test_the_window_stays_responsive_while_a_job_runs(app):
    import time

    from PySide6.QtCore import QTimer

    from gui.slice_runner import SliceRunner
    runner = SliceRunner(target="tests.job_fakes:slow")
    progress = []
    runner.progress.connect(progress.append)
    runner.start_job(60)
    try:
        assert _pump_until(app, lambda: progress, 30)          # the worker is up and working
        ticks = []
        tick = QTimer()
        tick.timeout.connect(lambda: ticks.append(1))
        tick.start(10)
        t = time.monotonic()
        _pump_until(app, lambda: time.monotonic() - t > 0.5, 1)
        tick.stop()
        assert len(ticks) >= 20                               # the event loop kept running
        t = time.monotonic()
        runner.cancel()
        assert time.monotonic() - t < 1.0 and not runner.busy()
    finally:
        runner.close()


def test_a_slice_comes_back_from_the_worker_process(win, app):
    win._last_result = None
    win._slice()
    assert win._runner.busy()
    assert _pump_until(app, lambda: win._last_result is not None, 120)
    assert "fibre points" in win._status_lbl.text() and not win._runner.busy()


def test_cancel_stops_a_long_slice_within_a_second(win, app):
    import time

    from cfrp_core.library import _SAMPLES
    blade = next(p for key, _t, _d, p in _SAMPLES if key == "blade")      # about 8 s to slice
    win._controls.load_params(dict(blade))
    win._last_result = None
    progress = []
    win._runner.progress.connect(progress.append)
    win._slice()
    assert _pump_until(app, lambda: any("Slicing" in p for p in progress), 60)
    t = time.monotonic()
    win._cancel_slice()
    assert time.monotonic() - t < 1.0 and not win._runner.busy()
    assert win._status_lbl.text() == "Cancelled."
    _pump_until(app, lambda: False, 0.3)
    assert win._last_result is None                           # nothing arrives after a cancel


@pytest.mark.parametrize(("target", "message"), [
    ("tests.job_fakes:bad_input", "The part is larger than the bed."),
    ("tests.job_fakes:broken", "Internal slicer error: KeyError: 'missing'"),
])
def test_slice_errors_arrive_as_the_messages_the_window_shows(app, target, message):
    from gui.slice_runner import SliceRunner
    runner = SliceRunner(target=target)
    failed = []
    runner.failed.connect(failed.append)
    runner.start_job(None)
    try:
        assert _pump_until(app, lambda: failed, 30)
        assert failed == [message] and not runner.busy()
    finally:
        runner.close()


# --- Preview header (remake plan task 3.2) ------------------------------------------
def test_show_on_part_moves_the_layer_slider(app):
    import dataclasses

    from cfrp_core import ProcessConfig, slice_part
    from cfrp_core.config import GeometryConfig
    from cfrp_core.machine import DEFAULT_MACHINE
    from gui.results_panel import ResultsPanel
    r = slice_part(ProcessConfig(layers=3, geometry=GeometryConfig(width_mm=50, height_mm=25)))
    r = dataclasses.replace(r, validation={"status": "Warning", "messages": ["Layer 2 path crosses itself."]})
    panel = ResultsPanel(DEFAULT_MACHINE)
    try:
        panel.show_result(r)
        assert panel.viewer.range.values() == (1, 3)
        panel.banner.show_issue(0)
        assert panel.viewer.range.values() == (2, 2)
    finally:
        panel.deleteLater()


def _visible_texts(widget):
    from PySide6.QtWidgets import QAbstractButton, QLabel
    found = widget.findChildren(QLabel) + widget.findChildren(QAbstractButton)
    return [w.text() for w in found if w.isVisibleTo(widget)]


def _build_with_a_short_and_a_tight_bend(machine):
    """A structural build whose ink has a short and whose fibre bends tighter than its radius."""
    from cfrp_core import from_legacy_dict
    from cfrp_core.board import slice_structural_board
    from cfrp_core.diw import DiwConfig, Trace, example_board
    d = example_board()
    a, b = d.pads[0], d.pads[1]                               # GND and VCC
    d = d.model_copy(update=dict(traces=d.traces + (Trace(points=((a.x, a.y), (b.x, b.y)), width_mm=1.0, net=a.net,
                                                          name="bad wire"),)))
    params = dict(shape="Custom Outline", custom_outline=list(d.outline), layers=2, min_radius=12.0)
    return slice_structural_board(d, from_legacy_dict(params, layup=[0.0, 90.0]), DiwConfig(), machine,
                                  mode="structural")


def test_preview_of_a_build_lists_fibre_and_ink_issues_and_shows_each(win):
    """Remake plan task 5.3c: one issue list, each issue marked Fibre or Ink in words, each shown on the part."""
    build = _build_with_a_short_and_a_tight_bend(win._machine)
    win._on_finished(build)
    banner = win._results.banner
    issues = banner.issues()
    short = next(k for k, i in enumerate(issues) if i.text.startswith("Short"))
    bend = next(k for k, i in enumerate(issues) if i.text.startswith("Curvature"))
    assert issues[short].process == "Ink" and issues[bend].process == "Fibre"
    texts = _visible_texts(banner)
    assert "Ink" in texts and "Fibre" in texts                # the marks are words on the rows
    assert {short, bend} <= set(banner.show_on_part_rows())
    wires = min(p["layer"] for p in build.diw.trajectory if p["extruding"] and p["feature"] == "conductor")
    viewer = win._results.viewer
    banner.show_issue(short)
    assert viewer.range.values() == (wires, wires)
    banner.show_issue(bend)
    assert viewer.range.values() == (1, 1)


def test_an_insulation_issue_opens_its_own_layer(win):
    """Remake plan task 7.3: an ink issue about the insulation shows the first insulation
    layer, not the first wires layer; a wires issue still shows the wires."""
    from cfrp_core import from_legacy_dict
    from cfrp_core.board import slice_structural_board
    from cfrp_core.diw import DiwConfig, example_board
    d = example_board()
    params = dict(shape="Custom Outline", custom_outline=list(d.outline), layers=2)
    build = slice_structural_board(d, from_legacy_dict(params, layup=[0.0, 90.0]),
                                   DiwConfig(dielectric_margin_mm=0.3), win._machine, mode="structural")
    win._on_finished(build)
    banner = win._results.banner
    issues = banner.issues()
    edge = next(k for k, i in enumerate(issues) if "inside the insulation" in i.text)
    assert issues[edge].process == "Ink" and edge in banner.show_on_part_rows()
    first = {f: min(p["layer"] for p in build.diw.trajectory if p["extruding"] and p["feature"] == f)
             for f in ("dielectric", "conductor")}
    assert first["dielectric"] < first["conductor"]
    banner.show_issue(edge)
    assert win._results.viewer.range.values() == (first["dielectric"],) * 2


def test_preview_filters_a_build_by_process_and_stage(win):
    """Remake plan task 5.3c: Whole build / Fibre only / Ink only / one stage."""
    build = _build_with_a_short_and_a_tight_bend(win._machine)
    win._on_finished(build)
    viewer = win._results.viewer
    choices = viewer.build_choices()
    assert choices[:3] == ["Whole build", "Fibre only", "Ink only"]
    assert choices[3:] == ["Fibre · Laminate · layers 1–2", "Ink · Insulation · layers 3–4", "Ink · Wires · layer 5"]
    n_fibre = int((viewer._data.tool == 0).sum())
    viewer.set_build_filter("Ink only")
    assert viewer.hidden_ranges() == [(0, n_fibre)] and viewer.range.values() == (1, 5)
    viewer.set_build_filter("Ink · Wires · layer 5")
    assert viewer.range.values() == (5, 5) and viewer.hidden_ranges() == []
    viewer.set_build_filter("Fibre only")
    win._results.banner.show_issue(next(k for k, i in enumerate(win._results.banner.issues()) if i.process == "Ink"))
    assert viewer.build_filter() == "Whole build" and viewer.hidden_ranges() == []   # an ink issue shows its ink
    viewer.set_build_filter("Whole build")
    assert viewer.range.values() == (1, 5)


def test_the_status_is_shown_once(win, app):
    win._last_result = None
    win.slice_now()
    assert _pump_until(app, lambda: win._last_result is not None, 120)
    status = win._last_result.validation["status"]
    words = [t for t in _visible_texts(win) if status in t.split()]
    assert words == [status]                               # the pill, and nowhere else
    assert status not in win._status_lbl.text().split()


def test_stale_badge_when_settings_change_after_a_slice(win, app):
    banner = win._results.banner
    assert not banner.is_stale()                           # nothing sliced yet: nothing to be stale
    win._last_result = None
    win.slice_now()
    assert _pump_until(app, lambda: win._last_result is not None, 120)
    assert not banner.is_stale()
    win.set_setting("track_gap", win.setting("track_gap") + 0.1)
    assert banner.is_stale() and "Settings changed" in banner.stale_text()
    win._last_result = None
    banner.slice_again()                                   # the badge's button slices
    assert _pump_until(app, lambda: win._last_result is not None, 120)
    assert not banner.is_stale()


# --- Screen-reader announcements (remake plan task 3.5) -----------------------------
@pytest.fixture
def heard(monkeypatch):
    """What reaches the screen reader: the accessibility events Qt is given."""
    from PySide6.QtGui import QAccessible

    import gui.announce as an
    if an.QAccessibleAnnouncementEvent is None:
        pytest.skip("Qt before 6.8 has no announcement event")
    got = []

    def catch(event):
        if event.type() == QAccessible.Event.Announcement:
            got.append((event.object(), event.message(), event.politeness()))
    monkeypatch.setattr(QAccessible, "updateAccessibility", catch)
    return got


def test_a_finished_slice_is_announced(win, heard):
    from PySide6.QtGui import QAccessible

    from cfrp_core import from_legacy_dict, slice_part
    result = slice_part(from_legacy_dict(win._controls.get_params(), layup=win._controls.get_layup()))
    win._on_finished(result)
    status = result.validation["status"]
    assert len(heard) == 1
    who, said, politeness = heard[0]
    assert who is win and said.startswith(f"Slice finished: {status}")
    assert said == f"Slice finished: {status}, {win._results.banner.toggle_text()}"     # the counts, as shown
    assert politeness == QAccessible.AnnouncementPoliteness.Polite      # waits for the reader to finish


def test_a_failed_slice_is_announced_at_once(win, heard):
    from PySide6.QtGui import QAccessible
    win._on_failed("Track Gap must be above zero." + chr(10) + "more detail")
    assert heard == [(win, "Slice failed: Track Gap must be above zero.", QAccessible.AnnouncementPoliteness.Assertive)]


# --- Preview tools (remake plan task 3.3) -------------------------------------------
def _sliced_panel(layers=3):
    from cfrp_core import ProcessConfig, slice_part
    from cfrp_core.config import GeometryConfig
    from cfrp_core.machine import DEFAULT_MACHINE
    from gui.results_panel import ResultsPanel
    r = slice_part(ProcessConfig(layers=layers, geometry=GeometryConfig(width_mm=50, height_mm=25)))
    panel = ResultsPanel(DEFAULT_MACHINE)
    panel.show_result(r)
    return panel, r


def test_preview_toggles_are_labelled_toggle_buttons(app):
    import re
    panel, _r = _sliced_panel()
    try:
        assert panel.viewer.findChildren(QtWidgets.QCheckBox) == []        # toggle buttons, not check boxes
        toggles = [b for b in panel.findChildren(QtWidgets.QAbstractButton) if b.isCheckable()]
        assert len(toggles) >= 8
        unlabelled = [b.objectName() for b in toggles
                      if not re.search(r"[A-Za-z]{2}", b.text()) and not re.search(r"[A-Za-z]{2}", b.accessibleName())]
        assert unlabelled == []
    finally:
        panel.deleteLater()


def test_fibre_per_layer_chart_matches_the_slice_total(app):
    import math
    panel, r = _sliced_panel(layers=4)
    try:
        chart = panel.fibre_chart
        assert len(chart.bars()) == 4
        assert math.isclose(chart.total_mm(), r.stats["fiber_length_mm"], rel_tol=1e-9)
        assert chart.table_rows() == [(layer, f"{mm / 1000:.3f}") for layer, mm in chart.bars()]
        assert chart.tip_for(0).startswith("Layer 1:") and " m" in chart.tip_for(0)
    finally:
        panel.deleteLater()


def test_preview_details_are_a_side_panel_not_tabs(app):
    panel, _r = _sliced_panel()
    try:
        panel.set_preview_mode(True)
        assert panel.findChildren(QtWidgets.QTabWidget) == []
        assert panel.side_pages() == ["summary", "fibre", "gcode"]
        for key in panel.side_pages():
            panel.show_side(key)
            assert panel.side_page() == key and panel.side_shown()
        panel.show_layer(2)                                     # the 3D view stays in view beside it
        assert panel.viewer.range.values() == (2, 2) and panel.side_shown()
        panel.set_preview_mode(False)
        assert not panel.side_shown()
    finally:
        panel.deleteLater()


def test_prepare_and_preview_fit_a_1280_wide_screen(win):
    # The board editor's one-row toolbar is still wider (Phase 5 task); the
    # fibre workspaces, with Preview's details panel, must fit.
    win._stack.set_open(True)                         # the widest Prepare: Layer Stack open
    for key in ("prepare", "preview"):
        win.show_workspace(key)
        assert win._workspace_pages[key].minimumSizeHint().width() <= 1280, key


# --- icons and steps (remake plan task 5.4) -------------------------------------------
# Symbol glyphs that many fonts lack (arrows, technical, geometric shapes, dingbats, emoji):
# drawn as SVG icons instead, so no button shows a missing-glyph box.
_GLYPHS = re.compile("[\u2100-\u214f\u2190-\u21ff\u2300-\u23ff\u25a0-\u27bf\u2900-\u297f\u2b00-\u2bff\U0001f300-\U0001faff]")


def test_the_preview_summary_puts_time_and_fibre_first_in_plain_words(app):
    """Task 8.7 (UX audit 2.2): print time, fibre length and mass, layers and size first, the
    counts last; "Fibre"; grams to one decimal; the pass line in plain words; notes in body text."""
    from gui.results_panel import DashboardTab, IssuesPanel
    traj = [dict(x=0.0, y=0.0, z=0.2, v=10.0, layer=1), dict(x=135.0, y=25.0, z=1.6, v=20.0, layer=8)]
    dash = DashboardTab()
    dash.update_stats(traj, "G1 X0" + chr(10) + "G1 X1" + chr(10), [], ["a note"],
                      {"print_time_s": 3725.0, "fiber_length_mm": 12345.0, "fiber_mass_g": 11.2494})
    rows = dash.rows()
    assert [k for k, _ in rows[:5]] == ["Print time", "Fibre length", "Fibre mass", "Layers", "Size"]
    assert dict(rows)["Fibre mass"] == "11.2 g" and dict(rows)["Fibre length"] == "12.35 m"
    assert [k for k, _ in rows[-2:]] == ["Points", "G-code lines"]
    status = IssuesPanel()
    status.set_result({"status": "Pass", "messages": [
        "✅ Continuous Flow Verified. Layers are strictly pinned and collision-free."]}, notes=["a note"])
    assert status.summary_text() == "One continuous stroke, every bend within the radius, no layer collisions."
    from PySide6.QtWidgets import QLabel
    note = next(lbl for lbl in status.findChildren(QLabel) if lbl.text() == "a note")
    assert note.property("tone") == ""                       # body text: blue is for links
    assert all(lbl.property("tone") in (None, "") for lbl in dash.findChildren(QLabel) if "a note" in lbl.text())


def test_an_empty_board_says_what_to_do_not_a_warning(editor):
    editor.new_design()
    assert "Add parts and wires" in editor.drc_status.text() and "Printable, but" not in editor.drc_status.text()
    assert not any("nothing to print in ink" in editor.drc_list.item(i).text()
                   for i in range(editor.drc_list.count()))


def test_calibrate_cards_use_the_panel_names_and_no_arrows():
    from gui.calibrate_page import plain_instructions
    text = plain_instructions("pump_floor")
    assert "Set Lowest feeding speed to" in text and "Pump-Stall" not in text
    assert "slow, then fast, then slow" in plain_instructions("pressure_advance")
    assert "->" not in " ".join(plain_instructions(k) for k in ("bend_radius", "track_gap"))


def test_test_prints_fold_the_extra_options_and_warn_at_the_button(app, tmp_path):
    from cfrp_core import ProcessConfig
    from cfrp_core.specimens import SPECIMEN_MACHINE
    from gui.specimens_dialog import SpecimensPage
    page = SpecimensPage(ProcessConfig, lambda: SPECIMEN_MACHINE, root=tmp_path)
    form = page.form
    shown = [w for w in (form.template, form.thickness, form.levels, form.count, form.project, form.layer_h,
                         form.spares, form.pad, form.tex) if w.isVisibleTo(page)]
    assert shown == [form.template, form.thickness, form.levels, form.count]
    form.set_more_options(True)
    assert form.project.isVisibleTo(page) and form.layer_h.isVisibleTo(page) and form.tex.isVisibleTo(page)
    form._show_warnings(["Too thin for the template's span"])
    assert form.warnings_text() == "• Too thin for the template's span" and "plan at the end" not in form.summary.text()


def test_no_symbol_glyphs_in_the_app(win):
    from PySide6.QtGui import QAction
    from PySide6.QtWidgets import QAbstractButton, QGroupBox, QLabel, QListWidget
    win.set_setting("infill_type", "Corner-Step Spiral")     # a pattern caution, if it has one, is a label below
    texts = [w.text() for w in win.findChildren(QAbstractButton) + win.findChildren(QLabel)]
    texts += [a.text() for a in win.findChildren(QAction)] + [g.title() for g in win.findChildren(QGroupBox)]
    win._editor.load_example()                                # the Checks list: notes and wire rows
    win._editor.set_advanced(True)
    texts += [w.text() for w in win._editor.findChildren(QAbstractButton)]
    texts += [lw.item(i).text() for lw in win.findChildren(QListWidget) for i in range(lw.count())]
    bad = sorted({t for t in texts if _GLYPHS.search(t or "")})
    assert bad == []


def test_symbol_buttons_are_icons_with_names(win):
    from gui.layer_stack_ui import LayerStackTable
    picker = win._controls.presets["material"]
    buttons = [picker.reset_btn, picker.menu_btn]
    table = LayerStackTable()
    buttons += [b for b in table.buttons if b.text() in ("Earlier", "Later")]
    assert len(buttons) >= 2
    for b in buttons:
        assert not b.icon().isNull() and (b.accessibleName() or b.text()) and b.toolTip()


def test_board_steps_fold_when_done(editor):
    from cfrp_core.diw import BoardDesign, example_board
    editor.set_advanced(False)
    editor.commit(BoardDesign())
    steps = editor.easy_steps
    assert [s.is_open() for s in steps[:4]] == [True, True, True, True]
    editor.commit(example_board())                            # holes, parts and wires: steps 1-4 done
    assert [s.is_open() for s in steps[:4]] == [False, False, False, False]
    assert steps[1].summary() == f"{len(example_board().holes)} holes"
    assert all(s.is_open() for s in steps[4:])                # Move and Check & print never fold
    assert steps[4].head.text() == "5  Move && rotate"            # shown as "Move & rotate", no mnemonic
    steps[1].set_open(True)                                   # the user opens a done step: it stays open
    editor.commit(editor.design.model_copy(update=dict(name="renamed")))
    assert steps[1].is_open()
    editor.commit(editor.design.model_copy(update=dict(holes=())))   # no longer done: it opens
    editor.commit(editor.design.model_copy(update=dict(holes=example_board().holes)))
    assert not steps[1].is_open()                             # done again: it folds again
