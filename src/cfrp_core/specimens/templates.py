"""Specimen templates: a test standard's specimen as data (size, or size
rules in terms of the thickness t; default layup; the gauge zone where the
fibre must run straight). Bundled templates live in `specimens/data/`, the
user's own in `~/.cfrp_slicer/specimens/<id>.json` (or
`$CFRP_SPECIMEN_DIR`). A user template may not reuse a bundled id."""
from __future__ import annotations

import json
import math
import os
import re
from importlib import resources
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, field_validator, model_validator
from shapely.geometry import Point, box

from .sizes import check_rule, evaluate

_ID = re.compile(r"^[A-Za-z0-9]+(-[A-Za-z0-9]+)*$")
TESTS = ("flexure", "short_beam", "tensile", "dielectric", "water", "custom")


class _Frozen(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")


def _dim(mm, rule, env, label):
    """A fixed size or a rule's value; None when neither is set."""
    if mm is not None:
        return float(mm)
    if rule is not None:
        v = evaluate(rule, env)
        if not math.isfinite(v) or v <= 0:
            raise ValueError(f"{label} comes out at {v:g} mm; check the rule {rule!r}.")
        return v
    return None


def _one_of(mm, rule, label, required):
    if mm is not None and rule is not None:
        raise ValueError(f"{label}: give a size or a rule, not both.")
    if required and mm is None and rule is None:
        raise ValueError(f"{label}: give a size or a rule.")
    if mm is not None and not (math.isfinite(mm) and mm > 0):
        raise ValueError(f"{label} must be above 0 mm.")
    if rule is not None:
        check_rule(rule)


class GaugeZone(_Frozen):
    """Where turns tighter than r_min are an error: a centred rectangle
    (length along the specimen's length; None = the whole length or width)
    or a centred disc. `turn_band_rule`: inside the rectangle, a band this
    wide along each long edge where turns are accepted (90 degree plies turn
    there), e.g. "gap"."""

    kind: Literal["none", "rect", "disc"] = "none"
    length_mm: float | None = None
    length_rule: str | None = None
    width_mm: float | None = None
    width_rule: str | None = None
    diameter_mm: float | None = None
    diameter_rule: str | None = None
    turn_band_rule: str | None = None

    @model_validator(mode="after")
    def _check(self):
        _one_of(self.length_mm, self.length_rule, "Gauge length", False)
        _one_of(self.width_mm, self.width_rule, "Gauge width", False)
        _one_of(self.diameter_mm, self.diameter_rule, "Gauge diameter", self.kind == "disc")
        if self.turn_band_rule is not None:
            check_rule(self.turn_band_rule)
        return self

    def region(self, length, width, env):
        """The zone in the specimen's frame (centre at 0, 0; x along the
        length), turn bands removed; None when the template has no zone."""
        if self.kind == "none":
            return None
        if self.kind == "disc":
            d = _dim(self.diameter_mm, self.diameter_rule, env, "Gauge diameter")
            return Point(0.0, 0.0).buffer(min(d, length, width) / 2.0, 64)
        gl = min(_dim(self.length_mm, self.length_rule, env, "Gauge length") or length, length)
        gw = min(_dim(self.width_mm, self.width_rule, env, "Gauge width") or width, width)
        band = evaluate(self.turn_band_rule, env) if self.turn_band_rule else 0.0
        gw -= 2.0 * max(band, 0.0)
        if gw <= 0:
            return None
        return box(-gl / 2.0, -gw / 2.0, gl / 2.0, gw / 2.0)


class SpecimenTemplate(_Frozen):
    id: str
    standard: str
    edition_checked: str                      # which edition, which copy, when
    title: str
    test: Literal["flexure", "short_beam", "tensile", "dielectric", "water", "custom"]
    outline: Literal["rect", "disc"] = "rect"
    length_mm: float | None = None            # disc: the diameter
    length_rule: str | None = None
    width_mm: float | None = None
    width_rule: str | None = None
    nominal_thickness_mm: float | None = None  # the standard's thickness, if it names one
    thickness_range_mm: tuple[float, float] | None = None
    span_rule: str | None = None              # support span (flexure, short beam), for the report
    tab_length_mm: float | None = None        # bonded after printing; never printed
    default_layup: tuple[float, ...]
    fibre_axis: Literal["length", "width"] = "length"   # 0 degrees runs along this
    gauge_zone: GaugeZone = GaugeZone()
    notes: tuple[str, ...] = ()
    source_url: str | None = None

    @field_validator("id")
    @classmethod
    def _id(cls, v):
        if not _ID.match(v) or len(v) > 40:
            raise ValueError(f"Template id {v!r}: letters, digits and single dashes only (e.g. D7264-FLEX-32).")
        return v

    @field_validator("default_layup")
    @classmethod
    def _layup(cls, v):
        if not v or not all(math.isfinite(a) and -180 <= a <= 180 for a in v):
            raise ValueError("Default layup: one or more angles between -180 and 180 degrees.")
        return v

    @model_validator(mode="after")
    def _check(self):
        _one_of(self.length_mm, self.length_rule, "Length", True)
        _one_of(self.width_mm, self.width_rule, "Width", self.outline == "rect")
        if self.span_rule is not None:
            check_rule(self.span_rule)
        if self.thickness_range_mm is not None:
            lo, hi = self.thickness_range_mm
            if not (0 < lo <= hi):
                raise ValueError("Thickness range: low above 0 and not above high.")
        return self

    def size(self, thickness: float) -> tuple[float, float]:
        """(length, width) in mm at thickness t; a disc gives (d, d)."""
        if not (math.isfinite(thickness) and thickness > 0):
            raise ValueError("Thickness must be above 0 mm.")
        env = {"t": thickness}
        length = _dim(self.length_mm, self.length_rule, env, "Length")
        width = length if self.outline == "disc" else _dim(self.width_mm, self.width_rule, env, "Width")
        return length, width

    def span(self, thickness: float) -> float | None:
        return evaluate(self.span_rule, {"t": thickness}) if self.span_rule else None

    def warnings(self, thickness: float) -> list[str]:
        """Plain-language notes on a thickness the standard does not cover."""
        out = []
        if self.thickness_range_mm is not None:
            lo, hi = self.thickness_range_mm
            if not lo <= thickness <= hi:
                out.append(f"{self.standard} covers {lo:g} to {hi:g} mm thick specimens; "
                           f"{thickness:g} mm is outside that range, so the result is not to the standard.")
        if self.nominal_thickness_mm is not None and abs(thickness - self.nominal_thickness_mm) > 1e-6:
            out.append(f"{self.standard} names {self.nominal_thickness_mm:g} mm for this specimen; "
                       f"this job is {thickness:g} mm.")
        return out


# --- Library -------------------------------------------------------------------

def user_dir(root=None) -> Path:
    if root:
        return Path(root)
    return Path(os.environ.get("CFRP_SPECIMEN_DIR") or Path.home() / ".cfrp_slicer" / "specimens")


def _parse(text: str, where: str) -> SpecimenTemplate:
    try:
        return SpecimenTemplate.model_validate(json.loads(text))
    except (ValueError, TypeError) as exc:
        raise ValueError(f"Specimen template {where} is not valid: {exc}") from exc


def bundled_templates() -> dict[str, SpecimenTemplate]:
    folder = resources.files("cfrp_core.specimens").joinpath("data")
    out = {}
    for item in sorted(folder.iterdir(), key=lambda p: p.name):
        if item.name.endswith(".json"):
            t = _parse(item.read_text(encoding="utf-8"), item.name)
            out[t.id] = t
    return out


def list_templates(root=None) -> dict[str, SpecimenTemplate]:
    """Bundled templates, then the user's (a user file reusing a bundled id
    is skipped)."""
    out = bundled_templates()
    folder = user_dir(root)
    if folder.is_dir():
        for path in sorted(folder.glob("*.json")):
            t = _parse(path.read_text(encoding="utf-8"), path.name)
            out.setdefault(t.id, t)
    return out


def get_template(template_id: str, root=None) -> SpecimenTemplate:
    found = list_templates(root)
    if template_id not in found:
        raise ValueError(f"No specimen template {template_id!r}. Known: {', '.join(found)}.")
    return found[template_id]


def save_template(template: SpecimenTemplate, root=None) -> Path:
    if template.id in bundled_templates():
        raise ValueError(f"{template.id!r} is a bundled template; save yours under another id.")
    path = user_dir(root) / f"{template.id}.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(template.model_dump_json(indent=2, exclude_defaults=True), encoding="utf-8")
    return path


__all__ = ["TESTS", "GaugeZone", "SpecimenTemplate", "bundled_templates", "get_template", "list_templates",
           "save_template", "user_dir"]
