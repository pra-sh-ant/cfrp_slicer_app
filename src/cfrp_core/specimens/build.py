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
from dataclasses import dataclass, field

import numpy as np
import shapely
from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator
from shapely.affinity import rotate, translate
from shapely.geometry import box

from ..config import ORIENTED_SERPENTINE, GeometryConfig, ProcessConfig
from ..geometry._common import local_bend_radii
from ..machine import MachineProfile
from ..pipeline import SliceResult, slice_part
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


def serpentine_pad(track_gap: float, min_radius: float) -> float:
    """Per-side growth of a specimen outline so Oriented Serpentine's fibre
    lands on the nominal outline (to within +-gap/2): the serpentine keeps
    its line ends max(r_min, gap) inside, the outermost tow edge then sits a
    gap/2 nearer the outline (plan section 4)."""
    return max(float(min_radius), float(track_gap)) - float(track_gap) / 2.0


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

    @property
    def stem(self) -> str:
        return str(self.name)


def plan_specimen(template: SpecimenTemplate, job: SpecimenJob, level: LevelSpec, min_radius: float,
                  machine: MachineProfile = SPECIMEN_MACHINE) -> SpecimenPlan:
    """Sizes and placement of one specimen, or ValueError (plain language)
    when it cannot be printed on this bed."""
    if template.outline != "rect":
        raise ValueError(f"{template.id}: disc specimens are not built yet (rectangles only for now).")
    t, h = job.thickness_mm, job.layer_height_mm
    length, width = template.size(t)
    layers = round(t / h)
    if layers < 1:
        raise ValueError(f"A {t:g} mm specimen at {h:g} mm layers has no layer; lower the layer height.")
    warnings = list(template.warnings(t))
    if abs(layers * h - t) > 0.05 * t:
        warnings.append(f"{layers} layers of {h:g} mm make {layers * h:g} mm, not {t:g} mm.")
    pad = serpentine_pad(level.track_gap_mm, min_radius)
    x, y = (length, width) if template.fibre_axis == "length" else (width, length)
    room_x = machine.bed_x_mm - 2 * job.bed_margin_mm
    room_y = machine.bed_y_mm - 2 * job.bed_margin_mm
    if x + 2 * pad > room_x or y + 2 * pad > room_y:
        raise ValueError(
            f"{template.id} at {t:g} mm is {x:g} x {y:g} mm ({x + 2 * pad:g} x {y + 2 * pad:g} mm with the "
            f"{pad:g} mm fibre pad); the {machine.bed_x_mm:g} x {machine.bed_y_mm:g} mm bed has "
            f"{room_x:g} x {room_y:g} mm inside its {job.bed_margin_mm:g} mm margin. It does not fit.")
    layup = tuple(level.layup) if level.layup else tuple(template.default_layup)
    centre = (machine.bed_x_mm / 2.0, machine.bed_y_mm / 2.0)
    return SpecimenPlan(template, level, length, width, x, y, pad, layers, layup, centre, tuple(warnings))


def specimen_config(plan: SpecimenPlan, job: SpecimenJob, base: ProcessConfig) -> ProcessConfig:
    """`base` (the material, speeds and G-code settings in use) with every
    part setting replaced by the specimen's."""
    gx, gy = plan.x_mm + 2 * plan.pad_mm, plan.y_mm + 2 * plan.pad_mm
    geometry = GeometryConfig(shape="Square/Rectangle", width_mm=gx, height_mm=gy, include_boundary=False,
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

def _xy(trajectory):
    return np.array([(p["x"], p["y"]) for p in trajectory], dtype=np.float64)


def tight_turns(trajectory, min_radius, merge_mm):
    """Turns tighter than `min_radius`, judged as the validator's curvature
    audit judges them (validation.py: sub-0.05 mm slivers dropped,
    `local_bend_radii`, 2 % slack, layer climbs left out). Tight points
    closer than `merge_mm` make one turn (a zigzag U-turn bends at both ends
    of its step). Returns (turns as lists of trajectory indices, smallest
    radius or None)."""
    if len(trajectory) < 3 or min_radius <= 0:
        return [], None
    keep, lx, ly = [0], trajectory[0]["x"], trajectory[0]["y"]
    for k in range(1, len(trajectory)):
        p = trajectory[k]
        if math.hypot(p["x"] - lx, p["y"] - ly) > 0.05:
            keep.append(k)
            lx, ly = p["x"], p["y"]
    if len(keep) < 3:
        return [], None
    pts = _xy([trajectory[k] for k in keep])
    radii = local_bend_radii(pts)
    climb = np.array([bool(trajectory[k].get("is_transition")) for k in keep[1:-1]], dtype=bool)
    tight = (radii < float(min_radius) * 0.98) & ~climb
    idx = [keep[i + 1] for i in np.nonzero(tight)[0]]
    if not idx:
        return [], None
    turns = [[idx[0]]]
    for i in idx[1:]:
        last = trajectory[turns[-1][-1]]
        if math.hypot(trajectory[i]["x"] - last["x"], trajectory[i]["y"] - last["y"]) <= merge_mm:
            turns[-1].append(i)
        else:
            turns.append([i])
    return turns, float(radii[tight].min())


def specimen_row(plan: SpecimenPlan, job: SpecimenJob, result: SliceResult, trace: str, slot: int = 1) -> dict:
    """The CSV row of one specimen (plan section 9)."""
    cfg = result.config
    tr = result.trajectory
    sx, sy = result.bed_shift
    cx, cy = plan.centre[0] + sx, plan.centre[1] + sy
    outline = box(cx - plan.x_mm / 2, cy - plan.y_mm / 2, cx + plan.x_mm / 2, cy + plan.y_mm / 2)
    xy = _xy(tr)
    seg = np.linalg.norm(xy[1:] - xy[:-1], axis=1)
    mid = 0.5 * (xy[1:] + xy[:-1])
    bridge = np.array([bool(p.get("is_bridge")) for p in tr[1:]], dtype=bool)
    inside = shapely.contains_xy(outline.buffer(cfg.track_gap_mm), mid[:, 0], mid[:, 1]) & ~bridge
    yarn_mm = float(seg[inside].sum())
    t = job.thickness_mm
    vf = ""
    if job.fibre_tex and job.fibre_density_g_cm3:
        fibre_area = (job.fibre_tex * 1e-6) / (job.fibre_density_g_cm3 * 1e-3)   # (g/mm) / (g/mm^3) = mm^2
        vf = f"{yarn_mm * fibre_area / (plan.x_mm * plan.y_mm * t):.4f}"
    runs, smallest = tight_turns(tr, cfg.min_radius_mm, 2.0 * cfg.track_gap_mm)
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
        "trace_id": trace, "template": plan.template.id, "standard": plan.template.standard,
        "level": plan.level.code, "slot": slot, "centre_x_mm": round(cx, 2), "centre_y_mm": round(cy, 2),
        "length_mm": round(plan.length_mm, 2), "width_mm": round(plan.width_mm, 2), "thickness_mm": t,
        "span_mm": "" if span is None else round(span, 2), "layers": plan.layers,
        "layer_height_mm": job.layer_height_mm, "layup": "/".join(f"{a:g}" for a in plan.layup),
        "track_gap_mm": cfg.track_gap_mm, "pad_mm": round(plan.pad_mm, 3), "yarn_m": round(yarn_mm / 1000.0, 4),
        "vf_nominal": vf, "tight_turns": len(runs),
        "smallest_radius_mm": "" if smallest is None else round(smallest, 3), "gauge_violations": violations,
    }


CSV_COLUMNS = ("trace_id", "template", "standard", "level", "slot", "centre_x_mm", "centre_y_mm", "length_mm",
               "width_mm", "thickness_mm", "span_mm", "layers", "layer_height_mm", "layup", "track_gap_mm",
               "pad_mm", "yarn_m", "vf_nominal", "tight_turns", "smallest_radius_mm", "gauge_violations")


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


def make_specimen_job(job: SpecimenJob, base: ProcessConfig | None = None,
                      machine: MachineProfile = SPECIMEN_MACHINE, root=None) -> list[SpecimenFile]:
    """S1: one G-code file per level, one specimen each. `base` gives the
    material, speeds and G-code settings (defaults when None); `root`, the
    user template folder."""
    if job.count_per_level != 1 or job.spare_per_level:
        raise ValueError("Beds of several specimens in one stroke are not built yet: set one specimen per "
                         "level, or use tools/make_specimen_bed_stl.py (docs/PLAN_SPECIMEN_LIBRARY.md, "
                         "section 13).")
    base = base or ProcessConfig()
    template = get_template(job.template_id, root)
    date = job.date or dt.date.today()
    files = []
    for level in job.levels:
        plan = plan_specimen(template, job, level, base.min_radius_mm, machine)
        cfg = specimen_config(plan, job, base)
        result = slice_part(cfg, machine)
        name = JobName(job.project, date, template.id, ((level.code, level.track_gap_mm),), job.thickness_mm,
                       job.layer_height_mm, plan.layup, 1)
        trace = trace_id(job.project, level.code, template.test, 1)
        result.gcode = _header(plan, job, str(name), trace) + result.gcode
        files.append(SpecimenFile(name, plan, result, [specimen_row(plan, job, result, trace)]))
    return files


__all__ = ["CSV_COLUMNS", "SPECIMEN_MACHINE", "LevelSpec", "SpecimenFile", "SpecimenJob", "SpecimenPlan",
           "make_specimen_job", "plan_specimen", "rows_to_csv", "serpentine_pad", "specimen_config",
           "specimen_row", "tight_turns"]
