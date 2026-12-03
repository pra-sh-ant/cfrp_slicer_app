"""Test specimen library: standard specimens as templates, traceable names,
and G-code for them (docs/PLAN_SPECIMEN_LIBRARY.md)."""
from .build import (
    CSV_COLUMNS,
    MAP_GUIDE,
    MAP_LINE,
    SPECIMEN_MACHINE,
    LevelSpec,
    SpecimenFile,
    SpecimenJob,
    SpecimenPlan,
    bed_map_svg,
    file_levels,
    fitting_job,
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
from .layout import DoesNotFit, Slot, grid, layout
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
    "CSV_COLUMNS", "MAP_GUIDE", "MAP_LINE", "SPECIMEN_MACHINE", "TYPE_LETTERS", "DoesNotFit", "GaugeZone", "JobName", "LevelSpec", "Slot", "SpecimenFile",
    "SpecimenJob", "SpecimenPlan", "SpecimenTemplate", "TraceId", "bed_map_svg", "bundled_templates", "evaluate", "file_levels", "fitting_job",
    "get_template", "grid", "job_name", "layout", "list_templates", "make_specimen_job", "parse_job_name",
    "parse_trace_id", "plan_specimen", "preview_job", "rows_to_csv", "save_template", "serpentine_pad", "specimen_config",
    "specimen_id", "specimen_label", "specimen_row", "tight_turns", "trace_id",
]
