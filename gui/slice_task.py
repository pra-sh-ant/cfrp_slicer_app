"""One slice, as the slicing service's worker process runs it (remake plan
task 3.1): "gui.slice_task:run" with the payload SliceRunner sends.

payload: params (the settings), layup, machine; board = (BoardDesign,
DiwConfig, mode) to slice a structural PCB; view = (max_points, core_mode)
to also prepare what the 3D view draws (toolpath_mesh.prepare, numpy only),
so a large part does not freeze the window while its mesh is built.

Runs without Qt widgets: this module and toolpath_mesh import no Qt.
"""
from __future__ import annotations

from cfrp_core import ConfigError, from_legacy_dict, slice_part


def run(payload: dict, report):
    report("Reading the settings")
    try:
        config = from_legacy_dict(payload["params"], layup=payload.get("layup"))
    except ConfigError:
        raise
    except Exception as exc:                      # shown as before: "Config error: …"
        raise ValueError(f"Config error: {exc}") from None
    board = payload.get("board")
    report("Slicing")
    if board is not None:
        from cfrp_core.board import slice_structural_board
        mode = board[2] if len(board) > 2 else "structural"
        return slice_structural_board(board[0], config, board[1], payload["machine"], mode=mode)
    result = slice_part(config, payload["machine"])
    view = payload.get("view")
    if view is not None:
        report("Building the 3D view")
        result.prepared_view = _prepare(result, *view)
    return result


def _prepare(result, max_points, core_mode):
    """The view's data for a fibre result (None if it cannot be built:
    the viewer then builds it itself)."""
    try:
        from .toolpath_mesh import prepare
        c = result.config
        bead = min(float(c.material.needle_dia_mm), float(c.track_gap_mm))
        return prepare(result.trajectory, bead, float(c.layer_height_mm), max_points, core_mode)
    except Exception:
        return None
