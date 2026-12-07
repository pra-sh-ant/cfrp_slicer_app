"""cfrp_app.project and cfrp_app.history (remake plan task 1.4): edits,
undo, redo, the dirty flag, the one outline, the build stack, and file
round trips of every project, board and parameter file in the repo."""
import json
from pathlib import Path

import pytest

from cfrp_app.history import History, SetValues
from cfrp_app.project import Project, Stage
from cfrp_core.diw import DiwConfig, example_board
from cfrp_core.diw.design import load_design, save_design

ROOT = Path(__file__).resolve().parents[1]
GOLDEN = sorted((ROOT / "tests" / "golden" / "data").glob("*/config.json"))
PROJECTS = sorted((ROOT / "samples").glob("*.cfrpproj"))


# --- edits, undo, redo, dirty ----------------------------------------------------

def test_edit_undo_redo_and_the_dirty_flag():
    p = Project()
    assert not p.dirty and not p.history.can_undo
    p.set("track_gap", 1.5)
    assert p.params["track_gap"] == 1.5 and p.dirty
    assert p.history.undo_label == "Change Track gap"
    assert p.undo() == "Change Track gap" and p.params["track_gap"] == 1.2 and not p.dirty
    assert p.redo() == "Change Track gap" and p.params["track_gap"] == 1.5 and p.dirty
    assert p.redo() is None


def test_typing_into_one_field_is_one_step_but_two_fields_are_two():
    p = Project()
    for v in (1.0, 1.3, 1.35):
        p.set("track_gap", v)
    p.set("layers", 4)
    p.undo()
    assert p.params["layers"] == 1 and p.params["track_gap"] == 1.35
    p.undo()
    assert p.params["track_gap"] == 1.2 and not p.history.can_undo


def test_saving_is_a_save_point(tmp_path):
    p = Project()
    p.set("v_max", 12.0)
    p.save(tmp_path / "a")
    assert not p.dirty and p.path.name == "a.cfrpproj"
    p.set("v_max", 13.0)                      # not merged into the saved step
    assert p.dirty
    p.undo()
    assert not p.dirty and p.params["v_max"] == 12.0
    p.undo()
    assert p.dirty and p.params["v_max"] == 10.0
    p.redo()
    assert not p.dirty
    p.undo()
    p.set("layers", 3)                         # the saved state is gone from the redo list
    assert p.dirty
    p.undo()
    assert p.dirty


def test_set_many_is_one_step_and_unknown_keys_are_refused():
    p = Project()
    p.set_many({"shape": "Circle", "width": 50.0, "height": 50.0}, "Load part")
    assert p.history.undo_label == "Load part"
    p.undo()
    assert p.params["shape"] == "Square/Rectangle" and p.params["width"] == 135.0
    with pytest.raises(KeyError):
        p.set("no_such_setting", 1)
    p.set("track_gap", 1.2)                    # no change: nothing to undo
    assert not p.history.can_undo


def test_listeners_hear_edits_undo_and_redo():
    p = Project()
    heard = []
    p.on_change(lambda proj: heard.append(proj.params["layers"]))
    p.set("layers", 2)
    p.undo()
    p.redo()
    assert heard == [2, 1, 2]


def test_history_drops_the_oldest_steps_past_its_limit():
    class Box:
        params = {}
    h, box = History(limit=3), Box()
    for i in range(5):
        h.push(SetValues(f"s{i}", "params", {f"k{i}": i}), box)
    assert [h.undo(box) for _ in range(4)] == ["s4", "s3", "s2", None]
    assert not h.is_clean                      # the opened state fell off the list


# --- one outline, board and ink ------------------------------------------------------

def test_outline_is_one_source_for_board_and_fibre():
    p = Project()
    board = example_board()
    p.set("shape", "Custom Outline")
    p.set_board(board)
    assert p.outline() == tuple(map(tuple, board.outline))
    assert p.params["custom_outline"] == [list(pt) for pt in board.outline]
    assert len(p.params["custom_holes"]) == len(board.holes)
    square = ((0, 0), (80, 0), (80, 50), (0, 50))
    p.set_outline(square)
    assert p.board.outline == tuple((float(x), float(y)) for x, y in square)
    assert p.params["custom_outline"] == [[float(x), float(y)] for x, y in square]
    p.undo()                                   # both go back together
    assert p.board.outline == board.outline
    assert p.params["custom_outline"] == [list(pt) for pt in board.outline]
    with pytest.raises(ValueError):
        p.set_outline([(0, 0), (1, 1)])


def test_without_a_board_the_outline_is_the_custom_outline_setting():
    p = Project()
    assert p.outline() is None
    p.set_outline([(0, 0), (30, 0), (0, 30)])
    assert p.params["shape"] == "Custom Outline" and p.outline() == ((0, 0), (30, 0), (0, 30))
    assert p.board is None


def test_ink_settings_and_print_mode_undo():
    p = Project(board=example_board())
    p.set_diw(DiwConfig(layer_wait_s=4.0))
    p.set_diw(DiwConfig(layer_wait_s=6.0))      # one step
    p.set_print_mode("embedded")
    with pytest.raises(ValueError):
        p.set_print_mode("both")
    p.undo()
    assert p.print_mode == "fibre"
    p.undo()
    assert p.diw is None


# --- the build stack ---------------------------------------------------------------

def test_a_fibre_only_project_has_one_stage():
    assert Project().stack() == (Stage("Laminate", "fibre", 1, "laminate"),)
    no_board = Project(print_mode="structural")          # a mode without a circuit is still fibre only
    assert [s.process for s in no_board.stack()] == ["fibre"]


def test_the_four_modes_are_which_stages_are_present():
    board = example_board()
    params = {**Project().params, "layers": 4}
    kinds = {}
    for mode in ("fibre", "electronics", "structural", "embedded"):
        stack = Project(params, board, DiwConfig(), mode).stack()
        kinds[mode] = [(s.process, s.name, s.layers) for s in stack]
    assert kinds["fibre"] == [("fibre", "Laminate", 4)]
    assert kinds["electronics"] == [("ink", "Insulation", 2), ("ink", "Wires", 1)]
    assert kinds["structural"] == [("fibre", "Laminate", 4), ("ink", "Insulation", 2), ("ink", "Wires", 1)]
    assert kinds["embedded"] == [("fibre", "Lower laminate", 2), ("ink", "Insulation", 2), ("ink", "Wires", 1),
                                 ("ink", "Cover", 1), ("fibre", "Upper laminate", 2)]


def test_embedded_split_follows_the_ink_setting():
    params = {**Project().params, "layers": 6}
    stack = Project(params, example_board(), DiwConfig(embed_after_layer=4, encapsulate=True), "embedded").stack()
    assert stack[0].layers == 4 and stack[-1].layers == 2


# --- files -----------------------------------------------------------------------------

def _same_project(a: Project, b: Project):
    assert a.params == b.params
    assert a.board == b.board and a.diw == b.diw
    assert a.print_mode == b.print_mode and a.specimen_job == b.specimen_job


@pytest.mark.parametrize("path", PROJECTS, ids=lambda p: p.name)
def test_every_sample_project_round_trips(path, tmp_path):
    first = Project.open(path)
    assert not first.dirty and first.ignored == []
    again = Project.open(first.save(tmp_path / path.name))
    _same_project(first, again)
    assert again.stack()                      # it has a build


def test_a_board_file_round_trips_through_a_project(tmp_path):
    save_design(example_board(), tmp_path / "b.spcb.json")
    board = load_design(tmp_path / "b.spcb.json")
    p = Project(board=board, diw=DiwConfig(encapsulate=True), print_mode="structural")
    _same_project(p, Project.open(p.save(tmp_path / "with_board")))


@pytest.mark.parametrize("path", GOLDEN, ids=lambda p: p.parent.name)
def test_every_golden_parameter_file_round_trips(path, tmp_path):
    params = json.loads(path.read_text(encoding="utf-8"))["config"]
    p = Project(params)
    back = Project.open(p.save(tmp_path / "g"))
    assert back.params == params
    assert back.process_config() == p.process_config()


def test_open_refuses_other_files_in_plain_words(tmp_path):
    other = tmp_path / "x.json"
    other.write_text("{}")
    with pytest.raises(ValueError, match="not a CFRP slicer project"):
        Project.open(other)
    with pytest.raises(ValueError, match="No file name"):
        Project().save()


def test_machine_comes_from_the_bed_settings():
    p = Project()
    p.set("bed_x", 300.0)
    assert p.machine().bed_x_mm == 300.0 and p.machine().margin_mm == 1.0


def test_the_embedded_stack_matches_what_the_core_prints():
    """The stages the project shows are the layers the core slices."""
    from cfrp_core.board import slice_structural_board
    p = Project({**Project().params, "layers": 4, "layup_seq": "0, 90", "infill_type": "Corner-Step Spiral",
                 "fill_solid": True, "shape": "Custom Outline"}, example_board(), DiwConfig(), "embedded")
    stack = p.stack()
    r = slice_structural_board(p.board, p.process_config(), p.diw, p.machine(), mode="embedded")
    lower = {q["layer"] for q in r.fibre.trajectory}
    upper = {q["layer"] for q in r.fibre_upper.trajectory}
    assert stack[0].layers == len(lower) and stack[-1].layers == len(upper)
    assert sum(s.layers for s in stack if s.process == "ink") == len(r.diw.layers)


# --- remake plan task 5.2: a step the UI already made is recorded, not redone ---------------
def test_record_keeps_a_step_that_is_already_done():
    done = []

    class Step:
        label = "Edit board"

        def do(self, _project):
            done.append("do")

        def undo(self, _project):
            done.append("undo")

    h = History()
    h.record(Step())
    assert done == [] and h.can_undo and h.undo_label == "Edit board" and not h.is_clean
    assert h.undo(None) == "Edit board" and h.redo(None) == "Edit board" and done == ["undo", "do"]
    h.record(Step())
    assert not h.can_redo                                               # a new step drops the redo list


# --- remake plan task 5.3a: a change that follows a step is part of it ---------------------
def test_join_makes_a_following_change_part_of_its_step():
    seen = []

    class Step:
        def __init__(self, name):
            self.label = name

        def do(self, _p):
            seen.append(("do", self.label))

        def undo(self, _p):
            seen.append(("undo", self.label, h.replaying))

    h = History()
    board, other = Step("Edit board"), Step("Change settings")
    h.record(board)
    h.record(other)
    h.join(board, Step("part"))
    h.join(board, Step("part follows"))                       # joined to its own step, not the top; twice is fine
    assert h.undo(None) == "Change settings" and h.undo(None) == "Edit board"
    assert seen == [("undo", "Change settings", True), ("undo", "part follows", True), ("undo", "part", True),
                    ("undo", "Edit board", True)]
    assert not h.replaying
    h.join(Step("gone"), Step("orphan"))                      # a step no longer kept: recorded on its own
    assert h.undo_label == "orphan"


# --- remake plan task 5.3b: the stage stack without a Project (the GUI's Layer Stack) -------
@pytest.mark.parametrize("mode", ["fibre", "structural", "electronics", "embedded"])
def test_build_stages_is_the_projects_stack(mode):
    from cfrp_app.project import build_stages
    p = Project({"layers": 6}, board=example_board(), diw=DiwConfig(), print_mode=mode)
    assert build_stages(mode, 6, example_board(), DiwConfig()) == p.stack()
    assert build_stages(mode, 6, None, DiwConfig()) == (Stage("Laminate", "fibre", 6, "laminate"),)   # no board
