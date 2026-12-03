"""The theme at run time: which theme is on, and colours for drawn widgets.

`manager()` is the one ThemeManager. `apply()` puts the style sheet and a
matching palette on the QApplication; `changed` fires after a switch so
widgets that paint themselves (viewer, range slider, PCB canvas) repaint.
The choice is kept in QSettings under ``view/theme``: system, dark or light.
"""
from __future__ import annotations

from PySide6.QtCore import QObject, QSettings, Qt, Signal
from PySide6.QtGui import QColor, QGuiApplication, QPalette
from PySide6.QtWidgets import QApplication, QWidget

from .style import stylesheet
from .tokens import DARK, THEMES, Theme, rgba

CHOICES = ("system", "dark", "light")
SETTINGS_KEY = "view/theme"


def _system_theme() -> Theme:
    app = QGuiApplication.instance()
    try:
        scheme = app.styleHints().colorScheme() if app else None
    except AttributeError:          # Qt < 6.5
        scheme = None
    return THEMES["light"] if scheme == Qt.ColorScheme.Light else DARK


class ThemeManager(QObject):
    changed = Signal(object)        # the new Theme

    def __init__(self):
        super().__init__()
        self.choice = "dark"
        self.theme: Theme = DARK
        self._listening = False

    # --- choice ---------------------------------------------------------------
    def load(self, settings: QSettings | None = None) -> str:
        """The saved choice (default: dark, the look the app always had)."""
        s = settings if settings is not None else QSettings()
        choice = str(s.value(SETTINGS_KEY, "dark") or "dark")
        return choice if choice in CHOICES else "dark"

    def set_choice(self, choice: str, settings: QSettings | None = None, save: bool = True):
        if choice not in CHOICES:
            raise ValueError(f"theme must be one of {CHOICES}, not {choice!r}")
        self.choice = choice
        if save:
            (settings if settings is not None else QSettings()).setValue(SETTINGS_KEY, choice)
        self._listen_to_system()
        self.apply()

    def resolved(self) -> Theme:
        return _system_theme() if self.choice == "system" else THEMES[self.choice]

    # --- applying -------------------------------------------------------------
    def apply(self):
        self.theme = self.resolved()
        app = QApplication.instance()
        if app is not None:
            app.setPalette(palette(self.theme))
            sheet = stylesheet(self.theme)
            if app.styleSheet() != sheet:            # re-polishing every widget is slow
                app.setStyleSheet(sheet)
            for w in app.topLevelWidgets():
                w.update()
        self.changed.emit(self.theme)

    def _listen_to_system(self):
        if self._listening:
            return
        app = QGuiApplication.instance()
        try:
            hints = app.styleHints() if app else None
            sig = hints.colorSchemeChanged if hints else None
        except AttributeError:
            sig = None
        if sig is not None:
            sig.connect(lambda *_: self.choice == "system" and self.apply())
            self._listening = True


_MANAGER: ThemeManager | None = None


def manager() -> ThemeManager:
    global _MANAGER
    if _MANAGER is None:
        _MANAGER = ThemeManager()
    return _MANAGER


def current() -> Theme:
    return manager().theme


def color(role: str, theme: Theme | None = None) -> QColor:
    """A role of the current theme as a QColor (alpha kept)."""
    t = theme or current()
    return QColor(*rgba(getattr(t, role)))


def css(role: str) -> str:
    """A role of the current theme as CSS hex, for rich-text spans."""
    return getattr(current(), role)[:7]


def set_tone(widget: QWidget, tone: str | None):
    """Colour a label's text by status (ok / warn / error / info / muted);
    None takes it back to the normal text colour."""
    widget.setProperty("tone", tone or "")
    repolish(widget)


def set_problem(widget: QWidget, on: bool):
    widget.setProperty("problem", "true" if on else "")
    repolish(widget)


def repolish(widget: QWidget):
    st = widget.style()
    st.unpolish(widget)
    st.polish(widget)
    widget.update()


def palette(t: Theme) -> QPalette:
    p = QPalette()
    for role, name in ((QPalette.Window, "bg"), (QPalette.WindowText, "text"), (QPalette.Base, "surface_input"),
                       (QPalette.AlternateBase, "surface_alt"), (QPalette.Text, "text"),
                       (QPalette.Button, "surface"), (QPalette.ButtonText, "text"),
                       (QPalette.ToolTipBase, "surface_raised"), (QPalette.ToolTipText, "text"),
                       (QPalette.Highlight, "selection"), (QPalette.HighlightedText, "text_strong"),
                       (QPalette.PlaceholderText, "text_muted"), (QPalette.Link, "info"),
                       (QPalette.BrightText, "text_strong")):
        p.setColor(role, color(name, t))
    for role, name in ((QPalette.WindowText, "text_disabled"), (QPalette.Text, "text_disabled"),
                       (QPalette.ButtonText, "text_disabled")):
        p.setColor(QPalette.Disabled, role, color(name, t))
    return p
