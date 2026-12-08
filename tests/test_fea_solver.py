"""The built-in solver (plan E2, docs/PLAN_STL_ENGINE.md) against
closed-form answers: patch test, cantilevers, a plate with a hole; plus
cancel, progress and plain-word errors."""
import time

import numpy as np
import pytest
from shapely.geometry import box

from cfrp_core.config import Fixture, Load, LoadCase, Selector
from cfrp_core.fea import Grid, SolveCancelled, SolveError, build_model, isotropic, lamina, rasterise, rotate_z, solve
from cfrp_core.fea.benchmarks import BY_NAME, grid_for
from cfrp_core.loads import analyse, boundary_conditions

E, NU = 1000.0, 0.3


def _plane(n, at):
    return Selector(kind="plane", normal=n, offset_mm=at)


def _box_grid(dims, cell):
    n = tuple(round(d / cell) for d in dims)
    return Grid(len(dims), np.zeros(len(dims)), np.full(len(dims), float(cell)), np.ones(n, dtype=bool))


def _cantilever_case(length, force):
    return LoadCase(fixtures=(Fixture(select=_plane((-1, 0, 0), 0.0)),),
                    loads=(Load(select=_plane((1, 0, 0), length), force_n=force),))


@pytest.mark.parametrize("dims", [(20.0, 10.0), (20.0, 10.0, 6.0)])
def test_patch_test_uniform_tension_is_exact(dims):
    """Roller supports on three sides, uniform pull on the fourth: every
    cell has sigma_xx = p and nothing else."""
    dim = len(dims)
    g = _box_grid(dims, 2.0)
    fixtures = [Fixture(select=_plane((-1, 0, 0), 0.0), fix="x"), Fixture(select=_plane((0, -1, 0), 0.0), fix="y")]
    if dim == 3:
        fixtures.append(Fixture(select=_plane((0, 0, -1), 0.0), fix="z"))
    area = dims[1] * (dims[2] if dim == 3 else 1.0)
    p = 5.0
    case = LoadCase(fixtures=tuple(fixtures),
                    loads=(Load(select=_plane((1, 0, 0), dims[0]), force_n=(p * area, 0.0, 0.0)),))
    r = analyse(g, case, e_mpa=E, nu=NU, tol=1e-13, cache=False)
    expected = np.zeros(r.stress.shape[1])
    expected[0] = p
    assert np.allclose(r.stress, expected, atol=1e-9 * p)


def _timoshenko(length, width, height):
    i = width * height ** 3 / 12.0
    g = E / (2 * (1 + NU))
    return length ** 3 / (3 * E * i) + length / (5.0 / 6.0 * g * width * height)


def test_cantilever_2d_within_5_percent_of_timoshenko():
    g = rasterise(box(0, 0, 100, 10), 1.0, 1.0)
    r = analyse(g, _cantilever_case(100.0, (0.0, -1.0, 0.0)), e_mpa=E, nu=NU, cache=False)
    tip = -r.u[np.isclose(g.nodes[:, 0], 100.0), 1].mean()
    assert tip == pytest.approx(_timoshenko(100, 1, 10), rel=0.05)


def test_cantilever_3d_within_5_percent_of_timoshenko():
    g = _box_grid((100.0, 10.0, 10.0), 2.0)
    r = analyse(g, _cantilever_case(100.0, (0.0, 0.0, -1.0)), e_mpa=E, nu=NU, cache=False)
    tip = -r.u[np.isclose(g.nodes[:, 0], 100.0), 2].mean()
    assert tip == pytest.approx(_timoshenko(100, 10, 10), rel=0.05)


def test_plate_with_hole_peak_stress_within_10_percent_of_heywood():
    """120 x 30 plate, 8 mm hole, cell = hole / 20: the largest sigma_xx
    next to the hole against the finite-width Kt on the net section. Pixel
    edges round a hole understate the peak at coarser cells (-13 % at
    hole / 10), see docs/PLAN_STL_ENGINE.md section 8."""
    bench = BY_NAME["Open-hole tension plate"]
    g = grid_for(bench, cell=0.4)
    r = analyse(g, bench.load_case, cache=False)
    w, d, t, load = 30.0, 8.0, bench.thickness_mm, 1000.0
    kt_net = 2.0 + (1.0 - d / w) ** 3
    peak = kt_net * load / ((w - d) * t)
    assert r.stress[:, 0].max() == pytest.approx(peak, rel=0.10)


def test_the_energy_is_half_the_compliance_and_the_load_adds_up():
    bench = BY_NAME["Pin-loaded lug"]
    g = grid_for(bench, cell=1.0)
    bc = boundary_conditions(g, bench.load_case)
    r = analyse(g, bench.load_case, cache=False)
    assert r.compliance > 0
    assert bc.forces.reshape(-1, 2).sum(axis=0) == pytest.approx((2000.0, 0.0))
    assert np.isfinite(r.stress).all() and r.energy.sum() == pytest.approx(r.compliance / 2, rel=1e-6)


def test_cancel_stops_the_solve_within_a_second():
    bench = BY_NAME["Hook"]
    g = grid_for(bench)
    t_cancel = time.perf_counter() + 0.3
    with pytest.raises(SolveCancelled):
        analyse(g, bench.load_case, cache=False, cancelled=lambda: time.perf_counter() > t_cancel)
    assert time.perf_counter() - t_cancel < 1.0


def test_progress_rises_to_one():
    seen = []
    g = rasterise(box(0, 0, 40, 10), 1.0, 1.0)
    analyse(g, _cantilever_case(40.0, (0.0, -1.0, 0.0)), cache=False, progress=seen.append)
    assert seen and seen[-1] == 1.0 and all(0.0 <= s <= 1.0 for s in seen)


def test_a_part_not_held_along_an_axis_is_refused_in_plain_words():
    g = rasterise(box(0, 0, 40, 10), 1.0, 1.0)
    case = LoadCase(fixtures=(Fixture(select=_plane((-1, 0, 0), 0.0), fix="x"),),
                    loads=(Load(select=_plane((1, 0, 0), 40.0), force_n=(1.0, 0.0, 0.0)),))
    with pytest.raises(SolveError, match="Nothing holds the part along Y"):
        analyse(g, case, cache=False)


def test_results_are_cached_for_the_same_inputs():
    g = rasterise(box(0, 0, 40, 10), 1.0, 1.0)
    case = _cantilever_case(40.0, (0.0, -1.0, 0.0))
    assert analyse(g, case) is analyse(g, case)


def test_orthotropic_stiffness_rotates_and_isotropic_does_not():
    iso = isotropic(E, NU, 3)
    assert np.allclose(rotate_z(iso, 37.0), iso)
    along, across = lamina(60e3, 4e3, 2.5e3, 0.3, 2), lamina(60e3, 4e3, 2.5e3, 0.3, 2, theta_deg=90.0)
    assert across[1, 1] == pytest.approx(along[0, 0]) and across[0, 0] == pytest.approx(along[1, 1])


def test_a_mixed_material_model_runs():
    """Fibre along the pull on the left half, across it on the right: the
    right half stretches far more."""
    g = rasterise(box(0, 0, 40, 10), 1.0, 1.0)
    mats = [lamina(60e3, 4e3, 2.5e3, 0.3, 2), lamina(60e3, 4e3, 2.5e3, 0.3, 2, theta_deg=90.0)]
    kind = (g.centres[:, 0] > 20).astype(int)
    bc = boundary_conditions(g, _cantilever_case(40.0, (100.0, 0.0, 0.0)))
    r = solve(build_model(g, mats, kind), bc.forces, bc.fixed, cache=False)
    ux = r.u[:, 0]
    mid = ux[np.isclose(g.nodes[:, 0], 20.0)].mean()
    end = ux[np.isclose(g.nodes[:, 0], 40.0)].mean()
    assert end - mid > 5 * mid
