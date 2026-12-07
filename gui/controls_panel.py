"""Left-side controls panel: all slicing parameters as Qt widgets.

Emits `params_changed` whenever any value changes. Callers read
`get_params()` to get the current flat dict (same keys as the legacy
sidebar output) and `get_layup()` for the parsed layup list.

Every setting is one keyed row in a collapsible section. Rows that belong
to another kind of part (shell sizes on a flat plate, say) are hidden; rows
that do not apply to the current setup are greyed out with the reason as
tooltip, and patterns that do not apply are greyed in the Infill
drop-down; the rules come from `cfrp_core.capabilities`, not from this
file. Three preset pickers sit on top (Part, Fibre & resin, Machine), and
each section holds one preset's settings (UX audit 2026-12-07, U1): the
part's first, then "Fibre & resin" and "Speed" (the fibre & resin
preset's). The machine preset's settings are set once per machine, so they
sit in a window of their own, opened from the Machine preset's menu (U2).
"""
from __future__ import annotations

from dataclasses import dataclass

from PySide6.QtCore import QPointF, Qt, QTimer, Signal
from PySide6.QtGui import QIcon, QPainter, QPixmap, QPolygonF
from PySide6.QtWidgets import (
    QButtonGroup,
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

from cfrp_app import schema, text_tables
from cfrp_app.history import History
from cfrp_app.schema import (
    MUSHROOM,
)
from cfrp_core.capabilities import field_states, first_enabled, infill_states
from cfrp_core.config import BLADE, REVOLVE_SHAPES, SHAPES, SPECIALTY_SHAPES

from .a11y import one_tab_stop
from .design.icons import set_icon
from .design.runtime import color as theme_color
from .design.runtime import set_problem
from .eliding_combo import ElidingComboBox
from .merged_rows import MergedField
from .settings_help import HELP, MERGED_HELP
from .text_table import TextTable

_FLAT_SPECIALTY = SPECIALTY_SHAPES - REVOLVE_SHAPES  # just Mushroom now

# Shape groups (which shapes a row is shown for) and choice lists: cfrp_app.schema.


# Widget attribute of each row (get_params / load_params read them by name).
_ATTR = {
    "shape": "shape_cb", "start_x": "x_spin", "start_y": "y_spin", "width": "w_spin", "height": "h_spin",
    "drill_holes": "drill_edit", "stl_scale": "stl_scale_spin", "stl_closing_radius": "stl_close_spin",
    "stl_stitch": "stl_stitch_spin", "stl_islands": "stl_islands_chk", "include_boundary": "boundary_chk",
    "overhang_span": "span_spin", "v_overhang": "v_overhang_spin", "base_radius": "base_r_spin",
    "stem_height": "stem_h_spin", "disc_radius": "disc_r_spin", "v_z": "vz_spin", "dwell": "dwell_spin",
    "seam_stagger": "seam_stagger_spin", "adaptive_layers": "adaptive_chk", "layer_height_step": "lh_step_spin",
    "layer_height_limit": "lh_limit_spin", "blade_chord": "chord_spin", "blade_tip_chord": "tip_chord_spin",
    "blade_thickness": "thick_spin", "blade_twist": "twist_spin", "blade_pitch": "pitch_spin",
    "blade_root_shape": "root_shape_cb", "blade_root_length": "root_len_spin", "blade_root_width": "root_w_spin",
    "blade_root_thickness": "root_t_spin", "brim_rings": "brim_spin", "hub_blades": "hub_blades_spin",
    "hub_shaft": "hub_shaft_spin", "hub_screw": "hub_screw_spin", "hub_thickness": "hub_disc_spin",
    "infill_type": "infill_cb", "layers": "layers_spin", "layup_seq": "layup_edit", "load_angle": "load_angle_spin",
    "tracks_per_layer": "tracks_spin", "fill_solid": "fill_chk", "fill_centre": "centre_chk",
    "strict_bend_radius": "strict_chk", "zigzag_respect_radius": "zz_radius_chk", "fill_pockets": "pockets_chk",
    "edge_rings": "edge_rings_spin", "wrap_holes": "wrap_chk", "hole_rings": "hole_rings_spin",
    "bolt_holes": "bolt_edit", "height_ranges": "ranges_edit", "solid_bottom_layers": "skin_bottom_spin",
    "solid_top_layers": "skin_top_spin", "first_layer_infill": "first_infill_cb",
    "first_layer_min_coverage": "first_cov_spin", "needle_dia": "needle_spin", "layer_height": "lh_spin",
    "track_gap": "gap_spin", "min_radius": "min_r_spin", "e_mult": "emult_spin", "density": "density_spin",
    "weight": "weight_spin", "uv_dose": "uv_dose_spin", "v_max": "vmax_spin", "v_min": "vmin_spin",
    "accel": "accel_spin", "decel": "decel_spin", "p_advance": "p_adv_spin", "pa_table": "pa_table_edit",
    "pump_stall_floor": "pump_floor_spin", "z_offset": "z_off_spin", "anchor_length": "anchor_spin",
    "transition_angle": "trans_angle_spin", "seam_trim_length": "seam_trim_spin", "hold_points": "holds_edit",
    "clean_by_distance": "clean_dist_chk", "clean_every_m": "clean_m_spin", "clean_by_time": "clean_time_chk",
    "clean_every_min": "clean_min_spin", "clean_pause_s": "clean_s_spin", "bed_x": "bed_x_spin",
    "bed_y": "bed_y_spin", "z_max": "z_max_spin", "bed_margin": "margin_spin", "uv": "uv_spin",
    "uv_irradiance": "uv_irr_spin", "uv_spot": "uv_spot_spin", "purge_e": "purge_e_spin",
    "purge_f": "purge_f_spin", "travel_f": "travel_f_spin",
}
_EDIT_ON_FINISH = frozenset({"pa_table", "hold_points"})     # parsed text: sent when typing ends
_TEXT = (QLineEdit, TextTable)                               # fields holding a text value
_PATTERN_LISTS = frozenset({"infill_type", "first_layer_infill"})   # shown by their short names
# Fields shown in another unit than stored (tex, g/cm³, %, mm/s: task 8.4).
_SCALED_KEYS = tuple(s.key for s in schema.SETTINGS if s.convert in schema.SCALED)
_CLOSED = frozenset({"Holds & pauses"})                      # sections that start folded
_WINDOWED = "Machine"                                         # the section in a window of its own
# Settings edited in a view of their own instead of a row: the height ranges
# are the Layer Stack beside the 3D view (gui/fibre_stack.py).
EDITED_ELSEWHERE = frozenset({"height_ranges"})


def field_default_text(m: schema.Merged) -> str:
    """A merged row's default, as it shows it ("7 tracks", "Strict", "off")."""
    values = {k: schema.BY_KEY[k].default for k in m.keys}
    shown = schema.merged_shown(m, values)
    if m.kind == "choice":
        return shown
    if m.kind == "switch_and_value":
        on, value = shown
        return f"{value:g} % per layer" if on else "off"
    if shown == 0:
        return "solid" if m.kind == "solid_or_value" else "off"
    unit = schema.BY_KEY[m.keys[0]].unit
    if m.kind == "solid_or_value":
        return f"{shown} track" + ("" if shown == 1 else "s")
    return f"{shown:g} {unit}".strip()
# The level in words at the end of a row's tooltip (the A / E letters went in task 8.3).
_LEVEL_TIP = {"simple": "", "advanced": "Advanced setting: listed in Advanced and Expert.",
              "expert": "Expert setting: listed in Expert only."}
_LEVEL_TEXT = {"simple": "Simple", "advanced": "Advanced", "expert": "Expert"}
_LABEL_MIN, _LABEL_MAX, _ROW_H = 96, 180, 24


class _RowLabel(QLabel):
    """A row's label; a click on a switch's label flips the switch."""
    clicked = Signal()

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            self.clicked.emit()
        super().mousePressEvent(event)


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
        self._header.setToolTip(f"Show or hide the {title} settings")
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


@dataclass
class _SettingsStep:
    """One settings step: every widget's value before and after."""
    label: str
    panel: ControlsPanel
    old: dict
    new: dict

    def do(self, _project) -> None:
        self.panel._go_to(self.new)

    def undo(self, _project) -> None:
        self.panel._go_to(self.old)


class ControlsPanel(QWidget):
    params_changed = Signal()
    open_editor_requested = Signal()
    step_recorded = Signal(object)        # a settings step was kept for undo (the window joins the board to it)
    level_changed = Signal(str)

    def __init__(self, parent=None, level: str = "simple"):
        super().__init__(parent)
        if level not in schema.LEVELS:
            raise ValueError(f"level must be one of {schema.LEVELS}, not {level!r}")
        self._level = level
        self._rows: dict[str, tuple[QLabel, QWidget, _Section]] = {}
        self._resets: dict[str, QToolButton] = {}                  # key -> its reset button
        self._below: dict[str, QWidget] = {}        # key -> its table, on a row of its own
        self._labels: list[QLabel] = []                            # the label column
        self._shown: dict[str, bool] = {}
        # merged rows (task 8.5): name -> (label, field, section, reset); both settings keep their
        # own (never listed) rows as the values
        self._merged: dict[str, tuple[QLabel, MergedField, _Section, QToolButton]] = {}
        self._merged_shown: dict[str, bool] = {}
        self._solid_ok = True                                  # Fill may say "solid" (not on a shell)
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
        self._search.setAccessibleName("Search settings")
        self._search.setToolTip("Type part of a setting's name to show only the settings that match")
        self._search.textChanged.connect(self._filter)
        # A search that matches a machine setting says where it is (its window).
        self._machine_hint = QPushButton("")
        self._machine_hint.setObjectName("quiet")
        self._machine_hint.setToolTip("Open the machine settings")
        self._machine_hint.setAccessibleName("Machine settings the search found")
        self._machine_hint.clicked.connect(self.open_machine_window)
        self._machine_hint.setVisible(False)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self._scroll = scroll
        scroll.setAccessibleName("Settings")
        scroll.setAccessibleDescription("Every setting of the part, grouped in sections")
        self._problems: dict[str, str] = {}    # key -> tooltip before the problem was marked

        inner = QWidget()
        inner.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        self._vbox = QVBoxLayout(inner)
        self._vbox.setSpacing(6)
        self._vbox.setContentsMargins(4, 4, 4, 4)

        self._build_from_schema()

        self._vbox.addStretch()
        scroll.setWidget(inner)

        # Settings undo: a snapshot of every widget once changes pause, kept as
        # a step in a History (the window shares one with the board, task 5.2).
        self._hist = History()
        self._restoring = False
        self._hist_timer = QTimer(self)
        self._hist_timer.setSingleShot(True)
        self._hist_timer.setInterval(600)
        self._hist_timer.timeout.connect(self._record)

        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(4)
        outer.addWidget(self._preset_box())
        outer.addLayout(self._level_switch())
        outer.addWidget(self._search)
        outer.addWidget(self._machine_hint)
        outer.addWidget(scroll)

        self._update_shape_visibility()
        self._fit_labels()
        self._last = self.snapshot()
        # What Reset to Defaults restores: every setting as the panel starts.
        self._defaults = dict(self.get_params(), layup_seq=self.layup_edit.text(),
                              bed_x=self.bed_x_spin.value(), bed_y=self.bed_y_spin.value(),
                              z_max=self.z_max_spin.value(), bed_margin=self.margin_spin.value())

    def _preset_box(self):
        """The three preset pickers: Part, Fibre & resin, Machine."""
        from cfrp_app.presets import PRESET_KINDS

        from .preset_picker import PresetPicker
        box = QWidget()
        box.setObjectName("presetBox")
        col = QVBoxLayout(box)
        col.setContentsMargins(4, 4, 4, 4)
        col.setSpacing(4)
        self.presets: dict[str, PresetPicker] = {}
        for kind in PRESET_KINDS:
            # a saved part keeps its outline and STL file too (one list with the Library, D2)
            whole = (lambda: {**self.get_params(), **self.preset_values()}) if kind == "part" else None
            picker = PresetPicker(kind, self.preset_values, self.load_params, save_values=whole)
            self._labels.append(picker.label)
            self.presets[kind] = picker
            col.addWidget(picker)
        self.presets["machine"].add_first_action("Machine settings…", self.open_machine_window)
        self.params_changed.connect(self._update_presets)
        return box

    def preset_values(self) -> dict:
        """Every single-value setting as a preset stores it (`schema.to_param`)."""
        return {s.key: schema.to_param(s, self.setting(s.key)) for s in schema.SETTINGS
                if s.kind not in ("file", "outline")}

    def _update_presets(self):
        values = self.preset_values()
        for picker in self.presets.values():
            picker.update_status(values)

    def _level_switch(self):
        """Simple | Advanced | Expert: how many settings are listed."""
        row = QHBoxLayout()
        row.setSpacing(0)
        shows = QLabel("Show")
        shows.setObjectName("hint")
        row.addWidget(shows)
        row.addSpacing(8)
        group = QButtonGroup(self)
        group.setExclusive(True)
        self._level_buttons: dict[str, QToolButton] = {}
        names = ("segLeft", "segMid", "segRight")
        for name, level in zip(names, schema.LEVELS, strict=True):
            b = QToolButton()
            b.setObjectName(name)
            b.setText(_LEVEL_TEXT[level])
            b.setCheckable(True)
            b.setChecked(level == self._level)
            b.setToolTip({"simple": "The settings most parts need",
                          "advanced": "Also the settings for tuning a part",
                          "expert": "Every setting (search always finds every setting)"}[level])
            b.clicked.connect(lambda _=False, lv=level: self.set_level(lv))
            group.addButton(b)
            self._level_buttons[level] = b
            row.addWidget(b)
        one_tab_stop(group.buttons())
        row.addStretch(1)
        return row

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
            elif isinstance(w, _TEXT):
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
                elif isinstance(w, _TEXT):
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
        step = None
        if cur != self._last:
            step = _SettingsStep("Change settings", self, self._last, cur)
            self._hist.record(step)
        self._last = cur
        if step is not None:
            self.step_recorded.emit(step)

    def take_linked(self, change) -> _SettingsStep | None:
        """Run `change`, which follows a step made elsewhere (the board's,
        task 5.3a), without making a step of its own; returns it so the
        window can join it to that step (None when nothing changed)."""
        self.flush_history()
        old = self._last
        change()
        self._hist_timer.stop()
        new = self.snapshot()
        self._last = new
        return _SettingsStep("Change settings", self, old, new) if new != old else None

    def _go_to(self, snap: dict) -> None:
        """Undo / redo of a settings step."""
        self._last = snap
        self.restore(snap)

    def use_history(self, history: History) -> None:
        """Keep settings steps in `history` (the window's, shared with the board)."""
        self._hist = history

    def flush_history(self) -> None:
        """Record the edit still being typed, so it is a step before an undo."""
        if self._hist_timer.isActive():
            self._hist_timer.stop()
            self._record()

    def start_history(self) -> None:
        """The settings now are where undo stops (e.g. after start-up)."""
        self._hist_timer.stop()
        self._hist.clear()
        self._last = self.snapshot()

    def can_undo(self) -> bool:
        return self._hist.can_undo or (self._hist_timer.isActive() and self.snapshot() != self._last)

    def undo_settings(self) -> bool:
        """Back to before the last change (in a shared history: the last step,
        settings or board). False if none."""
        self.flush_history()
        return self._hist.undo(None) is not None

    def redo_settings(self) -> bool:
        return self._hist.redo(None) is not None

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
        if self._hist_timer.isActive():               # keep the edit in progress, so Undo brings it back
            self._hist_timer.stop()
            self._record()
        self._custom = {}
        self.custom_lbl.setText("no outline yet")
        self.load_params(self.defaults())
        self._record()                                # the reset is one undo step

    # ------------------------------------------------------------------
    # Row registry
    # ------------------------------------------------------------------
    def _section(self, title, listed=True):
        """A section; `listed` puts it in the panel's list (else its window holds it)."""
        sec = _Section(title)
        self._sections.append(sec)
        if listed:
            self._vbox.addWidget(sec)
        return sec

    def _build_machine_window(self, sec: _Section) -> None:
        """The machine preset's settings in a window of their own (task 8.2, U2):
        every row at every level, opened from the Machine preset's menu."""
        from PySide6.QtWidgets import QDialog, QDialogButtonBox
        win = QDialog(self)
        win.setObjectName("machineWindow")
        win.setWindowTitle("Machine settings")
        win.setModal(False)
        win.setMinimumWidth(380)
        lay = QVBoxLayout(win)
        note = QLabel("The bed, the UV light and the purge and approach moves of the machine in use. "
                      "They are saved with the Machine preset, not with the part.")
        note.setObjectName("hint")
        note.setWordWrap(True)
        lay.addWidget(note)
        sec._header.setVisible(False)            # the window's title names it
        sec.set_open(True)
        lay.addWidget(sec)
        buttons = QDialogButtonBox(QDialogButtonBox.Close)
        buttons.rejected.connect(win.close)
        buttons.button(QDialogButtonBox.Close).setToolTip("Close the machine settings (changes are kept)")
        lay.addWidget(buttons)
        self.machine_window = win
        self._machine_sec = sec

    def open_machine_window(self) -> None:
        """Show the machine settings (the Machine preset's menu, a search hit)."""
        self.machine_window.show()
        self.machine_window.raise_()
        self.machine_window.activateWindow()

    def listed_sections(self) -> list[str]:
        """The sections in the panel's list (the machine's are in their window)."""
        return [sec.title for sec in self._sections if sec is not self._machine_sec]

    def machine_note(self) -> str:
        """The line under the search box naming machine settings it found ("" when none)."""
        return "" if self._machine_hint.isHidden() else self._machine_hint.text()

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
        names = [(lbl.text().strip(), key) for key, (lbl, _w, _s) in self._rows.items() if lbl.text().strip()]
        names += [(old.split(" (")[0], key) for key, old in schema.OLD_LABELS.items() if key in self._rows]
        labels = sorted(names, key=lambda t: -len(t[0]))       # core messages still use the old names
        for label, key in labels:
            if key in keys:
                continue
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
        marked = set()
        for key in keys:
            lbl, w, sec = self._row_widgets(key)
            if id(w) in marked:                       # both settings of one merged row
                continue
            marked.add(id(w))
            self._problems[key] = w.toolTip()
            set_problem(lbl, True)
            set_problem(w, True)
            w.setToolTip(f"<b>Problem:</b> {message}<br><br>{w.toolTip()}")
            sec.set_open(True)
        listed = [k for k in keys if self._rows[k][2] is not self._machine_sec]
        if listed:
            self._scroll.ensureWidgetVisible(self._row_widgets(listed[0])[1], 0, 40)
        return keys

    def _row_widgets(self, key: str):
        """(label, field, section) of the row a setting is edited in: its
        merged row for the settings of one (task 8.5)."""
        m = schema.MERGED_BY_KEY.get(key)
        if m is not None:
            lbl, field, sec, _reset = self._merged[m.name]
            return lbl, field, sec
        return self._rows[key]

    def clear_problems(self):
        for key, tip in self._problems.items():
            lbl, w, _ = self._row_widgets(key)
            set_problem(lbl, False)
            set_problem(w, False)
            w.setToolTip(tip)
        self._problems = {}

    def _add(self, sec, s: schema.Setting, widget):
        """One setting row: the label (one column, wraps rather than cut
        off), then the field and its reset button."""
        lbl = _RowLabel(s.short)
        lbl.setObjectName("settingLabel")
        lbl.setWordWrap(True)
        self._labels.append(lbl)
        cell = QWidget()
        cell.setObjectName("settingCell")
        row = QHBoxLayout(cell)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(4)
        widget.setAccessibleName(s.short)                # the label is not its buddy: it sits outside the cell
        if s.kind == "bool":
            lbl.clicked.connect(lambda w=widget: w.isEnabled() and w.toggle())
            row.addWidget(widget)
            row.addStretch(1)
        elif isinstance(widget, TextTable):          # the table gets the pane's width, under its label
            row.addStretch(1)
        else:
            row.addWidget(widget, 1)
        reset = self._reset_button(s.short, lambda _=False, k=s.key: self.reset_setting(k))
        row.addWidget(reset)
        sec.form.addRow(lbl, cell)
        if isinstance(widget, TextTable):
            sec.form.addRow(widget)
            self._below[s.key] = widget
        self._rows[s.key] = (lbl, widget, sec)
        self._resets[s.key] = reset
        self._shapes[s.key] = frozenset(s.shapes) if s.shapes is not None else None
        if s.when:
            self._show_when[s.key] = lambda p, pairs=s.when: any(p.get(k) == v for k, v in pairs)
        tip = self._help(s.key)
        lbl.setToolTip(tip)
        widget.setToolTip(tip)
        if s.key in _ATTR:
            setattr(self, _ATTR[s.key], widget)
        return widget

    @staticmethod
    def _reset_button(name: str, slot) -> QToolButton:
        reset = QToolButton()
        reset.setObjectName("resetBtn")
        set_icon(reset, "reset", role="info")
        reset.setFixedSize(22, 22)
        reset.setAccessibleName(f"Reset {name}")
        reset.setToolTip("Back to the default")
        reset.clicked.connect(slot)
        keep = reset.sizePolicy()
        keep.setRetainSizeWhenHidden(True)
        reset.setSizePolicy(keep)
        reset.setVisible(False)
        return reset

    def _add_merged(self, sec, m: schema.Merged):
        """A row that edits two settings (Fill, Bend radius, Layer height
        growth, the pauses): its label, its field and its reset button."""
        lbl = _RowLabel(m.label)
        lbl.setObjectName("settingLabel")
        lbl.setWordWrap(True)
        self._labels.append(lbl)
        cell = QWidget()
        cell.setObjectName("settingCell")
        row = QHBoxLayout(cell)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(4)
        field = MergedField(m)
        field.edited.connect(lambda shown, m=m: self._merged_edit(m, shown))
        if field.check is not None:                       # the label flips the switch, as a switch row's does
            lbl.clicked.connect(lambda f=field: f.isEnabled() and f.check.toggle())
        row.addWidget(field, 1)
        reset = self._reset_button(m.label, lambda _=False, n=m.name: self.reset_merged(n))
        row.addWidget(reset)
        sec.form.addRow(lbl, cell)
        self._merged[m.name] = (lbl, field, sec, reset)

    def _merged_values(self, m: schema.Merged) -> dict:
        return {k: self.setting(k) for k in m.keys}

    def _set_quietly(self, values: dict) -> None:
        """Set fields without their signals (the caller emits once)."""
        for key, value in values.items():
            w = self._rows[key][1]
            w.blockSignals(True)
            if isinstance(w, QCheckBox):
                w.setChecked(bool(value))
            else:
                w.setValue(value)
            w.blockSignals(False)

    def _merged_edit(self, m: schema.Merged, shown) -> None:
        values = schema.merged_split(m, shown)
        if m.kind == "solid_or_value" and not self._solid_ok:     # a shell: only the track count
            values = {m.keys[0]: shown}
        self._set_quietly(values)
        self._emit()

    def _plain_label(self, text):
        lbl = QLabel(text)
        lbl.setObjectName("settingLabel")
        lbl.setWordWrap(True)
        self._labels.append(lbl)
        return lbl

    @staticmethod
    def _help(key: str) -> str:
        level = _LEVEL_TIP[schema.BY_KEY[key].level]
        help_text = HELP.get(key, "")
        return f"{help_text}<br><br><i>{level}</i>" if level else help_text

    def _field(self, s: schema.Setting):
        """The input widget for one schema row, wired to `_emit`."""
        if s.kind == "float":
            w = _spin(s.lo, s.hi, s.step, s.default, s.decimals, s.unit)
            w.valueChanged.connect(self._emit)
        elif s.kind == "int":
            w = _ispin(int(s.lo), int(s.hi), int(s.default), s.unit)
            if s.key == "hub_screw":
                w.setPrefix("M")
            w.valueChanged.connect(self._emit)
        elif s.kind == "bool":
            w = QCheckBox()
            w.setChecked(bool(s.default))
            w.toggled.connect(self._emit)
        elif s.kind == "choice":
            w = ElidingComboBox(schema.CHOICE_NAMES if s.key in _PATTERN_LISTS else None, min_chars=10)
            w.addItems(list(s.choices))
            w.setCurrentText(str(s.default))
            w.currentTextChanged.connect(self._on_shape_changed if s.key == "shape" else self._emit)
        elif s.kind == "text" and s.key in text_tables.TABLES:
            w = TextTable(s.key, s.short)
            w.setText(str(s.default))
            (w.editingFinished if s.key in _EDIT_ON_FINISH else w.textChanged).connect(self._emit)
        elif s.kind == "text":
            w = QLineEdit(str(s.default))
            w.setPlaceholderText(s.placeholder)
            (w.editingFinished if s.key in _EDIT_ON_FINISH else w.textChanged).connect(self._emit)
        elif s.kind == "outline":
            w = self._outline_field()
        elif s.kind == "file":
            w = self._stl_field()
        else:
            raise ValueError(f"{s.key}: no field for kind {s.kind!r}")
        if s.off_text and isinstance(w, (QSpinBox, QDoubleSpinBox)):
            w.setSpecialValueText(s.off_text)
        return w

    def _outline_field(self):
        """Custom Outline: what is loaded, and the button to the Board editor."""
        box = QWidget()
        row = QHBoxLayout(box)
        row.setContentsMargins(0, 0, 0, 0)
        self.custom_lbl = QLabel("no outline yet")
        self.custom_lbl.setObjectName("hint")
        self.custom_lbl.setWordWrap(True)
        self.custom_lbl.setMinimumWidth(60)
        self.custom_btn = QPushButton("Edit…")
        self.custom_btn.setFixedWidth(64)
        self.custom_btn.setToolTip("Draw or change the outline in the outline editor")
        self.custom_btn.clicked.connect(self.open_editor_requested.emit)
        row.addWidget(self.custom_lbl, 1)
        row.addWidget(self.custom_btn)
        return box

    def _stl_field(self):
        box = QWidget()
        row = QHBoxLayout(box)
        row.setContentsMargins(0, 0, 0, 0)
        self.stl_path_edit = QLineEdit()
        self.stl_path_edit.setPlaceholderText("Select an STL file…")
        self.stl_path_edit.setReadOnly(True)
        self.stl_path_edit.setAccessibleName("STL file")
        self.stl_path_edit.setMinimumWidth(60)
        self.stl_browse_btn = QPushButton("Browse…")
        self.stl_browse_btn.setFixedWidth(70)
        self.stl_browse_btn.setToolTip("Choose an STL or OBJ file (also File > Import STL / OBJ…)")
        self.stl_browse_btn.clicked.connect(self._browse_stl)
        row.addWidget(self.stl_path_edit)
        row.addWidget(self.stl_browse_btn)
        return box

    def _build_from_schema(self):
        """Every section and row, in schema order; each section is one preset's
        settings. The machine's go into their own window."""
        for title in schema.SECTIONS:
            sec = self._section(title, listed=title != _WINDOWED)
            for s in schema.SETTINGS:
                if s.section != title:
                    continue
                m = schema.MERGED_BY_KEY.get(s.key)
                if m is not None and m.name not in self._merged:      # the merged row, where its first setting was
                    self._add_merged(sec, m)
                self._add(sec, s, self._field(s))
                if s.key == "infill_type":
                    self.infill_hint = QLabel("")
                    self.infill_hint.setObjectName("caution")
                    self.infill_hint.setWordWrap(True)
                    self.infill_hint.setMinimumWidth(60)
                    self.infill_hint.setVisible(False)
                    sec.form.addRow(self._plain_label(""), self.infill_hint)
            if title in _CLOSED:
                sec.set_open(False)
            if title == _WINDOWED:
                self._build_machine_window(sec)

    # ------------------------------------------------------------------
    # Levels, modified values and the label column
    # ------------------------------------------------------------------
    def level(self) -> str:
        """simple, advanced or expert: the rows listed (search finds all)."""
        return self._level

    def focus_setting(self, key: str) -> bool:
        """Bring the setting into view and give its field the focus (the command
        palette). One above the level shown raises the level; a search that hides
        it is cleared. False when it does not apply to this part."""
        if key not in self._rows:
            return False
        m = schema.MERGED_BY_KEY.get(key)
        if m is not None:
            return self._focus_merged(m)
        if self._rows[key][2] is self._machine_sec:
            if not self._shown.get(key):
                return False
            self.open_machine_window()
            self._rows[key][1].setFocus(Qt.ShortcutFocusReason)
            return True
        s = schema.BY_KEY[key]
        if not self._shown.get(key) and self._search_text:
            self._search.clear()
        if not self._shown.get(key) and schema.LEVELS.index(s.level) > schema.LEVELS.index(self._level):
            self.set_level(s.level)
        if not self._shown.get(key):
            return False
        lbl, widget, sec = self._rows[key]
        sec.set_open(True)
        self._scroll.ensureWidgetVisible(widget, 0, 40)
        widget.setFocus(Qt.ShortcutFocusReason)
        return True

    def _focus_merged(self, m: schema.Merged) -> bool:
        if not self._merged_shown.get(m.name) and self._search_text:
            self._search.clear()
        low = min((schema.BY_KEY[k].level for k in m.keys), key=schema.LEVELS.index)
        if not self._merged_shown.get(m.name) and schema.LEVELS.index(low) > schema.LEVELS.index(self._level):
            self.set_level(low)
        if not self._merged_shown.get(m.name):
            return False
        _lbl, field, sec, _reset = self._merged[m.name]
        sec.set_open(True)
        self._scroll.ensureWidgetVisible(field, 0, 40)
        field.box.setFocus(Qt.ShortcutFocusReason)
        return True

    def set_level(self, level: str) -> None:
        if level not in schema.LEVELS:
            raise ValueError(f"level must be one of {schema.LEVELS}, not {level!r}")
        self._level_buttons[level].setChecked(True)
        if level != self._level:
            self._level = level
            self._apply_states()
            self.level_changed.emit(level)

    def is_modified(self, key: str) -> bool:
        """The setting differs from its default."""
        s = schema.BY_KEY[key]
        if s.kind in ("outline", "file"):
            return False
        value = self.setting(key)
        if s.kind == "float":
            return abs(value - s.default) > 0.5 * 10 ** -(s.decimals or 0)
        return value != s.default

    def commit_setting(self, key: str, value) -> None:
        """Set a setting as one undo step of its own, even right after
        typing (a click: reset, a Layer Stack edit). Typing is merged."""
        if self._hist_timer.isActive():
            self._hist_timer.stop()
            self._record()
        self.set_setting(key, value)
        self._hist_timer.stop()
        self._record()

    def reset_setting(self, key: str) -> None:
        """One setting back to its default (its own undo step)."""
        self.commit_setting(key, schema.BY_KEY[key].default)

    def reset_merged(self, name: str) -> None:
        """Both settings of a merged row back to their defaults (one undo step)."""
        m = next(m for m in schema.MERGED if m.name == name)
        if self._hist_timer.isActive():
            self._hist_timer.stop()
            self._record()
        self._set_quietly({k: schema.BY_KEY[k].default for k in m.keys})
        self._emit()
        self._hist_timer.stop()
        self._record()

    def set_merged(self, name: str, shown) -> None:
        """Edit a merged row as a user would: 0 = solid / off, a number, a
        Bend radius choice, or (on, % per layer) for Layer height growth."""
        _lbl, field, _sec, _reset = self._merged[name]
        if field.m.kind == "choice" and shown not in field.m.choices:
            raise ValueError(f"{name}: {shown!r} is not one of the choices")
        self._merged_edit(field.m, shown)

    def merged_row_shown(self, name: str) -> bool:
        return self._merged_shown.get(name, False)

    def merged_text(self, name: str) -> str:
        """What the row shows ("solid", "5 tracks", "off", "Strict" …)."""
        return self._merged[name][1].text()

    def merged_minimum(self, name: str):
        return self._merged[name][1].minimum()

    def merged_names(self) -> list[str]:
        return list(self._merged)

    def modified_marked(self, key: str) -> bool:
        """The row's label shows the "changed from default" style."""
        return self._rows[key][0].property("modified") == "true"

    def table(self, key: str) -> TextTable:
        """The table of a list setting (Hold Points, PA Table, Bolt Holes,
        Drill After Curing): its rows, add_row, remove_row, set_cell."""
        w = self._widget(key)
        if not isinstance(w, TextTable):
            raise TypeError(f"{key!r} is not a table setting")
        return w

    def click_label(self, key: str) -> None:
        """Click a row's label (a switch's label flips it)."""
        lbl = self._rows[key][0]
        if isinstance(lbl, _RowLabel):
            lbl.clicked.emit()

    @staticmethod
    def _default_text(s: schema.Setting) -> str:
        if s.kind == "bool":
            return "on" if s.default else "off"
        if s.off_text and s.default == s.lo:
            return s.off_text
        if s.kind == "float":
            return f"{s.default:.{s.decimals or 0}f} {s.unit}".strip()
        return f"{s.default} {s.unit}".strip() if s.default != "" else "empty"

    def reset_shown(self, key: str) -> bool:
        return self._resets[key].isVisibleTo(self)

    def shown_choice(self, key: str) -> str:
        """The name a choice field shows ("Spiral" for the stored
        "Archimedean (Concentric Spiral)")."""
        return self._widget(key).shown_name()

    def label_cut_off(self) -> list[str]:
        """Keys of listed rows whose label does not fit its column."""
        out = []
        for key, (lbl, _w, _sec) in self._rows.items():
            too_tall = lbl.heightForWidth(lbl.width()) > lbl.height() + 1
            fm = lbl.fontMetrics()                                            # a word longer than the column
            too_wide = max((fm.horizontalAdvance(w) for w in lbl.text().split()), default=0) > lbl.width()
            if self._shown.get(key) and (too_tall or too_wide):
                out.append(key)
        for name, (lbl, _f, _s, _r) in self._merged.items():
            fm = lbl.fontMetrics()
            too_tall = lbl.heightForWidth(lbl.width()) > lbl.height() + 1
            too_wide = max((fm.horizontalAdvance(w) for w in lbl.text().split()), default=0) > lbl.width()
            if self._merged_shown.get(name) and (too_tall or too_wide):
                out.append(name)
        return out

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._fit_labels()

    def _fit_labels(self):
        """One label column for every section: about 40 % of the panel,
        labels wrap within it."""
        width = max(_LABEL_MIN, min(_LABEL_MAX, int(self.width() * 0.4)))
        for lbl in self._labels:
            lbl.setFixedWidth(width)
            lbl.setMinimumHeight(max(_ROW_H, lbl.heightForWidth(width)))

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
        if isinstance(w, _TEXT):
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
        elif isinstance(w, _TEXT):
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
        return self._row_widgets(key)[0].property("problem") == "true"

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
        levels = schema.LEVELS[: schema.LEVELS.index(self._level) + 1]
        self._shown = {}
        machine_hits = []
        for key, (lbl, widget, sec) in self._rows.items():
            s = schema.BY_KEY[key]
            shapes = self._shapes.get(key)
            when = self._show_when.get(key)
            listed = (shapes is None or shape in shapes) and (when is None or bool(when(params)))
            listed_row = listed and key not in EDITED_ELSEWHERE and key not in schema.MERGED_BY_KEY
            if text:            # a search finds a setting at any level
                hit = (text in lbl.text().lower() or text in s.label.lower() or text in s.old.lower()
                       or text in HELP.get(key, "").lower() or text in key)
            else:
                hit = s.level in levels
            windowed = sec is self._machine_sec
            if windowed:        # its window lists every machine setting; a search points to it
                if text and hit and listed_row:
                    machine_hits.append(s.short)
                hit = True
            shown = listed_row and hit
            self._shown[key] = shown
            sec.form.setRowVisible(lbl, shown)
            if key in self._below:
                sec.form.setRowVisible(self._below[key], shown)
            st = f_states.get(key)
            enabled = listed and (st is None or st.enabled)
            lbl.setEnabled(enabled)
            widget.setEnabled(enabled)
            help_text = self._help(key)
            reason = st.reason if st is not None and not st.enabled else "It belongs to another kind of part."
            tip = help_text if enabled else f"<b>Not used here.</b> {reason}<br><br>{help_text}"
            if key not in self._problems:
                lbl.setToolTip(tip)
                widget.setToolTip(tip)
            reset = self._resets[key]
            modified = self.is_modified(key)
            reset.setVisible(modified)
            reset.setEnabled(enabled)
            reset.setToolTip(f"Back to the default: {self._default_text(s)}" if modified else "Back to the default")
            if (lbl.property("modified") == "true") != modified:
                lbl.setProperty("modified", "true" if modified else "false")
                lbl.style().unpolish(lbl)
                lbl.style().polish(lbl)
            if shown and not enabled:
                unused[sec.title] += 1
        self._apply_merged_states(params, f_states, text, unused)
        for sec in self._sections:
            if sec is self._machine_sec:
                continue
            any_shown = (any(self._shown[k] for k, (_l, _w, s) in self._rows.items() if s is sec)
                         or any(self._merged_shown[n] for n, (_l, _f, s, _r) in self._merged.items() if s is sec))
            sec.setVisible(any_shown)
            sec.set_unused(unused[sec.title])
            if text and any_shown:
                sec.set_open(True)
        more = f" + {len(machine_hits) - 2} more" if len(machine_hits) > 2 else ""
        self._machine_hint.setText(f"Found in Machine settings: {', '.join(machine_hits[:2])}{more}  ›"
                                   if machine_hits else "")
        self._machine_hint.setVisible(bool(machine_hits))
        # One field, two meanings: a shell's height, or the Mushroom's stem top.
        self._rows["stem_height"][0].setText(
            "Stem top (abs. Z)" if shape in MUSHROOM else "Blade length" if shape == BLADE else "Height (Z)")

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
        self.infill_hint.setText(f"Caution: {hint}" if hint else "")
        self.infill_hint.setVisible(bool(hint))
        self._rows["infill_type"][2].form.setRowVisible(self.infill_hint, bool(hint) and self._shown["infill_type"])

    def _apply_merged_states(self, params, f_states, text, unused):
        """The merged rows: listed when either setting is (for this part),
        enabled when either is, the value from the two settings' fields."""
        shape = params["shape"]
        self._merged_shown = {}
        for name, (lbl, field, sec, reset) in self._merged.items():
            m = field.m
            members = [schema.BY_KEY[k] for k in m.keys]
            by_shape = {k: self._shapes.get(k) is None or shape in self._shapes[k] for k in m.keys}
            listed = any(by_shape.values())
            if text:
                hit = (text in m.label.lower() or text in MERGED_HELP.get(name, "").lower()
                       or any(text in s.label.lower() or text in s.old.lower() or text in s.key
                              for s in members))
            else:
                low = min(schema.LEVELS.index(s.level) for s in members)
                hit = low <= schema.LEVELS.index(self._level)
            shown = listed and hit
            self._merged_shown[name] = shown
            sec.form.setRowVisible(lbl, shown)
            usable = {k: by_shape[k] and (f_states.get(k) is None or f_states[k].enabled) for k in m.keys}
            enabled = any(usable.values())
            if m.kind == "solid_or_value":
                self._solid_ok = usable[m.keys[1]]
                field.set_solid_allowed(self._solid_ok)
            values = self._merged_values(m)
            shown_value = schema.merged_shown(m, values)
            if m.kind == "solid_or_value" and not self._solid_ok:
                shown_value = values[m.keys[0]]
            field.set_shown(shown_value)
            if m.kind == "choice":
                strict = f_states.get(m.keys[1])
                field.set_choice_enabled(m.choices[0], strict is None or strict.enabled,
                                         "" if strict is None or strict.enabled else strict.reason)
                zz = field_states({**params, m.keys[1]: False}).get(m.keys[0])
                field.set_choice_enabled(m.choices[1], zz is None or zz.enabled,
                                         "" if zz is None or zz.enabled else zz.reason)
            field.set_usable(enabled)
            lbl.setEnabled(enabled)
            level = _LEVEL_TIP[min((s.level for s in members), key=schema.LEVELS.index)]
            help_text = MERGED_HELP.get(name, "")
            help_text = f"{help_text}<br><br><i>{level}</i>" if level else help_text
            reasons = [f_states[k].reason for k in m.keys if f_states.get(k) is not None and not f_states[k].enabled]
            reason = reasons[0] if reasons else "It belongs to another kind of part."
            tip = help_text if enabled else f"<b>Not used here.</b> {reason}<br><br>{help_text}"
            if not any(k in self._problems for k in m.keys):
                lbl.setToolTip(tip)
                field.set_tip(tip)
            modified = any(self.is_modified(k) for k in m.keys)
            reset.setVisible(modified)
            reset.setEnabled(enabled)
            reset.setToolTip("Back to the default: " + field_default_text(m) if modified else "Back to the default")
            if (lbl.property("modified") == "true") != modified:
                lbl.setProperty("modified", "true" if modified else "false")
                lbl.style().unpolish(lbl)
                lbl.style().polish(lbl)
            if shown and not enabled:
                unused[sec.title] += 1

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

    def apply_part_outline(self, values: dict, name: str = "") -> None:
        """The part from the board (one outline, task 5.3a): Custom Outline
        with the board's outline, holes and their marks, exactly
        (`cfrp_app.outline_link.part_for_board`)."""
        for edit, key in ((self.bolt_edit, "bolt_holes"), (self.drill_edit, "drill_holes")):
            edit.blockSignals(True)
            edit.setText(values[key])
            edit.blockSignals(False)
        self.set_custom_outline(values["custom_outline"], values["custom_holes"], name)
        if values["hole_ring_counts"]:
            self._custom["hole_ring_counts"] = [int(k) for k in values["hole_ring_counts"]]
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
        for key in _SCALED_KEYS:                       # the stored units (g/mm, g/mm³, PWM, mm/min)
            params[key] = schema.to_param(schema.BY_KEY[key], self.setting(key))
        if shape == "Custom Outline":
            params.update(self._custom)
        return params

    def get_machine(self):
        """Machine profile from the machine settings (their own window)."""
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
                    elif isinstance(widget, _TEXT):
                        widget.setText(str(p[key]))
                    else:
                        widget.setValue(cast(p[key]))
                finally:
                    widget.blockSignals(False)

        p = {**p, **{k: schema.from_param(schema.BY_KEY[k], p[k]) for k in _SCALED_KEYS
                     if p.get(k) is not None}}           # stored units -> the units shown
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
        _set(self.uv_spin, "uv")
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
