"""tools/make_specimen_bed_stl.py: the bar-bed STL for slicing a bed of test
bars in one stroke (docs/PLAN_SPECIMEN_LIBRARY.md, section 13)."""
import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))

from make_specimen_bed_stl import bar_bed, default_pad, grid, main  # noqa: E402


def test_fourteen_flexure_bars_fit_a_180_bed_padded_for_both_gaps():
    for gap in (1.2, 0.6):
        pad = default_pad(gap, 3.0)
        cents = grid(14, 65 + 2 * pad, 13 + 2 * pad, 5, 180, 180, 10)
        assert len(cents) == 14
        half_x, half_y = 32.5 + pad, 6.5 + pad
        for cx, cy in cents:                                   # inside bed minus margin
            assert 10 - 1e-9 <= cx - half_x and cx + half_x <= 170 + 1e-9
            assert 10 - 1e-9 <= cy - half_y and cy + half_y <= 170 + 1e-9
        for i, (ax, ay) in enumerate(cents):                   # never closer than the gap
            for bx, by in cents[i + 1:]:
                assert abs(ax - bx) >= 2 * half_x + 5 - 1e-9 or abs(ay - by) >= 2 * half_y + 5 - 1e-9


def test_refusal_says_how_many_fit():
    with pytest.raises(ValueError, match=r"10 fit \(2 across x 5 down\)"):
        grid(11, 70, 25, 5, 180, 180, 10)


def test_pad_is_the_serpentine_inset_less_half_a_tow():
    assert default_pad(1.2, 3.0) == pytest.approx(2.4)
    assert default_pad(0.6, 3.0) == pytest.approx(2.7)
    assert default_pad(1.2, 0.5) == pytest.approx(0.6)        # r_min below the gap: the gap rules


def test_mesh_is_one_padded_box_per_bar():
    mesh = bar_bed(6, 65, 13, 1.6, 5, 180, 180, 10, pad=2.4)
    assert len(mesh.faces) == 6 * 12 and len(mesh.vertices) == 6 * 8
    for k in range(6):                                         # each box's 8 corners
        ext = np.ptp(mesh.vertices[8 * k:8 * k + 8], axis=0)
        assert sorted(ext) == pytest.approx(sorted((69.8, 17.8, 1.6)))
    assert mesh.bounds[0][2] == pytest.approx(0.0)


def test_cli_writes_the_stl_and_refuses_with_exit_2(tmp_path, capsys):
    out = tmp_path / "bars.stl"
    assert main(["--track-gap", "1.2", "--count", "4", "--out", str(out)]) == 0
    assert out.stat().st_size > 0
    assert main(["--track-gap", "1.2", "--count", "40", "--out", str(out)]) == 2
    assert "do not fit" in capsys.readouterr().err
