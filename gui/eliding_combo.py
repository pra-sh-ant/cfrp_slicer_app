"""A drop-down that ends its text with "…" when it is too narrow, and can show
short names for its items (UX audit 2026-12-07, task 8.3).

The items keep their real text (`currentText`, `findText`, the settings API
and project files use it); only what is drawn changes: the closed box shows
the short name, elided to fit, and the list shows the short names.
"""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QComboBox,
    QStyle,
    QStyledItemDelegate,
    QStyleOptionComboBox,
    QStylePainter,
)


class _NameDelegate(QStyledItemDelegate):
    """Draws each list item under its short name."""

    def __init__(self, names: dict[str, str], parent=None):
        super().__init__(parent)
        self._names = names

    def initStyleOption(self, option, index):
        super().initStyleOption(option, index)
        option.text = self._names.get(option.text, option.text)


class ElidingComboBox(QComboBox):
    """`names` maps an item's text to the name shown for it (others show as they are)."""

    def __init__(self, names: dict[str, str] | None = None, min_chars: int = 8, parent=None):
        super().__init__(parent)
        self._names = dict(names or {})
        if self._names:
            self.setItemDelegate(_NameDelegate(self._names, self))
        self.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
        self.setMinimumContentsLength(min_chars)

    def shown_name(self, text: str | None = None) -> str:
        """The name drawn for an item's text (the current one by default)."""
        text = self.currentText() if text is None else text
        return self._names.get(text, text)

    def shown_text(self) -> str:
        """What the closed box shows now: the short name, elided to fit."""
        opt = QStyleOptionComboBox()
        self.initStyleOption(opt)
        rect = self.style().subControlRect(QStyle.CC_ComboBox, opt, QStyle.SC_ComboBoxEditField, self)
        room = rect.width() - (opt.iconSize.width() + 4 if not opt.currentIcon.isNull() else 0)
        return self.fontMetrics().elidedText(self.shown_name(), Qt.ElideRight, max(room, 0))

    def paintEvent(self, _event):
        painter = QStylePainter(self)
        opt = QStyleOptionComboBox()
        self.initStyleOption(opt)
        painter.drawComplexControl(QStyle.CC_ComboBox, opt)
        opt.currentText = self.shown_text()
        painter.drawControl(QStyle.CE_ComboBoxLabel, opt)


__all__ = ["ElidingComboBox"]
