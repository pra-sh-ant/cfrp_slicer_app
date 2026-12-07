"""Board's Ink settings, built from `cfrp_app.ink_schema` (remake plan task
8.6, UX audit 2.8): sections, Simple / Advanced / Expert, a search, a reset
button per setting, and the ink machine's commands with the ink heads in a
window of their own. The greying rules are the core's
(`cfrp_core.diw.states.ink_states`); the board passes them to `apply_states`.
"""
from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QButtonGroup,
    QCheckBox,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QDoubleSpinBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QScrollArea,
    QSpinBox,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from cfrp_app import ink_schema as ink
from cfrp_app.schema import LEVELS

from ..a11y import one_tab_stop
from ..design.icons import set_icon
from ..settings_help import DIW_HELP
from ..settings_section import RowLabel, Section

_LEVEL_TEXT = {"simple": "Simple", "advanced": "Advanced", "expert": "Expert"}
_LABEL_MIN, _LABEL_MAX = 96, 160
_LEVEL_TIP = {"simple": "", "advanced": "Advanced setting: listed in Advanced and Expert.",
              "expert": "Expert setting: listed in Expert."}


def _field(s: ink.InkSetting) -> QWidget:
    unit = f" {s.unit}" if s.unit else ""
    if s.kind == "float":
        w = QDoubleSpinBox()
        w.setRange(s.lo, s.hi)
        w.setDecimals(s.decimals)
        w.setSingleStep(s.step)
        w.setValue(s.default)
        w.setSuffix(unit)
    elif s.kind == "int":
        w = QSpinBox()
        w.setRange(int(s.lo), int(s.hi))
        w.setValue(int(s.default))
        w.setSuffix(unit)
        if s.off_text:
            w.setSpecialValueText(s.off_text)
    elif s.kind == "bool":
        w = QCheckBox()
        w.setChecked(bool(s.default))
    elif s.kind == "choice":
        w = QComboBox()
        for c in s.choices:
            w.addItem(ink.COVERAGE_NAMES.get(c, c) if s.key == "insulation_coverage" else c, c)
        w.setCurrentIndex(max(w.findData(s.default), 0))
        w.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
        w.setMinimumContentsLength(10)                # long names elide: the panel has no side scroll
    else:
        w = QLineEdit(str(s.default))
    w.setAccessibleName(s.label)
    return w


class InkSettingsForm(QWidget):
    """The rows of `ink_schema.SETTINGS`; `fields[key]` is each one's widget."""
    edited = Signal()                 # a field changed by the user (not by set_values)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._level = "simple"
        self._mode = "structural"
        self._text = ""
        self._states: dict = {}
        self.fields: dict[str, QWidget] = {}
        self._rows: dict[str, tuple[QLabel, Section]] = {}
        self._resets: dict[str, QToolButton] = {}
        self._shown: dict[str, bool] = {}
        self._sections: dict[str, Section] = {}
        self._labels: list[QLabel] = []                   # one label column for every section
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(6)
        self._lay = lay
        self._search = QLineEdit()
        self._search.setPlaceholderText("Search ink settings…")
        self._search.setClearButtonEnabled(True)
        self._search.setObjectName("settingsSearch")
        self._search.setAccessibleName("Search ink settings")
        self._search.setToolTip("Type part of a setting's name to show only the settings that match")
        self._search.textChanged.connect(self._filter)
        lay.addWidget(self._search)
        lay.addLayout(self._level_row())
        self._machine_note = QPushButton("")
        self._machine_note.setObjectName("quiet")
        self._machine_note.setToolTip("Open the ink machine settings")
        self._machine_note.setAccessibleName("Ink machine settings the search found")
        self._machine_note.clicked.connect(self.open_machine_window)
        self._machine_note.setVisible(False)
        lay.addWidget(self._machine_note)
        for title in ink.SECTIONS:
            sec = Section(title)
            self._sections[title] = sec
            if title != ink.WINDOWED:
                lay.addWidget(sec)
        for s in ink.SETTINGS:
            self._add(s)
        self.machine_btn = QPushButton("Ink machine settings…")
        self.machine_btn.setToolTip("The printer's commands for the ink head (valve, tool, UV), the head "
                                    "offset, the pause before the ink and the ink heads")
        self.machine_btn.clicked.connect(self.open_machine_window)
        lay.addWidget(self.machine_btn)
        lay.addStretch(1)
        self._build_machine_window()
        self.apply_states({}, self._mode)

    # --- building -------------------------------------------------------------------
    def _level_row(self):
        row = QHBoxLayout()
        row.setSpacing(0)
        shows = QLabel("Show")
        shows.setObjectName("hint")
        row.addWidget(shows)
        row.addSpacing(8)
        group = QButtonGroup(self)
        self._level_buttons: dict[str, QToolButton] = {}
        for name, level in zip(("segLeft", "segMid", "segRight"), LEVELS, strict=True):
            b = QToolButton()
            b.setObjectName(name)
            b.setText(_LEVEL_TEXT[level])
            b.setCheckable(True)
            b.setChecked(level == self._level)
            b.setToolTip({"simple": "The ink settings most boards need",
                          "advanced": "Also the settings for tuning the ink",
                          "expert": "Every ink setting (search always finds every setting)"}[level])
            b.clicked.connect(lambda _=False, lv=level: self.set_level(lv))
            group.addButton(b)
            self._level_buttons[level] = b
            row.addWidget(b)
        one_tab_stop(group.buttons())
        row.addStretch(1)
        return row

    def _add(self, s: ink.InkSetting):
        sec = self._sections[s.section]
        w = _field(s)
        lbl = RowLabel(s.label)
        lbl.setObjectName("settingLabel")
        lbl.setWordWrap(True)
        lbl.setBuddy(w)
        cell = QWidget()
        cell.setObjectName("settingCell")
        row = QHBoxLayout(cell)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(4)
        if s.kind == "bool":
            lbl.clicked.connect(lambda w=w: w.isEnabled() and w.toggle())
            row.addWidget(w)
            row.addStretch(1)
        else:
            row.addWidget(w, 1)
        reset = QToolButton()
        reset.setObjectName("resetBtn")
        set_icon(reset, "reset", role="info")
        reset.setFixedSize(22, 22)
        reset.setAccessibleName(f"Reset {s.label}")
        reset.setToolTip("Back to the default")
        reset.clicked.connect(lambda _=False, k=s.key: self.reset_setting(k))
        keep = reset.sizePolicy()
        keep.setRetainSizeWhenHidden(True)
        reset.setSizePolicy(keep)
        reset.setVisible(False)
        row.addWidget(reset)
        sec.form.addRow(lbl, cell)
        self._labels.append(lbl)
        for sig in ("valueChanged", "toggled", "currentIndexChanged", "editingFinished"):
            if hasattr(w, sig):
                getattr(w, sig).connect(self._changed)
                break
        self.fields[s.key] = w
        self._rows[s.key] = (lbl, sec)
        self._resets[s.key] = reset

    def _build_machine_window(self):
        win = QDialog(self)
        win.setObjectName("inkMachineWindow")
        win.setWindowTitle("Ink machine settings")
        win.setModal(False)
        win.setMinimumWidth(400)
        lay = QVBoxLayout(win)
        note = QLabel("The printer's commands for the ink head and where it sits next to the fibre nozzle. "
                      "With several ink heads, each has its own (Ink heads, below).")
        note.setObjectName("hint")
        note.setWordWrap(True)
        lay.addWidget(note)
        body = QWidget()
        self._machine_body = QVBoxLayout(body)
        self._machine_body.setContentsMargins(0, 0, 0, 0)
        sec = self._sections[ink.WINDOWED]
        sec._header.setVisible(False)               # the window's title names it
        sec.set_open(True)
        self._machine_body.addWidget(sec)
        self._machine_body.addStretch(1)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        scroll.setWidget(body)
        scroll.setAccessibleName("Ink machine settings")
        scroll.setAccessibleDescription("Valve, tool and UV commands, head offset, pause before the ink, ink heads")
        lay.addWidget(scroll, 1)
        buttons = QDialogButtonBox(QDialogButtonBox.Close)
        buttons.rejected.connect(win.close)
        buttons.button(QDialogButtonBox.Close).setToolTip("Close the ink machine settings (changes are kept)")
        lay.addWidget(buttons)
        self.machine_window = win

    def set_top(self, widget: QWidget) -> None:
        """Put a widget (the ink preset picker) above the search box."""
        self._lay.insertWidget(0, widget)

    def add_to_machine_window(self, widget: QWidget) -> None:
        """Put a widget (the Ink heads editor) under the machine commands."""
        self._machine_body.insertWidget(self._machine_body.count() - 1, widget)

    def open_machine_window(self) -> None:
        self.machine_window.show()
        self.machine_window.raise_()
        self.machine_window.activateWindow()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._fit_labels()

    def _fit_labels(self):
        """One label column for every section: about 40 % of the width."""
        width = max(_LABEL_MIN, min(_LABEL_MAX, int(self.width() * 0.4)))
        for lbl in self._labels:
            lbl.setFixedWidth(width)
            lbl.setMinimumHeight(lbl.heightForWidth(width))

    # --- values ---------------------------------------------------------------------------
    def value(self, key: str):
        w = self.fields[key]
        if isinstance(w, (QDoubleSpinBox, QSpinBox)):
            return w.value()
        if isinstance(w, QCheckBox):
            return w.isChecked()
        if isinstance(w, QComboBox):
            return w.currentData()
        return w.text()

    def set_values(self, values: dict) -> None:
        """Show values without `edited` (loading a project or a preset)."""
        for key, v in values.items():
            w = self.fields[key]
            w.blockSignals(True)
            try:
                if isinstance(w, QDoubleSpinBox):
                    w.setValue(float(v))
                elif isinstance(w, QSpinBox):
                    w.setValue(int(v))
                elif isinstance(w, QCheckBox):
                    w.setChecked(bool(v))
                elif isinstance(w, QComboBox):
                    w.setCurrentIndex(max(w.findData(v), 0))
                else:
                    w.setText(str(v))
            finally:
                w.blockSignals(False)

    def config_values(self) -> dict:
        """The DiwConfig fields the rows show (Head offset X / Y / Z as one tuple)."""
        out: dict = {}
        for s in ink.SETTINGS:
            if not s.field:
                continue
            v = self.value(s.key)
            if s.index >= 0:
                part = list(out.get(s.field, (0.0, 0.0, 0.0)))
                part[s.index] = v
                v = tuple(part)
            out[s.field] = v
        return out

    def is_modified(self, key: str) -> bool:
        s = ink.BY_KEY[key]
        if not s.field:
            return False
        v = self.value(key)
        if s.kind == "float":
            return abs(v - s.default) > 0.5 * 10 ** -s.decimals
        return v != s.default

    def reset_setting(self, key: str) -> None:
        """One setting back to its default (as a user edit: `edited` follows)."""
        self.set_values({key: ink.BY_KEY[key].default})
        self._changed()

    def reset_shown(self, key: str) -> bool:
        return self._resets[key].isVisibleTo(self) or self._resets[key].isVisibleTo(self.machine_window)

    def _changed(self, *_):
        self._refresh_resets()
        self.edited.emit()

    # --- levels, search, states ------------------------------------------------------------
    def level(self) -> str:
        return self._level

    def set_level(self, level: str) -> None:
        if level not in LEVELS:
            raise ValueError(f"level must be one of {LEVELS}, not {level!r}")
        self._level_buttons[level].setChecked(True)
        self._level = level
        self._apply()

    def search(self, text: str) -> None:
        """Type into the search box."""
        self._search.setText(text)

    def _filter(self, text):
        self._text = text.strip().lower()
        self._apply()

    def row_shown(self, key: str) -> bool:
        return self._shown.get(key, False)

    def shown_keys(self) -> list[str]:
        """The rows the list shows now (the machine window's are not in it)."""
        return [k for k, on in self._shown.items() if on and ink.BY_KEY[k].section != ink.WINDOWED]

    def machine_note(self) -> str:
        return "" if self._machine_note.isHidden() else self._machine_note.text()

    def help(self, key: str) -> str:
        s = ink.BY_KEY[key]
        level = _LEVEL_TIP[s.level]
        text = DIW_HELP.get(s.help, "")
        return f"{text}<br><br><i>{level}</i>" if level else text

    def apply_states(self, states: dict, mode: str) -> None:
        """Grey out what does not apply (`ink_states`), list what the mode,
        the level and the search ask for."""
        self._states = states
        self._mode = mode
        self._apply()

    def _apply(self):
        unused = dict.fromkeys(ink.SECTIONS, 0)
        found = []
        for s in ink.SETTINGS:
            lbl, sec = self._rows[s.key]
            w = self.fields[s.key]
            windowed = s.section == ink.WINDOWED
            if windowed:               # its window lists every machine command; a search points to it
                hit = s.modes is None or self._mode in s.modes
                if self._text and ink.listed(s, self._level, self._mode, self._text, DIW_HELP):
                    found.append(s.label)
            else:
                hit = ink.listed(s, self._level, self._mode, self._text, DIW_HELP)
            self._shown[s.key] = hit
            sec.form.setRowVisible(lbl, hit)
            st = self._states.get(s.key)
            on = st is None or st.enabled
            w.setEnabled(on)
            lbl.setEnabled(on)
            tip = self.help(s.key)
            tip = tip if on else f"<b>Not used here.</b> {st.reason}<br><br>{tip}"
            w.setToolTip(tip)
            lbl.setToolTip(tip)
            if hit and not on:
                unused[s.section] += 1
        for title, sec in self._sections.items():
            if title == ink.WINDOWED:
                continue
            any_shown = any(self._shown[s.key] for s in ink.SETTINGS if s.section == title)
            sec.setVisible(any_shown)
            sec.set_unused(unused[title])
            if self._text and any_shown:
                sec.set_open(True)
        more = f" + {len(found) - 2} more" if len(found) > 2 else ""
        self._machine_note.setText(f"Found in Ink machine settings: {', '.join(found[:2])}{more}  ›" if found else "")
        self._machine_note.setVisible(bool(found))
        self._refresh_resets()
        self._fit_labels()

    def _refresh_resets(self):
        for s in ink.SETTINGS:
            reset = self._resets[s.key]
            modified = self.is_modified(s.key)
            reset.setVisible(modified)
            reset.setEnabled(self.fields[s.key].isEnabled())
            if modified:
                default = s.default
                if s.kind == "bool":
                    default = "on" if default else "off"
                elif s.kind == "choice":
                    default = ink.COVERAGE_NAMES.get(default, default)
                elif s.kind == "float":
                    default = f"{default:.{s.decimals}f}"
                reset.setToolTip(f"Back to the default: {default} {s.unit}".strip())
            else:
                reset.setToolTip("Back to the default")
            lbl = self._rows[s.key][0]
            if (lbl.property("modified") == "true") != modified:
                lbl.setProperty("modified", "true" if modified else "false")
                lbl.style().unpolish(lbl)
                lbl.style().polish(lbl)


__all__ = ["InkSettingsForm"]
