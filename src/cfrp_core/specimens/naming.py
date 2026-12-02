"""Names that trace a specimen from the G-code to the test result
(docs/PLAN_SPECIMEN_LIBRARY.md, section 7).

    specimen ID  H-B3          written on the part
    trace ID     ML01-H-B3     CSV rows, test machine exports (ML01-H-B3_flex.csv)
    job name     ML01_20261202_D7264-FLEX-32_L1.20-H0.60_t1.60_h0.32_0-90-0-90-0_n14

Only [A-Za-z0-9._-] appear; `_` separates the job name's fields, `-` the
parts inside one; negative angles are written m45.
"""
from __future__ import annotations

import datetime as dt
import math
import re
from dataclasses import dataclass

TYPE_LETTERS = {"flexure": "B", "short_beam": "S", "tensile": "T", "dielectric": "C", "water": "W", "custom": "X"}
_TESTS_BY_LETTER = {v: k for k, v in TYPE_LETTERS.items()}

_PROJECT = r"[A-Za-z0-9]{1,16}"
_TEMPLATE = r"[A-Za-z0-9]+(?:-[A-Za-z0-9]+)*"
_NUM = r"\d+(?:\.\d+)?"
_ANGLE = r"m?\d+(?:\.\d+)?"
_TRACE = re.compile(rf"^({_PROJECT})-([A-Z])-([A-Z])([1-9]\d*)$")
_JOB = re.compile(
    rf"^(?P<project>{_PROJECT})_(?P<date>\d{{8}})_(?P<template>{_TEMPLATE})"
    rf"_(?P<levels>[A-Z]{_NUM}(?:-[A-Z]{_NUM})*)_t(?P<t>{_NUM})_h(?P<h>{_NUM})"
    rf"_(?P<layup>{_ANGLE}(?:-{_ANGLE})*)_n(?P<n>[1-9]\d*)$")


def _check(value, pattern, label, example):
    if not isinstance(value, str) or not re.fullmatch(pattern, value):
        raise ValueError(f"{label} {value!r}: use letters and digits only, e.g. {example}.")
    return value


def check_project(project: str) -> str:
    return _check(project, _PROJECT, "Project code", "ML01 (at most 16 characters)")


def check_level(code: str) -> str:
    return _check(code, r"[A-Z]", "Level code", "L or H (one capital letter)")


def type_letter(test: str) -> str:
    if test not in TYPE_LETTERS:
        raise ValueError(f"Unknown test {test!r}.")
    return TYPE_LETTERS[test]


def specimen_id(level: str, test: str, n: int) -> str:
    """Short ID written on the part, e.g. H-B3."""
    if not (isinstance(n, int) and n >= 1):
        raise ValueError("Specimen numbers start at 1.")
    return f"{check_level(level)}-{type_letter(test)}{n}"


def trace_id(project: str, level: str, test: str, n: int) -> str:
    """ID for CSV rows and data files, e.g. ML01-H-B3."""
    return f"{check_project(project)}-{specimen_id(level, test, n)}"


@dataclass(frozen=True)
class TraceId:
    project: str
    level: str
    test: str
    n: int

    def __str__(self):
        return trace_id(self.project, self.level, self.test, self.n)


def parse_trace_id(text: str) -> TraceId:
    m = _TRACE.match(text)
    if not m or m.group(3) not in _TESTS_BY_LETTER:
        raise ValueError(f"{text!r} is not a trace ID such as ML01-H-B3.")
    return TraceId(m.group(1), m.group(2), _TESTS_BY_LETTER[m.group(3)], int(m.group(4)))


# --- Job file names -------------------------------------------------------------

def _mm(v, label):
    if not (math.isfinite(v) and 0 < v < 1000):
        raise ValueError(f"{label} must be above 0 and below 1000 mm (got {v!r}).")
    return f"{v:.2f}"


def _angle(a):
    if not (math.isfinite(a) and -180 <= a <= 180):
        raise ValueError(f"Layup angle {a!r} must be between -180 and 180 degrees.")
    a = round(float(a), 2) + 0.0                       # +0.0: no "-0"
    text = f"{abs(a):.2f}".rstrip("0").rstrip(".")
    return ("m" if a < 0 else "") + text


@dataclass(frozen=True)
class JobName:
    project: str
    date: dt.date
    template_id: str
    levels: tuple[tuple[str, float], ...]      # (code, track gap mm)
    thickness_mm: float
    layer_height_mm: float
    layup: tuple[float, ...]
    total: int

    def __str__(self):
        return job_name(self.project, self.date, self.template_id, self.levels, self.thickness_mm,
                        self.layer_height_mm, self.layup, self.total)


def job_name(project, date, template_id, levels, thickness_mm, layer_height_mm, layup, total) -> str:
    """File stem of a job, e.g.
    ML01_20261202_D7264-FLEX-32_L1.20-H0.60_t1.60_h0.32_0-90-0-90-0_n14."""
    check_project(project)
    _check(template_id, _TEMPLATE, "Template id", "D7264-FLEX-32")
    if not levels:
        raise ValueError("A job needs at least one level.")
    codes = [check_level(c) for c, _g in levels]
    if len(set(codes)) != len(codes):
        raise ValueError("Each level needs its own code.")
    if not layup:
        raise ValueError("A job needs a layup.")
    if not (isinstance(total, int) and total >= 1):
        raise ValueError("A job prints at least one specimen.")
    lv = "-".join(f"{c}{_mm(g, 'Track gap')}" for c, g in levels)
    lay = "-".join(_angle(a) for a in layup)
    return (f"{project}_{date:%Y%m%d}_{template_id}_{lv}_t{_mm(thickness_mm, 'Thickness')}"
            f"_h{_mm(layer_height_mm, 'Layer height')}_{lay}_n{total}")


def parse_job_name(name: str) -> JobName:
    """Every field of a job name (a trailing .gcode is ignored)."""
    stem = name[:-6] if name.endswith(".gcode") else name
    m = _JOB.match(stem)
    if not m:
        raise ValueError(f"{name!r} is not a specimen job name.")
    try:
        date = dt.datetime.strptime(m["date"], "%Y%m%d").date()
    except ValueError as exc:
        raise ValueError(f"{name!r}: {m['date']} is not a date.") from exc
    levels = tuple((part[0], float(part[1:])) for part in m["levels"].split("-"))
    layup = tuple(-float(a[1:]) if a.startswith("m") else float(a) for a in m["layup"].split("-"))
    return JobName(m["project"], date, m["template"], levels, float(m["t"]), float(m["h"]), layup, int(m["n"]))


__all__ = ["TYPE_LETTERS", "JobName", "TraceId", "check_level", "check_project", "job_name", "parse_job_name",
           "parse_trace_id", "specimen_id", "trace_id", "type_letter"]
