"""Undo and redo as commands on the project (remake plan task 1.4). No Qt.

A command changes the project and can take the change back. `History`
runs commands, keeps the undo and redo lists, merges a run of edits to the
same setting into one step (typing 1, 1.2, 1.25 is one undo), and knows the
save point, so the project can tell whether it has unsaved changes.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Protocol

_MISSING = object()


class Command(Protocol):
    label: str

    def do(self, project) -> None: ...
    def undo(self, project) -> None: ...


@dataclass
class SetValues:
    """Set settings (`target` "params") or one attribute of the project
    (`target` = its name, `new` = {name: value}). `merge_key`: edits with
    the same key that follow each other become one step."""
    label: str
    target: str
    new: dict[str, Any]
    old: dict[str, Any] = field(default_factory=dict)
    merge_key: str = ""

    def do(self, project) -> None:
        if self.target == "params":
            for k, v in self.new.items():
                self.old.setdefault(k, project.params.get(k, _MISSING))
                project.params[k] = v
        else:
            self.old.setdefault(self.target, getattr(project, self.target))
            setattr(project, self.target, self.new[self.target])

    def undo(self, project) -> None:
        if self.target == "params":
            for k, v in self.old.items():
                if v is _MISSING:
                    project.params.pop(k, None)
                else:
                    project.params[k] = v
        else:
            setattr(project, self.target, self.old[self.target])

    def merge(self, other) -> bool:
        """Take `other` (the next edit, already done) into this step."""
        if (not self.merge_key or not isinstance(other, SetValues) or other.merge_key != self.merge_key
                or other.target != self.target):
            return False
        for k, v in other.old.items():
            self.old.setdefault(k, v)
        self.new.update(other.new)
        return True


@dataclass
class Group:
    """Several commands as one step (one undo)."""
    label: str
    commands: list

    def do(self, project) -> None:
        for c in self.commands:
            c.do(project)

    def undo(self, project) -> None:
        for c in reversed(self.commands):
            c.undo(project)


class History:
    def __init__(self, limit: int = 500):
        self.limit = limit
        self._done: list = []
        self._undone: list = []
        self._clean: int | None = 0            # len(_done) at the save point; None = no longer reachable
        self.replaying = False                 # True while undo / redo run a step (linked views stay still)

    def push(self, cmd, project) -> None:
        """Do `cmd` and record it; the redo list is dropped."""
        cmd.do(project)
        self.record(cmd)

    def record(self, cmd) -> None:
        """Keep `cmd`, a step already made (by a widget), for undo: like
        push without doing it (remake plan task 5.2)."""
        if self._clean is not None and self._clean > len(self._done):
            self._clean = None                 # the saved state was in the redo list
        self._undone.clear()
        top = self._done[-1] if self._done else None
        if top is not None and self._clean != len(self._done) and hasattr(top, "merge") and top.merge(cmd):
            return
        self._done.append(cmd)
        if len(self._done) > self.limit:
            self._done.pop(0)
            self._clean = None if not self._clean else self._clean - 1

    def undo(self, project) -> str | None:
        """Take back the last step; its label, or None when there is none."""
        if not self._done:
            return None
        cmd = self._done.pop()
        self.replaying = True
        try:
            cmd.undo(project)
        finally:
            self.replaying = False
        self._undone.append(cmd)
        return cmd.label

    def redo(self, project) -> str | None:
        if not self._undone:
            return None
        cmd = self._undone.pop()
        self.replaying = True
        try:
            cmd.do(project)
        finally:
            self.replaying = False
        self._done.append(cmd)
        return cmd.label

    def join(self, step, cmd) -> None:
        """Make `cmd`, a change already made because of `step` (the other
        view following an edit), part of that step: one undo takes back
        both (remake plan task 5.3a). Recorded on its own if `step` is gone."""
        for i in range(len(self._done) - 1, -1, -1):
            here = self._done[i]
            if here is step:
                self._done[i] = Group(step.label, [step, cmd])
                return
            if isinstance(here, Group) and here.commands and here.commands[0] is step:
                here.commands.append(cmd)
                return
        self.record(cmd)

    @property
    def top(self):
        """The last step (None when there is none)."""
        return self._done[-1] if self._done else None

    @property
    def can_undo(self) -> bool:
        return bool(self._done)

    @property
    def can_redo(self) -> bool:
        return bool(self._undone)

    @property
    def undo_label(self) -> str:
        return self._done[-1].label if self._done else ""

    @property
    def redo_label(self) -> str:
        return self._undone[-1].label if self._undone else ""

    def mark_clean(self) -> None:
        """The project was saved (or opened) in this state."""
        self._clean = len(self._done)

    @property
    def is_clean(self) -> bool:
        return self._clean == len(self._done)

    def clear(self) -> None:
        self._done.clear()
        self._undone.clear()
        self._clean = 0
