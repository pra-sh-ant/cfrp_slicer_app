"""Structural PCB editor: draw a board, add holes, parts and wires, check
them and send the board to the slicer (fibre board + DIW electronics).

Two modes:
  Easy      six numbered steps (board size, holes, drag parts on, draw
            wires, move/rotate, check & print) with plain words; the DIW
            process uses sensible defaults.
  Advanced  every drawing tool, any net names, the full DIW process.

Canvas: wheel zoom · middle-drag (or Space+drag) pan · drag a part from
the list onto the board · click to select, drag to move, R / Shift+R
rotate 90°, Delete removes · Enter / double-click / right-click finishes a
wire or outline · Esc cancels · Ctrl+Z / Ctrl+Y undo / redo.

The editor edits an immutable `cfrp_core.diw.BoardDesign`; every change
makes a new design (cfrp_core.diw.edit) and pushes the old one on the undo
stack; the scene is redrawn from the design.

The package (remake plan task 5.1): `editor` (the widget and its layout),
`canvas`, `palette` (Easy mode and the parts list), `inspector` (Selected),
`ink_settings` and `ink_form` (Ink settings, from `cfrp_app.ink_schema`),
`commands` (editing), `render` (drawing and checks),
`files` (files, generators, slicing); `common` holds the constants.
"""
from .editor import PcbEditor

__all__ = ["PcbEditor"]
