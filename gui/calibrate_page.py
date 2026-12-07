"""The Calibrate workspace (remake plan tasks 2.1 and 4.3): coupons that
measure the material, written with the settings in use. Each card says
which setting its coupon measures and how to read the print, writes the
G-code, and takes the measured value: `measured(key, value)` asks the
window to set it and keep it in the user's material preset."""
from __future__ import annotations

from PySide6.QtCore import QLocale, Qt, Signal
from PySide6.QtGui import QDoubleValidator
from PySide6.QtWidgets import QFrame, QGridLayout, QHBoxLayout, QLabel, QLineEdit, QPushButton, QVBoxLayout, QWidget

from cfrp_app import schema
from cfrp_core.calibration import COUPONS, MEASURES, coupon_instructions

_TITLES = {
    "pump_floor": "Lowest feeding speed",
    "bend_radius": "Min bend radius",
    "pressure_advance": "Pressure advance",
    "track_gap": "Track gap",
}


def plain_instructions(kind: str) -> str:
    """The coupon's instructions as the card shows them: the settings by their
    names in the panel, and "slow, then fast" for "slow -> fast" (no arrow
    glyph: some fonts lack it). The G-code header keeps the core's text."""
    text = " ".join(coupon_instructions(kind)).replace(" -> ", ", then ")
    names = {old.split(" (")[0]: schema.BY_KEY[k].label for k, old in schema.OLD_LABELS.items()}
    names.update({s.label.title(): s.label for s in schema.SETTINGS})          # "Track Gap" -> "Track gap"
    for old in sorted(names, key=len, reverse=True):
        text = text.replace(old, names[old])
    return text


class CalibratePage(QWidget):
    write_all = Signal()            # every fibre coupon and the ink flow coupon, into a folder
    write_one = Signal(str)         # one fibre coupon (its kind)
    measured = Signal(str, float)   # a measured value: setting key, value

    def __init__(self, parent=None):
        super().__init__(parent)
        outer = QVBoxLayout(self)
        outer.setContentsMargins(24, 16, 24, 16)
        outer.setSpacing(12)
        title = QLabel("Calibrate")
        title.setObjectName("title")
        outer.addWidget(title)
        intro = QLabel("Print these coupons with the settings in use and read each one as its card says. Type the "
                       "value you read and Save to material: it is set and kept in your fibre & resin preset. Do it "
                       "for a new machine, a new tow or a new resin.")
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
        self.fields: dict[str, QLineEdit] = {}
        self.save_buttons: dict[str, QPushButton] = {}
        self._measures: dict[str, QLabel] = {}
        self._saved: dict[str, QLabel] = {}
        for row, kind in enumerate(COUPONS):
            card = QFrame()
            card.setObjectName("card")
            lay = QVBoxLayout(card)
            name = QLabel(_TITLES.get(kind, kind.replace("_", " ").capitalize()))
            name.setObjectName("title")
            setting = schema.BY_KEY[MEASURES[kind]]
            unit = f" ({setting.unit})" if setting.unit else ""
            measures = QLabel(f"Measures: {setting.label}{unit}")
            self._measures[kind] = measures
            how = QLabel(plain_instructions(kind))
            how.setWordWrap(True)
            how.setObjectName("hint")
            btn = QPushButton("Write G-code…")
            btn.setAccessibleName(f"Write the {name.text()} coupon")
            btn.setToolTip(f"Write the G-code of the {name.text().lower()} to a file")
            btn.clicked.connect(lambda _=False, k=kind: self.write_one.emit(k))
            self.buttons[kind] = btn
            # The value read off the print: empty until typed (no fake zero; 0 is a real value for some).
            field = QLineEdit()
            field.setPlaceholderText(f"Measured{', ' + setting.unit if setting.unit else ''}")
            field.setAccessibleName(f"Measured {setting.label}")
            field.setToolTip(f"The {setting.label} read off the printed coupon ({setting.lo:g} to {setting.hi:g})")
            check = QDoubleValidator(setting.lo, setting.hi, setting.decimals, field)
            check.setNotation(QDoubleValidator.StandardNotation)
            check.setLocale(QLocale.c())
            field.setValidator(check)
            save = QPushButton("Save to material")
            save.setAccessibleName(f"Save the measured {setting.label} to the material preset")
            save.setToolTip(f"Set {setting.label} and keep it in your fibre & resin preset (a built-in one is "
                            "copied first)")
            save.setEnabled(False)
            field.textChanged.connect(lambda _t, f=field, b=save: b.setEnabled(f.hasAcceptableInput()))
            field.returnPressed.connect(save.click)
            save.clicked.connect(lambda _=False, k=kind: self._save(k))
            self.fields[kind], self.save_buttons[kind] = field, save
            saved = QLabel()
            saved.setObjectName("hint")
            saved.setWordWrap(True)
            saved.setVisible(False)
            self._saved[kind] = saved
            entry = QHBoxLayout()
            entry.addWidget(field, 1)
            entry.addWidget(save)
            lay.addWidget(name)
            lay.addWidget(measures)
            lay.addWidget(how)
            lay.addWidget(btn, 0, Qt.AlignLeft)
            lay.addLayout(entry)
            lay.addWidget(saved)
            grid.addWidget(card, row // 2, row % 2)
        outer.addLayout(grid)
        outer.addStretch(1)

    def _save(self, kind: str):
        field = self.fields[kind]
        if field.hasAcceptableInput():
            self.measured.emit(MEASURES[kind], float(field.text()))

    def show_saved(self, key: str, text: str):
        """Say under the card measuring `key` where its value went."""
        for kind, k in MEASURES.items():
            if k == key:
                self._saved[kind].setText(text)
                self._saved[kind].setVisible(bool(text))

    def measures_text(self, kind: str) -> str:
        return self._measures[kind].text()

    def saved_text(self, kind: str) -> str:
        return self._saved[kind].text()
