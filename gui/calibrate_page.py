"""The Calibrate workspace (remake plan task 2.1): coupons that measure the
machine and the material, written with the settings in use. Each coupon's
G-code header says how to read the print and which setting to change."""
from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QFrame, QGridLayout, QLabel, QPushButton, QVBoxLayout, QWidget

from cfrp_core.calibration import COUPONS, coupon_instructions

_TITLES = {
    "pump_floor": "Pump-stall floor",
    "bend_radius": "Min bend radius",
    "pressure_advance": "Pressure advance",
    "track_gap": "Track gap",
}


class CalibratePage(QWidget):
    write_all = Signal()            # every fibre coupon and the ink flow coupon, into a folder
    write_one = Signal(str)         # one fibre coupon (its kind)

    def __init__(self, parent=None):
        super().__init__(parent)
        outer = QVBoxLayout(self)
        outer.setContentsMargins(24, 16, 24, 16)
        outer.setSpacing(12)
        title = QLabel("Calibrate")
        title.setObjectName("title")
        outer.addWidget(title)
        intro = QLabel("Print these coupons with the settings in use, read them as each file's header says, and "
                       "set the value they measure. Do it for a new machine, a new tow or a new resin.")
        intro.setObjectName("hint")
        intro.setWordWrap(True)
        outer.addWidget(intro)
        self.all_btn = QPushButton("Write all coupons…")
        self.all_btn.setObjectName("primary")
        self.all_btn.setToolTip("The fibre coupons and the ink flow coupon, into one folder")
        self.all_btn.clicked.connect(self.write_all)
        outer.addWidget(self.all_btn, 0, Qt.AlignLeft)
        grid = QGridLayout()
        grid.setHorizontalSpacing(16)
        grid.setVerticalSpacing(8)
        self.buttons: dict[str, QPushButton] = {}
        for row, kind in enumerate(COUPONS):
            card = QFrame()
            card.setObjectName("card")
            lay = QVBoxLayout(card)
            name = QLabel(_TITLES.get(kind, kind.replace("_", " ").capitalize()))
            name.setObjectName("title")
            how = QLabel(" ".join(coupon_instructions(kind)))
            how.setWordWrap(True)
            how.setObjectName("hint")
            btn = QPushButton("Write G-code…")
            btn.setAccessibleName(f"Write the {name.text()} coupon")
            btn.setToolTip(f"Write the G-code of the {name.text().lower()} to a file")
            btn.clicked.connect(lambda _=False, k=kind: self.write_one.emit(k))
            self.buttons[kind] = btn
            lay.addWidget(name)
            lay.addWidget(how)
            lay.addWidget(btn, 0, Qt.AlignLeft)
            grid.addWidget(card, row // 2, row % 2)
        outer.addLayout(grid)
        outer.addStretch(1)
