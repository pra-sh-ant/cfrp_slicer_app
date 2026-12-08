"""Load cases (plan E1, docs/PLAN_STL_ENGINE.md): config validation,
selectors on the grid, forces, plain-word errors, the project file."""
import math

import numpy as np
import pytest

from cfrp_app.project import Project
from cfrp_core import ConfigError, from_legacy_dict
from cfrp_core.config import Fixture, LaminaCard, Load, LoadCase, ProcessConfig, Selector
from cfrp_core.fea.benchmarks import BENCHMARKS, BY_NAME, extrude, grid_for
from cfrp_core.loads import LoadCaseError, boundary_conditions, holes, select_faces


@pytest.mark.parametrize("bench", BENCHMARKS, ids=lambda b: b.name)
def test_every_benchmark_resolves_and_its_forces_add_up(bench):
    g = grid_for(bench, cell=1.0)
    bc = boundary_conditions(g, bench.load_case)
    total = bc.forces.reshape(-1, g.dim).sum(axis=0)
    expected = np.sum([ld.force_n[:g.dim] for ld in bench.load_case.loads], axis=0)
    assert total == pytest.approx(expected, abs=1e-9)
    assert all(a > 0 for a in bc.areas.values())


def test_flat_faces_are_picked_with_their_true_area():
    g = grid_for(BY_NAME["Open-hole tension plate"], cell=0.5)
    bc = boundary_conditions(g, BY_NAME["Open-hole tension plate"].load_case)
    assert bc.areas["Fixture 1"] == pytest.approx(30 * 2.0, rel=0.01)
    assert bc.areas["Load 1"] == pytest.approx(30 * 2.0, rel=0.01)
    bracket = BY_NAME["L-bracket"]
    g3 = grid_for(bracket, cell=1.0)
    bc3 = boundary_conditions(g3, bracket.load_case)
    assert bc3.areas["Fixture 1"] == pytest.approx(60 * 25, rel=0.01)       # the base on the bed
    assert bc3.areas["Load 1"] == pytest.approx(8 * 25, rel=0.01)           # the top of the upright


def test_a_hole_selection_lies_on_the_hole_all_the_way_round():
    bench = BY_NAME["Open-hole tension plate"]
    g = grid_for(bench, cell=0.5)
    picked = select_faces(g, Selector(kind="hole", hole=1), "Load 1")
    c = g.faces.centre[picked]
    r = np.hypot(c[:, 0] - 60, c[:, 1] - 15)
    assert np.all(np.abs(r - 4.0) <= 0.75 * 0.5 + 1e-9)
    sectors = set((np.degrees(np.arctan2(c[:, 1] - 15, c[:, 0] - 60)) // 10).astype(int))
    assert len(sectors) == 36


def test_a_pin_bears_only_on_the_side_it_pushes():
    bench = BY_NAME["Pin-loaded lug"]
    g = grid_for(bench, cell=0.5)
    bc = boundary_conditions(g, bench.load_case)
    loaded = np.flatnonzero(np.abs(bc.forces.reshape(-1, 2)).sum(axis=1) > 0)
    assert np.all(g.nodes[loaded, 0] >= 60.0 - 0.5)                         # the +x side of the hole at x = 60


def test_holes_are_numbered_largest_first():
    bench = BY_NAME["Three-point bend beam with holes"]
    assert [round(h.area) for h in holes(bench.outline)] == [round(math.pi * 25)] * 3
    g = grid_for(bench, cell=1.0)
    with pytest.raises(LoadCaseError, match="the part has 3 holes, so there is no hole 4"):
        select_faces(g, Selector(kind="hole", hole=4), "Load 1")


def test_plain_word_errors():
    g = grid_for(BY_NAME["Open-hole tension plate"], cell=1.0)
    with pytest.raises(LoadCaseError, match="Fixture 2 selects nothing"):
        select_faces(g, Selector(kind="plane", normal=(1, 0, 0), offset_mm=500.0), "Fixture 2")
    with pytest.raises(LoadCaseError, match="no top or bottom face"):
        select_faces(g, Selector(kind="plane", normal=(0, 0, 1), offset_mm=2.0), "Load 1")
    case = LoadCase(fixtures=(Fixture(select=Selector(kind="plane", normal=(-1, 0, 0)), fix="z"),),
                    loads=(Load(select=Selector(kind="plane", normal=(1, 0, 0), offset_mm=120.0),
                                force_n=(1.0, 0, 0)),))
    with pytest.raises(LoadCaseError, match="hold it along X or Y, not Z"):
        boundary_conditions(g, case)


def test_config_rejects_bad_load_cases_in_plain_words():
    with pytest.raises(ConfigError, match="hold the part somewhere"):
        from_legacy_dict({"load_case": {"fixtures": [], "loads": [
            {"select": {"kind": "hole"}, "force_n": [1, 0, 0]}]}})
    with pytest.raises(ConfigError, match="force cannot be zero"):
        from_legacy_dict({"load_case": {"fixtures": [{"select": {"kind": "hole"}}], "loads": [
            {"select": {"kind": "hole"}, "force_n": [0, 0, 0]}]}})
    with pytest.raises(ConfigError, match="pin load needs a hole"):
        from_legacy_dict({"load_case": {"fixtures": [{"select": {"kind": "hole"}}], "loads": [
            {"select": {"kind": "plane"}, "force_n": [1, 0, 0], "kind": "pin"}]}})


def test_no_load_case_by_default_and_a_case_round_trips_through_the_config():
    assert ProcessConfig().load_case is None and ProcessConfig().lamina == LaminaCard()
    case = BY_NAME["Pin-loaded lug"].load_case
    cfg = from_legacy_dict({"load_case": case.model_dump(mode="json")})
    assert cfg.load_case == case


def test_a_project_saves_reloads_and_undoes_its_load_case(tmp_path):
    case = BY_NAME["Pin-loaded lug"].load_case.model_dump(mode="json")
    p = Project()
    p.set("load_case", case)
    assert p.process_config().load_case is not None
    path = p.save(tmp_path / "lug")
    q = Project.open(path)
    assert q.params["load_case"] == case and q.process_config().load_case == p.process_config().load_case
    p.undo()
    assert p.params.get("load_case") is None and p.process_config().load_case is None


def test_extrude_makes_a_watertight_prism_with_the_holes():
    bench = BY_NAME["Open-hole tension plate"]
    m = extrude(bench.outline, 2.0)
    assert m.is_watertight and m.volume == pytest.approx(bench.outline.area * 2.0, rel=1e-6)
