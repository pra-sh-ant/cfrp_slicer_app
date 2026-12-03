"""Icons drawn from SVG in the theme's colours (remake plan task 5.4).

Symbol glyphs (↺ ⋯ ▲ ▼) are missing from some fonts and show as a box;
these are drawn instead. An icon file in `icons/` paints with
`currentColor`, which becomes a theme role's colour; a button given an
icon with `set_icon` is redrawn when the theme changes.
"""
from __future__ import annotations

from PySide6.QtCore import QByteArray, QObject, QSize, Qt
from PySide6.QtGui import QIcon, QPainter, QPixmap
from PySide6.QtSvg import QSvgRenderer

from .runtime import current, manager
from .style import ICON_DIR

_SIZES = (16, 24, 32, 48)


def icon(name: str, role: str = "text") -> QIcon:
    """The icon `name` (icons/<name>.svg) in the current theme's `role` colour."""
    svg = (ICON_DIR / f"{name}.svg").read_text(encoding="utf-8")
    renderer = QSvgRenderer(QByteArray(svg.replace("currentColor", getattr(current(), role)[:7]).encode()))
    out = QIcon()
    for px in _SIZES:
        pm = QPixmap(px, px)
        pm.fill(Qt.transparent)
        painter = QPainter(pm)
        renderer.render(painter)
        painter.end()
        out.addPixmap(pm)
    return out


class _Redraw(QObject):
    """Child of an icon button: gives it the icon again in the new theme's colour (and goes with it)."""

    def __init__(self, button):
        super().__init__(button)
        self.name, self.role = "", "text"
        manager().changed.connect(self.redraw)

    def redraw(self, *_):
        button = self.parent()
        if button is not None and self.name:
            button.setIcon(icon(self.name, self.role))


def set_icon(button, name: str, role: str = "text", size: int = 14) -> None:
    """Give `button` the icon `name`; it follows theme changes."""
    redraw = button.findChild(_Redraw) or _Redraw(button)
    redraw.name, redraw.role = name, role
    button.setIcon(icon(name, role))
    button.setIconSize(QSize(size, size))


__all__ = ["icon", "set_icon"]
