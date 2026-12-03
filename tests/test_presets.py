"""Presets (remake plan task 2.3): built-in ones are read-only, user copies
remember their parent, and each kind holds only its own settings."""
import hashlib
import json
from importlib import resources

import pytest

from cfrp_app import presets as P
from cfrp_app import schema


def _bundled_bytes():
    root = resources.files("cfrp_app").joinpath("preset_data")
    return {f"{k}/{f.name}": hashlib.sha256(f.read_bytes()).hexdigest()
            for k in P.PRESET_KINDS for f in root.joinpath(k).iterdir()}


def test_the_kinds_split_the_settings_without_overlap():
    part, mat, mach = (set(P.KEYS[k]) for k in P.PRESET_KINDS)
    assert not (part & mat) and not (part & mach) and not (mat & mach)
    single = {s.key for s in schema.SETTINGS if s.kind not in ("file", "outline")}
    assert part | mat | mach == single


def test_default_presets_hold_the_starting_values():
    start = schema.default_params()
    for kind in P.PRESET_KINDS:
        d = P.default(kind)
        assert d.bundled and set(d.values) == set(P.KEYS[kind]), kind
        assert P.changes(d, start) == [], kind
    assert P.default("machine").name == "Default bed 180 x 220"
    assert P.get("machine", "CFRP printer 180 x 180").values["bed_y"] == 180.0


def test_changing_a_built_in_preset_never_writes_its_file(tmp_path):
    before = _bundled_bytes()
    base = P.default("material")
    changed = dict(base.values, track_gap=1.9)
    assert P.changes(base, changed) == ["track_gap"]
    with pytest.raises(ValueError, match="built-in"):
        P.save_copy("material", base.name, changed, root=tmp_path)
    with pytest.raises(ValueError, match="built-in"):
        P.save_copy("material", base.name.upper(), changed, root=tmp_path)      # case does not get round it
    with pytest.raises(ValueError, match="built-in"):
        P.delete("material", base.name, root=tmp_path)
    copy = P.save_copy("material", "My tow", changed, parent=base.name, root=tmp_path)
    assert copy.parent == base.name and not copy.bundled
    assert P.get("material", "My tow", root=tmp_path).values["track_gap"] == 1.9
    assert _bundled_bytes() == before


def test_a_preset_keeps_only_its_own_settings(tmp_path):
    P.save_copy("machine", "Big", {"bed_x": 300.0, "track_gap": 9.0, "shape": "Circle"}, root=tmp_path)
    data = json.loads((tmp_path / "machine" / "Big.json").read_text(encoding="utf-8"))
    assert data == {"bed_x": 300.0}
    with pytest.raises(ValueError, match="Nothing to save"):
        P.save_copy("machine", "Empty", {"track_gap": 1.0}, root=tmp_path)


def test_old_profile_files_show_as_user_presets(tmp_path):
    from cfrp_core.profiles import save_profile
    save_profile("material", "Old CF", {"track_gap": 1.4, "v_max": 12.0}, root=tmp_path)
    names = [p.name for p in P.presets("material", root=tmp_path)]
    assert names[0] == P.default("material").name and "Old CF" in names
    assert P.get("material", "Old CF", root=tmp_path).parent == ""


def test_user_files_cannot_shadow_or_break_built_ins(tmp_path):
    folder = tmp_path / "material"
    folder.mkdir(parents=True)
    (folder / f"{P.default('material').name}.json").write_text('{"track_gap": 5}', encoding="utf-8")
    (folder / "broken.json").write_text("{not json", encoding="utf-8")
    listed = P.presets("material", root=tmp_path)
    assert [p.name for p in listed] == [P.default("material").name]
    assert listed[0].bundled and listed[0].values["track_gap"] != 5


def test_unknown_kind_and_names_are_refused(tmp_path):
    with pytest.raises(ValueError):
        P.presets("ink")
    with pytest.raises(ValueError):
        P.get("part", "nope", root=tmp_path)
    with pytest.raises(ValueError):
        P.save_copy("part", "  ", {"width": 10.0}, root=tmp_path)


# --- remake plan task 4.3: a measured value goes to the user's material copy ---------------
def test_a_measurement_on_a_built_in_material_makes_a_calibrated_copy(tmp_path):
    built = P.default("material")
    copy = P.record_measurement("min_radius", 2.5, built, root=tmp_path)
    assert not copy.bundled and copy.parent == built.name and copy.name == f"{built.name} (calibrated)"
    assert copy.values["min_radius"] == 2.5
    assert P.changes(built, copy.values) == ["min_radius"]                # only the measured value differs
    assert P.get("material", copy.name, root=tmp_path).values["min_radius"] == 2.5
    assert P.default("material").values["min_radius"] == built.values["min_radius"]   # built-in untouched


def test_a_second_measurement_goes_to_the_same_copy(tmp_path):
    built = P.default("material")
    first = P.record_measurement("min_radius", 2.5, built, root=tmp_path)
    again = P.record_measurement("track_gap", 1.1, built, root=tmp_path)   # from the built-in again
    assert again.name == first.name
    assert again.values["min_radius"] == 2.5 and again.values["track_gap"] == 1.1
    mine = P.save_copy("material", "Lab tow", dict(built.values), parent=built.name, root=tmp_path)
    kept = P.record_measurement("p_advance", 0.0, mine, root=tmp_path)    # a user copy is updated in place
    assert kept.name == "Lab tow" and kept.values["p_advance"] == 0.0 and kept.parent == built.name


def test_a_measurement_must_be_a_material_setting(tmp_path):
    with pytest.raises(ValueError):
        P.record_measurement("bed_x", 200.0, P.default("material"), root=tmp_path)
