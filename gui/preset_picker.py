"""A preset picker (remake plan tasks 2.3 and 7.1): Part, Fibre & resin, Machine or Ink.

One row: the name, the preset list, a reset button while the values differ
from the preset, and a menu with "Save as…" and "Delete". Under it, while
the values differ, a line says "Modified from <preset>: …". Built-in
presets are read-only (`cfrp_app.presets` never writes them); "Save as…"
makes the user's copy. The user's Part presets are the Library's saved
parts (controls audit D2), so `list_changed` tells the Library to reload.
"""
from __future__ import annotations

from PySide6.QtCore import Signal
from PySide6.QtGui import QAction
from PySide6.QtWidgets import (
    QComboBox,
    QGridLayout,
    QInputDialog,
    QLabel,
    QMenu,
    QMessageBox,
    QToolButton,
    QWidget,
)

from cfrp_app import presets as store

from .design.icons import set_icon

_SHOW = 3          # settings named in the "modified" line before "+ n more"


class PresetPicker(QWidget):
    """`values()` -> the current settings by key, as stored; `apply(dict)`
    sets some of them (one undoable step). `save_values()`, if given, is
    what "Save as…" stores (a part also keeps its outline and STL file)."""
    chosen = Signal(str)            # the preset the user picked or saved
    list_changed = Signal()         # a preset was saved or deleted here

    def __init__(self, kind: str, values, apply, root=None, parent=None, save_values=None):
        super().__init__(parent)
        self.kind, self._values, self._apply, self._root = kind, values, apply, root
        self._save_values = save_values or values
        self._current: store.Preset = store.default(kind)
        self._changed: list[str] = []
        grid = QGridLayout(self)
        grid.setContentsMargins(0, 0, 0, 0)
        grid.setHorizontalSpacing(4)
        grid.setVerticalSpacing(2)
        self.label = QLabel(store.LABELS[kind])
        self.label.setObjectName("settingLabel")
        self.label.setWordWrap(True)
        self.combo = QComboBox()
        self.combo.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
        self.combo.setMinimumContentsLength(8)          # long names elide; the pane stays narrow
        self.combo.setAccessibleName(f"{store.LABELS[kind]} preset")
        self.combo.setToolTip(f"{store.LABELS[kind]} presets: pick one to use its settings. "
                              "Built-in presets are read-only; Save as… makes your copy.")
        self.combo.activated.connect(lambda i: self.select(self.combo.itemData(i)))
        self.reset_btn = QToolButton()
        self.reset_btn.setObjectName("resetBtn")
        set_icon(self.reset_btn, "reset", role="info")
        self.reset_btn.setFixedSize(22, 22)
        self.reset_btn.setAccessibleName(f"Back to the {store.LABELS[kind].lower()} preset")
        self.reset_btn.setToolTip("Back to the preset's values")
        self.reset_btn.clicked.connect(self.reset)
        keep = self.reset_btn.sizePolicy()
        keep.setRetainSizeWhenHidden(True)
        self.reset_btn.setSizePolicy(keep)
        self.menu_btn = QToolButton()
        self.menu_btn.setObjectName("presetMenu")
        set_icon(self.menu_btn, "more", role="text_muted")
        self.menu_btn.setFixedSize(22, 22)
        self.menu_btn.setAccessibleName(f"{store.LABELS[kind]} preset actions")
        self.menu_btn.setToolTip("Save as… / Delete")
        self.menu_btn.setPopupMode(QToolButton.InstantPopup)
        menu = QMenu(self.menu_btn)
        self.save_action = menu.addAction("Save as…", self.save_as)
        self.delete_action = menu.addAction("Delete", self.delete_current)
        self.menu_btn.setMenu(menu)
        self.status = QLabel("")
        self.status.setObjectName("presetStatus")
        self.status.setWordWrap(True)
        grid.addWidget(self.label, 0, 0)
        grid.addWidget(self.combo, 0, 1)
        grid.addWidget(self.reset_btn, 0, 2)
        grid.addWidget(self.menu_btn, 0, 3)
        grid.addWidget(self.status, 1, 1, 1, 3)
        grid.setColumnStretch(1, 1)
        self.refresh()

    def add_first_action(self, text: str, slot):
        """An action above "Save as…", set off by a line (the Machine preset's
        "Machine settings…", which opens its settings)."""
        menu = self.menu_btn.menu()
        act = QAction(text, menu)
        act.triggered.connect(slot)
        menu.insertAction(self.save_action, act)
        menu.insertSeparator(self.save_action)
        self.menu_btn.setToolTip(f"{text} / Save as… / Delete")
        return act

    # --- state ------------------------------------------------------------------
    def current(self) -> store.Preset:
        return self._current

    def changed_keys(self) -> list[str]:
        return list(self._changed)

    def is_modified(self) -> bool:
        return bool(self._changed)

    def status_text(self) -> str:
        return self.status.text() if self._changed else ""

    def names(self) -> list[str]:
        return [self.combo.itemData(i) for i in range(self.combo.count())]

    def refresh(self, select: str | None = None):
        """Reload the list (after a save or delete elsewhere)."""
        if select is not None:
            self._current = store.get(self.kind, select, self._root)
        self.combo.blockSignals(True)
        self.combo.clear()
        names = []
        for p in store.presets(self.kind, self._root):
            self.combo.addItem(p.title, p.name)
            names.append(p.name)
        if self._current.name not in names:
            self._current = store.default(self.kind)
        self.combo.setCurrentIndex(names.index(self._current.name))
        self.combo.blockSignals(False)
        self.delete_action.setEnabled(not self._current.bundled)
        self.update_status()

    def update_status(self, values: dict | None = None):
        """Compare the settings in use with the chosen preset."""
        self._changed = store.changes(self._current, self._values() if values is None else values)
        modified = bool(self._changed)
        self.reset_btn.setVisible(modified)
        self.reset_btn.setToolTip(f"Back to the values of {self._current.name}" if modified
                                  else "Back to the preset's values")
        if modified:
            names = [store.setting_name(self.kind, k) for k in self._changed]
            more = f" + {len(names) - _SHOW} more" if len(names) > _SHOW else ""
            self.status.setText(f"Modified from {self._current.name}: {', '.join(names[:_SHOW])}{more}")
            self.status.setToolTip("Changed from the preset: " + ", ".join(names))
        self.status.setVisible(modified)

    # --- actions ----------------------------------------------------------------
    def select(self, name: str):
        """Use a preset: its values replace the settings it holds."""
        try:
            preset = store.get(self.kind, name, self._root)
        except ValueError as exc:
            QMessageBox.warning(self, "Preset", str(exc))
            return
        self._current = preset
        self.refresh()
        self._apply(dict(preset.values))
        self.update_status()
        self.chosen.emit(preset.name)

    def reset(self):
        """Back to the chosen preset's values."""
        self.select(self._current.name)

    def save_named(self, name: str) -> store.Preset:
        """Save the settings in use as the user's preset `name` (ValueError
        for a built-in name: those are never written)."""
        parent = self._current.name if self._current.bundled else (self._current.parent or self._current.name)
        preset = store.save_copy(self.kind, name, self._save_values(), parent=parent, root=self._root)
        self.refresh(select=preset.name)
        self.chosen.emit(preset.name)
        self.list_changed.emit()
        return preset

    def record(self, key: str, value) -> store.Preset:
        """Keep a measured value (Calibrate) in the user's copy of the chosen
        preset and choose that copy; the settings in use are not reloaded."""
        preset = store.record_measurement(key, value, self._current, root=self._root)
        self.refresh(select=preset.name)
        self.chosen.emit(preset.name)
        self.list_changed.emit()
        return preset

    def save_as(self):
        suggestion = "" if self._current.bundled else self._current.name
        name, ok = QInputDialog.getText(self, f"Save {store.LABELS[self.kind].lower()} preset", "Name:",
                                        text=suggestion)
        if ok and name.strip():
            try:
                self.save_named(name.strip())
            except ValueError as exc:
                QMessageBox.warning(self, "Preset", str(exc))

    def delete_current(self):
        if self._current.bundled:
            return
        if QMessageBox.question(self, "Delete preset", f"Delete the preset {self._current.name!r}?",
                                QMessageBox.Yes | QMessageBox.No) != QMessageBox.Yes:
            return
        self.delete_named(self._current.name)

    def delete_named(self, name: str):
        store.delete(self.kind, name, self._root)
        if name == self._current.name:
            self._current = store.default(self.kind)
        self.refresh()
        self.list_changed.emit()


__all__ = ["PresetPicker"]
