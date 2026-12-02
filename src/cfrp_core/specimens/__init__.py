"""Test specimen library: standard specimens as templates, traceable names,
and G-code for them (docs/PLAN_SPECIMEN_LIBRARY.md)."""
from .build import (
    CSV_COLUMNS,
    SPECIMEN_MACHINE,
    LevelSpec,
    SpecimenFile,
    SpecimenJob,
    SpecimenPlan,
    bed_map_svg,
    make_specimen_job,
    plan_specimen,
    preview_job,
    rows_to_csv,
    serpentine_pad,
    specimen_config,
    specimen_label,
    specimen_row,
    tight_turns,
)
from .layout import Slot, grid, layout
from .naming import (
    TYPE_LETTERS,
    JobName,
    TraceId,
    job_name,
    parse_job_name,
    parse_trace_id,
    specimen_id,
    trace_id,
)
from .sizes import evaluate
from .templates import GaugeZone, SpecimenTemplate, bundled_templates, get_template, list_templates, save_template

__all__ = [
    "CSV_COLUMNS", "SPECIMEN_MACHINE", "TYPE_LETTERS", "GaugeZone", "JobName", "LevelSpec", "Slot", "SpecimenFile",
    "SpecimenJob", "SpecimenPlan", "SpecimenTemplate", "TraceId", "bed_map_svg", "bundled_templates", "evaluate",
    "get_template", "grid", "job_name", "layout", "list_templates", "make_specimen_job", "parse_job_name",
    "parse_trace_id", "plan_specimen", "preview_job", "rows_to_csv", "save_template", "serpentine_pad", "specimen_config",
    "specimen_id", "specimen_label", "specimen_row", "tight_turns", "trace_id",
]
