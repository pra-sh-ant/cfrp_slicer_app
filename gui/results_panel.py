"""Right-side results panel: issue list + tabs for 3D view, dashboard and
G-code.
"""
from __future__ import annotations

import re
from dataclasses import dataclass

from PySide6.QtCore import QSize, Qt, Signal
from PySide6.QtGui import QFont, QFontMetrics
from PySide6.QtWidgets import (
    QHBoxLayout,
    QLabel,
    QPlainTextEdit,
    QPushButton,
    QScrollArea,
    QSplitter,
    QStackedWidget,
    QStyle,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from cfrp_core.hints import fix_hint
from cfrp_core.machine import MachineProfile

from .a11y import one_tab_stop
from .design.runtime import repolish, set_tone
from .fibre_chart import FibreChart
from .viewer_gl import ViewerGL

_KIND_ROLE = {"error": "error", "warning": "warn", "info": None, "ok": "ok"}   # notes: body text (blue = links)
# The core's pass line (kept for the golden files), in plain words (UX audit 2026-12-07).
_PLAIN = {"Continuous Flow Verified. Layers are strictly pinned and collision-free.":
          "One continuous stroke, every bend within the radius, no layer collisions."}
# Drawn icons, not font glyphs: some fonts have no ⚠ ✖ ℹ and show a box.
_ICON = {"error": QStyle.SP_MessageBoxCritical, "warning": QStyle.SP_MessageBoxWarning,
         "info": QStyle.SP_MessageBoxInformation, "ok": QStyle.SP_DialogApplyButton}


def layers_in(message: str) -> list[int]:
    """Layer numbers a message names ('layer 12', 'layer(s) [3, 5]')."""
    m = re.search(r"[Ll]ayer\(s\)\s*\[([\d,\s]+)", message)
    if m:
        return [int(x) for x in m.group(1).split(",") if x.strip()]
    return [int(x) for x in re.findall(r"[Ll]ayer\s+(\d+)", message)]


@dataclass(frozen=True)
class Issue:
    kind: str                 # "error", "warning", "info" or "ok"
    text: str
    hint: str = ""            # how to fix it (errors and warnings)
    layer: int | None = None  # the layer "Show on part" goes to
    process: str = ""         # "Fibre" or "Ink" in a build of both (task 5.3c); empty otherwise


class IssuesPanel(QWidget):
    """The Preview header (remake plan task 3.2): the slice's one status
    (Pass / Warning / Fail, or Error), a summary, and the issues below it,
    each that names a layer with a "Show on part" button. While the
    settings differ from the ones sliced, a badge says so, with "Slice
    again"."""

    layer_requested = Signal(int)
    slice_requested = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self._issues: list[Issue] = []
        self._buttons: dict[int, QPushButton] = {}
        self._said = ""
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(2)
        head = QHBoxLayout()
        self._pill = QLabel("")
        self._pill.setObjectName("statusPill")
        self._pill.setAccessibleName("Slice status")
        self._summary = QLabel("No slice yet.")
        self._summary.setWordWrap(True)
        self._stale = QLabel("Settings changed since this slice")
        self._stale.setObjectName("staleBadge")
        self._stale.setToolTip("The view shows the last slice, not the settings as they are now.")
        self._again = QPushButton("Slice again")
        self._again.setToolTip("Slice with the settings as they are now (F5)")
        self._again.clicked.connect(self.slice_again)
        self._toggle = QToolButton()                  # reads "1 issue, 2 notes": the count is the button
        self._toggle.setCheckable(True)
        self._toggle.setArrowType(Qt.DownArrow)
        self._toggle.setToolButtonStyle(Qt.ToolButtonTextBesideIcon)
        self._toggle.setToolTip("Show / hide the issue list")
        self._toggle.setAccessibleName("Issue list")
        self._toggle.toggled.connect(self._show_list)
        head.addWidget(self._pill)
        head.addWidget(self._summary, 1)
        head.addWidget(self._stale)
        head.addWidget(self._again)
        head.addWidget(self._toggle)
        lay.addLayout(head)
        self._scroll = QScrollArea()
        self._scroll.setObjectName("issues")
        self._scroll.setAccessibleName("Issues")
        self._scroll.setAccessibleDescription("What the checks found in this slice, each with Show on part")
        self._scroll.setWidgetResizable(True)
        self._scroll.setMaximumHeight(170)
        self._rows = QWidget()
        self._rows.setObjectName("issueRows")
        self._rows_lay = QVBoxLayout(self._rows)
        self._rows_lay.setContentsMargins(4, 4, 4, 4)
        self._rows_lay.setSpacing(2)
        self._rows_lay.addStretch(1)
        self._scroll.setWidget(self._rows)
        self._scroll.setVisible(False)
        lay.addWidget(self._scroll)
        self._set_pill("")
        self.set_stale(False)

    # --- what it shows ---------------------------------------------------------------
    def issues(self) -> list[Issue]:
        return list(self._issues)

    def show_on_part_rows(self) -> list[int]:
        """Rows with a "Show on part" button."""
        return sorted(self._buttons)

    def show_issue(self, i: int) -> None:
        """"Show on part" for issue `i` (ValueError: it names no layer)."""
        layer = self._issues[i].layer
        if layer is None:
            raise ValueError(f"Issue {i + 1} names no layer to show.")
        self.layer_requested.emit(int(layer))

    def toggle_text(self) -> str:
        return self._toggle.text()

    def announcement(self) -> str:
        """What a screen reader says when the slice comes back (task 3.5)."""
        return self._said

    def summary_text(self) -> str:
        return self._summary.text()

    def is_stale(self) -> bool:
        return not self._stale.isHidden()

    def stale_text(self) -> str:
        return self._stale.text() if self.is_stale() else ""

    def set_stale(self, on: bool) -> None:
        self._stale.setVisible(on)
        self._again.setVisible(on)

    def slice_again(self) -> None:
        self.slice_requested.emit()

    # --- filling it ------------------------------------------------------------------
    def _set_pill(self, status):
        self._pill.setText(status or "—")
        self._pill.setProperty("status", status)          # coloured by the style sheet
        repolish(self._pill)

    def _show_list(self, on):
        self._toggle.setArrowType(Qt.UpArrow if on else Qt.DownArrow)
        self._scroll.setVisible(on)

    def _clear(self):
        self._issues, self._buttons = [], {}
        while self._rows_lay.count() > 1:                 # the stretch at the end stays
            w = self._rows_lay.takeAt(0).widget()
            if w is not None:
                w.deleteLater()

    def _add(self, kind, text, process="", layer=None):
        layers = [layer] if layer is not None else layers_in(text) if kind in ("error", "warning", "info") else []
        hint = fix_hint(text) if kind in ("error", "warning") else ""
        issue = Issue(kind, text, hint, layers[0] if layers else None, process)
        i = len(self._issues)
        self._issues.append(issue)
        row = QWidget()
        row.setObjectName("issueRow")
        h = QHBoxLayout(row)
        h.setContentsMargins(2, 1, 2, 1)
        h.setSpacing(6)
        icon = QLabel()
        icon.setPixmap(self.style().standardIcon(_ICON[kind]).pixmap(16, 16))
        icon.setAccessibleName(kind)
        h.addWidget(icon, 0, Qt.AlignTop)
        if process:
            tag = QLabel(process)                         # which head's issue, in words (task 5.3c)
            tag.setObjectName("processTag")
            tag.setToolTip(f"An issue of the {process.lower()} part of the build")
            h.addWidget(tag, 0, Qt.AlignTop)
        texts = QVBoxLayout()
        texts.setSpacing(0)
        label = QLabel(text)
        label.setWordWrap(True)
        label.setTextInteractionFlags(Qt.TextSelectableByMouse)
        set_tone(label, _KIND_ROLE[kind])
        texts.addWidget(label)
        if hint:
            fix = QLabel(f"How to fix: {hint}")
            fix.setWordWrap(True)
            fix.setTextInteractionFlags(Qt.TextSelectableByMouse)
            set_tone(fix, "muted")
            texts.addWidget(fix)
        h.addLayout(texts, 1)
        if issue.layer is not None:
            btn = QPushButton("Show on part")
            btn.setToolTip(f"Show layer {issue.layer} in the 3D view")
            btn.setAccessibleName(f"Show layer {issue.layer} on the part")
            btn.clicked.connect(lambda _=False, k=i: self.show_issue(k))
            h.addWidget(btn, 0, Qt.AlignTop)
            self._buttons[i] = btn
        self._rows_lay.insertWidget(self._rows_lay.count() - 1, row)

    def set_result(self, validation, notes=(), info=()):
        """`validation` may say, per message, its process ("process": "Fibre" / "Ink") and the
        layer it is on ("layer"; None: the layer the text names), as a build's does."""
        self._clear()
        self.set_stale(False)
        status = validation.get("status", "")
        msgs = list(validation.get("messages", []))
        procs = list(validation.get("process") or [""] * len(msgs))
        lays = list(validation.get("layer") or [None] * len(msgs))
        kind = "error" if status == "Fail" else "warning"
        rows = [(m, pr, ly) for m, pr, ly in zip(msgs, procs, lays, strict=True) if not m.startswith("✅")]
        problems = [m for m, _, _ in rows]
        for m, pr, ly in rows:
            self._add(kind, m, pr, ly)
        for m in list(notes) + list(info):
            self._add("info", m)
        passed = msgs[0].lstrip("✅ ") if msgs else "All checks passed."
        passed = _PLAIN.get(passed, passed)
        if not problems:
            self._add("ok", passed)
        self._set_pill(status)
        n = len(problems)
        first = problems[0] if problems else passed
        more = f"  (+{n - 1} more)" if n > 1 else ""
        self._summary.setText((first[:160] + ("…" if len(first) > 160 else "")) + more)
        self._toggle.setText(_count(n, len(notes) + len(info)))
        self._toggle.setChecked(n > 0)
        self._said = f"Slice finished: {status}" + (f", {self._toggle.text()}" if self._toggle.text() else "")

    def set_error(self, msg):
        self._clear()
        self.set_stale(False)
        self._add("error", msg)
        self._set_pill("Error")
        self._summary.setText(msg.splitlines()[0][:200] if msg else "Error")
        self._toggle.setText(_count(1, 0))
        self._said = f"Slice failed: {msg.splitlines()[0][:200]}" if msg else "Slice failed"
        self._toggle.setChecked(True)

    def clear_status(self):
        self._clear()
        self.set_stale(False)
        self._set_pill("")
        self._summary.setText("No slice yet.")
        self._toggle.setText("")
        self._said = ""


def _count(issues: int, notes: int) -> str:
    """ "1 issue, 2 notes" (empty for none)."""
    parts = [f"{n} {word}{'' if n == 1 else 's'}" for n, word in ((issues, "issue"), (notes, "note")) if n]
    return ", ".join(parts)


class DashboardTab(QScrollArea):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWidgetResizable(True)
        self.setAccessibleName("Dashboard")
        self.setAccessibleDescription("Print time, fibre and resin used, and the slice's notes")
        inner = QWidget()
        self._layout = QVBoxLayout(inner)
        self._layout.setSpacing(8)
        self._layout.setAlignment(Qt.AlignTop)
        self.setWidget(inner)
        self._labels: list[QWidget] = []
        self._rows: list[tuple[str, str]] = []

    def rows(self) -> list[tuple[str, str]]:
        """The summary's rows, top first (name, value; the separator left out)."""
        return [r for r in self._rows if not r[0].startswith("─")]

    def update_stats(self, trajectory: list[dict], gcode: str,
                     constraint_notes, info_notes, print_stats: dict | None = None, extra_rows=()):
        for lbl in self._labels:
            lbl.deleteLater()
        self._labels = []

        if not trajectory:
            lbl = QLabel("No fibre in this print." if extra_rows else "No trajectory.")
            self._layout.addWidget(lbl)
            self._labels.append(lbl)
            for key, val in extra_rows:
                if key.startswith("─"):
                    continue
                w = QLabel(f"<b>{key}</b>   {val}")
                self._layout.addWidget(w)
                self._labels.append(w)
            return

        xs = [p['x'] for p in trajectory]
        ys = [p['y'] for p in trajectory]
        zs = [p['z'] for p in trajectory]
        vs = [p['v'] for p in trajectory]
        layers = max(p.get('layer', 1) for p in trajectory)

        # What a person plans with first (time, fibre, layers, size); the counts last (UX audit 2.2).
        rows = []
        if print_stats:
            t = print_stats.get("print_time_s", 0.0)
            fl = print_stats.get("fiber_length_mm", 0.0)
            fm = print_stats.get("fiber_mass_g", 0.0)
            mins, secs = divmod(int(t), 60)
            hours, mins = divmod(mins, 60)
            if hours:
                time_str = f"{hours}h {mins:02d}m {secs:02d}s"
            elif mins:
                time_str = f"{mins}m {secs:02d}s"
            else:
                time_str = f"{secs}s"
            rows += [
                ("Print time", time_str),
                ("Fibre length", f"{fl / 1000:.2f} m"),
                ("Fibre mass", f"{fm:.1f} g" if fm >= 0.1 else f"{fm * 1000:.0f} mg"),
            ]
            if "coverage" in print_stats:
                rows += [
                    ("Fibre coverage", f"{print_stats['coverage'] * 100:.1f} %  "
                                       f"(worst L{print_stats['worst_layer']}: "
                                       f"{print_stats['worst_coverage'] * 100:.1f} %)"),
                    ("Tow overlap", f"{print_stats['overlap'] * 100:.1f} %"),
                ]
        rows += [
            ("Layers", str(layers)),
            ("Size", f"{max(xs) - min(xs):.1f} x {max(ys) - min(ys):.1f} x {max(zs) - min(zs):.2f} mm"),
        ]
        rows += list(extra_rows)
        rows += [
            ("─" * 20, ""),                                # details: the counts last
            ("X span", f"{min(xs):.1f} – {max(xs):.1f} mm"),
            ("Y span", f"{min(ys):.1f} – {max(ys):.1f} mm"),
            ("Z span", f"{min(zs):.2f} – {max(zs):.2f} mm"),
            ("Speed range", f"{min(vs):.1f} – {max(vs):.1f} mm/s"),
            ("Points", f"{len(trajectory):,}"),
            ("G-code lines", f"{gcode.count(chr(10)):,}"),
        ]

        self._rows = list(rows)
        for key, val in rows:
            if key.startswith("─"):
                sep = QLabel()
                sep.setFixedHeight(1)
                sep.setObjectName("separator")
                self._layout.addWidget(sep)
                self._labels.append(sep)
                continue
            row = QHBoxLayout()
            k = QLabel(f"<b>{key}</b>")
            k.setMinimumWidth(130)
            v = QLabel(val)
            v.setTextInteractionFlags(Qt.TextSelectableByMouse)
            row.addWidget(k)
            row.addWidget(v)
            row.addStretch()
            w = QWidget()
            w.setLayout(row)
            self._layout.addWidget(w)
            self._labels.append(w)

        for note in list(constraint_notes) + list(info_notes):
            lbl = QLabel(f"•  {note}")                  # not ℹ: missing from some fonts (a box)
            lbl.setWordWrap(True)
            lbl.setContentsMargins(4, 4, 4, 4)                # body text: blue is for links
            self._layout.addWidget(lbl)
            self._labels.append(lbl)


def _stl_triangles(geometry, shift):
    """The imported model as the slicer placed it (scale, bed shift)."""
    try:
        import numpy as np

        from cfrp_core.geometry.mesh_slicer import load_stl
        tris = np.asarray(load_stl(geometry.stl_path).triangles, dtype=np.float64) * float(geometry.stl_scale)
        tris[..., 2] -= tris[..., 2].min()
        tris[..., 0] += shift[0]
        tris[..., 1] += shift[1]
        return tris
    except Exception:
        return None


class ViewerTab(QWidget):
    """The 3D viewer (layer range, scrubber and colour modes live inside it)."""

    def __init__(self, machine: MachineProfile, parent=None):
        super().__init__(parent)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        self._viewer = ViewerGL(machine)
        layout.addWidget(self._viewer, stretch=1)

    @property
    def viewer(self):
        return self._viewer

    def update_view(self, trajectory, target_shapes, max_z, config=None, extra=None, shift=(0.0, 0.0),
                    prepared=None, markers=()):
        kw = {}
        if config is not None:
            # The laid bead is about as wide as the needle (never wider than
            # the track spacing); Track Gap is the spacing, not the width.
            bead = min(float(config.material.needle_dia_mm), float(config.track_gap_mm))
            kw = dict(bead_width=bead, bead_height=float(config.layer_height_mm),
                      r_min=float(config.min_radius_mm))
            g = config.geometry
            if g.shape == "STL Import" and g.stl_path:
                kw["part_mesh"] = _stl_triangles(g, shift)
        self._viewer.update_scene(trajectory, target_shapes, max_z, extra=extra, prepared=prepared,
                                  markers=markers, **kw)

    def show_layer(self, layer):
        self._viewer.show_layers(layer)


class GcodeTab(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        layout = QVBoxLayout(self)
        # Shows the text only: File > Export and the bar's Export button write the files
        # (controls audit C1, one place per output).
        self._editor = QPlainTextEdit()
        self._editor.setReadOnly(True)
        self._editor.setAccessibleName("G-code")
        self._editor.setAccessibleDescription("The sliced G-code (read only; export it with Export G-code)")
        self._editor.setFont(QFont("Consolas", 9))
        self._editor.setLineWrapMode(QPlainTextEdit.NoWrap)
        layout.addWidget(self._editor, stretch=1)

        self._gcode = ""
        self._trajectory: list[dict] = []

    def set_gcode(self, gcode: str, layers: int, trajectory: list[dict] | None = None):
        self._gcode = gcode
        self._trajectory = trajectory or []
        self._editor.setPlainText(gcode)

    def has_gcode(self):
        return bool(self._gcode)

    def save_gcode(self):
        from PySide6.QtWidgets import QFileDialog
        if not self._gcode:
            return
        path, _ = QFileDialog.getSaveFileName(
            self, "Save G-code", "CFRP_toolpath.gcode",
            "G-code files (*.gcode);;All files (*)"
        )
        if path:
            with open(path, 'w', encoding='utf-8', newline='\n') as f:
                f.write(self._gcode)

    def save_csv(self):
        import csv

        from PySide6.QtWidgets import QFileDialog
        path, _ = QFileDialog.getSaveFileName(
            self, "Export Trajectory CSV", "CFRP_trajectory.csv",
            "CSV files (*.csv);;All files (*)"
        )
        if not path:
            return
        fields = ["idx", "x", "y", "z", "v", "dist", "e_mult",
                  "layer", "is_transition", "layer_start"]
        with open(path, 'w', encoding='utf-8', newline='') as f:
            w = csv.DictWriter(f, fieldnames=fields, extrasaction='ignore')
            w.writeheader()
            for i, pt in enumerate(self._trajectory):
                w.writerow({
                    "idx": i,
                    "x": round(pt.get("x", 0.0), 4),
                    "y": round(pt.get("y", 0.0), 4),
                    "z": round(pt.get("z", 0.0), 4),
                    "v": round(pt.get("v", 0.0), 4),
                    "dist": round(pt.get("dist", 0.0), 4),
                    "e_mult": round(pt.get("e_mult", 1.0), 4),
                    "layer": pt.get("layer", 1),
                    "is_transition": int(bool(pt.get("is_transition", False))),
                    "layer_start": int(bool(pt.get("layer_start", False))),
                })


class _Segment(QToolButton):
    """A segment of a segmented control. The checked one is drawn bold, so
    its size is measured in bold (else its text is cut off)."""

    def __init__(self, text: str):
        super().__init__()
        self.setText(text)

    def sizeHint(self):
        s = super().sizeHint()
        bold = QFont(self.font())
        bold.setBold(True)
        extra = QFontMetrics(bold).horizontalAdvance(self.text()) - self.fontMetrics().horizontalAdvance(self.text())
        return QSize(s.width() + max(0, extra) + 2, s.height())

    def minimumSizeHint(self):
        return self.sizeHint()


class ResultsPanel(QWidget):
    def __init__(self, machine: MachineProfile, parent=None):
        super().__init__(parent)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(4, 4, 4, 4)
        layout.setSpacing(4)

        self.banner = IssuesPanel()
        layout.addWidget(self.banner)

        self._viewer_tab = ViewerTab(machine)
        self._gcode_tab = GcodeTab()
        self._dash_tab = DashboardTab()
        self.fibre_chart = FibreChart()

        # Details sit beside the 3D view (task 3.3): the part stays in sight
        # while reading the numbers, and no second tab level appears.
        self._side = QWidget()
        self._side.setObjectName("previewSide")
        side = QVBoxLayout(self._side)
        side.setContentsMargins(0, 0, 0, 0)
        side.setSpacing(4)
        seg = QHBoxLayout()
        seg.setSpacing(0)
        self._side_stack = QStackedWidget()
        self._side_buttons: dict[str, QToolButton] = {}
        pages = (("summary", "Summary", self._dash_tab, "The numbers of this slice: length, time, checks"),
                 ("fibre", "Fibre per layer", self.fibre_chart, "How much fibre each layer lays, as a chart"),
                 ("gcode", "G-code", self._gcode_tab, "The G-code text (File > Export writes it)"))
        for i, (key, label, page, tip) in enumerate(pages):
            btn = _Segment(label)
            btn.setToolTip(tip)
            btn.setCheckable(True)
            btn.setAutoExclusive(True)
            btn.setObjectName("segLeft" if i == 0 else "segRight" if i == len(pages) - 1 else "segMid")
            btn.clicked.connect(lambda _c=False, k=key: self.show_side(k))
            seg.addWidget(btn)
            self._side_buttons[key] = btn
            self._side_stack.addWidget(page)
        one_tab_stop(self._side_buttons.values())
        seg.addStretch(1)
        side.addLayout(seg)
        side.addWidget(self._side_stack, 1)
        self._side_keys = [k for k, _l, _p, _t in pages]

        self._preview, self._details = True, True
        self._split = QSplitter(Qt.Horizontal)
        self._split.setChildrenCollapsible(False)
        self._split.addWidget(self._viewer_tab)
        self._split.addWidget(self._side)
        self._split.setStretchFactor(0, 3)
        self._split.setStretchFactor(1, 1)
        self._split.setSizes([700, 320])
        layout.addWidget(self._split, stretch=1)
        self.show_side("summary")
        self.banner.layer_requested.connect(self.show_layer)

    def set_preview_mode(self, on: bool) -> None:
        """Preview shows the details panel beside the 3D view (Summary, Fibre
        per layer, G-code); Prepare shows only the 3D view."""
        self._preview = on
        self._side.setVisible(on and self._details)
        self._split.updateGeometry()          # Qt skips this while the window is not yet shown

    def set_details_shown(self, on: bool) -> None:
        """The details panel in Preview, or the 3D view alone (View > Side panels)."""
        self._details = on
        self._side.setVisible(self._preview and on)

    def details_shown(self) -> bool:
        return self._details

    def split_sizes(self) -> list[int]:
        return self._split.sizes()

    def set_split_sizes(self, sizes) -> None:
        self._split.setSizes([int(s) for s in sizes])

    def side_pages(self) -> list[str]:
        return list(self._side_keys)

    def show_side(self, key: str) -> None:
        i = self._side_keys.index(key)
        self._side_stack.setCurrentIndex(i)
        self._side_buttons[key].setChecked(True)

    def side_page(self) -> str:
        return self._side_keys[self._side_stack.currentIndex()]

    def side_shown(self) -> bool:
        return not self._side.isHidden()

    @property
    def viewer(self):
        return self._viewer_tab.viewer

    @property
    def gcode_tab(self):
        return self._gcode_tab

    def show_layer(self, layer):
        """Show one layer in the 3D view (the details panel stays as it is)."""
        self._viewer_tab.show_layer(layer)

    def show_result(self, result, extra=None, extra_rows=(), extra_notes=(), prepared=None):
        """Show a slice (named so as not to hide QWidget.update, which Qt calls)."""
        self.banner.set_result(result.validation, result.constraint_notes,
                               tuple(result.info) + tuple(extra_notes))
        self._viewer_tab.update_view(result.trajectory, result.target_shapes, result.max_z,
                                     config=result.config, extra=extra,
                                     shift=getattr(result, "bed_shift", (0.0, 0.0)), prepared=prepared,
                                     markers=getattr(result, "markers", ()))
        self._gcode_tab.set_gcode(result.gcode, result.config.layers, trajectory=result.trajectory)
        self.fibre_chart.set_trajectory(result.trajectory)
        self._dash_tab.update_stats(
            result.trajectory, result.gcode,
            result.constraint_notes, result.info,
            print_stats=result.stats, extra_rows=extra_rows,
        )

    def set_error(self, msg: str):
        self.banner.set_error(msg)

    def clear(self):
        self.banner.clear_status()
