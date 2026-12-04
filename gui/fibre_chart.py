"""Fibre per layer (remake plan task 3.3): one bar per layer, the metres of
carbon tow laid on it (cfrp_core.pipeline.fibre_per_layer, which adds up to
the slice's fibre length). One series, so one hue (the theme's accent) and
no legend: the title names it. Hover a bar for its value; "Table" shows
the same numbers as a table.
"""
from __future__ import annotations

import math

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QPainter, QPainterPath, QPen
from PySide6.QtWidgets import (
    QHBoxLayout,
    QLabel,
    QStackedWidget,
    QTableWidget,
    QTableWidgetItem,
    QToolButton,
    QToolTip,
    QVBoxLayout,
    QWidget,
)

from cfrp_core.pipeline import fibre_per_layer

from .design.runtime import color as theme_color
from .design.runtime import manager as theme_manager

_GAP = 2           # px between bars (surface shows through)
_ROUND = 4         # px radius of a bar's top
_LEFT, _BOTTOM, _TOP, _RIGHT = 44, 20, 8, 6


def _nice_step(top: float) -> float:
    """A round grid step giving 2 to 5 lines up to `top`."""
    if top <= 0:
        return 1.0
    raw = top / 4
    mag = 10 ** math.floor(math.log10(raw))
    return next(m * mag for m in (1, 2, 2.5, 5, 10) if m * mag >= raw)


class _Bars(QWidget):
    def __init__(self, chart):
        super().__init__()
        self._chart = chart
        self._hover = -1
        self.setMouseTracking(True)
        self.setMinimumHeight(140)
        self.setAccessibleName("Fibre per layer chart")
        # A bound method, not a lambda: Qt drops the connection with the widget.
        theme_manager().changed.connect(self._on_theme)

    def _on_theme(self, _theme) -> None:
        self.update()

    def _geometry(self):
        bars = self._chart.bars()
        plot = QRectF(_LEFT, _TOP, max(1, self.width() - _LEFT - _RIGHT), max(1, self.height() - _TOP - _BOTTOM))
        top_m = max((mm for _l, mm in bars), default=0.0) / 1000.0
        step = _nice_step(top_m)
        y_max = max(step, math.ceil(top_m / step - 1e-9) * step)
        slot = plot.width() / max(1, len(bars))
        return bars, plot, y_max, step, slot

    def _index_at(self, x: float) -> int:
        bars, plot, _y, _s, slot = self._geometry()
        i = int((x - plot.left()) // slot) if slot > 0 else -1
        return i if 0 <= i < len(bars) else -1

    def mouseMoveEvent(self, event):
        i = self._index_at(event.position().x())
        if i != self._hover:
            self._hover = i
            self.update()
        if i >= 0:
            QToolTip.showText(event.globalPosition().toPoint(), self._chart.tip_for(i), self)
        else:
            QToolTip.hideText()

    def leaveEvent(self, event):
        self._hover = -1
        self.update()
        super().leaveEvent(event)

    def paintEvent(self, event):
        bars, plot, y_max, step, slot = self._geometry()
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        muted, grid = theme_color("text_muted"), theme_color("border")
        p.setPen(QPen(grid, 1))
        font = p.font()
        font.setPixelSize(11)
        p.setFont(font)
        k = 0
        while k * step <= y_max + 1e-9:                       # recessive grid, labelled in metres
            y = plot.bottom() - plot.height() * (k * step) / y_max
            p.setPen(QPen(grid, 1))
            p.drawLine(QPointF(plot.left(), y), QPointF(plot.right(), y))
            p.setPen(muted)
            p.drawText(QRectF(0, y - 8, _LEFT - 6, 16), Qt.AlignRight | Qt.AlignVCenter, f"{k * step:g}")
            k += 1
        if not bars:
            p.setPen(muted)
            p.drawText(plot, Qt.AlignCenter, "Nothing sliced yet.")
            return
        gap = _GAP if slot >= 4 else 0
        w = max(1.0, slot - gap)
        for i, (_layer, mm) in enumerate(bars):
            h = plot.height() * (mm / 1000.0) / y_max
            if h <= 0:
                continue
            x = plot.left() + i * slot + gap / 2
            rect = QRectF(x, plot.bottom() - h, w, h)
            r = min(_ROUND, w / 2, h)
            path = QPainterPath()
            if r >= 1:                                       # rounded top, square on the baseline
                path.addRoundedRect(rect, r, r)
                path.addRect(QRectF(x, rect.bottom() - r, w, r))
                path = path.simplified()
            else:
                path.addRect(rect)
            p.fillPath(path, theme_color("accent_hover" if i == self._hover else "accent"))
        p.setPen(muted)                                      # first and last layer under the axis
        first, last = bars[0][0], bars[-1][0]
        p.drawText(QRectF(plot.left(), plot.bottom() + 2, 60, _BOTTOM - 2), Qt.AlignLeft | Qt.AlignTop,
                   f"L{first}")
        if last != first:
            p.drawText(QRectF(plot.right() - 60, plot.bottom() + 2, 60, _BOTTOM - 2),
                       Qt.AlignRight | Qt.AlignTop, f"L{last}")


class FibreChart(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self._bars: list[tuple[int, float]] = []
        lay = QVBoxLayout(self)
        lay.setContentsMargins(6, 6, 6, 6)
        lay.setSpacing(4)
        head = QHBoxLayout()
        self.title = QLabel("Fibre per layer (m)")
        self.title.setObjectName("chartTitle")
        self.total = QLabel("")
        self.total.setObjectName("hint")
        self.table_btn = QToolButton()
        self.table_btn.setObjectName("chip")
        self.table_btn.setText("Table")
        self.table_btn.setCheckable(True)
        self.table_btn.setToolTip("Show the numbers as a table")
        self.table_btn.toggled.connect(lambda on: self._stack.setCurrentIndex(1 if on else 0))
        head.addWidget(self.title)
        head.addStretch(1)
        head.addWidget(self.table_btn)
        lay.addLayout(head)
        lay.addWidget(self.total)
        self._stack = QStackedWidget()
        self.plot = _Bars(self)
        self.table = QTableWidget(0, 2)
        self.table.setHorizontalHeaderLabels(["Layer", "Fibre (m)"])
        self.table.setAccessibleName("Fibre per layer")
        self.table.setTabKeyNavigation(False)            # Tab leaves; the arrow keys move between cells
        self.table.setAccessibleDescription("Each layer's fibre length in metres; the rows add up to the total")
        self.table.verticalHeader().setVisible(False)
        self.table.horizontalHeader().setStretchLastSection(True)
        self.table.setEditTriggers(QTableWidget.NoEditTriggers)
        self._stack.addWidget(self.plot)
        self._stack.addWidget(self.table)
        lay.addWidget(self._stack, 1)
        self.set_trajectory([])

    # --- data ----------------------------------------------------------------------
    def set_trajectory(self, trajectory) -> None:
        self._bars = sorted(fibre_per_layer(trajectory).items())
        total = self.total_mm()
        n = len(self._bars)
        self.total.setText(f"Total {total / 1000:.2f} m over {n} layer{'s' if n != 1 else ''}" if n else "")
        rows = self.table_rows()
        self.table.setRowCount(len(rows))
        for i, (layer, metres) in enumerate(rows):
            for j, text in enumerate((str(layer), metres)):
                item = QTableWidgetItem(text)
                item.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
                self.table.setItem(i, j, item)
        self.plot.update()

    def bars(self) -> list[tuple[int, float]]:
        """(layer, mm of fibre) per layer, bottom first."""
        return list(self._bars)

    def total_mm(self) -> float:
        return sum(mm for _l, mm in self._bars)

    def table_rows(self) -> list[tuple[int, str]]:
        return [(layer, f"{mm / 1000:.3f}") for layer, mm in self._bars]

    def tip_for(self, i: int) -> str:
        layer, mm = self._bars[i]
        share = mm / self.total_mm() * 100 if self.total_mm() > 0 else 0.0
        return f"Layer {layer}: {mm / 1000:.3f} m ({share:.0f} % of the fibre)"


__all__ = ["FibreChart"]
