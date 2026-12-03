"""Editing the board: tools, selection, mouse and keys, undo, copy, routing."""
from __future__ import annotations

import math
from dataclasses import dataclass

from PySide6.QtCore import Qt
from PySide6.QtGui import (
    QCursor,
    QKeySequence,
)
from PySide6.QtWidgets import (
    QApplication,
    QMenu,
)
from shapely.geometry import Point, Polygon

from cfrp_app.history import History
from cfrp_core.diw import (
    BoardDesign,
    Hole,
    Pad,
    Trace,
    Zone,
    footprint,
)
from cfrp_core.diw import edit as ed
from cfrp_core.diw.router import ratsnest as ed_ratsnest

from .common import (
    HINTS,
    TOOLS,
    _next_ref,
)


@dataclass
class _BoardStep:
    """One board step: the design before and after (designs are immutable)."""
    label: str
    editor: object
    old: BoardDesign
    new: BoardDesign

    def do(self, _project) -> None:
        self.editor.show_design(self.new)

    def undo(self, _project) -> None:
        self.editor.show_design(self.old)


class BoardCommands:
    """PcbEditor methods: editing the board: tools, selection, mouse and keys, undo, copy, routing."""

    # ------------------------------------------------------------------
    # Editing
    # ------------------------------------------------------------------
    def set_min_radius(self, r):
        self._min_radius = float(r)

    def commit(self, design: BoardDesign):
        if design == self.design:
            return
        old, self.design = self.design, design
        self._hist.record(_BoardStep("Edit board", self, old, design))
        self._preview = None
        self.redraw()
        self.show_board_size()
        self.show_steps()
        self._diw_states()                          # e.g. crossover settings follow level-2 wires
        self.design_changed.emit(design)

    def use_history(self, history: History) -> None:
        """Keep board steps in `history` (the window's, shared with the settings)."""
        self._hist = history

    def board_step(self, old: BoardDesign, new: BoardDesign) -> _BoardStep:
        """A board step from `old` to `new` (the window joins one to a settings step it followed)."""
        return _BoardStep("Edit board", self, old, new)

    def show_design(self, design: BoardDesign) -> None:
        """Undo / redo of a board step: show `design` without recording it."""
        self.design = design
        self._sel = None
        self._preview = None
        self.redraw()
        self.show_board_size()
        self.show_steps()
        self._show_props()
        self._diw_states()
        self.design_changed.emit(self.design)

    def undo(self):
        """The last step of the history (a board step, or, shared, a settings one)."""
        self._hist.undo(None)

    def redo(self):
        self._hist.redo(None)

    def set_tool(self, key):
        self._tool = key
        self._draft = []
        for b, (k, _, _) in zip(self._tool_btns.buttons(), TOOLS, strict=False):
            b.setChecked(k == key)
        self.hint.setText(HINTS.get(key, ""))
        self.redraw()

    def _set_grid(self, v):
        self.canvas.grid = v
        self.canvas.viewport().update()

    def snap(self, x, y):
        g = self.grid_spin.value()
        return round(x / g) * g, round(y / g) * g

    def _wire_width(self):
        return self.width_spin.value() if self.advanced else self.e_width.currentData()

    # --- selection (several items; the first one is shown in "Selected") -------
    @property
    def _sel(self):
        return self._sels[0] if getattr(self, "_sels", None) else None

    @_sel.setter
    def _sel(self, value):
        self._sels = [value] if value else []

    def _items(self):
        """The selected items that can be moved / rotated / deleted."""
        return [s for s in self._sels if s[0] != "outline"]

    def _vertex_target(self):
        """The outline / wire / zone whose corners have handles, if exactly
        that one thing is selected."""
        if len(self._sels) == 1 and self._sels[0][0] in ("outline", "trace", "zone"):
            return self._sels[0]
        return None

    def _handle_tol(self):
        return max(0.4, 6.0 / max(abs(self.canvas.transform().m11()), 1e-6))

    def _press(self, x, y, button):
        rx, ry = x, y
        x, y = self.snap(x, y)
        d = self.design
        t = self._tool
        mods = QApplication.keyboardModifiers()
        if t == "select":
            vt = self._vertex_target()
            if vt is not None:
                hit = ed.find_vertex(d, rx, ry, self._handle_tol(), [vt])
                if hit is not None:
                    if button == Qt.RightButton:
                        self.commit(ed.delete_vertex(d, *hit))
                        return
                    self._vdrag = hit
                    return
        if button == Qt.RightButton:
            if t == "select" and not self._draft:
                self._context_menu(x, y)
            else:
                self._finish()                        # right-click ends a drawing
            return
        if t == "select":
            got = ed.pick(d, x, y)
            if got is None and Polygon(d.outline).exterior.distance(Point(rx, ry)) <= self._handle_tol():
                got = ("outline", None)
            if mods & Qt.ShiftModifier:
                if got in self._sels:
                    self._sels.remove(got)
                elif got is not None:
                    self._sels.append(got)
            elif got is None:
                self._sels = []
                self._band = (x, y)
            elif got not in self._sels:
                self._sels = [got]
            self._drag_from = (x, y) if got is not None and got[0] != "outline" else None
            self.redraw()
            self._show_props()
        elif t == "place" and self._place_key:
            self._drop(self._place_key, x, y)
        elif t in ("rect", "rrect"):
            self._drag_from = (x, y)
        elif t in ("polygon", "trace", "zone"):
            if self._draft and math.dist(self._draft[-1], (x, y)) < 1e-9:
                return
            self._draft.append((x, y))
            self.redraw(live=True)
        elif t == "hole":
            self.commit(d.model_copy(update=dict(holes=d.holes + (Hole(x=x, y=y, d_mm=self.hole_spin.value()),))))
        elif t == "pad":
            pad = Pad(x=x, y=y, w_mm=self.pad_w.value(), h_mm=self.pad_h.value(), shape=self.pad_shape.currentText(),
                      net=self.net_edit.text().strip())
            self.commit(d.model_copy(update=dict(pads=d.pads + (pad,))))
        elif t == "footprint":
            ref = self.fp_ref.text().strip() or ed.next_ref(d, "U")
            pads = footprint(self.fp_combo.currentText(), x, y, self.fp_angle.value(), ref)
            self.commit(d.model_copy(update=dict(pads=d.pads + tuple(pads))))
            self.fp_ref.setText(_next_ref(ref))

    def _move(self, x, y, held):
        sx, sy = self.snap(x, y)
        self._cursor = (sx, sy)
        self.coord_lbl.setText(f"X {sx:.2f}  Y {sy:.2f} mm")
        if held and getattr(self, "_vdrag", None):
            self._preview = ed.move_vertex(self.design, *self._vdrag, sx, sy)
            self.redraw(live=True)
        elif held and getattr(self, "_band", None):
            self.redraw(live=True)
        elif held and self._tool == "select" and self._items() and self._drag_from:
            dx, dy = sx - self._drag_from[0], sy - self._drag_from[1]
            self._preview = ed.transform_many(self.design, self._items(), dx, dy) if (dx or dy) else None
            self.redraw(live=True)
        elif self._draft or (held and self._tool in ("rect", "rrect")):
            self.redraw(live=True)

    def _release(self, x, y):
        x, y = self.snap(x, y)
        d = self.design
        if getattr(self, "_vdrag", None):
            target, k = self._vdrag
            self._vdrag = None
            self._preview = None
            self.commit(ed.move_vertex(d, target, k, x, y))
            return
        if getattr(self, "_band", None):
            x0, y0 = self._band
            self._band = None
            if abs(x - x0) > 0.5 and abs(y - y0) > 0.5:
                self._sels = ed.select_in_rect(d, x0, y0, x, y)
            self.redraw()
            self._show_props()
            return
        if self._tool in ("rect", "rrect") and self._drag_from:
            x0, y0 = self._drag_from
            self._drag_from = None
            if abs(x - x0) > 1 and abs(y - y0) > 1:
                r = 2.0 * self._min_radius if self._tool == "rrect" else 0.0
                outline = ed.rectangle_outline(abs(x - x0), abs(y - y0), r)
                ox, oy = min(x0, x), min(y0, y)
                self.commit(d.model_copy(update=dict(outline=tuple((px + ox, py + oy) for px, py in outline))))
            self.redraw()
        elif self._tool == "select" and self._items() and self._drag_from:
            dx, dy = x - self._drag_from[0], y - self._drag_from[1]
            self._drag_from = None
            self._preview = None
            if abs(dx) > 1e-9 or abs(dy) > 1e-9:
                self.commit(ed.transform_many(d, self._items(), dx, dy))
            else:
                self.redraw()
            self._show_props()

    def _double(self, x, y):
        """Double-click: finish a polyline, or add a bend to the selected
        wire / zone / outline where its edge was clicked."""
        if self._draft:
            self._finish()
            return
        vt = self._vertex_target()
        if self._tool == "select" and vt is not None:
            seg = ed.find_segment(self.design, x, y, self._handle_tol(), [vt])
            if seg is not None:
                sx, sy = self.snap(x, y)
                self.commit(ed.insert_vertex(self.design, seg[0], seg[1], sx, sy))

    def _key(self, key, mods=None):
        ctrl = mods is not None and bool(mods & Qt.ControlModifier)
        shift = mods is not None and bool(mods & Qt.ShiftModifier)
        if key in (Qt.Key_Return, Qt.Key_Enter):
            self._finish()
        elif key == Qt.Key_Escape:
            self._draft = []
            self._sels = []
            self.set_tool("select")
            self._show_props()
        elif key in (Qt.Key_Delete, Qt.Key_Backspace):
            self.delete_selected()
        elif key == Qt.Key_R and not ctrl:
            self.rotate_selected(-90 if shift else 90)
        elif ctrl and key == Qt.Key_C:
            self.copy_selected()
        elif ctrl and key == Qt.Key_V:
            self.paste()
        elif ctrl and key == Qt.Key_D:
            self.copy_selected()
            self.paste()
        elif ctrl and key == Qt.Key_A:
            b = Polygon(self.design.outline).bounds
            self._sels = ed.select_in_rect(self.design, b[0] - 1, b[1] - 1, b[2] + 1, b[3] + 1)
            self.redraw()
            self._show_props()

    def _finish(self):
        d, pts = self.design, self._draft
        self._draft = []
        if self._tool == "polygon" and len(pts) >= 3:
            if not Polygon(pts).exterior.is_ccw:
                pts = pts[::-1]
            self.commit(d.model_copy(update=dict(outline=tuple(pts))))
        elif self._tool == "trace" and len(pts) >= 2:
            net = self.net_edit.text().strip()
            if not net:
                d, net = ed.auto_net(d, pts)
            level = 2 if getattr(self, "level2_chk", None) is not None and self.level2_chk.isChecked() else 1
            tr = Trace(points=tuple(pts), width_mm=self._wire_width(), net=net, level=level)
            self.commit(d.model_copy(update=dict(traces=d.traces + (tr,))))
        elif self._tool == "zone" and len(pts) >= 3:
            z = Zone(points=tuple(pts), kind=self.zone_kind.currentText(), net=self.net_edit.text().strip())
            self.commit(d.model_copy(update=dict(zones=d.zones + (z,))))
        self.redraw()

    def pick(self, x, y, tol=0.6):
        return ed.pick(self.design, x, y, tol)

    def delete_selected(self):
        items = self._items()
        if not items:
            return
        self._sels = []
        self.commit(ed.delete_many(self.design, items))
        self._show_props()

    def rotate_selected(self, angle):
        items = self._items()
        if not items or all(s[0] == "hole" for s in items):
            return
        self.commit(ed.transform_many(self.design, items, angle_deg=angle))
        self._show_props()

    def duplicate_selected(self):
        self.copy_selected()
        self.paste()

    def _context_menu(self, x, y):
        """Right-click on the board: select what is under the cursor, then
        Copy / Paste / Duplicate / Rotate / Delete."""
        got = ed.pick(self.design, x, y)
        if got is not None and got not in self._sels:
            self._sels = [got]
            self.redraw()
            self._show_props()
        menu = self._build_context_menu()
        menu.exec(QCursor.pos())
        menu.deleteLater()

    def _build_context_menu(self) -> QMenu:
        menu = QMenu(self)
        has = bool(self._items())
        for label, cb, key, on in (("Copy", self.copy_selected, "Ctrl+C", has),
                                   ("Paste", self.paste, "Ctrl+V", bool(self._clipboard)),
                                   ("Duplicate", self.duplicate_selected, "Ctrl+D", has),
                                   ("Rotate 90°", lambda: self.rotate_selected(90), "R", has),
                                   ("Delete", self.delete_selected, "Del", has)):
            a = menu.addAction(label, cb)
            a.setShortcut(QKeySequence(key))          # shown as a hint: the canvas reads the keys
            a.setEnabled(on)
        return menu

    def context_actions(self) -> list[str]:
        """The right-click menu's entries."""
        menu = self._build_context_menu()
        names = [a.text() for a in menu.actions()]
        menu.deleteLater()
        return names

    def copy_selected(self):
        if self._items():
            self._clipboard = ed.copy_items(self.design, self._items())
            self.hint.setText(f"Copied {len(self._items())} item(s) · Ctrl+V pastes")

    def paste(self):
        clip = getattr(self, "_clipboard", None)
        if not clip:
            return
        d, sels = ed.paste_items(self.design, clip)
        self._sels = sels
        self.commit(d)
        self._show_props()

    def auto_route(self):
        """Draw every missing connection (pads with the same net)."""
        from cfrp_core.diw.router import auto_route
        before = len(self.design.traces)
        d, rep = auto_route(self.design, self.diw_config(), width=self._wire_width())
        self.commit(d)
        msg = f"Auto-route: {len(d.traces) - before} wire(s) drawn."
        if rep.get("crossovers"):
            msg += (f" {rep['crossovers']} of them cross another net on level 2 (an insulating bridge is "
                    f"printed under the crossing).")
        if rep["failed"]:
            msg += f" Could not reach: {', '.join(rep['failed'])} (blocked; move parts or route by hand)."
        elif not ed_ratsnest(d):
            msg += " Everything is connected."
        self.hint.setText(msg)
        return rep
