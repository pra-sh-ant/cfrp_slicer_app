"""A table for a setting typed as a list (remake plan task 2.6): Hold
Points, PA Table, Bolt Holes, Drill After Curing.

It stands where the text box stood and behaves like one to the settings
panel: `text()`, `setText()`, `textChanged`, `editingFinished`. The text is
the stored value (`cfrp_app.text_tables` reads and writes it); a table that
is not edited keeps its text exactly. One row per entry, a × per row, and
"+ Add" under the table.
"""
from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QAbstractItemView,
    QAbstractSpinBox,
    QCheckBox,
    QDoubleSpinBox,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QPushButton,
    QSpinBox,
    QTableWidget,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from cfrp_app import text_tables as tt

_VISIBLE_ROWS = 5          # more rows scroll


class TextTable(QWidget):
    textChanged = Signal(str)
    editingFinished = Signal()

    def __init__(self, key: str, label: str = "", parent=None):
        super().__init__(parent)
        self.setObjectName("textTable")
        self.key, self.spec = key, tt.TABLES[key]
        self._label = label or key
        self._text = ""
        self._rows: list[tuple] = []
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(4)
        cols = self.spec.columns
        self.table = QTableWidget(0, len(cols) + 1)
        self.table.setTabKeyNavigation(False)            # Tab leaves; the arrow keys move between cells
        self.table.setHorizontalHeaderLabels([f"{c.name} ({c.unit})" if c.unit else c.name for c in cols] + [""])
        for i, c in enumerate(cols):
            self.table.horizontalHeaderItem(i).setToolTip(c.tip)
        head = self.table.horizontalHeader()
        for i in range(len(cols)):
            head.setSectionResizeMode(i, QHeaderView.Stretch)
        head.setSectionResizeMode(len(cols), QHeaderView.Fixed)
        self.table.setColumnWidth(len(cols), 28)
        self.table.verticalHeader().setVisible(False)
        self.table.setSelectionMode(QAbstractItemView.NoSelection)
        self.table.setFocusPolicy(Qt.NoFocus)
        self.table.setAccessibleName(f"{self._label} table")
        lay.addWidget(self.table)
        foot = QHBoxLayout()
        foot.setSpacing(6)
        self.add_btn = QPushButton("+ Add")
        self.add_btn.setAccessibleName(f"Add a row to {self._label}")
        self.add_btn.setToolTip(f"Add a row to {self._label}")
        self.add_btn.clicked.connect(lambda: self.add_row())
        self.empty_lbl = QLabel(f"Empty: {self.spec.empty}")
        self.empty_lbl.setObjectName("hint")
        foot.addWidget(self.add_btn)
        foot.addWidget(self.empty_lbl)
        foot.addStretch(1)                       # the button keeps its own width
        lay.addLayout(foot)
        self.message = QLabel("")
        self.message.setObjectName("caution")
        self.message.setWordWrap(True)
        self.message.setVisible(False)
        lay.addWidget(self.message)
        self._fill()

    # --- the QLineEdit side ------------------------------------------------------------
    def text(self) -> str:
        return self._text

    def setText(self, text) -> None:
        """Show a stored value (no editingFinished, as a text box)."""
        text = str(text or "")
        changed = text != self._text
        self._text = text
        try:
            self._rows = tt.rows(self.key, text)
            self._show_message("")
        except ValueError as exc:
            self._rows = []
            self._show_message(f"Could not be read: {exc} Adding a row replaces it.")
        self._fill()
        if changed:
            self.textChanged.emit(text)

    # --- rows --------------------------------------------------------------------------
    def rows(self) -> list[tuple]:
        return list(self._rows)

    def message_text(self) -> str:
        return self.message.text() if not self.message.isHidden() else ""

    def add_row(self) -> None:
        self._commit([*self._rows, self.spec.new_row(self._rows)])

    def remove_row(self, i: int) -> None:
        self._commit([r for k, r in enumerate(self._rows) if k != i])

    def set_cell(self, row: int, col: int, value) -> None:
        """Change one value as a user would."""
        r = list(self._rows[row])
        r[col] = value
        self._commit([tuple(r) if k == row else x for k, x in enumerate(self._rows)], refill=False)

    def _commit(self, new_rows: list[tuple], refill: bool = True) -> None:
        """Accept rows the slicer would read (else say why and show the
        accepted ones again). A cell edit keeps the cells (and the focus)."""
        try:
            text = tt.text(self.key, new_rows, self._text)
        except ValueError as exc:
            self._show_message(str(exc))
            self._fill()                      # back to the rows that were accepted
            return
        self._show_message("")
        self._rows = [tuple(r) for r in new_rows]
        if refill:
            self._fill()
        if text != self._text:
            self._text = text
            self.textChanged.emit(text)
            self.editingFinished.emit()

    # --- drawing -----------------------------------------------------------------------
    def _show_message(self, text: str) -> None:
        self.message.setText(text)
        self.message.setVisible(bool(text))

    def _fill(self) -> None:
        cols = self.spec.columns
        self.table.setRowCount(len(self._rows))
        for i, r in enumerate(self._rows):
            for j, (c, v) in enumerate(zip(cols, r, strict=False)):
                self.table.setCellWidget(i, j, self._cell(i, j, c, v))
            x = QToolButton()
            x.setObjectName("resetBtn")
            x.setText("×")
            x.setToolTip("Remove this row")
            x.setAccessibleName(f"Remove {self._label} row {i + 1}")
            x.clicked.connect(lambda _=False, k=i: self.remove_row(k))
            self.table.setCellWidget(i, len(cols), x)
        self.table.setVisible(bool(self._rows))
        self.empty_lbl.setVisible(not self._rows)
        head = self.table.horizontalHeader().sizeHint().height()
        row_h = self.table.verticalHeader().defaultSectionSize()
        self.table.setFixedHeight(head + row_h * min(len(self._rows), _VISIBLE_ROWS) + 4)

    def _cell(self, i: int, j: int, c: tt.Column, value) -> QWidget:
        name = f"{self._label} row {i + 1} {c.name}"
        if c.kind == "bool":
            box = QWidget()
            h = QHBoxLayout(box)
            h.setContentsMargins(0, 0, 0, 0)
            chk = QCheckBox()
            chk.setChecked(bool(value))
            chk.setAccessibleName(name)
            chk.setToolTip(c.tip)
            chk.toggled.connect(lambda on, i=i, j=j: self.set_cell(i, j, bool(on)))
            h.addWidget(chk, 0, Qt.AlignCenter)
            return box
        if c.kind == "int":
            w = QSpinBox()
            w.setRange(int(c.lo), int(c.hi))
            w.setValue(int(value))
            w.valueChanged.connect(lambda v, i=i, j=j: self.set_cell(i, j, int(v)))
        else:
            w = QDoubleSpinBox()
            w.setRange(c.lo, c.hi)
            w.setDecimals(c.decimals)
            w.setValue(float(value))
            w.valueChanged.connect(lambda v, i=i, j=j: self.set_cell(i, j, float(v)))
        w.setButtonSymbols(QAbstractSpinBox.NoButtons)
        w.setKeyboardTracking(False)              # a value counts when typing ends
        w.setFrame(False)
        w.setAccessibleName(name)
        w.setToolTip(c.tip)
        return w


__all__ = ["TextTable"]
