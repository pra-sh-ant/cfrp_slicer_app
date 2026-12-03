"""A specimen job: template + thickness + fibre levels -> sliced G-code and
one CSV row per specimen (docs/PLAN_SPECIMEN_LIBRARY.md).

Step S1: one specimen per level, each its own job file, sliced as a
Square/Rectangle part. The rectangle is the nominal outline grown by the
serpentine pad (`serpentine_pad`) so the fibre lands on the nominal outline;
0 degrees runs along the template's fibre axis (machine X). Beds of several
specimens in one stroke come in S2.
"""
from __future__ import annotations

import csv
import datetime as dt
import io
import math
import tempfile
from dataclasses import dataclass, field, replace
from html import escape
from pathlib import Path
from typing import Literal

import numpy as np
import shapely
from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator
from shapely.affinity import rotate, translate
from shapely.geometry import Point, box

from ..config import ORIENTED_SERPENTINE, GeometryConfig, ProcessConfig
from ..gcode import compile_gcode
from ..geometry._common import local_bend_radii
from ..geometry.serpentine import zigzag_fits
from ..machine import MachineProfile
from ..pipeline import SliceResult, slice_part
from .layout import DoesNotFit, layout
from .naming import JobName, check_level, check_project, trace_id
from .templates import SpecimenTemplate, get_template

# The CFRP printer's bed (confirmed 2026-12-02); the default machine profile is 180 x 220.
SPECIMEN_MACHINE = MachineProfile(name="CFRP 180 x 180", bed_x_mm=180.0, bed_y_mm=180.0, z_max_mm=200.0,
                                  margin_mm=1.0)


class LevelSpec(BaseModel):
    """One fibre level of a job."""

    model_config = ConfigDict(frozen=True, extra="forbid")
    code: str                                  # one capital letter: "L", "H"
    track_gap_mm: float = Field(gt=0, lt=100)
    layup: tuple[float, ...] | None = None     # None = the template's default

    @field_validator("code")
    @classmethod
    def _code(cls, v):
        return check_level(v)


class SpecimenJob(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")
    project: str                               # "ML01"
    template_id: str
    thickness_mm: float = Field(gt=0, lt=1000)
    layer_height_mm: float = Field(gt=0, lt=10)
    levels: tuple[LevelSpec, ...]
    count_per_level: int = Field(1, ge=1)
    spare_per_level: int = Field(0, ge=0)
    gap_between_mm: float = Field(5.0, gt=0)
    randomise: bool = True
    seed: int = 0
    mix_levels: bool = False                   # all levels on one bed, shuffled (S3); else one file per level
    pad: Literal["nominal", "fill"] = "nominal"   # outline pad, see serpentine_pad
    bed_margin_mm: float = Field(10.0, ge=0)   # kept clear round the bed's edge
    date: dt.date | None = None                # None = today
    # Nominal Vf needs the dry yarn's linear density and density (the material
    # profile's fibre weight is calibrated with resin); blank without them.
    fibre_tex: float | None = Field(None, gt=0)             # g per km, e.g. 158 for 1580 dtex aramid
    fibre_density_g_cm3: float | None = Field(None, gt=0)   # e.g. 1.44 for aramid

    @field_validator("project")
    @classmethod
    def _project(cls, v):
        return check_project(v)

    @model_validator(mode="after")
    def _check(self):
        if not self.levels:
            raise ValueError("A job needs at least one level.")
        codes = [lv.code for lv in self.levels]
        if len(set(codes)) != len(codes):
            raise ValueError("Each level needs its own code.")
        return self


PAD_MODES = ("nominal", "fill")


def serpentine_pad(track_gap: float, min_radius: float, mode: str = "nominal") -> float:
    """Per-side growth of a specimen outline for Oriented Serpentine, which
    keeps its line ends max(r_min, gap) inside (plan section 4).

    "nominal": max(r_min, gap) - gap/2 -- the fibre lands on the nominal
    outline to within +-gap/2 (tow edges gap/2 inside across the lines, the
    U-turns gap/2 outside along them); small specimens are under-filled.
    "fill": max(r_min, gap) -- the tows reach the outline across the lines
    and the turns lie outside it: filled (worst layer 96 to 99 % on a D7264
    bar or a 4 mm D2344 bar), but the laid part is larger (measured: a
    61.4 x 13 mm bar 65.1 x 14.3 mm at gap 1.2; a 24 x 8 mm bar 30 x 9.3 mm).
    Measure the printed specimen either way."""
    if mode not in PAD_MODES:
        raise ValueError(f"Pad {mode!r}: use 'nominal' or 'fill'.")
    inset = max(float(min_radius), float(track_gap))
    return inset if mode == "fill" else inset - float(track_gap) / 2.0


@dataclass(frozen=True)
class SpecimenPlan:
    """What one specimen will be: sizes, pad, layers, layup, placement."""
    template: SpecimenTemplate
    level: LevelSpec
    length_mm: float              # nominal, along the fibre axis's partner (see `x_mm`)
    width_mm: float
    x_mm: float                   # nominal size along machine X (0 degrees)
    y_mm: float
    pad_mm: float
    layers: int
    layup: tuple[float, ...]
    centre: tuple[float, float]
    warnings: tuple[str, ...]


@dataclass
class SpecimenFile:
    """One job file: its name, the slice and its CSV rows."""
    name: JobName
    plan: SpecimenPlan
    result: SliceResult
    rows: list[dict] = field(default_factory=list)
    svg: str = ""                 # bed map (beds only)
    report: str = ""              # plain-language report

    @property
    def stem(self) -> str:
        return str(self.name)


def plan_specimen(template: SpecimenTemplate, job: SpecimenJob, level: LevelSpec, min_radius: float,
                  machine: MachineProfile = SPECIMEN_MACHINE) -> SpecimenPlan:
    """Sizes and placement of one specimen, or ValueError (plain language)
    when it cannot be printed on this bed."""
    t, h = job.thickness_mm, job.layer_height_mm
    length, width = template.size(t)
    layers = round(t / h)
    if layers < 1:
        raise ValueError(f"A {t:g} mm specimen at {h:g} mm layers has no layer; lower the layer height.")
    warnings = list(template.warnings(t))
    if abs(layers * h - t) > 0.05 * t:
        warnings.append(f"{layers} layers of {h:g} mm make {layers * h:g} mm, not {t:g} mm.")
    pad = serpentine_pad(level.track_gap_mm, min_radius, job.pad)
    x, y = (length, width) if template.fibre_axis == "length" else (width, length)
    room_x = machine.bed_x_mm - 2 * job.bed_margin_mm
    room_y = machine.bed_y_mm - 2 * job.bed_margin_mm
    if x + 2 * pad > room_x or y + 2 * pad > room_y:
        raise ValueError(
            f"{template.id} at {t:g} mm is {x:g} x {y:g} mm ({x + 2 * pad:g} x {y + 2 * pad:g} mm with the "
            f"{pad:g} mm fibre pad); the {machine.bed_x_mm:g} x {machine.bed_y_mm:g} mm bed has "
            f"{room_x:g} x {room_y:g} mm inside its {job.bed_margin_mm:g} mm margin. It does not fit.")
    padded = _outline(template.outline, x, y, (0.0, 0.0), pad)
    if not zigzag_fits(padded, level.track_gap_mm, min_radius):
        raise ValueError(
            f"{template.id} at {t:g} mm is {x:g} x {y:g} mm: too narrow for the zigzag's U-turns at the "
            f"{min_radius:g} mm min bend radius, so the slicer would fill it with a spiral and the fibre would "
            f"not run along the layup. Use a thicker specimen or a smaller Min Bend Radius.")
    layup = tuple(level.layup) if level.layup else tuple(template.default_layup)
    centre = (machine.bed_x_mm / 2.0, machine.bed_y_mm / 2.0)
    return SpecimenPlan(template, level, length, width, x, y, pad, layers, layup, centre, tuple(warnings))


def specimen_config(plan: SpecimenPlan, job: SpecimenJob, base: ProcessConfig) -> ProcessConfig:
    """`base` (the material, speeds and G-code settings in use) with every
    part setting replaced by the specimen's."""
    gx, gy = plan.x_mm + 2 * plan.pad_mm, plan.y_mm + 2 * plan.pad_mm
    shape = "Circle" if plan.template.outline == "disc" else "Square/Rectangle"
    geometry = GeometryConfig(shape=shape, width_mm=gx, height_mm=gy, include_boundary=False,
                              start_x_mm=plan.centre[0] - gx / 2.0, start_y_mm=plan.centre[1] - gy / 2.0)
    part = dict(
        geometry=geometry, layers=plan.layers, layup_deg=plan.layup, layup_text=None,
        infill_type=ORIENTED_SERPENTINE, fill_solid=True, track_gap_mm=plan.level.track_gap_mm,
        layer_height_mm=job.layer_height_mm, first_layer_solid=False, first_layer_infill=None,
        first_layer_min_coverage=0.0, solid_bottom_layers=0, solid_top_layers=0, zigzag_respect_radius=False,
        fill_centre=False, strict_bend_radius=False, fill_pockets=False, edge_rings=0, wrap_holes=False,
        seam_stagger_deg=0.0, load_angle_deg=0.0, height_ranges=(), hold_points=(), brim_rings=0,
        adaptive_layers=False)
    return ProcessConfig.model_validate({**base.model_dump(), **part})


# --- Measurements -----------------------------------------------------------------

def _outline(kind, x, y, centre, grow=0.0):
    """A specimen's outline (grown by `grow` per side) at `centre`: a
    rectangle x by y, or a disc of diameter x."""
    cx, cy = centre
    if kind == "disc":
        return Point(cx, cy).buffer(x / 2.0 + grow, 64)
    return box(cx - x / 2 - grow, cy - y / 2 - grow, cx + x / 2 + grow, cy + y / 2 + grow)


def _xy(trajectory):
    return np.array([(p["x"], p["y"]) for p in trajectory], dtype=np.float64)


def tight_turns(trajectory, min_radius, merge_mm):
    """Turns tighter than `min_radius`, judged as the validator's curvature
    audit judges them (validation.py: sub-0.05 mm slivers dropped,
    `local_bend_radii`, 2 % slack, layer climbs left out). Tight points
    closer than `merge_mm` make one turn (a zigzag U-turn bends at both ends
    of its step). Returns a list of (trajectory indices, smallest radius)
    per turn."""
    if len(trajectory) < 3 or min_radius <= 0:
        return []
    keep, lx, ly = [0], trajectory[0]["x"], trajectory[0]["y"]
    for k in range(1, len(trajectory)):
        p = trajectory[k]
        if math.hypot(p["x"] - lx, p["y"] - ly) > 0.05:
            keep.append(k)
            lx, ly = p["x"], p["y"]
    if len(keep) < 3:
        return []
    pts = _xy([trajectory[k] for k in keep])
    radii = local_bend_radii(pts)
    climb = np.array([bool(trajectory[k].get("is_transition")) for k in keep[1:-1]], dtype=bool)
    tight = np.nonzero((radii < float(min_radius) * 0.98) & ~climb)[0]
    turns = []
    for i in tight:
        k, r = keep[i + 1], float(radii[i])
        if turns:
            last = trajectory[turns[-1][0][-1]]
            if math.hypot(trajectory[k]["x"] - last["x"], trajectory[k]["y"] - last["y"]) <= merge_mm:
                turns[-1][0].append(k)
                turns[-1][1] = min(turns[-1][1], r)
                continue
        turns.append([[k], r])
    return [(idx, r) for idx, r in turns]


def specimen_row(plan: SpecimenPlan, job: SpecimenJob, result: SliceResult, trace: str, slot: int = 1,
                 turns=None, role: str = "test") -> dict:
    """The CSV row of one specimen (plan section 9). `turns`: the whole
    stroke's `tight_turns` (computed when None); only those in this
    specimen's slot count."""
    cfg = result.config
    tr = result.trajectory
    sx, sy = result.bed_shift
    cx, cy = plan.centre[0] + sx, plan.centre[1] + sy
    outline = _outline(plan.template.outline, plan.x_mm, plan.y_mm, (cx, cy))
    xy = _xy(tr)
    seg = np.linalg.norm(xy[1:] - xy[:-1], axis=1)
    mid = 0.5 * (xy[1:] + xy[:-1])
    bridge = np.array([bool(p.get("is_bridge")) for p in tr[1:]], dtype=bool)
    inside = shapely.contains_xy(outline.buffer(cfg.track_gap_mm), mid[:, 0], mid[:, 1]) & ~bridge
    yarn_mm = float(seg[inside].sum())
    if turns is None:
        turns = tight_turns(tr, cfg.min_radius_mm, 2.0 * cfg.track_gap_mm)
    slot_box = _outline(plan.template.outline, plan.x_mm, plan.y_mm, (cx, cy), plan.pad_mm + cfg.track_gap_mm)
    turns = [(idx, r) for idx, r in turns if shapely.contains_xy(slot_box, *xy[idx[0]])]
    runs = [idx for idx, _r in turns]
    smallest = min((r for _i, r in turns), default=None)
    t = job.thickness_mm
    vf = ""
    if job.fibre_tex and job.fibre_density_g_cm3:
        fibre_area = (job.fibre_tex * 1e-6) / (job.fibre_density_g_cm3 * 1e-3)   # (g/mm) / (g/mm^3) = mm^2
        vf = f"{yarn_mm * fibre_area / (plan.x_mm * plan.y_mm * t):.4f}"
    env = {"t": t, "gap": cfg.track_gap_mm}
    zone = plan.template.gauge_zone.region(plan.length_mm, plan.width_mm, env)
    violations = 0
    if zone is not None and runs:
        if plan.template.fibre_axis == "width":          # the zone's x runs along the length
            zone = rotate(zone, 90, origin=(0, 0))
        zone = translate(zone, cx, cy)
        for run in runs:
            pts = xy[run]
            if shapely.contains_xy(zone, pts[:, 0], pts[:, 1]).any():
                violations += 1
    span = plan.template.span(t)
    return {
        "trace_id": trace, "role": role, "template": plan.template.id, "standard": plan.template.standard,
        "level": plan.level.code, "slot": slot, "centre_x_mm": round(cx, 2), "centre_y_mm": round(cy, 2),
        "length_mm": round(plan.length_mm, 2), "width_mm": round(plan.width_mm, 2), "thickness_mm": t,
        "span_mm": "" if span is None else round(span, 2), "layers": plan.layers,
        "layer_height_mm": job.layer_height_mm, "layup": "/".join(f"{a:g}" for a in plan.layup),
        "track_gap_mm": cfg.track_gap_mm, "pad_mm": round(plan.pad_mm, 3), "yarn_m": round(yarn_mm / 1000.0, 4),
        "vf_nominal": vf, "tight_turns": len(runs),
        "smallest_radius_mm": "" if smallest is None else round(smallest, 3), "gauge_violations": violations,
        "coverage_min": round(_coverage_min(tr, outline, inside, cfg.track_gap_mm), 3),
    }


def _coverage_min(trajectory, outline, inside, gap):
    """Smallest share, over the layers, of the nominal outline covered by
    the tows laid in it (each segment `inside` widened to the track gap)."""
    worst = 1.0
    layers = np.array([p["layer"] for p in trajectory[1:]])
    xy = _xy(trajectory)
    for lay in np.unique(layers):
        k = np.nonzero(inside & (layers == lay))[0]
        if len(k) == 0:
            return 0.0
        tows = shapely.union_all(shapely.buffer(shapely.linestrings(np.stack([xy[k], xy[k + 1]], axis=1)),
                                                gap / 2.0, cap_style="flat"))
        worst = min(worst, tows.intersection(outline).area / outline.area)
    return worst


LOW_COVERAGE = 0.85      # report and sweep flag a specimen whose worst layer covers less of its outline


CSV_COLUMNS = ("trace_id", "role", "template", "standard", "level", "slot", "centre_x_mm", "centre_y_mm", "length_mm",
               "width_mm", "thickness_mm", "span_mm", "layers", "layer_height_mm", "layup", "track_gap_mm",
               "pad_mm", "yarn_m", "vf_nominal", "tight_turns", "smallest_radius_mm", "gauge_violations",
               "coverage_min")


def rows_to_csv(rows) -> str:
    buf = io.StringIO()
    w = csv.DictWriter(buf, fieldnames=CSV_COLUMNS, lineterminator="\n")
    w.writeheader()
    w.writerows(rows)
    return buf.getvalue()


def _header(plan: SpecimenPlan, job: SpecimenJob, name: str, trace: str) -> str:
    t = plan.template
    lines = [f"SPECIMEN JOB {name}", f"SPECIMEN {trace} ({t.title})", f"STANDARD {t.standard}",
             f"EDITION CHECKED {t.edition_checked}",
             f"NOMINAL {plan.x_mm:g} x {plan.y_mm:g} x {job.thickness_mm:g} mm (X x Y x t); fibre pad "
             f"{plan.pad_mm:g} mm per side; 0 deg along X"]
    lines += [f"NOTE {n}" for n in t.notes] + [f"WARNING {w}" for w in plan.warnings]
    return "".join(f"; {line}\n" for line in lines)


def _single(job, template, level, base, machine, date):
    """One specimen: a padded Square/Rectangle part (step S1)."""
    plan = plan_specimen(template, job, level, base.min_radius_mm, machine)
    result = slice_part(specimen_config(plan, job, base), machine)
    name = JobName(job.project, date, template.id, ((level.code, level.track_gap_mm),), job.thickness_mm,
                   job.layer_height_mm, plan.layup, 1)
    trace = trace_id(job.project, level.code, template.test, 1)
    result.gcode = _header(plan, job, str(name), trace) + result.gcode
    rows = [specimen_row(plan, job, result, trace)]
    return SpecimenFile(name, plan, result, rows, report=_report(job, plan, result, rows, [], str(name)))


def _bed_layout(job, template, levels, base, machine):
    """Plans, slots, trace IDs and roles of a bed, before any slicing:
    (plan per level code, plans per level, slots, plan per slot, traces,
    roles). ValueError (plain language) when it cannot be laid out."""
    by_code = {lv.code: plan_specimen(template, job, lv, base.min_radius_mm, machine) for lv in levels}
    plans0 = list(by_code.values())
    if len({p.layup for p in plans0}) > 1:
        raise ValueError("Levels on one bed must share a layup (it cannot change from specimen to specimen); "
                         "print them as separate jobs (mix_levels off).")
    n = job.count_per_level + job.spare_per_level
    size_x = max(p.x_mm + 2 * p.pad_mm for p in plans0)
    size_y = max(p.y_mm + 2 * p.pad_mm for p in plans0)
    slots = layout(list(by_code), n, size_x, size_y, job.gap_between_mm, machine.bed_x_mm, machine.bed_y_mm,
                   job.bed_margin_mm, job.randomise, job.seed)
    plans = [replace(by_code[s.level], centre=s.centre) for s in slots]
    number, traces, roles = dict.fromkeys(by_code, 0), [], []
    for s in slots:
        number[s.level] += 1
        traces.append(trace_id(job.project, s.level, template.test, number[s.level]))
        roles.append("spare" if number[s.level] > job.count_per_level else "test")
    return by_code, plans0, slots, plans, traces, roles


def preview_job(job: SpecimenJob, base: ProcessConfig | None = None, machine: MachineProfile = SPECIMEN_MACHINE,
                root=None) -> list[tuple[str, str, int]]:
    """What a job will print, without slicing: one (file stem, bed map SVG,
    specimen count) per file. Fast enough to redraw on every change; raises
    ValueError (plain language) as make_specimen_job would."""
    base = base or ProcessConfig()
    template = get_template(job.template_id, root)
    date = job.date or dt.date.today()
    if job.mix_levels and len(job.levels) > 1:
        groups = [tuple(job.levels)]
    else:
        groups = [(lv,) for lv in job.levels]
    out = []
    single = job.count_per_level == 1 and not job.spare_per_level and len(groups[0]) == 1
    for levels in groups:
        if single:
            plan = plan_specimen(template, job, levels[0], base.min_radius_mm, machine)
            plans, traces, roles = [plan], [trace_id(job.project, levels[0].code, template.test, 1)], ["test"]
            plans0 = [plan]
        else:
            _c, plans0, _s, plans, traces, roles = _bed_layout(job, template, levels, base, machine)
        name = JobName(job.project, date, template.id, tuple((p.level.code, p.level.track_gap_mm) for p in plans0),
                       job.thickness_mm, job.layer_height_mm, plans0[0].layup, len(plans))
        rows = [{"trace_id": t, "role": r} for t, r in zip(traces, roles, strict=True)]
        out.append((str(name), bed_map_svg(machine, plans, rows, str(name)), len(plans)))
    return out


def fitting_job(job: SpecimenJob, base: ProcessConfig | None = None, machine: MachineProfile = SPECIMEN_MACHINE,
                root=None) -> SpecimenJob | None:
    """`job` with as many specimens per level as the bed holds (spares kept
    while there is room for one test specimen besides them), or None when
    not even one fits. A job that fits comes back as it is; other errors
    (not about the bed's size) are raised as preview_job raises them."""
    current = job
    while True:
        try:
            preview_job(current, base, machine, root)
            return current
        except DoesNotFit as exc:
            per_bed = len(current.levels) if current.mix_levels and len(current.levels) > 1 else 1
            now = current.count_per_level + current.spare_per_level
            per_level = min(exc.fits // per_bed, now - 1)      # always fewer: the loop ends
            if per_level < 1:
                return None
            spares = min(current.spare_per_level, per_level - 1)
            current = current.model_copy(update={"count_per_level": per_level - spares, "spare_per_level": spares})


def _bed(job, template, levels, base, machine, date):
    """A bed of specimens in one stroke (steps S2, S3): the padded outlines
    as separate boxes of an STL, sliced with Print All Islands, so the
    stroke runs specimen to specimen over flagged bridges. With several
    levels each box is filled at its level's track gap
    (`geometry.island_track_gaps`) and the levels are shuffled over the
    slots with the seed."""
    try:
        import trimesh
    except ImportError as exc:                       # the "stl" extra
        raise ValueError("A bed of specimens needs trimesh (pip install trimesh).") from exc
    by_code, plans0, slots, plans, traces, roles = _bed_layout(job, template, levels, base, machine)
    n = job.count_per_level + job.spare_per_level
    height = plans0[0].layers * job.layer_height_mm
    boxes = []
    for p in plans:
        if p.template.outline == "disc":
            b = trimesh.creation.cylinder(radius=p.x_mm / 2 + p.pad_mm, height=height, sections=96)
        else:
            b = trimesh.creation.box(extents=(p.x_mm + 2 * p.pad_mm, p.y_mm + 2 * p.pad_mm, height))
        b.apply_translation((p.centre[0], p.centre[1], height / 2.0))
        boxes.append(b)
    widest = max(plans0, key=lambda p: p.level.track_gap_mm)
    cfg = specimen_config(widest, job, base)
    gaps = tuple((p.centre[0], p.centre[1], p.level.track_gap_mm) for p in plans) if len(by_code) > 1 else ()
    with tempfile.TemporaryDirectory() as folder:
        stl = Path(folder) / "specimen_bed.stl"
        trimesh.util.concatenate(boxes).export(stl)
        geometry = GeometryConfig(shape="STL Import", stl_path=str(stl), stl_islands="all", island_track_gaps=gaps)
        result = slice_part(ProcessConfig.model_validate({**cfg.model_dump(), "geometry": geometry}), machine)
    if any(abs(v) > 1e-6 for v in result.bed_shift):
        raise ValueError("The slicer moved the bed to fit it; the layout would no longer match the bed map. "
                         "Use fewer specimens or a larger bed margin.")
    _mark_starts(result, plans, traces)
    tr = result.trajectory
    turns = tight_turns(tr, result.config.min_radius_mm, 2.0 * min(p.level.track_gap_mm for p in plans0))
    rows = [_with_gap(specimen_row(p, job, result, t, s.index, turns, role), p)
            for p, s, t, role in zip(plans, slots, traces, roles, strict=True)]
    name = JobName(job.project, date, template.id, tuple((c, p.level.track_gap_mm) for c, p in by_code.items()),
                   job.thickness_mm, job.layer_height_mm, plans0[0].layup, n * len(by_code))
    result.gcode = _bed_header(plans0[0], job, str(name), traces, roles) + result.gcode
    return SpecimenFile(name, plans0[0], result, rows, svg=bed_map_svg(machine, plans, rows, str(name)),
                        report=_report(job, plans0, result, rows, slots, str(name)))


def _with_gap(row, plan):
    """A row of a mixed bed carries its own level's gap, not the part's."""
    row["track_gap_mm"] = plan.level.track_gap_mm
    return row


def _mark_starts(result, plans, traces):
    """Comment each specimen's first point on the first layer ('; SPECIMEN
    ML01-L-B3 START') and write the G-code again."""
    tr = result.trajectory
    xy = _xy(tr)
    first_layer = min(p["layer"] for p in tr)
    for plan, trace in zip(plans, traces, strict=True):
        cx, cy = plan.centre
        hx, hy = plan.x_mm / 2 + plan.pad_mm, plan.y_mm / 2 + plan.pad_mm
        for k, p in enumerate(tr):
            if (p["layer"] == first_layer and not p.get("is_bridge") and not p.get("is_anchor")
                    and abs(xy[k, 0] - cx) <= hx and abs(xy[k, 1] - cy) <= hy):
                p["comment"] = f"SPECIMEN {trace} START" + (f"; {p['comment']}" if p.get("comment") else "")
                break
    result.gcode = compile_gcode(tr, result.config)


def _bed_header(plan, job, name, traces, roles):
    t = plan.template
    spares = [tr for tr, r in zip(traces, roles, strict=True) if r == "spare"]
    lines = [f"SPECIMEN JOB {name}",
             f"SPECIMENS {traces[0]} to {traces[-1]} ({len(traces)}, {len(spares)} spare) - {t.title}",
             f"STANDARD {t.standard}", f"EDITION CHECKED {t.edition_checked}",
             f"NOMINAL {plan.x_mm:g} x {plan.y_mm:g} x {job.thickness_mm:g} mm each (X x Y x t); fibre pad "
             f"{plan.pad_mm:g} mm per side; 0 deg along X; gap {job.gap_between_mm:g} mm; seed {job.seed}"]
    lines += [f"NOTE {n}" for n in t.notes] + [f"WARNING {w}" for w in plan.warnings]
    return "".join(f"; {line}\n" for line in lines)


# The printed bed map's line colours (a viewer may swap them for its theme's).
MAP_LINE, MAP_GUIDE = "#000", "#888"


def bed_map_svg(machine: MachineProfile, plans, rows, title: str) -> str:
    """The bed seen from above, 1:1 in mm (print at 100 %): each specimen's
    nominal outline, padded slot and ID, the front edge at the bottom."""
    bx, by = machine.bed_x_mm, machine.bed_y_mm
    out = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{bx:g}mm" height="{by + 12:g}mm" '
           f'viewBox="0 -12 {bx:g} {by + 12:g}" font-family="Arial, sans-serif">',
           f'<title>{escape(title)}</title>',
           f'<text x="2" y="-6" font-size="3.2">{escape(title)}</text>',
           f'<text x="2" y="-2" font-size="2.4">Bed {bx:g} x {by:g} mm seen from above; front edge at the '
           f'bottom; solid = nominal specimen, dashed = slot with fibre pad.</text>',
           f'<rect x="0" y="0" width="{bx:g}" height="{by:g}" fill="none" stroke="{MAP_LINE}" stroke-width="0.4"/>']
    for plan, row in zip(plans, rows, strict=True):
        cx, cy = plan.centre
        y = by - cy                                     # SVG y runs down; the bed's front is y = 0
        px, py = plan.x_mm / 2 + plan.pad_mm, plan.y_mm / 2 + plan.pad_mm
        if plan.template.outline == "disc":
            out.append(f'<circle cx="{cx:.2f}" cy="{y:.2f}" r="{px:.2f}" fill="none" stroke="{MAP_GUIDE}" '
                       f'stroke-width="0.25" stroke-dasharray="1 1"/>')
            out.append(f'<circle cx="{cx:.2f}" cy="{y:.2f}" r="{plan.x_mm / 2:.2f}" fill="none" stroke="{MAP_LINE}" '
                       f'stroke-width="0.35"/>')
        else:
            out.append(f'<rect x="{cx - px:.2f}" y="{y - py:.2f}" width="{2 * px:.2f}" height="{2 * py:.2f}" '
                       f'fill="none" stroke="{MAP_GUIDE}" stroke-width="0.25" stroke-dasharray="1 1"/>')
            out.append(f'<rect x="{cx - plan.x_mm / 2:.2f}" y="{y - plan.y_mm / 2:.2f}" width="{plan.x_mm:.2f}" '
                       f'height="{plan.y_mm:.2f}" fill="none" stroke="{MAP_LINE}" stroke-width="0.35"/>')
        size = max(1.6, min(4.0, plan.y_mm * 0.3))
        label = escape(specimen_label(row))
        out.append(f'<text x="{cx:.2f}" y="{y + size * 0.35:.2f}" font-size="{size:.2f}" '
                   f'text-anchor="middle">{label}</text>')
    out.append("</svg>")
    return "\n".join(out) + "\n"


def specimen_label(row) -> str:
    """Short ID for the part (H-B3), from the row's trace ID; '(spare)' added."""
    text = row["trace_id"].split("-", 1)[1]
    return text + (" (spare)" if row.get("role") == "spare" else "")


def _report(job, plan, result, rows, slots, name) -> str:
    """Plain-language report of a job (plan section 9). `plan`: one plan, or
    one per level of a mixed bed."""
    plans = plan if isinstance(plan, list) else [plan]
    plan = plans[0]
    t = plan.template
    gaps = ", ".join(f"{p.level.code} {p.level.track_gap_mm:g} mm" for p in plans)
    pads = ", ".join(f"{p.level.code} {p.pad_mm:g} mm" for p in plans)
    tr = result.trajectory
    xy = _xy(tr)
    seg = np.linalg.norm(xy[1:] - xy[:-1], axis=1)
    bridge = np.array([bool(p.get("is_bridge")) for p in tr[1:]], dtype=bool)
    total, bridged = float(seg.sum()) / 1000, float(seg[bridge].sum()) / 1000
    in_specimens = sum(r["yarn_m"] for r in rows)
    lines = [
        f"Specimen job {name}", "",
        f"Template   {t.id}: {t.title}", f"Standard   {t.standard} (edition checked: {t.edition_checked})",
        f"Specimens  {len(rows)} x {plan.x_mm:g} x {plan.y_mm:g} x {job.thickness_mm:g} mm, "
        f"{sum(r['role'] == 'spare' for r in rows)} spare",
        f"Layers     {plan.layers} x {job.layer_height_mm:g} mm, layup {'/'.join(f'{a:g}' for a in plan.layup)}, "
        f"track gap {gaps}, min bend radius {result.config.min_radius_mm:g} mm",
        f"Fibre pad  {pads} per side, '{job.pad}' (the outline handed to the slicer is that much larger)",
    ]
    if slots:
        mixed = len(plans) > 1
        lines.append(f"Layout     {len(slots)} slots, {job.gap_between_mm:g} mm apart, bed margin "
                     f"{job.bed_margin_mm:g} mm, seed {job.seed}; "
                     + (f"levels {' and '.join(p.level.code for p in plans)} shuffled over the slots"
                        if mixed and job.randomise else "levels in slot order" if mixed
                        else "one fibre level per job"))
    lines += ["", f"Yarn       {total:.2f} m in all: {in_specimens:.2f} m inside the specimens, "
                  f"{bridged:.2f} m of bridges between them (trim after cure), "
                  f"{max(total - in_specimens - bridged, 0.0):.2f} m elsewhere (start anchor, routes round "
                  f"the slots, layer climbs)",
              f"Check      {result.validation['status']}"]
    lines += [f"  - {m}" for m in result.validation["messages"]]
    worst = sum(r["gauge_violations"] for r in rows)
    lines += ["", f"Turns under the min bend radius: {sum(r['tight_turns'] for r in rows)} in the specimens, "
                  f"{worst} inside a gauge zone" + (" (look at those specimens' rows)" if worst else "")]
    cov = min(r["coverage_min"] for r in rows)
    lines.append(f"Coverage   the worst layer of any specimen covers {cov * 100:.0f} % of its outline"
                 + ("" if cov >= LOW_COVERAGE else
                    f" - LOW: below {LOW_COVERAGE * 100:.0f} % the specimen is not a solid laminate; it is too "
                    f"small for the serpentine at this min bend radius and gap"))
    lines.append("")
    lines += [f"NOTE {n}" for n in t.notes] + [f"WARNING {w}" for w in plan.warnings]
    return "\n".join(lines).rstrip() + "\n"


def _file_groups(job: SpecimenJob) -> list[tuple[LevelSpec, ...]]:
    """The levels in each file make_specimen_job writes: all on one bed when
    mixed, else one file per level."""
    if job.mix_levels and len(job.levels) > 1:
        return [tuple(job.levels)]
    return [(level,) for level in job.levels]


def file_levels(job: SpecimenJob) -> list[str]:
    """The level codes of each file the job writes, in order ("L", "H", or
    "L+H" for a mixed bed): what `progress` reports."""
    return ["+".join(lv.code for lv in levels) for levels in _file_groups(job)]


def make_specimen_job(job: SpecimenJob, base: ProcessConfig | None = None,
                      machine: MachineProfile = SPECIMEN_MACHINE, root=None, progress=None) -> list[SpecimenFile]:
    """One job file per level: a single specimen (S1) or, with more than one
    per level or spares, a bed of them in one stroke (S2). `base` gives the
    material, speeds and G-code settings (defaults when None); `root`, the
    user template folder. `progress(index, total, levels, file)`, when
    given, is called as each file starts (file None) and ends (the
    SpecimenFile); `levels` is the file's level codes joined by "+"."""
    base = base or ProcessConfig()
    template = get_template(job.template_id, root)
    date = job.date or dt.date.today()
    groups, single = _file_groups(job), job.count_per_level == 1 and not job.spare_per_level
    files = []
    for i, levels in enumerate(groups):
        codes = "+".join(lv.code for lv in levels)
        if progress:
            progress(i, len(groups), codes, None)
        if single and len(levels) == 1:
            f = _single(job, template, levels[0], base, machine, date)
        else:
            f = _bed(job, template, levels, base, machine, date)
        files.append(f)
        if progress:
            progress(i, len(groups), codes, f)
    return files


__all__ = ["CSV_COLUMNS", "SPECIMEN_MACHINE", "LevelSpec", "SpecimenFile", "SpecimenJob", "SpecimenPlan",
           "bed_map_svg", "file_levels", "make_specimen_job", "preview_job", "plan_specimen", "rows_to_csv", "serpentine_pad",
           "specimen_config", "specimen_label", "specimen_row", "tight_turns"]
