"""Left-side controls panel: all slicing parameters as Qt widgets.

Emits `params_changed` whenever any value changes. Callers read
`get_params()` to get the current flat dict (same keys as the legacy
sidebar output) and `get_layup()` for the parsed layup list.

Every setting is one keyed row in a collapsible section. Rows that belong
to another kind of part (shell sizes on a flat plate, say) are hidden; rows
that do not apply to the current setup are greyed out with the reason as
tooltip, and patterns that do not apply are greyed in the Infill
drop-down; the rules come from `cfrp_core.capabilities`, not from this
file. The sections follow the saved profiles: "Fibre & Resin" + "Speed"
are the material profile, "Machine" the machine profile.
"""
from __future__ import annotations

import math

from PySide6.QtCore import QPointF, Qt, QTimer, Signal
from PySide6.QtGui import QIcon, QPainter, QPixmap, QPolygonF
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDoubleSpinBox,
    QFileDialog,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QSpinBox,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from cfrp_app.schema import (
    BLADE_HUB,
    CUSTOM,
    FLAT,
    INFILL_OPTIONS,
    LAMINATES,
    MUSHROOM,
    ROOT_SHAPES,
    SKIN_OPTIONS,
    STL,
)
from cfrp_core.capabilities import field_states, first_enabled, infill_states
from cfrp_core.config import BLADE, HUB, REVOLVE_SHAPES, SHAPES, SPECIALTY_SHAPES

from .design.runtime import color as theme_color
from .design.runtime import set_problem
from .settings_help import HELP

_FLAT_SPECIALTY = SPECIALTY_SHAPES - REVOLVE_SHAPES  # just Mushroom now

# Shape groups (which shapes a row is shown for) and choice lists: cfrp_app.schema.


def _spin(min_v, max_v, step, value, decimals=2, suffix=""):
    w = QDoubleSpinBox()
    w.setRange(min_v, max_v)
    w.setSingleStep(step)
    w.setDecimals(decimals)
    w.setValue(value)
    w.setMinimumWidth(86)
    w.setKeyboardTracking(False)
    if suffix:
        w.setSuffix(f" {suffix}")
    return w


def _ispin(min_v, max_v, value, suffix=""):
    w = QSpinBox()
    w.setRange(min_v, max_v)
    w.setValue(value)
    w.setMinimumWidth(86)
    w.setKeyboardTracking(False)
    if suffix:
        w.setSuffix(f" {suffix}")
    return w


def _caution_icon(size=14):
    """Small amber warning triangle for patterns that will raise warnings."""
    pm = QPixmap(size, size)
    pm.fill(Qt.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.Antialiasing)
    p.setBrush(theme_color("warn"))
    p.setPen(Qt.NoPen)
    p.drawPolygon(QPolygonF([QPointF(size / 2, 1), QPointF(size - 1, size - 1), QPointF(1, size - 1)]))
    p.setPen(theme_color("on_warn"))
    f = p.font()
    f.setBold(True)
    f.setPixelSize(int(size * 0.7))
    p.setFont(f)
    p.drawText(pm.rect().adjusted(0, 2, 0, 0), Qt.AlignCenter, "!")
    p.end()
    return QIcon(pm)


class _Section(QWidget):
    """Collapsible settings section: a header button and a form body."""

    def __init__(self, title, parent=None):
        super().__init__(parent)
        self.title = title
        self._header = QToolButton()
        self._header.setObjectName("sectionHeader")
        self._header.setCheckable(True)
        self._header.setChecked(True)
        self._header.setToolButtonStyle(Qt.ToolButtonTextBesideIcon)
        self._header.setArrowType(Qt.DownArrow)
        self._header.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self._header.toggled.connect(self._toggle)
        self.body = QWidget()
        self.body.setObjectName("sectionBody")
        self.form = QFormLayout(self.body)
        self.form.setLabelAlignment(Qt.AlignRight | Qt.AlignVCenter)
        self.form.setContentsMargins(8, 4, 8, 8)
        self.form.setHorizontalSpacing(10)
        self.form.setVerticalSpacing(5)
        self.form.setFieldGrowthPolicy(QFormLayout.AllNonFixedFieldsGrow)
        self.form.setRowWrapPolicy(QFormLayout.DontWrapRows)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(0)
        lay.addWidget(self._header)
        lay.addWidget(self.body)
        self.set_unused(0)

    def _toggle(self, open_):
        self._header.setArrowType(Qt.DownArrow if open_ else Qt.RightArrow)
        self.body.setVisible(open_)

    def set_open(self, open_):
        self._header.setChecked(open_)

    def is_open(self):
        return self._header.isChecked()

    def set_unused(self, n):
        self._header.setText(self.title.replace("&", "&&") + (f"   ·  {n} not used here" if n else ""))


class ControlsPanel(QWidget):
    params_changed = Signal()
    open_editor_requested = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self._rows: dict[str, tuple[QLabel, QWidget, _Section]] = {}
        self._shapes: dict[str, frozenset | None] = {}        # key -> shapes the row is shown for
        self._show_when: dict[str, object] = {}               # key -> predicate(raw params) -> bool
        self._sections: list[_Section] = []
        self._custom: dict = {}
        self._updating = False
        self._search_text = ""
        self._caution = _caution_icon()

        self._search = QLineEdit()
        self._search.setPlaceholderText("Search settings…")
        self._search.setClearButtonEnabled(True)
        self._search.setObjectName("settingsSearch")
        self._search.textChanged.connect(self._filter)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self._scroll = scroll
        self._problems: dict[str, str] = {}    # key -> tooltip before the problem was marked

        inner = QWidget()
        inner.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        self._vbox = QVBoxLayout(inner)
        self._vbox.setSpacing(6)
        self._vbox.setContentsMargins(4, 4, 4, 4)

        self._build_part()
        self._build_fibre_path()
        self._build_skins()
        self._build_fibre_resin()
        self._build_speed()
        self._build_layer_changes()
        self._build_holds()
        self._build_machine()

        self._vbox.addStretch()
        scroll.setWidget(inner)

        # Settings undo: a snapshot of every widget once changes pause.
        self._history: list[dict] = []
        self._future: list[dict] = []
        self._restoring = False
        self._hist_timer = QTimer(self)
        self._hist_timer.setSingleShot(True)
        self._hist_timer.setInterval(600)
        self._hist_timer.timeout.connect(self._record)

        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(4)
        outer.addWidget(self._search)
        outer.addWidget(scroll)

        self._update_shape_visibility()
        self._last = self.snapshot()
        # What Reset to Defaults restores: every setting as the panel starts.
        self._defaults = dict(self.get_params(), layup_seq=self.layup_edit.text(),
                              bed_x=self.bed_x_spin.value(), bed_y=self.bed_y_spin.value(),
                              z_max=self.z_max_spin.value(), bed_margin=self.margin_spin.value())

    # ------------------------------------------------------------------
    # Settings undo / redo
    # ------------------------------------------------------------------
    def snapshot(self) -> dict:
        """Every setting as its widget shows it (restore() puts it back)."""
        snap = {}
        for key, (_lbl, w, _sec) in self._rows.items():
            if isinstance(w, QCheckBox):
                snap[key] = w.isChecked()
            elif isinstance(w, QComboBox):
                snap[key] = w.currentText()
            elif isinstance(w, QLineEdit):
                snap[key] = w.text()
            elif isinstance(w, (QSpinBox, QDoubleSpinBox)):
                snap[key] = w.value()
        snap["_custom"] = {k: list(v) for k, v in self._custom.items()}
        return snap

    def restore(self, snap: dict) -> None:
        for key, (_lbl, w, _sec) in self._rows.items():
            if key not in snap:
                continue
            w.blockSignals(True)
            try:
                if isinstance(w, QCheckBox):
                    w.setChecked(bool(snap[key]))
                elif isinstance(w, QComboBox):
                    w.setCurrentText(str(snap[key]))
                elif isinstance(w, QLineEdit):
                    w.setText(str(snap[key]))
                elif isinstance(w, (QSpinBox, QDoubleSpinBox)):
                    w.setValue(snap[key])
            finally:
                w.blockSignals(False)
        self._custom = {k: list(v) for k, v in snap.get("_custom", {}).items()}
        self._restoring = True
        try:
            self._emit()
        finally:
            self._restoring = False

    def _record(self):
        cur = self.snapshot()
        if cur != self._last:
            self._history.append(self._last)
            del self._history[:-100]
            self._future.clear()
        self._last = cur

    def can_undo(self) -> bool:
        return bool(self._history) or (self._hist_timer.isActive() and self.snapshot() != self._last)

    def undo_settings(self) -> bool:
        """Back to the settings before the last change. False if none."""
        if self._hist_timer.isActive():
            self._hist_timer.stop()
            self._record()
        if not self._history:
            return False
        self._future.append(self._last)
        self._last = self._history.pop()
        self.restore(self._last)
        return True

    def redo_settings(self) -> bool:
        if not self._future:
            return False
        self._history.append(self._last)
        self._last = self._future.pop()
        self.restore(self._last)
        return True

    def known_keys(self) -> set[str]:
        """Setting keys this version reads from a parameters file (and the
        keys of older versions it still understands)."""
        return set(self.get_params()) | set(self._rows) | {
            "custom_outline", "custom_holes", "hole_ring_counts", "bed_x", "bed_y", "z_max", "bed_margin",
            "first_layer_solid", "stem_top", "wall_thickness"}

    def defaults(self) -> dict:
        """The settings a new panel starts with (Reset to Defaults)."""
        return dict(self._defaults)

    def reset(self) -> None:
        """Every setting back to its default; the STL file and the custom
        outline are cleared too."""
        self.stl_path_edit.clear()
        self.stl_path_edit.setToolTip("")
        self._custom = {}
        self.custom_lbl.setText("no outline yet")
        self.load_params(self.defaults())

    # ------------------------------------------------------------------
    # Row registry
    # ------------------------------------------------------------------
    def _section(self, title):
        sec = _Section(title)
        self._sections.append(sec)
        self._vbox.addWidget(sec)
        return sec

    def mark_problems(self, message: str) -> list[str]:
        """Outline in red the settings a slicing error names -- by their
        label ("Track Gap must be greater than 0 mm") or by the field path
        of a type error ("geometry.width_mm: ...") -- open their sections
        and scroll to the first. Returns their keys. A longer label wins
        over one inside it ("Layer Height" is not "Height")."""
        import re

        from cfrp_core.legacy import legacy_key
        self.clear_problems()
        text = str(message).lower()
        spans, keys = [], []
        labels = sorted(((lbl.text().strip(), key) for key, (lbl, _w, _s) in self._rows.items() if lbl.text().strip()),
                        key=lambda t: -len(t[0]))
        for label, key in labels:
            for m in re.finditer(r"(?<![\w])" + re.escape(label.lower()) + r"(?![\w])", text):
                if any(m.start() < b and a < m.end() for a, b in spans):
                    continue
                spans.append((m.start(), m.end()))
                keys.append(key)
                break
        for path in re.findall(r"([A-Za-z_]+(?:\.[A-Za-z_]+)*)\s*:", str(message)):
            key = legacy_key(path)
            if key in self._rows and key not in keys:
                keys.append(key)
        for key in keys:
            lbl, w, sec = self._rows[key]
            self._problems[key] = w.toolTip()
            set_problem(lbl, True)
            set_problem(w, True)
            w.setToolTip(f"<b>Problem:</b> {message}<br><br>{w.toolTip()}")
            sec.set_open(True)
        if keys:
            self._scroll.ensureWidgetVisible(self._rows[keys[0]][1], 0, 40)
        return keys

    def clear_problems(self):
        for key, tip in self._problems.items():
            lbl, w, _ = self._rows[key]
            set_problem(lbl, False)
            set_problem(w, False)
            w.setToolTip(tip)
        self._problems = {}

    def _add(self, sec, key, label, widget, shapes=None, show_when=None):
        """One setting row. `shapes`: the shapes it is shown for (None =
        all); `show_when(raw_params)`: shown only while that holds (a
        sub-setting of a switch that is off is hidden, not greyed)."""
        lbl = QLabel(label)
        lbl.setObjectName("settingLabel")
        sec.form.addRow(lbl, widget)
        self._rows[key] = (lbl, widget, sec)
        self._shapes[key] = frozenset(shapes) if shapes is not None else None
        if show_when is not None:
            self._show_when[key] = show_when
        help_text = HELP.get(key, "")
        lbl.setToolTip(help_text)
        widget.setToolTip(help_text)
        return widget

    # ------------------------------------------------------------------
    # Part: shape, placement, then the sizes of the chosen kind of part
    # ------------------------------------------------------------------
    def _build_part(self):
        sec = self._section("Part")

        self.shape_cb = QComboBox()
        self.shape_cb.addItems(list(SHAPES))
        self.shape_cb.setCurrentText("Square/Rectangle")
        self._add(sec, "shape", "Shape", self.shape_cb)
        self.x_spin = self._add(sec, "start_x", "Start X", _spin(0, 500, 1, 26.0, 1, "mm"))
        self.y_spin = self._add(sec, "start_y", "Start Y", _spin(0, 500, 1, 40.0, 1, "mm"))

        # Flat plates
        self.w_spin = self._add(sec, "width", "Width", _spin(1, 500, 1, 135.0, 1, "mm"), FLAT)
        self.h_spin = self._add(sec, "height", "Height", _spin(1, 500, 1, 25.0, 1, "mm"), FLAT)

        # Custom outline (Structural PCB editor)
        row = QHBoxLayout()
        row.setContentsMargins(0, 0, 0, 0)
        self.custom_lbl = QLabel("no outline yet")
        self.custom_lbl.setObjectName("hint")
        self.custom_lbl.setWordWrap(True)
        self.custom_lbl.setMinimumWidth(60)
        self.custom_btn = QPushButton("Edit…")
        self.custom_btn.setFixedWidth(64)
        self.custom_btn.clicked.connect(self.open_editor_requested.emit)
        row.addWidget(self.custom_lbl, 1)
        row.addWidget(self.custom_btn)
        box = QWidget()
        box.setLayout(row)
        self._add(sec, "custom_outline", "Outline", box, CUSTOM)
        self.drill_edit = self._add(sec, "drill_holes", "Drill After Curing", QLineEdit(""), CUSTOM)
        self.drill_edit.setPlaceholderText("hole numbers, e.g. 2, 4")
        self.drill_edit.textChanged.connect(self._emit)

        # STL Import
        stl_row = QHBoxLayout()
        self.stl_path_edit = QLineEdit()
        self.stl_path_edit.setPlaceholderText("Select an STL file…")
        self.stl_path_edit.setReadOnly(True)
        self.stl_path_edit.setMinimumWidth(60)
        self.stl_browse_btn = QPushButton("Browse…")
        self.stl_browse_btn.setFixedWidth(70)
        self.stl_browse_btn.clicked.connect(self._browse_stl)
        stl_row.addWidget(self.stl_path_edit)
        stl_row.addWidget(self.stl_browse_btn)
        stl_container = QWidget()
        stl_container.setLayout(stl_row)
        stl_row.setContentsMargins(0, 0, 0, 0)
        self._add(sec, "stl_path", "STL File", stl_container, STL)
        self.stl_scale_spin = self._add(sec, "stl_scale", "STL Scale", _spin(0.001, 1000, 1, 1.0, 3, "x"), STL)
        self.stl_close_spin = self._add(sec, "stl_closing_radius", "Close Cracks", _spin(0, 2, 0.01, 0.049, 3, "mm"),
                                        STL)
        self.stl_stitch_spin = self._add(sec, "stl_stitch", "Stitch Holes", _spin(0, 50, 0.5, 5.0, 1, "mm"), STL)
        self.stl_islands_chk = self._add(sec, "stl_islands", "", QCheckBox("Print All Islands (fibre-bridged)"),
                                         STL | CUSTOM)
        self.boundary_chk = self._add(sec, "include_boundary", "", QCheckBox("Print Outer Boundary"), LAMINATES)
        self.span_spin = self._add(sec, "overhang_span", "Max Unsupported Span", _spin(1, 500, 1, 15.0, 1, "mm"),
                                   STL)
        self.v_overhang_spin = self._add(sec, "v_overhang", "Overhang Speed", _spin(0.1, 50, 0.5, 5.0, 1, "mm/s"),
                                         STL | MUSHROOM)

        # Z shells and the Mushroom overhang test
        self.base_r_spin = self._add(sec, "base_radius", "Outer Radius", _spin(1, 200, 1, 20.0, 1, "mm"),
                                     REVOLVE_SHAPES | MUSHROOM)
        self.stem_h_spin = self._add(sec, "stem_height", "Height (Z)", _spin(0.1, 500, 1, 25.0, 1, "mm"),
                                     REVOLVE_SHAPES | MUSHROOM)
        self.disc_r_spin = self._add(sec, "disc_radius", "Top Disc Radius", _spin(0.1, 200, 1, 15.0, 1, "mm"),
                                     MUSHROOM)
        self.vz_spin = self._add(sec, "v_z", "Z Pull Speed", _spin(0.1, 50, 0.5, 2.0, 1, "mm/s"), MUSHROOM)
        self.dwell_spin = self._add(sec, "dwell", "Top Dwell", _spin(0, 30, 0.5, 1.5, 1, "s"), MUSHROOM)
        self.seam_stagger_spin = self._add(sec, "seam_stagger", "Seam Stagger", _spin(0, 360, 5, 0.0, 1, "°"),
                                           REVOLVE_SHAPES | FLAT | CUSTOM)
        self.adaptive_chk = self._add(sec, "adaptive_layers", "",
                                      QCheckBox("Adaptive Layer Height (each layer a little taller)"),
                                      REVOLVE_SHAPES)

        def adaptive(p):
            return bool(p.get("adaptive_layers"))
        self.lh_step_spin = self._add(sec, "layer_height_step", "Layer Height Step", _spin(-20, 20, 0.5, 1.0, 1, "%"),
                                      REVOLVE_SHAPES, adaptive)
        self.lh_limit_spin = self._add(sec, "layer_height_limit", "Layer Height Limit",
                                       _spin(0.05, 5, 0.05, 0.3, 2, "mm"), REVOLVE_SHAPES, adaptive)

        # Wind turbine blade (Height (Z) = its length above the root) and hub
        self.chord_spin = self._add(sec, "blade_chord", "Max Chord", _spin(5, 500, 5, 80.0, 1, "mm"), {BLADE})
        self.tip_chord_spin = self._add(sec, "blade_tip_chord", "Tip Chord", _spin(5, 500, 5, 40.0, 1, "mm"), {BLADE})
        self.thick_spin = self._add(sec, "blade_thickness", "Airfoil Thickness", _spin(5, 60, 1, 21.0, 0, "%"),
                                    {BLADE})
        self.twist_spin = self._add(sec, "blade_twist", "Twist", _spin(-90, 90, 1, 12.0, 1, "°"), {BLADE})
        self.pitch_spin = self._add(sec, "blade_pitch", "Pitch", _spin(-90, 90, 1, 4.0, 1, "°"), {BLADE})
        self.root_shape_cb = QComboBox()
        self.root_shape_cb.addItems(list(ROOT_SHAPES))
        self._add(sec, "blade_root_shape", "Root Shape", self.root_shape_cb, BLADE_HUB)
        self.root_len_spin = self._add(sec, "blade_root_length", "Root Length", _spin(0, 200, 5, 30.0, 1, "mm"),
                                       BLADE_HUB)
        self.root_w_spin = self._add(sec, "blade_root_width", "Root Width", _spin(5, 300, 1, 50.0, 1, "mm"), BLADE_HUB)
        self.root_t_spin = self._add(sec, "blade_root_thickness", "Root Thickness", _spin(5, 300, 1, 28.0, 1, "mm"),
                                     BLADE_HUB)
        self.brim_spin = self._add(sec, "brim_rings", "Brim Rings", _ispin(0, 20, 0), {BLADE})
        self.brim_spin.setSpecialValueText("off")
        self.hub_blades_spin = self._add(sec, "hub_blades", "Blades", _ispin(2, 6, 3), {HUB})
        self.hub_shaft_spin = self._add(sec, "hub_shaft", "Shaft Hole", _spin(1, 100, 1, 8.0, 1, "mm"), {HUB})
        self.hub_screw_spin = self._add(sec, "hub_screw", "Screw Size", _ispin(2, 12, 4), {HUB})
        self.hub_screw_spin.setPrefix("M")
        self.hub_disc_spin = self._add(sec, "hub_thickness", "Disc Thickness", _spin(0.5, 50, 0.5, 4.0, 1, "mm"),
                                       {HUB})

        for w in (self.x_spin, self.y_spin, self.w_spin, self.h_spin, self.base_r_spin, self.stem_h_spin,
                  self.disc_r_spin, self.vz_spin, self.dwell_spin, self.v_overhang_spin, self.stl_scale_spin,
                  self.stl_close_spin, self.stl_stitch_spin, self.span_spin, self.seam_stagger_spin,
                  self.lh_step_spin, self.lh_limit_spin, self.chord_spin, self.tip_chord_spin, self.thick_spin,
                  self.twist_spin, self.pitch_spin, self.root_len_spin, self.root_w_spin, self.root_t_spin,
                  self.brim_spin, self.hub_blades_spin, self.hub_shaft_spin, self.hub_screw_spin,
                  self.hub_disc_spin):
            w.valueChanged.connect(self._emit)
        self.root_shape_cb.currentTextChanged.connect(self._emit)
        self.boundary_chk.toggled.connect(self._emit)
        self.stl_islands_chk.toggled.connect(self._emit)
        self.adaptive_chk.toggled.connect(self._emit)
        self.shape_cb.currentTextChanged.connect(self._on_shape_changed)

    # ------------------------------------------------------------------
    # Fibre Path: the pattern and the layers
    # ------------------------------------------------------------------
    def _build_fibre_path(self):
        sec = self._section("Fibre Path")

        self.infill_cb = QComboBox()
        self.infill_cb.addItems(INFILL_OPTIONS)
        self._add(sec, "infill_type", "Infill Pattern", self.infill_cb)
        self.infill_hint = QLabel("")
        self.infill_hint.setObjectName("caution")
        self.infill_hint.setWordWrap(True)
        self.infill_hint.setMinimumWidth(60)
        self.infill_hint.setVisible(False)
        sec.form.addRow("", self.infill_hint)

        self.layers_spin = self._add(sec, "layers", "Total Layers", _ispin(1, 500, 1), FLAT | CUSTOM)
        self.layup_edit = QLineEdit("0")
        self.layup_edit.setPlaceholderText("e.g. 0, 90, 45, -45")
        self._add(sec, "layup_seq", "Layup Angles (°)", self.layup_edit, LAMINATES)
        self.load_angle_spin = self._add(sec, "load_angle", "Load Direction", _spin(-180, 180, 15, 0.0, 1, "°"),
                                         LAMINATES)
        self.tracks_spin = self._add(sec, "tracks_per_layer", "Tracks Per Layer", _ispin(1, 200, 7))
        self.fill_chk = self._add(sec, "fill_solid", "", QCheckBox("Fill Solid (as many tracks as fit)"), LAMINATES)
        self.centre_chk = self._add(sec, "fill_centre", "", QCheckBox("Fill Centre (no hollow middle)"), LAMINATES)
        self.strict_chk = self._add(sec, "strict_bend_radius", "",
                                    QCheckBox("Strict Bend Radius (no bend under Min Bend Radius)"), LAMINATES)
        self.strict_chk.setChecked(True)            # new projects (D1); files without it load it off
        # Strict Bend Radius already keeps zigzag turns: the old switch only matters with it off.
        self.zz_radius_chk = self._add(sec, "zigzag_respect_radius", "",
                                       QCheckBox("Zigzag turns at Min Bend Radius (sparser lines)"), LAMINATES,
                                       lambda p: not p.get("strict_bend_radius"))
        self.pockets_chk = self._add(sec, "fill_pockets", "",
                                     QCheckBox("Fill Pockets (layers take turns to fill empty spots)"), LAMINATES)
        self.edge_rings_spin = self._add(sec, "edge_rings", "Edge Rings", _ispin(0, 5, 0), LAMINATES)
        self.edge_rings_spin.setSpecialValueText("off")
        self.wrap_chk = self._add(sec, "wrap_holes", "",
                                  QCheckBox("Wrap Holes (full laps round holes at layer changes)"), CUSTOM | STL)
        self.hole_rings_spin = self._add(sec, "hole_rings", "Hole Rings", _ispin(1, 5, 2), CUSTOM | STL)
        self.bolt_edit = self._add(sec, "bolt_holes", "Bolt Holes", QLineEdit(""), CUSTOM)
        self.bolt_edit.setPlaceholderText("hole numbers, e.g. 1, 3 (empty: every hole)")
        self.ranges_edit = QLineEdit("")
        self.ranges_edit.setPlaceholderText("e.g. 0-1: solid, edge 2; 1-20: serpentine, layup 45/-45")
        self._add(sec, "height_ranges", "Height Ranges", self.ranges_edit, LAMINATES)

        for w in (self.layers_spin, self.tracks_spin, self.edge_rings_spin, self.hole_rings_spin,
                  self.load_angle_spin):
            w.valueChanged.connect(self._emit)
        for w in (self.fill_chk, self.zz_radius_chk, self.centre_chk, self.strict_chk, self.pockets_chk,
                  self.wrap_chk):
            w.toggled.connect(self._emit)
        self.infill_cb.currentTextChanged.connect(self._emit)
        self.layup_edit.textChanged.connect(self._emit)
        self.bolt_edit.textChanged.connect(self._emit)
        self.ranges_edit.textChanged.connect(self._emit)

    # ------------------------------------------------------------------
    # Skins: solid bottom / top layers of a laminate
    # ------------------------------------------------------------------
    def _build_skins(self):
        sec = self._section("Skins")
        # Solid Bottom Layers = 1 is what "First Layer Solid" used to do.
        self.skin_bottom_spin = self._add(sec, "solid_bottom_layers", "Solid Bottom Layers", _ispin(0, 100, 1),
                                          LAMINATES)
        self.skin_top_spin = self._add(sec, "solid_top_layers", "Solid Top Layers", _ispin(0, 100, 0), LAMINATES)
        for w in (self.skin_bottom_spin, self.skin_top_spin):
            w.setSpecialValueText("off")
        self.first_infill_cb = QComboBox()
        self.first_infill_cb.addItems(list(SKIN_OPTIONS))
        self._add(sec, "first_layer_infill", "Skin Pattern", self.first_infill_cb, LAMINATES)
        self.first_cov_spin = self._add(sec, "first_layer_min_coverage", "First Layer Target",
                                        _spin(0, 100, 5, 0, 0, "%"), LAMINATES)
        self.first_cov_spin.setSpecialValueText("no check")
        self.skin_bottom_spin.valueChanged.connect(self._emit)
        self.skin_top_spin.valueChanged.connect(self._emit)
        self.first_infill_cb.currentTextChanged.connect(self._emit)
        self.first_cov_spin.valueChanged.connect(self._emit)

    # ------------------------------------------------------------------
    # Fibre & Resin and Speed: together, the material profile
    # ------------------------------------------------------------------
    def _build_fibre_resin(self):
        sec = self._section("Fibre & Resin")
        from .profiles_ui import ProfileRow
        self.material_profile = ProfileRow("material", self.snapshot, self.load_params)
        self.material_profile.setToolTip("Saved fibre / resin profiles: this section and Speed together.")
        sec.form.addRow("Profile", self.material_profile)
        self.needle_spin = self._add(sec, "needle_dia", "Needle Dia", _spin(0.01, 5, 0.1, 0.8, 2, "mm"))
        self.lh_spin = self._add(sec, "layer_height", "Layer Height", _spin(0.01, 5, 0.05, 0.2, 2, "mm"))
        self.gap_spin = self._add(sec, "track_gap", "Track Gap", _spin(0.05, 20, 0.1, 1.2, 2, "mm"))
        self.min_r_spin = self._add(sec, "min_radius", "Min Bend Radius", _spin(0, 50, 0.5, 3.0, 1, "mm"))
        self.emult_spin = self._add(sec, "e_mult", "E-Multiplier", _spin(0.01, 10, 0.1, 1.6))
        self.density_spin = self._add(sec, "density", "Liquid Density",
                                      _spin(1e-5, 1, 0.0001, 0.00115, 5, "g/mm³"))
        self.weight_spin = self._add(sec, "weight", "Fiber Weight",
                                     _spin(1e-5, 1, 0.00001, round(0.55 / (math.pi * 39), 6), 6, "g/mm"))
        self.uv_dose_spin = self._add(sec, "uv_dose", "Cure Dose", _spin(0, 10000, 10, 0.0, 0, "mJ/cm²"))
        self.uv_dose_spin.setSpecialValueText("off")
        for w in (self.needle_spin, self.lh_spin, self.gap_spin, self.min_r_spin, self.emult_spin,
                  self.density_spin, self.weight_spin, self.uv_dose_spin):
            w.valueChanged.connect(self._emit)

    def _build_speed(self):
        sec = self._section("Speed")
        self.vmax_spin = self._add(sec, "v_max", "Print Speed Max", _spin(0.1, 100, 0.5, 10.0, 1, "mm/s"))
        self.vmin_spin = self._add(sec, "v_min", "Min Bend Speed", _spin(0, 100, 0.5, 5.0, 1, "mm/s"))
        self.accel_spin = self._add(sec, "accel", "Acceleration", _spin(0.1, 500, 1, 25.0, 1, "mm/s²"))
        self.decel_spin = self._add(sec, "decel", "Deceleration", _spin(0.1, 500, 1, 15.0, 1, "mm/s²"))
        self.p_adv_spin = self._add(sec, "p_advance", "Pressure Advance", _spin(0, 50, 0.5, 3.0, 1, "mm"))
        self.pa_table_edit = QLineEdit()
        self.pa_table_edit.setPlaceholderText("empty = fixed advance; e.g. 5:1.0, 10:3.0")
        self._add(sec, "pa_table", "PA Table", self.pa_table_edit)
        self.pump_floor_spin = self._add(sec, "pump_stall_floor", "Pump-Stall Floor",
                                         _spin(0, 100, 0.5, 5.0, 1, "mm/s"))
        for w in (self.vmax_spin, self.vmin_spin, self.accel_spin, self.decel_spin, self.p_adv_spin,
                  self.pump_floor_spin):
            w.valueChanged.connect(self._emit)
        self.pa_table_edit.editingFinished.connect(self._emit)

    # ------------------------------------------------------------------
    # Layer Changes: the first layer's stand-off and the climbs between layers
    # ------------------------------------------------------------------
    def _build_layer_changes(self):
        sec = self._section("Layer Changes")
        self.z_off_spin = self._add(sec, "z_offset", "Z-Offset / SOD", _spin(0, 50, 0.05, 0.2, 2, "mm"))
        self.anchor_spin = self._add(sec, "anchor_length", "Anchor Length", _spin(0, 50, 1, 15.0, 1, "mm"))
        self.trans_angle_spin = self._add(sec, "transition_angle", "Transition Angle", _spin(5, 85, 5, 30.0, 0, "°"),
                                          LAMINATES)
        self.seam_trim_spin = self._add(sec, "seam_trim_length", "Seam Trim", _spin(0, 20, 0.5, 3.0, 1, "mm"),
                                        LAMINATES)
        for w in (self.z_off_spin, self.anchor_spin, self.trans_angle_spin, self.seam_trim_spin):
            w.valueChanged.connect(self._emit)

    # ------------------------------------------------------------------
    # Holds & Pauses
    # ------------------------------------------------------------------
    def _build_holds(self):
        sec = self._section("Holds & Pauses")
        self.holds_edit = QLineEdit("")
        self.holds_edit.setPlaceholderText("e.g. 40: 20 s; 80: 30 s, cut")
        self._add(sec, "hold_points", "Hold Points", self.holds_edit)
        self.holds_edit.editingFinished.connect(self._emit)

        def by_dist(p):
            return bool(p.get("clean_by_distance"))

        def by_time(p):
            return bool(p.get("clean_by_time"))
        self.clean_dist_chk = self._add(sec, "clean_by_distance", "",
                                        QCheckBox("Pause by Distance (UV off, head still, clean the nozzle)"))
        self.clean_m_spin = self._add(sec, "clean_every_m", "Distance Between Pauses", _spin(0.1, 1000, 1, 5.0, 1, "m"),
                                      None, by_dist)
        self.clean_time_chk = self._add(sec, "clean_by_time", "",
                                        QCheckBox("Pause by Time (UV off, head still, clean the nozzle)"))
        self.clean_min_spin = self._add(sec, "clean_every_min", "Time Between Pauses",
                                        _spin(0.5, 1440, 5, 30.0, 1, "min"), None, by_time)
        self.clean_s_spin = self._add(sec, "clean_pause_s", "Pause Length", _spin(1, 600, 1, 10.0, 0, "s"), None,
                                      lambda p: by_dist(p) or by_time(p))
        for w in (self.clean_m_spin, self.clean_min_spin, self.clean_s_spin):
            w.valueChanged.connect(self._emit)
        self.clean_dist_chk.toggled.connect(self._emit)
        self.clean_time_chk.toggled.connect(self._emit)
        sec.set_open(False)

    # ------------------------------------------------------------------
    # Machine: the machine profile (bed, UV LED, start sequence)
    # ------------------------------------------------------------------
    def _build_machine(self):
        sec = self._section("Machine")
        from .profiles_ui import ProfileRow
        self.machine_profile = ProfileRow("machine", self.snapshot, self.load_params)
        sec.form.addRow("Profile", self.machine_profile)
        self.bed_x_spin = self._add(sec, "bed_x", "Bed Width (X)", _spin(10, 2000, 10, 180.0, 0, "mm"))
        self.bed_y_spin = self._add(sec, "bed_y", "Bed Depth (Y)", _spin(10, 2000, 10, 220.0, 0, "mm"))
        self.z_max_spin = self._add(sec, "z_max", "Max Height (Z)", _spin(1, 2000, 10, 200.0, 0, "mm"))
        self.margin_spin = self._add(sec, "bed_margin", "Edge Margin", _spin(0, 50, 0.5, 1.0, 1, "mm"))
        self.uv_spin = self._add(sec, "uv", "UV Intensity (PWM)", _ispin(0, 255, 225))
        self.uv_irr_spin = self._add(sec, "uv_irradiance", "LED Irradiance", _spin(0, 100000, 10, 0.0, 0, "mW/cm²"))
        self.uv_spot_spin = self._add(sec, "uv_spot", "LED Spot Length", _spin(0, 50, 0.5, 0.0, 1, "mm"))
        self.purge_e_spin = self._add(sec, "purge_e", "Purge Amount (E)", _spin(0, 100, 1, 15.0, 1))
        self.purge_f_spin = self._add(sec, "purge_f", "Purge Speed", _spin(1, 3000, 10, 60.0, 0, "mm/min"))
        self.travel_f_spin = self._add(sec, "travel_f", "Approach Speed", _spin(1, 3000, 10, 600.0, 0, "mm/min"))
        for w in (self.bed_x_spin, self.bed_y_spin, self.z_max_spin, self.margin_spin, self.uv_spin,
                  self.uv_irr_spin, self.uv_spot_spin, self.purge_e_spin, self.purge_f_spin, self.travel_f_spin):
            w.valueChanged.connect(self._emit)
        sec.set_open(False)
    # ------------------------------------------------------------------
    # Option states (grey-out) and search
    # ------------------------------------------------------------------
    def _on_shape_changed(self, shape):
        if shape == BLADE and self.stem_h_spin.value() == 25.0:    # (the spin box's default)
            # the shells' default height would make a stub of a blade
            self.stem_h_spin.blockSignals(True)
            self.stem_h_spin.setValue(150.0)
            self.stem_h_spin.blockSignals(False)
        self._emit()

    def _browse_stl(self):
        path, _ = QFileDialog.getOpenFileName(
            self, "Select STL File", "", "Meshes (*.stl *.STL *.obj *.OBJ);;All Files (*)"
        )
        if path:
            self.set_stl_path(path)

    def set_stl_path(self, path: str):
        self.stl_path_edit.setText(path)
        self.stl_path_edit.setToolTip(path)
        if self.shape_cb.currentText() != "STL Import":
            self.shape_cb.setCurrentText("STL Import")   # emits via _on_shape_changed
        else:
            self._emit()

    def _update_shape_visibility(self):
        """Hide the rows of other kinds of part, grey out every row and
        pattern that does not apply to this setup."""
        self._apply_states()

    # ------------------------------------------------------------------
    # Settings by key (the test API; widget attribute names may change)
    # ------------------------------------------------------------------
    def setting_keys(self) -> list[str]:
        """Every setting row, in panel order."""
        return list(self._rows)

    def sections(self) -> dict[str, list[str]]:
        """Section title -> its setting keys, in panel order."""
        out = {sec.title: [] for sec in self._sections}
        for key, (_lbl, _w, sec) in self._rows.items():
            out[sec.title].append(key)
        return out

    def _widget(self, key: str):
        if key == "stl_path":
            return self.stl_path_edit
        if key not in self._rows:
            raise KeyError(f"Unknown setting {key!r}")
        return self._rows[key][1]

    def setting(self, key: str):
        """A setting as its field shows it (number, bool, choice text or text)."""
        w = self._widget(key)
        if isinstance(w, (QDoubleSpinBox, QSpinBox)):
            return w.value()
        if isinstance(w, QCheckBox):
            return w.isChecked()
        if isinstance(w, QComboBox):
            return w.currentText()
        if isinstance(w, QLineEdit):
            return w.text()
        raise TypeError(f"{key!r} is not a single field")

    def set_setting(self, key: str, value) -> None:
        """Set a field as a user would (its signals fire): a number, a bool,
        a choice's text, or text. A choice that is not in the list, or a
        number out of range, raises ValueError instead of being clamped."""
        w = self._widget(key)
        if isinstance(w, (QDoubleSpinBox, QSpinBox)):
            if not w.minimum() <= value <= w.maximum():
                raise ValueError(f"{key}: {value} is outside {w.minimum()} to {w.maximum()}")
            w.setValue(value)
        elif isinstance(w, QCheckBox):
            w.setChecked(bool(value))
        elif isinstance(w, QComboBox):
            i = w.findText(str(value))
            if i < 0:
                raise ValueError(f"{key}: {value!r} is not one of the choices")
            w.setCurrentIndex(i)
        elif isinstance(w, QLineEdit):
            w.setText(str(value))
            w.editingFinished.emit()
        else:
            raise TypeError(f"{key!r} is not a single field")

    def setting_enabled(self, key: str) -> bool:
        return self._widget(key).isEnabled()

    def setting_label(self, key: str) -> str:
        lbl, w, _ = self._rows[key]
        return lbl.text() or (w.text() if isinstance(w, QCheckBox) else "")

    def setting_tooltip(self, key: str) -> str:
        return self._widget(key).toolTip()

    def setting_marked(self, key: str) -> bool:
        """True while the row is outlined as a problem (mark_problems)."""
        return self._rows[key][0].property("problem") == "true"

    def section_open(self, key: str) -> bool:
        return self._rows[key][2].is_open()

    def choices(self, key: str) -> dict[str, bool]:
        """A choice field's items -> whether each can be picked now."""
        w = self._widget(key)
        model = w.model()
        return {w.itemText(i): model.item(i).isEnabled() for i in range(w.count())}

    def row_visible(self, key: str) -> bool:
        """Whether the form actually lists the row now (should equal row_shown)."""
        lbl, _w, sec = self._rows[key]
        return sec.form.isRowVisible(lbl)

    def search_settings(self, text: str) -> None:
        """Type into the settings search box."""
        self._search.setText(text)

    def section_header(self, title: str) -> str:
        """A section's header text, with its "n not used here" count."""
        return next(sec._header.text() for sec in self._sections if sec.title == title)

    def pattern_caution(self) -> str:
        """The caution under the pattern choice, or "" when none is shown."""
        return "" if self.infill_hint.isHidden() else self.infill_hint.text()

    def row_shown(self, key: str) -> bool:
        """True when the row is listed for the current part (it may still be
        greyed out) and passes the settings search."""
        return self._shown.get(key, False)

    def _apply_states(self):
        params = self._raw_params()
        shape = params["shape"]
        f_states = field_states(params)
        text = self._search_text
        unused = {sec.title: 0 for sec in self._sections}
        self._shown: dict[str, bool] = {}
        for key, (lbl, widget, sec) in self._rows.items():
            shapes = self._shapes.get(key)
            when = self._show_when.get(key)
            listed = (shapes is None or shape in shapes) and (when is None or bool(when(params)))
            label = lbl.text() or (widget.text() if isinstance(widget, QCheckBox) else "")
            hit = not text or text in label.lower() or text in HELP.get(key, "").lower() or text in key
            shown = listed and hit
            self._shown[key] = shown
            sec.form.setRowVisible(lbl, shown)
            st = f_states.get(key)
            enabled = listed and (st is None or st.enabled)
            lbl.setEnabled(enabled)
            widget.setEnabled(enabled)
            help_text = HELP.get(key, "")
            reason = st.reason if st is not None and not st.enabled else "It belongs to another kind of part."
            tip = help_text if enabled else f"<b>Not used here.</b> {reason}<br><br>{help_text}"
            lbl.setToolTip(tip)
            widget.setToolTip(tip)
            if shown and not enabled:
                unused[sec.title] += 1
        for sec in self._sections:
            any_shown = any(self._shown[k] for k, (_l, _w, s) in self._rows.items() if s is sec)
            sec.setVisible(any_shown)
            sec.set_unused(unused[sec.title])
            if text and any_shown:
                sec.set_open(True)
        # One field, two meanings: a shell's height, or the Mushroom's stem top.
        self._rows["stem_height"][0].setText(
            "Stem Top (abs. Z)" if shape in MUSHROOM else "Blade Length" if shape == BLADE else "Height (Z)")

        # Infill patterns: grey out what the slicer would not use.
        states = infill_states(params)
        model = self.infill_cb.model()
        current = self.infill_cb.currentText()
        for i in range(self.infill_cb.count()):
            name = self.infill_cb.itemText(i)
            st = states.get(name)
            item = model.item(i)
            if st is None:
                continue
            item.setEnabled(st.enabled)
            self.infill_cb.setItemData(i, st.reason or None, Qt.ToolTipRole)
            self.infill_cb.setItemIcon(i, self._caution if st.caution else QIcon())
        choice = first_enabled(states, current)
        if choice != current:
            self.infill_cb.blockSignals(True)
            self.infill_cb.setCurrentText(choice)
            self.infill_cb.blockSignals(False)
        st = states.get(self.infill_cb.currentText())
        hint = st.reason if st is not None and st.caution else ""
        self.infill_hint.setText(f"⚠ {hint}" if hint else "")
        self.infill_hint.setVisible(bool(hint))

    def _filter(self, text):
        self._search_text = text.strip().lower()
        self._apply_states()

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------
    def set_hole_marks(self, bolt_holes=(), drill_holes=(), hole_ring_counts=()):
        """The holes' fibre marks from the editor's canvas. Marked bolt /
        drill-after holes replace the typed lists (left as typed when no
        hole is marked); the per-hole ring counts go with the outline."""
        if bolt_holes or drill_holes:
            for edit, nums in ((self.bolt_edit, bolt_holes), (self.drill_edit, drill_holes)):
                edit.blockSignals(True)
                edit.setText(", ".join(map(str, nums)))
                edit.blockSignals(False)
        if hole_ring_counts:
            self._custom["hole_ring_counts"] = [int(k) for k in hole_ring_counts]
        else:
            self._custom.pop("hole_ring_counts", None)
        self._emit()

    def set_custom_outline(self, outline, holes=(), name: str = ""):
        """Outline (and holes) for the Custom Outline shape, in mm."""
        self._custom = {"custom_outline": [tuple(map(float, p)) for p in outline],
                        "custom_holes": [[tuple(map(float, p)) for p in h] for h in holes]}
        n = len(self._custom["custom_holes"])
        xs = [p[0] for p in self._custom["custom_outline"]] or [0.0]
        ys = [p[1] for p in self._custom["custom_outline"]] or [0.0]
        self.custom_lbl.setText(f"{name or 'outline'}: {max(xs) - min(xs):.0f} x {max(ys) - min(ys):.0f} mm"
                                + (f", {n} hole(s)" if n else ""))
        if "Custom Outline" in SHAPES and self.shape_cb.currentText() != "Custom Outline":
            self.shape_cb.setCurrentText("Custom Outline")
        else:
            self._emit()

    def _raw_params(self) -> dict:
        """Current widget values (no shape-specific zeroing): input to the
        option-state rules."""
        return {
            "shape": self.shape_cb.currentText(),
            "infill_type": self.infill_cb.currentText(),
            "layers": self.layers_spin.value(),
            "fill_solid": self.fill_chk.isChecked(),
            "first_layer_infill": self.first_infill_cb.currentText(),
            "zigzag_respect_radius": self.zz_radius_chk.isChecked(),
            "fill_centre": self.centre_chk.isChecked(),
            "strict_bend_radius": self.strict_chk.isChecked(),
            "fill_pockets": self.pockets_chk.isChecked(),
            "edge_rings": self.edge_rings_spin.value(),
            "wrap_holes": self.wrap_chk.isChecked(),
            "stl_islands": "all" if self.stl_islands_chk.isChecked() else "largest",
            "blade_root_shape": self.root_shape_cb.currentText(),
            "adaptive_layers": self.adaptive_chk.isChecked(),
            "clean_by_distance": self.clean_dist_chk.isChecked(),
            "clean_by_time": self.clean_time_chk.isChecked(),
            "pa_table": self.pa_table_edit.text(),
            "uv_dose": self.uv_dose_spin.value(),
            "track_gap": self.gap_spin.value(),
            "min_radius": self.min_r_spin.value(),
            "include_boundary": self.boundary_chk.isChecked(),
        }

    def get_params(self) -> dict:
        shape = self.shape_cb.currentText()
        is_mushroom = shape == "3D Overhang (Mushroom)"
        is_flat_specialty = shape in _FLAT_SPECIALTY
        is_sphere = shape == "Hollow Sphere (Z)"

        stem_h = 2.0 * self.base_r_spin.value() if is_sphere else self.stem_h_spin.value()

        # kinematics defaults for specialty shapes
        if is_flat_specialty:
            vmin = accel = decel = p_adv = pump_floor = 0.0
            trans_angle = seam_trim = anchor = 0.0
            vz = self.vz_spin.value()
            v_overhang = self.v_overhang_spin.value() if is_mushroom else 0.0
            dwell = self.dwell_spin.value() if is_mushroom else 0.0
        else:
            vmin = self.vmin_spin.value()
            accel = self.accel_spin.value()
            decel = self.decel_spin.value()
            p_adv = self.p_adv_spin.value()
            pump_floor = self.pump_floor_spin.value()
            trans_angle = self.trans_angle_spin.value()
            seam_trim = self.seam_trim_spin.value()
            anchor = self.anchor_spin.value()
            vz = dwell = 0.0
            v_overhang = self.v_overhang_spin.value() if shape == "STL Import" else 0.0     # its overhangs

        infill = (self.infill_cb.currentText()
                  if not is_flat_specialty else "N/A")

        stl_path = self.stl_path_edit.text() or None

        params = {
            "shape": shape,
            "width": self.w_spin.value(),
            "height": self.h_spin.value(),
            "include_boundary": self.boundary_chk.isChecked(),
            "stl_path": stl_path,
            "stl_islands": "all" if self.stl_islands_chk.isChecked() else "largest",
            "stl_scale": self.stl_scale_spin.value(),
            "base_radius": self.base_r_spin.value(),
            "disc_radius": self.disc_r_spin.value(),
            "stem_height": stem_h,
            "blade_chord": self.chord_spin.value(),
            "blade_tip_chord": self.tip_chord_spin.value(),
            "blade_thickness": self.thick_spin.value(),
            "blade_twist": self.twist_spin.value(),
            "blade_pitch": self.pitch_spin.value(),
            "blade_root_shape": self.root_shape_cb.currentText(),
            "blade_root_length": self.root_len_spin.value(),
            "blade_root_width": self.root_w_spin.value(),
            "blade_root_thickness": self.root_t_spin.value(),
            "hub_blades": self.hub_blades_spin.value(),
            "hub_shaft": self.hub_shaft_spin.value(),
            "hub_screw": self.hub_screw_spin.value(),
            "hub_thickness": self.hub_disc_spin.value(),
            "start_x": self.x_spin.value(),
            "start_y": self.y_spin.value(),
            "track_gap": self.gap_spin.value(),
            "z_offset": self.z_off_spin.value(),
            "layers": self.layers_spin.value(),
            "layup_seq": self.layup_edit.text(),
            "load_angle": self.load_angle_spin.value(),
            "height_ranges": self.ranges_edit.text(),
            "hold_points": self.holds_edit.text(),
            "clean_by_distance": self.clean_dist_chk.isChecked(),
            "clean_every_m": self.clean_m_spin.value(),
            "clean_by_time": self.clean_time_chk.isChecked(),
            "clean_every_min": self.clean_min_spin.value(),
            "clean_pause_s": self.clean_s_spin.value(),
            "brim_rings": self.brim_spin.value(),
            "adaptive_layers": self.adaptive_chk.isChecked(),
            "layer_height_step": self.lh_step_spin.value(),
            "layer_height_limit": self.lh_limit_spin.value(),
            "infill_type": infill,
            "tracks_per_layer": self.tracks_spin.value(),
            "fill_solid": self.fill_chk.isChecked(),
            "zigzag_respect_radius": self.zz_radius_chk.isChecked(),
            "fill_centre": self.centre_chk.isChecked(),
            "strict_bend_radius": self.strict_chk.isChecked(),
            "fill_pockets": self.pockets_chk.isChecked(),
            "edge_rings": self.edge_rings_spin.value(),
            "hole_rings": self.hole_rings_spin.value(),
            "wrap_holes": self.wrap_chk.isChecked(),
            "bolt_holes": self.bolt_edit.text(),
            "drill_holes": self.drill_edit.text(),
            "first_layer_infill": (None if self.first_infill_cb.currentIndex() <= 0
                                   or is_flat_specialty or shape in REVOLVE_SHAPES
                                   else self.first_infill_cb.currentText()),
            "first_layer_min_coverage": self.first_cov_spin.value() / 100.0,
            "solid_bottom_layers": (0 if is_flat_specialty or shape in REVOLVE_SHAPES
                                    else self.skin_bottom_spin.value()),
            "solid_top_layers": (0 if is_flat_specialty or shape in REVOLVE_SHAPES
                                 else self.skin_top_spin.value()),
            "stl_closing_radius": self.stl_close_spin.value(),
            "stl_stitch": self.stl_stitch_spin.value(),
            "overhang_span": self.span_spin.value(),
            "layer_height": self.lh_spin.value(),
            "needle_dia": self.needle_spin.value(),
            "e_mult": self.emult_spin.value(),
            "density": self.density_spin.value(),
            "weight": self.weight_spin.value(),
            "v_max": self.vmax_spin.value(),
            "v_min": vmin,
            "accel": accel,
            "decel": decel,
            "p_advance": p_adv,
            "pump_stall_floor": pump_floor,
            "transition_angle": trans_angle,
            "seam_trim_length": seam_trim,
            "seam_stagger": self.seam_stagger_spin.value(),
            "pa_table": self.pa_table_edit.text(),
            "uv_dose": self.uv_dose_spin.value(),
            "uv_irradiance": self.uv_irr_spin.value(),
            "uv_spot": self.uv_spot_spin.value(),
            "anchor_length": anchor,
            "min_radius": self.min_r_spin.value(),
            "v_z": vz,
            "v_overhang": v_overhang,
            "dwell": dwell,
            "uv": self.uv_spin.value(),
            "purge_e": self.purge_e_spin.value(),
            "purge_f": self.purge_f_spin.value(),
            "travel_f": self.travel_f_spin.value(),
        }
        if shape == "Custom Outline":
            params.update(self._custom)
        return params

    def get_machine(self):
        """Machine profile from the Machine section."""
        from cfrp_core.machine import MachineProfile
        return MachineProfile(name="custom", bed_x_mm=self.bed_x_spin.value(), bed_y_mm=self.bed_y_spin.value(),
                              z_max_mm=self.z_max_spin.value(), margin_mm=self.margin_spin.value())

    def get_layup(self) -> list[float]:
        try:
            seq = [float(x.strip()) for x in self.layup_edit.text().split(',') if x.strip()]
            return seq if seq else [0.0]
        except ValueError:
            return [0.0]

    def load_params(self, p: dict) -> list[str]:
        """Populate all widgets from a params dict (same format as get_params).
        Returns the keys it did not use (from another version of the app),
        sorted."""
        def _set(widget, key, cast=float):
            if key in p:
                widget.blockSignals(True)
                try:
                    if isinstance(widget, QCheckBox):
                        widget.setChecked(bool(p[key]))
                    elif isinstance(widget, (QSpinBox,)):
                        widget.setValue(int(p[key]))
                    elif isinstance(widget, QComboBox):
                        widget.setCurrentText(str(p[key]))
                    elif isinstance(widget, QLineEdit):
                        widget.setText(str(p[key]))
                    else:
                        widget.setValue(cast(p[key]))
                finally:
                    widget.blockSignals(False)

        _set(self.shape_cb, "shape")

        _set(self.w_spin, "width")
        _set(self.h_spin, "height")
        _set(self.boundary_chk, "include_boundary")
        _set(self.base_r_spin, "base_radius")
        _set(self.disc_r_spin, "disc_radius")
        _set(self.chord_spin, "blade_chord")
        _set(self.tip_chord_spin, "blade_tip_chord")
        _set(self.thick_spin, "blade_thickness")
        _set(self.twist_spin, "blade_twist")
        _set(self.pitch_spin, "blade_pitch")
        _set(self.root_shape_cb, "blade_root_shape")
        _set(self.root_len_spin, "blade_root_length")
        _set(self.root_w_spin, "blade_root_width")
        _set(self.root_t_spin, "blade_root_thickness")
        _set(self.hub_blades_spin, "hub_blades", int)
        _set(self.hub_shaft_spin, "hub_shaft")
        _set(self.hub_screw_spin, "hub_screw", int)
        _set(self.hub_disc_spin, "hub_thickness")
        _set(self.stem_h_spin, "stem_height")

        if "stl_path" in p and p["stl_path"]:
            self.stl_path_edit.setText(str(p["stl_path"]))
        _set(self.stl_scale_spin, "stl_scale")
        if "stl_islands" in p:
            self.stl_islands_chk.blockSignals(True)
            self.stl_islands_chk.setChecked(p["stl_islands"] == "all")
            self.stl_islands_chk.blockSignals(False)
        if p.get("custom_outline"):
            self._custom = {"custom_outline": [tuple(q) for q in p["custom_outline"]],
                            "custom_holes": [[tuple(q) for q in h] for h in p.get("custom_holes", [])]}
            if p.get("hole_ring_counts"):
                self._custom["hole_ring_counts"] = [int(k) for k in p["hole_ring_counts"]]
            self.custom_lbl.setText(f"outline: {len(self._custom['custom_outline'])} points, "
                                    f"{len(self._custom['custom_holes'])} hole(s)")

        _set(self.x_spin, "start_x")
        _set(self.y_spin, "start_y")
        _set(self.gap_spin, "track_gap")
        _set(self.z_off_spin, "z_offset")
        _set(self.layers_spin, "layers", int)
        _set(self.tracks_spin, "tracks_per_layer", int)
        _set(self.fill_chk, "fill_solid")
        _set(self.zz_radius_chk, "zigzag_respect_radius")
        _set(self.centre_chk, "fill_centre")
        if "strict_bend_radius" not in p:
            # Saved before Strict Bend Radius existed: keep printing as it did.
            p = dict(p, strict_bend_radius=False)
        _set(self.strict_chk, "strict_bend_radius")
        _set(self.pockets_chk, "fill_pockets")
        _set(self.edge_rings_spin, "edge_rings", int)
        _set(self.hole_rings_spin, "hole_rings", int)
        _set(self.wrap_chk, "wrap_holes")
        for key in ("bolt_holes", "drill_holes"):
            if not isinstance(p.get(key, ""), str):          # a list (scripts, the CLI)
                p = dict(p, **{key: ", ".join(str(k) for k in p[key])})
        _set(self.bolt_edit, "bolt_holes")
        _set(self.drill_edit, "drill_holes")
        if p.get("first_layer_solid"):
            # Older files: First Layer Solid is one solid bottom layer.
            p = dict(p, solid_bottom_layers=max(int(p.get("solid_bottom_layers", 0) or 0), 1))
        if "first_layer_infill" in p:
            self.first_infill_cb.blockSignals(True)
            self.first_infill_cb.setCurrentText(p["first_layer_infill"] or "Same as other layers")
            self.first_infill_cb.blockSignals(False)
        if "first_layer_min_coverage" in p:
            self.first_cov_spin.blockSignals(True)
            self.first_cov_spin.setValue(float(p["first_layer_min_coverage"]) * 100.0)
            self.first_cov_spin.blockSignals(False)
        _set(self.skin_bottom_spin, "solid_bottom_layers", int)
        _set(self.skin_top_spin, "solid_top_layers", int)
        _set(self.stl_close_spin, "stl_closing_radius")
        _set(self.stl_stitch_spin, "stl_stitch")
        _set(self.span_spin, "overhang_span")
        for key, w in (("bed_x", self.bed_x_spin), ("bed_y", self.bed_y_spin), ("z_max", self.z_max_spin),
                       ("bed_margin", self.margin_spin)):
            _set(w, key)
        _set(self.infill_cb, "infill_type")
        _set(self.layup_edit, "layup_seq")
        _set(self.load_angle_spin, "load_angle")
        _set(self.ranges_edit, "height_ranges")
        if not isinstance(p.get("hold_points", ""), str):         # a list (scripts, the CLI)
            p = dict(p, hold_points="; ".join(
                f"{h['at_mm']:g}:" + (f" {h['seconds']:g} s" if h.get("seconds") else "")
                + (" cut" if h.get("cut") else "") for h in p["hold_points"]))
        _set(self.holds_edit, "hold_points")
        _set(self.clean_dist_chk, "clean_by_distance")
        _set(self.clean_m_spin, "clean_every_m")
        _set(self.clean_time_chk, "clean_by_time")
        _set(self.clean_min_spin, "clean_every_min")
        _set(self.clean_s_spin, "clean_pause_s")
        _set(self.brim_spin, "brim_rings", int)
        _set(self.adaptive_chk, "adaptive_layers")
        _set(self.lh_step_spin, "layer_height_step")
        _set(self.lh_limit_spin, "layer_height_limit")

        _set(self.needle_spin, "needle_dia")
        _set(self.lh_spin, "layer_height")
        _set(self.emult_spin, "e_mult")
        _set(self.density_spin, "density")
        _set(self.weight_spin, "weight")

        _set(self.vmax_spin, "v_max")
        _set(self.vmin_spin, "v_min")
        _set(self.accel_spin, "accel")
        _set(self.decel_spin, "decel")
        _set(self.p_adv_spin, "p_advance")
        _set(self.pump_floor_spin, "pump_stall_floor")
        _set(self.trans_angle_spin, "transition_angle")
        _set(self.seam_trim_spin, "seam_trim_length")
        _set(self.seam_stagger_spin, "seam_stagger")
        _set(self.pa_table_edit, "pa_table")
        _set(self.uv_dose_spin, "uv_dose")
        _set(self.uv_irr_spin, "uv_irradiance")
        _set(self.uv_spot_spin, "uv_spot")
        _set(self.anchor_spin, "anchor_length")
        _set(self.min_r_spin, "min_radius")
        _set(self.vz_spin, "v_z")
        _set(self.v_overhang_spin, "v_overhang")
        _set(self.dwell_spin, "dwell")
        _set(self.uv_spin, "uv", int)
        _set(self.purge_e_spin, "purge_e")
        _set(self.purge_f_spin, "purge_f")
        _set(self.travel_f_spin, "travel_f")

        self._emit()
        return sorted(set(p) - self.known_keys())

    def _emit(self):
        self._apply_states()
        if not self._restoring and hasattr(self, "_hist_timer"):
            self._hist_timer.start()
        self.params_changed.emit()
