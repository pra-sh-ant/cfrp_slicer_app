"""The smoke slice the built exe runs in CI (remake plan task 6.4), here from source."""
import os
from pathlib import Path

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
pytest.importorskip("PySide6.QtWidgets")

SAMPLE = Path(__file__).resolve().parents[1] / "samples" / "biswindmill.cfrpproj"


def test_smoke_slice_writes_gcode_through_the_worker(tmp_path):
    from gui import smoke
    out = tmp_path / "smoke.gcode"
    assert smoke.run(out) == 0
    text = out.read_text(encoding="utf-8")
    assert text.lstrip().startswith(";") and "\nG1 " in text


def test_smoke_slice_of_the_sample_project(tmp_path):
    from gui import smoke
    out = tmp_path / "sample.gcode"
    assert smoke.run(out, SAMPLE) == 0
    assert "\nG1 " in out.read_text(encoding="utf-8")


def test_a_failed_smoke_slice_says_why(tmp_path):
    from gui import smoke
    out = tmp_path / "none.gcode"
    assert smoke.run(out, tmp_path / "missing.cfrpproj") == 1
    assert not out.exists()
    assert "missing.cfrpproj" in out.with_suffix(".log").read_text(encoding="utf-8")


def test_the_version_is_one_number_and_about_shows_it(tmp_path, monkeypatch):
    import tomllib

    from PySide6.QtCore import QSettings
    from PySide6.QtWidgets import QApplication, QDialog, QLabel

    import cfrp_core
    root = Path(__file__).resolve().parents[1]
    version = tomllib.loads((root / "pyproject.toml").read_text(encoding="utf-8"))["project"]["version"]
    assert cfrp_core.__version__ == version
    QApplication.instance() or QApplication([])
    from gui.main_window import MainWindow
    win = MainWindow(settings=QSettings(str(tmp_path / "s.ini"), QSettings.IniFormat))
    shown = []
    monkeypatch.setattr(QDialog, "exec", lambda dlg: shown.extend(lbl.text() for lbl in dlg.findChildren(QLabel)))
    try:
        win._show_about()
    finally:
        win._timer.stop()
        win._runner.close()
    assert f"Version {version}" in shown


def test_gui_app_takes_the_smoke_slice_argument(tmp_path):
    import subprocess
    import sys
    root = Path(__file__).resolve().parents[1]
    out = tmp_path / "cli.gcode"
    env = dict(os.environ, QT_QPA_PLATFORM="offscreen")
    done = subprocess.run([sys.executable, str(root / "gui_app.py"), "--smoke-slice", str(out), str(SAMPLE)],
                          cwd=tmp_path, env=env, timeout=120)
    assert done.returncode == 0, out.with_suffix(".log").read_text(encoding="utf-8")
    assert "\nG1 " in out.read_text(encoding="utf-8")
