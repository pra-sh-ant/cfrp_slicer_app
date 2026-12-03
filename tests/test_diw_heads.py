"""Two ink heads (remake plan task 5.3d): insulation from one dispenser,
silver from another, each with its own tool, offset, valve codes and cure;
the G-code changes heads between the ink stages. No heads set = one head
from the flat settings, as before."""
import re

import pytest

from cfrp_core import ConfigError
from cfrp_core.diw import DiwConfig, InkHead, build_diw_config, example_board, slice_diw
from cfrp_core.project import load_project, save_project

INSULATION = InkHead(name="Insulation", inks=("dielectric", "encapsulation"), tool_select="T1",
                     dispense_on="M42 P4 S255", dispense_off="M42 P4 S0")
SILVER = InkHead(name="Silver", inks=("conductor",), tool_select="T2", tool_offset=(20.0, -5.0, 0.5),
                 dispense_on="M42 P5 S255", dispense_off="M42 P5 S0", uv_cure_on="M1995 P48 S255",
                 uv_cure_off="M1995 P48 S0")


def _two_heads(**kw):
    return DiwConfig(heads=(INSULATION, SILVER), encapsulate=True, **kw)


def test_no_heads_is_one_head_from_the_flat_settings():
    cfg = DiwConfig(encapsulate=True, tool_select="T3", tool_offset=(1.0, 2.0, 0.0))
    assert cfg.heads == ()
    head = cfg.head_for("conductor")
    assert head == cfg.head_for("dielectric") == cfg.head_for("crossover")
    assert (head.tool_select, head.tool_offset, head.dispense_on) == ("T3", (1.0, 2.0, 0.0), cfg.dispense_on)
    # the same head set as a list writes the same G-code, byte for byte
    same = cfg.model_copy(update=dict(heads=(head,)))
    d = example_board()
    assert slice_diw(d, same, z_base=1.0).gcode == slice_diw(d, cfg, z_base=1.0).gcode


def test_each_ink_goes_to_its_head():
    cfg = _two_heads()
    assert cfg.head_for("dielectric") is INSULATION and cfg.head_for("encapsulation") is INSULATION
    assert cfg.head_for("crossover") is INSULATION                  # bridges are insulation
    assert cfg.head_for("conductor") is SILVER


def test_heads_must_print_every_ink():
    with pytest.raises(ConfigError, match="conductor"):
        build_diw_config({"heads": [INSULATION.model_dump()]})
    with pytest.raises(ConfigError, match="dielectric"):
        build_diw_config({"heads": [INSULATION.model_dump(), SILVER.model_dump(),
                                    InkHead(name="Spare", inks=("dielectric",)).model_dump()]})


def _layers(gcode):
    """[(feature, lines of that layer)] in order."""
    out = []
    for line in gcode.splitlines():
        m = re.match(r"; LAYER \d+ (\w+)", line)
        if m:
            out.append((m.group(1), []))
        elif out:
            out[-1][1].append(line)
    return out


def test_gcode_changes_heads_between_insulation_and_silver():
    d = example_board()
    cfg = _two_heads()
    r = slice_diw(d, cfg, z_base=1.0)
    g = r.gcode
    # a pause and the tool change come before the silver, and again before the cover
    before_silver = g.split("; LAYER 3 conductor")[0].rsplit("; LAYER 2 dielectric", 1)[1]
    assert "M0 " in before_silver and "\nT2 " in before_silver
    after_silver = g.split("; LAYER 3 conductor")[1].split("; LAYER 4 encapsulation")[0]
    assert "\nT1 " in after_silver
    assert g.count("\nT2 ") == 1 and g.count("\nT1 ") == 2              # start, and back after the silver
    # each head's own valve codes
    for feature, lines in _layers(g):
        text = "\n".join(lines)
        if feature == "conductor":
            assert "M42 P5 S255" in text and "M42 P4 S255" not in text
        else:
            assert "M42 P4 S255" in text and "M42 P5 S255" not in text
    # the silver head's moves carry its offset
    first = next(p for p in r.trajectory if p["extruding"] and p["feature"] == "conductor")
    want = f"X{first['x'] + 20.0:.3f} Y{first['y'] - 5.0:.3f} Z{first['z'] + 0.5:.3f}"
    assert want in "\n".join(dict(_layers(g))["conductor"])


def test_each_head_cures_its_own_layers():
    g = slice_diw(example_board(), _two_heads(uv_cure_between_layers=True), z_base=1.0).gcode
    silver = g.split("; LAYER 3 conductor")[1].split("; LAYER 4 encapsulation")[0]
    # the silver layer is cured by the silver head, before the change back
    assert silver.index("M1995 P48 S255") < silver.index("\nT1 ")
    assert "M1995 P47 S255" in g.split("; LAYER 3 conductor")[0]      # insulation cured by its head


def test_heads_round_trip_through_a_project(tmp_path):
    path = tmp_path / "two.cfrpproj"
    save_project(path, {"shape": "Custom Outline"}, board=example_board(), diw=_two_heads())
    assert load_project(path)["diw"] == _two_heads()
