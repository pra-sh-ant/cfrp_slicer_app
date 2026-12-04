"""The Test prints workspace (controls audit C9, decision D1): test
specimens to a standard and calibration coupons, two side jobs that write
G-code files of test pieces, on one page with a switch at the top.
"""
from __future__ import annotations

from PySide6.QtWidgets import QButtonGroup, QHBoxLayout, QStackedWidget, QToolButton, QVBoxLayout, QWidget

from .a11y import one_tab_stop

SECTIONS = (("specimens", "Specimens", "A bed of test specimens to a standard, with IDs"),
            ("calibrate", "Calibrate", "Coupons that measure the machine and the material"))


class PrintTestsPage(QWidget):
    def __init__(self, specimens: QWidget, calibrate: QWidget, parent=None):
        super().__init__(parent)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 4, 0, 0)
        lay.setSpacing(4)
        row = QHBoxLayout()
        row.setContentsMargins(8, 0, 8, 0)
        row.setSpacing(0)
        self._stack = QStackedWidget()
        self._group = QButtonGroup(self)
        self._buttons: dict[str, QToolButton] = {}
        self._keys = []
        for i, ((key, label, tip), page) in enumerate(zip(SECTIONS, (specimens, calibrate), strict=True)):
            b = QToolButton()
            b.setObjectName("segLeft" if i == 0 else "segRight")
            b.setText(label)
            b.setToolTip(tip)
            b.setCheckable(True)
            b.clicked.connect(lambda _=False, k=key: self.show_section(k))
            self._group.addButton(b)
            self._buttons[key] = b
            self._keys.append(key)
            row.addWidget(b)
            self._stack.addWidget(page)
        one_tab_stop(self._group.buttons())
        row.addStretch(1)
        lay.addLayout(row)
        lay.addWidget(self._stack, 1)
        self.show_section("specimens")

    def show_section(self, key: str) -> None:
        self._stack.setCurrentIndex(self._keys.index(key))
        self._buttons[key].setChecked(True)

    def section(self) -> str:
        return self._keys[self._stack.currentIndex()]

    def current(self) -> QWidget:
        return self._stack.currentWidget()


__all__ = ["SECTIONS", "PrintTestsPage"]
