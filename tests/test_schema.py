"""cfrp_app.schema (remake plan task 1.3): every setting of today's panel is
in the schema with the same label, section, range, default, choices and
visibility, and each row names a config field that exists."""
import os

import pytest

from cfrp_app import schema
from cfrp_app.schema import BY_KEY, LEVELS, SETTINGS, at_level, search
from cfrp_core import ProcessConfig
from cfrp_core.machine import MachineProfile


def _resolve(path):
    obj = MachineProfile() if path.startswith("machine.") else ProcessConfig()
    for part in path.removeprefix("machine.").split("."):
        assert hasattr(obj, part), path
        obj = getattr(obj, part)
    return obj


def test_every_row_sets_a_config_field_that_exists():
    assert len(SETTINGS) == 92
    for s in SETTINGS:
        _resolve(s.path)


def test_numeric_defaults_match_the_config_defaults_where_the_panel_agrees():
    # the panel starts some rows away from the model default on purpose (a
    # 135 x 25 mm plate, 7 tracks); those are listed, the rest must match
    differs = {"width", "height", "start_x", "start_y", "tracks_per_layer", "layers", "strict_bend_radius",
               "fill_solid", "e_mult", "weight", "density", "needle_dia", "v_max", "v_min", "accel", "decel",
               "p_advance", "pump_stall_floor", "anchor_length", "min_radius", "track_gap", "layer_height",
               "z_offset", "uv", "purge_e", "purge_f", "travel_f", "infill_type", "layup_seq",
               "first_layer_infill", "stl_closing_radius", "stl_stitch", "solid_bottom_layers", "base_radius"}
    mismatched = []
    for s in SETTINGS:
        if s.kind in ("float", "int", "bool") and s.key not in differs:
            value, mine = _resolve(s.path), schema.to_param(s, s.default)
            same = value == mine if isinstance(mine, str) else value == pytest.approx(mine, rel=1e-6, abs=1e-9)
            if not same:
                mismatched.append(f"{s.key}: schema {mine!r}, config {value!r}")
    assert mismatched == []


def test_levels_follow_the_decision():
    simple = {s.key for s in at_level("simple")}
    # shape and size, pattern, layers, layup, edge rings, track gap, layer height, min bend radius, speed
    for key in ("shape", "width", "height", "infill_type", "layers", "layup_seq", "edge_rings", "track_gap",
                "layer_height", "min_radius", "v_max"):
        assert key in simple, key
    assert {"p_advance", "e_mult", "pa_table", "density"}.isdisjoint(simple)
    assert len(at_level("simple")) < len(at_level("advanced")) < len(at_level("expert")) == len(SETTINGS)
    with pytest.raises(ValueError):
        at_level("beginner")
    assert {s.level for s in SETTINGS} == set(LEVELS)


def test_a_plate_in_simple_mode_shows_a_short_list():
    params = schema.defaults()
    shown = [s for s in at_level("simple") if s.shown_for("Square/Rectangle") and s.shown_with(params)]
    assert 8 <= len(shown) <= 20, [s.key for s in shown]


def test_search_finds_settings_at_every_level():
    assert BY_KEY["p_advance"] in search("pressure")
    assert BY_KEY["edge_rings"] in search("EDGE")
    assert all(s in search(s.label[:6]) for s in SETTINGS if s.label)
    assert search("  ") == ()


def test_core_reads_every_row_through_the_legacy_bridge():
    """A params dict of schema defaults slices into a valid ProcessConfig."""
    from cfrp_core.legacy import from_legacy_dict
    params = {k: v for k, v in schema.default_params().items()
              if v is not None and not BY_KEY[k].path.startswith("machine.")}
    cfg = from_legacy_dict(params)
    assert cfg.track_gap_mm == pytest.approx(1.2)


# --- against today's panel ----------------------------------------------------------

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
QtWidgets = pytest.importorskip("PySide6.QtWidgets")


@pytest.fixture(scope="module")
def panel():
    QtWidgets.QApplication.instance() or QtWidgets.QApplication([])
    from gui.controls_panel import ControlsPanel
    return ControlsPanel(level="expert")


def test_merged_rows_round_trip_every_old_combination():
    """Task 8.5: four pairs become one row each (fill, bend radius, layer
    height growth, the two pauses). Both keys stay in files; an edit sets
    only what it says, so every old pair of values shows and comes back."""
    from itertools import product

    from cfrp_app.schema import MERGED, merged_shown, merged_split
    assert [m.name for m in MERGED] == ["fill", "bend", "growth", "pause_distance", "pause_time"]
    samples = {"tracks_per_layer": (1, 7), "fill_solid": (False, True), "zigzag_respect_radius": (False, True),
               "strict_bend_radius": (False, True), "layer_height_step": (-2.0, 0.0, 1.0),
               "adaptive_layers": (False, True), "clean_every_m": (0.1, 5.0), "clean_by_distance": (False, True),
               "clean_every_min": (0.5, 30.0), "clean_by_time": (False, True)}
    for m in MERGED:
        for combo in product(*(samples[k] for k in m.keys)):
            old = dict(zip(m.keys, combo, strict=True))
            assert {**old, **merged_split(m, merged_shown(m, old))} == old, (m.name, old)
    fill, bend = MERGED[0], MERGED[1]
    assert merged_shown(fill, {"tracks_per_layer": 7, "fill_solid": True}) == 0          # "solid"
    assert merged_split(fill, 5) == {"fill_solid": False, "tracks_per_layer": 5}
    assert merged_shown(bend, {"zigzag_respect_radius": True, "strict_bend_radius": False}) == "Zigzag turns only"
    assert merged_split(bend, "Allow tighter") == {"strict_bend_radius": False, "zigzag_respect_radius": False}
    assert merged_split(MERGED[3], 0) == {"clean_by_distance": False}                   # "off" keeps the distance


def test_shown_units_convert_exactly_both_ways():
    """Task 8.4 (U3): tow weight in tex, resin density in g/cm³, UV power in %,
    purge and approach in mm/s. Files keep the old units: a stored value
    shows and comes back unchanged, and a shown value does too."""
    from cfrp_app.schema import from_param, to_param
    units = {"weight": "tex", "density": "g/cm³", "uv": "%", "purge_f": "mm/s", "travel_f": "mm/s"}
    assert {k: BY_KEY[k].unit for k in units} == units
    stored = {"weight": [0.004489, 0.0008, 0.00001, 0.123456], "density": [0.00115, 0.0012, 0.00001],
              "uv": list(range(256)), "purge_f": [1.0, 60.0, 61.0, 100.0, 599.0, 600.0, 3000.0],
              "travel_f": [1.0, 600.0, 1000.0, 1234.0]}
    for key, values in stored.items():
        s = BY_KEY[key]
        for v in values:
            assert to_param(s, from_param(s, v)) == pytest.approx(v, abs=1e-12), (key, v)
            shown = from_param(s, v)
            assert from_param(s, to_param(s, shown)) == pytest.approx(shown), (key, v)
    assert isinstance(to_param(BY_KEY["uv"], 88.2), int) and to_param(BY_KEY["uv"], 88.2) == 225
    assert (from_param(BY_KEY["weight"], 0.004489), from_param(BY_KEY["density"], 0.00115),
            from_param(BY_KEY["purge_f"], 60.0)) == (4489.0, 1.15, 1.0)


def test_labels_are_sentence_case_without_explanations():
    """UX audit 2026-12-07 (task 8.3): "Fill pockets", not "Fill Pockets (layers
    take turns …)"; brackets hold only a unit or an axis. The old label stays
    a search word."""
    import re

    from cfrp_app.schema import OLD_LABELS, search
    for s in SETTINGS:
        for word in s.label.split()[1:]:
            bare = word.strip("()")
            assert word == word.lower() or bare.isupper(), (s.key, s.label)
        assert all(len(inside) <= 8 for inside in re.findall(r"\(([^)]*)\)", s.label)), s.label
        assert s.short == s.label
    assert BY_KEY["strict_bend_radius"].label == "Strict bend radius"
    for key, old in OLD_LABELS.items():
        assert BY_KEY[key] in search(old.split(" (")[0]), key


def test_schema_has_every_panel_row_in_order(panel):
    assert [s.key for s in SETTINGS] == list(panel._rows)


def _widget_facts(w):
    W = QtWidgets
    if isinstance(w, W.QDoubleSpinBox):
        return dict(kind="float", lo=w.minimum(), hi=w.maximum(), step=w.singleStep(), decimals=w.decimals(),
                    unit=w.suffix().strip(), default=w.value(), off_text=w.specialValueText())
    if isinstance(w, W.QSpinBox):
        return dict(kind="int", lo=w.minimum(), hi=w.maximum(), unit=w.suffix().strip(), default=w.value(),
                    off_text=w.specialValueText())
    if isinstance(w, W.QCheckBox):
        return dict(kind="bool", default=w.isChecked())
    if isinstance(w, W.QComboBox):
        return dict(kind="choice", default=w.currentText(), choices=tuple(w.itemText(i) for i in range(w.count())))
    if isinstance(w, W.QLineEdit):
        return dict(kind="text", default=w.text(), placeholder=w.placeholderText())
    return {}


def test_every_row_matches_its_panel_widget(panel):
    wrong = []
    for s in SETTINGS:
        lbl, w, sec = panel._rows[s.key]
        facts = _widget_facts(w)
        facts["short"] = lbl.text()                  # the label column (a switch: its name before brackets)
        facts["section"] = sec.title
        for name, value in facts.items():
            mine = getattr(s, name)
            same = mine == pytest.approx(value) if isinstance(value, float) else mine == value
            if not same:
                wrong.append(f"{s.key}.{name}: schema {mine!r}, panel {value!r}")
    assert wrong == []


def test_every_row_is_shown_for_the_same_shapes(panel):
    assert {s.key: s.shapes for s in SETTINGS} == {k: panel._shapes[k] for k in panel._rows}


def test_conversions_match_what_the_panel_sends(panel):
    sent = panel.get_params()
    for s in SETTINGS:
        if s.convert:
            assert schema.to_param(s, s.default) == sent[s.key], s.key
            assert schema.from_param(s, sent[s.key]) == s.default, s.key
    sl = BY_KEY["first_layer_min_coverage"]
    assert schema.from_param(sl, schema.to_param(sl, 85.0)) == pytest.approx(85.0)


def test_show_when_rules_match_the_panel(panel):
    switches = ("adaptive_layers", "strict_bend_radius", "clean_by_distance", "clean_by_time")
    for bits in range(1 << len(switches)):
        params = {k: bool(bits >> i & 1) for i, k in enumerate(switches)}
        for s in SETTINGS:
            rule = panel._show_when.get(s.key)
            assert s.shown_with(params) == (rule(params) if rule else True), (s.key, params)
