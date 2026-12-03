"""cfrp_core.library: the list of parts to start from (the Library tab)."""
import pytest

from cfrp_core import from_legacy_dict, slice_part
from cfrp_core.library import (
    CATEGORIES,
    PROFILE_KEYS,
    catalogue,
    delete_part,
    part_params,
    save_part,
    specimen_part,
    specimen_part_note,
    specimen_thickness,
)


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


@pytest.mark.parametrize("item", [i for i in catalogue() if i.kind == "specimen"], ids=lambda i: i.id)
def test_every_specimen_loads_as_a_part_that_slices(item):
    from cfrp_core.machine import MachineProfile
    from cfrp_core.specimens import get_template, serpentine_pad

    params = specimen_part(item.id, {"track_gap": 1.2, "min_radius": 3.0, "layer_height": 0.32})
    assert not set(params) & PROFILE_KEYS                 # gap, radius, layer height stay with the profile
    t = get_template(item.id)
    length, width = t.size(specimen_thickness(t))
    pad = serpentine_pad(1.2, 3.0)
    assert params["width"] == pytest.approx(length + 2 * pad, abs=1e-3)
    assert params["height"] == pytest.approx((length if t.outline == "disc" else width) + 2 * pad, abs=1e-3)
    assert params["layup_seq"] == ", ".join(f"{a:g}" for a in t.default_layup)
    cfg = from_legacy_dict({**params, "track_gap": 1.2, "min_radius": 3.0, "layer_height": 0.32})
    assert cfg.infill_type == "Oriented Serpentine" and cfg.edge_rings == 0 and not cfg.strict_bend_radius
    m = MachineProfile()
    note = specimen_part_note(item.id, {"bed_x": m.bed_x_mm, "bed_y": m.bed_y_mm})
    if params["width"] > m.bed_x_mm or params["height"] > m.bed_y_mm:
        assert "will not slice" in note                    # the 250 mm tensile bars
        return
    assert "will not slice" not in note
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
