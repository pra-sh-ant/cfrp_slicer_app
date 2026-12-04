"""CFRP Slicer Pro -- PySide6 desktop application.

Run with run.bat, or:
    .venv\\Scripts\\python.exe gui_app.py

    gui_app.py --smoke-slice OUT.gcode [PROJECT.cfrpproj]
        slice without showing the window and write the G-code; exit code 0
        when it worked, else OUT.log says why (CI runs this on the built exe).
"""
import sys
from pathlib import Path

# cfrp_core lives in src/; no install needed to run from the source folder.
sys.path.insert(0, str(Path(__file__).resolve().parent / "src"))

from PySide6.QtWidgets import QApplication  # noqa: E402

from gui.main_window import MainWindow  # noqa: E402


def main():
    if "--smoke-slice" in sys.argv:
        from gui import smoke
        args = sys.argv[sys.argv.index("--smoke-slice") + 1:]
        if not args:
            sys.exit("usage: --smoke-slice OUT.gcode [PROJECT.cfrpproj]")
        sys.exit(smoke.run(args[0], args[1] if len(args) > 1 else None))
    app = QApplication(sys.argv)
    app.setApplicationName("CFRP Slicer Pro")
    app.setOrganizationName("CFRP Lab")

    win = MainWindow()
    win.show()

    sys.exit(app.exec())


if __name__ == "__main__":
    import multiprocessing
    multiprocessing.freeze_support()     # the built exe: let the slicing worker process start
    main()
