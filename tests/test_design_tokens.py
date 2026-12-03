"""Design system (remake plan, Phase 1 tasks 1.1 and 1.2): token contrast in
both themes, no colour literal outside gui/design, controls at least 24 px
high, check boxes visible when unchecked, theme switch without a restart."""
import os
import re
from pathlib import Path

import pytest

from gui.design.tokens import CONTROL_MIN_H, DARK, LIGHT, THEMES, contrast, failing_pairs, rgba

ROOT = Path(__file__).resolve().parents[1]


@pytest.mark.parametrize("theme", [DARK, LIGHT], ids=lambda t: t.name)
def test_every_declared_pair_meets_wcag_aa(theme):
    assert failing_pairs(theme) == []


def test_both_themes_fill_every_role_with_a_colour():
    assert DARK.roles().keys() == LIGHT.roles().keys()
    for theme in THEMES.values():
        for role, value in theme.roles().items():
            rgba(value)                                 # raises on a bad colour
            assert value == value.lower(), role


def test_contrast_matches_known_values():
    assert contrast("#ffffff", "#000000") == pytest.approx(21.0)
    assert contrast("#5b8def", "#ffffff") == pytest.approx(3.2, abs=0.05)    # the old primary button


_LITERAL = re.compile(r"""["']#[0-9a-fA-F]{3,8}["']|QColor\(\s*\d|Qt\.(?:white|black|gray|red|green|blue|yellow)\b""")


def test_no_colour_literal_outside_the_design_package():
    found = []
    for path in sorted((ROOT / "gui").rglob("*.py")):
        if "design" in path.relative_to(ROOT / "gui").parts:
            continue
        for n, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
            if _LITERAL.search(line):
                found.append(f"{path.relative_to(ROOT)}:{n}: {line.strip()}")
    assert found == [], "use a role from gui/design/tokens.py:\n" + "\n".join(found)


def test_style_sheet_uses_existing_icons_and_no_unfilled_fields():
    from gui.design.style import ICON_DIR, stylesheet
    for theme in THEMES.values():
        qss = stylesheet(theme)
        assert "{t." not in qss and "%(" not in qss
        for name in re.findall(r"url\(([^)]+)\)", qss):
            assert Path(name).is_file(), name
    assert {"check.svg", "dot.svg", "dash.svg"} <= {p.name for p in ICON_DIR.iterdir()}


# --- in Qt ---------------------------------------------------------------------------

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
QtWidgets = pytest.importorskip("PySide6.QtWidgets")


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
    w.set_theme("dark", save=False)


@pytest.mark.parametrize("name", ["dark", "light"])
def test_unchecked_check_box_shows_its_box(app, name):
    from PySide6.QtGui import QColor

    from gui.design.runtime import manager
    manager().set_choice(name, save=False)
    try:
        box = QtWidgets.QCheckBox("Strict bend radius")
        box.resize(box.sizeHint())
        img = box.grab().toImage()
        bg = QColor(THEMES[name].bg)
        # the indicator outline: a pixel at the left, mid-height, differs clearly from the background
        y_mid = img.height() // 2
        most = max(abs(img.pixelColor(x, y_mid).lightness() - bg.lightness()) for x in range(0, 6))
        assert most > 40, f"{name}: unchecked indicator is invisible"
    finally:
        manager().set_choice("dark", save=False)


def test_visible_controls_are_at_least_24_px_high(win):
    win.show()
    QtWidgets.QApplication.processEvents()
    small = []
    kinds = (QtWidgets.QPushButton, QtWidgets.QComboBox, QtWidgets.QAbstractSpinBox, QtWidgets.QLineEdit,
             QtWidgets.QCheckBox)
    for w in win.findChildren(QtWidgets.QWidget):
        inner = isinstance(w.parentWidget(), (QtWidgets.QAbstractSpinBox, QtWidgets.QComboBox))   # their own editor
        if isinstance(w, kinds) and not inner and w.isVisibleTo(win) and w.height() < CONTROL_MIN_H:
            name = w.objectName() or (w.text() if hasattr(w, "text") else "")
            small.append(f"{type(w).__name__} {name!r}: {w.height()} px")
    win.hide()
    assert small == []


def test_theme_switches_at_once_and_is_remembered(win, app):
    from gui.design.runtime import manager
    win.set_theme("light")
    assert manager().theme is LIGHT and LIGHT.bg in app.styleSheet()
    assert win._theme_actions["light"].isChecked() and not win._theme_actions["dark"].isChecked()
    assert win._settings.value("view/theme") == "light"
    assert manager().load(win._settings) == "light"
    win.set_theme("dark")
    assert manager().theme is DARK and DARK.bg in app.styleSheet()
