"""The workspace bar (remake plan task 2.1): the workspaces as one row of
toggle buttons on the left, the primary action (Slice) on the right.

It replaces the top-level tabs and the toolbar. A workspace is a page of
the window with one job; Ctrl+1 to Ctrl+5 switch between them.
"""
from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QAction
from PySide6.QtWidgets import QButtonGroup, QHBoxLayout, QPushButton, QToolButton, QWidget

# (key, label, what it is for): the order is the workflow
WORKSPACES = (
    ("prepare", "Prepare", "Choose a part and set how the fibre runs"),
    ("preview", "Preview", "Check the sliced stroke before printing"),
    ("specimens", "Specimens", "A bed of test specimens with IDs"),
    ("board", "Board", "The circuit (pads, wires, ink) on the part's outline"),
    ("calibrate", "Calibrate", "Coupons that measure the machine and the material"),
)


class WorkspaceBar(QWidget):
    changed = Signal(str)           # the workspace key the user picked

    def __init__(self, slice_action: QAction, auto_action: QAction, parent=None):
        super().__init__(parent)
        self.setObjectName("workspaceBar")
        self.setAttribute(Qt.WA_StyledBackground, True)
        lay = QHBoxLayout(self)
        lay.setContentsMargins(8, 4, 8, 4)
        lay.setSpacing(4)
        self._group = QButtonGroup(self)
        self._group.setExclusive(True)
        self._buttons: dict[str, QToolButton] = {}
        for n, (key, label, tip) in enumerate(WORKSPACES, 1):
            b = QToolButton()
            b.setObjectName("workspaceTab")
            b.setText(label)
            b.setCheckable(True)
            b.setToolTip(f"{tip} (Ctrl+{n})")
            b.setAccessibleName(f"{label} workspace")
            b.clicked.connect(lambda _=False, k=key: self.changed.emit(k))
            self._group.addButton(b)
            self._buttons[key] = b
            lay.addWidget(b)
        lay.addStretch(1)
        self.auto_button = QToolButton()
        self.auto_button.setObjectName("quietToggle")
        self.auto_button.setDefaultAction(auto_action)
        lay.addWidget(self.auto_button)
        self.slice_button = QPushButton(slice_action.text().replace("&", ""))
        self.slice_button.setObjectName("primary")
        self.slice_button.setToolTip(slice_action.toolTip())
        self.slice_button.clicked.connect(slice_action.trigger)
        lay.addWidget(self.slice_button)

    def set_current(self, key: str) -> None:
        self._buttons[key].setChecked(True)

    def current(self) -> str:
        return next(k for k, b in self._buttons.items() if b.isChecked())

    def button(self, key: str) -> QToolButton:
        return self._buttons[key]
