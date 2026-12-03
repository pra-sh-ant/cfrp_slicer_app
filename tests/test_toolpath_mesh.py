"""Viewer geometry (numpy only): decimation, tube mesh layout, colour modes."""
import math

import numpy as np
import pytest

from cfrp_core import ProcessConfig, slice_part
from gui.toolpath_mesh import (
    FEATURE_INDEX,
    MODES,
    concat,
    from_trajectory,
    mode_colors,
    simplify,
    tube_mesh,
    vertex_colors,
)


@pytest.fixture(scope="module")
def traj():
    from cfrp_core.config import GeometryConfig
    cfg = ProcessConfig(layers=3, geometry=GeometryConfig(width_mm=60, height_mm=25),
                        layup_deg=(0.0, 90.0), infill_type="Oriented Serpentine")
    return slice_part(cfg).trajectory


def test_features_and_layers(traj):
    d = from_trajectory(traj, 1.2, 0.2)
    assert len(d) == len(traj)
    assert (d.feature == FEATURE_INDEX["anchor"]).sum() > 0
    assert (d.feature == FEATURE_INDEX["ramp"]).sum() > 0
    ranges = d.layer_ranges()
    assert sorted(ranges) == [1, 2, 3]
    assert ranges[1][0] == 0 and ranges[3][1] == len(d)


def test_simplify_keeps_shape_and_boundaries(traj):
    d = from_trajectory(traj)
    keep = simplify(d)
    assert len(keep) < len(d)
    s = d.take(keep)
    assert sorted(s.layer_ranges()) == [1, 2, 3]
    # every dropped point lies on the simplified polyline (no corner cut)
    from shapely.geometry import LineString, Point
    line = LineString(s.xyz[:, :2])
    worst = max(line.distance(Point(p)) for p in d.xyz[::7, :2])
    assert worst < 0.05


def test_tube_mesh_layout():
    pts = [{"x": math.cos(t) * 10, "y": math.sin(t) * 10, "z": 0.2, "v": 5, "layer": 1}
           for t in np.linspace(0, 3, 40)]
    d = from_trajectory(pts, 1.2, 0.2)
    m = tube_mesh(d, sides=8)
    assert m.vertices.shape == (40 * 8, 3)
    assert m.faces.shape == (39 * 16, 3)
    assert np.allclose(np.linalg.norm(m.normals, axis=1), 1.0, atol=1e-4)
    first, count = m.face_range(10, 20)
    assert first == 10 * 16 and count == 9 * 16
    # bead centred half a bead height below the nozzle point (0.2 - 0.1)
    z = m.vertices[:, 2]
    assert (z.max() + z.min()) / 2 == pytest.approx(0.1, abs=1e-5)
    core = tube_mesh(d, sides=8, width_scale=0.48, height_scale=0.62)
    assert (core.vertices[:, 2].max() + core.vertices[:, 2].min()) / 2 == pytest.approx(0.1, abs=1e-5)


def test_travel_segments_have_no_bead():
    pts = [{"x": float(i), "y": 0.0, "z": 0.2, "layer": 1, "feature": "conductor", "extruding": i != 5}
           for i in range(10)]
    m = tube_mesh(from_trajectory(pts), sides=6)
    seg4 = m.faces[4 * 12:5 * 12]       # segment 4 -> 5 is travel
    assert (seg4 == seg4[:, :1]).all()
    seg3 = m.faces[3 * 12:4 * 12]
    assert not (seg3 == seg3[:, :1]).all()


@pytest.mark.parametrize("mode", MODES)
def test_every_colour_mode(traj, mode):
    d = from_trajectory(traj)
    rgb, legend = mode_colors(mode, d, 3.0)
    assert rgb.shape == (len(d), 3) and rgb.dtype == np.float32
    assert (rgb >= 0).all() and (rgb <= 1).all()
    assert legend["kind"] in ("gradient", "categories")
    assert vertex_colors(rgb, 6).shape == (len(d) * 6, 4)


def test_bend_radius_mode_flags_tight_turns(traj):
    d = from_trajectory(traj)
    _, legend = mode_colors("Bend radius", d, 3.0)
    assert "below r_min" in legend["note"]       # zigzag U-turns at gap/2


def test_concat_fibre_and_diw(traj):
    fib = from_trajectory(traj)
    diw = from_trajectory([{"x": 0, "y": 0, "z": 5, "layer": 1, "feature": "dielectric"},
                           {"x": 9, "y": 0, "z": 5, "layer": 1, "feature": "dielectric"}], tool=1,
                          layer_offset=10)
    both = concat([fib, diw])
    assert len(both) == len(fib) + 2 and both.tool[-1] == 1 and both.breaks[len(fib)]


# --- a build in Preview (remake plan task 5.3c) ------------------------------------
def test_cut_ranges_leaves_the_hidden_points_out():
    from gui.toolpath_mesh import cut_ranges
    assert cut_ranges((0, 100), [(20, 30), (50, 60)]) == [(0, 20), (30, 50), (60, 100)]
    assert cut_ranges((0, 100), []) == [(0, 100)]
    assert cut_ranges((25, 55), [(20, 30), (50, 60)]) == [(30, 50)]
    assert cut_ranges((0, 0), [(0, 5)]) == [] and cut_ranges((0, 10), [(0, 10)]) == []


@pytest.fixture(scope="module")
def board_build():
    from cfrp_core import from_legacy_dict
    from cfrp_core.board import slice_structural_board
    from cfrp_core.diw import DiwConfig, example_board
    from cfrp_core.machine import DEFAULT_MACHINE
    d = example_board()
    params = dict(shape="Custom Outline", custom_outline=list(d.outline), layers=2)
    return slice_structural_board(d, from_legacy_dict(params, layup=[0.0, 90.0]), DiwConfig(encapsulate=True),
                                  DEFAULT_MACHINE, mode="structural")


def test_a_builds_stages_and_each_process_points(board_build):
    from gui.toolpath_mesh import build_stages, tool_ranges
    fibre = from_trajectory(board_build.fibre.trajectory)
    data = concat([fibre, from_trajectory(board_build.diw.trajectory, tool=1)])
    stages = build_stages(data)
    assert [(s.process, s.name, s.first, s.last) for s in stages] == [
        ("fibre", "Laminate", 1, 2), ("ink", "Insulation", 3, 4), ("ink", "Wires", 5, 5), ("ink", "Cover", 6, 6)]
    assert tool_ranges(data, 0) == [(0, len(fibre))] and tool_ranges(data, 1) == [(len(fibre), len(data))]
    assert build_stages(fibre) == [build_stages(fibre)[0]] and build_stages(fibre)[0].name == "Laminate"
