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


def test_beds_wait_for_s2():
    with pytest.raises(ValueError, match="make_specimen_bed_stl"):
        make_specimen_job(_job(count_per_level=14))


def test_vf_blank_without_yarn_data():
    job = _job(fibre_tex=None, template_id="D2344-SBS", thickness_mm=2.0, layer_height_mm=0.4)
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
    assert len(rows) == 2 and rows[1].startswith("ML01-L-B1,D7264-FLEX-32,")
    bad = tmp_path / "bad.json"
    bad.write_text(json.dumps({**_job().model_dump(mode="json"), "template_id": "D3039-T-0"}), encoding="utf-8")
    assert main(["--job", str(bad), "--out", str(tmp_path / "out")]) == 2
