"""Remake plan task 5.1: the board editor is a package of small modules.
`gui/board/` replaces the 1,800-line `gui/pcb_editor.py`: no module over
500 lines, and the editor still offers every method from its mixins."""
from pathlib import Path

import pytest

pytest.importorskip("PySide6")

BOARD = Path(__file__).resolve().parents[1] / "gui" / "board"


def test_no_board_module_is_over_500_lines():
    sizes = {p.name: len(p.read_text(encoding="utf-8").splitlines()) for p in BOARD.glob("*.py")}
    assert {"editor.py", "canvas.py", "palette.py", "inspector.py", "commands.py"} <= set(sizes)
    assert all(n <= 500 for n in sizes.values()), sizes


def test_the_editor_keeps_its_public_methods():
    from gui.board import PcbEditor
    for name in ("make_board", "start_place", "diw_config", "load_diw_config", "print_mode", "set_print_mode",
                 "commit", "undo", "redo", "set_tool", "delete_selected", "rotate_selected", "duplicate_selected",
                 "copy_selected", "paste", "auto_route", "redraw", "fit", "new_design", "load_example",
                 "open_design", "save_design_as", "apply_ink_preset", "import_dxf_dialog", "export_dxf_dialog",
                 "request_slice", "set_advanced", "context_actions", "side_tab_names"):
        assert callable(getattr(PcbEditor, name)), name
    assert not (BOARD.parent / "pcb_editor.py").exists()             # one home for the editor
