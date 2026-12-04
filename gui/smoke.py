"""Smoke slice (remake plan task 6.4): `CFRP_Slicer_Pro.exe --smoke-slice OUT [PROJECT]`.

Builds the main window (not shown), opens PROJECT if given (else the
default part), slices it in the slicing worker process as the app does, and
writes the G-code to OUT. Exit code 0 when that worked; otherwise 1 and
OUT.log says why. CI runs it on the built exe, so a missing module, data
file or a worker that cannot start in the frozen app fails the build.
Message boxes become lines of the log, so nothing waits for a click.
"""
from __future__ import annotations

import tempfile
import time
import traceback
from pathlib import Path

from PySide6.QtCore import QSettings
from PySide6.QtWidgets import QApplication, QMessageBox

TIMEOUT_S = 300


def run(out, project=None, timeout: float = TIMEOUT_S) -> int:
    out = Path(out)
    log = out.with_suffix(".log")
    notes: list[str] = []
    app = QApplication.instance() or QApplication(["CFRP_Slicer_Pro", "--smoke-slice"])
    boxes = {name: getattr(QMessageBox, name) for name in ("critical", "warning", "information", "question")}

    def note(name):
        def box(_parent, title, text, *_a, **_k):
            notes.append(f"{name}: {title}: {text}")
            return QMessageBox.No if name == "question" else QMessageBox.Ok
        return staticmethod(box)

    for name in boxes:
        setattr(QMessageBox, name, note(name))
    win = None
    try:
        if project is not None and not Path(project).is_file():
            raise FileNotFoundError(f"No project file {project}")
        from .main_window import MainWindow
        settings = QSettings(str(Path(tempfile.mkdtemp()) / "smoke.ini"), QSettings.IniFormat)
        win = MainWindow(settings=settings)
        win._quiet = True
        win._act_auto.setChecked(False)
        if project is not None:
            win._load_from_path(str(project))
        failed: list[str] = []
        win._runner.failed.connect(failed.append)
        win._last_result = None
        win._slice()
        end = time.monotonic() + timeout
        while win._last_result is None and not failed and time.monotonic() < end:
            app.processEvents()
            time.sleep(0.02)
        if failed:
            raise RuntimeError(f"The slice failed: {failed[0]}")
        if win._last_result is None:
            raise TimeoutError(f"No slice after {timeout:.0f} s")
        gcode = win._last_result.gcode
        if "\nG1 " not in gcode:
            raise RuntimeError("The G-code has no moves")
        out.write_text(gcode, encoding="utf-8", newline="\n")
        log.write_text("\n".join(notes + [f"Wrote {out} ({len(gcode.splitlines())} lines)"]) + "\n",
                       encoding="utf-8")
        return 0
    except Exception:
        log.write_text("\n".join(notes + [traceback.format_exc()]), encoding="utf-8")
        return 1
    finally:
        for name, fn in boxes.items():
            setattr(QMessageBox, name, fn)
        if win is not None:
            win._timer.stop()
            win._runner.close()
            win.deleteLater()


__all__ = ["run"]
