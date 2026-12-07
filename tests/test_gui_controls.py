"""Controls audit, tasks C1 to C9 (docs/AUDIT_CONTROLS_2026-12.md): one
place per job, controls shown only where they apply, every button named."""
import json
import os

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from PySide6 import QtWidgets  # noqa: E402


@pytest.fixture(scope="module")
def app():
    return QtWidgets.QApplication.instance() or QtWidgets.QApplication([])


@pytest.fixture
def win(app, tmp_path, monkeypatch):
    from PySide6.QtCore import QSettings

    import gui.main_window as mw
    monkeypatch.setattr(mw, "QSettings", lambda *a: QSettings(str(tmp_path / "settings.ini"), QSettings.IniFormat))
    monkeypatch.setenv("CFRP_PROFILE_DIR", str(tmp_path / "profiles"))
    monkeypatch.setenv("CFRP_PARTS_DIR", str(tmp_path / "parts"))
    w = mw.MainWindow()
    w._quiet = True
    w._act_auto.setChecked(False)
    yield w
    w._timer.stop()
    w._runner.close()
    w.close()


@pytest.fixture
def editor(app):
    from gui.board import PcbEditor
    return PcbEditor()


def _slice_in_process(win):
    from cfrp_core import from_legacy_dict, slice_part
    win._on_finished(slice_part(from_legacy_dict(win._controls.get_params(), layup=win._controls.get_layup())))


def _buttons(widget, text):
    return [b for b in widget.findChildren(QtWidgets.QAbstractButton) if b.text() == text]


def _menu_texts(menu):
    return [a.text().split("\t")[0] for a in menu.actions() if not a.isSeparator()]


# --- C1: one Export, one primary button ----------------------------------------------
def test_primary_button_slices_exports_and_cancels(win):
    bar = win._bar
    win.show_workspace("prepare")
    assert bar.primary_mode() == "slice" and bar.slice_button.text() == "Slice"
    win.show_workspace("preview")
    assert bar.primary_mode() == "slice"                         # nothing sliced yet
    _slice_in_process(win)
    assert bar.primary_mode() == "export" and bar.slice_button.text() == "Export G-code…"
    assert bar.export_button.isVisibleTo(bar)                     # the other exports, one click away
    win.set_setting("v_max", 12.0)                                # stale: slice before exporting
    assert bar.primary_mode() == "slice"
    win._slice()
    assert bar.primary_mode() == "cancel" and bar.slice_button.text() == "Cancel"
    bar.slice_button.click()
    assert bar.primary_mode() == "slice" and not win._runner.busy()
    win.show_workspace("tests")
    assert bar.primary_mode() == "none" and not bar.slice_button.isVisibleTo(bar)
    assert not bar.auto_button.isVisibleTo(bar)                   # nothing to auto-slice there


def test_every_export_is_in_one_menu_and_nowhere_else(win):
    menu = win._export_menu
    assert _menu_texts(menu) == ["G-code…", "Report…", "Trajectory CSV…", "Image of the view…",
                                 "Settings only (.json)…"]
    assert win._act_export_gcode.shortcut().toString() == "Ctrl+E"
    assert not win._act_export_gcode.isEnabled()                  # nothing to export yet
    _slice_in_process(win)
    assert win._act_export_gcode.isEnabled() and win._act_export_report.isEnabled()
    for text in ("Save G-code…", "Export CSV…", "Save image…", "Cancel"):
        assert _buttons(win, text) == [], text
    assert win.statusBar().findChildren(QtWidgets.QPushButton) == []


# --- C2: File and Edit menus ------------------------------------------------------------
def test_file_menu_is_open_save_import_export(win):
    assert _menu_texts(win._file_menu) == ["Open…", "Open Recent", "Save", "Save As…", "Import STL / OBJ…",
                                           "Slice", "Export", "Quit"]
    keys = {a.text(): a.shortcut().toString() for a in win._file_menu.actions()}
    assert keys["Open…"] == "Ctrl+O" and keys["Save"] == "Ctrl+S" and keys["Save As…"] == "Ctrl+Shift+S"
    assert _menu_texts(win._edit_menu) == ["Undo", "Redo", "Reset to Defaults", "Machine Settings…"]


def test_ctrl_s_saves_the_whole_project(win, tmp_path, monkeypatch):
    asked = []

    def dialog(*a, **k):
        asked.append(1)
        return str(tmp_path / "plate.cfrpproj"), ""
    monkeypatch.setattr(QtWidgets.QFileDialog, "getSaveFileName", dialog)
    win._editor.new_design()
    win._editor.e_w.setValue(77)
    win._editor.make_board()
    win.save()                                                    # first Save asks where
    win.set_setting("v_max", 13.0)
    win.save()                                                    # then saves in place
    assert asked == [1] and win._project_path == str(tmp_path / "plate.cfrpproj")
    win._editor.new_design()
    win._load_from_path(str(tmp_path / "plate.cfrpproj"))
    assert max(x for x, _ in win._editor.design.outline) == pytest.approx(77)
    assert win.setting("v_max") == pytest.approx(13.0)


def test_reset_to_defaults_can_be_undone(win):
    win.set_setting("v_max", 14.0)
    win._reset_params()
    assert win.setting("v_max") == pytest.approx(10.0)
    win._undo()
    assert win.setting("v_max") == pytest.approx(14.0)


def test_wind_turbine_kit_is_in_the_library(win, monkeypatch):
    asked = []
    monkeypatch.setattr(win, "_write_turbine_kit", lambda: asked.append(1))
    assert win._library.select("wind-turbine-kit") and win._library.primary.text() == "Write kit…"
    win._library.run_primary()
    assert asked == [1]


# --- C3: Preview shows a control only where it applies -----------------------------------
def test_preview_toggles_show_only_when_they_apply(win):
    from gui import toolpath_mesh as tm
    _slice_in_process(win)
    viewer = win._results.viewer
    assert not viewer.travel_chk.isVisibleTo(viewer)              # one fibre stroke: no travel
    assert viewer.resin_chk.isVisibleTo(viewer)
    viewer.mode_cb.setCurrentText("Speed")
    assert not viewer.resin_chk.isVisibleTo(viewer)               # resin is drawn in Feature colours only
    viewer.mode_cb.setCurrentText("Feature")
    ink = [{"x": 0, "y": 0, "z": 1, "layer": 1}, {"x": 5, "y": 0, "z": 1, "layer": 1},
           {"x": 9, "y": 0, "z": 1.5, "layer": 1, "extruding": False}, {"x": 9, "y": 5, "z": 1, "layer": 1}]
    win._results.show_result(win._last_result, extra=tm.from_trajectory(ink, tool=1))
    assert viewer.travel_chk.isVisibleTo(viewer)                  # ink moves between lines
    assert viewer._bar_row.indexOf(viewer.measure_chk) >= 0       # a tool, beside the camera buttons
    assert viewer._show_row.indexOf(viewer.measure_chk) == -1


def test_issue_count_is_the_issue_list_button(app):
    from gui.results_panel import IssuesPanel
    p = IssuesPanel()
    p.set_result({"status": "Pass", "messages": ["✅ All good."]}, notes=("a",), info=("b", "c"))
    assert p.toggle_text() == "3 notes" and "note" not in p.summary_text()
    p.set_result({"status": "Warning", "messages": ["Layer 2 is thin."]}, info=("b",))
    assert p.toggle_text() == "1 issue, 1 note"


# --- C4: every button named, with a tooltip ----------------------------------------------
def test_every_button_has_a_name_and_a_tooltip(win):
    missing = []
    for b in win.findChildren(QtWidgets.QAbstractButton):
        parent = b.parentWidget()
        if isinstance(parent, (QtWidgets.QTabBar, QtWidgets.QLineEdit)) or b.objectName().startswith("qt_"):
            continue                                              # Qt's own scroll and clear buttons
        name = b.text().strip() or b.accessibleName().strip()
        if not name or not b.toolTip().strip():
            missing.append(f"{type(parent).__name__}: {name or '(no name)'}")
    assert missing == []


def test_theme_choices_have_their_own_tooltips(win):
    tips = [a.toolTip() for a in win._theme_actions.values()]
    assert len(set(tips)) == len(tips)


def test_board_uses_the_app_words(editor):
    assert [b.text() for b in editor._mode_btns.buttons()] == ["Simple", "Advanced"]
    assert len(_buttons(editor, "Auto-route connections")) == 2


def test_menu_shortcuts_are_unique(win):
    seen = {}
    stack = [a.menu() for a in win.menuBar().actions()]
    while stack:
        for a in stack.pop().actions():
            if a.menu():
                stack.append(a.menu())
            key = a.shortcut().toString()
            if key:
                assert key not in seen, (key, a.text(), seen.get(key))
                seen[key] = a.text()


# --- C5: one list of saved parts ---------------------------------------------------------
def test_saved_parts_are_one_list(win):
    lib, picker = win._library, win._controls.presets["part"]
    win.set_setting("width", 42.0)
    lib.save_current_as("bracket")
    assert "bracket" in picker.names()
    picker.save_named("plate b")
    assert lib.select("mine:plate b")
    lib.delete_current(confirm=False)
    assert "plate b" not in picker.names()
    assert lib.select("disc-60") and lib.primary.text() == "Use part"


def test_part_presets_live_with_the_librarys_parts(tmp_path):
    from cfrp_app import presets as P
    P.save_copy("part", "bracket", {"shape": "Circle", "width": 42.0}, root=tmp_path)
    assert (tmp_path / "part" / "bracket.cfrpproj").is_file()
    assert [p.name for p in P.user("part", root=tmp_path)] == ["bracket"]
    assert P.get("part", "bracket", root=tmp_path).values["width"] == 42.0
    P.delete("part", "bracket", root=tmp_path)
    assert P.user("part", root=tmp_path) == []


def test_old_part_presets_move_to_the_library(tmp_path):
    from cfrp_app import presets as P
    (tmp_path / "part").mkdir()
    (tmp_path / "part" / "old.json").write_text(json.dumps({"width": 33.0, "_parent": "x"}), encoding="utf-8")
    assert [p.name for p in P.user("part", root=tmp_path)] == ["old"]
    assert (tmp_path / "part" / "old.cfrpproj").is_file() and not (tmp_path / "part" / "old.json").exists()
    assert P.get("part", "old", root=tmp_path).values["width"] == 33.0


# --- C6: Specimens -----------------------------------------------------------------------
def test_specimens_show_seed_and_file_list_only_when_they_apply(app, tmp_path):
    from cfrp_core import ProcessConfig
    from cfrp_core.specimens import SPECIMEN_MACHINE
    from gui.specimens_dialog import SpecimensPage
    page = SpecimensPage(ProcessConfig, lambda: SPECIMEN_MACHINE, root=tmp_path)
    form = page.form
    form.select_template("D7264-FLEX-32")
    form.thickness.setValue(1.6)
    assert not form.randomise.isVisibleTo(page)              # under More options (task 8.7)
    form.set_more_options(True)
    form.randomise.setChecked(False)
    assert not form.seed.isVisibleTo(page)
    form.randomise.setChecked(True)
    assert form.seed.isVisibleTo(page)
    assert page.preview.files.count() == 2 and page.preview.files.isVisibleTo(page)
    form.mix.setChecked(True)
    assert page.preview.files.count() < 2 and not page.preview.files.isVisibleTo(page)


# --- C7: Board tool row ------------------------------------------------------------------
def test_board_tool_row_has_one_place_per_job(editor):
    for text in ("Open…", "Save…", "Undo", "Redo", "Copy", "Paste", "⟲ 90°", "⟳ 90°", "Slice board  ▶"):
        assert _buttons(editor, text) == [], text
    assert len(_buttons(editor, "Rotate 90°")) == 2               # one per mode
    assert {"Open board file…", "Save board file…"} <= set(editor.import_export_actions())
    assert editor.context_actions() == ["Copy", "Paste", "Duplicate", "Rotate 90°", "Delete"]
    assert editor.side_tab_names() == ["Checks", "Layers"]       # Simple: no ink settings tab
    editor.set_advanced(True)
    assert editor.side_tab_names() == ["Checks", "Ink settings", "Layers"]
    assert editor.help_btn.text() == "How to…" and "Tidy" in editor.guide_text()


def test_board_fits_a_1280_wide_screen(win):
    win.show_workspace("board")
    assert win._editor.minimumSizeHint().width() <= 1280


def test_ink_settings_fit_their_panel_without_clipping(win, app):
    # the panel has no sideways scroll bar: wider content lost the Ink picker's buttons (task 7.1)
    win.resize(1280, 800)
    win.show()
    win.show_workspace("board")
    ed = win._editor
    ed.set_advanced(True)
    ed.side_tabs.setCurrentWidget(ed.diw_box)
    for _ in range(10):
        app.processEvents()
    assert ed.diw_box.widget().minimumSizeHint().width() <= ed.diw_box.viewport().width()


@pytest.mark.parametrize("advanced", [False, True])
def test_board_tools_fit_their_panel_without_clipping(win, app, advanced):
    # UX audit 2026-12-07 (task 8.1): 308 px of steps and tools in a 286 px view cut every field's right edge
    win.resize(1280, 800)
    win.show()
    win.show_workspace("board")
    ed = win._editor
    ed.set_advanced(advanced)
    for _ in range(10):
        app.processEvents()
    view = ed.left.parentWidget().parentWidget()
    assert ed.left.currentWidget().minimumSizeHint().width() <= view.viewport().width()
    assert ed.left.width() <= view.viewport().width()


# --- C8: the bar's Slice slices the board; carbon follows the print mode -----------------
def test_bar_slice_slices_the_board(win, monkeypatch):
    called = []
    monkeypatch.setattr(win, "_slice", lambda: called.append(1))
    win.show_workspace("board")
    assert win._bar.primary_mode() == "slice"
    win.slice_now()
    assert called == [1] and win._board is not None and win.workspace() == "preview"


def test_carbon_board_follows_the_print_mode(editor):
    editor.set_print_mode("electronics")
    editor.d_carbon.setChecked(False)
    assert editor.d_carbon.isEnabled() and not editor.diw_config().substrate_conductive
    editor.set_print_mode("structural")
    assert editor.d_carbon.isChecked() and not editor.d_carbon.isEnabled()
    assert editor.diw_config().substrate_conductive
    editor.set_print_mode("electronics")
    assert editor.d_carbon.isEnabled() and not editor.d_carbon.isChecked()   # the user's choice comes back


# --- C9: Test prints workspace -----------------------------------------------------------
def test_specimens_and_calibrate_are_one_test_prints_workspace(win):
    from gui.shell.workspace_bar import WORKSPACES
    assert [k for k, _l, _t in WORKSPACES] == ["prepare", "preview", "board", "tests"]
    win.show_workspace("calibrate")
    assert win.workspace() == "tests" and win._tests.section() == "calibrate"
    win.show_workspace("specimens")
    assert win.workspace() == "tests" and win._tests.section() == "specimens"
    win._tests.show_section("calibrate")
    assert win._tests.current() is win._calibrate
    view = [a for a in win.menuBar().actions() if a.text() == "View"][0].menu()
    keys = {a.text(): a.shortcut().toString() for a in view.actions()}
    assert keys["Test prints"] == "Ctrl+4"
