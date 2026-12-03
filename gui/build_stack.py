"""The build at the top of the Layer stack (remake plan task 5.3b): what to
print (the core's four print modes) and the stages that makes, top of the
build first, each marked Fibre or Ink in words. Picking a stage asks the
window to show its settings.

The window owns the mode (Board's print-mode boxes are the same setting)
and gives the stages (`cfrp_app.project.build_stages`).
"""
from __future__ import annotations

from PySide6.QtCore import Signal
from PySide6.QtWidgets import QComboBox, QLabel, QListWidget, QVBoxLayout, QWidget

from .board.common import MODES
from .settings_help import DIW_HELP

PROCESS_WORDS = {"fibre": "Fibre", "ink": "Ink"}


class BuildStackBox(QWidget):
    mode_chosen = Signal(str)       # the user chose a print mode here
    stage_picked = Signal(object)   # a cfrp_app.project.Stage

    def __init__(self, parent=None):
        super().__init__(parent)
        self._stages: list = []
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(4)
        head = QLabel("Build")
        head.setObjectName("settingLabel")
        lay.addWidget(head)
        self.mode_cb = QComboBox()
        for label, key in MODES:
            self.mode_cb.addItem(label, key)
        self.mode_cb.setAccessibleName("What to print")
        self.mode_cb.setToolTip(DIW_HELP["print_mode"])
        self.mode_cb.currentIndexChanged.connect(lambda _i: self.mode_chosen.emit(self.mode()))
        lay.addWidget(self.mode_cb)
        self.list = QListWidget()
        self.list.setAccessibleName("Stages of the build, top first")
        self.list.setToolTip("Top of the build first. Click a stage to see its settings.")
        self.list.setMaximumHeight(120)
        self.list.itemClicked.connect(lambda item: self.pick(self.list.row(item)))
        self.list.itemActivated.connect(lambda item: self.pick(self.list.row(item)))
        lay.addWidget(self.list)
        self.note = QLabel("")
        self.note.setObjectName("hint")
        self.note.setWordWrap(True)
        self.note.setVisible(False)
        lay.addWidget(self.note)

    # --- state ------------------------------------------------------------------
    def modes(self) -> list[str]:
        return [self.mode_cb.itemData(i) for i in range(self.mode_cb.count())]

    def mode(self) -> str:
        return self.mode_cb.currentData()

    def set_mode(self, key: str) -> None:
        """Choose a print mode as a user would (mode_chosen fires)."""
        i = self.mode_cb.findData(key)
        if i >= 0:
            self.mode_cb.setCurrentIndex(i)

    def show_mode(self, key: str) -> None:
        """Show the mode chosen elsewhere (Board), without mode_chosen."""
        i = self.mode_cb.findData(key)
        if i >= 0 and i != self.mode_cb.currentIndex():
            self.mode_cb.blockSignals(True)
            self.mode_cb.setCurrentIndex(i)
            self.mode_cb.blockSignals(False)

    @staticmethod
    def text_for(stage) -> str:
        n = int(stage.layers)
        word = PROCESS_WORDS.get(stage.process, stage.process)
        return f"{word} · {stage.name} · {n} layer{'' if n == 1 else 's'}"

    def show_stages(self, stages, note: str = "") -> None:
        """`stages` bottom first (as build_stages gives them); listed top first."""
        self._stages = list(reversed(stages))
        self.list.clear()
        self.list.addItems([self.text_for(s) for s in self._stages])
        self.note.setText(note)
        self.note.setVisible(bool(note))

    def stage_texts(self) -> list[str]:
        return [self.list.item(i).text() for i in range(self.list.count())]

    def pick(self, row: int) -> None:
        if 0 <= row < len(self._stages):
            self.stage_picked.emit(self._stages[row])


__all__ = ["PROCESS_WORDS", "BuildStackBox"]
