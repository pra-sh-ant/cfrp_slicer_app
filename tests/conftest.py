import os
import sys
from pathlib import Path

# Offscreen Qt finds no fonts on Windows unless told where they are; it then
# measures text with fallback metrics, wider than real, and the layout tests
# (a 1280-wide screen) fail. Same as tools/ui_snapshots.py; before Qt starts.
if sys.platform == "win32":
    os.environ.setdefault("QT_QPA_FONTDIR", os.path.join(os.environ.get("WINDIR", r"C:\Windows"), "Fonts"))

# Flat module layout at the project root (app.py, geometry.py, ...) with no
# package/__init__.py there -- make it importable regardless of where pytest
# is invoked from.
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
