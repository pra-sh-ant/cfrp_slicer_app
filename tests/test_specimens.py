"""Test specimen library, step S1 (docs/PLAN_SPECIMEN_LIBRARY.md, section 11
tests 1 and 2, plus the single-specimen build)."""
import datetime as dt
import json
import math
import sys
from pathlib import Path

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from cfrp_core.specimens import (
    CSV_COLUMNS,
    SPECIMEN_MACHINE,
    LevelSpec,
    SpecimenJob,
    SpecimenTemplate,
    bundled_templates,
    evaluate,
    get_template,
    job_name,
    layout,
    list_templates,
    make_specimen_job,
    parse_job_name,
    parse_trace_id,
    plan_specimen,
    rows_to_csv,
    save_template,
    serpentine_pad,
    specimen_id,
    trace_id,
)

TOOLS = Path(__file__).resolve().parents[1] / "tools"


# --- 1. Templates and size rules ------------------------------------------------------

def test_every_bundled_template_validates_and_sizes():
    found = bundled_templates()
    assert {"D7264-FLEX-32", "D2344-SBS", "D3039-T-0", "D3039-T-90", "D3039-T-BAL", "D150-DIEL-50",
            "D570-WATER-BAR"} <= set(found)
    for t in found.values():
        length, width = t.size(t.nominal_thickness_mm or 2.0)
        assert length > 0 and width > 0
        assert t.edition_checked.strip()
        t.gauge_zone.region(length, width, {"t": 2.0, "gap": 1.2})


def test_size_rules():
    d7264 = get_template("D7264-FLEX-32")
    assert d7264.size(1.6) == pytest.approx((61.44, 13.0))
    assert d7264.span(1.6) == pytest.approx(51.2)
    assert get_template("D2344-SBS").size(3.0) == pytest.approx((18.0, 6.0))
    assert evaluate("30 + 4*t", {"t": 2}) == 38
    assert evaluate("-(t - 3) / 2", {"t": 1}) == 1


@pytest.mark.parametrize("rule", ["__import__('os')", "t**2", "open", "t.real", "1 if t else 2", "", "x*2",
                                  "t/0", "[t]"])
def test_size_rules_refuse_anything_but_arithmetic(rule):
    with pytest.raises(ValueError):
        evaluate(rule, {"t": 1.0, "gap": 1.0})


def test_short_beam_warns_below_its_thickness_range():
    sbs = get_template("D2344-SBS")
    assert any("outside that range" in w for w in sbs.warnings(1.6))
    assert sbs.warnings(3.0) == []


def test_tensile_0_does_not_fit_a_180_bed():
    job = SpecimenJob(project="ML01", template_id="D3039-T-0", thickness_mm=1.0, layer_height_mm=0.25,
                      levels=(LevelSpec(code="L", track_gap_mm=1.2),))
    with pytest.raises(ValueError, match="does not fit"):
        plan_specimen(get_template("D3039-T-0"), job, job.levels[0], 3.0, SPECIMEN_MACHINE)


def test_user_templates_are_saved_listed_and_cannot_shadow_bundled(tmp_path):
    mine = get_template("D570-WATER-BAR").model_copy(update={"id": "LAB-WATER-SHORT", "length_mm": 50.0})
    save_template(mine, tmp_path)
    assert list_templates(tmp_path)["LAB-WATER-SHORT"].length_mm == 50.0
    with pytest.raises(ValueError, match="bundled"):
        save_template(get_template("D2344-SBS"), tmp_path)


def test_template_needs_a_size_or_a_rule_not_both():
    base = dict(id="X-1", standard="s", edition_checked="e", title="t", test="custom", width_mm=10.0,
                default_layup=(0,))
    with pytest.raises(ValueError):
        SpecimenTemplate(**base)
    with pytest.raises(ValueError):
        SpecimenTemplate(**base, length_mm=20.0, length_rule="6*t")
    with pytest.raises(ValueError):
        SpecimenTemplate(**{**base, "id": "bad_id"}, length_mm=20.0)


# --- 2. Naming ------------------------------------------------------------------------

def test_ids():
    assert specimen_id("H", "flexure", 3) == "H-B3"
    assert trace_id("ML01", "H", "flexure", 3) == "ML01-H-B3"
    assert str(parse_trace_id("ML01-L-C2")) == "ML01-L-C2"
    assert parse_trace_id("ML01-L-C2").test == "dielectric"


def test_job_name_example_from_the_plan():
    name = job_name("ML01", dt.date(2026, 12, 2), "D7264-FLEX-32", (("L", 1.2), ("H", 0.6)), 1.6, 0.32,
                    (0, 90, 0, 90, 0), 14)
    assert name == "ML01_20261202_D7264-FLEX-32_L1.20-H0.60_t1.60_h0.32_0-90-0-90-0_n14"
    assert job_name("P2", dt.date(2026, 1, 5), "LAB-1", (("N", 1.0),), 2, 0.25, (45, -45), 1).endswith(
        "_45-m45_n1")


@pytest.mark.parametrize("bad", [
    dict(project="ML_01"), dict(project="ML-01"), dict(project=""), dict(template_id="D7264_FLEX"),
    dict(levels=(("l", 1.2),)), dict(levels=(("L", 1.2), ("L", 0.6))), dict(levels=()), dict(total=0),
    dict(layup=()), dict(thickness_mm=0.0), dict(layup=(200,)),
])
def test_job_name_refuses_illegal_fields(bad):
    args = dict(project="ML01", date=dt.date(2026, 12, 2), template_id="D7264-FLEX-32", levels=(("L", 1.2),),
                thickness_mm=1.6, layer_height_mm=0.32, layup=(0, 90), total=1)
    with pytest.raises(ValueError):
        job_name(**{**args, **bad})


@pytest.mark.parametrize("bad", ["ML01-h-B3", "ML01-H-Q3", "ML01-H-B0", "ML_01-H-B3", "ML01-H-B"])
def test_trace_id_refuses_illegal_text(bad):
    with pytest.raises(ValueError):
        parse_trace_id(bad)


_mm = st.integers(1, 99_999).map(lambda k: k / 100)          # two decimals, 0.01 .. 999.99
_angle = st.integers(-18_000, 18_000).map(lambda k: k / 100)


@settings(max_examples=200, deadline=None)
@given(project=st.text("ABCDEFGHIJKLMNOPQRSTUVWXYZabcxyz0123456789", min_size=1, max_size=16),
       date=st.dates(dt.date(2000, 1, 1), dt.date(2099, 12, 31)),
       template=st.lists(st.text("ABCDXYZ0189a", min_size=1, max_size=6), min_size=1, max_size=4).map("-".join),
       codes=st.lists(st.sampled_from("ABCDEFGHLMNXYZ"), min_size=1, max_size=4, unique=True),
       gaps=st.lists(_mm, min_size=4, max_size=4), t=_mm, h=_mm,
       layup=st.lists(_angle, min_size=1, max_size=12), total=st.integers(1, 999))
def test_job_name_round_trip(project, date, template, codes, gaps, t, h, layup, total):
    levels = tuple(zip(codes, gaps, strict=False))
    name = job_name(project, date, template, levels, t, h, tuple(layup), total)
    assert all(c.isalnum() or c in "._-" for c in name)
    back = parse_job_name(name + ".gcode")
    assert (back.project, back.date, back.template_id, back.levels, back.thickness_mm, back.layer_height_mm,
            back.layup, back.total) == (project, date, template, levels, t, h, tuple(layup), total)
    assert str(back) == name


# --- Build: one specimen per level -------------------------------------------------------

def _job(**kw):
    args = dict(project="ML01", template_id="D7264-FLEX-32", thickness_mm=1.6, layer_height_mm=0.32,
                levels=(LevelSpec(code="L", track_gap_mm=1.2),), date=dt.date(2026, 12, 2), fibre_tex=158,
                fibre_density_g_cm3=1.44)
    return SpecimenJob(**{**args, **kw})


@pytest.fixture(scope="module")
def flexure_bar():
    return make_specimen_job(_job())[0]


def test_flexure_bar_is_one_stroke_named_and_traced(flexure_bar):
    f = flexure_bar
    assert f.stem == "ML01_20261202_D7264-FLEX-32_L1.20_t1.60_h0.32_0-90-0-90-0_n1"
    assert f.result.gcode.startswith("; SPECIMEN JOB " + f.stem)
    assert "; SPECIMEN ML01-L-B1" in f.result.gcode
    tr = f.result.trajectory
    assert {p["layer"] for p in tr} == {1, 2, 3, 4, 5}
    assert all(b["z"] >= a["z"] - 1e-9 for a, b in zip(tr, tr[1:], strict=False))     # Z never goes down
    assert not any(p.get("is_bridge") for p in tr)
    assert f.result.validation["status"] != "Fail"


def test_flexure_bar_row(flexure_bar):
    row = flexure_bar.rows[0]
    assert set(row) == set(CSV_COLUMNS)
    assert row["trace_id"] == "ML01-L-B1" and row["span_mm"] == pytest.approx(51.2)
    assert row["pad_mm"] == pytest.approx(serpentine_pad(1.2, 3.0)) == pytest.approx(2.4)
    total = sum(math.hypot(b["x"] - a["x"], b["y"] - a["y"])
                for a, b in zip(flexure_bar.result.trajectory, flexure_bar.result.trajectory[1:], strict=False))
    assert 0.9 * total / 1000 <= row["yarn_m"] <= total / 1000
    assert 0.1 < float(row["vf_nominal"]) < 0.7
    assert row["tight_turns"] > 100 and row["smallest_radius_mm"] < 3.0     # option A: tight edge turns
    assert row["gauge_violations"] == 0                                     # all at the ends or long edges
    assert rows_to_csv([row]).splitlines()[0] == ",".join(CSV_COLUMNS)


def test_fibre_reaches_the_nominal_outline(flexure_bar):
    """With the pad, the laid fibre spans the nominal bar to within a gap
    (the start anchor lies outside the part by design)."""
    laid = [p for p in flexure_bar.result.trajectory if not (p.get("is_transition") or p.get("is_anchor"))]
    xs, ys = [p["x"] for p in laid], [p["y"] for p in laid]
    plan = flexure_bar.plan
    half_tow = 1.2 / 2
    assert (max(xs) - min(xs)) + 2 * half_tow == pytest.approx(plan.x_mm, abs=1.2)
    assert (max(ys) - min(ys)) + 2 * half_tow == pytest.approx(plan.y_mm, abs=1.2)


def test_turns_in_the_gauge_zone_are_counted(tmp_path):
    """Without the accepted band along the long edges, the 90 degree plies'
    turns fall inside the span and are reported."""
    d7264 = get_template("D7264-FLEX-32")
    strict = d7264.model_copy(update={"id": "LAB-FLEX-NOBAND",
                                      "gauge_zone": d7264.gauge_zone.model_copy(update={"turn_band_rule": None})})
    save_template(strict, tmp_path)
    f = make_specimen_job(_job(template_id="LAB-FLEX-NOBAND"), root=tmp_path)[0]
    assert f.rows[0]["gauge_violations"] > 40


# --- 3. Layout ----------------------------------------------------------------------------

def test_layout_inside_the_margin_and_never_overlapping():
    slots = layout(["L"], 14, 66.24, 17.8, 5.0, 180, 180, 10)
    assert [s.index for s in slots] == list(range(1, 15))
    for s in slots:
        assert 10 - 1e-9 <= s.centre[0] - 33.12 and s.centre[0] + 33.12 <= 170 + 1e-9
        assert 10 - 1e-9 <= s.centre[1] - 8.9 and s.centre[1] + 8.9 <= 170 + 1e-9
    for i, a in enumerate(slots):
        for b in slots[i + 1:]:
            assert abs(a.centre[0] - b.centre[0]) >= 66.24 + 5 - 1e-9 or abs(a.centre[1] - b.centre[1]) >= 17.8 + 5 - 1e-9


def test_layout_shuffles_levels_with_the_seed():
    a = layout(["L", "H"], 6, 66.24, 17.8, 5.0, 180, 180, 10, randomise=True, seed=7)
    b = layout(["L", "H"], 6, 66.24, 17.8, 5.0, 180, 180, 10, randomise=True, seed=7)
    c = layout(["L", "H"], 6, 66.24, 17.8, 5.0, 180, 180, 10, randomise=False)
    assert [s.level for s in a] == [s.level for s in b]
    assert sorted(s.level for s in a) == ["H"] * 6 + ["L"] * 6
    assert [s.level for s in c] == ["L"] * 6 + ["H"] * 6


def test_layout_refusal_says_how_many_fit():
    with pytest.raises(ValueError, match=r"14 fit \(2 across x 7 down\)"):
        layout(["L"], 20, 66.24, 17.8, 5.0, 180, 180, 10)


# --- 4 to 6. A bed in one stroke -----------------------------------------------------------

@pytest.fixture(scope="module")
def small_bed():
    return make_specimen_job(_job(count_per_level=3, spare_per_level=1))[0]


def test_bed_is_one_stroke_with_every_specimen_named(small_bed):
    f = small_bed
    assert f.stem.endswith("_n4")
    assert [r["trace_id"] for r in f.rows] == ["ML01-L-B1", "ML01-L-B2", "ML01-L-B3", "ML01-L-B4"]
    assert [r["role"] for r in f.rows] == ["test", "test", "test", "spare"]
    tr = f.result.trajectory
    assert all(b["z"] >= a["z"] - 1e-9 for a, b in zip(tr, tr[1:], strict=False))     # Z never goes down
    assert any(p.get("is_bridge") for p in tr)                                         # bridges flagged
    assert f.result.bed_shift == (0.0, 0.0)
    starts = [line for line in f.result.gcode.splitlines() if line.endswith(" START") and "SPECIMEN ML01" in line]
    assert sorted(starts) == sorted(f"; SPECIMEN {r['trace_id']} START" for r in f.rows)
    assert f.result.validation["status"] != "Fail"


def test_bed_yarn_is_accounted_for_and_even(small_bed):
    """Yarn in the specimens + bridges + the rest (anchor, routes round the
    slots, climbs) is the whole stroke; every bar gets about the same."""
    tr = small_bed.result.trajectory
    seg = [math.hypot(b["x"] - a["x"], b["y"] - a["y"]) for a, b in zip(tr, tr[1:], strict=False)]
    total = sum(seg) / 1000
    bridges = sum(s for s, p in zip(seg, tr[1:], strict=False) if p.get("is_bridge")) / 1000
    yarn = [r["yarn_m"] for r in small_bed.rows]
    rest = total - sum(yarn) - bridges
    assert 0 <= rest < 0.1 * total
    assert max(yarn) / min(yarn) < 1.05
    single = make_specimen_job(_job())[0].rows[0]["yarn_m"]
    assert all(abs(y - single) / single < 0.05 for y in yarn)


def test_bed_has_no_tight_turn_in_a_gauge_zone(small_bed):
    assert all(r["gauge_violations"] == 0 for r in small_bed.rows)
    assert all(r["tight_turns"] > 100 for r in small_bed.rows)


def test_bed_map_and_report(small_bed):
    svg = small_bed.svg
    assert svg.startswith("<svg") and 'width="180mm"' in svg
    for label in ("L-B1", "L-B2", "L-B3", "L-B4 (spare)"):
        assert f">{label}</text>" in svg
    rep = small_bed.report
    assert "seed 0" in rep and "4 x 61.44 x 13 x 1.6 mm, 1 spare" in rep and "inside the specimens" in rep


# --- S3. Mixed levels on one bed --------------------------------------------------------------

_MIXED = dict(count_per_level=2, mix_levels=True, seed=5,
              levels=(LevelSpec(code="L", track_gap_mm=1.2), LevelSpec(code="H", track_gap_mm=0.6)))


@pytest.fixture(scope="module")
def mixed_bed():
    return make_specimen_job(_job(**_MIXED))


def test_mixed_bed_is_one_file_with_each_bar_at_its_own_gap(mixed_bed):
    assert len(mixed_bed) == 1
    f = mixed_bed[0]
    assert "_L1.20-H0.60_" in f.stem and f.stem.endswith("_n4")
    by_level = {}
    for r in f.rows:
        by_level.setdefault(r["level"], []).append(r)
        assert r["track_gap_mm"] == {"L": 1.2, "H": 0.6}[r["level"]]
        assert r["pad_mm"] == pytest.approx(serpentine_pad(r["track_gap_mm"], 3.0))
        assert r["gauge_violations"] == 0
    assert sorted(r["trace_id"] for r in f.rows) == ["ML01-H-B1", "ML01-H-B2", "ML01-L-B1", "ML01-L-B2"]
    low = sum(r["yarn_m"] for r in by_level["L"]) / 2
    high = sum(r["yarn_m"] for r in by_level["H"]) / 2
    assert 1.9 < high / low < 2.2                        # half the gap: about twice the yarn
    assert f.result.validation["status"] != "Fail"


def test_mixed_bed_layout_follows_the_seed(mixed_bed):
    again = make_specimen_job(_job(**_MIXED))[0]
    assert [r["trace_id"] for r in again.rows] == [r["trace_id"] for r in mixed_bed[0].rows]
    assert "shuffled over the slots" in mixed_bed[0].report


def test_mixed_levels_must_share_a_layup():
    levels = (LevelSpec(code="L", track_gap_mm=1.2), LevelSpec(code="H", track_gap_mm=0.6, layup=(0, 0, 90, 0, 0)))
    with pytest.raises(ValueError, match="share a layup"):
        make_specimen_job(_job(**{**_MIXED, "levels": levels}))


def test_island_track_gaps_must_be_positive():
    from cfrp_core.config import GeometryConfig
    with pytest.raises(ValueError):
        GeometryConfig(island_track_gaps=((10.0, 10.0, 0.0),))
    assert GeometryConfig(island_track_gaps=((10.0, 10.0, 0.6),)).island_track_gaps[0][2] == 0.6


def test_single_specimen_has_a_report_but_no_bed_map(flexure_bar):
    assert flexure_bar.svg == "" and "Specimen job " + flexure_bar.stem in flexure_bar.report


def test_vf_blank_without_yarn_data():
    job = _job(fibre_tex=None, template_id="D2344-SBS", thickness_mm=4.0, layer_height_mm=0.5)
    f = make_specimen_job(job)[0]
    assert f.rows[0]["vf_nominal"] == ""


def test_cli_writes_gcode_and_csv(tmp_path):
    sys.path.insert(0, str(TOOLS))
    from make_specimens import main
    job = tmp_path / "job.json"
    job.write_text(json.dumps(_job().model_dump(mode="json")), encoding="utf-8")
    assert main(["--job", str(job), "--out", str(tmp_path / "out")]) == 0
    stem = "ML01_20261202_D7264-FLEX-32_L1.20_t1.60_h0.32_0-90-0-90-0_n1"
    assert (tmp_path / "out" / f"{stem}.gcode").stat().st_size > 1000
    rows = (tmp_path / "out" / f"{stem}_specimens.csv").read_text(encoding="utf-8").splitlines()
    assert len(rows) == 2 and rows[1].startswith("ML01-L-B1,test,D7264-FLEX-32,")
    assert (tmp_path / "out" / f"{stem}_report.txt").is_file()
    bad = tmp_path / "bad.json"
    bad.write_text(json.dumps({**_job().model_dump(mode="json"), "template_id": "D3039-T-0"}), encoding="utf-8")
    assert main(["--job", str(bad), "--out", str(tmp_path / "out")]) == 2


def test_specimen_too_small_for_the_serpentine_is_flagged():
    """A 2 mm short-beam bar is 12 x 4 mm: after the r_min inset only two
    0 degree lines fit and the 90 degree lines are mostly U-turn, so less than
    half of it is fibre. The row and the report say so."""
    f = make_specimen_job(_job(template_id="D2344-SBS", thickness_mm=2.0, layer_height_mm=0.4))[0]
    assert f.rows[0]["coverage_min"] < 0.6
    assert "LOW" in f.report


def test_flexure_bar_is_a_solid_laminate(flexure_bar):
    assert flexure_bar.rows[0]["coverage_min"] > 0.85
    assert "LOW" not in flexure_bar.report


def test_fill_pad_trades_size_for_coverage():
    """The 'fill' pad fills a 4 mm short-beam bar that 'nominal' leaves
    under 85 %, and lays fibre beyond the nominal outline."""
    nominal = make_specimen_job(_job(template_id="D2344-SBS", thickness_mm=4.0, layer_height_mm=0.5))[0]
    fill = make_specimen_job(_job(template_id="D2344-SBS", thickness_mm=4.0, layer_height_mm=0.5, pad="fill"))[0]
    assert nominal.rows[0]["coverage_min"] < 0.85 < 0.95 < fill.rows[0]["coverage_min"]
    assert fill.rows[0]["pad_mm"] == pytest.approx(serpentine_pad(1.2, 3.0, "fill")) == pytest.approx(3.0)
    assert "'fill'" in fill.report
    with pytest.raises(ValueError):
        serpentine_pad(1.2, 3.0, "huge")


def test_disc_specimens_single_and_on_a_bed():
    single = make_specimen_job(_job(template_id="D570-WATER-DISC", thickness_mm=3.2, layer_height_mm=0.32))[0]
    assert single.result.config.geometry.shape == "Circle"
    bed = make_specimen_job(_job(template_id="D570-WATER-DISC", thickness_mm=3.2, layer_height_mm=0.32,
                                 count_per_level=2))[0]
    assert bed.svg.count("<circle") == 4                   # nominal + padded per disc
    one = single.rows[0]["yarn_m"]
    for r in [single.rows[0]] + bed.rows:
        assert r["coverage_min"] > 0.9 and r["gauge_violations"] == 0
        assert abs(r["yarn_m"] - one) / one < 0.03
        assert r["trace_id"].endswith(("-W1", "-W2"))


# --- remake plan task 4.1: a bed that does not fit says how many do ---------------------
def test_does_not_fit_carries_the_counts_and_the_same_message():
    from cfrp_core.specimens import DoesNotFit, grid
    with pytest.raises(DoesNotFit) as info:
        grid(11, 70, 25, 5, 180, 180, 10)
    err = info.value
    assert (err.count, err.fits, err.cols, err.rows) == (11, 10, 2, 5)
    assert isinstance(err, ValueError) and "10 fit (2 across x 5 down)" in str(err)


def test_fitting_job_keeps_as_many_specimens_and_spares_as_the_bed_holds():
    from cfrp_core.specimens import DoesNotFit, fitting_job, preview_job
    job = SpecimenJob(project="ML01", template_id="D150-DIEL-50", thickness_mm=1.6, layer_height_mm=0.32,
                      levels=(LevelSpec(code="L", track_gap_mm=1.2),), count_per_level=12, spare_per_level=2)
    with pytest.raises(DoesNotFit):
        preview_job(job, machine=SPECIMEN_MACHINE)
    fit = fitting_job(job, machine=SPECIMEN_MACHINE)
    assert fit.spare_per_level == 2 and fit.count_per_level < 12
    assert preview_job(fit, machine=SPECIMEN_MACHINE)
    with pytest.raises(DoesNotFit):                                    # one more would not fit
        preview_job(fit.model_copy(update={"count_per_level": fit.count_per_level + 1}), machine=SPECIMEN_MACHINE)
    assert fitting_job(fit, machine=SPECIMEN_MACHINE) == fit           # a job that fits stays as it is


# --- remake plan task 4.2: progress per file while writing -------------------------------
def test_make_specimen_job_reports_each_file_as_it_starts_and_ends():
    seen = []
    job = _job(levels=(LevelSpec(code="L", track_gap_mm=1.2), LevelSpec(code="H", track_gap_mm=0.6)))
    files = make_specimen_job(job, progress=lambda i, n, levels, f: seen.append((i, n, levels, f)))
    assert [(i, n, lv, f is None) for i, n, lv, f in seen] == [(0, 2, "L", True), (0, 2, "L", False),
                                                                (1, 2, "H", True), (1, 2, "H", False)]
    assert [f for *_, f in seen if f is not None] == files
