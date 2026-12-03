"""The window's side of the slicing service (remake plan task 3.1): starts
slices in the worker process (cfrp_app.jobs), polls it from the event loop
and turns its messages into signals. Cancel kills the work at once.

finished(result), failed(message) and progress(text) as the window used
them with the old thread worker; the messages read as they did then.
"""
from __future__ import annotations

from PySide6.QtCore import QObject, QTimer, Signal

from cfrp_app.jobs import JobService

_POLL_MS = 30


class SliceRunner(QObject):
    finished = Signal(object)
    failed = Signal(str)
    progress = Signal(str)

    def __init__(self, target: str = "gui.slice_task:run", parent=None):
        super().__init__(parent)
        self._target = target
        self._service = JobService()
        self._timer = QTimer(self)
        self._timer.setInterval(_POLL_MS)
        self._timer.timeout.connect(self._poll)

    def busy(self) -> bool:
        return self._service.busy()

    def start(self, params: dict, layup, machine, board=None, view=None) -> None:
        """Slice (a running slice is cancelled first)."""
        self.start_job({"params": params, "layup": layup, "machine": machine, "board": board, "view": view})

    def start_job(self, payload) -> None:
        self._service.start(self._target, payload)
        self._timer.start()

    def cancel(self) -> None:
        self._timer.stop()
        self._service.cancel()

    def close(self) -> None:
        self._timer.stop()
        self._service.close()

    def _poll(self) -> None:
        for m in self._service.poll():
            if m.kind == "progress":
                self.progress.emit(m.data)
            elif m.kind == "done":
                self.finished.emit(m.data)
            else:
                err = m.data
                self.failed.emit(f"Internal slicer error: {err.message}" if err.kind == "internal" else err.message)
        if not self._service.busy():
            self._timer.stop()
