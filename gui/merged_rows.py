"""The field of a merged row: two settings edited as one (UX audit 2026-12-07,
task 8.5; the pairs and their mapping are `cfrp_app.schema.MERGED`).

- solid_or_value (Fill): a number of tracks, or "solid" below 1;
- off_or_value (Pause by distance / time): a value, or "off" at 0;
- choice (Bend radius): Strict / Zigzag turns only / Allow tighter;
- switch_and_value (Layer height growth): a switch and the % per layer.

The panel keeps both settings' own fields (hidden) as the values; this field
shows `merged_shown` of them and sends `edited(shown)` when the user changes it.
"""
from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QCheckBox, QComboBox, QDoubleSpinBox, QHBoxLayout, QSpinBox, QWidget

from cfrp_app import schema


class MergedField(QWidget):
    edited = Signal(object)              # the row's new value (as merged_shown gives it)

    def __init__(self, m: schema.Merged, parent=None):
        super().__init__(parent)
        self.m = m
        value = schema.BY_KEY[m.keys[0]]
        lay = QHBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(4)
        self.check: QCheckBox | None = None
        if m.kind == "choice":
            self.box = QComboBox()
            self.box.addItems(list(m.choices))
            self.box.currentTextChanged.connect(self.edited.emit)
        else:
            if value.kind == "int":
                self.box = QSpinBox()
                self.box.setRange(0, int(value.hi))
            else:
                self.box = QDoubleSpinBox()
                self.box.setDecimals(value.decimals or 0)
                self.box.setSingleStep(value.step or 1)
                self.box.setRange(0.0 if m.kind == "off_or_value" else value.lo, value.hi)
            self.box.setKeyboardTracking(False)
            self.box.setMinimumWidth(86)
            if m.kind == "solid_or_value":
                self.box.setSpecialValueText("solid")
            elif m.kind == "off_or_value":
                self.box.setSpecialValueText("off")
            unit = " % per layer" if m.kind == "switch_and_value" else f" {value.unit}" if value.unit else ""
            self.box.setSuffix(unit)
            self.box.valueChanged.connect(self._value_changed)
            if m.kind == "switch_and_value":
                self.check = QCheckBox()
                self.check.setAccessibleName(f"{m.label} on")
                self.check.toggled.connect(self._value_changed)
                lay.addWidget(self.check)
        lay.addWidget(self.box, 1)
        self.box.setAccessibleName(m.label)

    # --- the value -----------------------------------------------------------------
    def shown(self):
        if self.m.kind == "choice":
            return self.box.currentText()
        if self.m.kind == "switch_and_value":
            return (self.check.isChecked(), self.box.value())
        return self.box.value()

    def set_shown(self, shown) -> None:
        """Show a value without sending `edited` (the settings changed elsewhere)."""
        for w in (self.box, self.check):
            if w is not None:
                w.blockSignals(True)
        try:
            if self.m.kind == "choice":
                self.box.setCurrentText(str(shown))
            elif self.m.kind == "switch_and_value":
                on, value = shown
                self.check.setChecked(bool(on))
                self.box.setValue(value)
            else:
                self.box.setValue(shown)
            self._suffix()
        finally:
            for w in (self.box, self.check):
                if w is not None:
                    w.blockSignals(False)

    def set_usable(self, enabled: bool) -> None:
        """Enable the row; a growth row's value only while its switch is on."""
        self.setEnabled(enabled)
        if self.check is not None:
            self.box.setEnabled(enabled and self.check.isChecked())

    def text(self) -> str:
        """What the field shows ("solid", "5 tracks", "off", "Strict" …)."""
        return self.box.currentText() if self.m.kind == "choice" else self.box.text()

    def set_solid_allowed(self, allowed: bool) -> None:
        """Fill: "solid" only where Fill solid applies (not on a shell)."""
        if self.m.kind == "solid_or_value":
            self.box.blockSignals(True)
            self.box.setMinimum(0 if allowed else 1)
            self.box.blockSignals(False)

    def set_choice_enabled(self, choice: str, enabled: bool, reason: str = "") -> None:
        if self.m.kind == "choice":
            i = self.box.findText(choice)
            self.box.model().item(i).setEnabled(enabled)
            self.box.setItemData(i, reason or None, Qt.ToolTipRole)

    def minimum(self):
        return None if self.m.kind == "choice" else self.box.minimum()

    def set_tip(self, tip: str) -> None:
        for w in (self, self.box, self.check):
            if w is not None:
                w.setToolTip(tip)

    # --- internals ---------------------------------------------------------------
    def _suffix(self):
        if self.m.kind == "solid_or_value":
            self.box.setSuffix(" track" if self.box.value() == 1 else " tracks")

    def _value_changed(self, *_):
        self._suffix()
        if self.check is not None:
            self.box.setEnabled(self.check.isChecked())
        self.edited.emit(self.shown())


__all__ = ["MergedField"]
