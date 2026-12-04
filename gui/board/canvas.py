"""The board canvas: millimetres, Y up; clicks, drags and dropped parts in mm."""
from __future__ import annotations

import math

from PySide6.QtCore import QEvent, QPointF, Qt, Signal
from PySide6.QtGui import (
    QPainter,
    QPen,
)
from PySide6.QtWidgets import (
    QGraphicsView,
)

from .common import (
    _COL,
    _MIME,
)


class _Canvas(QGraphicsView):
    """mm canvas, Y up. Emits clicks/drags in mm, accepts dropped parts."""

    pressed = Signal(float, float, object)
    moved = Signal(float, float, bool)
    released = Signal(float, float)
    double = Signal(float, float)
    key = Signal(int, object)
    dropped = Signal(str, float, float)

    def __init__(self, scene):
        super().__init__(scene)
        self.setRenderHint(QPainter.Antialiasing)
        self.setTransformationAnchor(QGraphicsView.AnchorUnderMouse)
        self.setMouseTracking(True)
        self.setAcceptDrops(True)
        self.scale(8, -8)
        self.grid = 1.0
        self._pan = None
        self._space = False
        self.setBackgroundBrush(_COL["bg"])

    def drawBackground(self, painter, rect):
        super().drawBackground(painter, rect)
        step = self.grid
        while step * abs(self.transform().m11()) < 6:
            step *= 5
        for mult, col in ((1, _COL["grid"]), (10, _COL["grid10"])):
            s = step * mult
            painter.setPen(QPen(col, 0))
            x = math.floor(rect.left() / s) * s
            while x <= rect.right():
                painter.drawLine(QPointF(x, rect.top()), QPointF(x, rect.bottom()))
                x += s
            y = math.floor(rect.top() / s) * s
            while y <= rect.bottom():
                painter.drawLine(QPointF(rect.left(), y), QPointF(rect.right(), y))
                y += s

    def wheelEvent(self, ev):
        f = 1.2 if ev.angleDelta().y() > 0 else 1 / 1.2
        self.scale(f, f)

    def _mm(self, pos):
        p = self.mapToScene(pos.toPoint())
        return p.x(), p.y()

    def mousePressEvent(self, ev):
        if ev.button() == Qt.MiddleButton or (self._space and ev.button() == Qt.LeftButton):
            self._pan = ev.position()
            return
        self.pressed.emit(*self._mm(ev.position()), ev.button())

    def mouseMoveEvent(self, ev):
        if self._pan is not None:
            d = ev.position() - self._pan
            self._pan = ev.position()
            self.horizontalScrollBar().setValue(int(self.horizontalScrollBar().value() - d.x()))
            self.verticalScrollBar().setValue(int(self.verticalScrollBar().value() - d.y()))
            return
        self.moved.emit(*self._mm(ev.position()), bool(ev.buttons() & Qt.LeftButton))

    def mouseReleaseEvent(self, ev):
        if self._pan is not None:
            self._pan = None
            return
        self.released.emit(*self._mm(ev.position()))

    def mouseDoubleClickEvent(self, ev):
        self.double.emit(*self._mm(ev.position()))

    def wants_escape(self) -> bool:
        """Something for Esc to stop here (the editor sets this); else Esc
        is the window's (cancel a slice)."""
        return False

    def event(self, ev):
        if ev.type() == QEvent.ShortcutOverride and ev.key() == Qt.Key_Escape and self.wants_escape():
            ev.accept()                    # the key comes to keyPressEvent, not to the window's shortcut
            return True
        return super().event(ev)

    def keyPressEvent(self, ev):
        if ev.key() == Qt.Key_Space:
            self._space = True
        self.key.emit(ev.key(), ev.modifiers())
        super().keyPressEvent(ev)

    def keyReleaseEvent(self, ev):
        if ev.key() == Qt.Key_Space:
            self._space = False
        super().keyReleaseEvent(ev)

    def dragEnterEvent(self, ev):
        if ev.mimeData().hasFormat(_MIME):
            ev.acceptProposedAction()

    def dragMoveEvent(self, ev):
        if ev.mimeData().hasFormat(_MIME):
            ev.acceptProposedAction()

    def dropEvent(self, ev):
        key = bytes(ev.mimeData().data(_MIME)).decode()
        self.dropped.emit(key, *self._mm(ev.position()))
        ev.acceptProposedAction()
