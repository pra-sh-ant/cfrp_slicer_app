"""A collapsible settings section and a row label whose click flips a switch:
shared by the part's settings panel (`gui/controls_panel.py`) and Board's Ink
settings (`gui/board/ink_form.py`)."""
from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QFormLayout, QLabel, QSizePolicy, QToolButton, QVBoxLayout, QWidget


class RowLabel(QLabel):
    """A row's label; a click on a switch's label flips the switch."""
    clicked = Signal()

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            self.clicked.emit()
        super().mousePressEvent(event)


class Section(QWidget):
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
