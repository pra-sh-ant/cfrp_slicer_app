"""The fibre Layer Stack editor (remake plan task 2.5), beside the 3D view in
Prepare: the part's height ranges as groups on a vertical bar, bottom
first, drawn to scale. Between groups the part's own settings apply.
(The Board editor's ink layers are `layer_stack_ui.py`.)

Click a group to edit it below the bar (heights, pattern, layup, Edge
Rings, solid / sparse); click a gap of the part's own to add a group
there. Add, Split, Merge up and Delete work on the selected group. Every
edit writes the `height_ranges` setting (cfrp_app.layer_stack), so it is
one undo step, and projects, presets and the slicer see what they always
saw.
"""
from __future__ import annotations

from PySide6.QtCore import QEvent, QRectF, Qt, Signal
from PySide6.QtGui import QFont, QPainter, QPen
from PySide6.QtWidgets import (
    QComboBox,
    QDoubleSpinBox,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QSizePolicy,
    QSpinBox,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from cfrp_app import layer_stack as ls
from cfrp_app import schema

from .design.runtime import color as theme_color
from .design.runtime import manager as theme_manager

_OWN = "Part's own"
_FLAT_HEIGHT = schema.FLAT | schema.CUSTOM          # shapes whose height is layers x layer height
_MIN_BLOCK = 22                                     # px: a group stays clickable however thin


def _angles(text: str) -> tuple[float, ...]:
    parts = text.replace("/", " ").replace(",", " ").split()
    try:
        return tuple(float(a) for a in parts)
    except ValueError:
        raise ValueError("Write the layup as angles, e.g. 45/-45 (empty: the part's own).") from None


class _Bar(QWidget):
    """The stack drawn bottom-up: groups and the part's own gaps."""
    picked = Signal(int)            # a group's index
    gap_picked = Signal(float)      # a height (mm) inside a gap

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setMinimumSize(120, 220)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        self.setFocusPolicy(Qt.StrongFocus)
        self.setAccessibleName("Layer stack")
        self.setAccessibleDescription("The part's height bottom-up: each group of layers with its own fibre "
                                      "settings, and the gaps between them. Up and down arrows choose a group")
        self.groups: list[ls.Group] = []
        self.total = 1.0
        self.selected = -1
        self.part_pattern = ""
        self.part_layup: tuple[float, ...] = ()
        self._rects: list[tuple[QRectF, str, object]] = []    # (rect, "group"/"gap", index or (lo, hi))

    def show_stack(self, groups, total, selected, part_pattern, part_layup):
        self.groups, self.total, self.selected = list(groups), total, selected
        self.part_pattern, self.part_layup = part_pattern, part_layup
        self.update()

    def top(self) -> float:
        return max([self.total, *(g.to_mm for g in self.groups)]) or 1.0

    def _y(self, mm, area: QRectF) -> float:
        return area.bottom() - (mm / self.top()) * area.height()

    def blocks(self, area: QRectF | None = None):
        """(rect, kind, ref) for every gap and group, as drawn."""
        area = area or self._area()
        out = [(lo, hi, "gap", (lo, hi)) for lo, hi in ls.gaps_in(self.groups, self.total)]
        out += [(g.from_mm, g.to_mm, "group", i) for i, g in enumerate(self.groups)]
        rects = []
        for lo, hi, kind, ref in out:
            y0, y1 = self._y(hi, area), self._y(lo, area)
            if y1 - y0 < _MIN_BLOCK:
                y0 = y1 - _MIN_BLOCK
            rects.append((QRectF(area.left(), y0, area.width(), y1 - y0), kind, ref))
        return rects

    def _area(self) -> QRectF:
        return QRectF(self.rect()).adjusted(34, 8, -4, -8)

    def paintEvent(self, _event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        small = QFont(self.font())
        if small.pixelSize() > 0:                    # the style sheet sets sizes in px
            small.setPixelSize(max(11, small.pixelSize() - 1))
        else:
            small.setPointSizeF(max(8.0, small.pointSizeF() - 1))
        area = self._area()
        p.setPen(theme_color("text_muted"))
        p.setFont(small)
        p.drawText(QRectF(0, area.bottom() - 8, 30, 16), Qt.AlignRight | Qt.AlignVCenter, "0")
        p.drawText(QRectF(0, area.top() - 8, 30, 16), Qt.AlignRight | Qt.AlignVCenter, f"{self.top():g}")
        p.drawText(QRectF(0, area.top() + 8, 30, 16), Qt.AlignRight | Qt.AlignVCenter, "mm")
        self._rects = self.blocks(area)
        for rect, kind, ref in self._rects:
            r = rect.adjusted(0, 1, 0, -1)
            if kind == "gap":
                p.setPen(QPen(theme_color("border_control"), 1, Qt.DashLine))
                p.setBrush(theme_color("surface_alt"))
                p.drawRoundedRect(r, 4, 4)
                p.setPen(theme_color("text_muted"))
                own = ls.describe(ls.Group(0, 1), self.part_pattern, self.part_layup)
                label = f"Part's own\n{own}" if r.height() > 34 else "Part's own"
            else:
                sel = ref == self.selected
                p.setPen(QPen(theme_color("accent") if sel else theme_color("border_control"), 2 if sel else 1))
                p.setBrush(theme_color("info_bg"))
                p.drawRoundedRect(r, 4, 4)
                p.setPen(theme_color("text_strong") if sel else theme_color("text"))
                g = self.groups[ref]
                label = ls.describe(g, self.part_pattern, self.part_layup)
                if r.height() > 34:
                    label = f"{g.from_mm:g}–{g.to_mm:g} mm\n{label}"
            p.drawText(r.adjusted(6, 2, -4, -2), Qt.AlignLeft | Qt.AlignVCenter | Qt.TextWordWrap, label)
        p.end()

    def mousePressEvent(self, event):
        pos = event.position()
        for rect, kind, ref in reversed(self.blocks()):         # groups are drawn last, on top
            if rect.contains(pos):
                if kind == "group":
                    self.picked.emit(ref)
                else:
                    self.gap_picked.emit((ref[0] + ref[1]) / 2)
                return
        super().mousePressEvent(event)

    def keyPressEvent(self, event):
        if self.groups and event.key() in (Qt.Key_Up, Qt.Key_Down):
            order = sorted(range(len(self.groups)), key=lambda i: self.groups[i].from_mm)
            at = order.index(self.selected) if self.selected in order else -1
            at = min(len(order) - 1, at + 1) if event.key() == Qt.Key_Up else max(0, at - 1)
            self.picked.emit(order[at])
            return
        super().keyPressEvent(event)


class LayerStackPanel(QWidget):
    """The editor; `controls` is the settings panel it reads and writes."""
    folded = Signal(bool)           # True when only the "Layer stack" button shows

    def __init__(self, controls, parent=None):
        super().__init__(parent)
        self.setObjectName("layerStack")
        self.setAttribute(Qt.WA_StyledBackground, True)
        self._controls = controls
        self._groups: list[ls.Group] = []
        self._text = None                 # the text the groups came from (None: not read yet)
        self._selected = -1
        self._filling = False

        outer = QVBoxLayout(self)
        outer.setContentsMargins(6, 6, 6, 6)
        outer.setSpacing(6)
        self.toggle = QToolButton()
        self.toggle.setObjectName("quietToggle")
        self.toggle.setCheckable(True)
        self.toggle.setChecked(True)
        self.toggle.setText("Layer stack")
        self.toggle.setToolTip("Show or hide the layer stack (the part's height ranges)")
        self.toggle.toggled.connect(self.set_open)
        outer.addWidget(self.toggle, 0, Qt.AlignLeft)

        self.body = QWidget()
        body = QVBoxLayout(self.body)
        body.setContentsMargins(0, 0, 0, 0)
        body.setSpacing(6)
        self.bar = _Bar()
        self.bar.picked.connect(self.select)
        self.bar.gap_picked.connect(lambda mm: self.add_group(at_mm=mm))
        body.addWidget(self.bar, 1)
        self.note = QLabel("")
        self.note.setObjectName("hint")
        self.note.setWordWrap(True)
        body.addWidget(self.note)

        grid = QHBoxLayout()
        grid.setSpacing(4)
        self.add_btn = QPushButton("Add")
        self.add_btn.setToolTip("A new group over the part's own settings (or click a gap on the bar)")
        self.add_btn.clicked.connect(lambda: self.add_group())
        self.split_btn = QPushButton("Split")
        self.split_btn.setToolTip("Cut the selected group in two at its middle")
        self.split_btn.clicked.connect(lambda: self.split_group())
        self.merge_btn = QPushButton("Merge up")
        self.merge_btn.setToolTip("Join the selected group and the next one (with the selected group's settings)")
        self.merge_btn.clicked.connect(lambda: self.merge_group())
        self.del_btn = QPushButton("Delete")
        self.del_btn.setToolTip("Remove the selected group: the part's own settings apply there")
        self.del_btn.clicked.connect(lambda: self.delete_group())
        for b in (self.add_btn, self.split_btn, self.merge_btn, self.del_btn):
            grid.addWidget(b)
        body.addLayout(grid)

        self.editor = QWidget()
        form = QFormLayout(self.editor)
        form.setContentsMargins(0, 0, 0, 0)
        form.setVerticalSpacing(4)
        self.from_spin = self._mm_spin()
        self.to_spin = self._mm_spin()
        self.pattern_cb = QComboBox()
        self.pattern_cb.addItem(_OWN, None)
        for name in schema.INFILL_OPTIONS:
            self.pattern_cb.addItem(schema.CHOICE_NAMES.get(name, name), name)
        self.pattern_cb.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
        self.pattern_cb.setMinimumContentsLength(10)
        self.layup_edit = QLineEdit()
        self.layup_edit.setPlaceholderText("part's own, e.g. 45/-45")
        self.edge_spin = QSpinBox()
        self.edge_spin.setRange(-1, 5)
        self.edge_spin.setSpecialValueText(_OWN)
        self.edge_spin.setKeyboardTracking(False)
        self.fill_cb = QComboBox()
        for text, value in ((_OWN, None), ("Solid", True), ("Sparse", False)):
            self.fill_cb.addItem(text, value)
        self.from_spin.setToolTip("Height where the group starts")
        self.to_spin.setToolTip("Height where the group ends")
        self.pattern_cb.setToolTip("The fill pattern in this group (Part's own = the part's setting)")
        self.edge_spin.setToolTip("Edge Rings in this group (Part's own = the part's setting)")
        self.fill_cb.setToolTip("Solid or sparse fill in this group (Part's own = the part's setting)")
        form.addRow("From", self.from_spin)
        form.addRow("To", self.to_spin)
        form.addRow("Pattern", self.pattern_cb)
        form.addRow("Layup (°)", self.layup_edit)
        form.addRow("Edge Rings", self.edge_spin)
        form.addRow("Fill", self.fill_cb)
        self.from_spin.valueChanged.connect(lambda v: self._edit(from_mm=v))
        self.to_spin.valueChanged.connect(lambda v: self._edit(to_mm=v))
        self.pattern_cb.activated.connect(lambda _i: self._edit(infill_type=self.pattern_cb.currentData()))
        self.layup_edit.editingFinished.connect(self._layup_done)
        self.edge_spin.valueChanged.connect(lambda v: self._edit(edge_rings=None if v < 0 else v))
        self.fill_cb.activated.connect(lambda _i: self._edit(fill_solid=self.fill_cb.currentData()))
        body.addWidget(self.editor)
        self.message = QLabel("")
        self.message.setObjectName("caution")
        self.message.setWordWrap(True)
        self.message.setVisible(False)
        body.addWidget(self.message)
        self.clear_btn = QPushButton("Clear")
        self.clear_btn.setToolTip("Remove every group: the part's own settings everywhere")
        self.clear_btn.clicked.connect(self.clear)
        body.addWidget(self.clear_btn, 0, Qt.AlignLeft)
        outer.addWidget(self.body, 1)
        outer.addStretch(0)                          # folded: the button stays at the top

        controls.params_changed.connect(self.refresh)
        theme_manager().changed.connect(self._on_theme)   # bound: dropped with the widget
        self.refresh()

    def _on_theme(self, _theme) -> None:
        self.bar.update()

    @staticmethod
    def _mm_spin():
        w = QDoubleSpinBox()
        w.setRange(0, 2000)
        w.setDecimals(2)
        w.setSingleStep(0.2)
        w.setSuffix(" mm")
        w.setKeyboardTracking(False)
        return w

    # --- reading the settings ---------------------------------------------------
    def applies(self) -> bool:
        """Height ranges are listed for this part (flat, outline and STL)."""
        return self._controls.setting("shape") in schema.BY_KEY["height_ranges"].shapes

    def total_mm(self) -> float:
        c = self._controls
        if c.setting("shape") in _FLAT_HEIGHT:
            return round(c.setting("layers") * c.setting("layer_height"), 4)
        return 0.0                       # an STL part's height is known after slicing

    def groups(self) -> list[ls.Group]:
        return list(self._groups)

    def selected(self) -> int:
        return self._selected

    def message_text(self) -> str:
        return self.message.text() if not self.message.isHidden() else ""

    def refresh(self):
        """Read the setting again (after a load, an undo or another edit)."""
        self.setVisible(self.applies())
        text = self._controls.setting("height_ranges")
        if text != self._text:
            try:
                self._groups = ls.parse(text)
                self._show_message("")
            except ValueError as exc:
                self._groups = []
                self._show_message(f"The height ranges could not be read: {exc} Remove them with Clear.")
            self._text = text
            if self._selected >= len(self._groups):
                self._selected = len(self._groups) - 1
        enabled = self._controls.setting_enabled("height_ranges")
        for w in (self.add_btn, self.bar, self.editor):
            w.setEnabled(enabled)
        self.setToolTip("" if enabled else self._controls.setting_tooltip("height_ranges"))
        total = self.total_mm()
        self.note.setText("Bottom first. Click a group to edit it, or a gap to add one."
                          + ("" if total else " An STL part's height shows after slicing."))
        layup = ()
        try:
            layup = _angles(self._controls.setting("layup_seq"))
        except ValueError:
            pass
        self.bar.show_stack(self._groups, total, self._selected, self._controls.setting("infill_type"), layup)
        self._fill_editor(enabled)

    def _fill_editor(self, enabled: bool = True):
        has = 0 <= self._selected < len(self._groups)
        self.editor.setEnabled(has and enabled)
        for b in (self.split_btn, self.del_btn):
            b.setEnabled(has and enabled)
        self.merge_btn.setEnabled(has and enabled and self._selected + 1 < len(self._groups))
        self.clear_btn.setVisible(bool(self._groups) or bool(self.message_text()))
        if not has:
            return
        g = self._groups[self._selected]
        self._filling = True
        try:
            self.from_spin.setValue(g.from_mm)
            self.to_spin.setValue(g.to_mm)
            self.pattern_cb.setCurrentIndex(max(0, self.pattern_cb.findData(g.infill_type)))
            self.layup_edit.setText("/".join(f"{a:g}" for a in g.layup_deg))
            self.edge_spin.setValue(-1 if g.edge_rings is None else g.edge_rings)
            self.fill_cb.setCurrentIndex(max(0, self.fill_cb.findData(g.fill_solid)))
        finally:
            self._filling = False

    def _show_message(self, text: str):
        self.message.setText(text)
        self.message.setVisible(bool(text))

    # --- editing ----------------------------------------------------------------
    def _write(self, groups, select: int):
        text = ls.to_text(groups)
        self._groups, self._selected, self._text = list(groups), select, text
        self._show_message("")
        self._controls.commit_setting("height_ranges", text)  # one undo step; refresh follows
        self.refresh()

    def _try(self, fn):
        try:
            fn()
        except (ValueError, IndexError) as exc:
            self._show_message(str(exc))
            self._fill_editor()

    def select(self, i: int):
        self._selected = i if 0 <= i < len(self._groups) else -1
        self.bar.selected = self._selected
        self.bar.update()
        self._fill_editor(self._controls.setting_enabled("height_ranges"))

    def add_group(self, at_mm: float | None = None):
        def go():
            groups, i = ls.add(self._groups, self.total_mm(), at_mm)
            self._write(groups, i)
        self._try(go)

    def split_group(self, at_mm: float | None = None):
        self._try(lambda: self._write(ls.split(self._groups, self._selected, at_mm), self._selected))

    def merge_group(self):
        self._try(lambda: self._write(ls.merge_up(self._groups, self._selected), self._selected))

    def delete_group(self):
        def go():
            groups = ls.remove(self._groups, self._selected)
            self._write(groups, min(self._selected, len(groups) - 1))
        self._try(go)

    def clear(self):
        """Remove every group (also height-range text that cannot be read)."""
        self._write([], -1)

    def edit_group(self, **fields):
        """Change the selected group (also the test API for the editor fields)."""
        self._try(lambda: self._write(ls.change(self._groups, self._selected, **fields), self._selected))

    def _edit(self, **fields):
        if not self._filling and 0 <= self._selected < len(self._groups):
            self.edit_group(**fields)

    def _layup_done(self):
        if self._filling or not 0 <= self._selected < len(self._groups):
            return
        try:
            angles = _angles(self.layup_edit.text())
        except ValueError as exc:
            self._show_message(str(exc))
            return
        if angles != self._groups[self._selected].layup_deg:
            self.edit_group(layup_deg=angles)

    # --- open / folded ------------------------------------------------------------
    def set_open(self, open_: bool):
        self.toggle.blockSignals(True)
        self.toggle.setChecked(open_)
        self.toggle.blockSignals(False)
        self.body.setVisible(open_)
        self._fit_width()

    def _fit_width(self):
        """Folded: just as wide as the button (measured after the style sheet
        applies, so this runs again on show and on a style change)."""
        open_ = self.toggle.isChecked()
        m = self.layout().contentsMargins()
        width = self.toggle.sizeHint().width() + m.left() + m.right() + 2
        self.setMinimumWidth(0 if open_ else width)
        self.setMaximumWidth(16777215 if open_ else width)
        self.folded.emit(not open_)

    def showEvent(self, event):
        super().showEvent(event)
        self._fit_width()

    def changeEvent(self, event):
        super().changeEvent(event)
        if event.type() in (QEvent.StyleChange, QEvent.FontChange) and not self.toggle.isChecked():
            self._fit_width()

    def is_open(self) -> bool:
        return self.toggle.isChecked()


__all__ = ["LayerStackPanel"]
