"""Remake plan task 5.3a: one outline. The board's outline and holes are the
part's (Custom Outline); a flat part's shape is the board's edge."""
import math

import pytest

from cfrp_app.outline_link import FLAT_SHAPES, board_for_part, part_for_board, same_outline
from cfrp_core.diw import BoardDesign, Hole, example_board


def _plate(w=135.0, h=25.0, **kw):
    return {"shape": "Square/Rectangle", "width": w, "height": h, **kw}


def test_a_plate_is_the_board_edge_and_the_circuit_stays():
    board = example_board()
    new = board_for_part(_plate(80, 50), board)
    xs, ys = [p[0] for p in new.outline], [p[1] for p in new.outline]
    assert (min(xs), max(xs), min(ys), max(ys)) == (0, 80, 0, 50)
    assert new.holes == () and new.pads == board.pads and new.traces == board.traces   # a plate has no holes
    assert board_for_part(_plate(80, 50), new) is new                  # nothing to change: the same design


def test_a_board_is_a_custom_outline_part_and_back_unchanged():
    board = example_board().model_copy(update={"holes": (Hole(x=5, y=5, fibre="bolt"), Hole(x=55, y=35, rings=3))})
    part = part_for_board(board)
    assert part["shape"] == "Custom Outline" and len(part["custom_holes"]) == 2
    assert part["bolt_holes"] == "1" and part["drill_holes"] == "" and part["hole_ring_counts"] == [0, 3]
    assert board_for_part(part, board) is board                        # the round trip changes nothing
    assert same_outline(board, board.model_copy(update={"pads": ()}))   # pads are not the outline


def test_a_hole_moved_in_the_part_moves_the_board_hole():
    board = example_board()
    part = part_for_board(board)
    part["custom_holes"][0] = [(x + 10, y + 2) for x, y in part["custom_holes"][0]]
    new = board_for_part(part, board)
    h = new.holes[0]
    assert (h.x, h.y) == pytest.approx((15, 7), abs=0.01) and h.d_mm == pytest.approx(board.holes[0].d_mm, rel=0.02)
    assert new.holes[1:] == board.holes[1:]


def test_shapes_the_board_cannot_be_leave_it_alone():
    assert "Dome (Z)" not in FLAT_SHAPES
    assert board_for_part({"shape": "Dome (Z)", "base_radius": 20}, example_board()) is None
    assert board_for_part({"shape": "Custom Outline", "custom_outline": []}, example_board()) is None


def test_a_disc_is_a_round_board():
    new = board_for_part({"shape": "Circle", "width": 40, "height": 40}, BoardDesign())
    r = [math.dist(p, (20, 20)) for p in new.outline]
    assert len(new.outline) > 16 and min(r) == pytest.approx(20, abs=0.1) and max(r) == pytest.approx(20, abs=0.1)
