"""Command palette (Ctrl+K) and the keyboard shortcut map (remake plan task 6.2).

The palette lists every menu action (read from the menu bar each time it
opens, so Open Recent and the export state are current) and every setting;
typing narrows the list, Enter runs the chosen row. The shortcut map lists
the menu shortcuts and the keys that have no menu item (Board drawing, 3D
view, rows of choices).
"""
from __future__ import annotations

import re
from collections.abc import Callable, Sequence
from dataclasses import dataclass

from PySide6.QtCore import QEvent, Qt
from PySide6.QtGui import QAction, QKeySequence, QPalette
from PySide6.QtWidgets import (
    QAbstractItemView,
    QDialog,
    QDialogButtonBox,
    QHeaderView,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMenuBar,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
)


@dataclass(frozen=True)
class Command:
    text: str                           # what the row says: "File > Export > G-code…", "Setting: Speed (Motion)"
    run: Callable[[], None]
    keys: str = ""                      # its shortcut, if it has one
    enabled: bool = True
    tip: str = ""
    action: QAction | None = None       # the menu action it runs, if it is one
    words: str = ""                     # more words it is found by, not shown (a setting's old name)


def _plain(text: str) -> str:
    """A menu text without its mnemonic and an embedded shortcut ("Undo\\tCtrl+Z")."""
    return text.split("\t")[0].replace("&&", "\0").replace("&", "").replace("\0", "&").strip()


def _keys(action: QAction) -> str:
    k = action.shortcut().toString(QKeySequence.NativeText)
    return k or (action.text().split("\t")[1].strip() if "\t" in action.text() else "")


def menu_commands(menubar: QMenuBar) -> list[Command]:
    """Every action of the menu bar, in menu order, named by its menu path."""
    out = []

    def walk(menu, path):
        for a in menu.actions():
            if a.isSeparator():
                continue
            name = _plain(a.text())
            if a.menu() is not None:
                walk(a.menu(), f"{path} > {name}")
            elif name:
                tip = a.toolTip() if a.toolTip() and _plain(a.toolTip()) != name else ""
                out.append(Command(f"{path} > {name}", a.trigger, _keys(a), a.isEnabled(), tip, a))

    for top in menubar.actions():
        if top.menu() is not None:
            walk(top.menu(), _plain(top.text()))
    return out


def _score(query_words: Sequence[str], text: str) -> int | None:
    low = text.lower()
    words = re.findall(r"[\w-]+", low)
    total = 0
    for q in query_words:
        if any(w.startswith(q) for w in words):
            total += 2
        elif q in low:
            total += 1
        else:
            return None
    return total


def rank(query: str, commands: Sequence[Command]) -> list[Command]:
    """The commands that hold every word of `query`, those matching at word
    starts first, then in their own order. An empty query keeps them all."""
    words = query.lower().split()
    if not words:
        return list(commands)
    scored = [(s, i, c) for i, c in enumerate(commands)
              if (s := _score(words, f"{c.text} {c.words}")) is not None]
    return [c for _s, _i, c in sorted(scored, key=lambda t: (-t[0], t[1]))]


class CommandPalette(QDialog):
    """Type to find a menu action or a setting; Enter runs it, Esc closes."""

    def __init__(self, commands: Callable[[], list[Command]], parent=None):
        super().__init__(parent)
        self.setWindowTitle("Command palette")
        self.setMinimumWidth(520)
        self._source = commands
        self._all: list[Command] = []
        self._shown: list[Command] = []
        lay = QVBoxLayout(self)
        self.query = QLineEdit()
        self.query.setPlaceholderText("Type a command or a setting…")
        self.query.setAccessibleName("Command or setting")
        self.query.setToolTip("Words to look for; Up and Down choose a row, Enter runs it, Esc closes")
        self.query.textChanged.connect(self._fill)
        self.query.installEventFilter(self)
        lay.addWidget(self.query)
        self.results = QListWidget()
        self.results.setAccessibleName("Matches")
        self.results.setAccessibleDescription("Menu actions and settings that match; Enter runs the chosen one")
        self.results.setMinimumHeight(320)
        self.results.itemActivated.connect(lambda item: self.run_row(self.results.row(item)))
        lay.addWidget(self.results, 1)
        self.note = QLabel("")
        self.note.setObjectName("hint")
        self.note.setWordWrap(True)
        lay.addWidget(self.note)

    # --- opening and the list ---------------------------------------------------------------
    def open_palette(self) -> None:
        self._all = self._source()
        self.note.setText("")
        self.query.clear()
        self._fill("")
        parent = self.parentWidget()
        if parent is not None:
            g = parent.geometry()
            self.adjustSize()
            self.move(g.x() + (g.width() - self.width()) // 2, g.y() + 60)
        self.show()
        self.raise_()
        self.activateWindow()
        self.query.setFocus(Qt.ShortcutFocusReason)

    def commands(self) -> list[Command]:
        return list(self._all)

    def _fill(self, text: str) -> None:
        self._shown = rank(text, self._all)
        self.results.clear()
        grey = self.palette().color(QPalette.Disabled, QPalette.Text)
        for c in self._shown:
            label = c.text + (f"    {c.keys}" if c.keys else "") + ("" if c.enabled else "    (not available now)")
            item = QListWidgetItem(label)
            if c.tip:
                item.setToolTip(c.tip)
            if not c.enabled:
                item.setForeground(grey)
            self.results.addItem(item)
        if self._shown:
            self.results.setCurrentRow(0)

    def count(self) -> int:
        return len(self._shown)

    def row_text(self, row: int) -> str:
        return self._shown[row].text

    # --- running -----------------------------------------------------------------------------
    def run_current(self) -> None:
        self.run_row(self.results.currentRow())

    def run_row(self, row: int) -> None:
        if not 0 <= row < len(self._shown):
            return
        c = self._shown[row]
        if not c.enabled:
            self.note.setText(f"{c.text} is not available now.")
            return
        self.hide()
        if self.parentWidget() is not None:
            self.parentWidget().activateWindow()    # the command's focus goes to the window, not back here
        c.run()

    def eventFilter(self, obj, ev):
        if obj is self.query and ev.type() == QEvent.KeyPress:
            if ev.key() in (Qt.Key_Down, Qt.Key_Up, Qt.Key_PageDown, Qt.Key_PageUp):
                self.results.event(ev)          # the list moves while the typing stays in the box
                return True
            if ev.key() in (Qt.Key_Return, Qt.Key_Enter):
                self.run_current()
                return True
        return super().eventFilter(obj, ev)


# --- the shortcut map ------------------------------------------------------------------------
# Keys without a menu item: (where, keys, what they do).
OTHER_KEYS = (
    ("Anywhere", "Esc", "Stop a running slice"),
    ("Anywhere", "Tab / Shift+Tab", "Next / previous control"),
    ("Rows of choices", "Left / Right", "Move along the row and choose (workspaces, Simple / Advanced, ...)"),
    ("3D view", "0", "Iso view"),
    ("3D view", "1 / 2", "View from the top / bottom"),
    ("3D view", "3 / 4", "View from the front / rear"),
    ("3D view", "5 / 6", "View from the left / right"),
    ("3D view", "F", "Fit the part in the view"),
    ("Layer stack", "Up / Down", "Choose the group above / below"),
    ("Board drawing", "R / Shift+R", "Turn the selection 90 degrees, one way / the other"),
    ("Board drawing", "Delete", "Remove the selection"),
    ("Board drawing", "Enter", "Finish the outline or wire being drawn"),
    ("Board drawing", "Esc", "Stop drawing, back to Select"),
    ("Board drawing", "Ctrl+C / Ctrl+V / Ctrl+D", "Copy, paste, duplicate"),
    ("Board drawing", "Ctrl+A", "Select everything"),
    ("Board drawing", "Space + drag", "Move the view"),
)


class ShortcutMap(QDialog):
    """Help > Keyboard shortcuts: every key, what it does and where."""

    def __init__(self, menubar: QMenuBar, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Keyboard shortcuts")
        self.resize(640, 560)
        self._rows = [(c.keys, c.text, "Anywhere") for c in menu_commands(menubar) if c.keys]
        self._rows += [(k, does, where) for where, k, does in OTHER_KEYS]
        lay = QVBoxLayout(self)
        table = QTableWidget(len(self._rows), 3)
        table.setHorizontalHeaderLabels(["Keys", "What it does", "Where"])
        table.setAccessibleName("Keyboard shortcuts")
        table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        table.setTabKeyNavigation(False)
        table.verticalHeader().setVisible(False)
        table.horizontalHeader().setSectionResizeMode(1, QHeaderView.Stretch)
        for r, row in enumerate(self._rows):
            for c, text in enumerate(row):
                table.setItem(r, c, QTableWidgetItem(text))
        table.resizeColumnToContents(0)
        table.resizeColumnToContents(2)
        lay.addWidget(table, 1)
        bb = QDialogButtonBox(QDialogButtonBox.Close)
        bb.rejected.connect(self.reject)
        lay.addWidget(bb)
        self.table = table

    def rows(self) -> list[tuple[str, str, str]]:
        return list(self._rows)


__all__ = ["Command", "CommandPalette", "OTHER_KEYS", "ShortcutMap", "menu_commands", "rank"]
