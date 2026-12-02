"""Serpentine fills of several islands in one stroke (a bed of test bars,
docs/PLAN_SPECIMEN_LIBRARY.md section 15 finding 2): the connectors must not
cross the bars' own U-turns or a bar already filled; and a climb's last step
at a narrow gap is not a Z-seam jump."""
import math

import pytest
from shapely.geometry import box

from cfrp_core import ProcessConfig
from cfrp_core.geometry._common import count_crossings
from cfrp_core.layers.islands import multi_island_layer
from cfrp_core.validation import validate_trajectory


def _hairpins(path):
    """Points where the stroke reverses on the spot (one segment straight
    back along the last): a 180 degree bend."""
    n = 0
    for a, b, c in zip(path, path[1:], path[2:], strict=False):
        u, v = (b[0] - a[0], b[1] - a[1]), (c[0] - b[0], c[1] - b[1])
        lu, lv = math.hypot(*u), math.hypot(*v)
        if lu > 1e-6 and lv > 1e-6 and (u[0] * v[0] + u[1] * v[1]) / (lu * lv) < -0.98:
            n += 1
    return n


def _clean(path):
    """No crossing (as the validator counts them: retracing the outer ring
    is allowed) and no on-the-spot reversal."""
    return count_crossings(path) == 0 and _hairpins(path) == 0

# Three padded 65 x 13 bars (gap 0.6, r_min 3: pad 2.7), as on the bed:
# two side by side, one above the left one.
BARS = [box(17.1, 27.6, 87.5, 46.0), box(92.5, 27.6, 162.9, 46.0), box(17.1, 51.0, 87.5, 69.4)]


@pytest.mark.parametrize("angle", [0, 90])
@pytest.mark.parametrize("last_pt", [None, (10.0, 10.0)])
def test_bed_of_bars_is_one_simple_stroke(angle, last_pt):
    cfg = ProcessConfig(infill_type="Oriented Serpentine", track_gap_mm=0.6, min_radius_mm=3.0, fill_solid=True)
    path = multi_island_layer(BARS, cfg, angle, 0 if last_pt is None else 1, last_pt)
    assert _clean(path)


def test_connector_never_runs_across_a_filled_bar():
    """A 2 x 3 grid: with the nearest-first order the stroke used to reach a
    bar hidden behind one already filled by driving straight over it."""
    bars = [box(17.1 + c * 75.4, 15.7 + r * 22.8, 86.9 + c * 75.4, 33.5 + r * 22.8) for r in range(3) for c in range(2)]
    cfg = ProcessConfig(infill_type="Oriented Serpentine", track_gap_mm=1.2, min_radius_mm=3.0, fill_solid=True)
    for angle, layer, last in ((0, 0, None), (90, 1, (10.0, 10.0)), (90, 1, (170.0, 90.0))):
        path = multi_island_layer(bars, cfg, angle, layer, last)
        assert _clean(path)


def _layer_start(prev_transition, step):
    cfg = ProcessConfig(track_gap_mm=0.6, min_radius_mm=3.0)
    tr = [{"x": 50.0 + i, "y": 50.0, "z": 0.2, "dist": 1.0, "v": 5.0, "e_mult": 1.0, "layer": 1,
           "layer_start": False, "is_transition": False} for i in range(5)]
    tr.append({"x": 54.0 + step, "y": 50.0, "z": 0.4, "dist": step, "v": 5.0, "e_mult": 1.0, "layer": 2,
               "layer_start": True, "is_transition": prev_transition})
    tr[-2]["is_transition"] = prev_transition
    tr[0]["layer_start"] = True                    # the check skips the first layer's start
    return [m for m in validate_trajectory(tr, cfg)["messages"] if "Disjointed" in m]


def test_climb_step_wider_than_the_gap_is_not_a_seam_jump():
    assert _layer_start(prev_transition=True, step=0.7) == []


def test_real_seam_jump_is_still_caught():
    assert _layer_start(prev_transition=False, step=0.7)
    assert _layer_start(prev_transition=True, step=2.0)
