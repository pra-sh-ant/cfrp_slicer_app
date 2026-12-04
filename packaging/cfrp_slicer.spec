# -*- mode: python ; coding: utf-8 -*-
"""PyInstaller spec for CFRP Slicer Pro (run through packaging/build_exe.py).

Output: dist/CFRP_Slicer_Pro/CFRP_Slicer_Pro.exe (one-folder bundle), or
dist/CFRP_Slicer_Pro.exe with CFRP_ONEFILE=1 (build_exe.py --onefile).
"""
import os
from pathlib import Path

ROOT = Path(SPECPATH).parent  # noqa: F821 (SPECPATH: injected by PyInstaller; this file is in packaging/)
ONEFILE = os.environ.get("CFRP_ONEFILE") == "1"

a = Analysis(  # noqa: F821
    [str(ROOT / 'gui_app.py')],
    pathex=[str(ROOT / 'src'), str(ROOT)],
    binaries=[],
    datas=[
        # cfrp_core with its data files (machine profiles, specimen templates)
        (str(ROOT / 'src' / 'cfrp_core'), 'cfrp_core'),
        # application layer (settings schema, project, history, built-in presets)
        (str(ROOT / 'src' / 'cfrp_app'), 'cfrp_app'),
        # GUI package (with the theme's icons)
        (str(ROOT / 'gui'), 'gui'),
    ],
    hiddenimports=[
        'gui.slice_task',          # the slicing worker imports it by name (cfrp_app.jobs)
        'gui.smoke',               # --smoke-slice (CI runs it on the built exe)
        # PySide6 plugins that PyInstaller sometimes misses
        'PySide6.QtOpenGL',
        'PySide6.QtOpenGLWidgets',
        'PySide6.QtPrintSupport',
        'PySide6.QtSvg',
        # pyqtgraph OpenGL backend
        'pyqtgraph.opengl',
        'OpenGL',
        'OpenGL.GL',
        'OpenGL.arrays.numpymodule',
        # shapely / numpy internals
        'shapely',
        'shapely.geometry',
        'numpy',
    ],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=['matplotlib', 'pandas', 'IPython', 'notebook'],
    noarchive=False,
)

pyz = PYZ(a.pure)  # noqa: F821

if ONEFILE:
    exe = EXE(  # noqa: F821
        pyz, a.scripts, a.binaries, a.datas, [],
        name='CFRP_Slicer_Pro',
        debug=False,
        bootloader_ignore_signals=False,
        strip=False,
        upx=True,
        console=False,
        disable_windowed_traceback=False,
        icon=None,
    )
else:
    exe = EXE(  # noqa: F821
        pyz,
        a.scripts,
        [],
        exclude_binaries=True,
        name='CFRP_Slicer_Pro',
        debug=False,
        bootloader_ignore_signals=False,
        strip=False,
        upx=True,
        console=False,          # no console window
        disable_windowed_traceback=False,
        argv_emulation=False,
        target_arch=None,
        codesign_identity=None,
        entitlements_file=None,
        icon=None,              # replace with path to a .ico to add an icon
    )
    coll = COLLECT(  # noqa: F821
        exe,
        a.binaries,
        a.datas,
        strip=False,
        upx=True,
        upx_exclude=[],
        name='CFRP_Slicer_Pro',
    )
