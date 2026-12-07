"""Accessibility (remake plan task 6.1): what a screen reader and the keyboard get.

The names are read through Qt's accessibility interface, as a screen reader
reads them: an accessible name set on the control, a label that is its buddy,
or the control's own text all count.
"""
import os

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
QtWidgets = pytest.importorskip("PySide6.QtWidgets")
QtCore = pytest.importorskip("PySide6.QtCore")
QtGui = pytest.importorskip("PySide6.QtGui")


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
    w.deleteLater()
    QtWidgets.QApplication.sendPostedEvents(None, QtCore.QEvent.DeferredDelete)


def _slice(win):
    from cfrp_core import from_legacy_dict, slice_part
    win._on_finished(slice_part(from_legacy_dict(win._controls.get_params(), layup=win._controls.get_layup())))


def _controls(root):
    """Every control Tab can reach, without Qt's own parts of a control (a combo
    box's list, a spin box's line edit, a scroll area's viewport, scroll bars, tab bars)."""
    skip = (QtWidgets.QScrollBar, QtWidgets.QTabBar, QtWidgets.QMenuBar)
    for w in root.findChildren(QtWidgets.QWidget):
        if not w.focusPolicy() & QtCore.Qt.TabFocus or w.objectName().startswith("qt_") or isinstance(w, skip):
            continue
        p = w.parentWidget()
        if isinstance(p, QtWidgets.QAbstractScrollArea) and p.viewport() is w or isinstance(p, QtWidgets.QTabBar):
            continue
        a = w.parentWidget()
        while a is not None and not isinstance(a, QtWidgets.QComboBox):
            a = a.parentWidget()
        if a is None:
            yield w


def _where(w):
    owner = w.parentWidget()
    while owner is not None and not type(owner).__module__.startswith("gui"):
        owner = owner.parentWidget()
    hint = getattr(w, "placeholderText", lambda: "")() or w.toolTip()[:40]
    return f"{type(w).__name__} in {type(owner).__name__} ({hint!r})"


def _full_window(win):
    """The window with as many controls as it gets: Advanced settings, the example
    board in Advanced with a wire selected, and a slice in Preview."""
    win._controls.set_level("expert")
    win._editor.load_example()
    win._editor.set_advanced(True)
    win._editor._sels = [("trace", 0)]
    win._editor._show_props()
    _slice(win)


def test_every_control_has_an_accessible_name_and_description(win):
    from PySide6.QtGui import QAccessible
    _full_window(win)
    no_name, no_desc = [], []
    for w in _controls(win):
        i = QAccessible.queryAccessibleInterface(w)
        if not (i and i.text(QAccessible.Name).strip()):
            no_name.append(_where(w))
        if not (i and i.text(QAccessible.Description).strip()):
            no_desc.append(_where(w))
    assert no_name == [], "\n".join(no_name)
    assert no_desc == [], "\n".join(no_desc)


# --- tab order: every workspace, no trap -----------------------------------------------------
def _pump_until(app, done, timeout):
    import time
    end = time.monotonic() + timeout
    while not done() and time.monotonic() < end:
        app.processEvents()
        time.sleep(0.01)
    return done()


def _choice_rows(root):
    """Rows of exclusive choices (segmented controls, tool palettes): Tab stops on the
    checked one only; the arrow keys move between them."""
    rows = [g.buttons() for g in root.findChildren(QtWidgets.QButtonGroup) if g.exclusive()]
    auto = {}
    for b in root.findChildren(QtWidgets.QAbstractButton):
        if b.autoExclusive() and b.isCheckable() and b.parentWidget() is not None:
            auto.setdefault(id(b.parentWidget()), []).append(b)
    return [r for r in rows + list(auto.values()) if len(r) > 1]


def _tab_cycle(app, start, limit):
    from PySide6.QtTest import QTest
    start.setFocus(QtCore.Qt.TabFocusReason)
    app.processEvents()
    seq = [app.focusWidget()]
    for _ in range(limit):
        f = app.focusWidget()
        QTest.keyClick(f, QtCore.Qt.Key_Tab)
        app.processEvents()
        g = app.focusWidget()
        assert g is not f, f"Tab is stuck in {_where(f)}"
        if g is seq[0]:
            return seq
        seq.append(g)
    raise AssertionError("Tab never came back to where it started")


def test_a_row_of_choices_is_one_tab_stop_on_the_checked_choice(win, app):
    from PySide6.QtTest import QTest
    rows = _choice_rows(win)
    assert len(rows) >= 5
    for row in rows:
        stops = [b for b in row if b.focusPolicy() & QtCore.Qt.TabFocus]
        assert stops == [b for b in row if b.isChecked()] or (not any(b.isChecked() for b in row)
                                                                and stops == row[:1]), [b.text() for b in row]
    win.resize(1400, 900)
    win.show()
    win.activateWindow()
    win.show_workspace("preview")
    bar = win._bar
    assert bar.button("preview").focusPolicy() & QtCore.Qt.TabFocus
    assert not bar.button("prepare").focusPolicy() & QtCore.Qt.TabFocus
    bar.button("preview").setFocus(QtCore.Qt.TabFocusReason)
    app.processEvents()
    assert app.focusWidget() is bar.button("preview")
    QTest.keyClick(bar.button("preview"), QtCore.Qt.Key_Right)   # the arrow keys choose
    assert bar.current() == "board" and win._pages.currentWidget() is win._workspace_pages["board"]


def test_tab_reaches_every_control_in_each_workspace(win, app):
    from gui.shell.workspace_bar import WORKSPACES
    _slice(win)
    win.resize(1600, 1000)
    win.show()
    win.activateWindow()
    off_row = {id(b) for row in _choice_rows(win) for b in row if not b.focusPolicy() & QtCore.Qt.TabFocus}
    for key, _label, _tip in WORKSPACES:
        win.show_workspace(key)
        app.processEvents()
        shown = [c for c in _controls(win) if c.isVisible() and c.isEnabled() and c.focusProxy() is None
                 and id(c) not in off_row]
        seq = _tab_cycle(app, win._bar.button(key), 3 * len(shown) + 20)
        reached = {id(c) for c in seq}
        assert [_where(c) for c in shown if id(c) not in reached] == [], key


def test_no_table_takes_the_tab_key(win):
    _full_window(win)
    views = [v for v in win.findChildren(QtWidgets.QAbstractItemView) if v.tabKeyNavigation()]
    assert [_where(v) for v in views] == []                   # Tab leaves; the arrow keys move between cells


def test_keyboard_only_prepare_slice_export(win, app, tmp_path, monkeypatch):
    """Prepare, Slice and Export G-code with the keyboard alone (no clicks)."""
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QFileDialog
    out = tmp_path / "part.gcode"
    monkeypatch.setattr(QFileDialog, "getSaveFileName", staticmethod(lambda *a, **k: (str(out), "")))
    win.resize(1400, 900)
    win.show()
    win.activateWindow()
    app.processEvents()
    win._last_result = None
    QTest.keyClick(win, QtCore.Qt.Key_1, QtCore.Qt.ControlModifier)
    assert win._bar.current() == "prepare"
    QTest.keyClick(win, QtCore.Qt.Key_F5)
    assert _pump_until(app, lambda: win._last_result is not None, 120)
    assert win._bar.primary_mode() == "export"
    QTest.keyClick(win, QtCore.Qt.Key_E, QtCore.Qt.ControlModifier)
    assert out.read_text(encoding="utf-8").lstrip().startswith(";")


def test_esc_in_the_board_stops_drawing_and_elsewhere_cancels_the_slice(win, app):
    from PySide6.QtTest import QTest
    win.show()
    win.activateWindow()
    win.show_workspace("board")
    ed = win._editor
    ed.set_tool("trace")
    ed._draft = [(1.0, 1.0), (5.0, 1.0)]
    ed.canvas.setFocus()
    app.processEvents()
    QTest.keyClick(ed.canvas, QtCore.Qt.Key_Escape)        # the window's Esc (cancel slice) must not take it
    assert ed._draft == [] and ed._tool == "select"
    win._status_lbl.setText("")
    QTest.keyClick(ed.canvas, QtCore.Qt.Key_Escape)        # nothing to stop in the board: Esc cancels the slice
    assert win._status_lbl.text() == "Cancelled."


# --- command palette and shortcut map (task 6.2) ----------------------------------------------
def _menu_actions(win):
    out, stack = [], [a.menu() for a in win.menuBar().actions()]
    while stack:
        for a in stack.pop().actions():
            if a.menu():
                stack.append(a.menu())
            elif not a.isSeparator():
                out.append(a)
    return out


def test_ctrl_k_opens_the_command_palette_with_every_menu_action(win, app):
    from PySide6.QtTest import QTest
    win.show()
    win.activateWindow()
    app.processEvents()
    QTest.keyClick(win, QtCore.Qt.Key_K, QtCore.Qt.ControlModifier)
    app.processEvents()
    pal = win._palette
    assert pal.isVisible() and app.focusWidget() is pal.query
    listed = {id(c.action) for c in pal.commands() if c.action is not None}
    missing = [a.text() for a in _menu_actions(win) if id(a) not in listed]
    assert missing == []


def test_the_palette_finds_and_runs_an_action(win, app):
    pal = win.open_palette()
    pal.query.setText("view libr")
    assert pal.row_text(0).startswith("View > Library")
    pal.run_current()
    assert not pal.isVisible() and win._left.currentWidget() is win._library


def test_the_palette_goes_to_a_setting(win, app):
    from cfrp_app import schema
    win.show()
    win.activateWindow()
    win.show_workspace("board")
    win._controls.set_level("simple")
    s = next(s for s in schema.SETTINGS if s.level == "expert" and s.shown_for(win._controls.setting("shape"))
             and not s.when and s.kind in ("float", "int"))
    pal = win.open_palette()
    pal.query.setText(s.short)
    row = next(i for i in range(pal.count()) if pal.row_text(i).startswith(f"Setting: {s.short} "))
    pal.run_row(row)
    app.processEvents()
    widget = win._controls._rows[s.key][1]
    assert win._bar.current() == "prepare" and win._left.currentWidget() is win._controls
    assert win._controls._shown[s.key] and app.focusWidget() is widget


def test_the_palette_ranks_word_starts_first():
    from gui.command_palette import Command, rank
    cmds = [Command("Setting: Speed (Kinematics)", lambda: None), Command("File > Export > G-code…", lambda: None),
            Command("Edit > Reset to Defaults", lambda: None)]
    assert [c.text for c in rank("exp g", cmds)] == ["File > Export > G-code…"]
    assert rank("", cmds) == cmds
    assert rank("zzz", cmds) == []


def test_the_palette_finds_a_setting_by_its_old_name(win):
    """Task 8.3: "Pump-Stall Floor" is now "Lowest feeding speed"; the old
    name still finds it."""
    from gui.command_palette import rank
    found = [c.text for c in rank("pump-stall", win._palette_commands())]
    assert found and found[0].startswith("Setting: Lowest feeding speed")


def test_help_lists_every_shortcut(win):
    from PySide6.QtGui import QKeySequence
    dlg = win.shortcut_map()
    rows = dlg.rows()
    keys = {k for k, _does, _where in rows}
    for a in _menu_actions(win):
        k = a.shortcut().toString(QKeySequence.NativeText)
        if k:
            assert k in keys, a.text()
    assert "Ctrl+K" in keys
    assert any(where == "Board drawing" and k.startswith("R") for k, _d, where in rows)


# --- side panels collapse, window state (task 6.3) ---------------------------------------------
def test_ctrl_backslash_lets_the_viewer_fill_the_window(win, app):
    from PySide6.QtTest import QTest
    win.resize(1400, 900)
    win.show()
    win.activateWindow()
    win.show_workspace("prepare")
    app.processEvents()
    QTest.keyClick(win, QtCore.Qt.Key_Backslash, QtCore.Qt.ControlModifier)
    app.processEvents()
    assert win._left.isHidden() and win._stack.isHidden()
    assert win._results.width() >= win._pages.width() - 12           # the viewer fills Prepare
    win.show_workspace("preview")
    app.processEvents()
    assert not win._results.details_shown()
    assert win._results._viewer_tab.width() >= win._pages.width() - 24
    QTest.keyClick(win, QtCore.Qt.Key_Backslash, QtCore.Qt.ControlModifier)
    app.processEvents()
    assert win._results.details_shown()
    win.show_workspace("prepare")
    assert not win._left.isHidden() and not win._stack.isHidden()


def test_going_to_a_setting_opens_the_side_panels(win):
    win.set_side_panels(False)
    win.go_to_setting("track_gap")
    assert not win._left.isHidden() and win._act_panels.isChecked()


def test_the_window_remembers_its_panels_and_splits(win, app):
    import gui.main_window as mw
    win.resize(1400, 900)
    win.show()
    app.processEvents()
    win._prepare_split.setSizes([450, 700, 250])
    want = win._prepare_split.sizes()
    win.set_side_panels(False)
    win.close()                                               # saves the window state
    again = mw.MainWindow()
    again._quiet = True
    try:
        assert not again._act_panels.isChecked() and again._left.isHidden()
        again.set_side_panels(True)
        again.resize(1400, 900)
        again.show()
        app.processEvents()
        assert again._prepare_split.sizes()[0] == want[0]
    finally:
        again._timer.stop()
        again._runner.close()
        again.close()
