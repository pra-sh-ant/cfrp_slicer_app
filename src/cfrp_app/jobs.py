"""The slicing service (remake plan task 3.1). No Qt.

Jobs run in one worker process (started with spawn, the same on every OS),
kept warm between jobs so a slice does not wait for Python to start. A job
is a function named "module:function" called as `fn(payload, report)`;
`report(text)` sends a progress line. Everything comes back as data, in
`Message`s: progress, then "done" with the result or "error" with a
`JobError` (config / input / internal / crashed).

Cancel really stops the work: the worker is killed (a slice is pure Python
and numpy, a flag would only be seen between steps) and a fresh worker is
started for the next job. Starting a job while one runs cancels it.
One job at a time; `poll()` never blocks.
"""
from __future__ import annotations

import importlib
import multiprocessing as mp
import time
import traceback
from dataclasses import dataclass

_CTX = mp.get_context("spawn")


@dataclass(frozen=True)
class JobError:
    kind: str          # "config" (a setting), "input" (the part), "internal" (a bug), "crashed"
    message: str
    detail: str = ""   # the traceback of an internal error


@dataclass(frozen=True)
class Message:
    kind: str          # "progress", "done" or "error"
    job: int
    data: object


def _resolve(target: str):
    module, _, name = target.partition(":")
    return getattr(importlib.import_module(module), name)


def _serve(conn) -> None:
    """The worker: run jobs until told to stop (None) or the pipe closes."""
    from cfrp_core import ConfigError
    while True:
        try:
            msg = conn.recv()
        except (EOFError, OSError):
            return
        if msg is None:
            return
        job, target, payload = msg

        def report(text, job=job):
            conn.send(("progress", job, str(text)))
        try:
            out = ("done", job, _resolve(target)(payload, report))
        except ConfigError as exc:
            out = ("error", job, JobError("config", str(exc)))
        except ValueError as exc:
            out = ("error", job, JobError("input", str(exc)))
        except Exception as exc:
            out = ("error", job, JobError("internal", f"{type(exc).__name__}: {exc}", traceback.format_exc()))
        try:
            conn.send(out)
        except Exception as exc:                  # the result could not be sent (not picklable)
            conn.send(("error", job, JobError("internal", f"Result not sent: {exc}", traceback.format_exc())))


class JobService:
    def __init__(self):
        self._proc = None
        self._conn = None
        self._job = 0
        self._busy = False

    # --- the worker ---------------------------------------------------------------------
    def _ensure(self) -> None:
        if self._proc is not None and self._proc.is_alive():
            return
        self._drop()
        parent, child = _CTX.Pipe()
        proc = _CTX.Process(target=_serve, args=(child,), daemon=True, name="cfrp-slicer-worker")
        proc.start()
        child.close()
        self._proc, self._conn = proc, parent

    def _drop(self) -> None:
        """Kill the worker (if any) and wait for it to end."""
        proc, conn = self._proc, self._conn
        self._proc = self._conn = None
        if proc is not None and proc.is_alive():
            proc.kill()
            proc.join(1.0)
        if conn is not None:
            conn.close()

    def warm_up(self) -> None:
        """Start the worker now, so the first slice does not wait for it."""
        self._ensure()

    # --- jobs ---------------------------------------------------------------------------
    def busy(self) -> bool:
        return self._busy

    def start(self, target: str, payload) -> int:
        """Run `target` ("module:function") on `payload`; returns the job's number."""
        if self._busy:
            self.cancel()
        self._ensure()
        self._job += 1
        self._conn.send((self._job, target, payload))
        self._busy = True
        return self._job

    def cancel(self) -> None:
        """Stop the running job now (its worker is killed; the next job gets a new one)."""
        if not self._busy:
            return
        self._busy = False
        self._drop()

    def poll(self) -> list[Message]:
        """The running job's messages so far (never waits)."""
        out: list[Message] = []
        if not self._busy or self._conn is None:
            return out
        try:
            while self._busy and self._conn.poll(0):
                kind, job, data = self._conn.recv()
                if job != self._job:
                    continue                      # left over from a replaced job
                out.append(Message(kind, job, data))
                if kind in ("done", "error"):
                    self._busy = False
        except (EOFError, OSError):
            pass
        if self._busy and not self._proc.is_alive() and not self._pending():
            code = self._proc.exitcode
            self._busy = False
            self._drop()
            out.append(Message("error", self._job, JobError(
                "crashed", f"The slicer stopped unexpectedly (exit code {code}). Try again; if it keeps "
                           "happening, the part may be too large for the memory.")))
        return out

    def _pending(self) -> bool:
        """Data waiting on the pipe (False once the worker's end is gone)."""
        try:
            return self._conn.poll(0)
        except (EOFError, OSError):
            return False

    def wait(self, timeout: float, until: str | None = None) -> list[Message]:
        """Messages until the job ends (or a message of kind `until`).
        TimeoutError after `timeout` seconds."""
        out: list[Message] = []
        end = time.monotonic() + timeout
        while True:
            got = self.poll()
            out.extend(got)
            if any(m.kind in ("done", "error") or m.kind == until for m in got) or not self._busy:
                return out
            if time.monotonic() > end:
                raise TimeoutError(f"Job {self._job} still running after {timeout} s.")
            try:
                self._conn.poll(0.05)
            except (AttributeError, EOFError, OSError):
                time.sleep(0.05)

    def close(self) -> None:
        """Stop the worker (the service can start again later)."""
        self._busy = False
        if self._conn is not None and self._proc is not None and self._proc.is_alive():
            try:
                self._conn.send(None)
                self._proc.join(1.0)
            except (OSError, ValueError):
                pass
        self._drop()


__all__ = ["JobError", "JobService", "Message"]
