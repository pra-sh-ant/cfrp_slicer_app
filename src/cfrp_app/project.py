"""The project document (remake plan task 1.4). No Qt.

One Project holds everything a build needs: the fibre settings, the board
(circuit) design, the ink settings, the print mode and the last specimen
job. Every edit goes through `history.History`, so it can be undone, and
the project knows whether it has unsaved changes.

One part outline, one source (plan section 4a): with a board, its outline
and holes are the part's outline; `set_outline` changes the board and the
fibre settings together.

A build is a stack of stages, bottom first, each printed by one process
(fibre or ink); `stack()` derives it from the print mode, the layers and
the ink layer stack. The four core modes are just which stages are there:
fibre only, ink only (electronics), structural (laminate, then ink) and
embedded (lower laminate, ink, upper laminate). Each process keeps its own
rules; the project only orders the stages.

Files are the `.cfrpproj` format of `cfrp_core.project` (unchanged).
"""
from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from cfrp_core.board import PRINT_MODES
from cfrp_core.diw.config import DiwConfig
from cfrp_core.diw.design import BoardDesign, hole_outlines
from cfrp_core.diw.slicer import layer_stack
from cfrp_core.machine import MachineProfile
from cfrp_core.project import SUFFIX, load_project, save_project

from . import schema
from .history import Group, History, SetValues

PROCESSES = ("fibre", "ink")

# Settings a project may hold beyond the schema's rows (outline data, old keys).
# Keys not in the settings schema: edited by their own panels. load_case and
# lamina are nested dicts (plan E1, docs/PLAN_STL_ENGINE.md).
EXTRA_KEYS = frozenset({"custom_holes", "hole_ring_counts", "first_layer_solid", "load_case", "lamina"})

# Ink stage names (the Layer Stack, Preview); crossover bridges are printed insulation.
INK_NAMES = {"dielectric": "Insulation", "conductor": "Wires", "encapsulation": "Cover", "crossover": "Bridges"}


@dataclass(frozen=True)
class Stage:
    """One stage of the build: `layers` layers printed by `process`."""
    name: str
    process: str          # "fibre" or "ink"
    layers: int
    kind: str = ""        # ink: dielectric / conductor / encapsulation; fibre: laminate


def build_stages(mode: str, layers, board: BoardDesign | None, diw: DiwConfig | None) -> tuple[Stage, ...]:
    """The stages of a build, bottom first: what `mode` prints with `layers`
    fibre layers and `board`'s ink (remake plan section 4a; the Layer Stack
    editor lists them, task 5.3b). Without a board the build is fibre only,
    whatever the print mode says."""
    layers = max(1, int(layers or 1))
    diw = diw or DiwConfig()
    laminate = Stage("Laminate", "fibre", layers, "laminate")
    if board is None or mode == "fibre":
        return (laminate,)
    ink = _ink_stages(board, diw, mode)
    if mode == "electronics":
        return ink
    if mode == "structural":
        return (laminate, *ink)
    # embedded: as cfrp_core.board._embedded splits the layers
    k = int(diw.embed_after_layer) or layers // 2
    k = min(max(1, k), max(1, layers - 1))
    return (Stage("Lower laminate", "fibre", k, "laminate"), *ink,
            Stage("Upper laminate", "fibre", max(0, layers - k), "laminate"))


def _ink_stages(board: BoardDesign, diw: DiwConfig, mode: str) -> tuple[Stage, ...]:
    if mode == "embedded" and not diw.encapsulate:
        diw = diw.model_copy(update=dict(encapsulate=True))        # the core turns covering on for embedded builds
    out: list[Stage] = []
    for s in layer_stack(board, diw):
        name = INK_NAMES.get(s.kind, s.kind)
        if s.kind == "conductor" and getattr(s, "level", 1) == 2:
            name = "Wires (level 2)"
        if out and out[-1].name == name:
            out[-1] = Stage(name, "ink", out[-1].layers + 1, s.kind)
        else:
            out.append(Stage(name, "ink", 1, s.kind))
    return tuple(out)


class Project:
    def __init__(self, params: dict | None = None, board: BoardDesign | None = None, diw: DiwConfig | None = None,
                 print_mode: str = "fibre", specimen_job: dict | None = None, path: Path | None = None):
        self.params: dict = schema.default_params() if params is None else dict(params)
        self.board = board
        if board is not None and self.params.get("shape") == "Custom Outline":
            self.params.update(self._outline_params(board))     # the board's outline is the part's
        self.diw = diw
        self.print_mode = print_mode
        self.specimen_job = specimen_job
        self.path = Path(path) if path else None
        self.ignored: list[str] = []              # keys of the opened file this version did not use
        self.history = History()
        self._listeners: list[Callable[[Project], None]] = []

    # --- listening --------------------------------------------------------------
    def on_change(self, fn: Callable[[Project], None]) -> None:
        """Call `fn(project)` after every edit, undo and redo."""
        self._listeners.append(fn)

    def _changed(self):
        for fn in list(self._listeners):
            fn(self)

    # --- editing ----------------------------------------------------------------
    def _push(self, cmd):
        self.history.push(cmd, self)
        self._changed()

    def set(self, key: str, value, label: str = "") -> None:
        """One setting (by its flat key). Edits of the same key in a row
        are one undo step."""
        self._check_key(key)
        if self.params.get(key) == value and key in self.params:
            return
        name = schema.BY_KEY[key].label if key in schema.BY_KEY else key
        self._push(SetValues(label or f"Change {name}", "params", {key: value}, merge_key=f"params:{key}"))

    def set_many(self, values: dict, label: str = "Change settings") -> None:
        """Several settings as one step (e.g. loading a library part)."""
        for key in values:
            self._check_key(key)
        changed = {k: v for k, v in values.items() if k not in self.params or self.params[k] != v}
        if changed:
            self._push(SetValues(label, "params", changed))

    def set_board(self, board: BoardDesign | None, label: str = "Edit board") -> None:
        """A new board design (the editor's result of one user action)."""
        if board == self.board:
            return
        cmds = [SetValues(label, "board", {"board": board})]
        if board is not None and self.params.get("shape") == "Custom Outline":
            cmds.append(SetValues(label, "params", self._outline_params(board)))
        self._push(Group(label, cmds))

    def set_diw(self, diw: DiwConfig | None, label: str = "Change ink settings") -> None:
        if diw != self.diw:
            self._push(SetValues(label, "diw", {"diw": diw}, merge_key="diw"))

    def set_print_mode(self, mode: str) -> None:
        if mode not in PRINT_MODES:
            raise ValueError(f"Print mode must be one of {', '.join(PRINT_MODES)} (got {mode!r}).")
        if mode != self.print_mode:
            self._push(SetValues(f"Print {mode}", "print_mode", {"print_mode": mode}))

    def set_specimen_job(self, job: dict | None) -> None:
        if job != self.specimen_job:
            self._push(SetValues("Change specimen job", "specimen_job", {"specimen_job": job}))

    # --- the one outline --------------------------------------------------------
    def outline(self) -> tuple[tuple[float, float], ...] | None:
        """The part outline: the board's when there is a board, else the
        Custom Outline setting (None for other shapes)."""
        if self.board is not None:
            return tuple(map(tuple, self.board.outline))
        pts = self.params.get("custom_outline")
        return tuple(map(tuple, pts)) if pts else None

    def set_outline(self, points, label: str = "Change outline") -> None:
        """Set the outline everywhere it is used: the board (if any) and the
        fibre settings (shape Custom Outline), as one undo step."""
        pts = tuple((float(x), float(y)) for x, y in points)
        if len(pts) < 3:
            raise ValueError("An outline needs at least 3 points.")
        values = {"shape": "Custom Outline", "custom_outline": [list(p) for p in pts]}
        cmds = []
        if self.board is not None:
            board = self.board.model_copy(update=dict(outline=pts))
            cmds.append(SetValues(label, "board", {"board": board}))
            values.update(self._outline_params(board))
        cmds.append(SetValues(label, "params", values))
        self._push(Group(label, cmds))

    @staticmethod
    def _outline_params(board: BoardDesign) -> dict:
        return {"custom_outline": [list(p) for p in board.outline],
                "custom_holes": [[list(p) for p in h] for h in hole_outlines(board)]}

    # --- undo -------------------------------------------------------------------
    def undo(self) -> str | None:
        label = self.history.undo(self)
        if label is not None:
            self._changed()
        return label

    def redo(self) -> str | None:
        label = self.history.redo(self)
        if label is not None:
            self._changed()
        return label

    @property
    def dirty(self) -> bool:
        """Unsaved changes since the last save or open."""
        return not self.history.is_clean

    # --- the build stack --------------------------------------------------------
    def stack(self) -> tuple[Stage, ...]:
        """The stages of the build, bottom first (`build_stages`)."""
        return build_stages(self.print_mode, self.params.get("layers"), self.board, self.diw)

    # --- configs for the core ---------------------------------------------------
    def machine(self) -> MachineProfile:
        p = self.params
        d = MachineProfile()
        return MachineProfile(name="custom", bed_x_mm=p.get("bed_x", d.bed_x_mm), bed_y_mm=p.get("bed_y", d.bed_y_mm),
                              z_max_mm=p.get("z_max", d.z_max_mm), margin_mm=p.get("bed_margin", d.margin_mm))

    def process_config(self):
        """The fibre settings as a ProcessConfig (raises ConfigError)."""
        from cfrp_core.legacy import from_legacy_dict
        return from_legacy_dict(self.params)

    # --- files ------------------------------------------------------------------
    def save(self, path=None, app: str = "") -> Path:
        path = Path(path or self.path or "")
        if not str(path) or str(path) == ".":
            raise ValueError("No file name to save the project to.")
        if not str(path).lower().endswith(SUFFIX):
            path = path.with_name(path.name + SUFFIX)
        save_project(path, self.params, self.board, self.diw, self.print_mode, app=app,
                     specimen_job=self.specimen_job)
        self.path = path
        self.history.mark_clean()
        return path

    @classmethod
    def open(cls, path) -> Project:
        """Open a .cfrpproj (ValueError in plain words for other files)."""
        data = load_project(path)
        proj = cls(data["params"], data["board"], data["diw"], data["print_mode"], data.get("specimen_job"), path)
        proj.ignored = list(data["ignored"])
        return proj

    def _check_key(self, key: str):
        if key not in schema.BY_KEY and key not in EXTRA_KEYS:
            raise KeyError(f"Unknown setting {key!r}")


__all__ = ["EXTRA_KEYS", "PROCESSES", "Project", "Stage", "build_stages"]
