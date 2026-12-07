"""Drawing the board design into the scene, and the checks (DRC)."""
from __future__ import annotations

import math

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import (
    QBrush,
    QColor,
    QPainterPath,
    QPen,
    QPolygonF,
)
from PySide6.QtWidgets import (
    QListWidgetItem,
)
from shapely.geometry import Polygon

from cfrp_core.diw import (
    drc,
)
from cfrp_core.diw import edit as ed
from cfrp_core.diw.design import crossovers, pad_shape, trace_shape
from cfrp_core.diw.router import ratsnest as ed_ratsnest

from ..design.runtime import css
from .common import (
    _COL,
    _ohms,
    _refresh_colours,
)


class BoardRender:
    """PcbEditor methods: drawing the board design into the scene, and the checks (DRC)."""

    # ------------------------------------------------------------------
    # Drawing
    # ------------------------------------------------------------------
    def _theme_changed(self, _theme=None):
        _refresh_colours()
        self.canvas.setBackgroundBrush(_COL["bg"])
        self.redraw()

    def redraw(self, live=False):
        self.scene.clear()
        d = self._preview or self.design
        board = QPainterPath()
        board.addPolygon(QPolygonF([QPointF(x, y) for x, y in d.outline]))
        board.closeSubpath()
        self.scene.addPath(board, QPen(_COL["board_edge"], 0), QBrush(_COL["board"]))
        for z in d.zones:
            path = QPainterPath()
            path.addPolygon(QPolygonF([QPointF(x, y) for x, y in z.points]))
            path.closeSubpath()
            self.scene.addPath(path, QPen(_COL[f"zone_{z.kind}"].lighter(150), 0), QBrush(_COL[f"zone_{z.kind}"]))
        for t in d.traces:
            if t.level == 1:
                self._add_geom(trace_shape(t), _COL["trace"])
        for c in crossovers(d):
            self._add_geom(c["geom"], _COL["bridge"])
        for t in d.traces:
            if t.level == 2:
                self._add_geom(trace_shape(t), _COL["trace2"], QPen(_COL["trace2"].darker(140), 0.08))
        for p in d.pads:
            self._add_geom(pad_shape(p), _COL["pad"])
        for h in d.holes:
            r = h.d_mm / 2
            self.scene.addEllipse(QRectF(h.x - r, h.y - r, 2 * r, 2 * r), QPen(_COL["board_edge"], 0),
                                  QBrush(_COL["hole"]))
            if h.fibre == "bolt":            # the laps a wrap lays round it
                rr = r + 1.2
                self.scene.addEllipse(QRectF(h.x - rr, h.y - rr, 2 * rr, 2 * rr), QPen(_COL["hole_bolt"], 0.3))
            elif h.fibre == "drill":         # printed over, drilled after curing
                pen = QPen(_COL["hole_drill"], 0.3)
                self.scene.addLine(h.x - r, h.y - r, h.x + r, h.y + r, pen)
                self.scene.addLine(h.x - r, h.y + r, h.x + r, h.y - r, pen)
        refs = {}
        for p in d.pads:
            ref = ed.part_ref(p.name)
            if ref:
                refs.setdefault(ref, []).append(p)
        for ref, pads in refs.items():
            first = next((p for p in pads if p.name.endswith(".1")), None)
            if first is not None and len(pads) > 1:
                # pin 1: a dot just outside the pad, away from the part's middle
                mx, my = sum(p.x for p in pads) / len(pads), sum(p.y for p in pads) / len(pads)
                vx, vy = first.x - mx, first.y - my
                n = math.hypot(vx, vy) or 1.0
                r = 0.35
                off = max(first.w_mm, first.h_mm) / 2 + 0.6
                cx, cy = first.x + vx / n * off, first.y + vy / n * off
                self.scene.addEllipse(QRectF(cx - r, cy - r, 2 * r, 2 * r), QPen(Qt.NoPen), QBrush(_COL["pin1"]))
            x = max(p.x for p in pads)
            y = max(p.y for p in pads)
            t = self.scene.addSimpleText(ref)
            t.setBrush(QBrush(_COL["label"]))
            t.setScale(0.12)
            t.setTransform(t.transform().scale(1, -1))
            t.setPos(x + 1.0, y + 2.0)
        keep = []
        for sel in self._sels:
            try:
                g = (Polygon(d.outline).exterior.buffer(0.35) if sel[0] == "outline"
                     else ed.geometry(d, sel).buffer(0.25))
            except (IndexError, KeyError):
                continue
            keep.append(sel)
            self._add_geom(g, None, QPen(_COL["sel"], 0.15))
        self._sels = keep
        vt = self._vertex_target()
        if vt is not None:
            r = self._handle_tol() * 0.6
            pts, _ = ed._points(d, vt)
            for px, py in pts:
                self.scene.addRect(QRectF(px - r, py - r, 2 * r, 2 * r), QPen(_COL["sel"], 0.08),
                                   QBrush(_COL["vertex"]))
        if self.show_links.isChecked():
            pen_l = QPen(_COL["link"], 0.12, Qt.DashLine)
            for link in ed_ratsnest(d):
                self.scene.addLine(link["a"][0], link["a"][1], link["b"][0], link["b"][1], pen_l)
        if getattr(self, "_band", None):
            x0, y0 = self._band
            x1, y1 = self._cursor
            self.scene.addRect(QRectF(min(x0, x1), min(y0, y1), abs(x1 - x0), abs(y1 - y0)),
                               QPen(_COL["sel"], 0.1, Qt.DashLine), QBrush(_COL["sel_fill"]))
        pen = QPen(_COL["draft"], 0.12, Qt.DashLine)
        if self._draft:
            pts = self._draft + [self._cursor]
            for a, b in zip(pts[:-1], pts[1:], strict=False):
                self.scene.addLine(a[0], a[1], b[0], b[1], pen)
        if self._tool in ("rect", "rrect") and self._drag_from:
            x0, y0 = self._drag_from
            x1, y1 = self._cursor
            self.scene.addRect(QRectF(min(x0, x1), min(y0, y1), abs(x1 - x0), abs(y1 - y0)), pen)
        if not live:
            self._run_drc()
        b = Polygon(d.outline).bounds
        self.scene.setSceneRect(QRectF(b[0] - 40, b[1] - 40, b[2] - b[0] + 80, b[3] - b[1] + 80))

    def _add_geom(self, geom, color, pen=None):
        for g in getattr(geom, 'geoms', [geom]):
            if g.geom_type != 'Polygon' or g.is_empty:
                continue
            path = QPainterPath()
            path.addPolygon(QPolygonF([QPointF(x, y) for x, y in g.exterior.coords]))
            for ring in g.interiors:
                path.addPolygon(QPolygonF([QPointF(x, y) for x, y in ring.coords]))
            path.setFillRule(Qt.OddEvenFill)
            self.scene.addPath(path, pen or QPen(Qt.NoPen), QBrush(color) if color is not None else QBrush())

    def fit(self):
        b = Polygon(self.design.outline).bounds
        self.canvas.fitInView(QRectF(b[0] - 5, b[1] - 5, b[2] - b[0] + 10, b[3] - b[1] + 10), Qt.KeepAspectRatio)

    def _layers_changed(self):
        if not self.layers_tab.custom():
            self._show_auto_layers()
        self._run_drc()

    def _show_auto_layers(self):
        """The automatic stack (from the counts), greyed, in the Layers tab."""
        from cfrp_core.diw import default_stack
        cfg = self.diw_config()
        self.layers_tab.set_stack(default_stack(cfg, level2=any(t.level == 2 for t in self.design.traces)),
                                  custom=False)

    def _run_drc(self, *_):
        if not hasattr(self, "drc_list"):
            return
        if hasattr(self, "layers_tab") and not self.layers_tab.custom():
            self._show_auto_layers()
        res = drc(self.design, self.diw_config())
        self.last_drc = res
        self._ink_edited()
        self.drc_list.clear()
        d = self.design
        empty = not d.pads and not d.traces and not getattr(d, "zones", ())     # nothing in ink yet: not a warning
        color = css({"Pass": "ok", "Warning": "warn", "Fail": "error"}[res["status"]])
        plain = {"Pass": "All good: nothing touches, everything fits on the board.",
                 "Warning": "Printable, but check the yellow notes below.",
                 "Fail": "Fix the red problems below before printing."}[res["status"]]
        if empty and res["status"] != "Fail":
            color, plain = css("text"), "Add parts and wires (steps 3–4), or load the Example."
        self.drc_status.setText(f"<b style='color:{color}'>{plain}</b><br>{len(self.design.pads)} pads, "
                                f"{len(self.design.traces)} wires, {len(self.design.holes)} holes, "
                                f"{len(res['nets'])} connection(s)")
        if hasattr(self, "e_check"):
            self.e_check.setText(f"<b style='color:{color}'>{plain}</b>")
        for m in res["messages"]:
            if res["status"] == "Pass" or (empty and res["status"] != "Fail"):
                continue
            it = QListWidgetItem("• " + m)
            it.setForeground(QColor(color))
            self.drc_list.addItem(it)
        for n in res.get("notes", ()):
            self.drc_list.addItem(QListWidgetItem("• " + n))      # not ℹ: missing from some fonts; body text
        for t in res["traces"]:
            it = QListWidgetItem(f"• {t['name']}: {t['length_mm']:.1f} mm long, about {_ohms(t['resistance_ohm'])}, "
                                 f"up to {t['capacity_a']:.2g} A" + (" (level 2)" if t.get("level") == 2 else ""))
            self.drc_list.addItem(it)
