"""Easy mode: the numbered steps and the parts list to drag from."""
from __future__ import annotations

from PySide6.QtCore import QMimeData, Qt
from PySide6.QtGui import (
    QDrag,
)
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from cfrp_core.diw import edit as ed
from cfrp_core.diw.presets import INK_PRESETS

from ..settings_help import DIW_HELP
from .common import (
    _MIME,
    HINTS,
    MODES,
    WIDTHS,
    _slice_hint,
    _spin,
    _step,
)


class _Palette(QListWidget):
    """Parts list: drag an item onto the board, or click it then click."""

    def __init__(self):
        super().__init__()
        self.setDragEnabled(True)
        self.setObjectName("issues")
        for key, (label, _, _, desc) in ed.PALETTE.items():
            it = QListWidgetItem(label)
            it.setData(Qt.UserRole, key)
            it.setToolTip(desc + "\nDrag it onto the board (or click it, then click the board).")
            self.addItem(it)

    def startDrag(self, actions):
        it = self.currentItem()
        if it is None:
            return
        mime = QMimeData()
        mime.setData(_MIME, it.data(Qt.UserRole).encode())
        drag = QDrag(self)
        drag.setMimeData(mime)
        drag.exec(Qt.CopyAction)


class BoardPalette:
    """PcbEditor methods: easy mode: the numbered steps and the parts list to drag from."""

    # ------------------------------------------------------------------
    # Easy mode
    # ------------------------------------------------------------------
    def _build_easy(self):
        w = QWidget()
        v = QVBoxLayout(w)
        v.setSpacing(6)
        box, lay = _step(1, "Board")
        form = QFormLayout()
        self.e_w = _spin(10, 1000, 60, 1, 0)
        self.e_h = _spin(10, 1000, 40, 1, 0)
        self.e_w.setToolTip("Board width (left to right)")
        self.e_h.setToolTip("Board height (front to back)")
        form.addRow("Width", self.e_w)
        form.addRow("Height", self.e_h)
        lay.addLayout(form)
        self.e_round = QCheckBox("Rounded corners (better for fibre)")
        self.e_round.setChecked(True)
        self.e_round.setToolTip("Round the board's corners so the fibre can follow the edge (bend radius)")
        lay.addWidget(self.e_round)
        b = QPushButton("Make board")
        b.setToolTip("Replace the board outline with this size (parts and wires stay)")
        b.clicked.connect(self.make_board)
        lay.addWidget(b)
        v.addWidget(box)

        box, lay = _step(2, "Holes")
        b = QPushButton("Add 4 corner holes (M3)")
        b.setToolTip("Screw holes 5 mm in from each corner")
        b.clicked.connect(lambda: self.commit(ed.corner_holes(self.design)))
        lay.addWidget(b)
        b = QPushButton("Place a hole…")
        b.setToolTip("Then click on the board where it goes")
        b.clicked.connect(lambda: self.set_tool("hole"))
        lay.addWidget(b)
        v.addWidget(box)

        box, lay = _step(3, "Parts")
        lbl = QLabel("Drag onto the board:")
        lbl.setObjectName("hint")
        lay.addWidget(lbl)
        self.palette = _Palette()
        self.palette.setMinimumHeight(230)
        self.palette.itemClicked.connect(lambda it: self.start_place(it.data(Qt.UserRole)))
        lay.addWidget(self.palette)
        v.addWidget(box)

        box, lay = _step(4, "Wires")
        self.e_width = QComboBox()
        for label, val in WIDTHS:
            self.e_width.addItem(label, val)
        self.e_width.setCurrentIndex(1)
        self.e_width.setToolTip("How wide the wire is printed. Wide wires carry more current.")
        lay.addWidget(self.e_width)
        b = QPushButton("Draw wire")
        b.setToolTip("Click on a pad, click to bend, double-click on the other pad")
        b.clicked.connect(lambda: self.set_tool("trace"))
        lay.addWidget(b)
        b = QPushButton("Auto-route connections")
        b.setToolTip("Draws a wire for every dashed line (pads with the same net), keeping clear of other "
                     "wires, holes and the edge")
        b.clicked.connect(self.auto_route)
        lay.addWidget(b)
        v.addWidget(box)

        box, lay = _step(5, "Move & rotate")
        row = QHBoxLayout()
        for label, cb, tip in (("Select", lambda: self.set_tool("select"), "Click things to select, drag to move"),
                               ("Rotate 90°", lambda: self.rotate_selected(90),
                                "Rotate the selection 90° (R; Shift+R the other way)"),
                               ("Delete", self.delete_selected, "Remove the selection (Delete)")):
            b = QPushButton(label)
            b.setToolTip(tip)
            b.clicked.connect(cb)
            row.addWidget(b)
        lay.addLayout(row)
        v.addWidget(box)

        box, lay = _step(6, "Check & print")
        self.e_check = QLabel("")
        self.e_check.setWordWrap(True)
        lay.addWidget(self.e_check)
        self.e_ink = QComboBox()
        self.e_ink.addItems(list(INK_PRESETS))
        self.e_ink.setToolTip("Which conductive ink you print with (sets line width, speed and resistance)")
        self.e_ink.currentTextChanged.connect(lambda name: self.apply_ink_preset(name))
        lay.addWidget(self.e_ink)
        self.mode_cb = QComboBox()
        for label, key in MODES:
            self.mode_cb.addItem(label, key)
        self.mode_cb.setToolTip(DIW_HELP["print_mode"])
        lay.addWidget(self.mode_cb)
        lay.addWidget(_slice_hint())
        v.addWidget(box)
        v.addStretch()
        return w

    def show_board_size(self):
        """Step 1's Width and Height show the board in use (it may come from the part, task 5.3a)."""
        if not hasattr(self, "e_w") or len(self.design.outline) < 3:
            return
        xs, ys = [p[0] for p in self.design.outline], [p[1] for p in self.design.outline]
        for spin, size in ((self.e_w, max(xs) - min(xs)), (self.e_h, max(ys) - min(ys))):
            spin.blockSignals(True)
            spin.setValue(round(size))
            spin.blockSignals(False)

    def make_board(self):
        r = 2.0 * self._min_radius if self.e_round.isChecked() else 0.0
        outline = ed.rectangle_outline(self.e_w.value(), self.e_h.value(), r)
        self.commit(self.design.model_copy(update=dict(outline=outline)))
        self.fit()

    def start_place(self, key):
        self._place_key = key
        self._tool = "place"
        self.hint.setText(f"{ed.PALETTE[key][0]}: " + HINTS["place"])

    def _drop(self, key, x, y):
        x, y = self.snap(x, y)
        d, sel = ed.place(self.design, key, x, y)
        self._sel = sel
        self.commit(d)
        self.set_tool("select")
        self._show_props()
