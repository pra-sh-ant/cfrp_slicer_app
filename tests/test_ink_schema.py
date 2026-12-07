"""Board's ink settings as data (remake plan task 8.6, UX audit 2.8): every
DiwConfig setting has a row with a section and a level, Simple lists about
seven, the machine's commands are in their own section, and the greying
rules are the core's (tested here without Qt)."""
from cfrp_app import ink_schema as ink
from cfrp_core.diw import DiwConfig, InkHead
from cfrp_core.diw.states import PER_HEAD, ink_states


def test_every_diw_setting_has_one_row():
    fields = set(DiwConfig.model_fields) - {"stack", "heads"}       # the Layers tab and the Ink heads edit those
    assert {s.field for s in ink.SETTINGS if s.field} == fields
    assert [s.key for s in ink.SETTINGS if s.field == "tool_offset"] == ["tool_offset_x", "tool_offset_y",
                                                                          "tool_offset_z"]
    assert ink.values(DiwConfig()) == {s.key: s.default for s in ink.SETTINGS}


def test_simple_lists_about_seven_and_the_machine_commands_move_out():
    simple = [s.key for s in ink.SETTINGS if ink.listed(s, "simple", "structural") and s.section != ink.WINDOWED]
    assert simple == ["diel_preset", "conductor_layers", "dielectric", "encapsulate", "line_width", "clearance"]
    machine = {s.key for s in ink.SETTINGS if s.section == ink.WINDOWED}
    assert machine == {"dispense_on", "dispense_off", "tool_select", "tool_offset_x", "tool_offset_y",
                       "tool_offset_z", "pause_before", "uv_on", "uv_off"}
    every = [s for s in ink.SETTINGS if ink.listed(s, "expert", "embedded")]
    assert "embed_after" in {s.key for s in every} and "surface_z" not in {s.key for s in every}
    assert [s.section for s in ink.SETTINGS] == sorted((s.section for s in ink.SETTINGS), key=ink.SECTIONS.index)


def test_search_finds_a_setting_at_any_level_by_its_old_label():
    found = [s.key for s in ink.SETTINGS if ink.listed(s, "simple", "structural", "encapsulate")]
    assert found == ["encapsulate"]
    assert ink.listed(ink.BY_KEY["resistivity"], "simple", "structural", "Ω·mm")
    assert not ink.listed(ink.BY_KEY["surface_z"], "expert", "structural", "surface")   # not for this mode


def test_the_rules_say_why_a_setting_does_not_apply():
    s = ink_states(DiwConfig(), "structural")
    assert s["e_per_mm3"].reason == "Only for volumetric dispensing." and "dispense_on" in s and s["dispense_on"].enabled
    assert not s["surface_z"].enabled and not s["bridge_layers"].enabled and not s["uv_cure_s"].enabled
    v = ink_states(DiwConfig(dispense="volumetric", dielectric=False, uv_cure_between_layers=True), "electronics",
                   crossovers=True)
    assert v["e_per_mm3"].enabled and not v["dispense_on"].enabled and not v["on_delay"].enabled
    assert not v["dielectric_margin"].enabled and v["dielectric_margin"].reason == "Insulation is off."
    assert v["surface_z"].enabled and v["carbon"].enabled and v["bridge_layers"].enabled and v["uv_on"].enabled
    heads = (InkHead(name="A", inks=("conductor",)), InkHead(name="B", inks=("dielectric", "encapsulation")))
    h = ink_states(DiwConfig(heads=heads), "structural")
    assert all(not h[k].enabled and "2 ink heads" in h[k].reason for k in PER_HEAD)
