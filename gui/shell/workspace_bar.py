"""The workspace bar (remake plan task 2.1): the workspaces as one row of
toggle buttons on the left, the primary action on the right.

It replaces the top-level tabs and the toolbar. A workspace is a page of
the window with one job; Ctrl+1 to Ctrl+4 switch between them.

The primary button does the next step (controls audit C1): Slice in
Prepare and Board, Export G-code in Preview once the slice is current,
Cancel while slicing. Beside it, in Preview, "More ▾" lists the other
exports. Test prints have their own Write buttons, so none shows there
(nor Auto-slice).
"""
from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QAction
from PySide6.QtWidgets import QButtonGroup, QHBoxLayout, QMenu, QPushButton, QToolButton, QWidget

from ..a11y import one_tab_stop

# (key, label, what it is for): the order is the workflow
WORKSPACES = (
    ("prepare", "Prepare", "Choose a part and set how the fibre runs"),
    ("preview", "Preview", "Check the sliced stroke before printing"),
    ("board", "Board", "The circuit (pads, wires, ink) on the part's outline"),
    ("tests", "Test prints", "Test specimens to a standard, and coupons that measure the machine and material"),
)

# mode -> (button text, tooltip)
_PRIMARY = {
    "slice": ("Slice", "Slice the part and show it in Preview (F5)"),
    "export": ("Export G-code…", "Save the G-code of this slice (Ctrl+E)"),
    "cancel": ("Cancel", "Stop slicing (Esc)"),
}


class WorkspaceBar(QWidget):
    changed = Signal(str)           # the workspace key the user picked
    primary = Signal(str)           # the primary button was pressed: its mode

    def __init__(self, auto_action: QAction, parent=None):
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
        one_tab_stop(self._group.buttons())          # a tab list: Tab to the current one, arrows choose
        lay.addStretch(1)
        self.auto_button = QToolButton()
        self.auto_button.setObjectName("quietToggle")
        self.auto_button.setDefaultAction(auto_action)
        lay.addWidget(self.auto_button)
        self.export_button = QToolButton()
        self.export_button.setObjectName("quietToggle")
        self.export_button.setText("More")
        self.export_button.setToolTip("The other exports: report, trajectory CSV, image of the view")
        self.export_button.setPopupMode(QToolButton.InstantPopup)
        lay.addWidget(self.export_button)
        self.slice_button = QPushButton()          # the primary button (named for its first job)
        self.slice_button.setObjectName("primary")
        self.slice_button.clicked.connect(lambda: self.primary.emit(self._mode))
        lay.addWidget(self.slice_button)
        self._mode = ""
        self.set_primary("slice")

    def set_export_menu(self, menu: QMenu) -> None:
        self.export_button.setMenu(menu)

    def set_primary(self, mode: str) -> None:
        """slice, export, cancel or none (hidden)."""
        self._mode = mode
        shown = mode in _PRIMARY
        self.slice_button.setVisible(shown)
        self.auto_button.setVisible(shown)          # Auto-slice means nothing where there is no Slice
        self.export_button.setVisible(mode == "export")
        if shown:
            text, tip = _PRIMARY[mode]
            self.slice_button.setText(text)
            self.slice_button.setToolTip(tip)

    def primary_mode(self) -> str:
        return self._mode

    def set_current(self, key: str) -> None:
        self._buttons[key].setChecked(True)

    def current(self) -> str:
        return next(k for k, b in self._buttons.items() if b.isChecked())

    def button(self, key: str) -> QToolButton:
        return self._buttons[key]
