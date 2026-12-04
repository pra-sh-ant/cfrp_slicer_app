"""Keyboard use (remake plan task 6.1).

A row of exclusive choices (a segmented control, the workspace bar, a tool
palette) is one Tab stop, on the checked choice; the arrow keys move between
the choices and choose (Qt moves the check along with the focus in an
exclusive group). Without this, Qt's Tab enters such a row at its first
button, whichever is checked.
"""
from __future__ import annotations

from PySide6.QtCore import Qt


def one_tab_stop(buttons) -> None:
    """Make the checkable `buttons` (one exclusive row) a single Tab stop on the
    checked one, the first if none is; it follows the check."""
    buttons = list(buttons)

    def follow(*_):
        on = next((b for b in buttons if b.isChecked()), buttons[0] if buttons else None)
        for b in buttons:
            b.setFocusPolicy(Qt.StrongFocus if b is on else Qt.ClickFocus)

    for b in buttons:
        b.toggled.connect(follow)
    follow()


__all__ = ["one_tab_stop"]
