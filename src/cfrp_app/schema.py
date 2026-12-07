"""Every fibre setting as data: key, label, section, kind, range, default,
unit, config path, level, and when it is shown.

The settings panel is built from this table (remake plan task 2.2);
`tests/test_schema.py` checks the built panel against it row by row.

- `key` is the flat setting name used by parameter files and the panel.
- `path` is the field it sets: a `ProcessConfig` path such as
  ``geometry.width_mm`` or ``track_gap_mm``, or ``machine.<field>`` for the
  bed size and margin (a `MachineProfile`).
- `level`: ``simple`` (the short list decided 2026-12-03: shape and size,
  pattern, layers, layup, edge rings, track gap, layer height, min bend
  radius, speed), ``advanced`` or ``expert``. Search finds every level.
- `shapes`: the shapes the row is shown for (None = every shape).
- `when`: shown only while one of these (key, value) pairs holds; empty =
  always (within `shapes`).
- `convert`: how the value shown becomes the stored setting, for the few
  rows where they differ (see `to_param` / `from_param`).
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

from cfrp_core.config import BLADE, FLAT_SPECIALTY_SHAPES, HUB, REVOLVE_SHAPES, SHAPES
from cfrp_core.legacy import config_path

LEVELS = ("simple", "advanced", "expert")
KINDS = ("float", "int", "bool", "choice", "text", "file", "outline")

# --- shape groups (which part kinds a row is shown for) -----------------------
FLAT = frozenset({"Square/Rectangle", "Triangle", "Hexagon", "Circle"})
CUSTOM = frozenset({"Custom Outline"})
STL = frozenset({"STL Import"})
MUSHROOM = frozenset(FLAT_SPECIALTY_SHAPES)
LAMINATES = FLAT | CUSTOM | STL              # flat layers: pattern, layup, skins, recipe
BLADE_HUB = frozenset({BLADE, HUB})

# --- choice lists ----------------------------------------------------------------
INFILL_OPTIONS = (
    "Archimedean (Concentric Spiral)",
    "Fermat Spiral (Connected Double Spiral)",
    "Oriented Serpentine",
    "45° Diagonal Hatch",
    "Corner-Step Spiral",
    "Auto (Best Fit)",
)
REVOLVE_INFILL_OPTIONS = INFILL_OPTIONS[:2]
SAME_AS_OTHER_LAYERS = "Same as other layers"
SKIN_OPTIONS = (SAME_AS_OTHER_LAYERS, *INFILL_OPTIONS)
ROOT_SHAPES = ("Rectangle", "Square", "Round")

# Machine rows: set a MachineProfile field, not the process config.
_MACHINE_PATHS = {"bed_x": "machine.bed_x_mm", "bed_y": "machine.bed_y_mm", "z_max": "machine.z_max_mm",
                  "bed_margin": "machine.margin_mm"}


@dataclass(frozen=True)
class Setting:
    key: str
    label: str
    section: str
    kind: str
    default: object
    level: str = "advanced"
    unit: str = ""
    lo: float | None = None
    hi: float | None = None
    step: float | None = None
    decimals: int | None = None
    off_text: str = ""                  # shown instead of the minimum value ("off")
    choices: tuple[str, ...] = ()
    shapes: frozenset[str] | None = None
    when: tuple[tuple[str, object], ...] = ()
    convert: str = ""                   # "", "islands", "percent", "same_is_none"
    placeholder: str = ""               # example text in an empty text field
    path: str = field(default="", compare=False)

    def shown_for(self, shape: str) -> bool:
        return self.shapes is None or shape in self.shapes

    @property
    def short(self) -> str:
        """The name in the label column. A switch's label is cut before its
        explanation in brackets ("Fill Solid (as many tracks as fit)" ->
        "Fill Solid"); the full label goes in its tooltip."""
        return self.label.split(" (")[0] if self.kind == "bool" else self.label

    @property
    def explanation(self) -> str:
        """The bracketed part of a switch's label, or ""."""
        return self.label[len(self.short) + 2:-1] if self.short != self.label else ""

    def shown_with(self, params: dict) -> bool:
        """Its `when` rule on a settings dict (the shape is checked apart)."""
        return not self.when or any(bool(params.get(k)) == bool(v) for k, v in self.when)


def _f(key, label, lo, hi, step, default, decimals, unit="", **kw):
    return Setting(key, label, "", "float", default, unit=unit, lo=lo, hi=hi, step=step, decimals=decimals, **kw)


def _i(key, label, lo, hi, default, **kw):
    return Setting(key, label, "", "int", default, lo=lo, hi=hi, step=1, decimals=0, **kw)


def _b(key, label, default=False, **kw):
    return Setting(key, label, "", "bool", default, **kw)


def _c(key, label, choices, default, **kw):
    return Setting(key, label, "", "choice", default, choices=tuple(choices), **kw)


def _t(key, label, default="", **kw):
    return Setting(key, label, "", "text", default, **kw)


S, A, E = "simple", "advanced", "expert"
_ADAPTIVE = (("adaptive_layers", True),)

# Sections by preset (UX audit 2026-12-07, U1): the part preset's settings come
# first (Part to Holds & pauses), then the fibre & resin preset's (Fibre & resin,
# Speed), then the machine's, which the panel shows in its own window (U2).
_SECTIONS: tuple[tuple[str, tuple[Setting, ...]], ...] = (
    ("Part", (
        _c("shape", "Shape", SHAPES, "Square/Rectangle", level=S),
        _f("start_x", "Start X", 0, 500, 1, 26.0, 1, "mm"),
        _f("start_y", "Start Y", 0, 500, 1, 40.0, 1, "mm"),
        _f("width", "Width", 1, 500, 1, 135.0, 1, "mm", level=S, shapes=FLAT),
        _f("height", "Height", 1, 500, 1, 25.0, 1, "mm", level=S, shapes=FLAT),
        Setting("custom_outline", "Outline", "", "outline", None, level=S, shapes=CUSTOM),
        _t("drill_holes", "Drill After Curing", shapes=CUSTOM, placeholder="hole numbers, e.g. 2, 4"),
        Setting("stl_path", "STL File", "", "file", None, level=S, shapes=STL),
        _f("stl_scale", "STL Scale", 0.001, 1000, 1, 1.0, 3, "x", level=S, shapes=STL),
        _f("stl_closing_radius", "Close Cracks", 0, 2, 0.01, 0.049, 3, "mm", level=E, shapes=STL),
        _f("stl_stitch", "Stitch Holes", 0, 50, 0.5, 5.0, 1, "mm", level=E, shapes=STL),
        _b("stl_islands", "Print All Islands (fibre-bridged)", shapes=CUSTOM | STL, convert="islands"),
        _f("base_radius", "Outer Radius", 1, 200, 1, 20.0, 1, "mm", level=S, shapes=REVOLVE_SHAPES | MUSHROOM),
        _f("stem_height", "Height (Z)", 0.1, 500, 1, 25.0, 1, "mm", level=S, shapes=REVOLVE_SHAPES | MUSHROOM),
        _f("disc_radius", "Top Disc Radius", 0.1, 200, 1, 15.0, 1, "mm", level=S, shapes=MUSHROOM),
        _f("blade_chord", "Max Chord", 5, 500, 5, 80.0, 1, "mm", level=S, shapes=frozenset({BLADE})),
        _f("blade_tip_chord", "Tip Chord", 5, 500, 5, 40.0, 1, "mm", level=S, shapes=frozenset({BLADE})),
        _f("blade_thickness", "Airfoil Thickness", 5, 60, 1, 21.0, 0, "%", shapes=frozenset({BLADE})),
        _f("blade_twist", "Twist", -90, 90, 1, 12.0, 1, "°", shapes=frozenset({BLADE})),
        _f("blade_pitch", "Pitch", -90, 90, 1, 4.0, 1, "°", shapes=frozenset({BLADE})),
        _c("blade_root_shape", "Root Shape", ROOT_SHAPES, "Rectangle", shapes=BLADE_HUB),
        _f("blade_root_length", "Root Length", 0, 200, 5, 30.0, 1, "mm", shapes=BLADE_HUB),
        _f("blade_root_width", "Root Width", 5, 300, 1, 50.0, 1, "mm", shapes=BLADE_HUB),
        _f("blade_root_thickness", "Root Thickness", 5, 300, 1, 28.0, 1, "mm", shapes=BLADE_HUB),
        _i("hub_blades", "Blades", 2, 6, 3, level=S, shapes=frozenset({HUB})),
        _f("hub_shaft", "Shaft Hole", 1, 100, 1, 8.0, 1, "mm", level=S, shapes=frozenset({HUB})),
        _i("hub_screw", "Screw Size", 2, 12, 4, shapes=frozenset({HUB})),
        _f("hub_thickness", "Disc Thickness", 0.5, 50, 0.5, 4.0, 1, "mm", level=S, shapes=frozenset({HUB})),
    )),
    ("Fibre layout", (
        _c("infill_type", "Infill Pattern", INFILL_OPTIONS, INFILL_OPTIONS[0], level=S),
        _i("layers", "Total Layers", 1, 500, 1, level=S, shapes=FLAT | CUSTOM),
        _t("layup_seq", "Layup Angles (°)", "0", level=S, shapes=LAMINATES, placeholder="e.g. 0, 90, 45, -45"),
        _f("load_angle", "Load Direction", -180, 180, 15, 0.0, 1, "°", shapes=LAMINATES),
        _i("tracks_per_layer", "Tracks Per Layer", 1, 200, 7, level=S),
        _b("fill_solid", "Fill Solid (as many tracks as fit)", level=S, shapes=LAMINATES),
        _b("fill_centre", "Fill Centre (no hollow middle)", shapes=LAMINATES),
        _i("edge_rings", "Edge Rings", 0, 5, 0, level=S, off_text="off", shapes=LAMINATES),
        _b("include_boundary", "Print Outer Boundary", shapes=LAMINATES),
        _t("bolt_holes", "Bolt Holes", shapes=CUSTOM, placeholder="hole numbers, e.g. 1, 3 (empty: every hole)"),
        _b("wrap_holes", "Wrap Holes (full laps round holes at layer changes)", shapes=CUSTOM | STL),
        _i("hole_rings", "Hole Rings", 1, 5, 2, shapes=CUSTOM | STL),
        _b("fill_pockets", "Fill Pockets (layers take turns to fill empty spots)", shapes=LAMINATES),
        _b("strict_bend_radius", "Strict Bend Radius (no bend under Min Bend Radius)", True, shapes=LAMINATES),
        _b("zigzag_respect_radius", "Zigzag turns at Min Bend Radius (sparser lines)", level=E, shapes=LAMINATES,
           when=(("strict_bend_radius", False),)),
        _i("brim_rings", "Brim Rings", 0, 20, 0, off_text="off", shapes=frozenset({BLADE})),
        _t("height_ranges", "Height Ranges", level=E, shapes=LAMINATES,
           placeholder="e.g. 0-1: solid, edge 2; 1-20: serpentine, layup 45/-45"),
    )),
    ("Top & bottom", (
        _i("solid_bottom_layers", "Solid Bottom Layers", 0, 100, 1, off_text="off", shapes=LAMINATES),
        _i("solid_top_layers", "Solid Top Layers", 0, 100, 0, off_text="off", shapes=LAMINATES),
        _c("first_layer_infill", "Skin Pattern", SKIN_OPTIONS, SAME_AS_OTHER_LAYERS, shapes=LAMINATES,
           convert="same_is_none"),
        _f("first_layer_min_coverage", "First Layer Target", 0, 100, 5, 0.0, 0, "%", level=E,
           off_text="no check", shapes=LAMINATES, convert="percent"),
    )),
    ("Layers & seams", (
        _f("z_offset", "Z-Offset / SOD", 0, 50, 0.05, 0.2, 2, "mm"),
        _f("anchor_length", "Anchor Length", 0, 50, 1, 15.0, 1, "mm"),
        _f("transition_angle", "Transition Angle", 5, 85, 5, 30.0, 0, "°", level=E, shapes=LAMINATES),
        _f("seam_trim_length", "Seam Trim", 0, 20, 0.5, 3.0, 1, "mm", level=E, shapes=LAMINATES),
        _f("seam_stagger", "Seam Stagger", 0, 360, 5, 0.0, 1, "°", shapes=REVOLVE_SHAPES | FLAT | CUSTOM),
        _b("adaptive_layers", "Adaptive Layer Height (each layer a little taller)", shapes=REVOLVE_SHAPES),
        _f("layer_height_step", "Layer Height Step", -20, 20, 0.5, 1.0, 1, "%", level=E, shapes=REVOLVE_SHAPES,
           when=_ADAPTIVE),
        _f("layer_height_limit", "Layer Height Limit", 0.05, 5, 0.05, 0.3, 2, "mm", level=E,
           shapes=REVOLVE_SHAPES, when=_ADAPTIVE),
    )),
    ("3D moves", (
        _f("overhang_span", "Max Unsupported Span", 1, 500, 1, 15.0, 1, "mm", shapes=STL),
        _f("v_overhang", "Overhang Speed", 0.1, 50, 0.5, 5.0, 1, "mm/s", shapes=STL | MUSHROOM),
        _f("v_z", "Z Pull Speed", 0.1, 50, 0.5, 2.0, 1, "mm/s", shapes=MUSHROOM),
        _f("dwell", "Top Dwell", 0, 30, 0.5, 1.5, 1, "s", shapes=MUSHROOM),
    )),
    ("Holds & pauses", (
        _t("hold_points", "Hold Points", placeholder="e.g. 40: 20 s; 80: 30 s, cut"),
        _b("clean_by_distance", "Pause by Distance (UV off, head still, clean the nozzle)"),
        _f("clean_every_m", "Distance Between Pauses", 0.1, 1000, 1, 5.0, 1, "m",
           when=(("clean_by_distance", True),)),
        _b("clean_by_time", "Pause by Time (UV off, head still, clean the nozzle)"),
        _f("clean_every_min", "Time Between Pauses", 0.5, 1440, 5, 30.0, 1, "min", when=(("clean_by_time", True),)),
        _f("clean_pause_s", "Pause Length", 1, 600, 1, 10.0, 0, "s",
           when=(("clean_by_distance", True), ("clean_by_time", True))),
    )),
    ("Fibre & resin", (
        _f("needle_dia", "Needle Dia", 0.01, 5, 0.1, 0.8, 2, "mm"),
        _f("layer_height", "Layer Height", 0.01, 5, 0.05, 0.2, 2, "mm", level=S),
        _f("track_gap", "Track Gap", 0.05, 20, 0.1, 1.2, 2, "mm", level=S),
        _f("min_radius", "Min Bend Radius", 0, 50, 0.5, 3.0, 1, "mm", level=S),
        _f("e_mult", "E-Multiplier", 0.01, 10, 0.1, 1.6, 2, level=E),
        _f("density", "Liquid Density", 0.00001, 1, 0.0001, 0.00115, 5, "g/mm³", level=E),
        _f("weight", "Fiber Weight", 0.00001, 1, 0.00001, round(0.55 / (math.pi * 39), 6), 6, "g/mm", level=E),
        _f("uv_dose", "Cure Dose", 0, 10000, 10, 0.0, 0, "mJ/cm²", level=E, off_text="off"),
        _f("p_advance", "Pressure Advance", 0, 50, 0.5, 3.0, 1, "mm", level=E),
        _t("pa_table", "PA Table", level=E, placeholder="empty = fixed advance; e.g. 5:1.0, 10:3.0"),
        _f("pump_stall_floor", "Pump-Stall Floor", 0, 100, 0.5, 5.0, 1, "mm/s", level=E),
    )),
    ("Speed", (
        _f("v_max", "Print Speed Max", 0.1, 100, 0.5, 10.0, 1, "mm/s", level=S),
        _f("v_min", "Min Bend Speed", 0, 100, 0.5, 5.0, 1, "mm/s"),
        _f("accel", "Acceleration", 0.1, 500, 1, 25.0, 1, "mm/s²", level=E),
        _f("decel", "Deceleration", 0.1, 500, 1, 15.0, 1, "mm/s²", level=E),
    )),
    ("Machine", (
        _f("bed_x", "Bed Width (X)", 10, 2000, 10, 180.0, 0, "mm"),
        _f("bed_y", "Bed Depth (Y)", 10, 2000, 10, 220.0, 0, "mm"),
        _f("z_max", "Max Height (Z)", 1, 2000, 10, 200.0, 0, "mm"),
        _f("bed_margin", "Edge Margin", 0, 50, 0.5, 1.0, 1, "mm"),
        _i("uv", "UV Intensity (PWM)", 0, 255, 225, level=E),
        _f("uv_irradiance", "LED Irradiance", 0, 100000, 10, 0.0, 0, "mW/cm²", level=E),
        _f("uv_spot", "LED Spot Length", 0, 50, 0.5, 0.0, 1, "mm", level=E),
        _f("purge_e", "Purge Amount (E)", 0, 100, 1, 15.0, 1, level=E),
        _f("purge_f", "Purge Speed", 1, 3000, 10, 60.0, 0, "mm/min", level=E),
        _f("travel_f", "Approach Speed", 1, 3000, 10, 600.0, 0, "mm/min", level=E),
    )),
)


def _path(key: str) -> str:
    p = _MACHINE_PATHS.get(key) or config_path(key)
    if p is None:
        raise KeyError(f"setting {key!r} has no config path")
    return p


SETTINGS: tuple[Setting, ...] = tuple(
    Setting(**{**s.__dict__, "section": section, "path": _path(s.key)})
    for section, rows in _SECTIONS for s in rows
)
BY_KEY: dict[str, Setting] = {s.key: s for s in SETTINGS}
SECTIONS: tuple[str, ...] = tuple(name for name, _ in _SECTIONS)


def at_level(level: str) -> tuple[Setting, ...]:
    """The rows shown at a level: simple shows simple rows, advanced shows
    simple and advanced, expert shows all."""
    if level not in LEVELS:
        raise ValueError(f"level must be one of {LEVELS}, not {level!r}")
    upto = LEVELS[: LEVELS.index(level) + 1]
    return tuple(s for s in SETTINGS if s.level in upto)


def to_param(s: Setting, shown):
    """The stored setting for a value as the field shows it."""
    if s.convert == "islands":
        return "all" if shown else "largest"
    if s.convert == "percent":
        return shown / 100.0
    if s.convert == "same_is_none":
        return None if shown in ("", SAME_AS_OTHER_LAYERS) else shown
    return shown


def from_param(s: Setting, stored):
    """The value a field shows for a stored setting (inverse of to_param)."""
    if s.convert == "islands":
        return stored == "all"
    if s.convert == "percent":
        return (stored or 0.0) * 100.0
    if s.convert == "same_is_none":
        return SAME_AS_OTHER_LAYERS if stored in (None, "", "N/A") else stored
    return stored


def defaults() -> dict:
    """The starting value of every row as the field shows it, by key."""
    return {s.key: s.default for s in SETTINGS}


def default_params() -> dict:
    """The starting value of every row as stored (parameter files), by key.
    No outline until one is drawn or loaded (as the panel sends it)."""
    return {s.key: to_param(s, s.default) for s in SETTINGS if not (s.kind == "outline" and s.default is None)}


def search(text: str) -> tuple[Setting, ...]:
    """Rows whose label, key or section contains the text (any level)."""
    t = text.strip().lower()
    return tuple(s for s in SETTINGS if t in s.label.lower() or t in s.key or t in s.section.lower()) if t else ()


def _check():
    keys = [s.key for s in SETTINGS]
    if len(keys) != len(set(keys)):
        raise ValueError("duplicate setting keys")
    for s in SETTINGS:
        if s.level not in LEVELS or s.kind not in KINDS:
            raise ValueError(f"{s.key}: bad level or kind")
        if s.convert not in ("", "islands", "percent", "same_is_none"):
            raise ValueError(f"{s.key}: unknown conversion {s.convert!r}")
        if s.kind == "choice" and s.default not in s.choices:
            raise ValueError(f"{s.key}: default not among the choices")
        if s.kind in ("float", "int") and not (s.lo <= s.default <= s.hi):
            raise ValueError(f"{s.key}: default outside its range")
        for k, _v in s.when:
            if k not in BY_KEY:
                raise ValueError(f"{s.key}: 'when' names unknown setting {k!r}")


_check()
