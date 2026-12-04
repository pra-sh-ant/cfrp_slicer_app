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
