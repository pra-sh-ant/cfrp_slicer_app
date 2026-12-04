"""The README's screenshots (docs/images/), with the 3D view drawn.

    python tools/readme_screenshots.py [OUT_DIR] [--theme dark|light] [--width 1200]

Unlike tools/ui_snapshots.py this uses the real window system, so OpenGL
draws; the window is kept off the screen (nothing appears) and settings and
profiles go to a temporary folder. Needs a desktop session with OpenGL:
run it on a workstation, not in CI. Writes:
    prepare.png      Prepare: the sample project's settings
    preview.png      Preview: the sample sliced, in the 3D view
    board.png        Board: the example circuit
    test_prints.png  Test prints: the specimen library
"""
from __future__ import annotations

import argparse
import os
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SAMPLE = ROOT / "samples" / "biswindmill.cfrpproj"


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("out", type=Path, nargs="?", default=ROOT / "docs" / "images")
    ap.add_argument("--theme", choices=("dark", "light"), default="dark")
    ap.add_argument("--width", type=int, default=1200, help="width of the saved images in pixels")
    ap.add_argument("--slice-wait", type=float, default=120.0, help="most seconds to wait for the slice")
    args = ap.parse_args(argv)
    args.out.mkdir(parents=True, exist_ok=True)

    os.environ.pop("QT_QPA_PLATFORM", None)          # the real platform: OpenGL draws
    tmp = tempfile.mkdtemp(prefix="cfrp_readme_")
    os.environ["CFRP_PROFILE_DIR"] = os.path.join(tmp, "profiles")
    os.environ["CFRP_PARTS_DIR"] = os.path.join(tmp, "parts")
    sys.path[:0] = [str(ROOT / "src"), str(ROOT)]

    from PySide6.QtCore import QSettings, Qt
    from PySide6.QtWidgets import QApplication

    app = QApplication([])
    from gui.main_window import MainWindow
    w = MainWindow(settings=QSettings(os.path.join(tmp, "settings.ini"), QSettings.IniFormat))
    w._quiet = True
    w._act_auto.setChecked(False)
    w.setAttribute(Qt.WA_DontShowOnScreen, True)
    w.resize(1600, 1000)
    w.show()
    w.set_theme(args.theme, save=False)

    def pump(seconds=0.5):
        end = time.monotonic() + seconds
        while time.monotonic() < end:
            app.processEvents()
            time.sleep(0.02)

    def snap(name):
        pump()
        img = w.grab().toImage()
        if img.width() > args.width:
            img = img.scaledToWidth(args.width, Qt.SmoothTransformation)
        path = args.out / f"{name}.png"
        img.save(str(path))
        print(path)

    try:
        w._load_from_path(str(SAMPLE))
        w.show_workspace("prepare")
        w._left.setCurrentWidget(w._controls)
        snap("prepare")
        w._last_result = None
        w._slice()
        end = time.monotonic() + args.slice_wait
        while w._last_result is None and time.monotonic() < end:
            pump(0.1)
        if w._last_result is None:
            print("The slice did not finish; no preview.png", file=sys.stderr)
            return 1
        w.show_workspace("preview")
        pump(2.0)                                     # the viewer builds its meshes
        snap("preview")
        w._editor.load_example()
        w.show_workspace("board")
        pump()
        w._editor.fit()                               # the board fills its canvas
        snap("board")
        w.show_workspace("specimens")
        snap("test_prints")
        return 0
    finally:
        w._timer.stop()
        w._runner.close()


if __name__ == "__main__":
    sys.exit(main())
