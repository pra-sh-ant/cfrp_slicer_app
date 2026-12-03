"""Screenshots of every workspace of the app, rendered offscreen (no window
opens). Used at each checkpoint of docs/PLAN_REMAKE_2026-12.md to compare
the UI before and after a change.

    python tools/ui_snapshots.py OUT_DIR [--slice-wait 25] [--theme dark|light|both]

Writes into OUT_DIR (one sub-folder per theme with --theme both):
    00_first_start.png        Prepare on first start: the Library's empty state
    01_prepare.png            Prepare, Settings, before slicing
    01b_layer_stack.png       Prepare with the Layer Stack open (two groups)
    01c_tables.png            Hold Points and PA Table as tables (Expert)
    02_preview.png            Preview after the default part is sliced
    02b_preview_stale.png     Preview after a setting changed (the stale badge)
    02c_fibre_per_layer.png   Preview's Fibre per layer chart (an 8-layer part)
    03_prepare_library.png    the Library with the D7264 bar selected
    04_specimens.png          the Specimens workspace
    05_board.png              the Board (circuit) editor
    06_calibrate.png          the Calibrate workspace
    07_small_1280x720.png     Prepare in a small window

Settings and profiles go to a temporary folder, so the user's own are not
touched. The OpenGL viewer draws nothing offscreen; judge it on a real
screen. Fonts come from the system font folder (offscreen Qt has none and
would draw every letter as a box).
"""
from __future__ import annotations

import argparse
import os
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("out", type=Path)
    ap.add_argument("--slice-wait", type=float, default=25.0, help="seconds to wait for the slice")
    ap.add_argument("--theme", choices=("dark", "light", "both"), default="dark")
    args = ap.parse_args(argv)
    args.out.mkdir(parents=True, exist_ok=True)

    os.environ["QT_QPA_PLATFORM"] = "offscreen"
    if sys.platform == "win32":
        os.environ.setdefault("QT_QPA_FONTDIR", os.path.join(os.environ.get("WINDIR", r"C:\Windows"), "Fonts"))
    tmp = tempfile.mkdtemp(prefix="cfrp_ui_")
    os.environ["CFRP_PROFILE_DIR"] = os.path.join(tmp, "profiles")
    os.environ["CFRP_PARTS_DIR"] = os.path.join(tmp, "parts")
    sys.path[:0] = [str(ROOT / "src"), str(ROOT)]

    from PySide6.QtCore import QSettings
    from PySide6.QtWidgets import QApplication

    app = QApplication([])
    import gui.main_window as mw
    mw.QSettings = lambda *a: QSettings(os.path.join(tmp, "settings.ini"), QSettings.IniFormat)
    w = mw.MainWindow()
    w._quiet = True
    w.resize(1600, 950)
    w.show()
    themes = ("dark", "light") if args.theme == "both" else (args.theme,)

    def snap(name):
        for theme in themes:
            w.set_theme(theme, save=False)
            for _ in range(20):
                app.processEvents()
            out = args.out / theme if len(themes) > 1 else args.out
            out.mkdir(parents=True, exist_ok=True)
            path = out / f"{name}.png"
            w.grab().save(str(path))
            print(path)

    snap("00_first_start")
    w.show_workspace("prepare")
    w._left.setCurrentWidget(w._controls)
    snap("01_prepare")
    c = w._controls
    c.set_setting("layers", 20)
    c.set_setting("height_ranges", "0-1: solid, edge 2; 1-4: serpentine, layup 45/-45")
    w._stack.set_open(True)
    w._stack.select(1)
    snap("01b_layer_stack")
    w._stack.set_open(False)
    c.set_setting("height_ranges", "")
    c.set_setting("layers", 1)
    level = c.level()
    c.set_level("expert")
    c.set_setting("hold_points", "40: 20 s; 80: 30 s, cut")
    c.set_setting("pa_table", "5:1.0, 10:3.0")
    for sec in c._sections:
        if sec.title == "Holds & Pauses":
            sec.set_open(True)
    app.processEvents()
    c._scroll.ensureWidgetVisible(c._rows["hold_points"][1], 0, 200)
    snap("01c_tables")
    c.set_setting("hold_points", "")
    c.set_setting("pa_table", "")
    c.set_level(level)
    w.slice_now()
    end = time.time() + args.slice_wait
    while time.time() < end:
        app.processEvents()
        time.sleep(0.05)
    snap("02_preview")
    gap = c.setting("track_gap")
    c.set_setting("track_gap", gap + 0.1)
    snap("02b_preview_stale")
    c.set_setting("track_gap", gap)
    layers = c.setting("layers")
    c.set_setting("layers", 8)
    w.slice_now()
    end = time.time() + args.slice_wait
    while time.time() < end and w._runner.busy():
        app.processEvents()
        time.sleep(0.05)
    for _ in range(20):
        app.processEvents()
    w._results.show_side("fibre")
    snap("02c_fibre_per_layer")
    w._results.show_side("summary")
    c.set_setting("layers", layers)
    w.show_library()
    w._library.select("D7264-FLEX-32")
    snap("03_prepare_library")
    w.show_workspace("specimens")
    snap("04_specimens")
    w.show_workspace("board")
    snap("05_board")
    w.show_workspace("calibrate")
    snap("06_calibrate")
    w.resize(1280, 720)
    w.show_workspace("prepare")
    w._left.setCurrentIndex(0)
    snap("07_small_1280x720")
    w._timer.stop()
    return 0


if __name__ == "__main__":
    sys.exit(main())
