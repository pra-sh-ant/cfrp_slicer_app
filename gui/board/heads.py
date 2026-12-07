"""Ink heads (remake plan task 7.2): the heads of the ink process, edited in
Ink settings' "Ink machine settings" window (task 8.6), under the one-head
commands.

Off "Several ink heads", the one-head fields of Ink settings apply
(`DiwConfig.heads` is empty). On, it starts from them as Head 1. Each ink
(insulation, ink, cover) is printed by one head, chosen per ink, so the
heads are always valid (`DiwConfig` refuses an ink with no head or two).
Removing a head gives its inks to the first head.
"""
from __future__ import annotations

from PySide6.QtCore import Signal
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDoubleSpinBox,
    QFormLayout,
    QHBoxLayout,
    QLineEdit,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from cfrp_core.diw import InkHead
from cfrp_core.diw.config import INKS

INK_NAMES = {"dielectric": "Insulation", "conductor": "Ink", "encapsulation": "Cover"}
TIPS = {
    "multi": "Print the inks from more than one head, e.g. insulation from one dispenser and silver from "
             "another. Each head has its own tool command, offset, valve and UV commands; the G-code changes "
             "heads between their layers.",
    "printer": "The head that prints this ink. Each ink has exactly one head.",
    "head": "The head whose settings are shown below.",
    "name": "A name for this head (shown in the G-code comments).",
    "tool": "The command that selects this head, e.g. T2.",
    "offset": "Where this head's needle sits from the fibre nozzle (mm).",
    "valve_on": "Command that opens this head's valve.",
    "valve_off": "Command that closes this head's valve.",
    "uv_on": "Command that switches the UV light on after this head's layers.",
    "uv_off": "Command that switches the UV light off.",
    "uv_s": "How long the UV light cures each of this head's layers.",
    "pause": "Stop before this head starts, to mount it by hand.",
}


def _spin(lo, hi, suffix=" mm", decimals=2):
    w = QDoubleSpinBox()
    w.setRange(lo, hi)
    w.setDecimals(decimals)
    w.setSuffix(suffix)
    w.setKeyboardTracking(False)
    return w


def _small_combo(name):
    cb = QComboBox()
    cb.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
    cb.setMinimumContentsLength(6)                  # long head names elide: the panel has no side scroll
    cb.setAccessibleName(name)
    return cb


class InkHeadsEditor(QWidget):
    """`heads()` -> tuple[InkHead] (empty while "Several ink heads" is off);
    `set_heads(heads)`; emits `changed` on every edit. `own_head()` gives
    the one head the flat Ink settings describe (Head 1 when switched on)."""

    changed = Signal()

    def __init__(self, own_head, parent=None):
        super().__init__(parent)
        self._own_head = own_head
        self._heads: list[InkHead] = []
        self._current = 0
        self._loading = False
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        self.multi = QCheckBox("Several ink heads")
        self.multi.setToolTip(TIPS["multi"])
        self.multi.toggled.connect(self._switch)
        lay.addWidget(self.multi)

        self.body = QWidget()
        form = QFormLayout(self.body)
        form.setContentsMargins(0, 0, 0, 0)
        form.setFieldGrowthPolicy(QFormLayout.AllNonFixedFieldsGrow)
        self.printer: dict[str, QComboBox] = {}
        for ink in INKS:
            cb = _small_combo(f"{INK_NAMES[ink]} printed by")
            cb.setToolTip(TIPS["printer"])
            cb.activated.connect(lambda i, k=ink: self.set_printer(k, i))
            self.printer[ink] = cb
            form.addRow(f"{INK_NAMES[ink]} from", cb)
        self.chooser = _small_combo("Ink head")
        self.chooser.setToolTip(TIPS["head"])
        self.chooser.activated.connect(self.select_head)
        self.add_btn = QPushButton("Add")
        self.add_btn.setToolTip("Add an ink head")
        self.add_btn.clicked.connect(self.add_head)
        self.remove_btn = QPushButton("Remove")
        self.remove_btn.setToolTip("Remove this head; the first head prints its inks")
        self.remove_btn.clicked.connect(lambda: self.remove_head(self._current))
        row = QHBoxLayout()
        row.setSpacing(4)
        row.addWidget(self.chooser, 1)
        row.addWidget(self.add_btn)
        row.addWidget(self.remove_btn)
        form.addRow("Head", row)
        self.f_name = QLineEdit()
        self.f_name.editingFinished.connect(self._rename)
        self.f_tool = QLineEdit()
        self.f_ox, self.f_oy, self.f_oz = _spin(-500, 500), _spin(-500, 500), _spin(-100, 100)
        self.f_on, self.f_off, self.f_uv_on, self.f_uv_off = QLineEdit(), QLineEdit(), QLineEdit(), QLineEdit()
        self.f_uv_s = _spin(0, 120, " s", 1)
        self.f_pause = QCheckBox("Pause to mount it by hand")
        for label, w, tip in (("Name", self.f_name, "name"), ("Tool command", self.f_tool, "tool"),
                              ("Offset X", self.f_ox, "offset"), ("Offset Y", self.f_oy, "offset"),
                              ("Offset Z", self.f_oz, "offset"), ("Valve on", self.f_on, "valve_on"),
                              ("Valve off", self.f_off, "valve_off"), ("UV on", self.f_uv_on, "uv_on"),
                              ("UV off", self.f_uv_off, "uv_off"), ("UV cure time", self.f_uv_s, "uv_s"),
                              ("", self.f_pause, "pause")):
            w.setToolTip(TIPS[tip])
            if label:
                form.addRow(label, w)
                w.setAccessibleName(f"Head {label.lower()}")
            else:
                form.addRow(w)
            if w is self.f_name:
                continue
            for sig in ("valueChanged", "toggled", "editingFinished"):
                if hasattr(w, sig):
                    getattr(w, sig).connect(self._edited)
                    break
        self.body.setHidden(True)
        lay.addWidget(self.body)

    # --- state ------------------------------------------------------------------
    def heads(self) -> tuple[InkHead, ...]:
        return tuple(self._heads) if self.multi.isChecked() else ()

    def head_names(self) -> list[str]:
        return [h.name for h in self._heads]

    def set_heads(self, heads) -> None:
        """Show `heads` (empty: one head, the flat settings)."""
        self._loading = True
        try:
            self._heads = list(heads)
            self._current = 0
            self.multi.setChecked(bool(self._heads))
            self.body.setHidden(not self._heads)
        finally:
            self._loading = False
        self._show()

    # --- edits ------------------------------------------------------------------
    def select_head(self, index: int) -> None:
        self._current = max(0, min(int(index), len(self._heads) - 1))
        self._show()

    def set_printer(self, ink: str, index: int) -> None:
        """Head `index` prints `ink`; no other head does."""
        self._heads = [h.model_copy(update=dict(inks=tuple(k for k in INKS if (k == ink and j == index)
                                                           or (k != ink and k in h.inks))))
                       for j, h in enumerate(self._heads)]
        self._show()
        self.changed.emit()

    def add_head(self) -> None:
        names = set(self.head_names())
        n = len(self._heads) + 1
        while f"Head {n}" in names:
            n += 1
        self._heads.append(InkHead(name=f"Head {n}", inks=(), tool_select=f"T{n - 1}"))
        self._current = len(self._heads) - 1
        self._show()
        self.changed.emit()

    def remove_head(self, index: int) -> None:
        """Remove a head (not the last one); the first head prints its inks."""
        if len(self._heads) <= 1 or not 0 <= index < len(self._heads):
            return
        gone = self._heads.pop(index)
        first = self._heads[0]
        self._heads[0] = first.model_copy(update=dict(inks=tuple(k for k in INKS if k in first.inks or k in gone.inks)))
        self._current = min(self._current, len(self._heads) - 1)
        self._show()
        self.changed.emit()

    def _switch(self, on: bool) -> None:
        if self._loading:
            return
        self._heads = [self._own_head().model_copy(update=dict(name="Head 1", inks=INKS))] if on else []
        self._current = 0
        self.body.setHidden(not on)
        self._show()
        self.changed.emit()

    def _rename(self) -> None:
        if self._loading or not self._heads:
            return
        name = self.f_name.text().strip()
        head = self._heads[self._current]
        if not name or name == head.name:
            self.f_name.setText(head.name)
            return
        self._heads[self._current] = head.model_copy(update=dict(name=name))
        self._show()
        self.changed.emit()

    def _edited(self, *_) -> None:
        if self._loading or not self._heads:
            return
        head = self._heads[self._current]
        self._heads[self._current] = InkHead(
            name=head.name, inks=head.inks, tool_select=self.f_tool.text().strip(),
            tool_offset=(self.f_ox.value(), self.f_oy.value(), self.f_oz.value()),
            dispense_on=self.f_on.text(), dispense_off=self.f_off.text(), uv_cure_on=self.f_uv_on.text(),
            uv_cure_off=self.f_uv_off.text(), uv_cure_s=self.f_uv_s.value(), pause=self.f_pause.isChecked())
        self.changed.emit()

    # --- display ----------------------------------------------------------------
    def _show(self) -> None:
        self._loading = True
        try:
            names = self.head_names()
            for cb in (self.chooser, *self.printer.values()):
                cb.clear()
                cb.addItems(names)
            self.chooser.setCurrentIndex(self._current if names else -1)
            for ink, cb in self.printer.items():
                cb.setCurrentIndex(next((j for j, h in enumerate(self._heads) if ink in h.inks), -1))
            self.remove_btn.setEnabled(len(self._heads) > 1)
            if not self._heads:
                return
            h = self._heads[self._current]
            ox, oy, oz = h.tool_offset
            self.f_name.setText(h.name)
            self.f_tool.setText(h.tool_select)
            for spin, v in ((self.f_ox, ox), (self.f_oy, oy), (self.f_oz, oz), (self.f_uv_s, h.uv_cure_s)):
                spin.setValue(v)
            for edit, v in ((self.f_on, h.dispense_on), (self.f_off, h.dispense_off), (self.f_uv_on, h.uv_cure_on),
                            (self.f_uv_off, h.uv_cure_off)):
                edit.setText(v)
            self.f_pause.setChecked(h.pause)
        finally:
            self._loading = False


__all__ = ["INK_NAMES", "InkHeadsEditor"]
