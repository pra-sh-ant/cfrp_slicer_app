"""The layer stack model (remake plan task 2.5): height-range text as
groups and back, and the group edits."""
import pytest

from cfrp_app import layer_stack as ls
from cfrp_core.legacy import from_legacy_dict

KNOWN = (
    "0-1: solid, edge 2; 1-20: serpentine, layup 45/-45",      # the help text's example
    "0-0.4: fermat, solid; 0.4-2: layup 45/-45",                # tests/test_ranges_phase45.py
    "0-1: edge 2; 1-10: layup 45/-45",
    "",
)


@pytest.mark.parametrize("text", KNOWN)
def test_known_text_comes_back_unchanged(text):
    assert ls.to_text(ls.parse(text)) == text


@pytest.mark.parametrize("text", [" 0-1 :  zigzag , EDGE 2 ;", "0-2: spiral, sparse, layup 0 / 90", "3-4:"])
def test_other_text_means_the_same_after_a_round_trip(text):
    out = ls.to_text(ls.parse(text))
    assert ls.parse(out) == ls.parse(text)
    base = {"shape": "Square/Rectangle", "layers": 20, "layer_height": 0.2}
    a = from_legacy_dict(dict(base, height_ranges=text)).height_ranges
    b = from_legacy_dict(dict(base, height_ranges=out)).height_ranges
    assert a == b                                     # the slicer gets the same ranges


def test_bad_text_is_refused_in_the_parsers_words():
    with pytest.raises(ValueError, match="shiny"):
        ls.parse("0-1: shiny")


def test_gaps_and_adding_a_group_into_one():
    groups = ls.parse("1-2: solid")
    assert ls.gaps_in(groups, 4.0) == [(0.0, 1.0), (2.0, 4.0)]
    out, i = ls.add(groups, 4.0, at_mm=3.0)
    assert (out[i].from_mm, out[i].to_mm) == (2.0, 4.0) and out[i].own()
    out, i = ls.add(groups, 4.0)
    assert (out[i].from_mm, out[i].to_mm) == (0.0, 1.0) and i == 0
    full, _ = ls.add(ls.parse("0-4: solid"), 4.0)                   # no gap: a band above the top
    assert full[-1].from_mm == 4.0 and full[-1].to_mm > 4.0


def test_split_merge_remove_and_change():
    g = ls.parse("0-2: serpentine, layup 45/-45")
    two = ls.split(g, 0)
    assert ls.to_text(two) == "0-1: serpentine, layup 45/-45; 1-2: serpentine, layup 45/-45"
    with pytest.raises(ValueError):
        ls.split(g, 0, at_mm=2.0)
    two = ls.change(two, 1, infill_type=None, edge_rings=2)
    assert ls.to_text(two) == "0-1: serpentine, layup 45/-45; 1-2: layup 45/-45, edge 2"
    one = ls.merge_up(two, 0)
    assert ls.to_text(one) == "0-2: serpentine, layup 45/-45"
    with pytest.raises(ValueError):
        ls.merge_up(one, 0)
    assert ls.remove(one, 0) == []
    with pytest.raises(ValueError):
        ls.change(one, 0, to_mm=0.0)
    with pytest.raises(IndexError):
        ls.remove(one, 3)


def test_describe_falls_back_to_the_parts_own():
    g = ls.parse("0-1: edge 2")[0]
    assert ls.describe(g, "Archimedean (Concentric Spiral)", (0.0, 90.0)) == "Archimedean · 0/90 · edge 2"
