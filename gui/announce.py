"""Screen-reader announcements (remake plan task 3.5).

A slice finishes in the background, away from the focus, so a screen
reader would not say anything. `announce` sends Qt's announcement event
(Qt 6.8 and later): "Slice finished: Pass, 3 notes". Polite waits for the
reader to finish what it is saying; assertive (a failure) interrupts it.
On an older Qt it does nothing.
"""
from __future__ import annotations

from PySide6.QtGui import QAccessible

try:
    from PySide6.QtGui import QAccessibleAnnouncementEvent
except ImportError:                                   # Qt before 6.8
    QAccessibleAnnouncementEvent = None


def announce(widget, message: str, assertive: bool = False) -> bool:
    """Have screen readers say `message` for `widget`. False if not sent
    (an empty message, or a Qt without announcements)."""
    if QAccessibleAnnouncementEvent is None or not message:
        return False
    event = QAccessibleAnnouncementEvent(widget, message)
    event.setPoliteness(QAccessible.AnnouncementPoliteness.Assertive if assertive
                        else QAccessible.AnnouncementPoliteness.Polite)
    QAccessible.updateAccessibility(event)
    return True


__all__ = ["announce"]
