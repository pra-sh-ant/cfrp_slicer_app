"""Fibre laid per layer (remake plan task 3.3: the Preview's chart): the
layers add up to the slice's fibre length, by the same rule."""
import math

import pytest

from cfrp_core import from_legacy_dict, slice_part
from cfrp_core.library import _SAMPLES
from cfrp_core.pipeline import fibre_per_layer


@pytest.mark.parametrize("key", ["plate-60-quasi", "disc-60", "tube-20", "mushroom"])
def test_layers_add_up_to_the_slice_total(key):
    params = next(p for k, _t, _d, p in _SAMPLES if k == key)
    r = slice_part(from_legacy_dict(dict(params)))
    per = fibre_per_layer(r.trajectory)
    assert sorted(per) == sorted({p["layer"] for p in r.trajectory})       # every layer, nothing else
    assert all(v >= 0 for v in per.values())
    assert math.isclose(sum(per.values()), r.stats["fiber_length_mm"], rel_tol=1e-9, abs_tol=1e-6)


def test_layer_changes_count_as_no_fibre():
    traj = [{"layer": 1, "dist": 0.0}, {"layer": 1, "dist": 5.0},
            {"layer": 2, "dist": 2.0, "is_transition": True}, {"layer": 2, "dist": 3.0}]
    assert fibre_per_layer(traj) == {1: 5.0, 2: 3.0}
