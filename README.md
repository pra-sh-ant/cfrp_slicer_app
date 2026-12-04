# CFRP Slicer Pro

Slicer for continuous carbon-fibre printing with a UV-cured resin, plus direct
ink writing (DIW) of insulation and conductive ink for structural electronics.
Every fibre part is one unbroken stroke that never bends tighter than the tow's
minimum bend radius.

![Preview: the sample structural panel sliced, fibre and ink in the 3D view](docs/images/preview.png)

## Run

Double-click `run.bat`. The first run creates `.venv` (Python 3.12, with `uv`
if installed, otherwise `py -3.12`) and installs `requirements.txt`. After that:

```
.venv\Scripts\python.exe gui_app.py
```

## Use

Four workspaces, in the bar at the top:

| Workspace | What |
|---|---|
| Prepare (Ctrl+1) | The part's settings (Simple, Advanced or Expert) or a part from the Library, beside the 3D view; the Layer stack on the right |
| Preview (Ctrl+2) | The slice in 3D, with the Summary, fibre per layer, the G-code and every issue with its fix |
| Board (Ctrl+3) | The structural circuit: board, holes, parts, wires, checks |
| Test prints (Ctrl+4) | Test specimens to a standard, and calibration coupons |

F5 slices (Auto-slice does it after every change), Esc cancels, Ctrl+E
exports the G-code. Ctrl+K finds any menu action or setting by name;
Ctrl+\ hides the side panels; Help > Keyboard shortcuts lists the rest.

| Prepare | Board | Test prints |
|---|---|---|
| ![Prepare](docs/images/prepare.png) | ![Board](docs/images/board.png) | ![Test prints](docs/images/test_prints.png) |

## Develop

```
uv pip install --python .venv\Scripts\python.exe -r requirements-dev.txt
set QT_QPA_PLATFORM=offscreen
.venv\Scripts\python.exe -m pytest -q
.venv\Scripts\python.exe -m ruff check .
.venv\Scripts\python.exe tools\validation_sweep.py --quick
.venv\Scripts\python.exe tools\multilayer_audit.py --quick
.venv\Scripts\python.exe tools\pcb_audit.py 12
```

Build a Windows executable (`dist\CFRP_Slicer_Pro\`):

```
uv pip install --python .venv\Scripts\python.exe -r packaging\requirements-build.txt
.venv\Scripts\python.exe packaging\build_exe.py --smoke
```

`--smoke` then slices `samples\biswindmill.cfrpproj` with the built exe
(`CFRP_Slicer_Pro.exe --smoke-slice OUT.gcode PROJECT`, no window) and fails
unless it writes G-code; CI does the same and keeps the bundle as a build
artifact. Add `--onefile` for a single file.

The screenshots above come from `tools\readme_screenshots.py` (on a desktop
with OpenGL; it writes `docs\images\`).

## Layout

| Folder | What |
|---|---|
| `src/cfrp_core/` | Slicing library, no UI code: config, path generators, layers, speed planner, G-code, checks, DIW electronics |
| `gui/` | PySide6 desktop app (settings panel, 3D viewer, structural PCB editor) |
| `tests/` | pytest + hypothesis; `tests/golden` holds reference outputs |
| `tools/` | Audits (also run in CI) and the calibration G-code writer |
| `packaging/` | The Windows exe build (PyInstaller spec, `build_exe.py`) |
| `docs/` | How it works (`DEEP_DIVE.md`, `ARCHITECTURE.md`, `SPEC_current.md`), the PCB editor guide, the upgrade plan |

Rules for changing the code are in `CLAUDE.md`; the history is in `CHANGELOG.md`.
