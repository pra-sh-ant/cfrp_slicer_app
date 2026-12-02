"""cfrp_core.library: the list of parts to start from (the Library tab)."""
import pytest

from cfrp_core import from_legacy_dict, slice_part
from cfrp_core.library import CATEGORIES, PROFILE_KEYS, catalogue, delete_part, part_params, save_part


def test_catalogue_has_every_kind_in_order(tmp_path):
    items = catalogue(parts_root=tmp_path)
    kinds = [i.kind for i in items]
    assert kinds == sorted(kinds, key=list(CATEGORIES).index)
    assert {"specimen", "calibration", "sample"} <= set(kinds)
    assert len({i.id for i in items}) == len(items)


@pytest.mark.parametrize("item", [i for i in catalogue() if i.kind == "sample"], ids=lambda i: i.id)
def test_every_sample_part_is_a_valid_part(item):
    assert not set(item.params) & PROFILE_KEYS             # loading a sample keeps machine and material
    cfg = from_legacy_dict(item.params)
    assert cfg.geometry.shape == item.params["shape"]
    if cfg.geometry.shape in ("Square/Rectangle", "Circle", "Hexagon"):
        assert slice_part(cfg).validation["status"] != "Fail"


def test_saved_parts_keep_part_settings_only(tmp_path):
    path = save_part("bracket / v2", {"shape": "Circle", "width": 40.0, "v_max": 99.0, "bed_x": 300.0},
                     tmp_path)
    assert path.name == "bracket _ v2.cfrpproj"
    mine = [i for i in catalogue(parts_root=tmp_path) if i.kind == "mine"]
    assert [m.title for m in mine] == ["bracket _ v2"] and mine[0].params == {"shape": "Circle", "width": 40.0}
    delete_part(mine[0])
    assert not [i for i in catalogue(parts_root=tmp_path) if i.kind == "mine"]
    with pytest.raises(ValueError):
        save_part("  ", {}, tmp_path)
    assert part_params({"track_gap": 1.2, "layers": 3}) == {"layers": 3}


def test_search_matches_all_words():
    items = catalogue()
    hits = [i.id for i in items if i.matches("flexure astm")]
    assert hits == ["D7264-FLEX-32"]
    assert any(i.matches("calibration bend") for i in items)
